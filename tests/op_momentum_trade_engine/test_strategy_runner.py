"""The shared runner with a second, tiny strategy: buy at 10:00, sell at the close. The wave engine's own tests cover the
order, retry and late-fill code both share."""

import csv
import json
import threading
from datetime import date, datetime, time, timedelta
from decimal import Decimal

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.strategies import runner as runner_module
from alpha_tech_tracker.op_momentum_strategy.strategies.base import Report, Universe
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import StrategyRunner
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import BAR_CLOSE, ENTER, EXIT, MOC, STOP, Intent
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET

DAY, HALF_DAY = date(2026, 12, 1), date(2026, 12, 24)


def _at(text, day=DAY):
    return ET.localize(datetime.combine(day, time.fromisoformat(text)))


class TenToClose:
    """Buys every ticker at the close of its 09:55 bar, at the latest 30 seconds after 10:00; sells at close_orders_at."""

    def __init__(self, *tickers, read=()):
        self._universe = Universe(tickers, read, history_days=7)
        self.open, self.asked, self.refused, self.reports, self.bars, self.late = {}, [], {}, [], [], []

    def universe(self):
        return self._universe

    def start_session(self, context):
        self.context = context
        self.history = {t: len(frame) for t, frame in context.bars.items()}

    def on_bar(self, ticker, bar):
        self.bars.append((ticker, f"{bar['time']:%H:%M}"))
        assert bar["time"] in self.context.bars[ticker].index
        if bar["time"].time() != time(9, 55) or ticker in self._universe.read:
            return
        if self.context.now() > bar["time"] + timedelta(minutes=5, seconds=30):
            self.late.append(ticker)
            return
        self.asked.append(ticker)
        heard = len(self.reports)
        why = self.sink(Intent(ENTER, f"BUY {ticker}", "BUY", ticker=ticker, setup="ten", price=bar["close"],
                               order=BAR_CLOSE, side=1, stop=bar["close"] * 0.9, entry_time=bar["time"]))
        assert len(self.reports) == heard, "a report came before the call returned"
        if why:
            self.refused[ticker] = why

    def on_time(self, now):
        if now.time() >= self.context.close_orders_at:
            for ticker in list(self.open):
                self._sell(ticker, MOC)

    def _sell(self, ticker, order):
        entry_time = self.open.pop(ticker)
        self.sink(Intent(EXIT, f"SELL {ticker}", "SELL", ticker=ticker, setup="ten", order=order,
                         price=float(self.context.bars[ticker]["close"].iloc[-1]), entry_time=entry_time))

    def on_report(self, report):
        self.reports.append(report)
        if report.kind == "filled":
            self.open[report.ticker] = datetime.fromisoformat(report.key.split("|")[2])

    def state(self):
        return {"open": {t: at.isoformat() for t, at in self.open.items()}, "asked": self.asked}

    def restore(self, state):
        self.open = {t: datetime.fromisoformat(at) for t, at in state["open"].items()}
        self.asked = list(state["asked"])


def _frame(times, price=100.0, day=DAY):
    index = pd.DatetimeIndex([_at(t, day) for t in times], tz=ET)
    return pd.DataFrame({c: price for c in ("Open", "High", "Low", "Close")}, index=index)


class _Market:
    def __init__(self, history=None):
        self.history = history or {}

    def warmup(self, tickers, start, end):
        self.asked = (tickers, start, end)
        return self.history


