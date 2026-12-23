"""Order safety: whatever request fails, the engine's shares equal the broker's and no order goes out twice."""
import logging
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from alpha_tech_tracker.op_momentum_strategy import order_executor, order_submit, position_monitor
from alpha_tech_tracker.op_momentum_strategy.order_submit import OrderUnresolvedError, is_refusal
from alpha_tech_tracker.op_momentum_strategy.position_monitor import PositionMonitor
from alpha_tech_tracker.trade_api.execution_client import (
    ExecutionClient, InsufficientFundsError, OrderRefusedError,
)
from tests.op_momentum_trade_engine.test_position_monitor import _make_stock_position

ACTIONS = ["BUY_OPEN", "SELL_SHORT", "SELL_CLOSE", "BUY_COVER"]
EXITS = ["SELL_CLOSE", "BUY_COVER"]


class Refusal(Exception):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


class Broker:
    """Takes orders like a real one. `lose` holds (request kind, n): the n-th such request reaches the broker, its
    answer doesn't arrive; n = 0 loses every one of them. Statuses are Alpaca's ("new") or TradeStation's ("open")."""

    def __init__(self, lose=(), fill_limits=False, working="new", unique_ids=True, drop=()):
        self.lose, self.drop, self.fill_limits = set(lose), set(drop), fill_limits
        self.working, self.unique_ids = working, unique_ids
        self.orders, self.calls, self.sent_ids = {}, {}, []

    def _answer(self, kind, value):
        n = self.calls[kind]
        if (kind, n) in self.lose or (kind, 0) in self.lose:
            raise ConnectionError(f"{kind} answer lost")
        return value

    def _count(self, kind):
        self.calls[kind] = self.calls.get(kind, 0) + 1
        if (kind, self.calls[kind]) in self.drop:
            raise ConnectionError(f"{kind} never arrived")

    def get_stock_quote(self, ticker, **_):
        return {"QuoteResponse": {"QuoteData": [{"All": {"bid": 99.9, "ask": 100.1}}]}}

    def place_stock_order(self, symbol, quantity, side, order_type, limit_price=None, trade_action=None,
                          client_order_id=None):
        self.sent_ids.append(client_order_id)
        self._count("place")
        if self.unique_ids and any(o["client_order_id"] == client_order_id for o in self.orders.values()):
            raise Refusal(422, "client_order_id must be unique")
        filled = quantity if order_type == "MARKET" or self.fill_limits else 0
        order_id = f"o{len(self.orders) + 1}"
        self.orders[order_id] = {
            "order_id": order_id, "client_order_id": client_order_id, "quantity": float(quantity),
            "filled_qty": filled, "filled_avg_price": 100.0 if filled else None, "submitted_at": "x",
            "status": "filled" if filled else self.working, "type": order_type}
        placed = dict(self.orders[order_id], filled_qty=0, status=self.working)
        if order_type == "MARKET":
            self.calls["market"] = self.calls.get("market", 0) + 1
            placed = self._answer("market", placed)
        return self._answer("place", placed)

    def find_order(self, client_order_id):
        self._count("find")
        found = [dict(o) for o in self.orders.values() if o["client_order_id"] == client_order_id]
        return self._answer("find", found[0] if found else None)

    def order_status(self, order_id):
        self._count("status")
        return self._answer("status", dict(self.orders[order_id]))

    def cancel_order(self, order_id):
        self._count("cancel")
        if self.orders[order_id]["status"] == self.working:
            self.orders[order_id]["status"] = "canceled"
        return self._answer("cancel", {})

    @property
    def held(self):
        return sum(o["filled_qty"] for o in self.orders.values())

    @property
    def still_open(self):
        return [o for o in self.orders.values() if o["status"] == self.working]


@contextmanager
def quiet():
    with patch("time.sleep"), \
         patch.object(position_monitor, "_notify"), \
         patch.object(order_executor, "_notify"), \
         patch.object(order_submit, "_notify") as notify:
        yield notify


def run(broker, action="BUY_OPEN", shares=100, **options):
    with quiet():
        return order_executor.place_stock_order(broker, "BE", shares, action, **options)


