import csv
import json
import threading
from datetime import date, datetime, timedelta
from decimal import Decimal

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy import wave_strategy_runner as runner_module
from alpha_tech_tracker.op_momentum_strategy.position_sizer import InsufficientBuyingPowerError
from alpha_tech_tracker.op_momentum_strategy.strategies import runner as base_runner
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import (
    BAR_CLOSE,
    ENTER,
    EXIT,
    MOC,
    MOO,
    MOVE_STOP,
    STOP,
    Intent,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.specs import build_setup_spec
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import LiveTrade
from alpha_tech_tracker.op_momentum_strategy.wave_strategy_runner import WaveStrategyRunner

SESSION = date(2026, 10, 6)


def _ts(text):
    return ET.localize(datetime.strptime(text, "%Y-%m-%d %H:%M"))


class _Clock:
    def __init__(self, text):
        self.value = _ts(text)

    def __call__(self):
        return self.value


def _bars(closes_by_time):
    index = pd.DatetimeIndex([_ts(t) for t in closes_by_time])
    closes = list(closes_by_time.values())
    return pd.DataFrame({"open": closes, "high": closes, "low": closes, "close": closes}, index=index)


def _runner(tmp_path, mocker, tickers=("AMD",), **kwargs):
    notes = []
    runner = WaveStrategyRunner(
        {t: [build_setup_spec("drive long")] for t in tickers}, mocker.Mock(), state_file=tmp_path / "state.json",
        trades_dir=tmp_path, notify=notes.append, now=_Clock("2026-10-06 09:35"), releases_loader=lambda t: [],
        daily_closes_loader=lambda tickers, session: {}, trend_daily_loader=lambda tickers, session: {},
        short_setups=[], **kwargs)
    runner.strategy.start_session(SESSION, {t: _bars({"2026-10-06 09:30": 100.0}) for t in tickers})
    return runner, notes


def _trade(ticker="AMD", setup="drive long", side=1, entry=100.0, stop=99.0, exit_mode="eod"):
    return LiveTrade(ticker=ticker, setup=setup, exit_mode=exit_mode, entry_time=_ts("2026-10-06 09:30"), side=side,
                     entry=entry, stop=stop, risk=None if stop is None else abs(entry - stop))


def _enter(runner, trade, order=BAR_CLOSE):
    action = "BUY" if trade.side == 1 else "SHORT"
    runner._on_intent(Intent(ENTER, f"{action} {trade.ticker}", action, trade, trade.ticker, trade.setup,
                             trade.entry, order))


def _exit(runner, trade, price, order=STOP):
    action = "SOLD" if trade.side == 1 else "COVERED"
    runner._on_intent(Intent(EXIT, f"{action} {trade.ticker}", action, trade, trade.ticker, trade.setup, price, order))


def _live_runner(tmp_path, mocker, **kwargs):
    mocker.patch.object(base_runner, "place_stock_order", return_value={"order_id": "o1", "filled_avg_price": 100.0})
    return _runner(tmp_path, mocker, mock=False, execution_client=mocker.Mock(), **kwargs)


def _close_outcomes(mocker, runner, outcomes):
    """Patch the broker close: each call takes the next outcome (True fills at 99, False fails, an exception raises)."""
    def close(pos, reason, exit_stock_price_override=None, order_options=None):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        pos.close_order_failed = not outcome
        if outcome:
            pos.exit_fill_price = Decimal("99.0")

    return mocker.patch.object(runner.position_monitor, "_close_stock_position", side_effect=close)


def _rows(tmp_path):
    with open(tmp_path / f"wave_strategy_engine_trades_{SESSION}.csv", newline="") as handle:
        return list(csv.DictReader(handle))


class TestEntries:
    def test_mock_entry_fills_at_the_strategys_price_with_a_slot_sized_position(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=20000, slots=10)

        _enter(runner, _trade(entry=480.5))

        pos = runner.open_positions()[0]
        assert (pos.signal, pos.shares, pos.entry_stock_price, pos.hard_stop_price) == (
            "BULLISH", 4, Decimal("480.5"), Decimal("99.0"))
        assert _rows(tmp_path)[0]["price"] == "480.5000"

    def test_a_short_entry_opens_a_bearish_position(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)

        _enter(runner, _trade(setup="short drive", side=-1, stop=101.0))

        assert runner.open_positions()[0].signal == "BEARISH"

    def test_skips_when_every_slot_is_taken(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, tickers=("AMD", "APP", "MU"), balance=20000, slots=2)
        for ticker in ("AMD", "APP"):
            _enter(runner, _trade(ticker=ticker))
        for pos in runner.open_positions():
            pos.entry_stock_price = Decimal("1")  # leaves the balance free, so only the slot count can block

        _enter(runner, _trade(ticker="MU"))

        assert [p.ticker for p in runner.open_positions()] == ["AMD", "APP"]

    def test_skips_when_the_free_balance_is_short_of_a_slot(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=2000, slots=2)
        _enter(runner, _trade(ticker="AMD", entry=10.0))
        runner.open_positions()[0].entry_stock_price = Decimal("19.0")  # 100 shares now cost 1,900 of the 2,000

        _enter(runner, _trade(ticker="APP"))

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]

    def test_skips_a_ticker_priced_above_the_slot(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=1000, slots=2)

        _enter(runner, _trade(entry=600.0))

        assert runner.open_positions() == []

    def test_rounds_to_the_nearest_share_up_to_the_overfill_cap(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=10000, slots=10)

        _enter(runner, _trade(entry=378.0))

        assert runner.open_positions()[0].shares == 3

    def test_buys_one_share_of_a_ticker_priced_just_above_the_slot(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=10000, slots=10)

        _enter(runner, _trade(entry=1075.0))

        assert runner.open_positions()[0].shares == 1

    def test_no_overfill_rounds_down(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=10000, slots=10, max_overfill=0)

        _enter(runner, _trade(entry=378.0))

        assert runner.open_positions()[0].shares == 2

    def test_rounds_down_when_the_free_balance_cannot_cover_an_overfill(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=2000, slots=2)
        _enter(runner, _trade(ticker="AMD", entry=10.0))
        runner.open_positions()[0].entry_stock_price = Decimal("9.0")  # 100 shares cost 900, 1,100 free

        _enter(runner, _trade(ticker="APP", entry=378.0))

        assert runner.open_positions()[1].shares == 2

    def test_overnight_entries_are_not_traded(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)

        _enter(runner, _trade(setup="overnight always", stop=None, exit_mode="next open"), order=MOC)

        assert runner.open_positions() == []

    def test_live_entry_places_the_order_and_records_the_fill(self, tmp_path, mocker):
        place = mocker.patch.object(base_runner, "place_stock_order",
                                    return_value={"order_id": "o1", "filled_avg_price": 100.07})
        runner, _ = _runner(tmp_path, mocker, mock=False, execution_client=mocker.Mock())

        _enter(runner, _trade(setup="short drive", side=-1, stop=101.0))

        assert place.call_args.args[1:4] == ("AMD", 20, "SELL_SHORT")
        assert runner.open_positions()[0].entry_fill_price == Decimal("100.07")

    def test_a_live_fill_is_in_the_state_file_at_once(self, tmp_path, mocker):
        runner = self._live_entry(tmp_path, mocker, {"order_id": "o1", "total_filled_qty": 5}, {"filled_avg_price": 100.0})[0]
        assert [p["shares"] for p in json.loads(runner.state_file.read_text())["positions"].values()] == [5]

    def _live_entry(self, tmp_path, mocker, order, status):
        mocker.patch.object(base_runner, "place_stock_order", return_value=order)
        client = mocker.Mock()
        client.order_status.return_value = status
        runner, notes = _runner(tmp_path, mocker, mock=False, execution_client=client)
        _enter(runner, _trade())
        return runner, notes

    def test_live_entry_reads_the_fill_price_from_the_order_status(self, tmp_path, mocker):
        runner, _ = self._live_entry(tmp_path, mocker, {"order_id": "o1", "total_filled_qty": 20},
                                     {"filled_avg_price": 100.12})

        assert runner.open_positions()[0].entry_fill_price == Decimal("100.12")

    def test_live_entry_uses_the_average_fill_over_the_orders(self, tmp_path, mocker):
        runner, _ = self._live_entry(tmp_path, mocker, {"order_id": "o2", "total_filled_qty": 20,
                                                        "avg_fill_price": Decimal("100.05")},
                                     {"filled_avg_price": 100.12})

        assert runner.open_positions()[0].entry_fill_price == Decimal("100.05")

    def test_live_entry_tracks_the_shares_that_filled(self, tmp_path, mocker):
        runner, _ = self._live_entry(tmp_path, mocker, {"order_id": "o1", "total_filled_qty": 13},
                                     {"filled_avg_price": 100.0})

        assert runner.open_positions()[0].shares == 13

    def test_live_entry_with_nothing_filled_is_alerted_and_not_tracked(self, tmp_path, mocker):
        runner, notes = self._live_entry(tmp_path, mocker, {"order_id": "o1", "total_filled_qty": 0}, {})

        assert runner.positions == {}
        assert "nothing filled" in notes[-1]

    @pytest.mark.parametrize("filled", [0, 13])
    def test_live_entry_that_may_still_fill_is_alerted_as_unconfirmed(self, tmp_path, mocker, filled):
        _, notes = self._live_entry(tmp_path, mocker, {"order_id": "o1", "total_filled_qty": filled,
                                                       "still_working": True}, {"filled_avg_price": 100.0})

        assert any("ENTRY UNCONFIRMED AMD" in note for note in notes)

    def test_skips_when_the_broker_reports_too_little_buying_power(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        mocker.patch.object(runner.sizer, "compute_stock", side_effect=InsufficientBuyingPowerError("$500 free"))

        _enter(runner, _trade())

        assert runner.positions == {}

    def test_a_sizing_error_is_alerted_and_not_traded(self, tmp_path, mocker):
        runner, notes = _runner(tmp_path, mocker)
        mocker.patch.object(runner.sizer, "compute_stock", side_effect=ConnectionError("broker down"))

        _enter(runner, _trade())

        assert runner.positions == {}
        assert "ENTRY FAILED AMD" in notes[-1]

    def test_live_mode_needs_an_execution_client(self, tmp_path, mocker):
        with pytest.raises(ValueError):
            _runner(tmp_path, mocker, mock=False)


class TestExits:
    def test_mock_exit_closes_at_the_strategys_price_with_its_pnl(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)

        _exit(runner, trade, 98.995)

        pos = next(iter(runner.positions.values()))
        assert (pos.is_closed, pos.exit_reason, pos.simulated_exit_mid) == (True, "wave_stop", Decimal("98.995"))
        assert _rows(tmp_path)[-1]["pnl"] == "-20.10"

    def test_a_short_exits_with_the_pnl_of_a_short(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        trade = _trade(setup="short drive", side=-1, stop=101.0)
        _enter(runner, trade)

        _exit(runner, trade, 98.0, order=MOC)

        assert _rows(tmp_path)[-1]["pnl"] == "40.00"
        assert next(iter(runner.positions.values())).exit_reason == "wave_close"

    def test_exit_without_a_position_is_ignored(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=1000, slots=2)
        trade = _trade(entry=600.0)
        _enter(runner, trade)

        _exit(runner, trade, 590.0)

        assert runner.positions == {}

    def test_move_stop_updates_the_positions_stop(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)

        runner._on_intent(Intent(MOVE_STOP, "RAISE STOP AMD", "RAISE STOP", trade, "AMD", "drive long", 99.5))

        assert runner.open_positions()[0].hard_stop_price == Decimal("99.5")



class TestTradesCsv:
    def test_a_live_entry_records_the_fill_and_the_strategys_price(self, tmp_path, mocker):
        mocker.patch.object(base_runner, "place_stock_order",
                            return_value={"order_id": "o1", "filled_avg_price": 100.07})
        runner, _ = _runner(tmp_path, mocker, mock=False, execution_client=mocker.Mock())

        _enter(runner, _trade(entry=100.0))

        assert (_rows(tmp_path)[-1]["price"], _rows(tmp_path)[-1]["signal_price"]) == ("100.0700", "100.0000")

    def test_a_live_exit_records_the_fill_and_the_strategys_price(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        _close_outcomes(mocker, runner, [True])

        _exit(runner, trade, 98.5)

        assert (_rows(tmp_path)[-1]["price"], _rows(tmp_path)[-1]["signal_price"]) == ("99.0000", "98.5000")

    def test_a_failed_close_records_the_strategys_price(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        _close_outcomes(mocker, runner, [False])

        _exit(runner, trade, 98.5)

        assert (_rows(tmp_path)[-1]["price"], _rows(tmp_path)[-1]["signal_price"]) == ("", "98.5000")

    def test_a_mock_row_has_the_same_price_and_signal_price(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)

        _enter(runner, _trade(entry=100.0))

        assert (_rows(tmp_path)[-1]["price"], _rows(tmp_path)[-1]["signal_price"]) == ("100.0000", "100.0000")

class TestFailedCloses:
    def test_a_failed_close_is_flagged_alerted_and_recorded(self, tmp_path, mocker):
        runner, notes = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        _close_outcomes(mocker, runner, [False])

        _exit(runner, trade, 99.0)

        pos = next(iter(runner.positions.values()))
        assert (pos.is_closed, pos.close_order_failed) == (True, True)
        assert "CLOSE FAILED AMD" in notes[-1]
        assert _rows(tmp_path)[-1]["order"] == "FAILED"

    def test_an_exception_while_closing_does_not_escape(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        _close_outcomes(mocker, runner, [ConnectionError("timeout")])

        _exit(runner, trade, 99.0)

        assert next(iter(runner.positions.values())).close_order_failed is True

    def test_the_tickers_next_bar_retries_the_close(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        _close_outcomes(mocker, runner, [False, True])
        _exit(runner, trade, 99.0)

        runner._retry_failed_closes("AMD")

        pos = next(iter(runner.positions.values()))
        assert pos.close_order_failed is False
        assert (_rows(tmp_path)[-1]["order"], _rows(tmp_path)[-1]["pnl"]) == ("RETRY", "-20.00")

    def test_another_tickers_bar_does_not_retry(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False])
        _exit(runner, trade, 99.0)

        runner._retry_failed_closes("APP")

        assert close.call_count == 1

    def test_retries_stop_after_the_limit_with_one_alert(self, tmp_path, mocker):
        runner, notes = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False] * 4)
        _exit(runner, trade, 99.0)

        for _ in range(base_runner.MAX_CLOSE_RETRIES + 2):
            runner._retry_failed_closes("AMD")

        assert close.call_count == 1 + base_runner.MAX_CLOSE_RETRIES
        assert sum("retries failed" in n for n in notes) == 1

    def test_a_last_retry_before_the_close_tries_past_the_limit(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False] * 4 + [True])
        _exit(runner, trade, 99.0)
        for _ in range(base_runner.MAX_CLOSE_RETRIES):
            runner._retry_failed_closes("AMD")
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 15:57")

        runner.tick()

        assert close.call_args.args[1] == "end_of_day"
        assert next(iter(runner.positions.values())).close_order_failed is False

    def test_no_last_retry_before_three_minutes_to_the_close(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False])
        _exit(runner, trade, 99.0)
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 15:56")

        runner.tick()

        assert close.call_count == 1

    def test_a_bar_after_the_last_retry_does_not_retry(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False, False])
        _exit(runner, trade, 99.0)
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 15:57")
        runner.tick()

        runner._retry_failed_closes("AMD")

        assert close.call_count == 2

    def test_a_bar_completing_at_the_close_does_not_retry(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False])
        _exit(runner, trade, 99.0)
        runner.now.value = _ts("2026-10-06 16:00")

        runner._retry_failed_closes("AMD")

        assert close.call_count == 1

    def test_the_end_of_the_session_alerts_instead_of_sending_an_order(self, tmp_path, mocker):
        runner, notes = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        close = _close_outcomes(mocker, runner, [False])
        _exit(runner, trade, 99.0)

        runner.finish(session_over=True)

        assert close.call_count == 1
        assert any("still open at the broker after the close" in n for n in notes)

    def test_a_failed_close_survives_a_restart(self, tmp_path, mocker):
        first, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(first, trade)
        first.strategy.trades.append(trade)
        _close_outcomes(mocker, first, [False])
        _exit(first, trade, 99.0)
        first.finish(session_over=False)
        second, _ = _live_runner(tmp_path, mocker)

        second._load_state()

        pos = next(iter(second.positions.values()))
        assert (pos.close_order_failed, pos.close_retry_count) == (True, 0)
        assert pos.exit_unverified  # the old process's order is looked for before one is sent

    def _restarted(self, tmp_path, mocker, orders, held):
        """A live runner restarted with AMD's close of 20 shares unconfirmed; `orders` are the broker's."""
        first, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(first, trade)
        first.strategy.trades.append(trade)
        _close_outcomes(mocker, first, [False])
        _exit(first, trade, 99.0)
        first.finish(session_over=False)
        mocker.stopall()
        second, _ = _live_runner(tmp_path, mocker)
        second._load_state()
        second.client.get_todays_orders.return_value = [
            dict(dict(symbol="AMD", side="sell", order_type="market", submitted_at=_ts("2026-10-06 09:35"),
                      filled_avg_price=98.0, quantity=20.0), **order) for order in orders]
        second.client.get_open_positions.return_value = {"AMD": {"qty": held}} if held else {}
        second.client.order_status.return_value = {"status": "new", "type": "market", "filled_qty": 0}
        return second

    def test_the_part_of_a_close_that_filled_before_a_restart_keeps_its_pnl(self, tmp_path, mocker):
        runner = self._restarted(tmp_path, mocker, [dict(order_id="s1", status="canceled", filled_qty=5)], held=15)
        mocker.patch("alpha_tech_tracker.op_momentum_strategy.position_monitor.place_stock_order", return_value={
            "order_id": "s2", "total_filled_qty": 15, "avg_fill_price": 99.0})

        runner._retry_failed_closes("AMD")

        assert [(r["shares"], r["price"], r["pnl"]) for r in _rows(tmp_path)[-2:]] == [
            ("5", "98.0000", "-10.00"), ("15", "99.0000", "-15.00")]
        assert runner._total_pnl(runner.positions.values()) == Decimal("-25")
        runner._save_state()
        again, _ = _live_runner(tmp_path, mocker)
        again._load_state()
        assert again._total_pnl(again.positions.values()) == Decimal("-25")

    def test_a_close_left_working_by_the_old_process_is_no_retry(self, tmp_path, mocker):
        runner = self._restarted(tmp_path, mocker, [dict(order_id="s1", status="new", filled_qty=0)], held=20)
        rows = len(_rows(tmp_path))

        runner._retry_failed_closes("AMD")

        pos = next(iter(runner.positions.values()))
        assert (pos.exit_fill_pending, pos.close_retry_count, len(_rows(tmp_path))) == (True, 0, rows)

    def test_asking_a_silent_broker_uses_up_no_retry(self, tmp_path, mocker):
        runner = self._restarted(tmp_path, mocker, [], held=20)
        runner.client.get_todays_orders.side_effect = ConnectionError("no answer")

        for _ in range(base_runner.MAX_CLOSE_RETRIES + 2):
            runner._retry_failed_closes("AMD")

        assert next(iter(runner.positions.values())).close_retry_count == 0

    def test_the_exit_time_is_when_the_close_was_decided(self, tmp_path, mocker):
        # after a restart the exit's order is looked for from this time on
        runner, _ = _live_runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        decided = runner.now.value

        def close(pos, reason, exit_stock_price_override=None, order_options=None):
            runner.now.value = decided + timedelta(seconds=40)
            pos.close_order_failed = True

        mocker.patch.object(runner.position_monitor, "_close_stock_position", side_effect=close)
        _exit(runner, trade, 99.0)

        assert next(iter(runner.positions.values())).exit_time == decided


