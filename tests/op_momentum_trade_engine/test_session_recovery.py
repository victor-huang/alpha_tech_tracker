"""What an engine restarted during the session takes over: checkpoint file, stub broker, a second engine."""
from dataclasses import fields
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import Mock

import pytest
import pytz

from alpha_tech_tracker.op_momentum_strategy import order_submit, position_monitor, session_state, trade_engine
from alpha_tech_tracker.op_momentum_strategy.models import ActivePosition, WindowConfig, _D
from alpha_tech_tracker.op_momentum_strategy.position_monitor import PositionMonitor

ET = pytz.timezone("America/New_York")
DAY = date(2026, 12, 30)
NOW = ET.localize(datetime(2026, 12, 30, 10, 30))
FILLED = {"status": "filled", "filled_qty": 100, "filled_avg_price": 100}


class StubBroker:
    def __init__(self, held=None, orders=None, today=()):
        self.held = {} if held is None else held
        self.orders = {} if orders is None else orders
        self.today = today  # the day's orders, or the error the request ends in
        self.placed, self.cancelled = [], []

    def get_todays_orders(self, symbol):
        if isinstance(self.today, Exception):
            raise self.today
        return [o for o in self.today if o["symbol"] == symbol]

    def get_filled_orders(self, symbol, limit=5):
        return [dict(o, filled_at=o["submitted_at"]) for o in self.get_todays_orders(symbol) if o["filled_qty"]]

    def get_stock_quote(self, symbol, **options):
        raise ConnectionError("no quote")

    def find_order(self, client_order_id):
        raise LookupError("was not sent by this client")

    def place_stock_order(self, **order):
        self.placed.append(order)
        self.orders["new"] = {"order_id": "new", "status": "filled", "filled_qty": order["quantity"],
                              "filled_avg_price": 95}
        return self.orders["new"]

    def cancel_order(self, order_id):
        self.cancelled.append(order_id)

    def get_open_positions(self):
        if isinstance(self.held, Exception):
            raise self.held
        return {symbol: {"qty": float(qty)} for symbol, qty in self.held.items()}

    def order_status(self, order_id):
        order = self.orders.get(order_id, ConnectionError("no answer"))
        if isinstance(order, Exception):
            raise order
        return order


def _position(ticker="AAA", **overrides):
    values = dict(
        ticker=ticker, signal="BULLISH", option_symbol="", entry_order_id=f"entry-{ticker}", contracts=0,
        entry_stock_price=_D("100"), or_high=_D("101"), or_low=_D("99"), or_range=_D("2"),
        hard_stop_price=_D("100"), fallback_price=_D("100"), trade_type="stock", shares=100,
        entry_time=NOW - timedelta(minutes=40), entry_fill_price=_D("100"), window_label="W1",
        slot_capital=_D("10000"),
    )
    values.update(overrides)
    return ActivePosition(**values)


def _closed(ticker="BBB", **overrides):
    values = dict(is_closed=True, exit_reason="hard_stop", exit_order_id=f"exit-{ticker}", exit_fill_price=_D("90"))
    values.update(overrides)
    return _position(ticker, **values)


def _order(ticker="BBB", order_id="exit-1", side="sell", status="filled", filled=100, at=NOW, **overrides):
    return dict({"symbol": ticker, "order_id": order_id, "side": side, "status": status, "quantity": 100.0,
                 "filled_qty": float(filled), "filled_avg_price": 90.0 if filled else None, "order_type": "Market",
                 "submitted_at": at}, **overrides)


def _cut_off(**overrides):
    """Closed in the engine, saved before any order was known."""
    values = dict(exit_fill_price=None, exit_order_id=None, exit_time=NOW - timedelta(minutes=1))
    values.update(overrides)
    return _closed(**values)