@pytest.mark.parametrize("working", ["new", "open"])
@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("fill_limits", [True, False])
@pytest.mark.parametrize("lose", [
    [("place", 1)], [("place", 2)], [("market", 1)], [("status", 1)], [("status", 2)], [("status", 3)],
    [("cancel", 1)], [("place", 1), ("find", 1)], [("market", 1), ("find", 1)], [("place", 1), ("status", 1)],
], ids=str)
def test_broker_shares_are_engine_shares(lose, fill_limits, action, working):
    broker = Broker(lose, fill_limits, working)
    result = run(broker, action)
    assert broker.held == result["total_filled_qty"] == 100
    assert not broker.still_open and not result["still_working"]


@pytest.mark.parametrize("action", ACTIONS)
def test_order_that_never_arrived_is_sent_again_with_the_same_id(action):
    broker = Broker(drop=[("place", 1)], fill_limits=True)
    result = run(broker, action)
    assert broker.held == result["total_filled_qty"] == 100
    assert len(broker.sent_ids) == 2 and broker.sent_ids[0] == broker.sent_ids[1]


def test_every_order_has_its_own_short_id():
    broker = Broker()
    run(broker)
    assert len(broker.sent_ids) == 7 == len(set(broker.sent_ids))
    assert all(0 < len(i) <= 22 for i in broker.sent_ids)


def test_late_order_is_found_when_the_broker_refuses_the_repeated_id():
    """The first order shows up only after the lookups said it isn't there: the repeated ID is refused, and the order
    it belongs to is carried on with."""
    broker = Broker([("place", 1)], fill_limits=True)
    find, looks = broker.find_order, []

    def late(client_order_id):
        looks.append(client_order_id)
        return find(client_order_id) if len(looks) > 4 else None
    broker.find_order = late
    result = run(broker)
    assert broker.held == result["total_filled_qty"] == 100 and len(broker.orders) == 1


@pytest.mark.parametrize("action", ACTIONS)
def test_no_new_order_while_the_lookup_fails(action):
    broker = Broker([("place", 1), ("find", 0)])
    with quiet() as notify, pytest.raises(OrderUnresolvedError) as error:
        order_executor.place_stock_order(broker, "BE", 100, action)
    assert len(broker.orders) == 1
    assert error.value.client_order_id == broker.sent_ids[0]
    assert "BE" in notify.call_args[0][0]


def test_unresolved_exit_is_looked_up_before_the_retry_sends_anything():
    broker = Broker([("place", 1), ("find", 0)], fill_limits=True)
    with pytest.raises(OrderUnresolvedError) as error:
        run(broker, "SELL_CLOSE")
    broker.lose = set()
    result = run(broker, "SELL_CLOSE", client_order_id=error.value.client_order_id)
    assert len(broker.orders) == 1 and broker.held == result["total_filled_qty"] == 100


@pytest.mark.parametrize("action", ACTIONS)
def test_unreadable_status_is_never_a_fill(action):
    broker = Broker([("status", 0)])
    with quiet() as notify:
        result = order_executor.place_stock_order(broker, "BE", 100, action)
    assert result["total_filled_qty"] == 0 and result["still_working"]
    assert len(broker.orders) == 1 and notify.called


def test_failed_cancel_keeps_the_next_order_back():
    broker = Broker(working="open")
    broker.cancel_order = lambda order_id: (_ for _ in ()).throw(ConnectionError("cancel never arrived"))
    result = run(broker)
    assert len(broker.orders) == 1 and result["still_working"]


@pytest.mark.parametrize("action", ACTIONS)
def test_refused_market_order_keeps_the_shares_already_filled(action):
    broker = Broker()
    place = broker.place_stock_order

    def part_fill_then_refuse(**order):
        if order["order_type"] == "MARKET":
            raise Refusal(403, "asset is halted")
        placed = place(**order)
        if len(broker.orders) == 1:
            broker.orders["o1"].update(filled_qty=40, filled_avg_price=100.0)
        return placed
    broker.place_stock_order = part_fill_then_refuse
    result = run(broker, action)
    assert broker.held == result["total_filled_qty"] == 40


def test_refusal_for_held_shares_is_not_logged_as_missing_funds(caplog):
    broker = Broker()
    broker.place_stock_order = lambda **_: (_ for _ in ()).throw(
        OrderRefusedError("insufficient qty available for order (requested: 60, available: 0)"))
    with caplog.at_level(logging.WARNING), pytest.raises(OrderRefusedError):
        run(broker)
    assert "insufficient funds" not in caplog.text and "insufficient qty available" in caplog.text


