"""The wave engine at TradeStation: orders through the real client against a stand-in of the server, the named accounts, and
what stops the start. Nothing is sent."""
import csv
import json
import threading
import time
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pytest

import alpha_tech_tracker.op_momentum_strategy.accounts as accounts
import alpha_tech_tracker.op_momentum_strategy.config as config
import alpha_tech_tracker.op_momentum_strategy.fetch_broker_pnl as pnl
import alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine as engine_cli
from alpha_tech_tracker.op_momentum_strategy.accounts import AccountError, AccountUnreachable, account_client, load_account
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_monitor_replay import engine_parity
from alpha_tech_tracker.op_momentum_strategy.cli import wave as wave_cli
from alpha_tech_tracker.op_momentum_strategy.cli.args import WAVE_STATE, parse_args
from alpha_tech_tracker.op_momentum_strategy.cli.strategies import STRATEGIES, WAVE_PID_FILE
from alpha_tech_tracker.op_momentum_strategy.strategies.sim_broker import SimClock, simulated
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import BAR_CLOSE, ENTER, EXIT, STOP, Intent
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.specs import build_setup_spec
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import LiveTrade
from alpha_tech_tracker.op_momentum_strategy.wave_strategy_runner import WaveStrategyRunner
from alpha_tech_tracker.trade_api.tradestation.client import APIError, TradeStationAPIClient

SESSION = date(2026, 10, 6)
CLIENT = "alpha_tech_tracker.trade_api.tradestation.client.TradeStationAPIClient"
SIM = {"broker": "tradestation", "live": False, "account_number": "SIM1M"}
LIVE = {"broker": "tradestation", "live": True, "account_number": "555"}


def _ts(text):
    return ET.localize(datetime.strptime(text, "%Y-%m-%d %H:%M"))


def _answer(data, status=200):
    return SimpleNamespace(status_code=status, json=lambda: data)


class TradeStationServer:
    """Its answers in the shapes seen on the simulator. A limit order fills once it reaches the bid or ask."""

    def __init__(self, bid=99.98, ask=100.02):
        self.bid, self.ask = bid, ask
        self.orders, self.sent, self.held = [], [], {}
        self.refuse_shorts = False

    def get(self, url, params=None):
        if "/data/quote/" in url:
            return _answer([{"Symbol": url.rsplit("/", 1)[1], "Bid": self.bid, "Ask": self.ask}])
        if url.endswith("/balances"):
            return _answer({"Balances": [{"CashBalance": "50000", "BuyingPower": "100000", "Equity": "50000"}]})
        if url.endswith("/orders"):
            return _answer({"Orders": list(reversed(self.orders)), "Errors": []})
        if url.endswith("/historicalorders"):
            return _answer({"Orders": [], "Errors": []})
        assert url.endswith("/positions"), url
        return _answer({"Errors": [], "Positions": [
            {"Symbol": t, "Quantity": str(abs(q)), "LongShort": "Long" if q > 0 else "Short"}
            for t, q in self.held.items() if q]})

    def post(self, url, json=None):
        self.sent.append(json)
        action, shares, is_buy = json["TradeAction"], int(json["Quantity"]), json["TradeAction"].startswith("BUY")
        price = self.ask if is_buy else self.bid
        limit = json.get("LimitPrice")
        status = "OPN"
        if action == "SELLSHORT" and self.refuse_shorts:
            status = "REJ"
        elif limit is None or (float(limit) >= price if is_buy else float(limit) <= price):
            status = "FLL"
            self.held[json["Symbol"]] = self.held.get(json["Symbol"], 0) + (shares if is_buy else -shares)
        side = {"BUY": "Buy", "SELL": "Sell", "SELLSHORT": "SellShort", "BUYTOCOVER": "BuyToCover"}[action]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        order = {"OrderID": str(len(self.sent)), "Status": status, "OrderType": json["OrderType"], "OpenedDateTime": now,
                 "ClosedDateTime": now, "LimitPrice": limit, "FilledPrice": str(price) if status == "FLL" else "0",
                 "Legs": [{"Symbol": json["Symbol"], "BuyOrSell": side, "QuantityOrdered": str(shares),
                           "ExecQuantity": str(shares) if status == "FLL" else "0"}]}
        self.orders.append(order)
        return _answer({"Orders": [{"OrderID": order["OrderID"], "Message": "Sent order"}]})

    def delete(self, url):
        order = next(o for o in self.orders if o["OrderID"] == url.rsplit("/", 1)[1])
        if order["Status"] == "OPN":
            order["Status"] = "OUT"
        return _answer({"OrderID": order["OrderID"], "Message": "Cancel request sent."})


