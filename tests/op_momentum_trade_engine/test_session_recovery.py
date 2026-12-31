"""What an engine restarted during the session takes over: checkpoint file, stub broker, a second engine."""
from dataclasses import fields
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
import pytz

from alpha_tech_tracker.op_momentum_strategy import session_state, trade_engine
from alpha_tech_tracker.op_momentum_strategy.models import ActivePosition, WindowConfig, _D
from alpha_tech_tracker.op_momentum_strategy.position_monitor import PositionMonitor

ET = pytz.timezone("America/New_York")
DAY = date(2026, 12, 30)
NOW = ET.localize(datetime(2026, 12, 30, 10, 30))
FILLED = {"status": "filled", "filled_qty": 100, "filled_avg_price": 100}


class StubBroker:
    def __init__(self, held=None, orders=None):
        self.held = {} if held is None else held
        self.orders = {} if orders is None else orders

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


@pytest.fixture
def alerts(monkeypatch, tmp_path):
    sent = []
    monkeypatch.setattr(session_state, "STATE_DIR", tmp_path)
    monkeypatch.setattr(trade_engine, "_notify", sent.append)
    monkeypatch.setattr(trade_engine, "_now_et", lambda: NOW)
    monkeypatch.setattr(trade_engine.time, "sleep", lambda seconds: None)
    return sent


def _restart(broker, **options):
    engine = trade_engine.OpMomentumTradeEngine(broker, windows=[WindowConfig("W1", "09:30", 3)], **options)
    engine._monitor = PositionMonitor(broker, signal_engine=None)
    engine._restore_session(DAY)
    return engine


def _tracked(engine):
    return {p.ticker: p for p in engine._monitor.get_all_positions()}


def test_every_field_of_a_position_survives_the_checkpoint():
    samples = {"bool": True, "int": 7, "str": "text", "Decimal": Decimal("1.5"), "datetime": NOW}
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


def test_a_close_cut_off_by_the_restart_is_tried_again(alerts):
    # closed in the engine, saved before any order was known
    session_state.save([_closed(exit_fill_price=None, exit_order_id=None)], DAY)

    assert _tracked(_restart(StubBroker(held={"BBB": 100})))["BBB"].close_order_failed


def test_shares_of_another_position_in_the_ticker_are_not_taken_for_a_failed_close(alerts):
    session_state.save([_closed(exit_fill_price=None, exit_order_id=None),
                        _position("BBB", entry_order_id="second")], DAY)
    broker = StubBroker(held={"BBB": 100}, orders={"second": FILLED})

    engine = _restart(broker)

    assert [p.close_order_failed for p in engine._monitor.get_all_positions()] == [False, False]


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

    assert _doubledown_engine([_position(), _closed()], monkeypatch, now=before)._dd_fired == set()


def test_a_first_start_during_the_session_leaves_the_doubledown_alone(alerts, monkeypatch):
    assert _doubledown_engine([], monkeypatch)._dd_fired == set()