@pytest.mark.parametrize("error,refusal", [
    (Refusal(403, "x"), True), (Refusal(422, "x"), True), (Refusal(429, "x"), True), (Refusal(408, "x"), False),
    (Refusal(500, "x"), False), (Refusal(None, "x"), False), (ConnectionError("x"), False),
    (InsufficientFundsError("x"), True),
])
def test_is_refusal(error, refusal):
    assert is_refusal(error) is refusal


@pytest.mark.parametrize("action", EXITS)
@pytest.mark.parametrize("lose", [[("place", 1)], [("place", 1), ("find", 1)]], ids=str)
def test_one_market_order_finds_a_lost_answer(lose, action):
    broker = Broker(lose)
    with quiet():
        order = order_executor.place_stock_market_order(broker, "BE", 100, action)
    assert order["order_id"] == "o1" and broker.held == 100 and len(broker.orders) == 1


def test_client_without_a_lookup_never_resends():
    class NoLookup(Broker):
        find_order = ExecutionClient.find_order
    broker = NoLookup([("place", 1)])
    with quiet(), pytest.raises(OrderUnresolvedError):
        order_executor.place_stock_order(broker, "BE", 100, "BUY_OPEN")
    assert len(broker.orders) == 1


# --- the end-of-day close and orders whose fate was open (review of 2026-12-22) ---


class LongBroker(Broker):
    """Holds 100 shares; what it sells comes off."""

    def get_open_positions(self):
        return {"NVDA": {"qty": self.left}} if self.left else {}

    def get_filled_orders(self, symbol, limit=5):
        return [dict(o, side="sell", filled_at=None) for o in self.orders.values() if o["filled_qty"]]

    @property
    def left(self):
        return 100 - self.held


def _stop_exit(broker):
    monitor = PositionMonitor(broker, SimpleNamespace(get_latest_bar=lambda ticker: None))
    pos = _make_stock_position(signal="BULLISH", shares=100)
    pos.is_closed, pos.exit_reason = True, "hard_stop"
    monitor.add_position(pos)
    with quiet():
        monitor._close_stock_position(pos, "hard_stop")
    return monitor, pos


@pytest.mark.parametrize("filled,status", [(0, "new"), (40, "new"), (40, "canceled"), (0, "rejected"), (100, "filled")])
def test_end_of_day_close_does_not_take_an_old_limit_order_for_the_close(filled, status):
    broker = LongBroker([("place", 1), ("find", 0)])
    monitor, pos = _stop_exit(broker)
    assert pos.unresolved_order_id
    broker.lose = set()
    broker.orders["o1"].update(filled_qty=filled, filled_avg_price=100.0 if filled else None, status=status)
    with quiet():
        monitor.close_all("end_of_day")
    assert broker.left == 0 and not broker.still_open
    assert not pos.close_order_failed and not pos.exit_fill_pending


@pytest.mark.parametrize("filled", [0, 60])
def test_end_of_day_market_order_ended_short_is_followed_by_one_for_the_rest(filled):
    broker, place = LongBroker(), Broker.place_stock_order

    def first_ends_short(**order):
        placed = place(broker, **order)
        if len(broker.orders) == 1:
            broker.orders["o1"].update(filled_qty=filled, status="rejected")
        return placed
    broker.place_stock_order = first_ends_short
    with quiet():
        result = order_executor.place_stock_market_order(broker, "NVDA", 100, "SELL_CLOSE")
    assert broker.left == 0 and result["total_filled_qty"] == 100 and len(broker.orders) == 2


@pytest.mark.parametrize("working", ["new", "open"])
def test_exit_left_resting_is_cancelled_and_sold_at_the_end_of_the_day(working):
    broker = LongBroker([("status", 0), ("cancel", 0)], working=working)
    cancel, broker.cancel_order = broker.cancel_order, lambda order_id: (_ for _ in ()).throw(ConnectionError("down"))
    monitor, pos = _stop_exit(broker)
    assert pos.exit_fill_pending and broker.left == 100 and monitor.has_unfinished_closes()
    broker.lose, broker.cancel_order = set(), cancel
    with quiet():
        monitor.close_all("end_of_day")
    assert broker.left == 0 and not broker.still_open and not monitor.has_unfinished_closes()