def _client(server=None):
    client = TradeStationAPIClient("id", "secret", selected_account_key="SIM1M", environment="sim")
    client._session = server
    return client


def _trade(ticker="AMD", side=1):
    return LiveTrade(ticker=ticker, setup="drive long" if side == 1 else "short drive", exit_mode="eod",
                     entry_time=_ts("2026-10-06 09:30"), side=side, entry=100.0, stop=100.0 - side, risk=1.0)


def _intent(kind, action, trade, price, order):
    return Intent(kind, f"{action} {trade.ticker}", action, trade, trade.ticker, trade.setup, price, order)


class TestOrders:
    @pytest.fixture
    def server(self):
        return TradeStationServer()

    @pytest.fixture
    def engine(self, server, tmp_path, mocker):
        clock = SimClock(_ts("2026-10-06 09:35"))
        tickers = ("AMD", "MU", "TSLA")
        notes = []
        runner = WaveStrategyRunner(
            {t: [build_setup_spec("drive long")] for t in tickers}, mocker.Mock(), execution_client=_client(server),
            mock=False, state_file=tmp_path / "state.json", trades_dir=tmp_path, notify=notes.append, now=clock,
            releases_loader=lambda t: [], daily_closes_loader=lambda t, s: {}, trend_daily_loader=lambda t, s: {},
            short_setups=[], parallel_orders=True, file_prefix="wave_strategy_engine_sim", account="sim/1")
        first = pd.DataFrame({c: [100.0] for c in ("open", "high", "low", "close")},
                             index=pd.DatetimeIndex([_ts("2026-10-06 09:30")]))
        runner.strategy.start_session(SESSION, {t: first for t in tickers})
        runner.notes = notes
        with simulated(clock):
            yield runner

    def _round_trip(self, engine, trade):
        enter, leave = ("BUY", "SELL") if trade.side == 1 else ("SHORT", "COVER")
        engine._on_intent(_intent(ENTER, enter, trade, 100.0, BAR_CLOSE))
        engine.drain_orders()
        engine._on_intent(_intent(EXIT, leave, trade, 99.0, STOP))
        engine.drain_orders()

    @pytest.mark.parametrize("side,actions", [(1, ("BUY", "SELL")), (-1, ("SELLSHORT", "BUYTOCOVER"))])
    def test_a_round_trip_ends_flat(self, engine, server, side, actions):
        self._round_trip(engine, _trade(side=side))

        assert {o["TradeAction"] for o in server.sent} == set(actions)
        assert server.held == {"AMD": 0} and not engine.open_positions()

    def test_the_trades_file_has_the_fills(self, engine, tmp_path):
        self._round_trip(engine, _trade(side=-1))

        with open(tmp_path / f"wave_strategy_engine_sim_trades_{SESSION}.csv", newline="") as handle:
            rows = [(r["action"], r["price"], r["shares"], r["pnl"]) for r in csv.DictReader(handle)]
        assert rows == [("SHORT", "99.9800", "20", ""), ("COVER", "100.0200", "20", "-0.80")]

    def test_several_tickers_at_once(self, engine, server):
        for ticker in ("AMD", "MU", "TSLA"):
            engine._on_intent(_intent(ENTER, "BUY", _trade(ticker), 100.0, BAR_CLOSE))
        engine.drain_orders()

        assert server.held == {"AMD": 20, "MU": 20, "TSLA": 20} and len(engine.open_positions()) == 3

    def test_a_short_without_shares_to_borrow_is_no_position(self, engine, server):
        server.refuse_shorts = True
        engine._on_intent(_intent(ENTER, "SHORT", _trade(side=-1), 100.0, BAR_CLOSE))
        engine.drain_orders()

        assert not engine.open_positions() and any("ENTRY FAILED AMD" in n for n in engine.notes)

    def test_a_short_the_engine_holds_is_not_reported_as_left_over(self, engine):
        engine._on_intent(_intent(ENTER, "SHORT", _trade(side=-1), 100.0, BAR_CLOSE))
        engine.drain_orders()
        engine._check_broker_flat("after the close")

        assert not any("BROKER NOT FLAT" in n for n in engine.notes)

    def test_a_restart_takes_its_open_positions_back(self, engine):
        engine._on_intent(_intent(ENTER, "BUY", _trade(), 100.0, BAR_CLOSE))
        engine.drain_orders()
        engine.positions = {}
        engine._load_state()

        assert [p.ticker for p in engine.open_positions()] == ["AMD"]

    def test_open_positions_of_another_account_stop_the_start(self, engine):
        engine._on_intent(_intent(ENTER, "BUY", _trade(), 100.0, BAR_CLOSE))
        engine.drain_orders()
        engine.account = "real/2"

        with pytest.raises(RuntimeError, match="is of account sim/1 and has AMD open"):
            engine._load_state()