class Engine:
    """A runner whose clock and bars the test moves."""

    def __init__(self, tmp_path, strategy, now="09:00", day=DAY, history=None, **options):
        self.day, self.clock, self.notes, self.market = day, _at(now, day), [], _Market(history)
        options = {"capital": 30_000, "slots": 3, **options}
        self.strategy = strategy
        self.runner = StrategyRunner(strategy, self.market, state_file=tmp_path / "state.json", trades_dir=tmp_path,
                                     notify=self.notes.append, now=lambda: self.clock, **options)
        self.path = tmp_path / f"strategy_engine_trades_{day}.csv"

    def start(self):
        self.runner.prepare()
        return self

    def bar(self, ticker, start, close=100.0, low=None):
        self.clock = max(self.clock, _at(start, self.day) + timedelta(minutes=5))
        self.runner._on_bar(ticker, dict(time=_at(start, self.day), open=close, high=close, low=low or close, close=close))
        return self

    def tick(self, at):
        self.clock = _at(at, self.day)
        self.runner.tick()
        return self

    def rows(self):
        with open(self.path, newline="") as handle:
            return [(r["ticker"], r["action"], r["price"], r["shares"], r["order"], r["pnl"])
                    for r in csv.DictReader(handle)]


@pytest.fixture
def broker(mocker):
    """A client whose entry orders fill at 100.5 unless the test says otherwise."""
    place = mocker.patch.object(runner_module, "place_stock_order", side_effect=lambda client, ticker, shares, action, **_: {
        "order_id": f"o-{ticker}", "total_filled_qty": shares, "avg_fill_price": 100.5})
    client = mocker.Mock(place=place)
    client.get_open_positions.return_value = {}
    return client


def test_a_whole_mock_day(tmp_path):
    engine = Engine(tmp_path, TenToClose("AAA")).start()

    engine.bar("AAA", "09:30").bar("AAA", "09:55", 99.0).tick("10:01").bar("AAA", "15:50", 101.0).tick("15:55")
    engine.clock = _at("16:05")
    engine.runner.finish()

    assert engine.rows() == [("AAA", "BUY", "99.0000", "101", "bar_close", ""), ("AAA", "SELL", "101.0000", "101", "moc", "202.00")]
    assert [(r.kind, r.shares, r.price) for r in engine.strategy.reports] == [("filled", 101, 99.0), ("closed", 101, 101.0)]
    assert engine.notes[-1] == "[strategy engine] 2026-12-01 strategy engine: 1 trades closed, $+202.00"


def test_run_from_before_the_open_to_after_the_close(tmp_path, mocker):
    engine = Engine(tmp_path, TenToClose("AAA"), now="15:50")
    feed = mocker.patch.object(engine.runner, "feed")
    feed.session_bars.return_value = {"AAA": _frame([])}
    feed.backfill = None
    mocker.patch.object(runner_module.time_module, "sleep",
                        side_effect=lambda s: setattr(engine, "clock", engine.clock + timedelta(minutes=1)))

    engine.runner.run()

    assert engine.notes[0].endswith("started for 2026-12-01 (mock): 1 tickers, $30,000 in 3 slots of $10,000")
    assert engine.clock == _at("16:05") and feed.stop.called


def test_the_strategy_declares_its_history_and_sees_only_earlier_sessions_at_the_start(tmp_path):
    earlier = _frame(["15:50", "15:55"], day=date(2026, 11, 30))
    engine = Engine(tmp_path, TenToClose("AAA", read=("QQQ",)), now="09:40",
                    history={"AAA": pd.concat([earlier, _frame(["09:30", "09:35"])]), "QQQ": earlier}).start()

    tickers, start, end = engine.market.asked
    assert (list(tickers), end - start) == (["AAA", "QQQ"], timedelta(days=7))
    assert engine.strategy.history == {"AAA": 2, "QQQ": 2}
    assert engine.strategy.bars == [("AAA", "09:30"), ("AAA", "09:35")]


@pytest.mark.parametrize("day,close_time,orders_at,half_day", [
    (DAY, time(16), time(15, 55), False), (HALF_DAY, time(13), time(12, 55), True)])
def test_the_sessions_times(tmp_path, day, close_time, orders_at, half_day):
    engine = Engine(tmp_path, TenToClose("AAA"), day=day).start()
    context = engine.strategy.context
    assert (context.close_time, context.close_orders_at, context.half_day) == (close_time, orders_at, half_day)
    assert engine.runner.session_end == (datetime.combine(day, close_time) + timedelta(minutes=5)).time()


