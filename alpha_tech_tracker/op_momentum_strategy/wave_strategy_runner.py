"""Trades the wave setup strategy (the monitor's signals) with stock orders: intraday, and with `overnight_holds`
the overnight setups too (bought with a few limit orders at the close decision, sold with limit orders from the open,
then a market order).

The strategy (`wave_strategy.strategy.WaveSetupStrategy`) decides; this runner turns its intents
into positions: a fixed per-trade size (balance / slots), skip when every slot is taken or the free balance is short,
orders through `order_executor.place_stock_order`, closes through `PositionMonitor._close_position` (no OR exit rules:
the strategy's exit intents drive every close). Mock execution fills at the strategy's own prices (signal bar close,
stop, target, close), so a mock day matches the monitor's alert CSV one to one. The strategy keeps its reference
prices in live mode too; broker fills are recorded on the positions only.

Run it with `op_momentum_trade_engine run|start --strategy wave-setups` (`cli/wave.py`).
"""

import csv
import json
import logging
import os
import threading
import time as time_module
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pandas as pd

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.earnings_calendar import load_releases
from alpha_tech_tracker.op_momentum_strategy.cli.daemon import _LOG_DIR
from alpha_tech_tracker.op_momentum_strategy.config import _notify
from alpha_tech_tracker.op_momentum_strategy.models import ActivePosition, _D
from alpha_tech_tracker.op_momentum_strategy.order_executor import place_stock_order
from alpha_tech_tracker.op_momentum_strategy.position_monitor import EXIT_FILLED, EXIT_UNFILLED, PositionMonitor
from alpha_tech_tracker.op_momentum_strategy.position_sizer import (
    InsufficientBuyingPowerError,
    InsufficientSlotBudgetError,
    PositionSizer,
)
from alpha_tech_tracker.op_momentum_strategy.short_setups import DEFAULT_SHORT_SETUPS
from alpha_tech_tracker.op_momentum_strategy.wave_strategy import drive_gate, qqq_sleeve
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.feed import BarFeed
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import (
    BAR_CLOSE,
    ENTER,
    EXIT,
    MOC,
    MOO,
    MOVE_STOP,
    STOP,
    SYSTEM,
    TARGET,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import (
    BAR_MINUTES,
    MARKET_OPEN,
    PRE_OPEN_ALERT,
    _now_et,
    is_trading_day,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.strategy import DEFAULT_CLOSE_DECISION_BAR, WaveSetupStrategy
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.qqq_sleeve import SLEEVE_SETUP, SLEEVE_TICKER, is_sleeve_key
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import InlineExecutor

logger = logging.getLogger(__name__)

DEFAULT_STATE = Path(_LOG_DIR) / "wave_strategy_engine_state.json"
DEFAULT_BALANCE = 20000
DEFAULT_SLOTS = 10
WINDOW_LABEL = "WAVE"
EXIT_REASONS = {STOP: "wave_stop", TARGET: "wave_target", BAR_CLOSE: "wave_giveback", MOC: "wave_close",
                MOO: "wave_open"}
DEFAULT_OVERNIGHT_LIMIT_ATTEMPTS = 2
# whole shares leave part of a slot idle on high-priced tickers: round to the nearest share up to this much over it
DEFAULT_MAX_OVERFILL = 0.15
CLOSE_LIMIT, OPEN_LIMIT = "close_limit", "open_limit"
END_OF_DAY = "end_of_day"
# price: the fill (the strategy's price in mock); signal_price: the strategy's price, which the monitor alerts
TRADE_COLUMNS = ["time", "ticker", "setup", "action", "price", "shares", "order", "pnl", "signal_price", "slots"]
MAX_CLOSE_RETRIES = 3
FAILED = "FAILED"
RETRY = "RETRY"
LATE_FILL = "LATE_FILL"  # the fill of an exit order that was still working when the close returned
# the last retry of failed closes runs before the close: a market order sent after it waits for the next open
FINAL_RETRY_LEAD = timedelta(minutes=3)


def trade_key(trade):
    return f"{trade.ticker}|{trade.setup}|{trade.entry_time.isoformat()}"


class _LatestBars:
    """The latest-bar lookup PositionMonitor expects from a signal engine, served from the strategy's bars."""

    def __init__(self, strategy):
        self._strategy = strategy

    def get_latest_bar(self, ticker):
        bars = self._strategy.bars.get(ticker)
        if bars is None or bars.empty:
            return None
        row = bars.iloc[-1]
        return pd.Series({"Open": row["open"], "High": row["high"], "Low": row["low"], "Close": row["close"]},
                         name=bars.index[-1])


def _positive(value):
    return isinstance(value, (int, float, str, Decimal)) and float(value) > 0


class WaveStrategyRunner:
    def __init__(self, setups_by_ticker, market_data_client, execution_client=None, mock=True,
                 balance=DEFAULT_BALANCE, slots=DEFAULT_SLOTS, state_file=DEFAULT_STATE, trades_dir=_LOG_DIR,
                 executor=None, notify=_notify, now=_now_et, releases_loader=load_releases, daily_closes_loader=None,
                 trend_daily_loader=None, evaluate_fn=None, close_decision_bar=DEFAULT_CLOSE_DECISION_BAR,
                 short_setups=DEFAULT_SHORT_SETUPS, short_gate="qqq-ma50", short_tickers=None, drive_trail=False,
                 drive_reentry=False, trend_filters=(), drive_short_reentry=True, overnight_holds=False,
                 overnight_limit_attempts=DEFAULT_OVERNIGHT_LIMIT_ATTEMPTS, overnight_short_gate=None,
                 max_overfill=DEFAULT_MAX_OVERFILL, drive_long_gate=drive_gate.OFF,
                 drive_long_gate_sessions=drive_gate.DEFAULT_GATE_SESSIONS,
                 drive_long_slots=drive_gate.DEFAULT_DRIVE_LONG_SLOTS, qqq_sleeve_mode=qqq_sleeve.OFF,
                 parallel_orders=False):
        if not mock and execution_client is None:
            raise ValueError("live execution needs an execution client")
        self.mock = mock
        self.client = execution_client
        self.balance = _D(str(balance))
        self.slots = int(slots)
        self.per_trade = self.balance / self.slots
        self.overnight_holds = overnight_holds
        self.overnight_limit_attempts = int(overnight_limit_attempts)
        self.max_overfill = _D(str(max_overfill or 0))
        self.drive_long_gate = drive_long_gate
        self.drive_long_gate_sessions = int(drive_long_gate_sessions)
        self.drive_long_slots = int(drive_long_slots)
        self.drive_gate = None
        self.slot_weights = {}
        self.qqq_sleeve = qqq_sleeve_mode
        self.sleeve_closes = []
        self.errors_alerted = set()
        # live: each ticker's entry / exit orders go out on its own order thread, so a slow fill on one ticker does
        # not hold up the others; an entry's slots and cost are reserved until its order returns
        self.parallel_orders = parallel_orders and not mock
        self.order_lanes = {}
        self.order_futures = []
        self.reserved = {}
        self.inline_orders = False
        setups_by_ticker, short_tickers = self._with_sleeve_ticker(setups_by_ticker, short_tickers, state_file)
        self.state_file = Path(state_file)
        self.trades_dir = Path(trades_dir)
        self.executor = executor or InlineExecutor()
        self.notify = notify
        self.now = now
        self.lock = threading.RLock()
        if daily_closes_loader is None or trend_daily_loader is None:
            from alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor import _load_daily_bars, _load_daily_closes
            daily_closes_loader = daily_closes_loader or _load_daily_closes
            trend_daily_loader = trend_daily_loader or _load_daily_bars
        self.strategy = WaveSetupStrategy(
            setups_by_ticker, sink=self._on_intent, executor=self.executor, lock=self.lock, persist=self._save_state,
            evaluate_fn=evaluate_fn, now=now, releases_loader=releases_loader, daily_closes_loader=daily_closes_loader,
            trend_daily_loader=trend_daily_loader, close_decision_bar=close_decision_bar, short_setups=short_setups,
            short_gate=short_gate, overnight_short_gate=overnight_short_gate, short_tickers=short_tickers,
            drive_trail=drive_trail, drive_reentry=drive_reentry,
            trend_filters=trend_filters, intraday_only=not overnight_holds,
            drive_short_reentry=drive_short_reentry)
        self.feed = BarFeed(market_data_client, on_bar=self._on_bar, on_backfill=self._merge_backfill,
                            alert=self._system_alert, now=now, lock=self.lock)
        self.positions = {}
        self.position_monitor = PositionMonitor(execution_client, _LatestBars(self.strategy),
                                                mock_trade_execution=mock, close_callback=self._on_partial_close,
                                                exit_retry_callback=self._on_partial_close)
        self.sizer = PositionSizer(execution_client)
        self.done = {"pre_open": False, "close": False, "final_retry": False}

    # --- lifecycle -------------------------------------------------------

    def prepare(self):
        now = self.now()
        tickers = self.strategy.tickers
        self.strategy.start_session(now.date(), self.feed.session_bars(tickers, now))
        self._load_state()
        self._decide_drive_gate()
        self._load_sleeve_closes()
        self._check_broker_flat("before the open")
        self.strategy.prepare()
        self.strategy.catch_up()
        if self.mock:
            self._sell_sleeve_at_open()
        self.feed.start_session(self.strategy.session, tickers, self.strategy.close_time, now)
        self._save_state()

    def tick(self):
        now = self.now()
        with self.lock:
            self.feed.flush_due(now)
            if self.feed.backfill is not None:
                self.feed.run_backfill(now)
            if not self.done["pre_open"] and now.time() >= PRE_OPEN_ALERT:
                self.done["pre_open"] = True
                self.strategy.on_pre_open()
            if not self.done["close"] and now.time() >= self.strategy.close_alert_at and (
                    now.time() >= self.strategy.close_alert_latest
                    or self.strategy.all_have_bar(self.strategy.close_decision_bar)):
                self.done["close"] = True
                self.strategy.on_close_decision()
                self._buy_sleeve()
                self._save_state()
            if not self.mock and now.time() >= MARKET_OPEN:
                self._sell_overnight_holds()
            if not self.done["final_retry"] and now.time() >= self._final_retry_at():
                self.done["final_retry"] = True
                self._retry_failed_closes(final=True)
        self.feed.watchdog(now)

    def finish(self, session_over=True):
        """End of session: anything still open is closed at its last close, except the overnight holds. A stop before
        the session ends (restart, SIGTERM, crash) only saves the state, so the next process picks the open positions
        up again."""
        with self.lock:
            self.inline_orders = True
        self.drain_orders()
        with self.lock:
            if not session_over:
                logger.warning("Stopped before the end of the session; %d open positions kept for the restart",
                               len(self.open_positions()))
                self._save_state()
                return
            self.strategy.close_leftovers()
            overnight = self._overnight_keys()
            for key, pos in list(self.positions.items()):
                if pos.is_closed or key in overnight or is_sleeve_key(key):
                    continue
                last = self.strategy.last_close(pos.ticker)
                price = last if last is not None else pos.entry_stock_price
                self._close(pos, END_OF_DAY, price, "SELL" if pos.signal == "BULLISH" else "COVER", MOC)
            self._settle_pending_exits()
            self._alert_unclosed()
            self._check_broker_flat("after the close")
            try:
                self._session_summary()
            finally:
                self._save_state()

    def run(self, poll_seconds=1.0):
        today = self.now().date()
        if not is_trading_day(today):
            logger.info("Market closed today (%s); nothing to trade", today)
            return
        self.prepare()
        self.feed.start_stream()
        mode = "mock" if self.mock else "live"
        self._system_alert(f"wave engine started for {today} ({mode}): {len(self.strategy.tickers)} tickers, "
                           f"${self.balance:,.0f} in {self.slots} slots of ${self.per_trade:,.0f}", logging.INFO)
        session_over = False
        try:
            while self.now().time() < self.strategy.session_end:
                try:
                    self.tick()
                except Exception:
                    self._unexpected_error("tick")
                time_module.sleep(poll_seconds)
            session_over = True
        finally:
            self.finish(session_over)
            self.feed.stop()
            self.executor.shutdown(wait=False)
            for lane in self.order_lanes.values():
                lane.shutdown(wait=False)

    # --- bars ------------------------------------------------------------

    def _on_bar(self, ticker, bar):
        try:
            self._handle_bar(ticker, bar)
        except Exception:
            self._unexpected_error(f"{ticker} bar")

    def _unexpected_error(self, where):
        """Live: an unexpected error is logged and alerted (once per place) and the session goes on, so the open
        positions are still managed and closed. Mock (replay, tests) raises it."""
        if self.mock:
            raise
        logger.exception("WAVE unexpected error in %s", where)
        if where not in self.errors_alerted:
            self.errors_alerted.add(where)
            self._system_alert(f"ENGINE ERROR in {where}, the session goes on; check the log")

    def _handle_bar(self, ticker, bar):
        if not self.strategy.add_bar(ticker, bar):
            return
        logger.info("5-min %-6s %s O=%.2f H=%.2f L=%.2f C=%.2f (%d min)", ticker, f"{bar['time']:%H:%M}",
                    bar["open"], bar["high"], bar["low"], bar["close"], bar.get("minutes", BAR_MINUTES))
        self.strategy.on_bar_exits(ticker, bar)
        self.strategy.on_bar_shorts(ticker, bar)
        if self.strategy.takes_entries(bar["time"]):
            self.strategy.submit_evaluations(ticker, bar["time"])
        if self.mock and ticker == SLEEVE_TICKER:
            self._sell_sleeve_at_open()
        self._settle_pending_exits(ticker)
        self._retry_failed_closes(ticker)
        self._save_state()

    def _merge_backfill(self, gap_start, fetched):
        if fetched is None:
            return
        bars = self.strategy.bars
        for ticker, frame in fetched.items():
            missing = frame[~frame.index.isin(bars[ticker].index)]
            if not missing.empty:
                bars[ticker] = pd.concat([bars[ticker], missing]).sort_index()
                self.strategy.rebuild_drive_trail(ticker)
                logger.info("%s: backfilled %d bars from %s", ticker, len(missing), f"{gap_start:%H:%M}")
        self._save_state()

    def wait_pending(self):
        self.strategy.wait_pending()

    # --- intents ---------------------------------------------------------

    def _on_intent(self, intent):
        if intent.kind == SYSTEM:
            self._system_alert(intent.message, intent.level)
        elif intent.kind == ENTER:
            self._enter(intent)
        elif intent.kind == EXIT:
            self._exit(intent)
        elif intent.kind == MOVE_STOP:
            pos = self.positions.get(trade_key(intent.trade))
            if pos is not None and not pos.is_closed:
                pos.hard_stop_price = _D(str(intent.price))
                logger.info("WAVE %s", intent.message)
        else:
            logger.info("WAVE %s", intent.message)

    def open_positions(self):
        return [pos for pos in self.positions.values() if not pos.is_closed]

    def _overnight_keys(self):
        return {trade_key(t) for t in self.strategy.trades if t.overnight}

    def _decide_drive_gate(self):
        """Today's drive long gate (once a session; a restart reuses the saved decision)."""
        if self.drive_long_gate == drive_gate.OFF:
            return
        if self.drive_gate is None or self.drive_gate.session != self.strategy.session.isoformat():
            picks = [t for t, specs in self.strategy.setups.items() if specs]
            self.drive_gate = drive_gate.decide(
                self.drive_long_gate, picks, self.strategy.session,
                lambda tickers, start, end: self.feed.history("warmup", tickers, start, end),
                self.drive_long_gate_sessions, self.drive_long_slots)
        self._system_alert(self.drive_gate.message, logging.INFO)

    def _slots_wanted(self, trade, overnight):
        if overnight or trade.signal != drive_gate.DRIVE_LONG_SIGNAL or not (self.drive_gate and self.drive_gate.on):
            return 1
        return self.drive_long_slots

    def _slots_in_use(self):
        return (sum(self.slot_weights.get(key, 1) for key, pos in self._plan_positions())
                + sum(slots for slots, _ in self.reserved.values()))

    def _plan_cost(self):
        """What the plan's open positions cost (the sleeve is outside the slots and the free-balance check)."""
        return (sum((pos.entry_stock_price * pos.shares for _, pos in self._plan_positions()), Decimal("0"))
                + sum((cost for _, cost in self.reserved.values()), Decimal("0")))

    def _plan_positions(self):
        """The plan's open positions. Mock: from the open, a hold carried from an earlier session counts as sold, as
        live sells every hold at 09:30 before any entry (the mock sale waits for the ticker's first bar's open)."""
        selling = set()
        if self.mock and self.now().time() >= MARKET_OPEN:
            overnight = self._overnight_keys()
            selling = {key for key, pos in self.positions.items()
                       if key in overnight and pos.entry_time.date() < self.strategy.session}
        return [(key, pos) for key, pos in self.positions.items()
                if not pos.is_closed and not is_sleeve_key(key) and key not in selling]

    def _overnight_order_options(self, market_fallback):
        return {"limit_attempts": self.overnight_limit_attempts, "market_fallback": market_fallback}

    def _enter(self, intent):
        trade = intent.trade
        overnight = trade.overnight or intent.order in (MOC, MOO)
        if overnight and not (self.overnight_holds and trade.overnight and intent.order == MOC):
            logger.info("WAVE not traded (overnight): %s", intent.message)
            return
        free_slots = self.slots - self._slots_in_use()
        if free_slots < 1:
            return self._skip(intent, f"all {self.slots} slots in use")
        free = self.balance - self._plan_cost()
        if free < self.per_trade:
            return self._skip(intent, f"free balance ${free:,.0f} < ${self.per_trade:,.0f}")
        # a sized-up drive long takes the free slots up to its size, as far as the free balance covers them
        slots = min(self._slots_wanted(trade, overnight), free_slots, int(free / self.per_trade))
        budget = self.per_trade * slots
        price = _D(str(intent.price))
        # over-filling only while the free balance covers it, so the open positions never cost more than it
        overfill = self.max_overfill if free >= budget * (1 + self.max_overfill) else None
        try:
            shares, _ = self.sizer.compute_stock(trade.ticker, price, window_budget=budget, mock=self.mock,
                                                 max_overfill=overfill)
        except InsufficientSlotBudgetError as error:
            return self._skip(intent, str(error))
        except InsufficientBuyingPowerError as error:
            return self._skip(intent, f"broker buying power: {error}")
        except Exception:
            logger.exception("WAVE sizing failed for %s", trade.ticker)
            self._system_alert(f"ENTRY FAILED {trade.ticker} | {trade.setup} | sizing error, not traded")
            return
        long = trade.side == 1
        action = "BUY_OPEN" if long else "SELL_SHORT"
        key = trade_key(trade)
        if self.mock:
            self._open(intent, key, long, f"mock-{key}", price, shares, slots, budget, overnight)
            return
        self.reserved[key] = (slots, price * shares)
        self._dispatch(trade.ticker, lambda: self._place_entry(intent, key, long, action, price, shares, slots,
                                                               budget, overnight))

    def _place_entry(self, intent, key, long, action, price, shares, slots, budget, overnight):
        """The entry order (an order thread when parallel); the position is added, and the reservation dropped, in
        one locked step, so the slots are never counted twice or not at all."""
        trade = intent.trade
        order = fill = unresolved = None
        try:
            options = self._overnight_order_options(market_fallback=False) if overnight else {}
            order = place_stock_order(self.client, trade.ticker, shares, action, signal_price=float(price), **options)
            filled = int(order.get("total_filled_qty", shares))
            if filled > 0:
                fill = self._fill_price(order) or price
        except Exception as exc:
            logger.exception("WAVE %s order failed for %s", action, trade.ticker)
            unresolved = getattr(exc, "client_order_id", None)
        with self.lock:
            self.reserved.pop(key, None)
            if unresolved or (order is not None and order.get("still_working")):
                self._system_alert(f"ENTRY UNCONFIRMED {trade.ticker} | {trade.setup} | {action} x{shares}: more may "
                                   f"fill than the engine tracks; check the broker")
            if order is None:
                self._system_alert(f"ENTRY FAILED {trade.ticker} | {trade.setup} | {action} x{shares}")
                return
            if fill is None:
                self._system_alert(f"ENTRY FAILED {trade.ticker} | {trade.setup} | {action}: nothing filled")
                return
            self._open(intent, key, long, order.get("order_id"), fill, filled, slots, budget, overnight)
            self._save_state()

    def _open(self, intent, key, long, order_id, fill, shares, slots, budget, overnight):
        trade = intent.trade
        pos = self._add_position(key, trade.ticker, long, order_id, fill, shares, trade.entry_time, budget,
                                 stop=trade.stop)
        self.slot_weights[key] = slots
        self._record(trade.ticker, trade.setup, intent.action, fill, pos.shares,
                     CLOSE_LIMIT if overnight else intent.order, signal_price=_D(str(intent.price)), slots=slots)
        self._notify(f"{'[SIMULATE] ' if self.mock else ''}{intent.action} {trade.ticker} x{pos.shares} "
                     f"@ {fill:.2f} | {trade.setup}" + (f" | {slots} slots" if slots > 1 else ""))

    # --- order threads -----------------------------------------------------

    def _dispatch(self, ticker, job):
        """Run an order job: on the ticker's order thread when parallel (one at a time per ticker, so an exit waits
        for its entry), else here."""
        if not self.parallel_orders or self.inline_orders:
            job()
            return
        lane = self.order_lanes.get(ticker)
        if lane is None:
            lane = self.order_lanes[ticker] = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"orders-{ticker}")
        self.order_futures = [f for f in self.order_futures if not f.done()]
        self.order_futures.append(lane.submit(self._run_order_job, ticker, job))

    def _run_order_job(self, ticker, job):
        try:
            job()
        except Exception:
            with self.lock:
                self._unexpected_error(f"{ticker} order")

    def drain_orders(self):
        """Wait for the order threads' jobs (call without the lock: the jobs take it)."""
        pending, self.order_futures = self.order_futures, []
        wait(pending)

    def _add_position(self, key, ticker, long, order_id, fill, shares, bar_time, capital, stop=None):
        pos = ActivePosition(
            ticker=ticker, signal="BULLISH" if long else "BEARISH", option_symbol="", entry_order_id=order_id,
            contracts=0, entry_stock_price=fill, or_high=fill, or_low=fill, or_range=_D("0"),
            hard_stop_price=_D(str(stop)) if stop is not None else _D("0"), fallback_price=_D("0"),
            trade_type="stock", shares=int(shares), entry_bar_time=bar_time, entry_time=self.now(),
            window_label=WINDOW_LABEL, slot_capital=capital,
            simulated_entry_mid=fill if self.mock else None, entry_fill_price=None if self.mock else fill)
        self.position_monitor.add_position(pos)
        self.positions[key] = pos
        return pos

    def _exit(self, intent):
        if self.parallel_orders and not self.inline_orders:
            if intent.order == MOO:  # live: the hold is sold from the open (tick)
                logger.info("WAVE %s", intent.message)
                return
            self._dispatch(intent.trade.ticker, lambda: self._exit_on_order_thread(intent))
            return
        pos = self._exit_position(intent)
        if pos is None:
            return
        if intent.order == MOO:
            # the 09:25 alert has no price: a live hold is sold from the open (tick), a mock one at the first bar's
            # open, which the strategy's next MOO intent carries
            if intent.price is None or not self.mock:
                logger.info("WAVE %s", intent.message)
                return
            self._close(pos, EXIT_REASONS[MOO], intent.price, intent.action, OPEN_LIMIT, setup=intent.trade.setup)
            return
        self._close(pos, EXIT_REASONS.get(intent.order, "wave_exit"), intent.price, intent.action, intent.order,
                    setup=intent.trade.setup)

    def _exit_position(self, intent):
        pos = self.positions.get(trade_key(intent.trade))
        if pos is None or pos.is_closed:
            logger.info("WAVE no open position for: %s", intent.message)
            return None
        return pos

    def _exit_on_order_thread(self, intent):
        """The exit's order without the lock (after the ticker's entry, on the same order thread); the position is
        marked closed first, so nothing else closes it meanwhile."""
        reason = EXIT_REASONS.get(intent.order, "wave_exit")
        with self.lock:
            pos = self._exit_position(intent)
            if pos is None:
                return
            pos.is_closed = True
        self._send_close(pos, reason, intent.price)
        with self.lock:
            self._record_close(pos, reason, intent.price, intent.action, intent.order, intent.trade.setup)
            self._save_state()

    def _sell_overnight_holds(self):
        """From the open: sell (cover) each hold bought on an earlier session, with the limit orders then a market
        order. The broker's share count wins over the position's (a split overnight changes it)."""
        overnight = self._overnight_keys()
        for key, pos in list(self.positions.items()):
            sleeve = is_sleeve_key(key)
            if pos.is_closed or (key not in overnight and not sleeve) or pos.entry_time.date() >= self.strategy.session:
                continue
            if not sleeve:
                self._sync_overnight_shares(pos)
            action = "SELL" if sleeve else "SOLD" if pos.signal == "BULLISH" else "COVERED"
            self._close(pos, EXIT_REASONS[MOO], None, action, OPEN_LIMIT, setup=key.split("|")[1],
                        order_options=self._overnight_order_options(market_fallback=True))
            if sleeve:
                self._notify_sleeve_sale(pos)

    # --- QQQ sleeve --------------------------------------------------------

    def _with_sleeve_ticker(self, setups_by_ticker, short_tickers, state_file):
        """With the sleeve on (or one still held) QQQ is streamed as a ticker without setups, never shorted; it
        cannot be a plan ticker too."""
        if self.qqq_sleeve == qqq_sleeve.OFF and not qqq_sleeve.sleeve_held(state_file):
            return setups_by_ticker, short_tickers
        shorts = list(short_tickers) if short_tickers is not None else list(setups_by_ticker)
        if setups_by_ticker.get(SLEEVE_TICKER) or SLEEVE_TICKER in shorts:
            raise ValueError(f"{SLEEVE_TICKER} is a plan ticker; the QQQ sleeve needs it to itself")
        return {**setups_by_ticker, SLEEVE_TICKER: []}, shorts

    def _sleeve_positions(self, carried=False):
        return [pos for key, pos in self.positions.items() if is_sleeve_key(key) and not pos.is_closed
                and (not carried or pos.entry_time.date() < self.strategy.session)]

    def _load_sleeve_closes(self):
        if self.qqq_sleeve == qqq_sleeve.OFF:
            return
        try:
            closes = self.strategy.daily_closes_loader([SLEEVE_TICKER], self.strategy.session)
        except Exception:
            logger.exception("QQQ sleeve daily closes failed")
            closes = {}
        self.sleeve_closes = list(closes.get(SLEEVE_TICKER, []))

    def _buy_sleeve(self):
        """At the close decision, after the overnight holds: with the filter on, QQQ with the cash free then."""
        if self.qqq_sleeve == qqq_sleeve.OFF or self._sleeve_positions():
            return
        if self.strategy.half_day:
            self._notify("qqq sleeve: not bought on an early-close day")
            return
        price = self.strategy.last_close(SLEEVE_TICKER)
        if price is None:
            self._system_alert(f"QQQ SLEEVE not bought: no {SLEEVE_TICKER} bar today")
            return
        last_bar = self.strategy.bars[SLEEVE_TICKER].index[-1]
        if last_bar.time() < self.strategy.close_decision_bar:
            self._system_alert(f"QQQ SLEEVE not bought: {SLEEVE_TICKER}'s last bar is {last_bar:%H:%M}, before the "
                               f"{self.strategy.close_decision_bar:%H:%M} decision bar")
            return
        on, why = qqq_sleeve.sleeve_rule(self.sleeve_closes, price)
        if not on:
            self._notify(f"qqq sleeve off: {why}")
            return
        free = self.balance - self._plan_cost()
        fill = _D(str(price))
        shares = int(free / fill)
        if shares < 1:
            self._notify(f"qqq sleeve: no free cash (${free:,.0f})")
            return
        bar_time = self.strategy.bars[SLEEVE_TICKER].index[-1]
        key = f"{SLEEVE_TICKER}|{SLEEVE_SETUP}|{bar_time.isoformat()}"
        order_id = f"mock-{key}"
        if not self.mock:
            try:
                order = place_stock_order(self.client, SLEEVE_TICKER, shares, "BUY_OPEN", signal_price=price,
                                          **self._overnight_order_options(market_fallback=False))
            except Exception:
                logger.exception("QQQ sleeve buy failed")
                self._system_alert(f"QQQ SLEEVE BUY FAILED x{shares}")
                return
            order_id = order.get("order_id")
            shares = int(order.get("total_filled_qty", shares))
            if shares <= 0:
                self._system_alert("QQQ SLEEVE BUY FAILED: nothing filled")
                return
            fill = self._fill_price(order) or fill
        pos = self._add_position(key, SLEEVE_TICKER, True, order_id, fill, shares, bar_time, free)
        self._record(SLEEVE_TICKER, SLEEVE_SETUP, "BUY", fill, pos.shares, CLOSE_LIMIT, signal_price=price)
        self._notify(f"{'[SIMULATE] ' if self.mock else ''}BUY {SLEEVE_TICKER} x{pos.shares} @ {fill:.2f} | "
                     f"{SLEEVE_SETUP}, ${free:,.0f} free | {why}")

    def _sell_sleeve_at_open(self):
        """Mock: a sleeve bought on an earlier session sells at QQQ's first bar's open."""
        carried = self._sleeve_positions(carried=True)
        bars = self.strategy.bars.get(SLEEVE_TICKER)
        if not carried or bars is None or bars.empty:
            return
        today = bars[bars.index.date == self.strategy.session]
        if today.empty:
            return
        price = float(today["open"].iloc[0])
        for pos in carried:
            self._close(pos, EXIT_REASONS[MOO], price, "SELL", OPEN_LIMIT, setup=SLEEVE_SETUP)
            self._notify_sleeve_sale(pos)

    def _notify_sleeve_sale(self, pos):
        if pos.close_order_failed:
            return
        price = pos.simulated_exit_mid if self.mock else pos.exit_fill_price
        pnl = self._pnl(pos, price)
        self._notify(f"{'[SIMULATE] ' if self.mock else ''}SELL {SLEEVE_TICKER} x{pos.shares}"
                     + (f" @ {float(price):.2f}" if price is not None else "") + f" | {SLEEVE_SETUP}"
                     + (f" | ${pnl:+,.2f}" if pnl is not None else ""))

    def _sync_overnight_shares(self, pos):
        try:
            held = self.client.get_open_positions()
        except Exception:
            logger.warning("WAVE could not read the broker's positions before selling %s", pos.ticker, exc_info=True)
            return
        if not isinstance(held, dict) or pos.ticker not in held:
            return
        qty = int(abs(float(held[pos.ticker].get("qty") or 0)))
        same_ticker = [p for p in self.open_positions() if p.ticker == pos.ticker]
        if qty and qty != pos.shares and len(same_ticker) == 1:
            self._system_alert(f"SHARES CHANGED overnight {pos.ticker}: {pos.shares} -> {qty} at the broker "
                               f"(split?); selling {qty}")
            pos.entry_stock_price = pos.entry_stock_price * pos.shares / qty
            pos.shares = qty

    def _close(self, pos, reason, price, action, order, setup=None, order_options=None):
        self._send_close(pos, reason, price, order_options)
        self._record_close(pos, reason, price, action, order, setup)

    def _send_close(self, pos, reason, price, order_options=None):
        override = _D(str(price)) if price is not None else None
        decided = self.now()  # the exit's order is looked for from here on after a restart
        try:
            self.position_monitor._close_position(pos, reason, exit_stock_price_override=override,
                                                  order_options=order_options)
        except Exception:
            logger.exception("WAVE close failed for %s", pos.ticker)
            pos.is_closed, pos.exit_reason, pos.close_order_failed = True, reason, True
        pos.exit_time = decided
        if self.mock and override is not None and not pos.close_order_failed:
            pos.simulated_exit_mid = override  # PositionMonitor rounds its simulated fill to the cent

    def _record_close(self, pos, reason, price, action, order, setup=None):
        if pos.close_order_failed:
            self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares} | {reason}: retried on the next bars, then "
                               f"at the end of the session")
            self._record(pos.ticker, setup or self._setup_of(pos), action, None, pos.shares, FAILED, signal_price=price)
            return
        override = _D(str(price)) if price is not None else None
        exit_price = pos.simulated_exit_mid if self.mock else (pos.exit_fill_price or override)
        self._record(pos.ticker, setup or self._setup_of(pos), action, exit_price, pos.shares, order,
                     pnl=self._pnl(pos, exit_price), signal_price=price)

    def _retry_failed_closes(self, ticker=None, final=False):
        """Close orders that failed: again on each of the ticker's next bars (MAX_CLOSE_RETRIES times), and with a
        market order at the end of the session whatever the count. Nothing is sent after the last retry or the
        close: the last bar completes at the close, and an order then would fill at the next open."""
        if (not final and self.done["final_retry"]) or self.now().time() >= self.strategy.close_time:
            return
        for key, pos in list(self.positions.items()):
            if not (pos.is_closed and pos.close_order_failed) or pos.close_order_reconciled:
                continue
            if ticker is not None and pos.ticker != ticker:
                continue
            if self.position_monitor.exit_needs_no_order(pos):  # the old process's order, looked up after a restart
                if not (pos.close_order_failed or pos.exit_fill_pending):
                    self._record_retried_close(key, pos)
                continue
            if not final and pos.close_retry_count >= MAX_CLOSE_RETRIES:
                if not pos.close_alert_sent:
                    pos.close_alert_sent = True
                    self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: {MAX_CLOSE_RETRIES} retries "
                                       f"failed, the end of the session tries a market order; close manually now")
                continue
            if self.now().time() >= self.strategy.close_time:  # the closes before this one can take minutes
                return
            pos.close_retry_count += 1
            try:
                self.position_monitor._close_stock_position(pos, END_OF_DAY if final else pos.exit_reason)
            except Exception:
                logger.exception("WAVE close retry failed for %s", pos.ticker)
                pos.close_order_failed = True
            if pos.close_order_failed or pos.exit_fill_pending:  # a working order is recorded when it fills
                continue
            self._record_retried_close(key, pos)

    def _record_retried_close(self, key, pos):
        exit_price = pos.simulated_exit_mid if self.mock else pos.exit_fill_price
        self._record(pos.ticker, key.split("|")[1], "SELL" if pos.signal == "BULLISH" else "COVER", exit_price,
                     pos.shares, RETRY, pnl=self._pnl(pos, exit_price))

    def _on_partial_close(self, part):
        """The position monitor split off shares that were sold already (before a restart, or by hand): a closed
        position of their own, so that their P&L counts. Its other closes are recorded where they are sent."""
        if not part.is_qty_sync_close:
            return
        with self.lock:
            key = next((k for k, p in self.positions.items() if p.entry_order_id == part.entry_order_id), None)
            if key is None:
                return
            number = sum(k.startswith(f"{key}|part") for k in self.positions) + 1
            self.positions[f"{key}|part{number}"] = part
            self._record_retried_close(key, part)

    def _settle_pending_exits(self, ticker=None):
        """Exit orders left working at the broker (a slow market order): once filled, the exit price over all the
        exit's fills is recorded (LATE_FILL row); one that ended short of the shares becomes a failed close."""
        if self.mock:
            return
        for key, pos in list(self.positions.items()):
            if not pos.exit_fill_pending or (ticker is not None and pos.ticker != ticker):
                continue
            outcome = self.position_monitor.settle_pending_exit(pos)
            if outcome == EXIT_FILLED:
                self._record(pos.ticker, key.split("|")[1], "SELL" if pos.signal == "BULLISH" else "COVER",
                             pos.exit_fill_price, pos.shares, LATE_FILL, pnl=self._pnl(pos, pos.exit_fill_price))
                self._notify(f"LATE FILL {pos.ticker} x{pos.shares} @ {pos.exit_fill_price:.2f} | "
                             f"{key.split('|')[1]}")
            elif outcome == EXIT_UNFILLED:
                self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: the working exit order "
                                   f"{pos.exit_order_id} ended unfilled; retrying the close")

    def _fill_price(self, order):
        """The average fill price over the escalation's orders, else the broker's for its last order (the placement
        response comes back before the fill)."""
        for value in (order.get("avg_fill_price"), order.get("filled_avg_price")):
            if _positive(value):
                return _D(str(value))
        value = self._order_status(order.get("order_id")).get("filled_avg_price")
        return _D(str(value)) if _positive(value) else None

    def _order_status(self, order_id):
        try:
            status = self.client.order_status(order_id)
        except Exception:
            logger.warning("WAVE could not read the fill price of order %s", order_id, exc_info=True)
            return {}
        return status if isinstance(status, dict) else {}

    def _final_retry_at(self):
        return (datetime.combine(self.now().date(), self.strategy.close_time) - FINAL_RETRY_LEAD).time()

    def _alert_unclosed(self):
        """After the close no order is sent (it would fill at the next open, unseen): each close still failed is
        alerted for a manual close instead."""
        for pos in self.positions.values():
            if pos.is_closed and pos.close_order_failed and not pos.close_order_reconciled:
                self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: still open at the broker after the "
                                   f"close; close it manually before the next open")
            elif pos.exit_fill_pending:
                self._system_alert(f"EXIT STILL WORKING {pos.ticker} x{pos.shares}: order {pos.exit_order_id} not "
                                   f"filled by the end of the session; check it at the broker")

    def _check_broker_flat(self, when):
        """Outside the session the broker should hold none of the engine's tickers beyond its open positions (the
        overnight holds) and the closes it knows failed; anything else (an order that filled unseen) is alerted for a
        manual close."""
        if self.mock:
            return
        try:
            held = self.client.get_open_positions()
        except Exception:
            logger.warning("WAVE could not read the broker's positions %s", when, exc_info=True)
            return
        if not isinstance(held, dict):
            return
        known = {}
        for pos in self.positions.values():
            if not pos.is_closed or (pos.close_order_failed and not pos.close_order_reconciled):
                known[pos.ticker] = known.get(pos.ticker, 0) + pos.shares * (1 if pos.signal == "BULLISH" else -1)
        extra = {}
        for ticker in self.strategy.tickers:
            qty = float(held.get(ticker, {}).get("qty") or 0) - known.get(ticker, 0)
            if qty:
                extra[ticker] = qty
        if extra:
            listed = ", ".join(f"{t} {q:+g}" for t, q in sorted(extra.items()))
            self._system_alert(f"BROKER NOT FLAT {when}: {listed} shares the engine does not hold; close manually")

    def _setup_of(self, pos):
        return next((key.split("|")[1] for key, p in self.positions.items() if p is pos), "")

    @staticmethod
    def _pnl(pos, exit_price):
        if exit_price is None:
            return None
        side = 1 if pos.signal == "BULLISH" else -1
        return (_D(str(exit_price)) - pos.entry_stock_price) * pos.shares * side

    def _skip(self, intent, why):
        logger.info("WAVE skipped (%s): %s", why, intent.message)

    # --- output ----------------------------------------------------------

    def _record(self, ticker, setup, action, price, shares, order, pnl=None, signal_price=None, slots=None):
        path = self.trades_dir / f"wave_strategy_engine_trades_{self.strategy.session}.csv"
        is_new = not path.exists()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", newline="") as handle:
            writer = csv.writer(handle)
            if is_new:
                writer.writerow(TRADE_COLUMNS)
            writer.writerow([self.now().isoformat(timespec="seconds"), ticker, setup, action,
                             "" if price is None else f"{float(price):.4f}", shares, order or "",
                             "" if pnl is None else f"{float(pnl):.2f}",
                             "" if signal_price is None else f"{float(signal_price):.4f}",
                             "" if slots is None else slots])

    def _session_summary(self):
        session = self.strategy.session
        closed = {key: p for key, p in self.positions.items() if p.is_closed and p.exit_time is not None
                  and p.exit_time.date() == session}
        if not closed:
            return
        plan = [p for key, p in closed.items() if not is_sleeve_key(key)]
        trades = sum(not p.is_qty_sync_close for p in plan)
        sleeve = [p for key, p in closed.items() if is_sleeve_key(key)]
        text = f"{session} wave engine: {trades} trades closed, ${self._total_pnl(plan):+,.2f}"
        if sleeve:
            text += f" | {SLEEVE_SETUP} ${self._total_pnl(sleeve):+,.2f}"
        self._notify(text)

    def _total_pnl(self, positions):
        return sum((self._pnl(p, p.simulated_exit_mid if self.mock else p.exit_fill_price) or Decimal("0")
                    for p in positions), Decimal("0"))

    def _system_alert(self, message, level=logging.WARNING):
        logger.log(level, "SYSTEM %s", message)
        self._notify(message)

    def _notify(self, message):
        try:
            self.notify(f"[wave engine] {message}")
        except Exception:
            logger.exception("Notification failed")

    # --- state -----------------------------------------------------------

    def _load_state(self):
        if not self.state_file.exists():
            return
        try:
            state = json.loads(self.state_file.read_text())
        except (OSError, ValueError):
            logger.warning("Unreadable state file %s; starting fresh", self.state_file)
            return
        positions = {key: ActivePosition.from_dict(d) for key, d in state.get("positions", {}).items()}
        if not self.strategy.restore(state):
            failed = state.get("failed_closes", {})
            held = {k for k in (self._overnight_keys() if self.overnight_holds else set()) | {
                k for k in positions if is_sleeve_key(k)} if k not in failed}
            left = [p for key, p in positions.items() if (not p.is_closed or key in failed) and key not in held]
            if left:
                self._system_alert("positions from an earlier session are still open in the state file, check the "
                                   "broker: " + ", ".join(f"{p.ticker} x{p.shares}" for p in left))
            self.positions = {key: p for key, p in positions.items() if key in held and not p.is_closed}
            self.slot_weights = {k: w for k, w in state.get("slot_weights", {}).items() if k in self.positions}
            for pos in self.positions.values():
                self.position_monitor.add_position(pos)
            return
        self.done.update(state.get("done", {}))
        if self.drive_long_gate != drive_gate.OFF:
            self.drive_gate = drive_gate.gate_from_state(state, self.strategy.session)
        self.slot_weights = dict(state.get("slot_weights", {}))
        for key, retries in state.get("failed_closes", {}).items():
            if key in positions:
                positions[key].close_order_failed, positions[key].close_retry_count = True, int(retries)
                positions[key].exit_unverified = not self.mock
        self.positions = positions
        for pos in positions.values():
            self.position_monitor.add_position(pos)

    def _save_state(self):
        with self.lock:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            state = self.strategy.state()
            state["done"] = self.done
            state["positions"] = {key: pos.to_dict() for key, pos in self.positions.items()}
            state["slot_weights"] = {k: w for k, w in self.slot_weights.items() if k in self.positions}
            if self.drive_gate is not None:
                state["drive_gate"] = self.drive_gate.to_dict()
            state["failed_closes"] = {key: pos.close_retry_count for key, pos in self.positions.items()
                                      if pos.is_closed and pos.close_order_failed}
            temp = self.state_file.with_name(f"{self.state_file.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            temp.write_text(json.dumps(state, indent=1, default=str))
            temp.replace(self.state_file)