class TestClient:
    def _pages(self, *pages):
        answers = [_answer(p) for p in pages]
        asked = []
        return asked, _client(SimpleNamespace(get=lambda url, params=None: asked.append(params) or answers[len(asked) - 1]))

    def test_an_order_on_a_later_page_is_found(self):
        asked, client = self._pages({"Orders": [{"OrderID": "2", "Status": "OPN"}], "NextToken": "n"},
                                    {"Orders": [{"OrderID": "1", "Status": "FLL"}]})

        assert client.order_status("1")["status"] == "filled"
        assert [p.get("nextToken") for p in asked] == [None, "n"]

    def test_a_page_that_fails_is_an_error_not_a_short_list(self):
        client = _client()
        answers = iter([_answer({"Orders": [], "NextToken": "n"}), _answer({"Message": "slow down"}, 429)])
        client._session = SimpleNamespace(get=lambda url, params=None: next(answers))

        with pytest.raises(APIError):
            client.order_status("1")

    def test_pages_without_an_end_are_an_error(self):
        client = _client(SimpleNamespace(get=lambda url, params=None: _answer({"Orders": [], "NextToken": "n"})))
        with pytest.raises(APIError, match="pages"):
            client.order_status("1")

    @pytest.mark.parametrize("position,qty", [
        ({"Quantity": "5", "LongShort": "Short"}, -5), ({"Quantity": "-5", "LongShort": "Short"}, -5),
        ({"Quantity": "5", "LongShort": "Long"}, 5)])
    def test_a_short_position_is_negative(self, position, qty):
        client = _client(SimpleNamespace(get=lambda url: _answer({"Positions": [{"Symbol": "AMD", **position}]})))
        assert client.get_open_positions() == {"AMD": {"qty": qty}}

    @pytest.mark.parametrize("said,side", [("SellShort", "sell"), ("BuyToCover", "buy"), ("Sell", "sell"), ("Buy", "buy")])
    def test_the_side_of_a_fill(self, said, side):
        server = TradeStationServer()
        client = _client(server)
        server.orders = [{"OrderID": "1", "Status": "FLL", "FilledPrice": "9", "Legs": [
            {"Symbol": "AMD", "BuyOrSell": said, "ExecQuantity": "5"}]}]
        assert [o["side"] for o in client.get_filled_orders("AMD")] == [side]


    def test_today_s_fills_come_before_older_ones(self):
        def fill(number, day):
            return {"OrderID": number, "Status": "FLL", "FilledPrice": "9", "ClosedDateTime": f"2026-10-{day}T15:00:00Z",
                    "Legs": [{"Symbol": "AMD", "BuyOrSell": "Sell", "ExecQuantity": "5"}]}
        answers = {"historicalorders": [fill("1", "05"), fill("2", "04")], "orders": [fill("3", "06")]}
        client = _client(SimpleNamespace(get=lambda url, params=None: _answer({"Orders": answers[url.rsplit("/", 1)[1]]})))

        assert [o["order_id"] for o in client.get_filled_orders("AMD", limit=2)] == ["3", "1"]