def _pending_exit(tmp_path, mocker, settle_outcome):
    """A live runner whose AMD exit order is left working; settle_pending_exit returns settle_outcome (filled at 98.5
    when EXIT_FILLED)."""
    runner, notes = _live_runner(tmp_path, mocker)
    trade = _trade()
    _enter(runner, trade)

    def close(pos, reason, exit_stock_price_override=None, order_options=None):
        pos.exit_order_id, pos.exit_fill_pending = "mkt-1", True

    def settle(pos):
        if settle_outcome == base_runner.EXIT_FILLED:
            pos.exit_fill_price, pos.exit_fill_pending = Decimal("98.5"), False
        elif settle_outcome == base_runner.EXIT_UNFILLED:
            pos.close_order_failed, pos.exit_fill_pending = True, False
        return settle_outcome

    mocker.patch.object(runner.position_monitor, "_close_stock_position", side_effect=close)
    settle_mock = mocker.patch.object(runner.position_monitor, "settle_pending_exit", side_effect=settle)
    _exit(runner, trade, 99.0)
    return runner, notes, settle_mock


class TestPendingExits:
    def test_a_late_fill_is_recorded_with_its_price(self, tmp_path, mocker):
        runner, _, _ = _pending_exit(tmp_path, mocker, base_runner.EXIT_FILLED)

        runner._settle_pending_exits("AMD")

        assert {k: _rows(tmp_path)[-1][k] for k in ("action", "price", "order", "pnl")} == {
            "action": "SELL", "price": "98.5000", "order": "LATE_FILL", "pnl": "-30.00"}

    def test_a_late_fill_is_notified(self, tmp_path, mocker):
        runner, notes, _ = _pending_exit(tmp_path, mocker, base_runner.EXIT_FILLED)

        runner._settle_pending_exits("AMD")

        assert "LATE FILL AMD x20 @ 98.50" in notes[-1]

    def test_an_order_still_working_records_nothing(self, tmp_path, mocker):
        runner, _, _ = _pending_exit(tmp_path, mocker, None)
        rows_before = len(_rows(tmp_path))

        runner._settle_pending_exits("AMD")

        assert len(_rows(tmp_path)) == rows_before

    def test_an_order_ended_unfilled_is_alerted_for_the_retry(self, tmp_path, mocker):
        runner, notes, _ = _pending_exit(tmp_path, mocker, base_runner.EXIT_UNFILLED)

        runner._settle_pending_exits("AMD")

        assert "CLOSE FAILED AMD" in notes[-1] and "ended unfilled" in notes[-1]

    def test_another_tickers_bar_does_not_check(self, tmp_path, mocker):
        runner, _, settle = _pending_exit(tmp_path, mocker, None)

        runner._settle_pending_exits("MU")

        settle.assert_not_called()

    def test_the_tickers_bar_checks_before_retrying_closes(self, tmp_path, mocker):
        runner, _, settle = _pending_exit(tmp_path, mocker, None)
        runner.strategy.add_bar = mocker.Mock(return_value=True)
        for name in ("on_bar_exits", "on_bar_shorts", "takes_entries"):
            setattr(runner.strategy, name, mocker.Mock(return_value=False))

        runner._handle_bar("AMD", {"time": _ts("2026-10-06 09:40"), "open": 99.0, "high": 99.0, "low": 99.0,
                                   "close": 99.0})

        settle.assert_called_once()

    def test_the_end_of_the_session_alerts_an_exit_still_working(self, tmp_path, mocker):
        runner, notes, _ = _pending_exit(tmp_path, mocker, None)
        mocker.patch.object(runner, "_check_broker_flat")

        runner.finish(session_over=True)

        assert any("EXIT STILL WORKING AMD" in n for n in notes)

    def test_a_pending_exit_survives_a_restart(self, tmp_path, mocker):
        runner, _, _ = _pending_exit(tmp_path, mocker, None)

        runner.finish(session_over=False)

        saved = json.loads((tmp_path / "state.json").read_text())["positions"]
        assert [p["exit_fill_pending"] for p in saved.values()] == [True]