def test_a_refused_entry_comes_back_at_once(tmp_path):
    engine = Engine(tmp_path, TenToClose("A", "B", "C", "D"), slots=2, capital=2_000).start()

    engine.bar("A", "09:55", 1_001.0).bar("B", "09:55").bar("C", "09:55").bar("D", "09:55")

    assert engine.strategy.refused == {"A": "one share costs more than a slot ($1,000)", "D": "all 2 slots in use"}
    assert [r.ticker for r in engine.strategy.reports] == ["B", "C"]
    assert any("NOT TRADED A" in n for n in engine.notes)


def test_a_ticker_that_is_only_read_cannot_be_traded(tmp_path):
    engine = Engine(tmp_path, TenToClose("AAA", read=("QQQ",))).start()
    with pytest.raises(ValueError, match="QQQ is not a ticker"):
        engine.runner._on_intent(Intent(ENTER, "BUY", "BUY", ticker="QQQ", setup="x", price=1.0, side=1,
                                        entry_time=_at("09:30")))


def test_a_restart_carries_on_and_replays_only_the_missed_bars(tmp_path):
    first = Engine(tmp_path, TenToClose("AAA", "BBB")).start().bar("AAA", "09:50").bar("AAA", "09:55")
    first.runner.finish(session_over=False)
    history = {"AAA": _frame(["09:50", "09:55", "10:00"]), "BBB": _frame(["09:55"])}

    again = Engine(tmp_path, TenToClose("AAA", "BBB"), now="10:07", history=history).start()

    assert again.strategy.bars == [("BBB", "09:55"), ("AAA", "10:00")]
    assert again.strategy.late == ["BBB"], "an entry whose time has passed is not traded"
    assert [p.ticker for p in again.runner.open_positions()] == ["AAA"]
    again.tick("15:55")
    assert again.rows()[-1][:2] == ("AAA", "SELL")


def test_yesterdays_state_is_not_restored_and_its_positions_are_named(tmp_path):
    Engine(tmp_path, TenToClose("AAA")).start().bar("AAA", "09:55").runner.finish(session_over=False)

    again = Engine(tmp_path, TenToClose("AAA"), day=date(2026, 12, 2)).start()

    assert again.strategy.asked == [] and again.runner.open_positions() == []
    assert any("still open in the state file" in n and "AAA x100" in n for n in again.notes)


def test_what_the_strategy_does_on_the_clock_is_saved(tmp_path):
    engine = Engine(tmp_path, TenToClose("AAA")).start().bar("AAA", "09:55").tick("15:55")
    state = json.loads(engine.runner.state_file.read_text())
    assert state["strategy"]["open"] == {} and all(p["is_closed"] for p in state["positions"].values())


def test_a_ticker_without_history(tmp_path):
    empty = _frame([]).rename(columns=str.lower)
    engine = Engine(tmp_path, TenToClose("AAA"), now="09:40", history={"AAA": empty}).start()
    assert list(engine.runner.bars["AAA"]["close"]) == []
    engine.bar("AAA", "09:35")
    assert engine.strategy.bars == [("AAA", "09:35")]


def _late(*times, **options):
    return _frame(times, **options).rename(columns=str.lower)


def test_late_bars_reach_the_strategy_in_the_order_of_their_time(tmp_path):
    engine = Engine(tmp_path, TenToClose("AAA", "BBB")).start().bar("AAA", "09:30").bar("AAA", "09:45")
    engine.runner._merge_backfill(_at("09:35"), {"BBB": _late("09:30", "09:40"), "AAA": _late("09:30", "09:35", "09:50")})
    assert engine.strategy.bars[2:] == [("BBB", "09:30"), ("AAA", "09:35"), ("BBB", "09:40"), ("AAA", "09:50")]
    assert [f"{t:%H:%M}" for t in engine.runner.bars["AAA"].index] == ["09:30", "09:35", "09:45", "09:50"]