class TestSharedOrderRequests:
    """Threads that ask while a request runs share the next one."""

    @pytest.fixture
    def client(self):
        client = _client()
        client.running, client.go_on, client.count = threading.Event(), threading.Event(), 0

        def fetch(kind):
            client.count += 1
            number = client.count
            if number == 1:
                client.running.set()
                assert client.go_on.wait(5)
            return {"Orders": [], "number": number}
        client.fetch_orders = fetch
        return client

    def test_those_who_wait_share_one_request_that_began_after_they_asked(self, client):
        answers = []
        first = threading.Thread(target=lambda: client._todays_orders())
        first.start()
        assert client.running.wait(5)
        waiting = [threading.Thread(target=lambda: answers.append(client._todays_orders()["number"])) for _ in range(4)]
        for thread in waiting:
            thread.start()
        time.sleep(0.2)
        client.go_on.set()
        for thread in [first, *waiting]:
            thread.join(5)

        assert answers == [2, 2, 2, 2]

    def test_one_after_the_other_each_ask_anew(self, client):
        client.go_on.set()
        assert [client._todays_orders()["number"] for _ in range(3)] == [1, 2, 3]

    def test_those_who_wait_share_its_error_too(self, client):
        fetch, errors = client.fetch_orders, []

        def failing(kind):
            fetch(kind)
            raise ConnectionError
        client.fetch_orders = failing

        def ask():
            with pytest.raises(ConnectionError):
                client._todays_orders()
            errors.append(1)
        first = threading.Thread(target=ask)
        first.start()
        assert client.running.wait(5)
        waiting = [threading.Thread(target=ask) for _ in range(4)]
        for thread in waiting:
            thread.start()
        time.sleep(0.2)
        client.go_on.set()
        for thread in [first, *waiting]:
            thread.join(5)

        assert len(errors) == 5 and client.count == 2

    def test_after_an_error_the_next_one_asks_anew(self, client, mocker):
        client.go_on.set()
        client._todays_orders()
        client.fetch_orders = mocker.Mock(side_effect=ConnectionError)
        for _ in range(2):
            with pytest.raises(ConnectionError):
                client._todays_orders()
        assert client.fetch_orders.call_count == 2


@pytest.fixture
def file(tmp_path, monkeypatch):
    path = tmp_path / "accounts.json"

    def write(**sections):
        path.write_text(json.dumps(sections))
    write(sim=SIM, real=LIVE)
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", path)
    monkeypatch.setattr(config, "TRADESTATION_ACCOUNT_KEY", "OTHER")
    monkeypatch.setattr(config, "TRADESTATION_ENVIRONMENT", "live")
    monkeypatch.setitem(config._TRADESTATION_SESSION_TOKENS, "access_token", "token")
    return write


@pytest.fixture
def broker(mocker):
    client = mocker.patch(CLIENT).return_value
    client.list_accounts.return_value = [
        {"AccountID": "SIM1M", "AccountType": "Margin", "Status": "Active"},
        {"AccountID": "555", "AccountType": "Margin", "Status": "Active"},
        {"AccountID": "CASH", "AccountType": "Cash", "Status": "Active"},
        {"AccountID": "SHUT", "AccountType": "Margin", "Status": "Closed"}]
    return client


