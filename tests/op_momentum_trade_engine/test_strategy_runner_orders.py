"""The shared runner with the real order code and the simulated broker: whatever goes wrong, the broker holds what the engine
thinks, and nothing stays open unseen."""

import csv
import json
import threading
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.order_executor import place_stock_order
from alpha_tech_tracker.op_momentum_strategy.strategies import checks, exits
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import StrategyRunner
from alpha_tech_tracker.op_momentum_strategy.strategies.sim_broker import (
    DROP, LOSE, REFUSE, SimBroker, SimClock, simulated,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import ADD, ENTER, STOP, Intent
from tests.op_momentum_trade_engine.test_strategy_runner import (
    DAY, HALF_DAY, Engine, TenToClose, _at, _frame, _Market,
)


class Desk:
    """A runner that trades at a simulated broker, on one clock. All stocks quote 99.95 / 100.05 unless told otherwise."""

    def __init__(self, tmp_path, strategy=None, day=DAY, start=True, **options):
        self.folder, self.day = tmp_path, day
        self.clock, self.notes, self.quotes = SimClock(_at("09:00", day)), [], {}
        self.seen = {}
        self.broker = SimBroker(self.clock, lambda ticker: self.quotes.get(ticker, (99.95, 100.05)))
        self.options = {"capital": 30_000, "slots": 3, "exit_mode": "timed", "after_close_minutes": 15, **options}
        self.engine(strategy or TenToClose("AAA"))
        if start:
            self.runner.prepare()

    def engine(self, strategy):
        self.strategy = strategy
        history = {t: pd.concat(frames) for t, frames in self.seen.items()}
        self.runner = StrategyRunner(strategy, _Market(history), state_file=self.folder / "state.json", trades_dir=self.folder,
                                     notify=self.notes.append, now=self.clock, mock=False, execution_client=self.broker,
                                     **self.options)
        return self

    def bar(self, start, close=100.0, tickers=("AAA",)):
        for ticker in tickers:
            self.clock.now = max(self.clock.now, _at(start, self.day) + timedelta(minutes=5))
            self.seen.setdefault(ticker, []).append(_frame([start], close, self.day))
            self.runner._on_bar(ticker, dict(time=_at(start, self.day), open=close, high=close, low=close, close=close))
        return self

    def ticks(self, start, end, step=1):
        """The engine's loop from start to end; an order that takes long holds it up, as in the engine."""
        self.clock.now = max(self.clock.now, _at(start, self.day))
        while self.clock.now < _at(end, self.day):
            self.runner.tick()
            self.clock.sleep(step)
        return self

    def to_the_end(self):
        self.ticks("15:54", "16:15")
        self.runner.finish()
        return self

    def restart(self, seconds=30, strategy=None):
        """A new engine from what the last one left on the disk."""
        self.clock.sleep(seconds)
        self.engine(strategy or TenToClose(*self.strategy.universe().traded))
        self.runner.prepare()
        return self

    def next_day(self, day):
        self.day = day
        self.clock.now = _at("09:00", day)
        return self.restart(0)

    def pnl(self, *days):
        """The P&L of all rows; None when a row lacks its own."""
        rows = []
        for day in days or (self.day,):
            path = self.folder / f"strategy_engine_trades_{day}.csv"
            with open(path, newline="") as handle:
                rows += [r for r in csv.DictReader(handle) if r["action"] in ("SELL", "COVER") and r["order"] != "FAILED"]
        return None if any(r["pnl"] == "" for r in rows) else pytest.approx(sum(float(r["pnl"]) for r in rows), abs=0.011 * len(rows))

    def engine_holds(self):
        """Shares the engine knows to be at the broker."""
        held = {}
        for pos in self.runner.positions.values():
            if self.runner._unclosed(pos) or pos.exit_fill_pending:
                held[pos.ticker] = held.get(pos.ticker, 0) + pos.shares * (1 if pos.signal == "BULLISH" else -1)
        return held

    def sent(self, ticker="AAA", since="15:00"):
        """(time, type, price, status) of each order, without the entry."""
        return [(f"{o['placed_at']:%H:%M:%S}", o["type"], o["limit_price"], o["status"]) for o in self.broker.orders.values()
                if o["symbol"] == ticker and o["placed_at"] >= _at(since, self.day)]

    def rows(self):
        with open(self.folder / f"strategy_engine_trades_{self.day}.csv", newline="") as handle:
            return [(r["action"], r["price"], r["shares"], r["order"]) for r in csv.DictReader(handle)]

    def noted(self, text):
        return [n for n in self.notes if text in n]


@pytest.fixture
def desk(tmp_path):
    made = []

    def make(*args, **options):
        made.append(Desk(tmp_path, *args, start=False, **options))
        context = simulated(made[-1].clock, made[-1].notes.append)
        context.__enter__()
        made[-1].context = context
        made[-1].runner.prepare()
        return made[-1]

    yield make
    for d in reversed(made):
        d.context.__exit__(None, None, None)


# --- the timed exit ---------------------------------------------------------------------------


def test_the_timed_exit_sells_at_the_mid_then_at_the_bid(desk):
    d = desk().bar("09:55").to_the_end()
    assert d.sent() == [("15:55:00", "limit", 100.0, "canceled"), ("15:56:00", "limit", 99.95, "filled")]
    assert d.rows() == [("BUY", "100.0500", "100", "bar_close"), ("SELL", "99.9500", "100", "moc")]
    assert d.broker.held() == {} == d.engine_holds() and not d.noted("STILL OPEN")


def test_a_mid_price_that_is_reached_ends_the_wait(desk):
    d = desk().bar("09:55")
    d.ticks("15:54", "15:55")
    real = d.broker.quote
    d.broker.quote = lambda t: (100.0, 100.1) if d.clock.now >= _at("15:55:20") else real(t)
    d.to_the_end()
    assert [o[:2] + o[3:] for o in d.sent()] == [("15:55:00", "limit", "filled")]
    exit_time = next(iter(d.runner.positions.values())).exit_time
    assert _at("15:55:20") <= exit_time <= _at("15:55:23"), "it doesn't wait for the full minute"


def test_the_timed_exit_ends_with_a_market_order(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    d.to_the_end()
    kinds = [o[1] for o in d.sent()]
    assert kinds == ["limit"] * 4 + ["market"]
    assert _at("15:57:30") <= _at(d.sent()[-1][0]) <= _at("15:57:45")
    assert d.broker.held() == {}


def test_a_half_day_closes_before_its_own_close(desk):
    d = desk(day=HALF_DAY).bar("09:55")
    d.ticks("12:54", "13:15")
    assert [o[0] for o in d.sent(since="12:00")] == ["12:55:00", "12:56:00"] and d.broker.held() == {}


@pytest.mark.parametrize("at,options", [
    ("15:55:00", {"limit_attempts": 4, "mid_seconds": 60, "touch_seconds": 30}),
    ("15:56:30", {"limit_attempts": 4, "mid_seconds": 2, "touch_seconds": 20}),
    ("15:57:30", {"market_only": True}), ("15:59:00", {"market_only": True})])
def test_a_late_exit_starts_at_the_step_of_its_time(at, options):
    got = exits.timed_exit(_at(at), _at("16:00"))
    got.pop("mid_spread_limit", None)
    assert got == options


def test_a_stop_is_not_a_timed_exit(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    d.clock.now = _at("11:00")
    d.strategy._sell("AAA", STOP)
    assert d.clock.now < _at("11:01:30") and d.broker.held() == {}


@pytest.mark.parametrize("mode", ["moc", "auction", None])
def test_an_exit_mode_that_is_not_built_is_refused(tmp_path, mode):
    with pytest.raises(ValueError, match="exit mode"):
        Desk(tmp_path, exit_mode=mode)


# --- what is still open near the close -----------------------------------------------------------


def test_a_position_the_strategy_forgot_is_closed(desk, mocker):
    d = desk().bar("09:55")
    mocker.patch.object(d.strategy, "on_time")
    d.to_the_end()
    assert [(o[1], o[3]) for o in d.sent()] == [("market", "filled")] and "15:58:30" <= d.sent()[0][0] < "15:59"
    assert d.broker.held() == {} == d.engine_holds() and len(d.noted("STILL OPEN")) == 1
    assert [r.kind for r in d.strategy.reports] == ["filled", "closed"]


def _refuse_from(d, start, end):
    """No order is taken between two times."""
    real = d.broker._place

    def place(*args):
        if _at(start, d.day) <= d.clock.now < _at(end, d.day):
            raise RuntimeError("the broker is down")
        return real(*args)

    d.broker._place = place


def test_a_failed_close_is_tried_again_until_it_works(desk):
    d = desk().bar("09:55")
    _refuse_from(d, "15:55", "15:59:20")
    d.to_the_end()
    assert [(o[1], o[3]) for o in d.sent()] == [("market", "filled")] and "15:59:20" <= d.sent()[0][0] < "16:00"
    assert d.rows()[-1] == ("SELL", "99.9500", "100", "RETRY") and d.broker.held() == {}
    assert [r.kind for r in d.strategy.reports] == ["filled", "close_failed", "closed"]


def test_what_the_close_left_is_sold_after_it(desk):
    d = desk().bar("09:55")
    _refuse_from(d, "15:55", "16:03")
    d.to_the_end()
    orders = [o for o in d.broker.orders.values() if o["placed_at"] >= _at("15:00")]
    assert [(o["type"], o["extended_hours"]) for o in orders] == [("limit", True)] * len(orders) != []
    assert orders[-1]["status"] == "filled" and _at("16:03") <= orders[-1]["placed_at"] < _at("16:05")
    assert d.rows()[-1] == ("SELL", "99.9500", "100", "after_close") and d.broker.held() == {} == d.engine_holds()
    assert len(d.noted("after the close: selling")) == 1


def test_no_order_is_sent_in_the_minute_after_the_close_and_none_that_waits_for_the_next_open(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    _refuse_from(d, "15:55", "16:00")
    d.to_the_end()
    late = [o for o in d.broker.orders.values() if o["placed_at"] >= _at("16:00")]
    assert late and all(o["extended_hours"] and o["placed_at"] >= _at("16:01") for o in late)
    assert not d.broker.working(), "the last one is cancelled before the engine ends"
    assert d.clock.now <= _at("16:15:05")
    assert d.broker.held() == {"AAA": 100} == d.engine_holds() and d.noted("still open at the broker after the close")


def test_a_broker_without_extended_hours(desk):
    d = desk().bar("09:55")
    d.broker.supports_extended_hours = False
    _refuse_from(d, "15:55", "16:00")
    d.to_the_end()
    assert not [o for o in d.broker.orders.values() if o["placed_at"] >= _at("16:00")]
    assert d.noted("still open at the broker after the close")


def test_a_market_order_that_fills_only_after_a_while_is_not_sent_twice(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    real = d.broker._work
    d.broker._work = lambda o: None if o["type"] == "market" and d.clock.now < _at("15:59:30") else real(o)
    d.to_the_end()
    assert [o[1] for o in d.sent()].count("market") == 1 and d.broker.held() == {} == d.engine_holds()
    assert d.rows()[-1][3] == "LATE_FILL"


def test_the_part_of_a_market_order_the_close_cut_off_is_sold_after_it(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    d.broker.fill_at_most["AAA"] = 40
    d.ticks("15:54", "16:00:30")
    d.broker.limits_fill = True
    d.to_the_end()
    assert d.broker.held() == {} == d.engine_holds()


@pytest.mark.parametrize("mode", ["timed", "escalate"])
def test_an_exit_the_strategy_gives_after_the_close_is_not_sent_for_the_next_open(desk, mode):
    """As after a crash at 15:50 and a start at 16:01."""
    d = desk(exit_mode=mode).bar("09:55")
    d.clock.now = _at("16:01:30")
    d.restart()
    d.ticks("16:02", "16:15")
    d.runner.finish()
    assert all(o["extended_hours"] for o in d.broker.orders.values() if o["placed_at"] > _at("16:00"))
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl() and d.rows()[-1][3] == "after_close"
    assert "FAILED" not in [r[3] for r in d.rows()]


@pytest.mark.parametrize("order", [STOP, None])
@pytest.mark.parametrize("at", ["15:59:27", "15:59:50", "15:59:58"])
def test_an_exit_that_runs_into_the_close_sends_no_market_order_after_it(desk, order, at):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    d.ticks("15:54", "15:54:59")
    d.clock.now = _at(at)
    d.strategy._sell("AAA", order)
    d.broker.limits_fill = True
    d.to_the_end()
    assert all(o["extended_hours"] for o in d.broker.orders.values() if o["placed_at"] >= _at("16:00"))
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()


@pytest.mark.parametrize("quote,price", [((98.0, 102.0), "98.0000"), ((60.0, 140.0), None)])
def test_after_the_close_orders_follow_a_wide_quote_to_a_limit(desk, quote, price):
    d = desk().bar("09:55")
    _refuse_from(d, "15:55", "16:00")
    d.ticks("15:54", "16:00")
    d.quotes["AAA"] = quote
    d.to_the_end()
    if price:
        assert d.rows()[-1] == ("SELL", price, "100", "after_close") and d.broker.held() == {}
    else:
        assert d.sent(since="16:00")[-1][2] == 95.0 and d.broker.held() == {"AAA": 100}


def test_a_limit_order_that_would_not_be_cancelled_is_replaced_before_the_close(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    real = d.broker.cancel_order

    def cancel(order_id):
        if d.clock.now < _at("15:57"):
            raise RuntimeError("no")
        return real(order_id)

    d.broker.cancel_order = cancel
    d.to_the_end()
    assert d.sent()[-1][1] == "market" and d.sent()[-1][0] < "16:00" and d.broker.held() == {}
    assert d.broker.cash == d.pnl()


def test_a_close_still_being_sent_is_not_settled_by_the_loop(desk):
    d = desk().bar("09:55")
    key, pos = next(iter(d.runner.positions.items()))
    pos.is_closed, pos.exit_fill_pending, pos.exit_order_id = True, True, pos.entry_order_id
    d.runner.closing.add(key)
    d.runner._settle_pending_exits()
    assert pos.exit_fill_pending and len(d.rows()) == 1


def test_an_error_in_the_feed_doesn_t_keep_positions_open(desk, mocker):
    d = desk().bar("09:55")
    mocker.patch.object(d.runner.feed, "flush_due", side_effect=RuntimeError("bad bar"))
    d.clock.now = _at("15:58:30")
    with pytest.raises(RuntimeError):
        d.runner.tick()
    assert d.broker.held() == {}


# --- requests that fail ---------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["place", "find", "status", "cancel", "positions", "quote"])
@pytest.mark.parametrize("fault", [LOSE, DROP, REFUSE])
@pytest.mark.parametrize("nth", range(5))
def test_one_request_that_fails_leaves_nothing_behind(desk, kind, fault, nth):
    d = desk().bar("09:55")
    d.ticks("15:54", "15:55")
    d.broker.faults[kind].extend([None] * nth + [fault])
    d.to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and not d.broker.working()
    assert d.broker.cash == d.pnl()


@pytest.mark.parametrize("kind", ["place", "status", "cancel", "quote"])
@pytest.mark.parametrize("fault", [LOSE, DROP])
@pytest.mark.parametrize("nth", range(4))
def test_one_request_that_fails_at_the_entry(desk, kind, fault, nth):
    d = desk()
    d.broker.faults[kind].extend([None] * nth + [fault])
    d.bar("09:55")
    assert d.broker.held() == {"AAA": 100} == d.engine_holds() and not d.broker.working()


@pytest.mark.parametrize("shares", [1, 40, 99])
def test_entries_and_exits_that_fill_in_part(desk, shares):
    d = desk()
    d.broker.fill_at_most["AAA"] = shares
    d.bar("09:55")
    assert d.broker.held() == d.engine_holds()
    d.broker.fill_at_most.clear()
    d.to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()


@pytest.mark.parametrize("shares", [7, 40, 99])
def test_an_exit_that_fills_in_part_keeps_the_p_and_l_of_every_part(desk, shares):
    d = desk().bar("09:55")
    d.broker.fill_at_most["AAA"] = shares
    d.quotes["AAA"] = (102.0, 102.1)
    d.ticks("15:54", "15:58:20")
    d.broker.fill_at_most.clear()
    d.quotes["AAA"] = (103.0, 103.1)
    d.to_the_end()
    assert d.broker.held() == {} and d.broker.cash == d.pnl() and d.broker.cash > 190


def test_a_market_exit_the_broker_ends_short(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    real = d.broker._work

    def work(order):
        if order["type"] == "market" and order["side"] == "SELL" and order["quantity"] == 100:
            if not order["filled_qty"]:
                d.broker._fill(order, 40, 99.0)
            elif d.clock.now > _at("15:59"):
                order["status"] = "canceled"
            return
        real(order)

    d.broker._work = work
    d.to_the_end()
    assert [r[2:] for r in d.rows()][1:3] == [("40", "part"), ("60", "RETRY")] and not d.noted("MANUAL") and not d.noted("BY HAND")
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


def test_a_retry_whose_order_goes_on_working_has_one_row(desk):
    d = desk().bar("09:55")
    _refuse_from(d, "10:00", "10:04")
    d.clock.now = _at("10:01")
    d.strategy._sell("AAA", STOP)
    real, d.broker.limits_fill = d.broker._work, False
    d.broker._work = lambda o: None if o["type"] == "market" and d.clock.now < _at("10:07") else real(o)
    d.bar("10:00").ticks("10:05", "10:09").bar("10:05")
    assert [r[3] for r in d.rows()] == ["bar_close", "FAILED", "LATE_FILL"] and d.broker.cash == d.pnl()


# --- the engine is killed ------------------------------------------------------------------------------


class Killed(BaseException):
    pass


def _kill_at(d, nth, after):
    """The engine dies at the nth request from now, before or after the broker has got it."""
    left, real = [nth], d.broker._answer

    def answer(kind, act):
        left[0] -= kind not in ("flags", "accounts")  # asked on threads of their own
        if left[0] == 0 and kind not in ("flags", "accounts"):
            if after:
                real(kind, act)
            d.broker._answer = real
            raise Killed
        return real(kind, act)

    d.broker._answer = answer


def _survive(d, act):
    """True when the engine was killed on the way; a new one has started then."""
    try:
        act()
    except Killed:
        d.restart()
        return True
    d.broker.__dict__.pop("_answer", None)
    return False


@pytest.mark.parametrize("limits_fill", [True, False])
@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("nth", range(1, 30, 2))
def test_killed_during_an_entry(desk, nth, after, limits_fill):
    d = desk()
    d.broker.limits_fill = limits_fill
    _kill_at(d, nth, after)
    killed = _survive(d, lambda: d.bar("09:55"))
    if killed:
        assert not d.broker.working() and d.broker.held() == d.engine_holds()
        assert d.strategy.reports[-1].kind == ("filled" if d.broker.held() else "entry_failed")
        assert bool(d.strategy.open) == bool(d.broker.held())
    d.bar("10:00").to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and (not d.broker.cash or d.broker.cash == d.pnl())
    assert not d.runner.orders_out and not d.noted("NOT FLAT")


@pytest.mark.parametrize("limits_fill", [True, False])
@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("nth", range(1, 42, 2))
def test_killed_during_the_exit(desk, nth, after, limits_fill):
    d = desk().bar("09:55")
    d.broker.limits_fill = limits_fill
    d.ticks("15:54", "15:54:59")
    _kill_at(d, nth, after)
    _survive(d, d.to_the_end)
    d.to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()
    assert sum(r[0] == "SELL" and r[3] != "FAILED" and r[2] == "100" for r in d.rows()) == 1
    assert not d.runner.orders_out and not d.noted("NOT FLAT")


def test_killed_during_an_exit_that_had_sold_a_part(desk):
    d = desk().bar("09:55")
    d.broker.fill_at_most["AAA"] = 30
    d.ticks("15:54", "15:55")
    real = d.broker.cancel_order

    def cancel(order_id):
        real(order_id)
        if d.broker.positions["AAA"] < 100:
            raise Killed

    d.broker.cancel_order = cancel
    assert _survive(d, d.to_the_end)
    d.broker.fill_at_most.clear()
    d.broker.cancel_order = real
    d.to_the_end()
    assert d.broker.held() == {} and d.broker.cash == d.pnl()
    assert [(r[2], r[3]) for r in d.rows() if r[0] == "SELL"][0] == ("30", "part")


def test_the_part_an_unanswered_close_had_sold_counts_once_after_a_restart(desk):
    """The close got no answer, so its order ID is kept; the retry under that ID sells a part, and the engine is killed."""
    d = desk().bar("09:55")
    d.ticks("15:54", "15:55")
    d.broker.always["place"] = DROP
    d.ticks("15:55", "15:55:02")
    pos, = d.runner.positions.values()
    kept = pos.unresolved_order_id
    assert kept and pos.close_order_failed
    d.broker.always.clear()
    d.broker.fill_at_most["AAA"] = 30
    real = d.broker.order_status

    def status(order_id):
        if d.broker.positions["AAA"] < 100:
            raise Killed
        return real(order_id)

    d.broker.order_status = status
    assert _survive(d, d.to_the_end)
    assert next(o for o in d.broker.orders.values() if o["client_order_id"] == kept)["filled_qty"] == 30
    d.broker.fill_at_most.clear()
    d.quotes["AAA"] = (97.95, 98.05)  # the rest sells at another price
    d.broker.order_status = real
    d.to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()
    assert sum(int(r[2]) for r in d.rows() if r[0] == "SELL" and r[3] != "FAILED") == 100


def test_an_order_id_is_on_the_disk_before_the_order_goes_out(desk):
    d = desk()
    real, seen = d.broker.place_stock_order, []

    def place(*args, client_order_id, **options):
        state = json.loads(d.runner.state_file.read_text())
        seen.append(client_order_id in next(iter(state["orders_out"].values()))["ids"])
        return real(*args, client_order_id=client_order_id, **options)

    d.broker.place_stock_order = place
    d.bar("09:55").to_the_end()
    assert len(seen) == 6 and all(seen)


def test_an_entry_without_a_saved_id_is_not_sent_but_an_exit_is(desk, mocker):
    d = desk()
    mocker.patch.object(d.runner, "_note_order", side_effect=OSError("disk full"))
    d.bar("09:55")
    assert not d.broker.orders and [r.kind for r in d.strategy.reports] == ["entry_failed"]
    mocker.stopall()
    d2 = d.bar("10:00")
    key = d2.runner.entered and next(iter(d2.runner.entered))
    d2.runner.orders_out[key] = {"kind": "exit", "ids": []}
    mocker.patch.object(d2.runner, "_save_state", side_effect=OSError("disk full"))
    d2.runner._note_order(key, "x")
    assert d2.noted("saving the state before an exit")


# --- an entry the broker gives no answer for -------------------------------------------------------------


def test_a_lost_entry_keeps_its_slot_until_the_broker_answers(desk):
    d = desk(TenToClose("AAA", "BBB"), slots=1)
    d.broker.faults["place"].append(LOSE)
    d.broker.always["find"] = DROP
    d.bar("09:55")
    d.quotes["AAA"] = (99.9, 99.95)
    assert d.strategy.reports == [] and d.runner._slots_in_use() == 1 and d.noted("ENTRY UNCONFIRMED")
    assert d.runner._on_intent(_buy("BBB")) == "all 1 slots in use"
    d.broker.always.clear()
    until = (d.clock.now + timedelta(minutes=2)).strftime("%H:%M:%S")
    d.ticks("10:00", until)
    assert [(r.kind, r.shares) for r in d.strategy.reports] == [("filled", 300)] and d.engine_holds() == d.broker.held()
    d.bar("10:05").to_the_end()
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


def test_a_lost_entry_that_never_arrived_frees_its_slot(desk):
    d = desk()
    d.broker.always.update(place=DROP, find=DROP)
    d.bar("09:55")
    d.broker.always.clear()
    d.ticks("10:00", (d.clock.now + timedelta(minutes=2)).strftime("%H:%M:%S"))
    assert [r.kind for r in d.strategy.reports] == ["entry_failed"] and d.runner._slots_in_use() == 0


# --- sold by hand -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("sold", [100, 30])
def test_shares_sold_by_hand_are_noticed(desk, sold):
    d = desk().bar("09:55")
    d.ticks("10:00", "10:20")
    d.broker.trade_by_hand("AAA", -sold, 103.0)
    d.ticks("10:20", "10:26")
    assert d.engine_holds() == d.broker.held() and d.noted("CLOSED BY HAND AAA x%d" % sold)
    assert ("SELL", "103.0000", str(sold), "by_hand") in d.rows()
    assert [r.kind for r in d.strategy.reports] == ["filled"] + ["closed"] * (sold == 100)
    d.to_the_end()
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


def test_two_sales_by_hand_have_their_own_prices(desk):
    d = desk().bar("09:55")
    d.ticks("10:00", "10:20")
    for at, price in (("10:20", 103.0), ("10:40", 101.0)):
        d.broker.trade_by_hand("AAA", -30, price)
        d.ticks(at, (_at(at) + timedelta(minutes=6)).strftime("%H:%M"))
    d.to_the_end()
    assert [r[1:3] for r in d.rows() if r[3] == "by_hand"] == [("103.0000", "30"), ("101.0000", "30")]
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


@pytest.mark.parametrize("second", [30, 70])
def test_a_second_sale_by_hand_just_before_the_exit_has_its_own_price(desk, second):
    d = desk().bar("09:55")
    d.ticks("10:00", "10:20")
    d.broker.trade_by_hand("AAA", -30, 103.0)
    d.ticks("10:20", "10:26").ticks("15:54", "15:54:59")
    d.broker.trade_by_hand("AAA", -second, 90.0)
    d.to_the_end()
    assert ("SELL", "90.0000", str(second), "by_hand") in d.rows()
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


def test_the_first_exit_order_is_not_sent_when_the_broker_holds_nothing(desk, mocker):
    d = desk().bar("09:55")
    d.ticks("15:54", "15:54:59")
    d.broker.trade_by_hand("AAA", -100, 103.0)
    mocker.patch.object(d.runner.position_monitor, "_entry_confirmed_filled_no_manual_close", return_value=True)
    d.to_the_end()
    assert d.sent() == [("15:54:59", "market", None, "filled")] and d.broker.held() == {}


@pytest.mark.parametrize("sold", [100, 30, 150])
def test_shares_sold_by_hand_just_before_the_exit(desk, sold):
    d = desk().bar("09:55")
    d.ticks("15:54", "15:54:59")
    d.broker.trade_by_hand("AAA", -sold, 103.0)
    d.to_the_end()
    assert d.broker.held() == ({} if sold <= 100 else {"AAA": -50}), "never more than the engine holds"
    assert d.engine_holds() == {}
    if sold <= 100:
        assert d.broker.cash == d.pnl()


@pytest.mark.parametrize("sold", [100, 30])
def test_shares_sold_by_hand_while_the_exit_is_out(desk, sold):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    real, done = d.broker.cancel_order, []

    def cancel(order_id):
        real(order_id)
        if d.clock.now > _at("15:55") and not done:
            done.append(d.broker.trade_by_hand("AAA", -sold, 103.0))

    d.broker.cancel_order = cancel
    d.to_the_end()
    assert done and d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()


def test_a_short_bought_back_by_hand(desk):
    d = desk().bar("09:50")
    d.runner._on_intent(_buy("AAA", side=-1))
    assert d.broker.held() == {"AAA": -100}
    d.ticks("10:00", "10:20")
    d.broker.trade_by_hand("AAA", 100, 98.0)
    d.ticks("10:20", "10:26")
    assert d.engine_holds() == {} and ("COVER", "98.0000", "100", "by_hand") in d.rows() and d.broker.cash == d.pnl()


def test_one_wrong_answer_is_not_a_sale(desk):
    d = desk().bar("09:55")
    d.ticks("10:00", "10:05")
    real, wrong = d.broker.get_open_positions, [{}]
    d.broker.get_open_positions = lambda: wrong.pop() if wrong else real()
    d.ticks("10:05", "10:15")
    assert not wrong and d.engine_holds() == {"AAA": 100} and not d.noted("BY HAND")


@pytest.mark.parametrize("sold", [0, 100])
def test_a_positions_list_that_lags_behind_the_entry(desk, sold):
    d = desk().bar("09:55")
    d.ticks("10:00", "10:00:20")
    if sold:
        d.broker.trade_by_hand("AAA", -sold, 103.0)
    real = d.broker.get_open_positions
    d.broker.get_open_positions = lambda: real() if d.clock.now >= _at("10:04:40") else {}
    d.ticks("10:00", "10:05")
    assert d.engine_holds() == d.broker.held() and bool(d.noted("BY HAND")) == bool(sold)


def test_a_stop_right_after_the_entry_is_sent_though_the_positions_list_lags(desk):
    d = desk().bar("09:55")
    d.broker.get_open_positions = lambda: {}
    pos = d.runner.open_positions()[0]
    d.runner._close(pos, "stop", 100.0, "SELL", STOP)
    assert d.broker.held() == {} and not d.noted("CLOSE FAILED")


def test_the_price_of_a_sale_that_never_shows(desk):
    d = desk().bar("09:55")
    d.ticks("10:00", "10:05")
    d.broker.trade_by_hand("AAA", -100, 103.0)
    d.broker.get_filled_orders = lambda *_, **__: []
    d.ticks("10:05", "10:15")
    assert d.engine_holds() == {} and d.rows()[-1] == ("SELL", "", "100", "by_hand") and d.noted("price unknown")
    assert d.strategy.reports[-1].kind == "closed"


# --- what an earlier session left ------------------------------------------------------------------------------


NEXT_DAY = date(2026, 12, 2)


def _left_over(desk, **options):
    d = desk(**options).bar("09:55")
    d.broker.supports_extended_hours = False
    _refuse_from(d, "15:55", "16:00")
    d.to_the_end()
    assert d.broker.held() == {"AAA": 100} and d.noted("sold at the next open")
    d.quotes["AAA"] = (98.0, 98.1)
    return d.next_day(NEXT_DAY)


def test_a_position_left_over_is_sold_at_the_open(desk):
    d = _left_over(desk)
    assert d.noted("LEFT OVER AAA x100") and not d.noted("BROKER NOT FLAT before")
    d.ticks("09:29", "09:34")
    sold = [o for o in d.broker.orders.values() if o["placed_at"].date() == NEXT_DAY]
    # the close that had no answer the evening before is looked up at the broker first, three times in two seconds
    assert _at("09:30", NEXT_DAY) <= sold[0]["placed_at"] <= _at("09:30:02", NEXT_DAY)
    assert d.broker.held() == {} == d.engine_holds()
    assert d.rows()[-1][3] == "left_over" and d.strategy.reports == [], "the strategy never heard of it"
    assert d.broker.cash == d.pnl(DAY, NEXT_DAY)
    d.bar("09:55")
    assert d.broker.held() == {"AAA": 100}, "the ticker can be traded again"


def test_no_entry_in_a_ticker_that_is_still_left_over(desk):
    d = _left_over(desk)
    _refuse_from(d, "09:00", "10:30")
    d.ticks("09:29", "09:32")
    d.bar("09:55")
    assert "earlier session is still open" in d.strategy.refused["AAA"]
    d.ticks("10:30", "10:32")
    assert d.broker.held() == {}


@pytest.mark.parametrize("answer", ["none held", "no answer"])
def test_a_left_over_position_sold_by_hand_in_the_evening_is_not_sold_again(desk, answer):
    d = _left_over(desk)
    d.broker.trade_by_hand("AAA", -100, 97.0)
    d.broker.get_filled_orders = lambda *_, **__: []  # the broker lists today's only
    if answer == "no answer":
        d.broker.always["positions"] = DROP
    d.ticks("09:29", "09:40")
    d.broker.always.clear()
    d.ticks("09:40", "09:50")
    assert d.broker.held() == {} == d.engine_holds() and d.noted("CLOSED BY HAND AAA x100") and d.noted("price unknown")


def test_a_left_over_position_that_can_t_be_sold_is_tried_less_and_less_often(desk):
    d = _left_over(desk)
    _refuse_from(d, "09:00", "16:00")
    before = len(d.notes)
    d.ticks("09:29", "10:30").bar("10:30")
    assert 5 <= len(d.noted("CLOSE FAILED AAA")) and len(d.notes) - before < 30


def test_a_split_overnight(desk):
    d = _left_over(desk)
    d.broker.positions["AAA"] = 400
    d.quotes["AAA"] = (24.5, 24.6)
    d.ticks("09:29", "09:34")
    assert d.broker.held() == {} and d.noted("SHARES CHANGED") and d.broker.cash == d.pnl(DAY, NEXT_DAY)


def test_left_over_shares_sold_by_hand_before_the_open(desk):
    d = _left_over(desk)
    d.broker.trade_by_hand("AAA", -40, 97.0)
    d.ticks("09:29", "09:34")
    assert d.broker.held() == {} and not d.noted("SHARES CHANGED") and d.broker.cash == d.pnl(DAY, NEXT_DAY)


def test_a_restart_while_a_position_is_left_over(desk):
    d = _left_over(desk).restart()
    d.ticks("09:29", "09:34")
    assert d.broker.held() == {} and d.broker.cash == d.pnl(DAY, NEXT_DAY)


def test_an_entry_that_was_out_when_the_engine_died_for_the_day(desk):
    d = desk()
    _kill_at(d, 2, True)
    with pytest.raises(Killed):
        d.bar("09:55")
    d.next_day(NEXT_DAY).ticks("09:29", "09:34")
    assert d.broker.held() == {} == d.engine_holds()


def test_a_mock_engine_keeps_nothing_from_yesterday(tmp_path):
    first = Engine(tmp_path, TenToClose("AAA")).start().bar("AAA", "09:55")
    first.runner._save_state()
    second = Engine(tmp_path, TenToClose("AAA"), day=NEXT_DAY).start()
    assert second.runner.positions == {} and any("earlier session are still open" in n for n in second.notes)


# --- before an entry -----------------------------------------------------------------------------------------------


def _buy(ticker, side=1, price=100.0, at="09:55"):
    return Intent(ENTER, f"ENTER {ticker}", "BUY" if side == 1 else "SHORT", ticker=ticker, setup="ten", price=price,
                  side=side, entry_time=_at(at))


@pytest.mark.parametrize("flag,side,why", [
    ({"tradable": False}, 1, "not tradable"), ({"tradable": False}, -1, "not tradable"),
    ({"shortable": False}, -1, "not shortable"), ({"easy_to_borrow": False}, -1, "not easy to borrow"),
    ({"shortable": False, "easy_to_borrow": False}, 1, None), ({"shortable": None, "easy_to_borrow": None}, -1, None)])
def test_the_broker_s_flags(desk, flag, side, why):
    d = desk().bar("09:50")
    d.broker.flags["AAA"].update(flag)
    refusal = d.runner._on_intent(_buy("AAA", side))
    assert (why is None) == (refusal is None) and (why is None or why in refusal)
    assert bool(d.broker.held()) == (why is None) and bool(d.noted("NOT TRADED")) == (why is not None)


def test_the_flags_from_before_the_open_count_when_the_broker_doesn_t_answer(desk):
    d = desk()
    d.broker.flags["AAA"]["shortable"] = False
    d.runner.checks.read_flags(["AAA"])
    d.broker.always["flags"] = DROP
    d.bar("09:50")
    assert "not shortable" in d.runner._on_intent(_buy("AAA", -1))


def test_a_broker_that_hangs_doesn_t_hold_up_the_entry(mocker):
    mocker.patch.object(checks, "FLAGS_SECONDS", 0.05)
    release = threading.Event()
    client = mocker.Mock(asset_flags=lambda ticker: release.wait(5))
    assert checks.BrokerChecks(client).refusal("AAA", -1) is None
    release.set()


@pytest.mark.parametrize("text,why", [("", "paused"), ("review the week\n", "paused: review the week")])
@pytest.mark.parametrize("mock", [True, False])
def test_the_pause_file(desk, tmp_path, text, why, mock):
    pause = tmp_path / "pause"
    d = desk(pause_file=pause)
    d.runner.checks.client = None if mock else d.broker
    pause.write_text(text)
    d.bar("09:50")
    assert d.runner._on_intent(_buy("AAA")) == why
    pause.unlink()
    assert d.runner._on_intent(_buy("AAA")) is None, "no restart needed"


def test_a_pause_does_not_stop_an_exit(desk, tmp_path):
    d = desk(pause_file=tmp_path / "pause").bar("09:55")
    (tmp_path / "pause").write_text("")
    assert d.to_the_end().broker.held() == {}


def test_a_ticker_without_a_fresh_bar_is_not_traded(desk):
    d = desk().bar("09:50")
    d.clock.now = _at("10:00:01")
    assert "no fresh bar" in d.runner._on_intent(_buy("AAA"))


def test_shares_the_engine_did_not_buy_block_their_ticker(desk):
    d = desk(TenToClose("AAA", "BBB"))
    d.broker.trade_by_hand("AAA", 5, 100.0)
    d.restart()
    d.bar("09:50", tickers=("AAA", "BBB"))
    assert "holds +5 shares" in d.runner._on_intent(_buy("AAA")) and d.runner._on_intent(_buy("BBB")) is None
    d.broker.trade_by_hand("AAA", -5, 100.0)
    d.ticks("10:00", "10:04")
    d.bar("10:00")
    assert d.runner._on_intent(_buy("AAA")) is None


def test_no_entry_while_the_broker_s_positions_were_never_read(desk):
    d = desk()
    d.broker.always["positions"] = DROP
    d.restart()
    d.bar("09:50")
    assert "could not be read" in d.runner._on_intent(_buy("AAA"))


def test_one_share_an_order(desk):
    d = desk(max_shares=1).bar("09:55")
    assert d.broker.held() == {"AAA": 1}
    assert d.to_the_end().broker.held() == {}


def test_an_order_worth_more_than_its_slot_is_refused(desk, mocker):
    d = desk().bar("09:50")
    mocker.patch.object(d.runner.sizing, "shares", return_value=200)
    assert "more than a slot" in d.runner._on_intent(_buy("AAA")) and not d.broker.orders and d.noted("NOT TRADED")


# --- more money into an open position -------------------------------------------------------------------------------


def test_a_stopped_engine_leaves_no_after_hours_order_behind(desk):
    d = desk().bar("09:55")
    d.broker.always["place"] = DROP
    d.ticks("15:54", "16:01:30")
    d.broker.always.clear()
    d.broker.limits_fill = False
    sleep, start = d.clock.sleep, d.clock.now

    def stopped_after_a_minute(seconds):
        sleep(seconds)
        d.runner.inline_orders = d.runner.inline_orders or d.clock.now > start + timedelta(minutes=1)
    d.clock.sleep = stopped_after_a_minute
    d.runner.tick()
    assert d.clock.now < start + timedelta(minutes=2) and not d.broker.working() and d.broker.held() == {"AAA": 100}


def test_an_engine_that_only_closes(desk):
    d = desk(blocked="no quotes").bar("09:55")
    assert d.broker.held() == {} and d.noted("NOT TRADED AAA") and d.noted("no quotes")


def test_a_state_file_of_another_account(desk):
    d = desk(account="one").bar("09:55")
    d.options["account"] = "two"
    with pytest.raises(RuntimeError, match="is of account one and has AAA open"):
        d.restart()
    d.options["account"] = "one"
    d.restart().to_the_end()
    assert d.broker.held() == {}
    d.options["account"] = "two"
    d.restart()
    assert not d.runner.positions and not d.runner.entered, "another account's day"


def _more(money=10_000, side=1, name="idle", price=100.0):
    return Intent(ADD, "ADD AAA", "BUY" if side == 1 else "SHORT", ticker="AAA", setup="ten", price=price, side=side,
                  entry_time=_at("09:55"), money=money, name=name)


def _kinds(d):
    return [(r.kind, r.shares, r.name) for r in d.strategy.reports]


def test_an_addition_raises_the_shares_and_the_average_price(desk):
    d = desk().bar("09:55")
    d.quotes["AAA"] = (100.95, 101.05)
    assert d.runner._on_intent(_more(price=101.0)) is None
    pos, = d.runner.positions.values()
    assert (pos.shares, float(pos.entry_stock_price)) == (199, pytest.approx((100 * 100.05 + 99 * 101.05) / 199))
    assert d.rows()[1] == ("BUY", "101.0500", "99", "add:idle") and _kinds(d)[1] == ("added", 99, "idle")
    assert d.runner._slots_in_use() == 1 and d.broker.held() == {"AAA": 199}
    assert d.runner._on_intent(_more()) == "this entry was already sent" == d.restart().runner._on_intent(_more())
    d.bar("10:00").to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()


def test_an_addition_to_a_short(desk):
    d = desk().bar("09:50")
    d.runner._on_intent(_buy("AAA", side=-1))
    assert d.runner._on_intent(_more(side=-1)) is None and d.broker.held() == {"AAA": -200}
    d.runner.strategy.open["AAA"] = _at("09:55")
    d.to_the_end()
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


def test_an_addition_uses_limit_orders_only_and_is_given_up_after_five_minutes(desk):
    d = desk().bar("09:55")
    d.broker.limits_fill = False
    before, start = len(d.broker.orders), d.clock.now
    d.runner._on_intent(_more())
    orders = list(d.broker.orders.values())[before:]
    assert {o["type"] for o in orders} == {"limit"} and not d.broker.working()
    assert timedelta(minutes=4, seconds=55) < d.clock.now - start < timedelta(minutes=5, seconds=10)
    assert _kinds(d)[1] == ("add_failed", 0, "idle") and d.engine_holds() == {"AAA": 100} == d.broker.held()


def test_an_addition_that_fills_in_part(desk):
    d = desk().bar("09:55")
    real = d.broker._work
    d.broker._work = lambda o: real(o) if sum(d.broker.positions.values()) < 130 else None
    d.broker.fill_at_most["AAA"] = 30
    d.runner._on_intent(_more())
    d.broker._work = real
    d.broker.fill_at_most.clear()
    assert _kinds(d)[1] == ("added", 30, "idle") and d.engine_holds() == {"AAA": 130}
    d.to_the_end()
    assert d.broker.held() == {} and d.broker.cash == d.pnl()


@pytest.mark.parametrize("change,why", [
    ({"money": 99}, "less than one share"), ({"side": -1}, "no such open position"), ({"money": 0}, None)])
def test_an_addition_that_is_refused(desk, change, why):
    d = desk().bar("09:55")
    if why is None:
        with pytest.raises(ValueError):
            d.runner._on_intent(_more(**change))
    else:
        assert d.runner._on_intent(_more(**change)) == why
    assert d.broker.held() == {"AAA": 100}


def test_an_addition_is_checked_like_an_entry(desk, tmp_path):
    d = desk(pause_file=tmp_path / "pause", max_shares=20).bar("09:55")
    (tmp_path / "pause").write_text("")
    assert d.runner._on_intent(_more()) == "paused"
    (tmp_path / "pause").unlink()
    d.broker.buying_power = 1_500
    d.runner._on_intent(_more())
    assert d.noted("$1,500 buying power left") and _kinds(d)[1][0] == "add_failed"
    d.broker.buying_power = 1e6
    assert d.runner._on_intent(_more(name="b")) is None and d.broker.held() == {"AAA": 40}
    d.clock.now = _at("15:55")
    assert d.runner._on_intent(_more(name="c")) == "too late in the session"


def test_nothing_is_added_once_the_exit_is_on_its_way(desk):
    d = desk().bar("09:55")
    d.runner.exit_wanted.update(d.runner.positions)
    assert d.runner._on_intent(_more()) == "no such open position"


def test_an_order_whose_id_can_t_be_saved_is_not_sent_unless_it_is_an_exit(desk, mocker):
    d = desk()
    real, saves, limit = d.runner._save_state, [], [1]

    def save():
        saves.append(1)
        if len(saves) > limit[0]:
            raise OSError("disk full")
        real()

    mocker.patch.object(d.runner, "_save_state", side_effect=save)
    d.runner._on_bar("AAA", dict(time=_at("09:50"), open=100, high=100, low=100, close=100))
    d.clock.now, saves[:] = _at("10:00"), []
    try:
        d.runner._on_intent(_buy("AAA"))  # saved before the entry, not at its first order
    except OSError:
        pass
    assert not d.broker.orders
    mocker.stopall()


def test_the_user_is_told_when_the_positions_can_t_be_read(desk):
    d = desk().bar("09:55")
    d.broker.always["positions"] = DROP
    d.ticks("10:00", "10:30")
    assert len(d.noted("could not be read 5 times")) == 1


def test_nothing_is_added_when_the_buying_power_is_unknown(desk):
    d = desk().bar("09:55")
    d.broker.always["accounts"] = DROP
    d.runner._on_intent(_more())
    assert d.broker.held() == {"AAA": 100} and _kinds(d)[1][0] == "add_failed"


@pytest.mark.parametrize("filled", [0, 40])
def test_an_exit_ends_an_addition_and_sells_all(desk, filled):
    """With order threads, as in the engine: the exit waits on the ticker's thread until the addition has ended."""
    d = desk(parallel_orders=True).bar("09:55")
    d.runner.drain_orders()
    d.broker.limits_fill = False
    real, asked = d.broker.order_status, []

    def status(order_id):
        asked.append(order_id)
        if len(asked) == 5:
            if filled:
                d.broker._fill(d.broker.orders[order_id], filled, 100.0)
            d.strategy._sell("AAA", STOP)
        return real(order_id)

    d.broker.order_status = status
    d.runner._on_intent(_more())
    d.runner.drain_orders()
    d.runner.drain_orders()
    assert d.clock.now < _at("10:02") and d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()
    assert [r[2] for r in d.rows() if r[0] == "SELL"] == [str(100 + filled)]
    assert d.runner._on_intent(_more(name="again")) == "no such open position"


def test_the_close_ends_an_addition(desk):
    d = desk(parallel_orders=True).bar("09:55")
    d.runner.drain_orders()
    d.broker.limits_fill = False
    d.clock.now = _at("15:53:30")
    d.bar("15:45")
    d.runner._on_intent(_more())
    d.runner.drain_orders()
    assert _at("15:55") <= d.clock.now < _at("15:55:05") and _kinds(d)[1][0] == "add_failed"


@pytest.mark.parametrize("lost", ["answered later", "at the exit", "after the exit"])
def test_an_addition_whose_answer_is_lost(desk, lost):
    d = desk().bar("09:55")
    d.broker.faults["place"].append(LOSE)
    d.broker.always["find"] = DROP
    d.runner._on_intent(_more())
    d.quotes["AAA"] = (99.85, 99.95)
    d.clock.sleep(5)
    assert d.broker.held() == {"AAA": 200} and d.engine_holds() == {"AAA": 100}
    if lost == "answered later":
        d.broker.always.clear()
        d.ticks("10:00", (d.clock.now + timedelta(minutes=2)).strftime("%H:%M:%S"))
        assert d.engine_holds() == {"AAA": 200}
    if lost != "after the exit":
        d.broker.always.clear()
    d.strategy._sell("AAA", STOP)
    if lost == "after the exit":
        assert d.engine_holds() == {} and d.broker.held() == {"AAA": 100}
        d.broker.always.clear()
        d.ticks("10:00", (d.clock.now + timedelta(minutes=3)).strftime("%H:%M:%S"))
        assert d.noted("ADDED TOO LATE")
        assert [r.kind for r in d.strategy.reports].count("closed") == 1
        assert sum(d.runner.slot_weights.values()) == 1
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl() and not d.runner.orders_out


@pytest.mark.parametrize("after", [False, True])
@pytest.mark.parametrize("nth", range(1, 14))
def test_killed_during_an_addition(desk, nth, after):
    d = desk().bar("09:55")
    _kill_at(d, nth, after)
    if _survive(d, lambda: d.runner._on_intent(_more())):
        assert _kinds(d)[-1][0] in ("added", "add_failed") and d.runner._on_intent(_more()) is not None
        d.strategy.open["AAA"] = _at("09:55")
    assert d.broker.held() == d.engine_holds() and not d.broker.working()
    d.to_the_end()
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl()


def test_an_addition_that_was_out_when_the_engine_died_for_the_day(desk):
    d = desk().bar("09:55")
    _kill_at(d, 8, True)
    with pytest.raises(Killed):
        d.runner._on_intent(_more())
    d.next_day(NEXT_DAY).ticks("09:29", "09:34")
    assert d.broker.held() == {} == d.engine_holds() and d.broker.cash == d.pnl(DAY, NEXT_DAY)


# --- place_stock_order's options --------------------------------------------------------------------


@pytest.fixture
def market():
    clock = SimClock(_at("10:00"))
    broker = SimBroker(clock, lambda ticker: (99.9, 100.1))
    with simulated(clock):
        yield broker


def test_an_order_that_is_given_up_is_cancelled(market):
    market.limits_fill = False
    until = _at("10:05")
    order = place_stock_order(market, "AAA", 50, "BUY_OPEN", limit_attempts=60, market_fallback=False,
                              give_up=lambda: market.now() >= until)
    assert order["total_filled_qty"] == 0 and not order["still_working"] and not market.working()
    assert until <= market.now() <= until + timedelta(seconds=5)


def test_giving_up_keeps_what_has_filled_and_sends_no_market_order(market):
    market.fill_at_most["AAA"] = 20
    order = place_stock_order(market, "AAA", 50, "SELL_SHORT", give_up=lambda: bool(market.positions["AAA"]))
    assert order["total_filled_qty"] == 20 and market.held() == {"AAA": -20} and not market.working()
    assert {o["type"] for o in market.orders.values()} == {"limit"}


@pytest.mark.parametrize("limit,first", [(None, 100.0), (0.01, 100.0), (0.001, 100.1)])
def test_the_spread_that_skips_the_mid_price(market, limit, first):
    place_stock_order(market, "AAA", 50, "BUY_OPEN", mid_spread_limit=limit)
    assert market.orders["sim-1"]["limit_price"] == first


def test_a_wide_spread_in_dollars_is_not_wide_on_an_expensive_stock(market):
    market.quote = lambda ticker: (999.5, 1000.5)
    place_stock_order(market, "AAA", 5, "BUY_OPEN")
    place_stock_order(market, "BBB", 5, "BUY_OPEN", mid_spread_limit=0.01)
    first = {o["symbol"]: o["limit_price"] for o in reversed(list(market.orders.values()))}
    assert first == {"AAA": 1000.5, "BBB": 1000.0}


@pytest.mark.parametrize("options", [{}, {"market_only": True, "market_fallback": False}])
def test_no_market_order_outside_the_session(market, options):
    with pytest.raises(ValueError, match="extended_hours"):
        place_stock_order(market, "AAA", 5, "SELL_CLOSE", extended_hours=True, **options)
    assert not market.orders


# --- the simulated broker itself ------------------------------------------------------------------------


def _order(broker, ticker="AAA", shares=10, side="BUY", kind="MARKET", **options):
    return broker.place_stock_order(ticker, shares, side, kind, **options)["order_id"]


def test_the_broker_holds_what_was_filled(market):
    _order(market)
    _order(market, side="SELL", shares=4, kind="LIMIT", limit_price=99.9)
    _order(market, "BBB", side="SELL")
    assert market.held() == {"AAA": 6, "BBB": -10}
    assert market.cash == pytest.approx(-10 * 100.1 + 4 * 99.9 + 10 * 99.9)


def test_a_day_order_ends_with_its_session(market):
    resting = _order(market, kind="LIMIT", limit_price=90)
    market.now.now = _at("16:00")
    late = _order(market)
    assert market.order_status(resting)["status"] == "expired" and market.order_status(late)["status"] == "new"
    market.now.now = _at("09:30", datetime(2026, 12, 2).date())
    assert market.order_status(late)["status"] == "filled"


def test_shares_held_by_another_order_can_not_be_sold_again(market):
    _order(market)
    _order(market, side="SELL", kind="LIMIT", limit_price=120)
    with pytest.raises(Exception, match="insufficient qty"):
        _order(market, side="SELL")


def test_a_repeated_id_and_a_stock_without_shares_to_borrow_are_refused(market):
    _order(market, client_order_id="x")
    with pytest.raises(Exception, match="unique"):
        _order(market, client_order_id="x")
    market.flags["BBB"]["shortable"] = False
    with pytest.raises(Exception, match="cannot be traded"):
        _order(market, "BBB", side="SELL")