def test_no_bars_after_an_early_close(tmp_path):
    history = {"AAA": pd.concat([_frame(["12:55", "13:00"], day=date(2026, 11, 27)), _frame(["12:55", "13:00"], day=HALF_DAY)])}
    engine = Engine(tmp_path, TenToClose("AAA"), now="13:10", day=HALF_DAY, history=history).start()
    engine.runner._merge_backfill(_at("13:00", HALF_DAY), {"AAA": _late("13:05", day=HALF_DAY)})
    assert engine.strategy.history == {"AAA": 1} and engine.strategy.bars == [("AAA", "12:55")]


def _entry(ticker="AAA", side=1, at="09:55", price=100.0):
    return Intent(ENTER, f"ENTER {ticker}", "BUY" if side == 1 else "SHORT", ticker=ticker, setup="ten", price=price,
                  side=side, entry_time=at and _at(at))


@pytest.mark.parametrize("wrong", [dict(side=None), dict(side=0), dict(at=None)])
def test_an_entry_without_side_or_time_is_an_error(tmp_path, wrong):
    engine = Engine(tmp_path, TenToClose("AAA")).start().bar("AAA", "09:30")
    with pytest.raises(ValueError, match="needs a side"):
        engine.runner._on_intent(_entry(**wrong))


def test_an_entry_is_sent_once_and_only_while_the_market_is_open(tmp_path):
    engine = Engine(tmp_path, TenToClose("AAA", "BBB")).start()
    send = engine.runner._on_intent
    assert send(_entry()) == "the market is closed"
    engine.tick("10:00")
    assert send(_entry()) is None
    assert send(_entry()) == "this entry was already sent"
    engine.clock = _at("16:00")
    assert send(_entry("BBB")) == "the market is closed"
    engine.clock = _at("15:59")
    engine.runner.finish()
    assert send(_entry("BBB")) == "the market is closed"


def test_a_position_that_stays_open_is_not_closed_at_the_end(tmp_path, mocker):
    engine = Engine(tmp_path, TenToClose("AAA", "BBB")).start().bar("AAA", "09:55").bar("BBB", "09:55")
    mocker.patch.object(engine.runner, "_stays_open", side_effect=lambda key, pos: pos.ticker == "BBB")
    engine.runner.finish()
    assert [p.ticker for p in engine.runner.open_positions()] == ["BBB"]


