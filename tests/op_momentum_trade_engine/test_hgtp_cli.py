"""--strategy high-growth-ticker-patterns: its flags, the checks before a start, and the engine it builds. No broker is called."""
import json
import os
import signal
import time

import pytest

import alpha_tech_tracker.op_momentum_strategy.accounts as accounts
import alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine as engine_cli
from alpha_tech_tracker.op_momentum_strategy.cli import hgtp
from alpha_tech_tracker.op_momentum_strategy.cli.args import WAVE_PID_FILE, parse_args
from alpha_tech_tracker.op_momentum_strategy.cli.daemon import _PID_FILE, _daemon_stop
from alpha_tech_tracker.op_momentum_strategy.cli.strategies import HGTP_STRATEGY, STRATEGIES, StartRefused
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import money_in_state

RULE = {"ticker": "BE", "rule": "gap_fade", "entry": "09:35", "params": {"gap_adr": 0.5}, "rank": 0.67}
BOOK = {"account": "book_paper", "capital": 30000, "slots": 3, "rules": [RULE]}
PAPER = {"broker": "alpaca", "live": False, "account_number": "PA1", "api_key": "k", "secret_key": "s"}
OPEN = {"account": hgtp.account_id(accounts.Account("book_paper", "alpaca", False, "PA1", "k", "s")), "positions": {
    "BE|gap_fade|2026-12-23T09:30:00-05:00": {"is_closed": False, "shares": 100, "entry_stock_price": "100.0"}}}


@pytest.fixture
def files(tmp_path, monkeypatch):
    """The config, accounts.json and the logs folder; .config(...) and .state(...) write new ones."""
    class Files:
        path = tmp_path / "book.json"

        def config(self, **changes):
            self.path.write_text(json.dumps({**BOOK, **changes}))
            return self

        def state(self, state):
            (tmp_path / "hgtp_engine_state.json").write_text(json.dumps(state))
            return self

    monkeypatch.setattr(hgtp, "_LOG_DIR", str(tmp_path))
    monkeypatch.setattr(accounts, "ACCOUNTS_FILE", tmp_path / "accounts.json")
    accounts.ACCOUNTS_FILE.write_text(json.dumps({"book_paper": PAPER, "book_live": {**PAPER, "live": True}}))
    return Files().config()


@pytest.fixture
def broker(mocker):
    client = mocker.Mock(**{"get_accounts.return_value": {"account_id": "PA1", "buying_power": 60000.0}})
    mocker.patch("alpha_tech_tracker.trade_api.alpaca_client.client.AlpacaAPIClient", return_value=client)
    return client


@pytest.fixture
def quotes(mocker):
    return mocker.patch.object(hgtp, "quote_client")


def _args(files, *extra, action="run"):
    args = parse_args([action, "--strategy", HGTP_STRATEGY, "--hgtp-config", str(files.path), *extra])
    args.broker_account = accounts.load_account("book_paper")
    return args


class TestArguments:
    def test_its_own_files(self, files):
        args = _args(files)
        assert os.path.basename(args.pid_file) == "hgtp_engine.pid"
        assert os.path.basename(STRATEGIES[HGTP_STRATEGY].log_file(args)).startswith("hgtp_engine_2")

    def test_mock_fills_have_files_of_their_own(self, files):
        args = _args(files, "--mock-trade-execution")
        assert os.path.basename(args.pid_file) == "hgtp_engine_mock.pid"
        assert os.path.basename(STRATEGIES[HGTP_STRATEGY].log_file(args)).startswith("hgtp_engine_mock_2")
        assert hgtp.state_file(args) != hgtp.state_file(_args(files))

    def test_a_pid_file_of_the_user(self, files):
        assert _args(files, "--pid-file", "x.pid").pid_file == "x.pid"

    @pytest.mark.parametrize("flags,name", [
        (["--capital", "5000"], "--capital"), (["--stop-pct", "0.15"], "--stop-pct"), (["--top", "3"], "--top"),
        (["--wave-balance", "20000"], "--wave-balance"), (["--replay-date", "2026-12-01"], "--replay-date"),
        (["--window", "M1", "09:30", "3"], "--window"), (["--daily-max-loss", "100"], "--daily-max-loss")])
    def test_a_flag_it_does_not_use_is_refused_also_with_its_default(self, files, capsys, flags, name):
        with pytest.raises(SystemExit):
            _args(files, *flags)
        assert f"does not use {name}" in capsys.readouterr().err

    def test_every_flag_it_uses(self, files):
        args = _args(files, "--live", "--account", "a", "--execution-broker", "alpaca", "--market-data-source",
                     "tradestation", "--feed", "sip", "--no-notify", "--log-file", "x", "--log-level", "INFO",
                     "--hgtp-capital", "9000", "--hgtp-slots", "2")
        assert (args.hgtp_capital, args.hgtp_slots) == (9000, 2)

    @pytest.mark.parametrize("strategy", [[], ["--strategy", "wave-setups"]])
    def test_its_flags_are_refused_elsewhere(self, capsys, strategy):
        with pytest.raises(SystemExit):
            parse_args(["run", *strategy, "--hgtp-slots", "3"])
        assert "--hgtp-* is for" in capsys.readouterr().err

    def test_the_wave_engine_goes_on_accepting_flags_it_ignores(self):
        args = parse_args(["start", "--strategy", "wave-setups", "--capital", "1000", "--top", "2"])
        assert args.pid_file == WAVE_PID_FILE

    def test_the_opening_range_engine_as_before(self):
        assert parse_args(["start"]).pid_file == _PID_FILE