class TestBrokerFlatCheck:
    def _check(self, tmp_path, mocker, held, failed_close=False):
        runner, notes = _live_runner(tmp_path, mocker)
        runner.client.get_open_positions.return_value = held
        if failed_close:
            trade = _trade()
            _enter(runner, trade)
            _close_outcomes(mocker, runner, [False])
            _exit(runner, trade, 99.0)
        runner._check_broker_flat("after the close")
        return notes

    def test_shares_the_engine_does_not_hold_are_alerted(self, tmp_path, mocker):
        notes = self._check(tmp_path, mocker, {"AMD": {"qty": 15.0}})

        assert notes[-1].endswith("BROKER NOT FLAT after the close: AMD +15 shares the engine does not hold; "
                                  "close manually")

    def test_a_flat_broker_is_not_alerted(self, tmp_path, mocker):
        notes = self._check(tmp_path, mocker, {"NVDA": {"qty": 3.0}})

        assert not any("BROKER NOT FLAT" in n for n in notes)

    def test_a_failed_close_the_engine_knows_is_not_alerted_again(self, tmp_path, mocker):
        notes = self._check(tmp_path, mocker, {"AMD": {"qty": 20.0}}, failed_close=True)

        assert not any("BROKER NOT FLAT" in n for n in notes)

    def test_mock_mode_does_not_ask_the_broker(self, tmp_path, mocker):
        client = mocker.Mock()
        runner, _ = _runner(tmp_path, mocker, execution_client=client)

        runner._check_broker_flat("after the close")

        client.get_open_positions.assert_not_called()