class TestLive:
    def test_fills_and_the_broker_s_price_are_reported(self, tmp_path, broker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().bar("AAA", "09:55")
        assert engine.strategy.reports == [Report("filled", f"AAA|ten|{_at('09:55').isoformat()}", "AAA", "ten", 100, 100.5)]
        assert engine.runner.open_positions()[0].hard_stop_price == Decimal("90.0")

    @pytest.mark.parametrize("answer,unconfirmed", [
        ({"order_id": "o", "total_filled_qty": 0}, False),
        ({"order_id": "o", "total_filled_qty": 0, "still_working": True}, True),
        (RuntimeError("refused"), False)])
    def test_an_entry_that_failed(self, tmp_path, broker, answer, unconfirmed):
        broker.place.side_effect = [answer]
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().bar("AAA", "09:55")
        report, = engine.strategy.reports
        assert (report.kind, report.unconfirmed) == ("entry_failed", unconfirmed)
        assert engine.strategy.refused == {} and engine.runner._slots_in_use() == 0

    def test_a_slow_order_does_not_hold_up_the_others_and_keeps_its_slot(self, tmp_path, broker, mocker):
        release = threading.Event()

        def place(client, ticker, shares, action, **_):
            if ticker == "AAA":
                release.wait(5)
            return {"order_id": ticker, "total_filled_qty": shares, "avg_fill_price": 100.0}

        broker.place.side_effect = place
        engine = Engine(tmp_path, TenToClose("AAA", "BBB", "CCC"), slots=2, mock=False, execution_client=broker,
                        parallel_orders=True).start()
        try:
            engine.bar("AAA", "09:55").bar("BBB", "09:55").bar("CCC", "09:55")
            assert engine.strategy.refused == {"CCC": "all 2 slots in use"}
        finally:
            engine.runner.order_lanes["BBB"].submit(lambda: None).result(5)
            before = [r.ticker for r in engine.strategy.reports]
            release.set()
        engine.clock = _at("16:05")
        closed = mocker.patch.object(engine.runner.position_monitor, "_close_stock_position")
        engine.runner.finish()  # waits for the order that is still out; an order for the open ones would wait for the next open
        assert before == ["BBB"]
        assert sorted((r.kind, r.ticker) for r in engine.strategy.reports) == [("filled", "AAA"), ("filled", "BBB")]
        assert not closed.called and len([n for n in engine.notes if "STILL OPEN" in n]) == 2

    def test_a_close_that_fails_and_then_works(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().bar("AAA", "09:55")
        worked = iter([False, True])

        def close(pos, reason, **_):
            pos.close_order_failed = not next(worked)
            pos.exit_fill_price = None if pos.close_order_failed else Decimal("101")

        mocker.patch.object(engine.runner.position_monitor, "_close_stock_position", side_effect=close)
        engine.clock = _at("10:05")
        engine.strategy._sell("AAA", STOP)
        assert engine.runner._slots_in_use() == 1, "the broker still holds it"
        engine.bar("AAA", "10:05")
        assert [r.kind for r in engine.strategy.reports] == ["filled", "close_failed", "closed"]

    def test_the_broker_is_only_checked_for_the_traded_tickers(self, tmp_path, broker):
        broker.get_open_positions.return_value = {"QQQ": {"qty": 5}, "AAA": {"qty": 7}}
        engine = Engine(tmp_path, TenToClose("AAA", read=("QQQ",)), mock=False, execution_client=broker).start()
        note, = [n for n in engine.notes if "NOT FLAT" in n]
        assert "AAA +7" in note and "QQQ" not in note

    def test_a_slot_stays_taken_while_its_close_is_out(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker, parallel_orders=True).start()
        engine.bar("AAA", "09:55").runner.drain_orders()
        started, release = threading.Event(), threading.Event()
        mocker.patch.object(engine.runner.position_monitor, "_close_stock_position",
                            side_effect=lambda *a, **k: (started.set(), release.wait(5)))
        engine.strategy._sell("AAA", STOP)
        assert started.wait(5)
        during = engine.runner._slots_in_use()
        release.set()
        engine.runner.drain_orders()
        assert (during, engine.runner._slots_in_use()) == (1, 0)

    def test_a_short_entry(self, tmp_path, broker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().tick("10:00")
        assert engine.runner._on_intent(_entry(side=-1)) is None
        assert broker.place.call_args[0][3] == "SELL_SHORT"
        assert [p.signal for p in engine.runner.open_positions()] == ["BEARISH"]

    @pytest.mark.parametrize("outcome,then", [
        (runner_module.EXIT_FILLED, ("closed", 99.0)), (runner_module.EXIT_UNFILLED, ("close_failed", None))])
    def test_an_exit_that_works_on_is_reported_when_it_is_over(self, tmp_path, broker, mocker, outcome, then):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().bar("AAA", "09:55")
        monitor = engine.runner.position_monitor

        def settle(pos):
            pos.exit_fill_pending, pos.exit_fill_price = False, Decimal("99")
            pos.close_order_failed = outcome == runner_module.EXIT_UNFILLED
            return outcome

        mocker.patch.object(monitor, "_close_stock_position", side_effect=lambda pos, *a, **k: setattr(
            pos, "exit_fill_pending", True))
        engine.clock = _at("10:05")
        engine.strategy._sell("AAA", STOP)
        assert [r.kind for r in engine.strategy.reports] == ["filled"] and engine.runner._slots_in_use() == 1

        mocker.patch.object(monitor, "settle_pending_exit", side_effect=settle)
        mocker.patch.object(engine.runner, "_retry_failed_closes")
        engine.bar("AAA", "10:05")
        assert [(r.kind, r.price) for r in engine.strategy.reports[1:]] == [then]

    def test_reports_come_in_the_order_things_happened(self, tmp_path, broker):
        engine = Engine(tmp_path, TenToClose("AAA", "BBB"), mock=False, execution_client=broker).start().tick("10:00")
        engine.runner._call(lambda: [engine.runner._on_intent(_entry(t)) for t in ("AAA", "BBB")])
        assert [r.ticker for r in engine.strategy.reports] == ["AAA", "BBB"]

    @pytest.mark.parametrize("filled", [100, 0])
    def test_what_a_report_changed_is_saved(self, tmp_path, broker, filled):
        broker.place.side_effect = [{"order_id": "o", "total_filled_qty": filled, "avg_fill_price": 100.0}]
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().tick("10:00")
        engine.runner._on_intent(_entry())
        state = json.loads(engine.runner.state_file.read_text())
        assert (len(state["strategy"]["open"]), len(state["positions"])) == ((1, 1) if filled else (0, 0))
        assert state["reports"] == state["orders_out"] == []

    def _crash(self, tmp_path, broker, **patches):
        """The engine dies inside on_bar; a new one starts from the files it left."""
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start()
        for name, effect in patches.items():
            setattr(engine.strategy if name == "on_report" else broker.place, "side_effect" if name == "place" else name, effect)
        with pytest.raises(KeyboardInterrupt):
            engine.bar("AAA", "09:55")
        history = {"AAA": _frame(["09:55"])}
        return Engine(tmp_path, TenToClose("AAA"), now="10:00", history=history, mock=False, execution_client=broker).start()

    def test_a_fill_not_yet_reported_at_a_crash_is_reported_after_the_restart(self, tmp_path, broker):
        def die(*_):
            raise KeyboardInterrupt

        again = self._crash(tmp_path, broker, on_report=die)
        assert [(r.kind, r.ticker, r.shares) for r in again.strategy.reports] == [("filled", "AAA", 100)]
        assert again.strategy.bars == [("AAA", "09:55")]
        assert broker.place.call_count == 1, "not bought again"
        again.tick("15:55")
        assert again.runner.open_positions() == []

    def test_a_bar_that_comes_again_finds_the_other_tickers_bars(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA", "BBB"), mock=False, execution_client=broker).start().bar("BBB", "09:30")
        mocker.patch.object(engine.strategy, "on_bar", autospec=True, side_effect=KeyboardInterrupt)
        with pytest.raises(KeyboardInterrupt):
            engine.bar("AAA", "09:30")
        engine.runner.finish(session_over=False)
        strategy, there = TenToClose("AAA", "BBB"), []
        mocker.patch.object(strategy, "on_bar", autospec=True, side_effect=lambda ticker, bar: there.append(
            (ticker, len(strategy.context.bars["BBB"]))))
        Engine(tmp_path, strategy, now="09:36", history={t: _frame(["09:30"]) for t in ("AAA", "BBB")}, mock=False,
               execution_client=broker).start()
        assert there == [("AAA", 1)]

    def test_a_late_bar_comes_again_too(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().bar("AAA", "09:45")
        mocker.patch.object(engine.strategy, "on_bar", autospec=True, side_effect=[None, KeyboardInterrupt])
        with pytest.raises(KeyboardInterrupt):
            engine.runner._merge_backfill(_at("09:30"), {"AAA": _late("09:30", "09:35", "09:40")})
        engine.runner._save_state()
        again = Engine(tmp_path, TenToClose("AAA"), now="09:52", history={"AAA": _frame(["09:30", "09:35", "09:40", "09:45"])},
                       mock=False, execution_client=broker).start()
        assert again.strategy.bars == [("AAA", "09:35"), ("AAA", "09:40")]
        assert json.loads(again.runner.state_file.read_text())["bars_late"] == []

    def test_a_stop_while_a_report_is_handled(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start()
        mocker.patch.object(engine.strategy, "on_report", autospec=True, side_effect=KeyboardInterrupt)
        with pytest.raises(KeyboardInterrupt):
            engine.bar("AAA", "09:55")
        engine.runner.finish(session_over=False)  # as run() does on SIGTERM
        again = Engine(tmp_path, TenToClose("AAA"), now="10:00", history={"AAA": _frame(["09:55"])}, mock=False,
                       execution_client=broker).start()
        assert [r.kind for r in again.strategy.reports] == ["filled"] and list(again.strategy.open) == ["AAA"]

    def test_an_entry_is_not_sent_when_the_state_can_t_be_saved(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().tick("10:00")
        mocker.patch.object(engine.strategy, "state", side_effect=[KeyError("x"), {}])
        engine.runner._on_intent(_entry())
        assert [r.kind for r in engine.strategy.reports] == ["entry_failed"]
        assert engine.runner._slots_in_use() == 0 and not broker.place.called

    def test_a_crash_while_the_order_is_out(self, tmp_path, broker):
        again = self._crash(tmp_path, broker, place=KeyboardInterrupt)
        assert [(r.kind, r.unconfirmed) for r in again.strategy.reports] == [("entry_failed", True)]
        assert any("ENTRY UNCONFIRMED AAA | ten: the engine stopped" in n for n in again.notes)
        assert again.strategy.bars == [("AAA", "09:55")], "the bar it was working on comes again"
        assert again.strategy.refused == {"AAA": "this entry was already sent"} and broker.place.call_count == 1

    def test_errors_in_the_strategy_don_t_stop_the_closes(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA", "BBB"), mock=False, execution_client=broker).start()
        engine.bar("AAA", "09:55").bar("BBB", "09:55")
        mocker.patch.object(engine.strategy, "on_report", autospec=True, side_effect=RuntimeError("report"))
        mocker.patch.object(engine.strategy, "on_time", autospec=True, side_effect=RuntimeError("time"))
        mocker.patch.object(engine.runner.position_monitor, "_close_stock_position",
                            side_effect=lambda pos, reason, **_: setattr(pos, "close_order_failed", False))
        engine.tick("15:59")
        engine.runner.finish()
        assert engine.runner.open_positions() == []
        assert {n.split("ENGINE ERROR in ")[1].split(",")[0] for n in engine.notes if "ENGINE ERROR" in n} == {
            "the strategy's on_report", "the strategy's on_time"}

    def test_a_fill_is_reported_when_the_call_that_sent_it_raised(self, tmp_path, broker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().tick("10:00")

        def on_time(now):
            engine.runner._on_intent(_entry())
            raise RuntimeError

        engine.runner._call(on_time, None)
        assert [r.kind for r in engine.strategy.reports] == ["filled"]

    def test_an_error_in_the_strategy_is_alerted_and_the_day_goes_on(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start()
        mocker.patch.object(engine.strategy, "on_bar", autospec=True, side_effect=[KeyError("x"), None])
        engine.bar("AAA", "09:30").bar("AAA", "09:35")
        assert sum("ENGINE ERROR in the strategy's on_bar" in n for n in engine.notes) == 1
        assert engine.strategy.on_bar.call_count == 2


def test_a_state_file_is_needed(tmp_path):
    with pytest.raises(ValueError, match="state file"):
        StrategyRunner(TenToClose("AAA"), _Market())


@pytest.mark.parametrize("traded,read", [(("A", "A"), ()), (("A",), ("A",)), (("A",), ("B", "B"))])
def test_a_ticker_listed_twice_is_refused(traded, read):
    with pytest.raises(ValueError, match="twice"):
        Universe(traded, read)