def test_late_fill_of_a_pending_exit_reports_its_price_once():
    broker = LongBroker([("status", 0)])
    monitor, pos = _stop_exit(broker)
    corrected = []
    monitor._exit_retry_callback = corrected.append
    broker.lose = set()
    broker.orders["o1"].update(filled_qty=100, filled_avg_price=99.0, status="filled")
    with quiet():
        monitor.close_all("end_of_day")
        monitor.close_all("end_of_day")
    assert corrected == [pos] and pos.exit_fill_price == 99 and broker.left == 0


def test_fills_of_the_working_order_are_not_counted_twice():
    """40 of the market exit's 100 were seen before it was left working; it ends with 60: 40 are still to sell."""
    broker = LongBroker()
    place = Broker.place_stock_order

    def market_fills_40(**order):
        placed = place(broker, **order)
        if order["order_type"] == "MARKET" and not broker.lose:
            broker.orders[placed["order_id"]].update(filled_qty=40, status=broker.working)
        return placed
    broker.place_stock_order = market_fills_40
    monitor, pos = _stop_exit(broker)
    assert pos.exit_fill_pending and pos.exit_partial_qty == 0
    broker.orders[pos.exit_order_id].update(filled_qty=60, status="canceled")
    broker.place_stock_order = lambda **order: place(broker, **order)
    with quiet():
        monitor.close_all("end_of_day")
    assert broker.left == 0


@pytest.mark.parametrize("action", ACTIONS)
def test_one_status_request_that_hangs_does_not_end_the_escalation(action):
    broker, clock = Broker(), [0.0]
    status = broker.order_status

    def first_hangs(order_id):
        if not clock[0]:
            clock[0] += 30
            raise TimeoutError("read timed out")
        return status(order_id)
    broker.order_status = first_hangs
    with patch("time.monotonic", lambda: clock[0]):
        result = run(broker, action)
    assert broker.held == result["total_filled_qty"] == 100 and not broker.still_open


@pytest.mark.parametrize("action", ACTIONS)
def test_waiting_for_a_cancel_ends_when_the_status_requests_hang(action):
    broker, clock = Broker(), [0.0]

    def hangs(order_id):
        clock[0] += 30
        raise TimeoutError("read timed out")
    broker.order_status = hangs
    with patch("time.monotonic", lambda: clock[0]):
        result = run(broker, action)
    assert result["still_working"] and clock[0] <= 150


@pytest.mark.parametrize("action", ACTIONS)
def test_market_order_keeps_the_fills_seen_before_the_status_was_lost(action):
    broker = Broker()
    place, status, reads = broker.place_stock_order, broker.order_status, []

    def market_fills_40(**order):
        placed = place(**order)
        if order["order_type"] == "MARKET":
            broker.orders[placed["order_id"]].update(filled_qty=40, status="new")
        return placed

    def lost_after_the_first(order_id):
        if broker.orders[order_id]["type"] == "MARKET":
            reads.append(order_id)
            if len(reads) > 1:
                raise ConnectionError("down")
        return status(order_id)
    broker.place_stock_order, broker.order_status = market_fills_40, lost_after_the_first
    result = run(broker, action)
    assert broker.held == result["total_filled_qty"] == 40 and result["still_working"]


@pytest.mark.parametrize("missing", ["open", "unknown"])
def test_no_next_order_until_the_cancelled_one_has_ended(missing):
    """TradeStation accepts the cancel while the order still shows as open, or isn't in its list yet."""
    broker = Broker(working="open")
    broker.order_status = lambda order_id: {"status": missing, "filled_qty": 0}
    result = run(broker)
    assert len(broker.orders) == 1 and result["still_working"]


@pytest.mark.parametrize("action", ACTIONS)
def test_an_order_not_found_keeps_its_id(action):
    """Not at the broker when looked for, but it can still arrive: the caller learns the ID, and a retry repeats it."""
    broker = Broker(drop=[("place", n) for n in range(1, 9)])
    with pytest.raises(ConnectionError) as error:
        run(broker, action)
    assert len(set(broker.sent_ids)) == 1 and error.value.client_order_id == broker.sent_ids[0]


def test_a_close_that_failed_is_repeated_with_its_id():
    broker = LongBroker(drop=[("place", n) for n in range(1, 6)])
    monitor, pos = _stop_exit(broker)
    assert pos.close_order_failed and pos.unresolved_order_id == broker.sent_ids[0]
    with quiet():
        monitor.close_all("end_of_day")
    assert set(broker.sent_ids) == {broker.sent_ids[0]} and broker.left == 0