class TestFinish:
    def test_the_end_of_the_session_closes_what_is_still_open_at_the_last_close(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        _enter(runner, _trade())

        runner.finish(session_over=True)

        pos = next(iter(runner.positions.values()))
        assert (pos.is_closed, pos.exit_reason, pos.simulated_exit_mid) == (True, "end_of_day", Decimal("100.0"))

    def test_a_stop_before_the_end_keeps_positions_open_in_the_state(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        _enter(runner, _trade())

        runner.finish(session_over=False)

        saved = json.loads((tmp_path / "state.json").read_text())["positions"]
        assert [p["is_closed"] for p in saved.values()] == [False]

    def test_the_summary_reports_the_sessions_pnl(self, tmp_path, mocker):
        runner, notes = _runner(tmp_path, mocker)
        trade = _trade()
        _enter(runner, trade)
        runner.now.value = _ts("2026-10-06 10:00")
        _exit(runner, trade, 101.0)

        runner.finish(session_over=True)

        assert notes[-1] == "[wave engine] 2026-10-06 wave engine: 1 trades closed, $+20.00"


class _SlowBroker:
    """place_stock_order for the parallel tests: the `slow` tickers' orders wait until release() (or raise `fail`)."""

    def __init__(self, slow=(), fail=()):
        self.slow, self.fail = set(slow), set(fail)
        self.released = threading.Event()
        self.placed = []

    def release(self):
        self.released.set()

    def place(self, client, ticker, shares, action, signal_price=None, **options):
        self.placed.append(ticker)
        if ticker in self.slow:
            assert self.released.wait(5)
        if ticker in self.fail:
            raise RuntimeError("rejected")
        return {"order_id": f"o-{ticker}", "filled_avg_price": signal_price}


def _parallel_runner(tmp_path, mocker, broker, tickers=("AMD", "NVDA"), **kwargs):
    mocker.patch.object(base_runner, "place_stock_order", side_effect=broker.place)
    return _runner(tmp_path, mocker, tickers=tickers, mock=False, execution_client=mocker.Mock(),
                   parallel_orders=True, **kwargs)


def _open_tickers(runner):
    return sorted(pos.ticker for pos in runner.open_positions())


class TestParallelOrders:
    def test_a_slow_entry_does_not_hold_up_another_tickers_entry(self, tmp_path, mocker):
        broker = _SlowBroker(slow={"AMD"})
        runner, _ = _parallel_runner(tmp_path, mocker, broker)
        _enter(runner, _trade("AMD"))
        _enter(runner, _trade("NVDA"))

        runner.order_futures[1].result(timeout=5)

        assert _open_tickers(runner) == ["NVDA"]
        broker.release()
        runner.drain_orders()
        assert _open_tickers(runner) == ["AMD", "NVDA"]

    def test_a_working_entry_holds_its_slot(self, tmp_path, mocker):
        broker = _SlowBroker(slow={"AMD"})
        runner, _ = _parallel_runner(tmp_path, mocker, broker, tickers=("AMD", "NVDA", "MU"), balance=2000, slots=2)
        _enter(runner, _trade("AMD"))
        _enter(runner, _trade("NVDA"))
        _enter(runner, _trade("MU"))

        broker.release()
        runner.drain_orders()

        assert sorted(broker.placed) == ["AMD", "NVDA"]

    def test_an_exit_waits_for_its_entry(self, tmp_path, mocker):
        broker = _SlowBroker(slow={"AMD"})
        runner, _ = _parallel_runner(tmp_path, mocker, broker)
        _close_outcomes(mocker, runner, [True])
        trade = _trade("AMD")
        _enter(runner, trade)
        _exit(runner, trade, 99.0)

        broker.release()
        runner.drain_orders()

        assert [(r["action"], r["order"]) for r in _rows(tmp_path)] == [("BUY", BAR_CLOSE), ("SOLD", STOP)]

    def test_a_failed_entry_frees_its_slot(self, tmp_path, mocker):
        broker = _SlowBroker(fail={"AMD"})
        runner, notes = _parallel_runner(tmp_path, mocker, broker)
        _enter(runner, _trade("AMD"))

        runner.drain_orders()

        assert (runner._slots_in_use(), runner.open_positions()) == (0, [])
        assert "[wave engine] ENTRY FAILED AMD | drive long | BUY_OPEN x20" in notes

    def test_the_end_of_the_session_waits_for_a_working_entry_then_closes_it(self, tmp_path, mocker):
        broker = _SlowBroker(slow={"AMD"})
        runner, _ = _parallel_runner(tmp_path, mocker, broker)
        _close_outcomes(mocker, runner, [True])
        _enter(runner, _trade("AMD"))
        threading.Timer(0.2, broker.release).start()

        runner.finish(session_over=True)

        assert [(r["action"], r["order"]) for r in _rows(tmp_path)] == [("BUY", BAR_CLOSE), ("SELL", MOC)]

    def test_mock_orders_stay_in_the_bars_thread(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, parallel_orders=True)

        _enter(runner, _trade())

        assert (runner.order_lanes, _open_tickers(runner)) == ({}, ["AMD"])


class TestRestart:
    def test_a_same_session_restart_restores_the_open_positions(self, tmp_path, mocker):
        first, _ = _runner(tmp_path, mocker)
        trade = _trade()
        _enter(first, trade)
        first.strategy.trades.append(trade)
        first.finish(session_over=False)
        second, _ = _runner(tmp_path, mocker)

        second._load_state()

        assert [p.ticker for p in second.open_positions()] == ["AMD"]
        assert [p.ticker for p in second.position_monitor.get_all_positions()] == ["AMD"]

    def test_positions_left_open_by_an_earlier_session_are_alerted_not_restored(self, tmp_path, mocker):
        first, _ = _runner(tmp_path, mocker)
        _enter(first, _trade())
        first.finish(session_over=False)
        state = json.loads((tmp_path / "state.json").read_text())
        state["session"] = "2026-10-05"
        (tmp_path / "state.json").write_text(json.dumps(state))
        second, notes = _runner(tmp_path, mocker)

        second._load_state()

        assert second.positions == {}
        assert "still open" in notes[-1] and "AMD x20" in notes[-1]


class TestUnexpectedErrors:
    def test_a_live_bar_error_is_alerted_and_not_raised(self, tmp_path, mocker):
        runner, notes = _live_runner(tmp_path, mocker)
        mocker.patch.object(runner.strategy, "add_bar", side_effect=RuntimeError("boom"))

        runner._on_bar("AMD", {"time": _ts("2026-10-06 09:35")})

        assert "ENGINE ERROR in AMD bar" in notes[-1]

    def test_a_repeated_error_is_alerted_once(self, tmp_path, mocker):
        runner, notes = _live_runner(tmp_path, mocker)
        mocker.patch.object(runner.strategy, "add_bar", side_effect=RuntimeError("boom"))

        runner._on_bar("AMD", {"time": _ts("2026-10-06 09:35")})
        runner._on_bar("AMD", {"time": _ts("2026-10-06 09:40")})

        assert sum("ENGINE ERROR" in n for n in notes) == 1

    def test_a_mock_bar_error_is_raised(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)
        mocker.patch.object(runner.strategy, "add_bar", side_effect=RuntimeError("boom"))

        with pytest.raises(RuntimeError):
            runner._on_bar("AMD", {"time": _ts("2026-10-06 09:35")})

    def test_a_live_tick_error_keeps_the_session_running_to_its_end(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker)
        for name in ("prepare", "finish"):
            mocker.patch.object(runner, name)
        mocker.patch.object(runner.feed, "start_stream")
        mocker.patch.object(runner.feed, "stop")
        mocker.patch.object(base_runner.time_module, "sleep")

        ticks = []

        def tick():
            ticks.append(runner.now.value)
            if len(ticks) == 1:
                raise RuntimeError("boom")
            runner.now.value = _ts("2026-10-06 16:30")

        mocker.patch.object(runner, "tick", side_effect=tick)

        runner.run()

        runner.finish.assert_called_once_with(True)


def _hold():
    return _trade(setup="overnight always", stop=None, exit_mode="next open")


def _carried_hold(tmp_path, mocker, live=False, **kwargs):
    """A hold bought at the 2026-10-05 close by one process, and the next session's process with the state loaded."""
    first, _ = _runner(tmp_path, mocker, overnight_holds=True)
    first.now.value = _ts("2026-10-05 15:50")
    hold = _hold()
    _enter(first, hold, order=MOC)
    first.strategy.trades.append(hold)
    first.finish(session_over=True)
    state = json.loads((tmp_path / "state.json").read_text())
    state["session"] = "2026-10-05"
    (tmp_path / "state.json").write_text(json.dumps(state))
    second, notes = (_live_runner if live else _runner)(tmp_path, mocker, **{"overnight_holds": True, **kwargs})
    second._load_state()
    return second, notes, hold


class TestOvernightHolds:
    def test_an_overnight_buy_is_traded_with_overnight_holds(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, overnight_holds=True)

        _enter(runner, _hold(), order=MOC)

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]
        assert _rows(tmp_path)[-1]["order"] == "close_limit"

    def test_the_buy_uses_the_limit_orders_without_a_market_order(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker, overnight_holds=True, overnight_limit_attempts=3)

        _enter(runner, _hold(), order=MOC)

        assert base_runner.place_stock_order.call_args.kwargs == {"signal_price": 100.0, "limit_attempts": 3,
                                                                     "market_fallback": False}

    def test_the_end_of_the_session_keeps_the_hold_open(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, overnight_holds=True)
        hold = _hold()
        _enter(runner, hold, order=MOC)
        runner.strategy.trades.append(hold)

        runner.finish(session_over=True)

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]

    def test_a_hold_carries_over_to_the_next_session(self, tmp_path, mocker):
        runner, _, _ = _carried_hold(tmp_path, mocker)

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]

    def test_without_overnight_holds_a_carried_hold_is_alerted_not_restored(self, tmp_path, mocker):
        runner, notes, _ = _carried_hold(tmp_path, mocker, overnight_holds=False)

        assert runner.positions == {}
        assert "still open" in notes[-1]

    def test_a_live_hold_is_sold_from_the_open_with_limits_then_a_market_order(self, tmp_path, mocker):
        runner, _, _ = _carried_hold(tmp_path, mocker, live=True)
        close = _close_outcomes(mocker, runner, [True])
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 09:30")

        runner.tick()

        assert close.call_args.kwargs["order_options"] == {"limit_attempts": 2, "market_fallback": True}
        assert (_rows(tmp_path)[-1]["action"], _rows(tmp_path)[-1]["order"]) == ("SOLD", "open_limit")

    def test_a_live_hold_is_not_sold_before_the_open(self, tmp_path, mocker):
        runner, _, _ = _carried_hold(tmp_path, mocker, live=True)
        close = _close_outcomes(mocker, runner, [True])
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 09:29")

        runner.tick()

        close.assert_not_called()

    def test_a_hold_bought_today_is_not_sold(self, tmp_path, mocker):
        runner, _ = _live_runner(tmp_path, mocker, overnight_holds=True)
        hold = _hold()
        _enter(runner, hold, order=MOC)
        runner.strategy.trades.append(hold)
        close = _close_outcomes(mocker, runner, [True])
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 15:55")

        runner.tick()

        close.assert_not_called()

    def test_a_mock_hold_is_sold_at_the_first_bars_open(self, tmp_path, mocker):
        runner, _, hold = _carried_hold(tmp_path, mocker)

        _exit(runner, hold, 101.0, order=MOO)

        pos = next(iter(runner.positions.values()))
        assert (pos.is_closed, pos.simulated_exit_mid) == (True, Decimal("101.0"))

    def test_the_unpriced_pre_open_alert_does_not_sell(self, tmp_path, mocker):
        runner, _, hold = _carried_hold(tmp_path, mocker)

        _exit(runner, hold, None, order=MOO)

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]

    def test_a_split_overnight_sells_the_brokers_shares(self, tmp_path, mocker):
        runner, notes, _ = _carried_hold(tmp_path, mocker, live=True)
        runner.client.get_open_positions.return_value = {"AMD": {"qty": 160.0}}
        _close_outcomes(mocker, runner, [True])
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 09:30")

        runner.tick()

        pos = next(iter(runner.positions.values()))
        assert (pos.shares, pos.entry_stock_price) == (160, Decimal("12.5"))
        assert any("SHARES CHANGED overnight AMD: 20 -> 160" in n for n in notes)

    def test_a_hold_whose_sale_failed_is_alerted_next_session(self, tmp_path, mocker):
        runner, _, _ = _carried_hold(tmp_path, mocker, live=True)
        _close_outcomes(mocker, runner, [False])
        mocker.patch.object(runner.feed, "watchdog")
        runner.now.value = _ts("2026-10-06 09:30")
        runner.tick()
        runner._save_state()
        state = json.loads((tmp_path / "state.json").read_text())
        state["session"] = "2026-10-05"
        (tmp_path / "state.json").write_text(json.dumps(state))
        third, notes = _live_runner(tmp_path, mocker, overnight_holds=True)

        third._load_state()

        assert third.positions == {}
        assert "still open" in notes[-1] and "AMD x20" in notes[-1]

    def test_a_mock_carried_hold_frees_its_slot_from_the_open(self, tmp_path, mocker):
        runner, _, _ = _carried_hold(tmp_path, mocker, tickers=("AMD", "APP"), balance=2000, slots=1)
        runner.now.value = _ts("2026-10-06 09:35")

        _enter(runner, _trade(ticker="APP"))

        assert sorted(p.ticker for p in runner.open_positions()) == ["AMD", "APP"]

    def test_a_mock_carried_hold_takes_its_slot_before_the_open(self, tmp_path, mocker):
        runner, _, _ = _carried_hold(tmp_path, mocker, tickers=("AMD", "APP"), balance=2000, slots=1)
        runner.now.value = _ts("2026-10-06 09:20")

        _enter(runner, _trade(ticker="APP"))

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]

    def test_the_broker_check_expects_the_holds(self, tmp_path, mocker):
        runner, notes, _ = _carried_hold(tmp_path, mocker, live=True)
        runner.client.get_open_positions.return_value = {"AMD": {"qty": 20.0}}

        runner._check_broker_flat("before the open")

        assert not any("BROKER NOT FLAT" in n for n in notes)


