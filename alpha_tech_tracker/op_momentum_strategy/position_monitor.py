import copy
import logging
import threading
import time
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP
from typing import Callable, Optional

import pandas as pd
import pytz

from alpha_tech_tracker.trade_api.execution_client import ExecutionClient

from .config import (
    ARMED_MA20_EXIT,
    MAX_LOSS_PCT,
    TRAILING_MA,
    TRAILING_MA_SWITCH,
    TRAILING_MA_SWITCH_FACTOR,
    TRAILING_MA_SWITCH_PERIOD,
    _notify,
    _fmt_option,
)
from .models import ActivePosition, ReentryWatcher, _D, _stock_bid_ask, apply_slippage
from .order_executor import place_option_order_in_tranches, place_stock_market_order, place_stock_order
from .order_submit import is_market_order
from .replay import _now_et, is_replay_mode

# Imported lazily to avoid circular imports — OptionPriceMonitor imports from contract_selector
# which imports from config which imports from op_momentum_selector.
_OptionPriceMonitor = None


def _get_option_price_monitor_type():
    global _OptionPriceMonitor
    if _OptionPriceMonitor is None:
        from .option_price_monitor import OptionPriceMonitor
        _OptionPriceMonitor = OptionPriceMonitor
    return _OptionPriceMonitor

logger = logging.getLogger(__name__)


def _emit_raw(line: str):
    """Write a line directly to stream handlers in the logger hierarchy, bypassing
    the log formatter so summary tables are not cluttered with timestamps/level/module."""
    lg: Optional[logging.Logger] = logging.getLogger(__name__)
    visited: set = set()
    while lg is not None:
        for handler in lg.handlers:
            if id(handler) in visited:
                continue
            visited.add(id(handler))
            if hasattr(handler, "stream"):
                handler.acquire()
                try:
                    handler.stream.write(line + "\n")
                    handler.stream.flush()
                finally:
                    handler.release()
        if not lg.propagate:
            break
        lg = lg.parent

ET = pytz.timezone("America/New_York")

EXIT_FILLED, EXIT_UNFILLED = "filled", "unfilled"
_ORDER_CLOCK_SLACK = timedelta(seconds=5)  # the broker's clock against ours
_JUST_SOLD = timedelta(minutes=2)
_UNKNOWN_ORDER = "unknown"
_POSITIONS_LAG = timedelta(minutes=10)  # a fresh entry can be missing from the broker's positions this long
ENDED_ORDER_STATUSES = ("filled", "canceled", "cancelled", "expired", "rejected", "done_for_day")
_QUICK_EXIT_MAX_SECONDS = 360  # positions held < 6 min trigger entry-price-first sell
_QUICK_EXIT_STOCK_TOLERANCE_PCT = _D("0.003")  # stock must be within 0.3% of entry price


def _effective_contracts(pos) -> int:
    """Return the filled contract count, falling back to remaining contracts when not yet set."""
    return pos.closed_contracts if pos.closed_contracts > 0 else pos.contracts


def broker_symbol(pos: ActivePosition) -> str:
    return pos.ticker if pos.trade_type == "stock" else pos.option_symbol


def _qty(pos: ActivePosition) -> int:
    return pos.shares if pos.trade_type == "stock" else pos.contracts


def _is_stock_short(pos: ActivePosition) -> bool:
    return pos.trade_type == "stock" and pos.signal == "BEARISH"


def held_qty(at_broker: Optional[dict], pos: ActivePosition) -> int:
    """What the broker holds of pos's symbol in pos's direction; 0 when the account is the other way round."""
    qty = ((at_broker or {}).get(broker_symbol(pos)) or {"qty": 0})["qty"]
    return max(0, int(-qty if _is_stock_short(pos) else qty))


def _order_side(order: dict) -> str:
    return order["side"].lower().replace("_", "").replace(" ", "")


def _is_exit_side(order: dict, pos: ActivePosition) -> bool:
    """The order can close pos. Alpaca's sides are only buy and sell; TradeStation's also tell opening from closing."""
    side = _order_side(order)
    return side.startswith("buy") if _is_stock_short(pos) else side.startswith("sell") and side != "sellshort"


def _is_entry_side(order: dict, pos: ActivePosition) -> bool:
    side = _order_side(order)
    return side.startswith("sell") if _is_stock_short(pos) else side.startswith("buy") and side != "buytocover"


def _orders_of(pos: ActivePosition) -> set:
    """The IDs of the orders known to belong to pos."""
    return {order_id for order_id in (pos.entry_order_id, pos.exit_order_id, *pos.order_ids, *pos.accounted_fills)
            if order_id and order_id != _UNKNOWN_ORDER}


def _order_time(order: dict) -> Optional[datetime]:
    at = order.get("submitted_at")
    if isinstance(at, str):
        at = datetime.fromisoformat(at.replace("Z", "+00:00"))
    return at.replace(tzinfo=pytz.utc) if at is not None and at.tzinfo is None else at


def _quick_exit_entry_price(
    pos: ActivePosition,
    current_stock_price=None,
) -> "Optional[float]":
    """
    Return pos.entry_fill_price (as float) when the position qualifies for a
    quick-exit: try selling at the entry fill price first to avoid locking in a
    loss on a position that never had time to develop.

    Both conditions must hold:
      1. Position has been held less than _QUICK_EXIT_MAX_SECONDS (5 min).
      2. current_stock_price is within _QUICK_EXIT_STOCK_TOLERANCE_PCT (0.5%) of
         pos.entry_stock_price — if the stock has already moved away, the option
         market value is no longer near entry_fill_price and step 0 would waste
         20 seconds on a limit that won't fill.

    Returns None if any condition fails, entry_time is unknown, or
    entry_fill_price was not recorded.
    """
    if pos.entry_fill_price is None or pos.entry_time is None:
        return None
    elapsed = (_now_et() - pos.entry_time).total_seconds()
    if elapsed >= _QUICK_EXIT_MAX_SECONDS:
        return None
    if current_stock_price is not None:
        diff_pct = abs(current_stock_price - pos.entry_stock_price) / pos.entry_stock_price
        if diff_pct > _QUICK_EXIT_STOCK_TOLERANCE_PCT:
            return None
    return float(pos.entry_fill_price)