class TestAccounts:
    @pytest.mark.parametrize("name,environment,number", [("sim", "sim", "SIM1M"), ("real", "live", "555")])
    def test_the_section_picks_environment_and_account(self, file, broker, mocker, name, environment, number):
        from alpha_tech_tracker.trade_api.tradestation import client as module
        assert account_client(load_account(name)) is broker
        module.TradeStationAPIClient.assert_called_once_with(selected_account_key=number, environment=environment)

    @pytest.mark.parametrize("change,message", [
        ({"account_number": "NONE"}, "no such account_number"), ({"account_number": "CASH"}, "active margin account"),
        ({"account_number": "SHUT"}, "active margin account"), ({"account_number": "OTHER"}, "trade the same one"),
        ({"api_key": "x"}, "unknown: api_key"), ({"shared": "yes"}, "shared has to be true or false")])
    def test_refused(self, file, broker, change, message):
        file(sim={**SIM, **change})
        with pytest.raises(AccountError, match=message):
            account_client(load_account("sim"))

    def test_the_account_of_config_json_when_that_is_meant(self, file, broker, monkeypatch):
        monkeypatch.setattr(config, "TRADESTATION_ACCOUNT_KEY", "SIM1M")
        file(sim={**SIM, "shared": True})
        assert account_client(load_account("sim")) is broker

    @pytest.mark.parametrize("environment,refused", [("sim", True), ("live", False)])
    def test_the_account_config_json_leaves_to_the_client(self, file, broker, monkeypatch, environment, refused):
        """Without an account_key the engines there trade the first active one."""
        monkeypatch.setattr(config, "TRADESTATION_ACCOUNT_KEY", None)
        monkeypatch.setattr(config, "TRADESTATION_ENVIRONMENT", environment)
        if not refused:
            assert account_client(load_account("sim")) is broker
            return
        with pytest.raises(AccountError, match="trade the same one"):
            account_client(load_account("sim"))

    def test_shared_is_for_tradestation(self, file):
        file(sim={"broker": "alpaca", "live": False, "account_number": "1", "api_key": "k", "secret_key": "s", "shared": True})
        with pytest.raises(AccountError, match="unknown: shared"):
            load_account("sim")

    def test_without_a_login_no_browser_is_opened(self, file, broker, monkeypatch):
        monkeypatch.delitem(config._TRADESTATION_SESSION_TOKENS, "access_token")
        with pytest.raises(AccountError, match="tradestation_auth.py"):
            account_client(load_account("sim"))
        broker.authorize_session.assert_not_called()

    @pytest.mark.parametrize("code,kind", [("401", AccountError), ("429", AccountUnreachable), ("503", AccountUnreachable)])
    def test_no_answer(self, file, broker, code, kind):
        broker.list_accounts.side_effect = APIError(code, "secret text")
        with pytest.raises(AccountError, match=code) as error:
            account_client(load_account("sim"))
        assert type(error.value) is kind and "secret" not in str(error.value)

    def test_the_account_s_number_is_not_in_a_refusal(self, file, broker):
        file(sim={**SIM, "account_number": "NONE"})
        with pytest.raises(AccountError) as error:
            account_client(load_account("sim"))
        assert "NONE" not in str(error.value)


class TestStart:
    @pytest.fixture
    def start(self, file, broker, monkeypatch, mocker, tmp_path):
        for name in ("_load_config", "_daemon_stop", "_run_daemon"):
            mocker.patch.object(engine_cli, name)
        mocker.patch.object(engine_cli, "_read_pid", return_value=None)
        monkeypatch.setattr(config, "EXECUTION_BROKER", "tradestation")

        def main(*argv):
            monkeypatch.setattr("sys.argv", ["engine", "restart", *argv, "--log-file", str(tmp_path / "engine.log")])
            engine_cli.main()
            return engine_cli._run_daemon.call_args[0][0]
        return main

    @pytest.mark.parametrize("argv,message", [
        (["--live"], "needs --account"), (["--live", "--execution-broker", "tradestation"], "needs --account"),
        (["--account", "sim", "--live"], "is a paper account"), (["--account", "real"], "--live is missing")])
    def test_refused(self, start, argv, message):
        with pytest.raises(SystemExit, match=message):
            start("--strategy", "wave-setups", *argv)
        engine_cli._daemon_stop.assert_not_called()

    @pytest.mark.parametrize("argv", [["--account", "sim"], ["--account", "real", "--live"], ["--mock-trade-execution"],
                                      ["--execution-broker", "alpaca"]])
    def test_goes_ahead(self, start, argv):
        assert start("--strategy", "wave-setups", *argv).strategy == "wave-setups"

    def test_the_opening_range_engine_starts_as_before(self, start):
        assert start("--live").broker_account is None

    def test_the_high_growth_engine_stays_at_alpaca(self, start, mocker):
        from alpha_tech_tracker.op_momentum_strategy.cli import hgtp
        mocker.patch.object(hgtp, "name_the_account")
        mocker.patch.object(hgtp, "market_data")
        with pytest.raises(SystemExit, match="at Alpaca only"):
            start("--strategy", "high-growth-ticker-patterns", "--account", "sim")