class TestAccount:
    def test_the_config_names_it(self, files):
        args = _args(files)
        hgtp.name_the_account(args)
        assert args.account == "book_paper"

    def test_another_one_on_the_command_line(self, files):
        with pytest.raises(StartRefused, match="--account says other, the config book_paper"):
            hgtp.name_the_account(_args(files, "--account", "other"))

    def test_mock_fills_need_none(self, files):
        args = _args(files, "--mock-trade-execution")
        hgtp.name_the_account(args)
        assert args.account is None

    def test_a_broker_that_can_t_be_reached_is_asked_again(self, files, broker):
        answer, waits = broker.get_accounts.return_value, []
        broker.get_accounts.side_effect = [ConnectionError(), ConnectionError(), answer]
        assert accounts.reach_account(accounts.load_account("book_paper"), sleep=waits.append) is broker
        assert waits == [10, 10]

    def test_not_for_ever(self, files, broker):
        broker.get_accounts.side_effect, waits = ConnectionError(), []
        with pytest.raises(accounts.AccountUnreachable):
            accounts.reach_account(accounts.load_account("book_paper"), sleep=waits.append)
        assert len(waits) == 5

    @pytest.mark.parametrize("status,again", [(401, False), (403, False), (429, True), (500, True), (503, True)])
    def test_wrong_keys_are_not_asked_again(self, files, broker, status, again):
        broker.get_accounts.side_effect, waits = type("ApiError", (Exception,), {"status_code": status})(), []
        with pytest.raises(accounts.AccountError, match=str(status)):
            accounts.reach_account(accounts.load_account("book_paper"), sleep=waits.append)
        assert bool(waits) == again