@pytest.fixture
def alerts(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(session_state, "STATE_DIR", tmp_path)
    monkeypatch.setattr(trade_engine, "_notify", sent.append)
    monkeypatch.setattr(position_monitor, "_notify", sent.append)
    monkeypatch.setattr(order_submit, "_notify", sent.append)
    monkeypatch.setattr(trade_engine, "_now_et", lambda: NOW)
    monkeypatch.setattr(position_monitor, "_now_et", lambda: NOW)
    monkeypatch.setattr(trade_engine.time, "sleep", lambda seconds: None)
    return sent


def _restart(broker, **options):
    engine = trade_engine.OpMomentumTradeEngine(broker, windows=[WindowConfig("W1", "09:30", 3)], **options)
    engine._monitor = PositionMonitor(broker, signal_engine=Mock(), close_callback=engine._on_position_closed,
                                      exit_retry_callback=engine._on_exit_fill_corrected,
                                      save_callback=engine._flush_session_state)
    engine._restore_session(DAY)
    return engine


def _tracked(engine):
    return {p.ticker: p for p in engine._monitor.get_all_positions()}


def test_every_field_of_a_position_survives_the_checkpoint():
    samples = {"bool": True, "int": 7, "str": "text", "Decimal": Decimal("1.5"), "datetime": NOW,
               "dict": {"order": 5}, "list": ["order"]}
    values = {}
    for field in fields(ActivePosition):
        kind = field.type if isinstance(field.type, type) else field.type.__args__[0]  # Optional[...]
        values[field.name] = samples[kind.__name__]
    position = ActivePosition(**values)

    assert ActivePosition.from_dict(position.to_dict()) == position


def test_an_open_position_is_kept_when_its_order_status_cannot_be_read(alerts):
    session_state.save([_position()], DAY)

    engine = _restart(StubBroker(held={"AAA": 100}))

    assert not _tracked(engine)["AAA"].is_closed


@pytest.mark.parametrize("order", [ConnectionError("no answer"), {"status": "canceled", "filled_qty": 0}])
def test_a_filled_position_is_kept_with_an_alert_when_the_broker_does_not_answer(alerts, order):
    session_state.save([_position()], DAY)

    engine = _restart(StubBroker(held=ConnectionError("no answer"), orders={"entry-AAA": order}))

    assert "AAA" in _tracked(engine)
    assert len(alerts) == 1 and "AAA" in alerts[0]


@pytest.mark.parametrize("filled_qty", [40, 0])  # 0: an earlier order of the entry had filled
def test_an_entry_whose_last_order_was_cancelled_is_kept_when_the_broker_holds_it(alerts, filled_qty):
    session_state.save([_position(shares=40)], DAY)
    order = {"status": "canceled", "filled_qty": filled_qty}

    engine = _restart(StubBroker(held={"AAA": 40}, orders={"entry-AAA": order}))

    assert _tracked(engine)["AAA"].shares == 40


def test_an_entry_that_never_filled_is_dropped_with_an_alert(alerts):
    session_state.save([_position(entry_fill_price=None)], DAY)
    order = {"status": "canceled", "filled_qty": 0}

    engine = _restart(StubBroker(orders={"entry-AAA": order}))

    assert _tracked(engine) == {}
    assert len(alerts) == 1 and "AAA" in alerts[0]


def test_a_positions_request_that_fails_once_is_asked_again(alerts):
    session_state.save([_position()], DAY)
    broker = StubBroker(orders={"entry-AAA": {"status": "canceled", "filled_qty": 0}})
    answers = [ConnectionError("no answer"), {"AAA": {"qty": 100.0}}]

    def positions():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    broker.get_open_positions = positions

    assert "AAA" in _tracked(_restart(broker)) and alerts == []


def test_a_failed_close_is_tried_again(alerts):
    session_state.save([_closed(exit_fill_price=None, exit_order_id=None, close_order_failed=True,
                                close_retry_count=3, close_alert_sent=True)], DAY)

    engine = _restart(StubBroker(held={"BBB": 100}))

    position = _tracked(engine)["BBB"]
    assert position.close_order_failed and position.close_retry_count == 0 and not position.close_alert_sent
    assert engine._monitor.has_unfinished_closes()
    assert len(alerts) == 1 and "BBB" in alerts[0]


@pytest.mark.parametrize("unresolved", [None, "id-of-the-old-process"])
def test_a_close_that_never_reached_the_broker_is_sent_once(alerts, unresolved):
    session_state.save([_cut_off(unresolved_order_id=unresolved)], DAY)
    broker = StubBroker(held={"BBB": 100})

    engine = _restart(broker)
    engine._monitor.close_all()
    engine._monitor.close_all()

    assert [(o["quantity"], o["trade_action"]) for o in broker.placed] == [(100, "SELL_CLOSE")]
    assert not engine._monitor.has_unfinished_closes()


def test_a_close_that_filled_during_the_restart_is_booked_and_not_sent_again(alerts):
    session_state.save([_cut_off(unresolved_order_id="x")], DAY)
    broker = StubBroker(held={"BBB": 100}, today=[_order()])  # the positions list lags behind

    engine = _restart(broker)
    engine._monitor.close_all()

    assert broker.placed == [] and _tracked(engine)["BBB"].exit_fill_price == 90
    assert engine._daily_realized_pnl == _D("-1000")


def test_a_close_still_working_is_followed_and_not_sent_again(alerts):
    session_state.save([_cut_off()], DAY)
    working = _order(status="open", filled=0, order_type="Limit")
    broker = StubBroker(held={"BBB": 100}, orders={"exit-1": dict(FILLED, filled_avg_price=90)}, today=[working])

    engine = _restart(broker)
    assert broker.cancelled == ["exit-1"]
    engine._monitor._follow_pending_exits()

    assert broker.placed == [] and engine._daily_realized_pnl == _D("-1000")


def test_nothing_is_sent_while_the_broker_does_not_answer(alerts):
    session_state.save([_cut_off()], DAY)
    broker = StubBroker(held={"BBB": 100}, today=ConnectionError("no answer"))

    engine = _restart(broker)
    engine._monitor.close_all()
    assert broker.placed == [] and engine._monitor.has_unfinished_closes()

    broker.today = ()
    engine._monitor.close_all()
    assert len(broker.placed) == 1


@pytest.mark.parametrize("signal, held", [("BULLISH", -100), ("BEARISH", 100)])
def test_a_position_the_other_way_is_not_added_to(alerts, signal, held):
    session_state.save([_cut_off(signal=signal)], DAY)
    broker = StubBroker(held={"BBB": held}, orders={"entry-BBB": FILLED})

    engine = _restart(broker)
    engine._monitor.close_all()

    assert broker.placed == [] and any("BBB" in a for a in alerts)


def test_the_close_of_a_running_position_does_not_add_to_one_the_other_way(alerts):
    broker = StubBroker(held={"AAA": -100}, orders={"entry-AAA": FILLED})
    engine = _restart(broker)
    engine._monitor.add_position(_position())

    engine._monitor.close_all()

    assert broker.placed == []


def test_an_entry_that_never_filled_is_dropped_when_the_account_is_the_other_way(alerts):
    session_state.save([_position()], DAY)
    broker = StubBroker(held={"AAA": -100}, orders={"entry-AAA": {"status": "canceled", "filled_qty": 0}})

    assert _tracked(_restart(broker)) == {}


def test_shares_sold_before_the_restart_are_not_counted_again(alerts):
    # 60 of 100 were sold and recorded apart, the close of the other 40 failed
    session_state.save([
        _closed(shares=40, slot_capital=_D("4000"), exit_fill_price=None, close_order_failed=True,
                exit_order_id="exit-1", exit_time=NOW - timedelta(minutes=2), accounted_fills={"exit-1": 60}),
        _closed(shares=60, slot_capital=_D("6000"), is_qty_sync_close=True, entry_order_id="entry-BBB",
                exit_time=NOW - timedelta(minutes=1)),
    ], DAY)
    broker = StubBroker(held={"BBB": 40}, today=[_order(status="canceled", filled=60)])

    engine = _restart(broker)
    engine._monitor.close_all()

    assert [o["quantity"] for o in broker.placed] == [40]


def test_shares_of_another_position_in_the_ticker_are_not_sold_for_a_lost_close(alerts):
    session_state.save([_cut_off(), _position("BBB", entry_order_id="second")], DAY)
    broker = StubBroker(held={"BBB": 100}, orders={"second": FILLED})

    engine = _restart(broker)

    engine._monitor.close_all()  # sells the second position's 100, not 200

    assert [o["quantity"] for o in broker.placed] == [100]


def test_an_option_close_still_working_is_cancelled_before_another_is_sent(alerts):
    symbol = "BBB270115C00100000"
    session_state.save([_cut_off(trade_type="options", option_symbol=symbol, shares=0, contracts=2)], DAY)
    broker = StubBroker(held={symbol: 2}, today=[_order(symbol, status="open", filled=0, quantity=2.0)])

    engine = _restart(broker)

    assert broker.cancelled == ["exit-1"] and engine._monitor.has_unfinished_closes()
    broker.today = [_order(symbol, filled=2, quantity=2.0)]
    engine._monitor.close_all()
    position = _tracked(engine)["BBB"]
    assert (position.closed_contracts, position.exit_fill_price) == (2, 90)


@pytest.mark.parametrize("sold", [40, 100])
def test_the_checkpoint_of_a_sale_by_hand_does_not_count_its_shares_twice(alerts, sold):
    broker = StubBroker(held={"AAA": 100 - sold} if sold < 100 else {}, orders={"entry-AAA": FILLED},
                        today=[_order("AAA", "by-hand", filled=sold)])
    engine = _restart(broker)
    engine._monitor.add_position(_position())
    engine._monitor._sync_open_position_qtys()

    again = _restart(broker)
    engine_pnl = -10 * sold

    assert sum(p.shares for p in again._monitor.get_all_positions()) == 100
    assert again._window_primary_deployed == {"W1": _D("10000")}
    assert again._daily_realized_pnl == engine_pnl == engine._daily_realized_pnl


def test_the_checkpoint_of_a_sale_by_hand_seen_at_the_close_does_not_count_its_shares_twice(alerts):
    broker = StubBroker(held={"AAA": 60}, orders={"entry-AAA": FILLED},
                        today=[_order("AAA", "by-hand", filled=40, at=NOW - timedelta(minutes=5))])
    engine = _restart(broker)
    engine._monitor.add_position(_position())
    saved = []
    save = engine._monitor._close_callback
    engine._monitor._close_callback = lambda pos: (
        saved.append(sum(p.shares for p in engine._monitor.get_all_positions())), save(pos))

    engine._monitor.close_all()

    assert saved == [100, 100] and [o["quantity"] for o in broker.placed] == [60]


def test_an_entry_still_working_is_followed_after_the_restart(alerts, monkeypatch):
    followed = []
    monkeypatch.setattr(trade_engine.OpMomentumTradeEngine, "_follow_entry_in_background",
                        lambda self, pos, order, tracked: followed.append((pos.ticker, order, tracked)))
    session_state.save([_position("AAA"), _position("BBB", shares=40, entry_earlier_qty=10)], DAY)
    broker = StubBroker(held={"BBB": 40}, orders={
        "entry-AAA": {"status": "open", "filled_qty": 0},
        # 30 of it were counted before the restart
        "entry-BBB": {"status": "partially_filled", "filled_qty": 35, "filled_avg_price": 100}})

    engine = _restart(broker)

    assert followed == [("AAA", {"order_id": "entry-AAA"}, False),
                        ("BBB", {"order_id": "entry-BBB", "earlier_filled_qty": 10}, True)]
    assert list(_tracked(engine)) == ["BBB"]


def test_a_finished_close_is_left_alone(alerts):
    session_state.save([_closed()], DAY)

    engine = _restart(StubBroker())

    assert not engine._monitor.has_unfinished_closes() and alerts == []


def test_the_days_loss_counts_after_any_number_of_restarts(alerts):
    option = _closed("CCC", trade_type="options", option_symbol="CCC270115C00100000", shares=0,
                     closed_contracts=10, entry_fill_price=_D("5"), exit_fill_price=_D("2"))
    by_hand = _closed("DDD", exit_reason="manual_close", is_qty_sync_close=True, shares=50,
                      slot_capital=_D("5000"))
    session_state.save([_closed(), option, by_hand], DAY)

    for _ in range(3):
        engine = _restart(StubBroker(), daily_max_loss_usd=4000)

        assert engine._daily_realized_pnl == _D("-4500")  # -1000, -3000, -500
        assert engine._is_circuit_breaker_tripped()
        engine._flush_session_state()


def test_a_close_by_hand_is_saved_and_restored_apart_from_the_position(alerts):
    engine = _restart(StubBroker())
    engine._monitor.add_position(_closed("DDD", is_qty_sync_close=True))
    engine._flush_session_state()

    monitor = _restart(StubBroker())._monitor

    assert monitor._positions == [] and [p.ticker for p in monitor._qty_sync_closes] == ["DDD"]


def test_a_closed_trade_keeps_its_slot_and_a_re_entry_takes_none(alerts):
    session_state.save([
        _position(), _closed(), _closed("BBB", trailing_arm_price=_D("102"), entry_order_id="re-entry"),
        _position("DDD", shares=50), _closed("DDD", shares=50, is_qty_sync_close=True, entry_order_id="entry-DDD"),
    ], DAY)
    broker = StubBroker(held={"AAA": 100, "DDD": 50}, orders={"entry-AAA": FILLED, "entry-DDD": FILLED})

    engine = _restart(broker)

    assert engine._window_state["W1"]["open_position_count"] == 3  # AAA, BBB, DDD


def _doubledown_engine(positions, monkeypatch, now=NOW):
    monkeypatch.setattr(trade_engine, "_now_et", lambda: now)
    session_state.save(positions, DAY)
    broker = StubBroker(held={"AAA": 100}, orders={"entry-AAA": FILLED})
    return _restart(broker, enable_doubledown=True, doubledown_start_min=15)  # checked at 10:00


def test_a_doubledown_whose_time_has_passed_does_not_fire_after_the_restart(alerts, monkeypatch):
    assert _doubledown_engine([_position(), _closed()], monkeypatch)._dd_fired == {"W1"}


def test_a_doubledown_still_ahead_is_left_to_fire(alerts, monkeypatch):
    before = ET.localize(datetime(2026, 12, 30, 9, 50))

    engine = _doubledown_engine([_position(), _closed()], monkeypatch, now=before)

    assert engine._dd_fired == set() and list(engine._dd_timers) == ["W1"]
    first = engine._dd_timers["W1"]
    engine._schedule_dd_check_for_window(engine._windows[0])
    assert engine._dd_timers["W1"] is first  # never two checks for one window
    first.cancel()


def test_capital_a_doubledown_took_is_not_returned_by_the_restart(alerts, monkeypatch):
    addon = _position(entry_order_id="add-on", is_doubledown_addon=True, slot_capital=_D("9000"))
    monkeypatch.setattr(StubBroker, "order_status", lambda self, order_id: FILLED)

    engine = _doubledown_engine([_position(), _closed(), addon], monkeypatch)

    assert engine._window_returned["W1"] == 0  # 10,000 - 1,000 lost - 9,000 in the add-on


def test_a_first_start_during_the_session_leaves_the_doubledown_alone(alerts, monkeypatch):
    assert _doubledown_engine([], monkeypatch)._dd_fired == set()


@pytest.mark.parametrize("opened", ["2026-12-30T15:29:30Z", NOW.astimezone(pytz.utc)])  # TradeStation, Alpaca
def test_an_exit_is_found_by_its_time_in_either_brokers_format(alerts, opened):
    early = _order(order_id="before-the-close", at="2026-12-30T15:20:00Z" if isinstance(opened, str)
                   else NOW - timedelta(minutes=10))
    session_state.save([_cut_off()], DAY)

    engine = _restart(StubBroker(today=[_order(side="Sell", at=opened), early]))

    assert _tracked(engine)["BBB"].exit_order_id == "exit-1"


def test_a_close_taken_for_done_is_sent_when_the_broker_shows_the_shares_again(alerts):
    session_state.save([_cut_off(exit_time=NOW - timedelta(minutes=20))], DAY)
    broker = StubBroker()
    engine = _restart(broker)
    engine._monitor.close_all()
    assert broker.placed == []  # the broker holds nothing

    broker.held = {"BBB": 100}
    engine._monitor.close_all()

    assert [o["quantity"] for o in broker.placed] == [100]


def test_the_reconciliation_reopens_a_close_the_broker_still_holds_shares_for(alerts):
    session_state.save([_cut_off(exit_time=NOW - timedelta(minutes=20))], DAY)
    broker = StubBroker()
    engine = _restart(broker)
    assert not engine._monitor.has_unfinished_closes()

    broker.held = {"BBB": 100}
    engine._monitor._reconcile_stuck_positions()

    assert engine._monitor.has_unfinished_closes()


def test_only_the_rest_of_a_partly_filled_exit_is_sent(alerts):
    session_state.save([_cut_off(), _position("BBB", entry_order_id="second")], DAY)
    broker = StubBroker(held={"BBB": 160}, orders={"second": FILLED},
                        today=[_order(status="canceled", filled=40)])

    engine = _restart(broker)
    assert engine._daily_realized_pnl == _D("-400")
    lost = next(p for p in engine._monitor._positions if p.is_closed)
    engine._monitor._close_stock_position(lost, "end_of_day")

    assert [o["quantity"] for o in broker.placed] == [60]
    broker.today = ()
    assert _restart(broker)._window_returned["W1"] >= _D("9600")  # the parts add up to one slot


@pytest.mark.parametrize("kind", ["stock", "options"])
def test_a_cancel_that_fails_does_not_stop_the_engine(alerts, kind):
    symbol = "BBB270115C00100000" if kind == "options" else "BBB"
    values = dict(trade_type="options", option_symbol=symbol, shares=0, contracts=2) if kind == "options" else {}
    session_state.save([_cut_off(**values)], DAY)
    broker = StubBroker(held={symbol: 2}, orders={"exit-1": {"status": "pending_cancel", "type": "limit"}}, today=[
        _order(symbol, status="pending_cancel", filled=0, quantity=2.0, order_type="Limit")])
    broker.cancel_order = Mock(side_effect=ConnectionError("too late"))

    engine = _restart(broker)

    assert broker.cancel_order.called and engine._monitor.has_unfinished_closes() and broker.placed == []


def test_a_replaced_order_is_not_waited_for(alerts):
    session_state.save([_cut_off()], DAY)
    broker = StubBroker(held={"BBB": 100}, today=[_order(status="replaced", filled=0)])

    _restart(broker)._monitor.close_all()

    assert len(broker.placed) == 1


def test_a_sale_by_hand_before_the_close_is_not_taken_for_a_part_of_it(alerts):
    broker = StubBroker(held={"AAA": 50}, orders={"entry-AAA": FILLED},
                        today=[_order("AAA", "by-hand", filled=50, at=NOW - timedelta(minutes=5))])
    engine = _restart(broker)
    engine._monitor.add_position(_position())
    broker.place_stock_order = Mock(side_effect=ConnectionError("lost"))
    engine._monitor.close_all()

    broker.today.append(_order("AAA", "exit", filled=50, quantity=50.0, filled_avg_price=75.0))
    broker.held = {}
    again = _restart(broker)

    assert again._daily_realized_pnl == _D("-1750")  # 50 at 90 and 50 at 75


def test_an_option_entry_still_working_is_cancelled_and_kept(alerts):
    symbol = "AAA270115C00100000"
    session_state.save([_position(trade_type="options", option_symbol=symbol, shares=0, contracts=2)], DAY)
    broker = StubBroker(orders={"entry-AAA": {"status": "open", "filled_qty": 0}})

    engine = _restart(broker)

    assert "AAA" in _tracked(engine) and broker.cancelled == ["entry-AAA"] and "AAA" in alerts[0]


OPTION = "BBB270115C00100000"


def test_an_options_earlier_part_fills_are_not_sold_again_after_a_restart(alerts, monkeypatch):
    # 5 contracts go out in tranches of 2: the first fills in two orders, the third fills nothing
    fills = iter([("e1", 1), ("e2", 1), ("e3", 1)])

    def tranches(contracts, fills_by_order=None, **_):
        for order_id, qty in fills:
            fills_by_order[order_id] = qty
        return {"order_id": "e3"}, 3

    monkeypatch.setattr(position_monitor, "place_option_order_in_tranches", tranches)
    today = [_order(OPTION, order_id, filled=1, quantity=2.0) for order_id in ("e1", "e2", "e3")]
    broker = StubBroker(held={OPTION: 5})
    engine = _restart(broker)
    engine._monitor.add_position(_position("BBB", trade_type="options", option_symbol=OPTION, shares=0, contracts=5))
    engine._monitor.close_all("hard_stop")
    engine._flush_session_state()
    broker.held, broker.today = {OPTION: 2}, today

    position = _tracked(_restart(broker))["BBB"]

    assert (position.contracts, position.closed_contracts, position.close_order_failed) == (2, 3, True)


def test_contracts_sold_before_a_partly_filled_close_keep_their_pnl(alerts):
    session_state.save([_cut_off(trade_type="options", option_symbol=OPTION, shares=0, contracts=3, closed_contracts=2,
                                 close_order_failed=True, accounted_fills={"e1": 2})], DAY)
    broker = StubBroker(held={OPTION: 2}, today=[
        _order(OPTION, "e1", filled=2, quantity=2.0), _order(OPTION, "e2", status="canceled", filled=1, quantity=3.0)])

    engine = _restart(broker)

    left = next(p for p in engine._monitor._positions)
    part = next(p for p in engine._monitor._qty_sync_closes)
    assert (part.contracts, part.closed_contracts) == (1, 0)
    assert (left.contracts, left.closed_contracts) == (2, 2)


@pytest.mark.parametrize("side", ["sell", "SellShort"])
def test_orders_of_another_trade_in_the_ticker_are_not_taken_for_a_lost_exit(alerts, side):
    # the double-down was sold in two orders; the primary's own close never reached the broker
    other = _closed(shares=100, entry_order_id="second", exit_order_id="s2", order_ids=["s1", "s2"],
                    is_doubledown_addon=True)
    if side == "SellShort":  # an opening order nobody recorded
        other = _closed("CCC")
    session_state.save([_cut_off(), other], DAY)
    broker = StubBroker(held={"BBB": 100}, today=[_order(order_id="s1", side=side)])

    engine = _restart(broker)
    engine._monitor.close_all()

    assert [o["quantity"] for o in broker.placed] == [100]


def test_two_lost_exits_do_not_take_the_same_orders(alerts):
    sold_at = NOW - timedelta(minutes=3)
    session_state.save([_cut_off(exit_time=sold_at),
                        _cut_off(exit_time=sold_at, entry_order_id="second", is_doubledown_addon=True)], DAY)
    broker = StubBroker(held={"BBB": 100}, today=[
        _order(order_id="s1", status="canceled", filled=60), _order(order_id="s2", filled=40, quantity=40.0)])

    engine = _restart(broker)
    engine._monitor.close_all()

    assert [o["quantity"] for o in broker.placed] == [100]


def test_the_orders_of_an_exit_and_an_entry_are_noted(alerts, monkeypatch):
    monkeypatch.setattr(position_monitor, "place_stock_order", lambda **_: {
        "order_id": "s2", "total_filled_qty": 100, "avg_fill_price": 95, "order_ids": ["s1", "s2"]})
    engine = _restart(StubBroker(held={"AAA": 100}))
    engine._monitor._signal_engine.get_latest_bar.return_value = None
    position = _position(order_ids=["b1"])
    engine._monitor.add_position(position)

    engine._monitor._close_position(position, "hard_stop")

    assert position.order_ids == ["b1", "s1", "s2"]


@pytest.mark.parametrize("today,known,sent", [
    ([], [], 1),
    ([_order(order_id="new-entry", side="buy", status="partially_filled")], [], 0),  # an entry still filling, or by hand
    ([_order(order_id="b2", side="buy", at=NOW - timedelta(minutes=39))], ["b2"], 1),
    (ConnectionError("no answer"), [], 0),
])
def test_a_close_is_reopened_only_for_its_own_shares(alerts, today, known, sent):
    session_state.save([_cut_off(exit_time=NOW - timedelta(minutes=20), order_ids=known)], DAY)
    broker = StubBroker()
    engine = _restart(broker)
    assert _tracked(engine)["BBB"].close_order_reconciled

    broker.held, broker.today = {"BBB": 100}, today
    engine._monitor.close_all()

    assert len(broker.placed) == sent


@pytest.mark.parametrize("reason", ["hard_stop", "end_of_day"])
def test_a_close_is_saved_before_its_order_is_sent(alerts, reason):
    session_state.save([_position("BBB")], DAY)
    broker = StubBroker(held={"BBB": 100}, orders={"entry-BBB": FILLED})
    engine = _restart(broker)

    class Killed(BaseException):
        pass

    def killed(**order):
        broker.today = [_order(status="new", filled=0, order_type="Market")]
        raise Killed

    engine._monitor._signal_engine.get_latest_bar.return_value = None
    broker.place_stock_order, sender = killed, broker.place_stock_order
    with pytest.raises(Killed):
        engine._monitor._close_position(engine._monitor._positions[0], reason)

    broker.place_stock_order = sender
    again = _restart(broker)
    again._monitor.close_all()

    assert broker.placed == []  # the order of the killed process is still working
    assert _tracked(again)["BBB"].exit_order_id == "exit-1"


def test_no_entry_is_followed_before_every_position_is_back(alerts, monkeypatch):
    session_state.save([_position("AAA"), _position("CCC")], DAY)
    working = {"status": "partially_filled", "filled_qty": 50, "filled_avg_price": 100}
    broker = StubBroker(held={"AAA": 50, "CCC": 100}, orders={"entry-AAA": working, "entry-CCC": FILLED})
    seen = []
    monkeypatch.setattr(trade_engine.OpMomentumTradeEngine, "_follow_entry_in_background",
                        lambda self, *a, **k: seen.append(sorted(p.ticker for p in self._monitor.get_all_positions())))

    _restart(broker)

    assert seen == [["AAA", "CCC"]]