class TestFiles:
    def _names(self, *argv):
        args = parse_args(["run", "--strategy", "wave-setups", *argv])
        return args.pid_file, args.wave_state_file, STRATEGIES["wave-setups"].log_file(args)

    def test_an_account_has_files_of_its_own(self):
        assert all("wave_strategy_engine_sim" in name for name in self._names("--account", "sim"))

    def test_a_mock_run_never_uses_the_files_of_the_engine_that_trades(self):
        mock = self._names("--account", "sim", "--mock-trade-execution")
        assert not set(mock) & set(self._names("--account", "sim"))

    def test_without_an_account_they_are_the_old_ones(self):
        pid, state, log = self._names()
        assert (pid, state) == (WAVE_PID_FILE, WAVE_STATE) and log.endswith(f"wave_strategy_engine_{date.today()}.log")

    def test_a_state_file_that_was_typed_is_kept(self):
        assert self._names("--account", "sim", "--wave-state-file", "/tmp/x.json")[1] == "/tmp/x.json"

    @pytest.mark.parametrize("mock,account", [(False, True), (True, False)])
    def test_the_runner_gets_the_account_and_the_prefix(self, file, mocker, tmp_path, mock, account):
        path = tmp_path / "monitor.json"
        path.write_text(json.dumps({"tickers": {"AMD": [{"setup": "drive long"}]}}))
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor.build_market_data_client")
        built = mocker.patch("alpha_tech_tracker.op_momentum_strategy.wave_strategy_runner.WaveStrategyRunner")
        args = parse_args(["run", "--strategy", "wave-setups", "--account", "sim", "--wave-config", str(path), "--workers", "0"]
                          + ["--mock-trade-execution"] * mock)
        args.broker_account = load_account("sim")

        wave_cli.build_wave_runner(args, None, mock)

        options = built.call_args[1]
        assert options["file_prefix"] == "wave_strategy_engine_sim" + ("_mock" if mock else "")
        assert options["account"] == (accounts.account_id(args.broker_account) if account else None)

    def test_parity_reads_a_named_engine_s_trades(self, tmp_path):
        (tmp_path / "wave_strategy_engine_sim_trades_2026-10-06.csv").write_text(
            "time,ticker,setup,action,price,shares,order,pnl,signal_price,slots\n"
            "2026-10-06T09:36:01-04:00,AMD,drive long,BUY,100.1,20,bar_close,,100,1\n")
        assert engine_parity(tmp_path, tmp_path)[2] == 1

    def test_parity_refuses_two_engines_in_one_folder(self, tmp_path):
        for name in ("wave_strategy_engine", "wave_strategy_engine_sim"):
            (tmp_path / f"{name}_trades_2026-10-06.csv").write_text("time,ticker\n")
        with pytest.raises(ValueError, match="several engines"):
            engine_parity(tmp_path, tmp_path)


def test_fetch_broker_pnl_of_a_named_account(file, tmp_path, monkeypatch, mocker, capsys):
    (tmp_path / "config.json").write_text(json.dumps({"tradestation": {"environment": "live", "account_key": "OTHER"}}))
    fetch = mocker.patch.object(pnl, "fetch_tradestation_daily_pnl", return_value={})
    monkeypatch.setattr("sys.argv", ["pnl", "--account", "sim", "--config", str(tmp_path / "config.json"),
                                     "--start", "2026-12-01", "--end", "2026-12-02"])
    pnl.main()

    assert fetch.call_args[0][0]["tradestation"] == {"environment": "sim", "account_key": "SIM1M"}