class PositionMonitor:
    """Monitors open option positions and exits on stop conditions."""

    def __init__(
        self,
        alpaca_client: ExecutionClient,
        signal_engine,
        mock_trade_execution: bool = False,
        trailing_ma: str = TRAILING_MA,
        max_loss_pct: Optional[float] = MAX_LOSS_PCT,
        armed_ma20_exit: bool = ARMED_MA20_EXIT,
        option_price_monitor=None,
        enable_reversal: bool = False,
        reversal_max_bars: int = 3,
        enable_bearish_reentry: bool = False,
        bearish_reentry_max_bars: int = 3,
        enable_bullish_reentry: bool = False,
        bullish_reentry_max_bars: int = 5,
        re_entry_callback=None,
        initial_capital: Optional[float] = None,
        close_callback: Optional[Callable] = None,
        exit_retry_callback: Optional[Callable] = None,
        alpaca_feed=None,
        count_flat_bars_in_held: bool = False,
        trailing_ma_switch: str = TRAILING_MA_SWITCH,
        trailing_ma_switch_factor: float = TRAILING_MA_SWITCH_FACTOR,
        trailing_ma_switch_period: int = TRAILING_MA_SWITCH_PERIOD,
        min_hold_minutes: Optional[int] = None,
        slippage_bps: float = 0.0,
        save_callback: Optional[Callable] = None,
    ):
        """save_callback: saves the positions; called before a close order is sent, so that an engine killed while it
        works finds the position closed with its order unknown, looks for the order and doesn't send another."""
        self._client = alpaca_client
        self._save_callback = save_callback
        self._slippage_bps = slippage_bps
        self._signal_engine = signal_engine
        self._mock_trade_execution = mock_trade_execution
        self._trailing_ma = trailing_ma
        self._max_loss_pct = max_loss_pct
        self._armed_ma20_exit = armed_ma20_exit
        self._option_price_monitor = option_price_monitor
        self._enable_reversal = enable_reversal
        self._reversal_max_bars = reversal_max_bars
        self._enable_bearish_reentry = enable_bearish_reentry
        self._bearish_reentry_max_bars = bearish_reentry_max_bars
        self._enable_bullish_reentry = enable_bullish_reentry
        self._bullish_reentry_max_bars = bullish_reentry_max_bars
        self._re_entry_callback = re_entry_callback
        self._initial_capital = initial_capital
        self._close_callback = close_callback
        self._exit_retry_callback = exit_retry_callback
        self._alpaca_feed = alpaca_feed
        self._count_flat_bars_in_held = count_flat_bars_in_held
        self._trailing_ma_switch = trailing_ma_switch
        self._trailing_ma_switch_factor = _D(str(trailing_ma_switch_factor))
        self._trailing_ma_switch_period = trailing_ma_switch_period
        self._fast_ma_col = f"MA{trailing_ma_switch_period}"
        self._fast_ma_reason = f"trailing_stop_ma{trailing_ma_switch_period}"
        self._min_hold_minutes = min_hold_minutes
        self._positions: list = []
        self._qty_sync_closes: list = []
        self._reentry_watchers: list = []
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

    def add_position(self, position: ActivePosition):
        with self._lock:
            if position.is_qty_sync_close:  # restored from a checkpoint
                self._qty_sync_closes.append(position)
                return
            self._positions.append(position)
            if position.option_symbol:
                logger.info(
                    "Tracking position: %s %s opt=%s contracts=%d",
                    position.ticker,
                    position.signal,
                    position.option_symbol,
                    position.contracts,
                )
            else:
                logger.info(
                    "Tracking position: %s %s [stock] shares=%d",
                    position.ticker,
                    position.signal,
                    position.shares,
                )

    def get_all_positions(self) -> list:
        """Return a thread-safe snapshot of all positions (open and closed), with the parts closed by hand."""
        with self._lock:
            return self._positions + self._qty_sync_closes

    def on_bar(self, ticker: str):
        latest = self._signal_engine.get_latest_bar(ticker)
        if latest is None:
            return

        bar_time = latest.name
        close = _D(latest["Close"])
        high = _D(latest["High"])
        low = _D(latest["Low"])
        bar_open = _D(latest["Open"])
        bar_volume = latest.get("Volume", 0) or 0
        ma20 = latest.get("MA20")
        ma20_val = _D(ma20) if ma20 is not None and not pd.isna(ma20) else None
        ma50 = latest.get("MA50")
        ma50_val = _D(ma50) if ma50 is not None and not pd.isna(ma50) else None
        ma_fast = latest.get(self._fast_ma_col)
        ma_fast_val = _D(ma_fast) if ma_fast is not None and not pd.isna(ma_fast) else None

        to_close = []
        with self._lock:
            for pos in self._positions:
                if pos.ticker != ticker or pos.is_closed:
                    continue
                if pos.entry_bar_time is not None and bar_time == pos.entry_bar_time:
                    continue
                close_intent = self._evaluate_stop(pos, close, high, low, bar_open, ma20_val, ma50_val, bar_time, bar_volume, ma_fast=ma_fast_val)
                if close_intent is not None:
                    reason, override = close_intent
                    pos.is_closed = True
                    pos.exit_reason = reason
                    pos.exit_time = _now_et()
                    self._maybe_create_reentry_watcher(pos, reason)
                    to_close.append((pos, reason, override))

            # When a primary position (not DD) closes for any reason, co-close any open
            # DD add-on for the same window+ticker at the same price.  This ensures the
            # DD always exits with the primary regardless of exit reason (hard stop,
            # trailing stop, EOD), matching the backtest formula
            # effective_exit = max(primary_exit, own_stop) where the DD's own_stop is
            # set equal to winner.hard_stop_price so it never fires independently.
            for _primary, _reason, _override in list(to_close):
                if not _primary.is_doubledown_addon:
                    for _pos in self._positions:
                        if (
                            _pos.is_doubledown_addon
                            and not _pos.is_closed
                            and _pos.ticker == _primary.ticker
                            and _pos.window_label == _primary.window_label
                        ):
                            _pos.is_closed = True
                            _pos.exit_reason = _reason
                            _pos.exit_time = _primary.exit_time
                            to_close.append((_pos, _reason, _override))

            fired_watchers = self._collect_fired_watchers(ticker, close, bar_time, ma20=ma20_val)

        # Execute close operations outside the lock so sequential window drains
        # are not blocked in _get_window_budget() during slow API calls.
        for pos, reason, override in to_close:
            if pos.trade_type == "stock":
                self._close_stock_position(pos, reason, exit_stock_price_override=override)
            else:
                self._close_option_position(pos, reason, exit_stock_price_override=override)
            if self._close_callback:
                self._close_callback(pos)

        self._follow_pending_exits(ticker)

        # Retry any positions whose close order failed on a previous bar.
        # _close_callback is NOT re-invoked — capital was already returned on first close.
        retry_failed = []
        with self._lock:
            for pos in self._positions:
                if pos.ticker == ticker and pos.is_closed and pos.close_order_failed:
                    retry_failed.append(pos)
        _MAX_CLOSE_RETRIES = 3
        for pos in retry_failed:
            if pos.close_order_reconciled or self.exit_needs_no_order(pos):
                continue
            if pos.close_retry_count >= _MAX_CLOSE_RETRIES:
                if not pos.close_alert_sent:
                    pos.close_alert_sent = True
                    logger.warning(
                        "CLOSE RETRY LIMIT reached for %s %s — manual intervention required",
                        pos.ticker, pos.signal,
                    )
                    _notify(
                        f"CLOSE FAILED {pos.ticker} {pos.signal} — {_MAX_CLOSE_RETRIES} retries exhausted, close manually"
                    )
                continue
            pos.close_retry_count += 1
            logger.warning(
                "Retrying failed close order for %s %s reason=%s (attempt %d/%d)",
                pos.ticker,
                pos.signal,
                pos.exit_reason,
                pos.close_retry_count,
                _MAX_CLOSE_RETRIES,
            )
            if pos.trade_type == "stock":
                self._close_stock_position(pos, pos.exit_reason)
            else:
                self._close_option_position(pos, pos.exit_reason)
            if (
                self._exit_retry_callback
                and not pos.close_order_failed
                and pos.exit_fill_price is not None
            ):
                self._exit_retry_callback(pos)

        # Invoke re-entry callbacks outside the lock to avoid deadlock with add_position.
        # In replay mode call synchronously so the position exists for the next bar.
        for w in fired_watchers:
            logger.info(
                "Re-entry trigger fired [%s] %s close=%.2f",
                w.reentry_type,
                w.ticker,
                float(close),
            )
            if self._re_entry_callback:
                if is_replay_mode():
                    self._re_entry_callback(w, close)
                else:
                    threading.Thread(
                        target=self._re_entry_callback,
                        args=(w, close),
                        daemon=True,
                    ).start()

    def _trailing_armed(self, pos: ActivePosition, close, ma20=None, ma50=None) -> bool:
        """
        Returns True when the trailing MA stop is allowed to fire.

        Primary positions (trailing_arm_price=None): always eligible.
        BRE positions start pre-armed (hard_stop_armed=True) and are immediately eligible —
        the hard stop already guards from bar 1.
        Reversal and bullish_reentry positions gate on trailing_arm_price regardless of
        hard_stop_armed — matching the backtest's rev_trailing_armed gate.
        """
        if pos.trailing_arm_price is None:
            return True
        if pos.hard_stop_armed and pos.reentry_type == "bearish_reentry":
            return True
        if not pos.trailing_arm_reached:
            if pos.signal == "BULLISH":
                price_threshold_met = close >= pos.trailing_arm_price
                if price_threshold_met and pos.reentry_type == "bullish_reentry":
                    ma_above = (
                        (self._trailing_ma in ("ma20", "both") and ma20 is not None and close > ma20)
                        or (self._trailing_ma in ("ma50", "both") and ma50 is not None and close > ma50)
                    )
                    pos.trailing_arm_reached = ma_above
                else:
                    pos.trailing_arm_reached = price_threshold_met
            else:
                pos.trailing_arm_reached = close <= pos.trailing_arm_price
        return pos.trailing_arm_reached

    def _evaluate_stop(
        self,
        pos: ActivePosition,
        close,
        high,
        low,
        bar_open,
        ma20: Optional[object],
        ma50: Optional[object],
        bar_time=None,
        bar_volume=0,
        ma_fast: Optional[object] = None,
    ):
        exit_reason = None

        if self._max_loss_pct is not None:
            entry = pos.entry_stock_price
            loss_pct = (
                (entry - close) / entry
                if pos.signal == "BULLISH"
                else (close - entry) / entry
            )
            if loss_pct >= _D(str(self._max_loss_pct)):
                return ("max_loss", None)

        # Trailing-MA-switch: latch use_ma_fast once favorable move reaches threshold.
        # Primary positions measure move from OR midpoint; re-entries from entry price
        # (matches op_momentum_backtest.py).
        if self._trailing_ma_switch != "none":
            if pos.reentry_type is None:
                _ref = (pos.or_high + pos.or_low) / _D("2")
            else:
                _ref = pos.entry_stock_price
            move = (close - _ref) if pos.signal == "BULLISH" else (_ref - close)
            if move > pos.max_favorable_move:
                pos.max_favorable_move = move
            if not pos.use_ma_fast:
                if self._trailing_ma_switch == "after-arm":
                    threshold = pos.or_range
                else:  # "after-target"
                    threshold = self._trailing_ma_switch_factor * pos.or_range
                if pos.max_favorable_move >= threshold:
                    pos.use_ma_fast = True

        # When use_ma_fast is latched, substitute the fast MA into the MA20 slot so
        # the existing trailing-stop logic operates on it. Falls back to MA20 if the
        # fast MA is not yet computed (NaN during warmup).
        eff_ma20 = ma_fast if (pos.use_ma_fast and ma_fast is not None) else ma20
        eff_ma20_reason = self._fast_ma_reason if (pos.use_ma_fast and ma_fast is not None) else "trailing_stop_ma20"

        trailing_armed = self._trailing_armed(pos, close, ma20=ma20, ma50=ma50) if not pos.disable_ma_stop else False

        if pos.signal == "BULLISH":
            if not pos.hard_stop_armed and close > pos.hard_stop_price:
                pos.hard_stop_armed = True
            if pos.hard_stop_armed and self._armed_ma20_exit:
                if eff_ma20 is not None:
                    if close < eff_ma20:
                        exit_reason = eff_ma20_reason
                elif close <= pos.hard_stop_price:
                    exit_reason = "hard_stop"
            elif pos.hard_stop_armed and close <= pos.hard_stop_price:
                exit_reason = "hard_stop"
            elif not pos.hard_stop_armed and close <= pos.fallback_price:
                exit_reason = "fallback_20pct"
            elif (
                trailing_armed
                and self._trailing_ma in ("ma20", "both")
                and eff_ma20 is not None
                and eff_ma20 > pos.hard_stop_price
                and close < eff_ma20
            ):
                exit_reason = eff_ma20_reason
            elif (
                trailing_armed
                and self._trailing_ma in ("ma50", "both")
                and ma50 is not None
                and ma50 > pos.hard_stop_price
                and close < ma50
            ):
                exit_reason = "trailing_stop_ma50"
        else:
            # BRE re-entries (trailing_arm_price set) use midpoint as the MA gate,
            # matching the backtest's br_eff_trail < midpoint condition.
            # Primary bearish positions use or_low (backtest lines 510, 525).
            _bearish_ma_threshold = (
                (pos.or_high + pos.or_low) / _D("2")
                if pos.trailing_arm_price is not None
                else pos.or_low
            )
            if not pos.hard_stop_armed and close < pos.hard_stop_price:
                pos.hard_stop_armed = True
            if pos.hard_stop_armed and self._armed_ma20_exit:
                if eff_ma20 is not None:
                    if close > eff_ma20:
                        exit_reason = eff_ma20_reason
                elif close >= pos.hard_stop_price:
                    exit_reason = "hard_stop"
            elif pos.hard_stop_armed and close >= pos.hard_stop_price:
                exit_reason = "hard_stop"
            elif not pos.hard_stop_armed and close >= pos.fallback_price:
                exit_reason = "fallback_20pct"
            elif (
                trailing_armed
                and self._trailing_ma in ("ma20", "both")
                and eff_ma20 is not None
                and eff_ma20 < _bearish_ma_threshold
                and close > eff_ma20
            ):
                exit_reason = eff_ma20_reason
            elif (
                trailing_armed
                and self._trailing_ma in ("ma50", "both")
                and ma50 is not None
                and ma50 < _bearish_ma_threshold
                and close > ma50
            ):
                exit_reason = "trailing_stop_ma50"

        if not exit_reason and pos.timed_exit_minutes is not None and pos.entry_time is not None:
            if bar_time is not None:
                bar_dt = bar_time if hasattr(bar_time, "tzinfo") else bar_time.to_pydatetime()
                timed_exit_dt = pos.entry_time + timedelta(minutes=pos.timed_exit_minutes)
                if bar_dt >= timed_exit_dt:
                    exit_reason = "timed_exit"

        # Minimum hold interval: suppress any exit (hard stop, fallback, trailing MA,
        # max loss, timed exit) until entry_time + min_hold_minutes has elapsed. Latch
        # state above (hard_stop_armed, use_ma_fast, max_favorable_move, trailing_arm_reached)
        # still updates normally — only the firing of the exit is held back. EOD close
        # (close_all) is separate from this method and is never gated by min-hold.
        if (
            exit_reason
            and self._min_hold_minutes
            and pos.entry_time is not None
            and bar_time is not None
        ):
            bar_dt = bar_time if hasattr(bar_time, "tzinfo") else bar_time.to_pydatetime()
            min_hold_dt = pos.entry_time + timedelta(minutes=self._min_hold_minutes)
            if bar_dt < min_hold_dt:
                exit_reason = None

        if exit_reason:
            # Every exit is decided on the bar close, so no exit price override: replay fills at
            # that bar's close (as the selector backtest does) and live sends the order from the
            # quote. Filling a hard stop at the stop price was a look-ahead the live fills don't get.
            return (exit_reason, None)
        else:
            if bar_time is not None and bar_time == pos.last_evaluated_bar_time:
                return None  # same bar repeated poll — don't double-count
            pos.last_evaluated_bar_time = bar_time
            if self._count_flat_bars_in_held or bar_volume > 0:
                pos.bars_held += 1
            return None

    def _maybe_create_reentry_watcher(self, pos: ActivePosition, reason: str):
        if reason not in ("hard_stop", "fallback_20pct"):
            return
        # Don't cascade: only primary positions can spawn re-entry watchers.
        # Re-entry positions (trailing_arm_price set) and DD add-ons are both excluded —
        # backtest allows only one level of re-entry per primary trade.
        if pos.trailing_arm_price is not None or pos.is_doubledown_addon:
            return

        midpoint = (_D(str(pos.or_high)) + _D(str(pos.or_low))) / _D("2")

        # Reversal and BRE are created simultaneously when both are eligible.
        # Both watchers compete on subsequent bars; whichever trigger fires first wins.
        # _collect_fired_watchers enforces reversal priority if both fire on the same bar,
        # and removes all sibling watchers for the ticker once one fires.
        # This matches the backtest's behaviour: it scans for the reversal trigger
        # exhaustively and falls through to BRE only if the reversal never fires —
        # equivalent to "first chronological trigger wins, reversal breaks ties."
        if (
            self._enable_reversal
            and pos.signal == "BEARISH"
            and pos.bars_held <= self._reversal_max_bars
        ):
            self._reentry_watchers.append(
                ReentryWatcher(
                    ticker=pos.ticker,
                    reentry_type="reversal",
                    primary_signal="BEARISH",
                    or_high=pos.or_high,
                    or_low=pos.or_low,
                    or_range=pos.or_range,
                    midpoint=midpoint,
                    window_label=pos.window_label,
                    rank=pos.rank,
                    window_budget=pos.window_budget,
                    primary_exit_bar_time=pos.exit_time,
                )
            )
            logger.info(
                "Reversal watcher created for %s (bars_held=%d)", pos.ticker, pos.bars_held
            )

        if (
            self._enable_bearish_reentry
            and pos.signal == "BEARISH"
            and pos.bars_held <= self._bearish_reentry_max_bars
        ):
            self._reentry_watchers.append(
                ReentryWatcher(
                    ticker=pos.ticker,
                    reentry_type="bearish_reentry",
                    primary_signal="BEARISH",
                    or_high=pos.or_high,
                    or_low=pos.or_low,
                    or_range=pos.or_range,
                    midpoint=midpoint,
                    window_label=pos.window_label,
                    rank=pos.rank,
                    window_budget=pos.window_budget,
                    primary_exit_bar_time=pos.exit_time,
                )
            )
            logger.info(
                "Bearish re-entry watcher created for %s (bars_held=%d)",
                pos.ticker,
                pos.bars_held,
            )

        if (
            self._enable_bullish_reentry
            and pos.signal == "BULLISH"
            and pos.bars_held <= self._bullish_reentry_max_bars
        ):
            self._reentry_watchers.append(
                ReentryWatcher(
                    ticker=pos.ticker,
                    reentry_type="bullish_reentry",
                    primary_signal="BULLISH",
                    or_high=pos.or_high,
                    or_low=pos.or_low,
                    or_range=pos.or_range,
                    midpoint=midpoint,
                    window_label=pos.window_label,
                    rank=pos.rank,
                    window_budget=pos.window_budget,
                    primary_exit_bar_time=pos.exit_time,
                )
            )
            logger.info(
                "Bullish re-entry watcher created for %s (bars_held=%d)",
                pos.ticker,
                pos.bars_held,
            )

    def _collect_fired_watchers(self, ticker: str, close, bar_time, ma20=None) -> list:
        """Collect and remove watchers that trigger on this bar. Called under self._lock.

        When reversal and BRE both fire on the same bar, only the reversal is returned
        (matching backtest priority). Once any watcher fires, all remaining watchers for
        the same ticker are also removed to prevent a sibling from firing on a later bar.
        """
        if not self._reentry_watchers:
            return []

        fired = []
        for w in self._reentry_watchers:
            if w.ticker != ticker:
                continue
            if w.primary_exit_bar_time is not None and bar_time == w.primary_exit_bar_time:
                continue
            if w.reentry_type in ("reversal", "bullish_reentry"):
                triggered = close > w.or_high
            else:
                # BRE requires close below OR low AND below MA20 to avoid
                # re-entering against the intraday trend when price has recovered.
                if close < w.or_low and ma20 is None:
                    logger.debug(
                        "BRE watcher %s skipped: close=%.2f < or_low=%.2f but MA20 unavailable",
                        w.ticker, float(close), float(w.or_low),
                    )
                triggered = (
                    close < w.or_low
                    and ma20 is not None
                    and close < ma20
                )
            if triggered:
                fired.append(w)

        if not fired:
            return fired

        # Reversal takes priority when it fires on the same bar as BRE.
        reversal_fired = [w for w in fired if w.reentry_type == "reversal"]
        if reversal_fired and len(fired) > 1:
            fired = reversal_fired

        # Remove watchers that share the same ticker AND primary_exit_bar_time as the
        # fired watcher(s).  Only true siblings (same exit) are cleaned up — watchers
        # from a different exit on the same ticker (e.g. an M1 BRE that outlives an A1
        # reversal) are kept so they can fire later.
        fired_exit_times = {w.primary_exit_bar_time for w in fired}
        self._reentry_watchers = [
            w for w in self._reentry_watchers
            if not (w.ticker == ticker and w.primary_exit_bar_time in fired_exit_times)
        ]

        return fired

    def _close_position(self, pos: ActivePosition, reason: str, exit_stock_price_override=None, order_options=None):
        pos.is_closed = True
        pos.exit_reason = reason
        pos.exit_time = _now_et()
        self._maybe_create_reentry_watcher(pos, reason)

        if pos.trade_type == "stock":
            self._close_stock_position(pos, reason, exit_stock_price_override=exit_stock_price_override,
                                       order_options=order_options)
        else:
            self._close_option_position(pos, reason, exit_stock_price_override=exit_stock_price_override)

        if self._close_callback:
            self._close_callback(pos)

    def exit_needs_no_order(self, pos: ActivePosition) -> bool:
        """For a close whose fate is open (exit_unverified, after a restart): reads the broker's orders since the
        close was decided. True when no order is to be sent now: the exit filled or is still working, the broker
        doesn't hold the position, or it doesn't answer (asked again on the next call). False: send the close."""
        if not pos.exit_unverified:
            return False
        name = broker_symbol(pos)
        try:
            return self._resolve_exit(pos, name)
        except Exception:  # must not keep the other positions from closing
            logger.warning("Could not settle the exit of %s", name, exc_info=True)
            if not pos.close_alert_sent:
                pos.close_alert_sent = True
                _notify(f"CLOSE UNCONFIRMED {name}: the broker doesn't answer what became of its close; nothing is "
                        f"sent until it does — check the broker")
            return True

    def _resolve_exit(self, pos: ActivePosition, name: str) -> bool:
        try:
            orders = self._client.get_todays_orders(name)
        except NotImplementedError:
            orders = []
        at_broker = self._client.get_open_positions()
        exits = self._exit_orders(pos, orders)

        is_stock = pos.trade_type == "stock"
        working = [o for o in exits if o["status"] not in ENDED_ORDER_STATUSES + ("replaced",)]
        fills = []  # order ID, quantity not yet taken off the position, price
        for order in exits:
            left = int(order["filled_qty"] or 0) - pos.accounted_fills.get(order["order_id"], 0)
            if order not in working and left > 0 and order["filled_avg_price"]:
                fills.append((order["order_id"], left, _D(str(order["filled_avg_price"]))))
        sold = sum(left for _, left, _ in fills)
        price = sum(left * price for _, left, price in fills) / sold if sold else None
        sold = max(0, sold - pos.accounted_fills.get(_UNKNOWN_ORDER, 0))

        if working:
            order_id = working[-1]["order_id"]
            logger.warning("The exit order %s of %s is still working", order_id, name)
            _notify(f"CLOSE STILL WORKING {name}: order {order_id} from before the restart; a limit order is cancelled "
                    f"and what it leaves is sold")
            if is_stock:  # followed like any exit left working
                pos.exit_order_id, pos.exit_fill_pending = order_id, True
                pos.exit_partial_qty, pos.exit_partial_price = sold, price if sold else None
                pos.close_order_failed = pos.exit_unverified = False
                pos.unresolved_order_id = None
                self._cancel_resting_exit(pos)
            else:
                self._client.cancel_order(order_id)
            return True

        pos.close_alert_sent = False
        qty = _qty(pos)
        if sold >= qty:
            self._account(pos, sold, {order_id: left for order_id, left, _ in fills})
            pos.exit_unverified, pos.unresolved_order_id = False, None
            pos.exit_order_id, pos.exit_fill_price = fills[-1][0], price
            pos.close_order_failed = False
            if not is_stock:
                pos.closed_contracts, pos.contracts = pos.closed_contracts + qty, 0
            _notify(f"CLOSE CONFIRMED {name} x{qty} @ ${float(price):.2f}: it had filled before the restart")
            if self._exit_retry_callback:
                self._exit_retry_callback(pos)
            return True
        if sold:
            self._book_partial_exit(pos, sold, price, {order_id: left for order_id, left, _ in fills})

        pos.exit_unverified, pos.unresolved_order_id = False, None
        with self._lock:
            has_others = any(p is not pos and not p.is_closed and broker_symbol(p) == name for p in self._positions)
        fresh = pos.entry_time is not None and _now_et() - pos.entry_time < _POSITIONS_LAG
        if self._still_held(pos, at_broker, orders) or (fresh and not held_qty(at_broker, pos) and not has_others):
            return False
        pos.close_order_reconciled = True  # the reconciliation looks for its price
        _notify(f"CLOSE NOT SENT {name} x{_qty(pos)}: the broker no longer holds it and shows no exit order — check "
                f"the broker")
        return True

    def _still_held(self, pos: ActivePosition, at_broker: dict, orders: list) -> bool:
        """The broker holds more of pos's symbol than the other positions in it account for, and than orders of no
        position bought since pos was entered (an entry still filling, a purchase by hand). One sold a moment ago can
        still be in the broker's list."""
        with self._lock:
            known = set().union(*(_orders_of(p) for p in self._positions + self._qty_sync_closes))
            others = sum(_qty(p) for p in self._positions if p is not pos and broker_symbol(p) == broker_symbol(pos)
                         and (not p.is_closed or (p.exit_time and _now_et() - p.exit_time < _JUST_SOLD)))
        untracked = sum(int(o["filled_qty"] or 0) for o in orders if _is_entry_side(o, pos) and o["order_id"] not in known
                        and pos.entry_time is not None and _order_time(o) is not None
                        and _order_time(o) >= pos.entry_time)
        return held_qty(at_broker, pos) > others + untracked

    def _reopen_close(self, pos: ActivePosition, at_broker: dict) -> bool:
        """A close taken for done although the broker holds the shares (its list had lagged): checked and sent again.
        Without the broker's orders nothing tells whose shares they are, so the next call asks again."""
        if not pos.close_order_reconciled or not held_qty(at_broker, pos):
            return False
        try:
            if not self._still_held(pos, at_broker, self._client.get_todays_orders(broker_symbol(pos))):
                return False
        except Exception:
            logger.warning("Could not tell whose %s the broker holds", broker_symbol(pos), exc_info=True)
            return False
        with self._lock:
            pos.close_order_reconciled, pos.exit_unverified = False, True
            pos.reconcile_pending_count = pos.close_retry_count = 0
        _notify(f"CLOSE REOPENED {broker_symbol(pos)} x{_qty(pos)}: the broker still holds it")
        return True

    def _book_partial_exit(self, pos: ActivePosition, sold: int, price, taken: dict):
        """The part of a close that filled before the restart becomes a record of its own. Its slot was returned when
        the position closed, so only the P&L is added."""
        part = copy.copy(pos)
        fraction = _D(sold) / _D(_qty(pos))
        self._account(pos, sold, taken)
        for p, qty in ((part, sold), (pos, _qty(pos) - sold)):
            if pos.trade_type == "stock":
                p.shares = qty
            else:
                p.contracts = qty
        part.closed_contracts = 0  # what was sold before stays with pos, whose close books it
        if pos.slot_capital is not None:
            part.slot_capital = pos.slot_capital * fraction
            pos.slot_capital -= part.slot_capital
        part.exit_fill_price, part.exit_order_id = price, list(taken)[-1]
        part.close_order_failed = part.exit_unverified = False
        part.is_qty_sync_close = True
        with self._lock:
            self._qty_sync_closes.append(part)
        _notify(f"CLOSE PARTLY CONFIRMED {broker_symbol(pos)}: {sold} @ ${float(price):.2f} had filled before the "
                f"restart, {_qty(pos)} left to sell")
        if self._exit_retry_callback:
            self._exit_retry_callback(part)

    @staticmethod
    def _account(pos: ActivePosition, qty: int, taken: dict):
        """Notes which orders sold the qty that is taken off the position (taken: order ID -> quantity)."""
        fills = dict(pos.accounted_fills)
        rest = qty - sum(taken.values())
        for order_id, sold in list(taken.items()) + ([(pos.exit_order_id or _UNKNOWN_ORDER, rest)] if rest > 0 else []):
            fills[order_id] = int(fills.get(order_id, 0) + sold)
        pos.accounted_fills = fills

    def _exit_orders(self, pos: ActivePosition, orders: list) -> list:
        """The orders that can be pos's exit, oldest first: its closing side, no more than its size, sent after the
        close was decided, not known to belong to another position."""
        since = (pos.exit_time or pos.entry_time) - _ORDER_CLOCK_SLACK
        with self._lock:
            tracked = self._positions + self._qty_sync_closes
        of_others = set().union(*(_orders_of(p) for p in tracked if p.entry_order_id != pos.entry_order_id))
        size = _qty(pos) + sum(pos.accounted_fills.values())
        found = [o for o in orders if _is_exit_side(o, pos) and o["order_id"] not in of_others
                 and o["quantity"] <= size and _order_time(o) is not None and _order_time(o) >= since]
        return sorted(found, key=_order_time)

    def _save_before_order(self):
        if self._save_callback:
            self._save_callback()

    def _close_stock_position(self, pos: ActivePosition, reason: str, exit_stock_price_override=None,
                              order_options=None):
        """order_options: extra place_stock_order arguments (limit_attempts, market_fallback) for the escalated
        close; the end-of-day close stays one market order and takes only note_id."""
        if self.exit_needs_no_order(pos):
            return
        logger.info(
            "EXIT %s %s reason=%s shares=%d",
            pos.ticker,
            pos.signal,
            reason,
            pos.shares,
        )

        mid = None
        if exit_stock_price_override is not None:
            mid = exit_stock_price_override
        elif is_replay_mode():
            latest_bar = self._signal_engine.get_latest_bar(pos.ticker)
            if latest_bar is not None:
                mid = _D(str(latest_bar["Close"]))
        else:
            try:
                raw_quote = self._client.get_stock_quote(
                    pos.ticker,
                    **({"feed": self._alpaca_feed} if self._alpaca_feed is not None else {})
                )
                bid_f, ask_f = _stock_bid_ask(raw_quote)
                bid = _D(str(bid_f))
                ask = _D(str(ask_f))
                mid = (bid + ask) / _D("2")
                logger.info(
                    "EXIT STOCK QUOTE %s: bid=%s ask=%s mid=%s",
                    pos.ticker,
                    bid,
                    ask,
                    mid.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
                )
            except Exception:
                logger.exception("Could not fetch exit stock quote for %s", pos.ticker)

        if not self._mock_trade_execution and not is_replay_mode():
            try:
                open_positions = self._client.get_open_positions()
                broker_entry = open_positions.get(pos.ticker)
                broker_qty = held_qty(open_positions, pos)
                if broker_qty == 0:  # not there, or the account is the other way round: this order would add to it
                    logger.warning(
                        "PRE-CLOSE SYNC %s [stock]: not found at broker — checking entry order status",
                        pos.ticker,
                    )
                    if broker_entry is None and pos.entry_order_id and self._entry_confirmed_filled_no_manual_close(pos):
                        broker_qty = pos.shares
                    else:
                        fill_price = self._fetch_manual_close_fill_price(pos)
                        if fill_price is not None:
                            pos.exit_fill_price = fill_price
                            pos.exit_reason = "manual_close"
                            pos.close_order_failed = False
                        else:
                            # Fill not yet in order history — let reconciliation thread retry.
                            pos.close_order_failed = True
                            pos.close_order_reconciled = True
                        price_str = f", exit ${float(fill_price):.2f}" if fill_price is not None else ""
                        _notify(
                            f"MANUAL CLOSE DETECTED {pos.ticker} x{pos.shares} shares"
                            f" — position already closed at broker{price_str}"
                        )
                        return
                if broker_qty < pos.shares:
                    manually_closed_qty = pos.shares - broker_qty
                    logger.warning(
                        "PRE-CLOSE SYNC %s [stock]: broker qty=%d < engine qty=%d"
                        " — adjusting (partial manual close detected)",
                        pos.ticker, broker_qty, pos.shares,
                    )
                    # Scale slot_capital proportionally so the partial-close record and
                    # the remaining position don't each carry the full original slot
                    # (see QTY SYNC fix below for the same pattern).
                    if pos.slot_capital is not None:
                        close_fraction = _D(manually_closed_qty) / _D(pos.shares)
                        partial_slot_capital = pos.slot_capital * close_fraction
                    else:
                        partial_slot_capital = None

                    taken = {}
                    fill_price = self._fetch_manual_close_fill_price(pos, taken, manually_closed_qty)
                    self._account(pos, manually_closed_qty, taken)
                    # first, so that a checkpoint written below doesn't count the shares twice
                    whole = copy.copy(pos)
                    if pos.slot_capital is not None:
                        pos.slot_capital -= partial_slot_capital
                    pos.shares = broker_qty
                    if fill_price is not None:
                        partial_closed = copy.copy(whole)
                        partial_closed.shares = manually_closed_qty
                        partial_closed.slot_capital = partial_slot_capital
                        partial_closed.exit_fill_price = fill_price
                        partial_closed.is_closed = True
                        partial_closed.exit_reason = "manual_close"
                        partial_closed.exit_time = _now_et()
                        partial_closed.is_qty_sync_close = True
                        self._qty_sync_closes.append(copy.copy(partial_closed))
                        if self._close_callback:
                            self._close_callback(partial_closed)
                        _notify(
                            f"PARTIAL MANUAL CLOSE {pos.ticker}:"
                            f" engine={whole.shares} broker={broker_qty} shares"
                            f" — recorded manual close of {manually_closed_qty}"
                            f" @ ${float(fill_price):.2f}"
                            f" — selling remaining {broker_qty} shares"
                        )
                    else:
                        _notify(
                            f"PARTIAL MANUAL CLOSE {pos.ticker}:"
                            f" engine={whole.shares} broker={broker_qty} shares"
                            f" — fill price unknown, P&L not recorded"
                            f" — selling remaining {broker_qty} shares"
                        )
            except Exception:
                logger.warning(
                    "PRE-CLOSE SYNC: broker qty check failed for %s [stock]"
                    " — proceeding with engine qty=%d",
                    pos.ticker, pos.shares, exc_info=True,
                )

        is_short = pos.signal == "BEARISH"
        close_order_action = "BUY_COVER" if is_short else "SELL_CLOSE"
        close_label = "BUY TO COVER" if is_short else "SELL"

        mid_str = f" @ ~${float(mid):.2f}" if mid is not None else ""
        prefix = "[SIMULATE] " if self._mock_trade_execution else ""
        _notify(f"{prefix}{close_label} {pos.ticker} x{pos.shares} shares{mid_str} reason={reason}")

        if self._mock_trade_execution:
            sim_mid = (
                mid.quantize(_D("0.01"), rounding=ROUND_HALF_UP)
                if mid is not None
                else _D("0")
            )
            if mid is not None:
                sim_mid = apply_slippage(sim_mid, is_buy=is_short, slippage_bps=self._slippage_bps)
            pos.simulated_exit_mid = sim_mid
            logger.info(
                "SIMULATE %s %s shares=%d simulated_fill=%.2f (no order placed)",
                close_order_action,
                pos.ticker,
                pos.shares,
                sim_mid,
            )
            return

        self._save_before_order()
        try:
            if reason == "end_of_day":
                logger.info(
                    "EOD %s stock market order: %s %d shares",
                    close_order_action,
                    pos.ticker,
                    pos.shares,
                )
                order = place_stock_market_order(
                    self._client,
                    pos.ticker,
                    pos.shares,
                    close_order_action,
                    client_order_id=pos.unresolved_order_id,
                    **{k: v for k, v in (order_options or {}).items() if k == "note_id"},
                )
            else:
                logger.info(
                    "Placing %s stock with fill escalation: %s %d shares",
                    close_order_action,
                    pos.ticker,
                    pos.shares,
                )
                latest_bar = self._signal_engine.get_latest_bar(pos.ticker)
                exit_signal_price = (
                    float(latest_bar["Close"]) if latest_bar is not None else None
                )
                order = place_stock_order(
                    client=self._client,
                    ticker=pos.ticker,
                    shares=pos.shares,
                    order_action=close_order_action,
                    feed=self._alpaca_feed,
                    signal_price=exit_signal_price,
                    client_order_id=pos.unresolved_order_id,
                    **(order_options or {}),
                )
            pos.unresolved_order_id = None
            pos.order_ids = pos.order_ids + list(order.get("order_ids") or [])
            pos.exit_order_id = order.get("order_id")
            pos.close_order_failed = False
            logger.info("Stock close order placed: %s", pos.exit_order_id)
            sold = order.get("total_filled_qty")
            if sold is not None and sold < pos.shares:
                logger.error("PARTIAL CLOSE %s: %d of %d shares filled", pos.ticker, sold, pos.shares)
                if order.get("still_working"):
                    pos.exit_fill_pending = True
                    # what the orders before the working one sold; its own fills are read when it has ended
                    pos.exit_partial_qty = order.get("earlier_filled_qty", sold)
                    earlier = order.get("earlier_fill_price", order.get("avg_fill_price"))
                    pos.exit_partial_price = _D(str(earlier)) if pos.exit_partial_qty and earlier else None
                    _notify(f"PARTIAL CLOSE {pos.ticker}: {sold} of {pos.shares} shares filled, order "
                            f"{pos.exit_order_id} still working at the broker — check that it fills")
                else:
                    pos.ended_exit = (sold, order.get("avg_fill_price"))
                    # the retry's pre-close sync sells what the broker still holds
                    if not pos.close_order_reconciled:
                        pos.close_order_failed = True
                    _notify(f"PARTIAL CLOSE {pos.ticker}: {sold} of {pos.shares} shares filled, "
                            f"{pos.shares - sold} still at the broker — retrying the close")
                    return
            avg_fill = order.get("avg_fill_price")
            if avg_fill:
                pos.exit_fill_price = _D(str(avg_fill))
                return
            self._poll_exit_fill_price(pos)
        except Exception as exc:
            logger.exception("Failed to place stock close order for %s", pos.ticker)
            pos.unresolved_order_id = getattr(exc, "client_order_id", None)
            pos.order_ids = pos.order_ids + list(getattr(exc, "order_ids", None) or [])
            if not pos.close_order_reconciled:
                pos.close_order_failed = True
            _notify(f"CLOSE FAILED {pos.ticker} x{pos.shares} shares reason={reason} — close manually")

    def _close_option_position(self, pos: ActivePosition, reason: str, exit_stock_price_override=None):
        logger.info(
            "EXIT %s %s reason=%s opt=%s contracts=%d",
            pos.ticker,
            pos.signal,
            reason,
            pos.option_symbol,
            pos.contracts,
        )
        mid = None
        option_type_lower = "call" if pos.signal == "BULLISH" else "put"
        if self._option_price_monitor and not self._mock_trade_execution:
            try:
                try:
                    kwargs = {"feed": self._alpaca_feed} if self._alpaca_feed is not None else {}
                    raw_quote = self._client.get_stock_quote(pos.ticker, **kwargs)
                    bid_f, ask_f = _stock_bid_ask(raw_quote)
                    stock_price = (_D(str(bid_f)) + _D(str(ask_f))) / _D("2")
                except Exception:
                    current_bar = self._signal_engine.get_latest_bar(pos.ticker)
                    stock_price = _D(str(current_bar["Close"])) if current_bar is not None else pos.entry_stock_price
                mid = self._option_price_monitor.get_fair_price(
                    pos.ticker, pos.option_symbol, option_type_lower, stock_price
                )
                logger.info("EXIT FAIR PRICE %s: %s (from OptionPriceMonitor)", pos.option_symbol, mid)
            except Exception:
                logger.warning("get_fair_price failed for %s at exit, falling back to quote mid", pos.option_symbol)
                mid = None

        if mid is None:
            if self._mock_trade_execution:
                from .mock_option_pricer import mock_exit_price, _TIME_DECAY
                current_bar = self._signal_engine.get_latest_bar(pos.ticker)
                if current_bar is not None and pos.simulated_entry_mid:
                    if exit_stock_price_override is not None:
                        exit_stock_price = exit_stock_price_override
                    else:
                        exit_stock_price = _D(str(current_bar["Close"]))
                    time_decay = _D("1") if pos.bars_held < 12 else _TIME_DECAY
                    mid = mock_exit_price(
                        exit_stock_price=exit_stock_price,
                        option_symbol=pos.option_symbol,
                        option_type=option_type_lower,
                        entry_price=pos.simulated_entry_mid,
                        entry_stock_price=_D(str(pos.entry_stock_price)),
                        time_decay=time_decay,
                    )
                    logger.info("MOCK EXIT PRICE %s: %s", pos.option_symbol, mid)
            else:
                try:
                    q = self._client.get_option_quote_by_occ(pos.option_symbol)
                    bid = _D(str(q["bid"]))
                    ask = _D(str(q["ask"]))
                    mid = _D(str(q["mid"]))
                    logger.info(
                        "EXIT QUOTE %s: bid=%s ask=%s mid=%s",
                        pos.option_symbol,
                        bid,
                        ask,
                        mid.quantize(_D("0.01"), rounding=ROUND_HALF_UP),
                    )
                except Exception:
                    logger.exception(
                        "Could not fetch exit quote for %s, using market order",
                        pos.option_symbol,
                    )

        if not self._mock_trade_execution and not is_replay_mode():
            try:
                open_positions = self._client.get_open_positions()
                broker_entry = open_positions.get(pos.option_symbol)
                broker_qty = held_qty(open_positions, pos)
                if broker_qty == 0:
                    logger.warning(
                        "PRE-CLOSE SYNC %s: not found at broker — checking entry order status",
                        pos.option_symbol,
                    )
                    if broker_entry is None and pos.entry_order_id and self._entry_confirmed_filled_no_manual_close(pos):
                        # Entry confirmed filled, no manual sell found — positions API lag.
                        # Proceed with close using the engine's known contract count.
                        broker_qty = pos.contracts
                    else:
                        fill_est = self._fetch_manual_close_fill_price(pos)
                        if fill_est is not None:
                            pos.exit_fill_price = fill_est
                            pos.exit_reason = "manual_close"
                            pos.close_order_failed = False
                        else:
                            # Fill not yet in order history — let reconciliation thread retry.
                            pos.close_order_failed = True
                            pos.close_order_reconciled = True
                        _notify(
                            f"MANUAL CLOSE DETECTED {_fmt_option(pos.option_symbol)} x{pos.contracts}"
                            f" — position already closed at broker, skipping order"
                        )
                        return
                if broker_qty < pos.contracts:
                    manually_closed_qty = pos.contracts - broker_qty
                    logger.warning(
                        "PRE-CLOSE SYNC %s: broker qty=%d < engine qty=%d"
                        " — adjusting (partial manual close detected)",
                        pos.option_symbol, broker_qty, pos.contracts,
                    )
                    # Scale slot_capital proportionally so the partial-close record and
                    # the remaining position don't each carry the full original slot
                    # (see QTY SYNC fix for the same pattern).
                    if pos.slot_capital is not None:
                        close_fraction = _D(manually_closed_qty) / _D(pos.contracts)
                        partial_slot_capital = pos.slot_capital * close_fraction
                    else:
                        partial_slot_capital = None

                    taken = {}
                    fill_price = self._fetch_manual_close_fill_price(pos, taken, manually_closed_qty)
                    self._account(pos, manually_closed_qty, taken)
                    # first, so that a checkpoint written below doesn't count the shares twice
                    whole = copy.copy(pos)
                    if pos.slot_capital is not None:
                        pos.slot_capital -= partial_slot_capital
                    pos.contracts = broker_qty
                    if fill_price is not None:
                        partial_closed = copy.copy(whole)
                        partial_closed.contracts = manually_closed_qty
                        partial_closed.slot_capital = partial_slot_capital
                        partial_closed.exit_fill_price = fill_price
                        partial_closed.is_closed = True
                        partial_closed.exit_reason = "manual_close"
                        partial_closed.exit_time = _now_et()
                        partial_closed.is_qty_sync_close = True
                        self._qty_sync_closes.append(copy.copy(partial_closed))
                        if self._close_callback:
                            self._close_callback(partial_closed)
                        _notify(
                            f"PARTIAL MANUAL CLOSE {_fmt_option(pos.option_symbol)}:"
                            f" engine={whole.contracts} broker={broker_qty}"
                            f" — recorded manual close of {manually_closed_qty}"
                            f" @ ${float(fill_price):.2f}"
                            f" — selling remaining {broker_qty} contracts"
                        )
                    else:
                        _notify(
                            f"PARTIAL MANUAL CLOSE {_fmt_option(pos.option_symbol)}:"
                            f" engine={whole.contracts} broker={broker_qty}"
                            f" — fill price unknown, P&L not recorded"
                            f" — selling remaining {broker_qty} contracts"
                        )
            except Exception:
                logger.warning(
                    "PRE-CLOSE SYNC: broker qty check failed for %s"
                    " — proceeding with engine qty=%d",
                    pos.option_symbol, pos.contracts, exc_info=True,
                )

        mid_str = f" @ ~${float(mid):.2f}" if mid is not None else ""
        prefix = "[SIMULATE] " if self._mock_trade_execution else ""
        _notify(f"{prefix}SELL {_fmt_option(pos.option_symbol)} x{pos.contracts}{mid_str} reason={reason}")

        if self._mock_trade_execution:
            sim_mid = (
                mid.quantize(_D("0.01"), rounding=ROUND_HALF_UP)
                if mid is not None
                else _D("0")
            )
            pos.simulated_exit_mid = sim_mid
            logger.info(
                "SIMULATE SELL_CLOSE %s contracts=%d simulated_fill=%.2f (no order placed)",
                pos.option_symbol,
                pos.contracts,
                sim_mid,
            )
            return

        self._save_before_order()
        try:
            option_type = "CALL" if pos.signal == "BULLISH" else "PUT"

            opm = self._option_price_monitor
            se = self._signal_engine
            _esc_client = self._client
            _esc_feed = self._alpaca_feed
            if opm is not None:
                def _exit_fair_price_fn(
                    _ticker=pos.ticker,
                    _symbol=pos.option_symbol,
                    _otype=option_type_lower,
                    _entry_stock=pos.entry_stock_price,
                ):
                    try:
                        kwargs = {"feed": _esc_feed} if _esc_feed is not None else {}
                        raw_quote = _esc_client.get_stock_quote(_ticker, **kwargs)
                        bid_f, ask_f = _stock_bid_ask(raw_quote)
                        stock_price = (_D(str(bid_f)) + _D(str(ask_f))) / _D("2")
                    except Exception:
                        bar = se.get_latest_bar(_ticker) if se else None
                        stock_price = _D(str(bar["Close"])) if bar is not None else _D(str(_entry_stock))
                    return opm.get_fair_price(_ticker, _symbol, _otype, stock_price)
            else:
                _exit_fair_price_fn = None

            if reason == "end_of_day":
                logger.info(
                    "EOD SELL_CLOSE with fill escalation: %s %d contracts",
                    pos.option_symbol,
                    pos.contracts,
                )
                quick_exit_fill_price = None
            else:
                latest_bar = self._signal_engine.get_latest_bar(pos.ticker)
                current_stock_price = (
                    _D(str(latest_bar["Close"])) if latest_bar is not None else None
                )
                quick_exit_fill_price = _quick_exit_entry_price(
                    pos, current_stock_price=current_stock_price
                )
                if quick_exit_fill_price is not None:
                    logger.info(
                        "Placing SELL_CLOSE quick-exit: %s %d contracts"
                        " (held < %ds, stock within %.1f%% of entry, will try entry_fill_price first)",
                        pos.option_symbol,
                        pos.contracts,
                        _QUICK_EXIT_MAX_SECONDS,
                        float(_QUICK_EXIT_STOCK_TOLERANCE_PCT * 100),
                    )
                else:
                    logger.info(
                        "Placing SELL_CLOSE with fill escalation: %s %d contracts",
                        pos.option_symbol,
                        pos.contracts,
                    )
            original_contracts = pos.contracts
            fills = {}
            last_order, filled = place_option_order_in_tranches(
                client=self._client,
                ticker=pos.ticker,
                option_symbol=pos.option_symbol,
                option_type=option_type,
                contracts=pos.contracts,
                order_action="SELL_CLOSE",
                entry_fill_price=quick_exit_fill_price,
                get_fair_price_fn=_exit_fair_price_fn,
                feed=self._alpaca_feed,
                fills_by_order=fills,
            )
            pos.contracts -= filled
            pos.closed_contracts += filled
            if filled:
                self._account(pos, filled, fills or {last_order.get("order_id") or _UNKNOWN_ORDER: filled})
            pos.exit_order_id = last_order.get("order_id")
            if pos.contracts > 0:
                if not pos.close_order_reconciled:
                    pos.close_order_failed = True
                if filled > 0:
                    _notify(
                        f"CLOSE PARTIAL {pos.option_symbol}:"
                        f" {filled}/{original_contracts} contracts closed,"
                        f" {pos.contracts} still open reason={reason} — retry pending"
                    )
                else:
                    _notify(
                        f"CLOSE MISSED {pos.option_symbol} x{original_contracts}"
                        f" reason={reason} — manual close required"
                    )
            else:
                pos.close_order_failed = False
                logger.info("Close order placed: %s", pos.exit_order_id)
                if last_order.get("avg_fill_price") is not None:
                    pos.exit_fill_price = last_order["avg_fill_price"]
                else:
                    self._poll_exit_fill_price(pos)
        except Exception:
            logger.exception("Failed to place close order for %s", pos.option_symbol)
            if not pos.close_order_reconciled:
                pos.close_order_failed = True
            _notify(f"CLOSE FAILED {pos.option_symbol} x{pos.contracts} reason={reason} — close manually")

    def close_all(self, reason: str = "end_of_day"):
        to_close = []
        with self._lock:
            for pos in self._positions:
                if not pos.is_closed:
                    pos.is_closed = True
                    pos.exit_reason = reason
                    pos.exit_time = _now_et()
                    to_close.append(pos)
            self._reentry_watchers.clear()
        for pos in to_close:
            if pos.trade_type == "stock":
                self._close_stock_position(pos, reason)
            else:
                self._close_option_position(pos, reason)
            if self._close_callback:
                self._close_callback(pos)

        self._follow_pending_exits()
        stuck = []
        with self._lock:
            for pos in self._positions:
                if pos.is_closed and pos.close_order_failed:
                    stuck.append(pos)
        at_broker = {}
        if any(pos.close_order_reconciled for pos in stuck):
            try:
                at_broker = self._client.get_open_positions()
            except Exception:
                logger.warning("EOD sweep: could not check the closes taken for done", exc_info=True)
        for pos in stuck:
            if pos.close_order_reconciled and not self._reopen_close(pos, at_broker):
                continue
            if self.exit_needs_no_order(pos):
                continue
            logger.warning(
                "EOD sweep: force-closing stuck position %s %s (prior close order failed)",
                pos.ticker, pos.signal,
            )
            _notify(
                f"EOD force-close: {pos.ticker} {pos.signal} — prior close order had failed, placing market order now"
            )
            if pos.trade_type == "stock":
                self._close_stock_position(pos, "end_of_day")
            else:
                self._close_option_position(pos, "end_of_day")

    def has_unfinished_closes(self) -> bool:
        """Something is still open, still being sold or failed to sell: close_all() has work left."""
        with self._lock:
            return any(
                not pos.is_closed or pos.exit_fill_pending
                or (pos.close_order_failed and not pos.close_order_reconciled)
                for pos in self._positions
            )

    def _follow_pending_exits(self, ticker: Optional[str] = None):
        """Stock exits whose last order was left working at the broker: filled → the P&L gets the real price; ended
        short → a failed close, which the caller retries. A limit order is cancelled, it may never fill."""
        if self._mock_trade_execution or is_replay_mode():
            return
        with self._lock:
            pending = [p for p in self._positions if p.exit_fill_pending and ticker in (None, p.ticker)]
        for pos in pending:
            had_price = pos.exit_fill_price is not None
            try:
                outcome = self.settle_pending_exit(pos)
                if outcome is None and self._cancel_resting_exit(pos):
                    outcome = self.settle_pending_exit(pos)
                if outcome == EXIT_FILLED:
                    _notify(f"LATE FILL {pos.ticker} x{pos.shares} @ ${float(pos.exit_fill_price):.2f}")
                    if self._exit_retry_callback and not had_price:
                        self._exit_retry_callback(pos)
            except Exception:  # must not keep the other positions from closing
                logger.exception("Could not follow the working exit %s of %s", pos.exit_order_id, pos.ticker)

    def _cancel_resting_exit(self, pos: ActivePosition) -> bool:
        try:
            if is_market_order(self._client.order_status(pos.exit_order_id)):
                return False
            self._client.cancel_order(pos.exit_order_id)
        except Exception:
            logger.warning("Could not cancel the working exit %s of %s", pos.exit_order_id, pos.ticker, exc_info=True)
            return False
        time.sleep(1)
        return True

    def start_reconciliation_thread(self):
        """Start the background thread that reconciles stuck positions against the broker.

        Only meaningful in live (non-mock, non-replay) mode. Safe to call multiple times —
        a second call is a no-op if the thread is already running.
        """
        t = threading.Thread(
            target=self._reconciliation_loop,
            daemon=True,
            name="stuck-position-reconciler",
        )
        t.start()
        logger.info("Stuck-position reconciliation thread started (interval=2 min)")

    def stop(self):
        """Signal the reconciliation thread to exit on its next wakeup."""
        self._stop_event.set()

    def _reconciliation_loop(self):
        """Wake every 2 minutes and reconcile positions against the broker."""
        _INTERVAL_SECONDS = 120
        while not self._stop_event.wait(timeout=_INTERVAL_SECONDS):
            if is_replay_mode():
                continue
            try:
                self._sync_open_position_qtys()
            except Exception:
                logger.exception("Reconciliation qty-sync error")
            try:
                self._reconcile_stuck_positions()
            except Exception:
                logger.exception("Reconciliation loop error")

    def _sync_open_position_qtys(self):
        """Compare broker qty against engine's tracked qty for all open (not yet closed) positions.

        Detects partial manual closes that happened outside the engine and updates
        pos.contracts / pos.shares so the next exit sells the correct remaining quantity.
        Only reduces qty — never increases — since the engine can't gain contracts externally.

        When multiple engine positions share the same ticker (e.g. primary + DD add-on both
        short MU), Alpaca reports a single aggregated qty for the symbol. Positions are
        attributed using FIFO order (oldest entry first) so the correct exit price is
        matched to each position, mirroring how Alpaca applies fills at the broker level.

        Retries up to 3 times with exponential backoff (2s, 4s) before giving up, so
        transient broker API disconnects (e.g. TradeStation RemoteDisconnected) don't
        silently skip the sync on a cycle when a position may have been manually closed.
        """
        with self._lock:
            open_pos = [p for p in self._positions if not p.is_closed]
        if not open_pos:
            return

        _MAX_ATTEMPTS = 3
        _BACKOFF_BASE = 2  # seconds; delay = _BACKOFF_BASE ** (attempt - 1)
        open_positions = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                open_positions = self._client.get_open_positions()
                break
            except Exception:
                if attempt == _MAX_ATTEMPTS:
                    logger.warning(
                        "Could not fetch open positions for qty sync after %d attempts",
                        _MAX_ATTEMPTS,
                        exc_info=True,
                    )
                    return
                delay = _BACKOFF_BASE ** (attempt - 1)
                logger.warning(
                    "Could not fetch open positions for qty sync (attempt %d/%d) — retrying in %ds",
                    attempt,
                    _MAX_ATTEMPTS,
                    delay,
                    exc_info=True,
                )
                time.sleep(delay)

        groups: dict = {}
        for pos in open_pos:
            lookup_symbol = pos.option_symbol if pos.trade_type != "stock" else pos.ticker
            groups.setdefault(lookup_symbol, []).append(pos)

        for lookup_symbol, group in groups.items():
            sample_pos = group[0]
            broker_qty = held_qty(open_positions, sample_pos)
            if sample_pos.trade_type == "stock":
                total_engine_qty = sum(p.shares for p in group)
            else:
                total_engine_qty = sum(p.contracts for p in group)

            if broker_qty == 0:
                # Position is fully absent at the broker.  Two possibilities:
                #   (a) Manual close — detect and record it.
                #   (b) API lag on a very fresh entry (positions API can take a few
                #       minutes to reflect a fill).
                # Guard (b) by skipping when the oldest position in the group was
                # entered less than 10 minutes ago.
                oldest_entry = min(
                    (p.entry_time for p in group if p.entry_time is not None),
                    default=None,
                )
                if oldest_entry is not None:
                    age_seconds = (_now_et() - oldest_entry).total_seconds()
                    if age_seconds < 600:
                        continue

            if broker_qty >= total_engine_qty:
                continue

            total_manually_closed = total_engine_qty - broker_qty
            logger.warning(
                "QTY SYNC %s: total broker qty=%d < total engine qty=%d"
                " — FIFO attributing %d manually closed qty across %d position(s)",
                lookup_symbol, broker_qty, total_engine_qty, total_manually_closed, len(group),
            )

            close_side = (
                "buy" if (sample_pos.trade_type == "stock" and sample_pos.signal == "BEARISH")
                else "sell"
            )
            manual_orders = self._fetch_manual_close_fill_orders(group, close_side)
            order_pool = [
                {"remaining_qty": o.get("filled_qty", float("inf")), "price": _D(str(o["filled_avg_price"])),
             "order_id": o.get("order_id")}
                for o in manual_orders
            ]

            # Drain fills already consumed by prior QTY SYNC cycles for this symbol.
            # _fetch_manual_close_fill_orders always returns ALL fills oldest-first, so
            # without this drain each new cycle re-consumes the same oldest fill and
            # computes wrong P&L (and SMS) for the 2nd, 3rd, ... FIFO-attributed positions.
            with self._lock:
                already_attributed = sum(
                    (p.contracts if p.trade_type != "stock" else int(p.shares))
                    for p in self._qty_sync_closes
                    if (p.option_symbol if p.trade_type != "stock" else p.ticker) == lookup_symbol
                )
            if already_attributed > 0:
                self._consume_fill_orders(order_pool, already_attributed)

            sorted_positions = sorted(
                group,
                key=lambda p: p.entry_time or datetime.min.replace(tzinfo=ET),
            )

            remaining_to_close = total_manually_closed
            for pos in sorted_positions:
                if remaining_to_close <= 0:
                    break

                pos_qty = pos.shares if pos.trade_type == "stock" else pos.contracts
                close_qty = min(pos_qty, remaining_to_close)

                taken = {}
                fill_price = self._consume_fill_orders(order_pool, close_qty, taken)
                self._account(pos, close_qty, taken)

                # Scale slot_capital proportionally to the fraction of the current
                # position being closed. Without this, the partial-close record and
                # the still-open remainder both carry the full original slot_capital,
                # so _rebuild_window_returned double-counts (and inflates cap_pnl for)
                # the same slot across two separate close events.
                if pos.slot_capital is not None:
                    close_fraction = _D(close_qty) / _D(pos_qty)
                    partial_slot_capital = pos.slot_capital * close_fraction
                else:
                    partial_slot_capital = None

                # first, so that a checkpoint written below doesn't count the shares twice
                whole = copy.copy(pos)
                remaining_to_close -= close_qty
                new_pos_qty = pos_qty - close_qty
                with self._lock:
                    if pos.trade_type == "stock":
                        pos.shares = new_pos_qty
                    else:
                        pos.contracts = new_pos_qty
                    if pos.slot_capital is not None:
                        pos.slot_capital -= partial_slot_capital
                    if new_pos_qty == 0:
                        # Position fully consumed by QTY SYNC.  Remove it from
                        # _positions so subsequent bar updates cannot trigger a
                        # second exit signal on a 0-qty ghost, which would cause a
                        # double capital return and a spurious reconcile loop.
                        # The partial_closed copy in _qty_sync_closes carries the
                        # correct fill price and P&L for summary rendering.
                        try:
                            self._positions.remove(pos)
                        except ValueError:
                            pass

                if fill_price is not None:
                    partial_closed = copy.copy(whole)
                    if pos.trade_type == "stock":
                        partial_closed.shares = close_qty
                    else:
                        partial_closed.contracts = close_qty
                    partial_closed.slot_capital = partial_slot_capital
                    partial_closed.exit_fill_price = fill_price
                    partial_closed.is_closed = True
                    partial_closed.exit_reason = "manual_close"
                    partial_closed.exit_time = _now_et()
                    partial_closed.is_qty_sync_close = True
                    self._qty_sync_closes.append(copy.copy(partial_closed))
                    if self._close_callback:
                        self._close_callback(partial_closed)
                    _notify(
                        f"QTY SYNC {lookup_symbol}: recorded manual close"
                        f" of {close_qty} @ ${float(fill_price):.2f}"
                    )
                else:
                    logger.warning(
                        "QTY SYNC %s: fill price not found for manually closed %d"
                        " — P&L not recorded",
                        lookup_symbol, close_qty,
                    )
                    _notify(
                        f"QTY SYNC {lookup_symbol}: updated to broker qty"
                        f" (fill price unknown — P&L not recorded)"
                    )

    _MAX_RECONCILE_ATTEMPTS = 8

    def _reconcile_stuck_positions(self):
        """Check broker open positions and resolve any stuck (close_order_failed) positions.

        For each position marked close_order_failed, queries the broker to see whether
        the position is still open at the broker.

        - If the broker shows it still open: no action, wait for the next cycle.
        - If the broker shows it closed (manually closed) and the fill price is confirmed
          in broker order history: records the real exit price, clears close_order_failed,
          and fires exit_retry_callback to update daily P&L.
        - If the broker shows it closed but the fill is not yet in order history (API lag):
          sets close_order_reconciled=True to stop FILL_ESC from placing more orders, but
          keeps close_order_failed=True so the next 2-min cycle retries for the real price.
          Does NOT fire the callback — capital is not returned until the real fill is known.
        - After _MAX_RECONCILE_ATTEMPTS pending cycles without a fill price, gives up and
          logs a manual-intervention alert.
        """
        with self._lock:
            stuck = [
                p for p in self._positions
                if p.is_closed and p.close_order_failed
            ]
        if not stuck:
            return

        logger.info("Reconciling %d stuck position(s) against broker", len(stuck))
        try:
            open_positions = self._client.get_open_positions()
        except Exception:
            logger.warning("Could not fetch open positions for reconciliation", exc_info=True)
            return

        for pos in stuck:
            if held_qty(open_positions, pos) > 0:
                self._reopen_close(pos, open_positions)
                continue

            # Position is no longer open at the broker — manually closed.
            fill_price = self._fetch_manual_close_fill_price(pos)
            instrument = (
                f"{pos.ticker} x{pos.shares} shares"
                if pos.trade_type == "stock"
                else f"{pos.option_symbol} x{pos.contracts}"
            )
            if fill_price is not None:
                with self._lock:
                    pos.exit_fill_price = fill_price
                    pos.close_order_failed = False
                    pos.close_order_reconciled = True
                msg = (
                    f"RECONCILED {instrument}"
                    f" — manually closed at broker, exit price ${float(fill_price):.2f}"
                )
                logger.info(msg)
                _notify(msg)
                if self._exit_retry_callback:
                    self._exit_retry_callback(pos)
            else:
                # Broker confirms position is closed but fill has not yet appeared in order
                # history (TradeStation typically lags 1–4 min). Mark reconciled to stop
                # FILL_ESC from placing more close orders, but keep close_order_failed=True
                # so the next reconciliation cycle retries for the real fill price.
                with self._lock:
                    pos.close_order_reconciled = True
                    pos.reconcile_pending_count += 1
                    attempts = pos.reconcile_pending_count
                if attempts >= self._MAX_RECONCILE_ATTEMPTS:
                    with self._lock:
                        pos.close_order_failed = False
                    msg = (
                        f"RECONCILE ABANDONED {instrument}"
                        f" — fill price not found after {attempts} attempts,"
                        f" manual P&L entry required"
                    )
                    logger.warning(msg)
                    _notify(msg)
                else:
                    msg = (
                        f"RECONCILE PENDING {instrument}"
                        f" — confirmed closed at broker, waiting for fill price"
                        f" (attempt {attempts}/{self._MAX_RECONCILE_ATTEMPTS})"
                    )
                    logger.info(msg)
                    _notify(msg)

    def _fetch_option_mid(self, option_symbol: str) -> Optional[object]:
        try:
            q = self._client.get_option_quote_by_occ(option_symbol)
            return _D(str(q["mid"]))
        except Exception:
            return None

    def _entry_confirmed_filled_no_manual_close(self, pos: ActivePosition) -> bool:
        """Return True if we should proceed with closing despite the position not appearing
        in the broker's open-positions list.

        The broker positions API (TradeStation) can lag several minutes after a fill.
        We distinguish API lag from a genuine manual close by:
        1. Checking the entry order status — if it was canceled/rejected the position
           never opened, so we should skip the close.
        2. Scanning recent filled orders for a sell placed after our entry — if one
           exists, the user closed manually and we should skip.
        3. If the entry is confirmed filled and no sell order is found, it is safe to
           proceed: the positions API is just lagging.

        Returns False on any exception (safe default: skip the close order).
        """
        symbol = pos.option_symbol if pos.trade_type != "stock" else pos.ticker
        close_side = "buy" if (pos.trade_type == "stock" and pos.signal == "BEARISH") else "sell"
        try:
            status = self._client.order_status(pos.entry_order_id)
            order_status_val = status.get("status", "")
            if order_status_val in ("canceled", "cancelled", "rejected"):
                logger.warning(
                    "PRE-CLOSE SYNC %s: entry order %s was %s — position never opened, skipping close",
                    symbol, pos.entry_order_id, order_status_val,
                )
                return False
            if order_status_val != "filled":
                logger.warning(
                    "PRE-CLOSE SYNC %s: entry order %s status='%s' — cannot confirm position, skipping close",
                    symbol, pos.entry_order_id, order_status_val,
                )
                return False
            # Entry confirmed filled. Check if the user already closed it manually.
            filled_orders = self._client.get_filled_orders(symbol, limit=10)
            for order in filled_orders:
                if order["side"] != close_side:
                    continue
                if pos.exit_order_id and order.get("order_id") == pos.exit_order_id:
                    continue
                if pos.entry_time is not None and order.get("filled_at") is not None:
                    filled_at = order["filled_at"]
                    if hasattr(filled_at, "tzinfo") and filled_at.tzinfo is None:
                        filled_at = ET.localize(filled_at)
                    if filled_at <= pos.entry_time:
                        continue
                logger.info(
                    "PRE-CLOSE SYNC %s: entry %s filled but found manual sell order %s — treating as manually closed",
                    symbol, pos.entry_order_id, order.get("order_id"),
                )
                return False
            # Entry filled, no manual sell found — broker positions API is lagging.
            logger.warning(
                "PRE-CLOSE SYNC %s: entry order %s confirmed filled but position absent from"
                " broker positions API — likely API lag, proceeding with close (qty=%d)",
                symbol, pos.entry_order_id,
                pos.contracts if pos.trade_type != "stock" else pos.shares,
            )
            return True
        except Exception:
            logger.warning(
                "PRE-CLOSE SYNC %s: could not verify entry order %s — skipping close",
                symbol, pos.entry_order_id, exc_info=True,
            )
            return False

    def _fetch_manual_close_fill_orders(self, group: list, close_side: str) -> list:
        """Return all manual close fill orders for a group of positions sharing the same ticker.

        Fetches filled orders for the ticker, filters to the correct side, excludes all
        engine-placed exit orders, drops orders filled before the earliest entry in the group,
        and returns the list sorted oldest-first (matching Alpaca's FIFO close attribution).
        """
        if not group:
            return []
        sample_pos = group[0]
        symbol = sample_pos.option_symbol if sample_pos.trade_type != "stock" else sample_pos.ticker
        earliest_entry = min(
            (p.entry_time for p in group if p.entry_time is not None),
            default=None,
        )
        engine_exit_ids = {p.exit_order_id for p in group if p.exit_order_id}

        try:
            all_orders = self._client.get_filled_orders(symbol, limit=20)
        except Exception:
            logger.warning("Could not fetch order history for %s", symbol, exc_info=True)
            return []

        manual_orders = []
        for order in all_orders:
            if order["side"] != close_side:
                continue
            if order.get("order_id") in engine_exit_ids:
                continue
            filled_at = order.get("filled_at")
            if filled_at is not None and earliest_entry is not None:
                if hasattr(filled_at, "tzinfo") and filled_at.tzinfo is None:
                    filled_at = ET.localize(filled_at)
                if filled_at <= earliest_entry:
                    continue
            logger.info(
                "MANUAL CLOSE FILL %s: found filled %s order %s qty=%.0f @ %s (filled_at=%s)",
                symbol, close_side, order["order_id"],
                order.get("filled_qty", 0), order["filled_avg_price"], order.get("filled_at"),
            )
            manual_orders.append(order)

        manual_orders.sort(key=lambda o: o.get("filled_at") or datetime.min.replace(tzinfo=ET))
        return manual_orders

    def _consume_fill_orders(self, order_pool: list, qty_needed: int, taken: Optional[dict] = None) -> Optional[object]:
        """Consume fill orders from order_pool (oldest first) to cover qty_needed shares.

        Returns the weighted-average fill price if any orders were consumed, or None when
        the pool is empty. Modifies order_pool entries in-place by decrementing remaining_qty.
        taken, when given, receives what each order contributed (order ID -> quantity).
        """
        consumed_qty = 0.0
        total_cost = _D("0")

        for order in order_pool:
            if consumed_qty >= qty_needed:
                break
            remaining = order["remaining_qty"]
            if remaining <= 0:
                continue
            take = min(remaining, qty_needed - consumed_qty)
            total_cost += _D(str(take)) * order["price"]
            consumed_qty += take
            order["remaining_qty"] -= take
            if taken is not None:
                taken[order.get("order_id") or _UNKNOWN_ORDER] = take

        if consumed_qty == 0:
            return None

        return (total_cost / _D(str(consumed_qty))).quantize(_D("0.01"), rounding=ROUND_HALF_UP)

    def _fetch_manual_close_fill_price(self, pos: ActivePosition, taken: Optional[dict] = None,
                                       qty: Optional[int] = None) -> Optional[object]:
        """Return the fill price for a single manually closed position.

        Thin wrapper around _fetch_manual_close_fill_orders / _consume_fill_orders for
        call sites that deal with one position at a time (PRE-CLOSE SYNC, reconciliation).
        For multi-position FIFO attribution use _sync_open_position_qtys directly.
        qty: the part that was closed, all of it by default. taken: see _consume_fill_orders.
        """
        close_side = (
            "buy" if (pos.trade_type == "stock" and pos.signal == "BEARISH") else "sell"
        )
        orders = self._fetch_manual_close_fill_orders([pos], close_side)
        pool = [
            {"remaining_qty": o.get("filled_qty", float("inf")), "price": _D(str(o["filled_avg_price"])),
             "order_id": o.get("order_id")}
            for o in orders
        ]
        return self._consume_fill_orders(pool, _qty(pos) if qty is None else qty, taken)

    def settle_pending_exit(self, pos: ActivePosition):
        """An exit order left working at the broker (exit_fill_pending): once it has ended, the exit price over all
        the exit's fills (EXIT_FILLED) or, when it ended short of the shares, a failed close for the close retries
        (EXIT_UNFILLED); None while it still works or its status cannot be read."""
        try:
            status = self._client.order_status(pos.exit_order_id)
        except Exception:
            logger.warning("order_status failed for the working exit %s of %s", pos.exit_order_id, pos.ticker,
                           exc_info=True)
            return None
        remaining = pos.shares - pos.exit_partial_qty
        filled = int(float(status.get("filled_qty") or 0))
        price = status.get("filled_avg_price")
        if filled >= remaining and price:
            sold = pos.exit_partial_qty * (pos.exit_partial_price or _D("0")) + filled * _D(str(price))
            pos.exit_fill_price = sold / (pos.exit_partial_qty + filled)
            pos.exit_fill_pending = False
            logger.info("EXIT FILLED LATE %s: %d shares, exit price %s", pos.ticker, pos.shares, pos.exit_fill_price)
            return EXIT_FILLED
        if status.get("status", "") in ENDED_ORDER_STATUSES:
            pos.exit_fill_pending = False
            pos.close_order_failed = True
            sold, paid = pos.exit_partial_qty + filled, None
            if (pos.exit_partial_price or not pos.exit_partial_qty) and (price or not filled):
                paid = pos.exit_partial_qty * (pos.exit_partial_price or _D("0")) + filled * _D(str(price or 0))
            pos.ended_exit = (sold, paid / sold if sold and paid is not None else None)
            logger.error("EXIT ORDER ENDED %s: %s with %d of %d shares filled", pos.ticker, status.get("status"),
                         pos.exit_partial_qty + filled, pos.shares)
            return EXIT_UNFILLED
        return None

    def _poll_exit_fill_price(self, pos: ActivePosition, max_attempts: int = 3, interval: float = 5.0):
        """Poll order status after placing an exit order to set pos.exit_fill_price.

        Called synchronously before _close_callback fires so that sequential window
        capital recycling uses the real exit fill price rather than returning slot_capital
        with cap_pnl=0.  Limit orders that were confirmed filled by place_stock_order's
        _is_filled check typically succeed on attempt 1 (no extra delay).  Market
        orders may need 1-2 polls (filled_avg_price=None on the first response).
        """
        if not pos.exit_order_id:
            return
        for attempt in range(1, max_attempts + 1):
            try:
                status = self._client.order_status(pos.exit_order_id)
            except Exception:
                logger.warning(
                    "order_status call failed for %s (attempt %d)", pos.exit_order_id, attempt,
                )
                if attempt < max_attempts:
                    time.sleep(interval)
                continue

            order_status_val = status.get("status", "")
            fill_price_raw = status.get("filled_avg_price")

            if order_status_val in ("canceled", "cancelled", "rejected"):
                logger.warning(
                    "FILL_MISS exit order %s was %s with no fill — %s may still be "
                    "open at broker; manual intervention required",
                    pos.exit_order_id, order_status_val, pos.ticker,
                )
                return

            if fill_price_raw is None or fill_price_raw == 0:
                if attempt < max_attempts:
                    time.sleep(interval)
                continue

            try:
                pos.exit_fill_price = _D(str(fill_price_raw))
                logger.info(
                    "Exit fill confirmed: order=%s fill=%.4f (attempt %d)",
                    pos.exit_order_id, float(pos.exit_fill_price), attempt,
                )
                return
            except Exception:
                logger.warning(
                    "Invalid fill price %r for order %s — skipping poll",
                    fill_price_raw, pos.exit_order_id,
                )
                return

        logger.warning(
            "Exit fill price not confirmed after %d attempts for %s — "
            "capital returned at cost basis",
            max_attempts, pos.exit_order_id,
        )

    def _refresh_fill_prices(self, positions: list):
        for p in positions:
            if p.entry_fill_price is None and p.entry_order_id:
                try:
                    s = self._client.order_status(p.entry_order_id)
                    if s.get("filled_avg_price") is not None:
                        p.entry_fill_price = _D(str(s["filled_avg_price"]))
                except Exception:
                    pass
            if p.is_closed and p.exit_fill_price is None and p.exit_order_id:
                try:
                    s = self._client.order_status(p.exit_order_id)
                    filled_price = s.get("filled_avg_price")
                    order_status_val = s.get("status", "")
                    if (filled_price is not None
                            and filled_price != 0
                            and order_status_val not in ("canceled", "cancelled", "rejected")):
                        p.exit_fill_price = _D(str(filled_price))
                except Exception:
                    pass

    def print_status(self):
        now = datetime.now(ET)
        with self._lock:
            open_pos = [p for p in self._positions if not p.is_closed]
            closed_pos = [p for p in self._positions if p.is_closed] + self._qty_sync_closes

        has_sim = any(p.simulated_entry_mid is not None for p in self._positions)

        if not has_sim:
            self._refresh_fill_prices(open_pos + closed_pos)

        def _fmt(dt: Optional[datetime]) -> str:
            return dt.strftime("%H:%M") if dt else "—"

        def _pnl(entry, exit_, signal, pos) -> Optional[object]:
            if entry is None or exit_ is None:
                return None
            if pos.trade_type == "stock" and pos.signal == "BEARISH":
                raw = entry - exit_
            else:
                raw = exit_ - entry
            if pos.trade_type == "stock":
                return raw * _D(pos.shares)
            return raw * _D(_effective_contracts(pos)) * _D("100")

        def _pnl_str(pnl) -> str:
            if pnl is None:
                return ""
            sign = "+" if pnl >= 0 else ""
            return f"  {sign}${pnl:.2f}"

        bar = "━" * 82
        sep = "─" * 80
        lines = [
            "",
            bar,
            f"  POSITION STATUS  {now.strftime('%H:%M ET')}  |  "
            f"open={len(open_pos)}  closed={len(closed_pos)}",
            bar,
        ]

        if open_pos:
            lines.append("  OPEN POSITIONS")
            lines.append(f"  {sep}")
            for p in open_pos:
                if has_sim:
                    entry_price = p.simulated_entry_mid
                    current_mid = p.simulated_entry_mid
                else:
                    entry_price = p.entry_fill_price
                    if p.trade_type == "stock":
                        try:
                            raw_quote = self._client.get_stock_quote(
                                p.ticker,
                                **({"feed": self._alpaca_feed} if self._alpaca_feed is not None else {})
                            )
                            bid_f, ask_f = _stock_bid_ask(raw_quote)
                            current_mid = _D(str((bid_f + ask_f) / 2))
                        except Exception:
                            current_mid = None
                    else:
                        current_mid = self._fetch_option_mid(p.option_symbol)
                unrealized = _pnl(entry_price, current_mid, p.signal, p)
                entry_str = f"  entry=${entry_price:.2f}" if entry_price else ""
                unreal_str = (
                    f"  unreal={_pnl_str(unrealized).strip()}"
                    if unrealized is not None
                    else ""
                )
                if p.trade_type == "stock":
                    qty_str = f"x{float(p.shares):.2f}sh"
                    sym_str = f"{p.ticker} [stock]"
                else:
                    qty_str = f"x{p.contracts}"
                    sym_str = p.option_symbol
                lines.append(
                    f"  {p.ticker:<7} {p.signal:<9} {sym_str:<26} "
                    f"{qty_str}  in={_fmt(p.entry_time)}{entry_str}{unreal_str}"
                )
        else:
            lines.append("  No open positions")

        if closed_pos:
            lines.append("")
            lines.append("  CLOSED POSITIONS")
            lines.append(f"  {sep}")
            total_pnl = _D("0")
            for p in closed_pos:
                if has_sim:
                    entry_price = p.simulated_entry_mid
                    exit_price = p.simulated_exit_mid
                else:
                    entry_price = p.entry_fill_price
                    exit_price = p.exit_fill_price
                pnl = _pnl(entry_price, exit_price, p.signal, p)
                if pnl is not None:
                    total_pnl += pnl
                if p.trade_type == "stock":
                    qty_str = f"x{float(p.shares):.2f}sh"
                    sym_str = f"{p.ticker} [stock]"
                else:
                    qty_str = f"x{_effective_contracts(p)}"
                    sym_str = p.option_symbol
                lines.append(
                    f"  {p.ticker:<7} {p.signal:<9} {sym_str:<26} "
                    f"{qty_str}  {_fmt(p.entry_time)}→{_fmt(p.exit_time)}"
                    f"  {p.exit_reason}{_pnl_str(pnl)}"
                )
            any_pnl = any(
                _pnl(
                    p.simulated_entry_mid if has_sim else p.entry_fill_price,
                    p.simulated_exit_mid if has_sim else p.exit_fill_price,
                    p.signal,
                    p,
                )
                is not None
                for p in closed_pos
            )
            if any_pnl:
                sign = "+" if total_pnl >= 0 else ""
                lines.append(f"  {sep}")
                lines.append(f"  Running P&L: {sign}${total_pnl:.2f}")

        lines.append(f"{bar}\n")
        logger.info("\n".join(lines))

    def print_summary(self):
        has_sim = any(pos.simulated_entry_mid is not None for pos in self._positions)
        if not has_sim:
            self._refresh_fill_prices(self._positions)

        def _fmt_time(dt: Optional[datetime]) -> str:
            return dt.strftime("%H:%M") if dt else "—"

        def _position_pnl(pos, entry_price, exit_price):
            if entry_price is None or exit_price is None:
                return None
            if pos.trade_type == "stock" and pos.signal == "BEARISH":
                raw = entry_price - exit_price
            else:
                raw = exit_price - entry_price
            if pos.trade_type == "stock":
                return raw * _D(pos.shares)
            return raw * _D(_effective_contracts(pos)) * _D("100")

        def _position_cost(pos, entry_price):
            if entry_price is None:
                return None
            if pos.trade_type == "stock":
                return entry_price * _D(pos.shares)
            return entry_price * _D(_effective_contracts(pos)) * _D("100")

        def _print_totals(positions, get_entry, get_exit, emit, width):
            total_pnl = _D("0")
            total_cost = _D("0")
            total_cap_pnl = _D("0")
            has_any = False
            has_cap = False
            for pos in positions:
                entry = get_entry(pos)
                exit_ = get_exit(pos)
                pnl = _position_pnl(pos, entry, exit_)
                cost = _position_cost(pos, entry)
                if pnl is not None and cost is not None and cost > 0:
                    total_pnl += pnl
                    total_cost += cost
                    has_any = True
                    if pos.slot_capital is not None and entry is not None and entry > 0:
                        if pos.trade_type == "stock" and pos.signal == "BEARISH":
                            raw = entry - exit_
                        else:
                            raw = exit_ - entry
                        if pos.trade_type == "stock":
                            total_cap_pnl += pos.slot_capital / entry * raw
                        else:
                            total_cap_pnl += _D(_effective_contracts(pos)) * _D("100") * raw
                        has_cap = True
            if not has_any:
                return
            pct = float(total_pnl / total_cost * 100) if total_cost > 0 else 0.0
            sign = "+" if total_pnl >= 0 else ""
            pct_sign = "+" if pct >= 0 else ""
            summary = f"  Daily P&L: {sign}${total_pnl:.2f}  ({pct_sign}{pct:.2f}%  on  ${total_cost:.0f} deployed)"
            if has_cap and self._initial_capital:
                cap_pct = float(total_cap_pnl / _D(str(self._initial_capital)) * 100)
                cap_sign = "+" if total_cap_pnl >= 0 else "-"
                cap_pct_sign = "+" if cap_pct >= 0 else ""
                summary += (
                    f"  │  cap: {cap_sign}${abs(float(total_cap_pnl)):.2f}"
                    f" ({cap_pct_sign}{cap_pct:.2f}%) - with fractional shares"
                )
            emit(f"  {'─' * (width - 2)}")
            emit(summary)

        def _trade_label(pos) -> str:
            if pos.exit_reason == "manual_close":
                return "[Manual Close]"
            if pos.is_doubledown_addon:
                return "[Doubledown]"
            if pos.reentry_type is None:
                return f"[{pos.signal.capitalize()}]"
            if pos.reentry_type == "reversal":
                return "[Reversal Trade]"
            if pos.reentry_type == "bearish_reentry":
                return "[Bearish Cont.]"
            if pos.reentry_type == "bullish_reentry":
                return "[Bullish Cont.]"
            return f"[{pos.signal.capitalize()}]"

        lines = []

        def _emit(line=""):
            lines.append(line)

        if has_sim:
            width = 132
            _emit("=" * width)
            _emit("  DAILY TRADE SUMMARY  [SIMULATE MODE]")
            _emit("=" * width)
            _emit(
                f"  {'Ticker':<7} {'Signal':<16} {'Instrument':<26} {'Qty':>9}"
                f"  {'Entry':>5} {'Exit':>5}  {'EntryMid':>9} {'ExitMid':>9} {'P&L':>10}  {'%P&L':>7}  Exit Reason"
            )
            _emit(f"  {'─' * 130}")
            for pos in self._positions:
                entry_mid = pos.simulated_entry_mid
                exit_mid = pos.simulated_exit_mid
                pnl = _position_pnl(pos, entry_mid, exit_mid)
                if pnl is not None:
                    pnl_str = f"+${abs(pnl):.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
                    entry_str = f"${entry_mid:.2f}"
                    exit_str = f"${exit_mid:.2f}"
                    if pos.trade_type == "stock" and pos.signal == "BEARISH":
                        pnl_per_share = entry_mid - exit_mid
                    else:
                        pnl_per_share = exit_mid - entry_mid
                    if entry_mid and entry_mid > 0:
                        pnl_pct = float(pnl_per_share / entry_mid * 100)
                        pnl_pct_str = f"+{pnl_pct:.2f}%" if pnl_pct >= 0 else f"{pnl_pct:.2f}%"
                    else:
                        pnl_pct_str = "—"
                else:
                    pnl_str = entry_str = exit_str = pnl_pct_str = "—"
                if pos.trade_type == "stock":
                    sym_str = f"{pos.ticker} [stock]"
                    qty_str = f"{float(pos.shares):.2f}sh"
                else:
                    sym_str = pos.option_symbol
                    qty_str = str(_effective_contracts(pos))
                exit_display_time = (
                    pos.exit_time + timedelta(minutes=5)
                    if pos.exit_time is not None and pos.exit_reason != "end_of_day"
                    else pos.exit_time
                )
                _emit(
                    f"  {pos.ticker:<7} {_trade_label(pos):<16} {sym_str:<26} "
                    f"{qty_str:>9}"
                    f"  {_fmt_time(pos.entry_time):>5} {_fmt_time(exit_display_time):>5}"
                    f"  {entry_str:>9} {exit_str:>9} {pnl_str:>10}  {pnl_pct_str:>7}"
                    f"  {pos.exit_reason or 'open'}"
                )
            _print_totals(
                self._positions,
                lambda p: p.simulated_entry_mid,
                lambda p: p.simulated_exit_mid,
                _emit,
                width,
            )
            _emit("=" * width)
        else:
            width = 132
            _emit("=" * width)
            _emit("  DAILY TRADE SUMMARY")
            _emit("=" * width)
            _emit(
                f"  {'Ticker':<7} {'Signal':<16} {'Instrument':<26} {'Qty':>6}"
                f"  {'Entry':>5} {'Exit':>5}  {'EntryFill':>9} {'ExitFill':>8} {'P&L':>10}  {'%P&L':>7}  Exit Reason"
            )
            _emit(f"  {'─' * 130}")
            _min_dt = datetime.min.replace(tzinfo=None)
            _sort_key = lambda p: (
                (p.entry_time.replace(tzinfo=None) if p.entry_time else _min_dt),
                (p.exit_time.replace(tzinfo=None) if p.exit_time else _min_dt),
            )
            _all_positions = sorted(self._positions + self._qty_sync_closes, key=_sort_key)
            for pos in _all_positions:
                entry_fill = pos.entry_fill_price
                exit_fill = pos.exit_fill_price
                pnl = _position_pnl(pos, entry_fill, exit_fill)
                if pnl is not None:
                    pnl_str = f"+${abs(pnl):.2f}" if pnl >= 0 else f"-${abs(pnl):.2f}"
                    entry_str = f"${entry_fill:.2f}"
                    exit_str = f"${exit_fill:.2f}"
                    if pos.trade_type == "stock" and pos.signal == "BEARISH":
                        pnl_per_unit = entry_fill - exit_fill
                    else:
                        pnl_per_unit = exit_fill - entry_fill
                    if entry_fill and entry_fill > 0:
                        pnl_pct = float(pnl_per_unit / entry_fill * 100)
                        pnl_pct_str = f"+{pnl_pct:.2f}%" if pnl_pct >= 0 else f"{pnl_pct:.2f}%"
                    else:
                        pnl_pct_str = "—"
                else:
                    pnl_str = entry_str = exit_str = pnl_pct_str = "—"
                if pos.trade_type == "stock":
                    sym_str = f"{pos.ticker} [stock]"
                    qty_str = f"{pos.shares}sh"
                else:
                    sym_str = pos.option_symbol
                    qty_str = str(_effective_contracts(pos))
                _emit(
                    f"  {pos.ticker:<7} {_trade_label(pos):<16} {sym_str:<26} "
                    f"{qty_str:>6}"
                    f"  {_fmt_time(pos.entry_time):>5} {_fmt_time(pos.exit_time):>5}"
                    f"  {entry_str:>9} {exit_str:>8} {pnl_str:>10}  {pnl_pct_str:>7}"
                    f"  {pos.exit_reason or 'open'}"
                )
            _print_totals(
                _all_positions,
                lambda p: p.entry_fill_price,
                lambda p: p.exit_fill_price,
                _emit,
                width,
            )
            _emit("=" * width)

        for line in lines:
            _emit_raw(line)
