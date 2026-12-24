"""The shared runner with the real order code and the simulated broker: whatever goes wrong, the broker holds what the engine
thinks, and nothing stays open unseen."""

import csv
from datetime import datetime, timedelta

import pytest

from alpha_tech_tracker.op_momentum_strategy.order_executor import place_stock_order
from alpha_tech_tracker.op_momentum_strategy.strategies import exits
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import StrategyRunner
from alpha_tech_tracker.op_momentum_strategy.strategies.sim_broker import (
    DROP, LOSE, REFUSE, SimBroker, SimClock, simulated,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import STOP
from tests.op_momentum_trade_engine.test_strategy_runner import DAY, HALF_DAY, TenToClose, _at, _Market


class Desk:
    """A runner that trades at a simulated broker, on one clock. All stocks quote 99.95 / 100.05 unless told otherwise."""

    def __init__(self, tmp_path, strategy=None, day=DAY, start=True, **options):
        self.folder, self.day = tmp_path, day
        self.clock, self.notes, self.quotes = SimClock(_at("09:00", day)), [], {}
        self.broker = SimBroker(self.clock, lambda ticker: self.quotes.get(ticker, (99.95, 100.05)))
        self.options = {"capital": 30_000, "slots": 3, "exit_mode": "timed", "after_close_minutes": 15, **options}
        self.engine(strategy or TenToClose("AAA"))
        if start:
            self.runner.prepare()

    def engine(self, strategy):
        self.strategy = strategy
        self.runner = StrategyRunner(strategy, _Market(), state_file=self.folder / "state.json", trades_dir=self.folder,
                                     notify=self.notes.append, now=self.clock, mock=False, execution_client=self.broker,
                                     **self.options)
        return self

    def bar(self, start, close=100.0, tickers=("AAA",)):
        for ticker in tickers:
            self.clock.now = max(self.clock.now, _at(start, self.day) + timedelta(minutes=5))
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
    assert d.broker.held() == {} == d.engine_holds()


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