def _drive(ticker="AMD", entry=100.0):
    trade = _trade(ticker=ticker, entry=entry)
    trade.signal = "drive_long"
    return trade


def _gated_runner(tmp_path, mocker, tickers=("AMD",), **kwargs):
    runner, notes = _runner(tmp_path, mocker, tickers=tickers, drive_long_gate="always", **kwargs)
    runner._decide_drive_gate()
    return runner, notes


class TestDriveLongSlots:
    def test_a_drive_long_takes_two_slots_on_a_gate_on_day(self, tmp_path, mocker):
        runner, _ = _gated_runner(tmp_path, mocker, balance=10000, slots=10)

        _enter(runner, _drive())

        assert runner.open_positions()[0].shares == 20
        assert _rows(tmp_path)[0]["slots"] == "2"

    def test_the_slot_count_is_configurable(self, tmp_path, mocker):
        runner, _ = _gated_runner(tmp_path, mocker, balance=10000, slots=10, drive_long_slots=3)

        _enter(runner, _drive())

        assert runner.open_positions()[0].shares == 30

    def test_a_drive_long_takes_one_slot_with_the_gate_off(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=10000, slots=10)
        runner._decide_drive_gate()

        _enter(runner, _drive())

        assert runner.open_positions()[0].shares == 10

    def test_a_drive_long_takes_one_slot_when_the_gate_decided_off(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, balance=10000, slots=10, drive_long_gate="picks")
        runner.drive_gate = runner_module.drive_gate.GateDecision("2026-10-06", False, "off")

        _enter(runner, _drive())

        assert runner.open_positions()[0].shares == 10

    def test_other_setups_take_one_slot_on_a_gate_on_day(self, tmp_path, mocker):
        runner, _ = _gated_runner(tmp_path, mocker, balance=10000, slots=10)

        _enter(runner, _trade(setup="short drive", side=-1, stop=101.0))

        assert runner.open_positions()[0].shares == 10

    def test_a_drive_long_takes_only_the_free_slots(self, tmp_path, mocker):
        runner, _ = _gated_runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=2000, slots=2)
        _enter(runner, _trade(ticker="APP", entry=10.0))

        _enter(runner, _drive(entry=10.0))

        assert [p.shares for p in runner.open_positions()] == [100, 100]

    def test_a_drive_long_takes_only_the_slots_the_free_balance_covers(self, tmp_path, mocker):
        runner, _ = _gated_runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=3000, slots=3)
        _enter(runner, _trade(ticker="APP", entry=10.0))
        runner.open_positions()[0].entry_stock_price = Decimal("15.0")  # 100 shares cost 1,500, 1,500 free

        _enter(runner, _drive(entry=10.0))

        assert runner.open_positions()[1].shares == 100

    def test_a_two_slot_position_counts_as_two_slots(self, tmp_path, mocker):
        runner, _ = _gated_runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=20000, slots=2)
        _enter(runner, _drive(entry=10.0))

        _enter(runner, _trade(ticker="APP", entry=10.0))

        assert [p.ticker for p in runner.open_positions()] == ["AMD"]

    def test_a_restart_keeps_the_slot_weights_and_the_gate(self, tmp_path, mocker):
        first, _ = _gated_runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=20000, slots=2)
        trade = _drive(entry=10.0)
        _enter(first, trade)
        first.strategy.trades.append(trade)
        first.finish(session_over=False)
        second, _ = _runner(tmp_path, mocker, tickers=("AMD", "APP"), balance=20000, slots=2, drive_long_gate="picks")
        history = mocker.patch.object(second.feed, "history")

        second._load_state()
        second._decide_drive_gate()
        _enter(second, _trade(ticker="APP", entry=10.0))

        assert second.drive_gate.on is True
        history.assert_not_called()
        assert [p.ticker for p in second.open_positions()] == ["AMD"]
        assert list(second.slot_weights.values()) == [2]

    def test_a_restart_with_the_gate_off_does_not_reuse_the_saved_gate(self, tmp_path, mocker):
        first, _ = _gated_runner(tmp_path, mocker)
        first.finish(session_over=False)
        second, _ = _runner(tmp_path, mocker)

        second._load_state()

        assert second._slots_wanted(_drive(), overnight=False) == 1

    def test_the_gate_decision_is_logged(self, tmp_path, mocker, caplog):
        caplog.set_level("INFO")

        _gated_runner(tmp_path, mocker)

        assert "SYSTEM drive long 2 slots: ON (gate always)" in caplog.text

    def test_the_gate_decision_is_notified(self, tmp_path, mocker):
        _, notes = _gated_runner(tmp_path, mocker)

        assert notes[-1] == "[wave engine] drive long 2 slots: ON (gate always)"

    def test_no_gate_notification_with_the_gate_off(self, tmp_path, mocker):
        runner, notes = _runner(tmp_path, mocker)

        runner._decide_drive_gate()

        assert notes == []

    def test_the_picks_gate_runs_on_the_configs_tickers_only(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker, drive_long_gate="picks")
        runner.strategy.setups["QQQ"] = []
        decide = mocker.patch.object(runner_module.drive_gate, "decide",
                                     return_value=runner_module.drive_gate.GateDecision("2026-10-06", True, "on"))

        runner._decide_drive_gate()

        assert decide.call_args.args[1] == ["AMD"]