class TestChecks:
    def test_all_is_well(self, files, broker, quotes):
        assert hgtp.check_start(_args(files), broker, quotes) is None

    @pytest.mark.parametrize("change,why", [
        (dict(capital=-1), "capital has to be"), (dict(exit={"mode": "moc"}), "moc is not built"),
        (dict(rules=[]), "none is live"), (dict(slot=3), "unknown slot")])
    def test_a_config_that_is_wrong(self, files, change, why):
        with pytest.raises(StartRefused, match=why):
            hgtp.name_the_account(_args(files.config(**change)))

    def test_no_config(self, files):
        files.path.unlink()
        with pytest.raises(StartRefused, match="there is no .*book.json"):
            hgtp.name_the_account(_args(files))

    def test_the_command_line_s_capital_and_slots(self, files):
        config = hgtp.book_config(_args(files, "--hgtp-capital", "9000", "--hgtp-slots", "2"))
        assert (config.capital, config.slots) == (9000, 2)

    def test_they_are_checked_like_the_file_s(self, files):
        with pytest.raises(StartRefused, match="slots has to be"):
            hgtp.book_config(_args(files, "--hgtp-slots", "0"))

    def test_too_little_money(self, files, broker, quotes):
        broker.get_accounts.return_value["buying_power"] = 26999.0
        with pytest.raises(StartRefused, match="well below the capital"):
            hgtp.check_start(_args(files), broker, quotes)
        broker.get_accounts.return_value["buying_power"] = 27001.0  # after a few losses
        assert hgtp.check_start(_args(files), broker, quotes) is None

    @pytest.mark.parametrize("money,enough", [(20000.0, True), (17000.0, False)])
    def test_the_money_in_open_positions_is_not_lacking(self, files, broker, quotes, money, enough):
        broker.get_accounts.return_value["buying_power"] = money
        assert (hgtp.check_start(_args(files.state(OPEN)), broker, quotes) is None) == enough

    def test_the_money_of_a_state(self):
        def position(**changes):
            return {"is_closed": False, "shares": 10, "entry_stock_price": "50.0", **changes}
        state = {"positions": {"A|x|t": position(), "B|x|t": position(is_closed=True)},
                 "orders_out": {"A|x|t": {"kind": "exit"}, "C|x|t": {"kind": "enter", "budget": "700.5"}}}
        assert money_in_state(state) == 1200.5 and money_in_state({}) == 0

    def test_the_same_name_for_another_account(self, files, broker, quotes):
        args = _args(files.state(OPEN))
        args.broker_account = accounts.Account("book_paper", "alpaca", False, "PA2", "k", "s")
        with pytest.raises(StartRefused, match="with BE open"):
            hgtp.check_start(args, broker, quotes)

    def test_no_market_data_client(self, files, mocker):
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor.build_market_data_client",
                     side_effect=RuntimeError("a key"))
        with pytest.raises(StartRefused, match=r"no market data client \(RuntimeError\)") as raised:
            hgtp.market_data(_args(files))
        assert "a key" not in str(raised.value)

    def test_no_quotes_of_all_exchanges(self, files, broker):
        with pytest.raises(StartRefused, match="no quotes of all exchanges"):
            hgtp.check_start(_args(files), broker, None)

    def test_open_positions_are_closed_all_the_same(self, files, broker):
        assert "no quotes" in hgtp.check_start(_args(files.state(OPEN)), broker, None)

    def test_a_state_file_of_another_account(self, files, broker, quotes):
        with pytest.raises(StartRefused, match="is of account other, with BE open"):
            hgtp.check_start(_args(files.state({**OPEN, "account": "other"})), broker, quotes)

    @pytest.mark.parametrize("state", [{"account": "other"}, [], "x"])
    def test_a_state_file_with_nothing_open(self, files, broker, quotes, state):
        assert hgtp.check_start(_args(files.state(state)), broker, quotes) is None

    def test_the_quotes_are_tradestation_s_whatever_the_feed(self, mocker):
        build = mocker.patch.object(hgtp, "_build_sip_quote_client")
        assert hgtp.quote_client() is build.return_value and build.call_args[0][0].feed == "iex"


class TestEngine:
    """main() with nothing started or stopped for real."""

    @pytest.fixture
    def main(self, files, broker, quotes, mocker, monkeypatch, tmp_path):
        for name in ("_load_config", "_daemon_stop", "_run_daemon", "_run_foreground", "_notify"):
            mocker.patch.object(engine_cli, name)
        mocker.patch.object(engine_cli, "_read_pid", return_value=None)
        mocker.patch.object(hgtp, "market_data")

        def main(action, *argv):
            monkeypatch.setattr("sys.argv", ["engine", action, "--strategy", HGTP_STRATEGY, "--hgtp-config",
                                             str(files.path), "--log-file", str(tmp_path / "x.log"), *argv])
            engine_cli.main()
        return main

    def test_the_account_reaches_the_engine(self, main):
        main("start")
        assert engine_cli._run_daemon.call_args[0][0].broker_account.name == "book_paper"
        engine_cli._notify.assert_not_called()

    @pytest.mark.parametrize("action", ["run", "start", "restart"])
    @pytest.mark.parametrize("change,argv,why", [
        ({"account": "book_live"}, [], "--live is missing"), ({}, ["--live"], "is a paper account"),
        ({"account": "nobody"}, [], "no account nobody"), ({"capital": 70000}, [], "well below the capital")])
    def test_a_refused_start_touches_nothing_and_is_alerted(self, main, files, action, change, argv, why):
        files.config(**change)
        with pytest.raises(SystemExit, match=why):
            main(action, *argv)
        for name in ("_daemon_stop", "_run_daemon", "_run_foreground"):
            getattr(engine_cli, name).assert_not_called()
        (message,), _ = engine_cli._notify.call_args
        assert f"high-growth engine did not start ({action})" in message and why in message

    @pytest.mark.parametrize("mock", [[], ["--mock-trade-execution"]])
    def test_without_market_data_the_running_engine_goes_on(self, main, mock):
        hgtp.market_data.side_effect = StartRefused("no market data client")
        with pytest.raises(SystemExit, match="no market data client"):
            main("restart", *mock)
        engine_cli._daemon_stop.assert_not_called()

    def test_mock_fills_ask_no_broker(self, main, broker, quotes):
        main("start", "--mock-trade-execution")
        assert engine_cli._run_daemon.called and not broker.get_accounts.called and not quotes.called

    def test_stop_waits_for_an_order(self, main):
        with pytest.raises(SystemExit):
            main("stop")
        assert engine_cli._daemon_stop.call_args[0][2] == 240

    def test_the_other_engines_start_when_this_one_is_broken(self, mocker, monkeypatch):
        monkeypatch.setitem(__import__("sys").modules, "alpha_tech_tracker.op_momentum_strategy.cli.hgtp", None)
        monkeypatch.delattr("alpha_tech_tracker.op_momentum_strategy.cli.hgtp")
        assert engine_cli._why_not_start(parse_args(["run", "--mock-trade-execution"])) is None


