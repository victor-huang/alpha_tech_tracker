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
        assert self.context.bars[ticker].index[-1] == bar["time"]
        if bar["time"].time() != time(9, 55) or ticker in self._universe.read:
            return
        if self.context.now() > bar["time"] + timedelta(minutes=5, seconds=30):
            self.late.append(ticker)
            return
        self.asked.append(ticker)
        why = self.sink(Intent(ENTER, f"BUY {ticker}", "BUY", ticker=ticker, setup="ten", price=bar["close"],
                               order=BAR_CLOSE, side=1, stop=bar["close"] * 0.9, entry_time=bar["time"]))
        assert not any(r.ticker == ticker for r in self.reports), "a report came before the call returned"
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


def test_late_bars_reach_the_strategy(tmp_path):
    engine = Engine(tmp_path, TenToClose("AAA")).start().bar("AAA", "09:30")
    engine.runner._merge_backfill(_at("09:35"), {"AAA": _frame(["09:35"]).rename(columns=str.lower)})
    assert engine.strategy.bars == [("AAA", "09:30"), ("AAA", "09:35")]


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

    def test_a_slow_order_does_not_hold_up_the_others_and_keeps_its_slot(self, tmp_path, broker):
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
            release.set()
        engine.runner.drain_orders()
        assert {r.ticker for r in engine.strategy.reports} == {"AAA", "BBB"}

    def test_a_close_that_fails_and_then_works(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start().bar("AAA", "09:55")
        worked = iter([False, True])

        def close(pos, reason, **_):
            pos.close_order_failed = not next(worked)
            pos.exit_fill_price = None if pos.close_order_failed else Decimal("101")

        mocker.patch.object(engine.runner.position_monitor, "_close_stock_position", side_effect=close)
        engine.clock = _at("10:05")
        engine.strategy._sell("AAA", STOP)
        engine.bar("AAA", "10:05")
        assert [r.kind for r in engine.strategy.reports] == ["filled", "close_failed", "closed"]

    def test_the_broker_is_only_checked_for_the_traded_tickers(self, tmp_path, broker):
        broker.get_open_positions.return_value = {"QQQ": {"qty": 5}, "AAA": {"qty": 7}}
        engine = Engine(tmp_path, TenToClose("AAA", read=("QQQ",)), mock=False, execution_client=broker).start()
        note, = [n for n in engine.notes if "NOT FLAT" in n]
        assert "AAA +7" in note and "QQQ" not in note

    def test_an_error_in_the_strategy_is_alerted_and_the_day_goes_on(self, tmp_path, broker, mocker):
        engine = Engine(tmp_path, TenToClose("AAA"), mock=False, execution_client=broker).start()
        mocker.patch.object(engine.strategy, "on_bar", side_effect=[KeyError("x"), None])
        engine.bar("AAA", "09:30").bar("AAA", "09:35")
        assert sum("ENGINE ERROR in AAA bar" in n for n in engine.notes) == 1
        assert engine.strategy.on_bar.call_count == 2


def test_a_state_file_is_needed(tmp_path):
    with pytest.raises(ValueError, match="state file"):
        StrategyRunner(TenToClose("AAA"), _Market())


@pytest.mark.parametrize("traded,read", [(("A", "A"), ()), (("A",), ("A",)), (("A",), ("B", "B"))])
def test_a_ticker_listed_twice_is_refused(traded, read):
    with pytest.raises(ValueError, match="twice"):
        Universe(traded, read)