def _sleeve_runner(tmp_path, mocker, qqq_closes=None, qqq_bars=None, now="2026-10-06 15:50", live=False, **kwargs):
    """A runner with --qqq-sleeve overnight; QQQ's 199 daily closes at 400 put a 500 price above its MA."""
    closes = [400.0] * 199 if qqq_closes is None else qqq_closes
    notes = []
    if live:
        mocker.patch.object(base_runner, "place_stock_order",
                            return_value={"order_id": "o1", "filled_avg_price": 500.0})
        kwargs = {"mock": False, "execution_client": mocker.Mock(), **kwargs}
    runner = WaveStrategyRunner(
        {"AMD": [build_setup_spec("drive long")]}, mocker.Mock(), state_file=tmp_path / "state.json",
        trades_dir=tmp_path, notify=notes.append, now=_Clock(now), releases_loader=lambda t: [],
        daily_closes_loader=lambda tickers, session: {"QQQ": closes}, trend_daily_loader=lambda tickers, session: {},
        short_setups=[], **{"qqq_sleeve_mode": "overnight", **kwargs})
    qqq = _bars({"2026-10-06 15:45": 500.0}) if qqq_bars is None else qqq_bars
    runner.strategy.start_session(SESSION, {"AMD": _bars({"2026-10-06 15:45": 100.0}), "QQQ": qqq})
    runner._load_sleeve_closes()
    return runner, notes