class TestRun:
    @pytest.fixture
    def args(self, files):
        args = _args(files)
        args.broker_account = accounts.load_account("book_paper")
        return args

    @pytest.fixture
    def runner(self, broker, quotes, mocker):
        mocker.patch.object(hgtp, "_notify")
        return mocker.patch.object(hgtp, "build_hgtp_runner").return_value

    def test_what_it_builds(self, files, mocker, tmp_path):
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor.build_market_data_client")
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.strategies.history.AlpacaBars")
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.journal.EarningsTags")
        client = mocker.Mock()
        runner = hgtp.build_hgtp_runner(_args(files.config(max_shares=1)), client, "no quotes")
        assert (runner.parallel_orders, runner.exit_mode, runner.mock, runner.client) == (True, "timed", False, client)
        assert (runner.sizing.capital, runner.sizing.slots, runner.sizing.max_shares) == (30000, 3, 1)
        assert runner.after_close.total_seconds() == 900 and runner.account == OPEN["account"]
        assert runner.file_prefix == "hgtp_engine" and runner.state_file == tmp_path / "hgtp_engine_state.json"
        assert runner.checks.refusal("BE", 1) == "no quotes"
        assert runner.strategy.official_closes is not None

    def test_a_mock_engine(self, files, mocker, tmp_path):
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor.build_market_data_client")
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.strategies.history.AlpacaBars")
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.journal.EarningsTags")
        runner = hgtp.build_hgtp_runner(_args(files, "--mock-trade-execution"))
        assert (runner.mock, runner.account, runner.file_prefix) == (True, "mock", "hgtp_engine_mock")
        assert runner.state_file == tmp_path / "hgtp_engine_mock_state.json"

    def test_one_session(self, args, runner, broker):
        hgtp.run_hgtp_engine(args)
        runner.run.assert_called_once()
        assert hgtp.build_hgtp_runner.call_args[0] == (args, broker, None)
        hgtp._notify.assert_not_called()

    def test_never_two(self, args, runner, files):
        with hgtp._only_engine(hgtp.state_file(args)):
            with pytest.raises(StartRefused):
                hgtp.run_hgtp_engine(args)
            hgtp.run_hgtp_engine(_args(files, "--mock-trade-execution"))  # this one trades nothing
        assert "another high-growth engine is running" in hgtp._notify.call_args[0][0]
        hgtp.run_hgtp_engine(args)
        assert runner.run.call_count == 2

    def test_an_error_is_alerted_without_its_text(self, args, runner):
        runner.run.side_effect = ValueError("maybe a key")
        with pytest.raises(ValueError):
            hgtp.run_hgtp_engine(args)
        hgtp._notify.assert_called_once_with("high-growth engine STOPPED (ValueError, see the log)")

    def test_no_entries_while_it_only_closes(self, args, runner, files, quotes, broker):
        files.state(OPEN)
        quotes.return_value = None
        hgtp.run_hgtp_engine(args)
        assert "no quotes" in hgtp.build_hgtp_runner.call_args[0][2]
        assert "no entries today" in hgtp._notify.call_args[0][0]

    def test_sigterm_ends_it_quietly(self, args, runner):
        before = signal.getsignal(signal.SIGTERM)
        runner.run.side_effect = lambda: os.kill(os.getpid(), signal.SIGTERM) or time.sleep(1)
        hgtp.run_hgtp_engine(args)
        hgtp._notify.assert_not_called()
        assert signal.getsignal(signal.SIGTERM) is before


def test_stop_waits_as_long_as_it_is_told(mocker, tmp_path):
    daemon = "alpha_tech_tracker.op_momentum_strategy.cli.daemon."
    mocker.patch(daemon + "_read_pid", return_value=123)
    mocker.patch(daemon + "_is_running", return_value=True)
    kill, sleep = mocker.patch(daemon + "os.kill"), mocker.patch(daemon + "time.sleep")
    _daemon_stop(str(tmp_path / "pid"), "log")
    assert sleep.call_count == 20 and kill.call_args[0] == (123, signal.SIGKILL)
    _daemon_stop(str(tmp_path / "pid"), "log", 240)
    assert sleep.call_count == 20 + 480