def _sleeve(runner):
    return [p for key, p in runner.positions.items() if key.startswith("QQQ|qqq sleeve|")]


def _carried_sleeve(tmp_path, mocker, live=False, **kwargs):
    """A sleeve bought at the 2026-10-05 close, and the next session's process with the state loaded."""
    first, _ = _sleeve_runner(tmp_path, mocker, now="2026-10-05 15:50")
    first._buy_sleeve()
    first.finish(session_over=True)
    state = json.loads((tmp_path / "state.json").read_text())
    state["session"] = "2026-10-05"
    (tmp_path / "state.json").write_text(json.dumps(state))
    second, notes = _sleeve_runner(tmp_path, mocker, qqq_bars=_bars({}), now="2026-10-06 09:30", live=live, **kwargs)
    second._load_state()
    return second, notes


class TestQqqSleeveSetup:
    def test_qqq_is_streamed_without_setups(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)

        assert (runner.strategy.tickers, runner.strategy.setups["QQQ"]) == (["AMD", "QQQ"], [])

    def test_qqq_is_never_shorted(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)

        assert runner.strategy.short_tickers == ["AMD"]

    def test_without_the_sleeve_qqq_is_not_streamed(self, tmp_path, mocker):
        runner, _ = _runner(tmp_path, mocker)

        assert runner.strategy.tickers == ["AMD"]

    def test_qqq_as_a_plan_ticker_is_refused(self, tmp_path, mocker):
        with pytest.raises(ValueError, match="QQQ is a plan ticker"):
            WaveStrategyRunner({"QQQ": [build_setup_spec("drive long")]}, mocker.Mock(),
                               state_file=tmp_path / "state.json", qqq_sleeve_mode="overnight",
                               daily_closes_loader=lambda tickers, session: {},
                               trend_daily_loader=lambda tickers, session: {})

    def test_a_held_sleeve_streams_qqq_with_the_sleeve_off(self, tmp_path, mocker):
        _carried_sleeve(tmp_path, mocker)

        runner = WaveStrategyRunner({"AMD": [build_setup_spec("drive long")]}, mocker.Mock(),
                                    state_file=tmp_path / "state.json", qqq_sleeve_mode="off",
                                    daily_closes_loader=lambda tickers, session: {},
                                    trend_daily_loader=lambda tickers, session: {})

        assert runner.strategy.tickers == ["AMD", "QQQ"]


class TestQqqSleeveBuy:
    def test_the_filter_on_buys_qqq_with_all_the_free_cash(self, tmp_path, mocker):
        runner, notes = _sleeve_runner(tmp_path, mocker, balance=20000)

        runner._buy_sleeve()

        assert [(p.shares, p.entry_stock_price) for p in _sleeve(runner)] == [(40, Decimal("500.0"))]
        assert "BUY QQQ x40 @ 500.00 | qqq sleeve, $20,000 free" in notes[-1]

    def test_the_plans_open_positions_are_not_free_cash(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker, balance=20000, slots=10)
        _enter(runner, _trade())

        runner._buy_sleeve()

        assert [p.shares for p in _sleeve(runner)] == [36]

    def test_the_buy_is_recorded_as_the_sleeve(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)

        runner._buy_sleeve()

        row = _rows(tmp_path)[-1]
        assert (row["ticker"], row["setup"], row["action"], row["order"]) == ("QQQ", "qqq sleeve", "BUY",
                                                                              "close_limit")

    def test_qqq_below_its_200_day_ma_buys_nothing(self, tmp_path, mocker):
        runner, notes = _sleeve_runner(tmp_path, mocker, qqq_closes=[600.0] * 199)

        runner._buy_sleeve()

        assert _sleeve(runner) == []
        assert notes[-1].startswith("[wave engine] qqq sleeve off: QQQ 500.00, below its 200-day MA")

    def test_qqq_down_over_10_sessions_buys_nothing(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker, qqq_closes=[400.0] * 189 + [520.0] * 10)

        runner._buy_sleeve()

        assert _sleeve(runner) == []

    def test_too_little_daily_history_buys_nothing(self, tmp_path, mocker):
        runner, notes = _sleeve_runner(tmp_path, mocker, qqq_closes=[400.0] * 50)

        runner._buy_sleeve()

        assert _sleeve(runner) == []
        assert "too little daily history" in notes[-1]

    def test_an_early_close_day_buys_nothing(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)
        runner.strategy.half_day = True

        runner._buy_sleeve()

        assert _sleeve(runner) == []

    def test_no_qqq_bar_today_is_alerted(self, tmp_path, mocker):
        runner, notes = _sleeve_runner(tmp_path, mocker, qqq_bars=_bars({}))

        runner._buy_sleeve()

        assert _sleeve(runner) == []
        assert "QQQ SLEEVE not bought" in notes[-1]

    def test_a_qqq_bar_before_the_decision_bar_is_alerted(self, tmp_path, mocker):
        runner, notes = _sleeve_runner(tmp_path, mocker, qqq_bars=_bars({"2026-10-06 15:40": 500.0}))

        runner._buy_sleeve()

        assert _sleeve(runner) == []
        assert "QQQ's last bar is 15:40, before the 15:45 decision bar" in notes[-1]

    def test_the_sleeve_is_bought_once(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)

        runner._buy_sleeve()
        runner._buy_sleeve()

        assert len(_sleeve(runner)) == 1

    def test_the_close_decision_buys_the_sleeve(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)
        mocker.patch.object(runner.feed, "watchdog")

        runner.tick()

        assert len(_sleeve(runner)) == 1

    def test_the_close_decision_saves_the_sleeve_at_once(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)
        mocker.patch.object(runner.feed, "watchdog")

        runner.tick()

        state = json.loads((tmp_path / "state.json").read_text())
        assert (state["done"]["close"], [k.split("|")[1] for k in state["positions"]]) == (True, ["qqq sleeve"])

    def test_the_sleeve_takes_no_slot(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker, balance=10000, slots=10)
        runner._buy_sleeve()

        _enter(runner, _trade())

        assert [p.ticker for p in runner.open_positions()] == ["QQQ", "AMD"]
        assert runner._slots_in_use() == 1

    def test_a_live_buy_uses_the_limit_orders_without_a_market_order(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker, live=True, overnight_limit_attempts=3)

        runner._buy_sleeve()

        assert base_runner.place_stock_order.call_args.args[1:4] == ("QQQ", 40, "BUY_OPEN")
        assert base_runner.place_stock_order.call_args.kwargs == {"signal_price": 500.0, "limit_attempts": 3,
                                                                     "market_fallback": False}

    def test_a_live_buy_that_fills_nothing_holds_nothing(self, tmp_path, mocker):
        runner, notes = _sleeve_runner(tmp_path, mocker, live=True)
        base_runner.place_stock_order.return_value = {"order_id": "o1", "total_filled_qty": 0}

        runner._buy_sleeve()

        assert _sleeve(runner) == []
        assert "QQQ SLEEVE BUY FAILED: nothing filled" in notes[-1]


class TestQqqSleeveSell:
    def test_the_end_of_the_session_keeps_the_sleeve(self, tmp_path, mocker):
        runner, _ = _sleeve_runner(tmp_path, mocker)
        runner._buy_sleeve()

        runner.finish(session_over=True)

        assert [p.is_closed for p in _sleeve(runner)] == [False]

    def test_the_sleeve_carries_over_without_overnight_holds(self, tmp_path, mocker):
        runner, notes = _carried_sleeve(tmp_path, mocker)

        assert [p.shares for p in _sleeve(runner)] == [40]
        assert not any("still open" in n for n in notes)

    def test_a_mock_sleeve_sells_at_qqqs_first_bar_open(self, tmp_path, mocker):
        runner, notes = _carried_sleeve(tmp_path, mocker)

        runner._on_bar("QQQ", {"time": _ts("2026-10-06 09:30"), "open": 505.0, "high": 506.0, "low": 504.0,
                               "close": 505.5})

        pos = _sleeve(runner)[0]
        assert (pos.is_closed, pos.simulated_exit_mid) == (True, Decimal("505.0"))
        assert notes[-1] == "[wave engine] [SIMULATE] SELL QQQ x40 @ 505.00 | qqq sleeve | $+200.00"

    def test_a_restart_after_the_open_sells_a_mock_sleeve_from_the_bars(self, tmp_path, mocker):
        runner, _ = _carried_sleeve(tmp_path, mocker)
        runner.strategy.bars["QQQ"] = _bars({"2026-10-06 09:30": 503.0, "2026-10-06 09:35": 504.0})

        runner._sell_sleeve_at_open()

        assert _sleeve(runner)[0].simulated_exit_mid == Decimal("503.0")

    def test_a_live_sleeve_sells_from_the_open_with_limits_then_a_market_order(self, tmp_path, mocker):
        runner, _ = _carried_sleeve(tmp_path, mocker, live=True)
        close = _close_outcomes(mocker, runner, [True])
        mocker.patch.object(runner.feed, "watchdog")

        runner.tick()

        assert close.call_args.kwargs["order_options"] == {"limit_attempts": 2, "market_fallback": True}
        row = _rows(tmp_path)[-1]
        assert (row["setup"], row["action"], row["order"]) == ("qqq sleeve", "SELL", "open_limit")

    def test_a_live_sale_ignores_qqq_the_engine_did_not_buy(self, tmp_path, mocker):
        runner, notes = _carried_sleeve(tmp_path, mocker, live=True)
        runner.client.get_open_positions.return_value = {"QQQ": {"qty": 100.0}}
        _close_outcomes(mocker, runner, [True])
        mocker.patch.object(runner.feed, "watchdog")

        runner.tick()

        assert _sleeve(runner)[0].shares == 40
        assert not any("SHARES CHANGED" in n for n in notes)

    def test_a_failed_sale_is_alerted_on_the_next_session(self, tmp_path, mocker):
        runner, _ = _carried_sleeve(tmp_path, mocker, live=True)
        _close_outcomes(mocker, runner, [False])
        mocker.patch.object(runner.feed, "watchdog")
        runner.tick()
        runner._save_state()
        state = json.loads((tmp_path / "state.json").read_text())
        state["session"] = "2026-10-05"
        (tmp_path / "state.json").write_text(json.dumps(state))
        later, notes = _sleeve_runner(tmp_path, mocker, qqq_bars=_bars({}), now="2026-10-06 09:31")

        later._load_state()

        assert _sleeve(later) == []
        assert "still open in the state file, check the broker: QQQ x40" in notes[-1]

    def test_the_broker_check_expects_the_sleeve(self, tmp_path, mocker):
        runner, notes = _carried_sleeve(tmp_path, mocker, live=True)
        runner.client.get_open_positions.return_value = {"QQQ": {"qty": 40.0}}

        runner._check_broker_flat("before the open")

        assert not any("BROKER NOT FLAT" in n for n in notes)

    def test_the_session_summary_splits_plan_and_sleeve(self, tmp_path, mocker):
        runner, notes = _carried_sleeve(tmp_path, mocker)
        runner._on_bar("QQQ", {"time": _ts("2026-10-06 09:30"), "open": 505.0, "high": 506.0, "low": 504.0,
                               "close": 505.5})

        runner._session_summary()

        assert notes[-1] == "[wave engine] 2026-10-06 wave engine: 0 trades closed, $+0.00 | qqq sleeve $+200.00"
