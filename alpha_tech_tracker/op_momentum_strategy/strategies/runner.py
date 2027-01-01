"""Runs a strategy: the session loop, bars, positions, orders, failed closes, state and restarts. What the strategy is
asked and told is in `base.py`. The wave engine is a subclass (`wave_strategy_runner.py`) that also keeps what only it needs.

Mock execution fills at the strategy's own prices. In live mode the broker's fills go on the positions, while the strategy
is told them in its reports."""

import csv
import json
import logging
import os
import threading
import time as time_module
from collections import Counter, deque
from contextlib import contextmanager
from dataclasses import asdict
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import groupby
from pathlib import Path

import pandas as pd

from alpha_tech_tracker.op_momentum_strategy.cli.daemon import _LOG_DIR
from alpha_tech_tracker.op_momentum_strategy.config import _notify
from alpha_tech_tracker.op_momentum_strategy.models import ActivePosition, _D
from alpha_tech_tracker.op_momentum_strategy.order_executor import place_stock_order
from alpha_tech_tracker.op_momentum_strategy.order_submit import ask_until_answered
from alpha_tech_tracker.op_momentum_strategy.position_monitor import EXIT_FILLED, EXIT_UNFILLED, PositionMonitor
from alpha_tech_tracker.op_momentum_strategy.strategies import exits
from alpha_tech_tracker.op_momentum_strategy.strategies.base import (
    ADD_FAILED,
    ADDED,
    ALREADY_SENT,
    CLOSE_FAILED,
    CLOSED,
    ENTRY_FAILED,
    FILLED,
    Report,
    SessionContext,
)
from alpha_tech_tracker.op_momentum_strategy.strategies.broker_side import StillUnknown, average_fill, what_became, within
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import BrokerChecks
from alpha_tech_tracker.op_momentum_strategy.strategies.slots import EvenSlots
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.feed import BarFeed
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import (
    ADD,
    BAR_CLOSE,
    ENTER,
    EXIT,
    MOC,
    MOO,
    MOVE_STOP,
    STOP,
    SYSTEM,
    TARGET,
    Intent,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import (
    AFTER_CLOSE_MINUTES,
    BAR_MINUTES,
    ET,
    MARKET_OPEN,
    REGULAR_CLOSE,
    _now_et,
    is_trading_day,
    session_close,
)


END_OF_DAY = "end_of_day"
AFTER_CLOSE = "after_close"  # why and how the rest of a position is sold after the close
# price: the fill (the strategy's price in mock); signal_price: the strategy's price, which the monitor alerts
TRADE_COLUMNS = ["time", "ticker", "setup", "action", "price", "shares", "order", "pnl", "signal_price", "slots"]
MAX_CLOSE_RETRIES = 3
FAILED = "FAILED"
RETRY = "RETRY"
LATE_FILL = "LATE_FILL"  # the fill of an exit order that was still working when the close returned
# the last retry of failed closes runs before the close: a market order sent after it waits for the next open
FINAL_RETRY_LEAD = timedelta(minutes=3)
LATE_CLOSE_SECONDS = 20  # between two tries at a position that is still open when it should not be
LEFT_OVER_SECONDS = 600  # for one left over the time doubles up to this
LEFT_OVER = "left_over"  # a position an earlier session couldn't close: sold from the open
BY_HAND = "by_hand"  # sold by the user
PART = "part"  # what an exit sold before its orders ended short of the shares
MANUAL_CLOSE = "manual_close"  # PositionMonitor's exit reason for it
LOOK_SECONDS = 120  # between two looks at the broker's positions
LOOK_AGAIN_SECONDS = 30  # before a difference is believed: the broker's list can lag behind its fills
EXIT_LOOKS = 4  # at the broker's shares before an exit order; without an answer it is sent all the same
UNREAD_LOOKS = 5  # looks without an answer before the user is told
PRICE_LOOKS = 4  # looks to wait for the price of a sale by hand
FRESH_FILL = timedelta(minutes=5)  # so long the broker's positions may lag behind a fill: a sale then has to be in its orders
LATEST_BAR_AGE = timedelta(minutes=5)  # after the end of the ticker's last bar; without a newer one it is not traded
ADD_MINUTES = 5  # an addition is given up after that
# limit orders only: one at the mid, then at the ask (bid) of the moment for as long as it is wanted
ADD_OPTIONS = {"limit_attempts": 1 + ADD_MINUTES * 60 // 10, "market_fallback": False}
AFTER_CLOSE_WAIT = timedelta(minutes=1)  # the broker reports the last fills and ends the day's orders


def trade_key(trade):
    """trade: a strategy's trade object, or an intent that carries its own facts."""
    return f"{trade.ticker}|{trade.setup}|{trade.entry_time.isoformat()}"


def _positions_open(state):
    failed = state.get("failed_closes", {})
    return {key: pos for key, pos in state.get("positions", {}).items()
            if not pos.get("is_closed") or pos.get("exit_fill_pending") or key in failed}


def open_in_state(state):
    """The tickers a state file has shares or orders in."""
    return sorted({ticker for ticker, _ in open_setups(state)})


def open_setups(state):
    """The same with the setup: {(ticker, setup)}."""
    return {tuple(key.split("|")[:2]) for key in (*_positions_open(state), *state.get("orders_out", {}))}


def money_in_state(state) -> float:
    """What its open positions cost, and at most the entries that were out."""
    orders = [out for key, out in state.get("orders_out", {}).items() if out.get("kind") != EXIT and key not in state.get("positions", {})]
    return (sum(float(p.get("shares") or 0) * float(p.get("entry_stock_price") or 0) for p in _positions_open(state).values())
            + sum(float(out.get("budget") or out.get("money") or 0) for out in orders))


class _LatestBars:
    """The latest-bar lookup PositionMonitor expects from a signal engine, served from the runner's bars."""

    def __init__(self, runner):
        self._runner = runner

    def get_latest_bar(self, ticker):
        bars = self._runner.bars.get(ticker)
        if bars is None or bars.empty:
            return None
        row = bars.iloc[-1]
        return pd.Series({"Open": row["open"], "High": row["high"], "Low": row["low"], "Close": row["close"]},
                         name=bars.index[-1])


def _side(pos):
    return 1 if pos.signal == "BULLISH" else -1


def _exit_action(pos):
    return "SELL" if pos.signal == "BULLISH" else "COVER"


def _positive(value):
    return isinstance(value, (int, float, str, Decimal)) and float(value) > 0


class StrategyRunner:
    """`strategy` implements `base.Strategy`; its `sink` is set to this runner's. Every slot has the same money
    (`capital` / `slots`), and a slot is taken from the entry order until the close is filled.

    exit_mode: how the strategy's closing orders (MOC) go out, see `exits.py`. Whatever is still open shortly before the
    close is sold with market orders, also when the strategy didn't ask for it, after the close with extended-hours orders
    where the broker takes them, and what is left even then at the next session's open.

    Live, the state file has every order's ID before the order goes out, so that a restart finds out what became of it; and
    the broker's positions are read every two minutes, for shares the user has sold by hand. pause_file: while it exists no
    entry is sent (its text is the reason). blocked: a reason to send none all day. max_shares: the most one order may have.
    account: the name of the account (None: not kept); a state file with another account's open positions stops the start."""

    label = "strategy engine"  # in notifications
    log_label = "ENGINE"  # in the log
    file_prefix = "strategy_engine"  # of the trades CSV
    window_label = "STRATEGY"
    exit_reasons = {STOP: "stop", TARGET: "target", BAR_CLOSE: "bar_close", MOC: "close", MOO: "open"}
    other_exit = "exit"
    guards_closes = True
    entry_options = {"mid_spread_limit": exits.MID_SPREAD_LIMIT}
    final_retry_lead = exits.LAST_LOOK_LEAD
    after_close = timedelta(minutes=AFTER_CLOSE_MINUTES)
    exit_mode = exits.ESCALATE
    account = None

    def __init__(self, strategy, market_data_client, execution_client=None, mock=True, capital=10_000, slots=1,
                 state_file=None, trades_dir=_LOG_DIR, notify=_notify, now=_now_et, parallel_orders=False,
                 close_lead_minutes=5, exit_mode=exits.ESCALATE, after_close_minutes=AFTER_CLOSE_MINUTES,
                 pause_file=None, max_shares=None, blocked=None, account=None):
        if state_file is None:
            raise ValueError("a strategy engine needs a state file of its own")
        if exit_mode not in exits.EXIT_MODES:
            raise ValueError(f"exit mode {exit_mode!r}: only {', '.join(exits.EXIT_MODES)} are built")
        self.exit_mode = exit_mode
        self.account = account
        self.after_close = timedelta(minutes=after_close_minutes)
        self._set_up(execution_client, mock, state_file, trades_dir, notify, now, parallel_orders)
        self.sizing = EvenSlots(capital, slots, max_shares)
        self.checks = BrokerChecks(None if mock else execution_client, pause_file, blocked)
        self.close_lead = timedelta(minutes=close_lead_minutes)
        self.context = None
        self._bars = {}
        self.strategy = strategy
        strategy.sink = self._on_intent
        self.universe = strategy.universe()
        self._connect(market_data_client, self.universe.history_days, self.universe.volume)

    def _set_up(self, execution_client, mock, state_file, trades_dir, notify, now, parallel_orders):
        """What doesn't need the strategy yet."""
        if not mock and execution_client is None:
            raise ValueError("live execution needs an execution client")
        self.log = logging.getLogger(type(self).__module__)
        self.mock = mock
        self.client = execution_client
        self.state_file = Path(state_file)
        self.trades_dir = Path(trades_dir)
        self.notify = notify
        self.now = now
        self.lock = threading.RLock()
        self.errors_alerted = set()
        self.alerted = set()
        self.next_settle = datetime.min.replace(tzinfo=ET)
        # live: each ticker's entry / exit orders go out on its own order thread, so a slow fill on one ticker does
        # not hold up the others; an entry's slots and cost are reserved until its order returns
        self.parallel_orders = parallel_orders and not mock
        self.order_lanes = {}
        self.order_futures = []
        self.reserved = {}
        self.inline_orders = False
        self.slot_weights = {}
        self.positions = {}
        self.reports = deque()
        self.in_strategy = 0
        self.acted = False  # the strategy gave an order since this was last cleared
        self.takes_entries = False  # from the catch-up to the end of the session
        self.entered = {}  # this session's entry keys, in order: each is sent once, also over a restart
        self.added = {}  # this session's additions, in order: key|name, each is sent once
        self.exit_wanted = set()  # keys of positions whose exit has been given: nothing is added to them any more
        self.closing = set()  # keys of positions whose close is out on an order thread
        self.orders_out = {}  # key -> the job whose orders are out: its facts and the orders' client IDs
        self.left_over = set()  # keys of positions from an earlier session; the strategy doesn't know them
        self.sold_apart = {}  # key -> shares sold by hand or by part-filled exits, already recorded
        self.last_fill = {}  # ticker -> when the engine last got shares in it
        self.short_of = {}  # ticker -> (shares the broker lacks, looks that said so)
        self.not_ours = None  # ticker -> shares at the broker the engine didn't buy; None: never read
        self.next_look = None
        self.unread_looks = 0
        self.late_closes = {}  # key -> when the next try may go out; None while one is out
        self.done = {"final_retry": False}

    def _connect(self, market_data_client, history_days=None, volume=False):
        """The feed and the position monitor, once the strategy exists."""
        options = {} if history_days is None else {"history_days": history_days}
        self.feed = BarFeed(market_data_client, on_bar=self._on_bar, on_backfill=self._merge_backfill,
                            alert=self._system_alert, now=self.now, lock=self.lock, volume=volume, **options)
        callbacks = ({"close_callback": self._sold_apart} if self.tracks_orders else
                     {"close_callback": self._on_partial_close, "exit_retry_callback": self._on_partial_close})
        self.position_monitor = PositionMonitor(self.client, _LatestBars(self), mock_trade_execution=self.mock, **callbacks)

    # --- the session's facts ------------------------------------------------

    @property
    def tracks_orders(self):
        return self.guards_closes and not self.mock

    @property
    def tickers(self):
        """Every ticker streamed, traded or only read."""
        return self.universe.traded + self.universe.read

    @property
    def order_tickers(self):
        """The tickers this engine sends orders for: at the broker it answers for these only."""
        return self.universe.traded

    @property
    def bars(self):
        return self._bars

    @property
    def session(self):
        return self.context.session

    @property
    def close_time(self):
        return self.context.close_time

    @property
    def session_end(self):
        return (datetime.combine(self.session, self.close_time) + self.after_close).time()

    def _closes_at(self, now):
        """The session's close, in the clock's time zone."""
        return now.replace(hour=self.close_time.hour, minute=self.close_time.minute, second=0, microsecond=0)

    def last_close(self, ticker):
        frame = self.bars.get(ticker)
        if frame is None or frame.empty or frame.index[-1].date() != self.session:
            return None
        return float(frame["close"].iloc[-1])

    # --- the strategy ---------------------------------------------------------

    def _start_session(self, now):
        """Loads the bars and hands the strategy its session. Today's bars are held back for _catch_up."""
        self._loaded = {t: self._in_session(frame) for t, frame in self.feed.session_bars(self.tickers, now).items()}
        self._bars = {t: frame[frame.index.date < now.date()] for t, frame in self._loaded.items()}
        close = session_close(now.date())
        self.context = SessionContext(
            session=now.date(), close_time=close, half_day=close < REGULAR_CLOSE,
            close_orders_at=(datetime.combine(now.date(), close) - self.close_lead).time(), bars=self._bars, now=self.now)
        self.strategy.start_session(self.context)  # an error here stops the start

    @staticmethod
    def _in_session(frame):
        """Without the bars after an early close."""
        if frame.empty:
            return frame
        ends = {day: session_close(day) for day in set(frame.index.date)}
        return frame[[stamp.time() < ends[stamp.date()] for stamp in frame.index]]

    def _catch_up(self):
        """After a start during the session: today's bars so far, in order. Those a restored strategy has seen are only
        put back; the others go to it as if they came in now, late (it sees that from the clock). Reports it had not
        heard before the restart come first."""
        with self.lock:
            self.takes_entries = True
            self._deliver_reports()
        bars = sorted((stamp, i, ticker) for i, ticker in enumerate(self.tickers)
                      for stamp in self._loaded[ticker].index if stamp.date() == self.session)
        for _, same_time in groupby(bars, key=lambda item: item[0]):
            new = []
            for stamp, _, ticker in same_time:  # all of them first: a bar that comes again finds the others there
                bar = self._bar_of(self._loaded[ticker], stamp)
                self._add_bar(ticker, bar)
                seen = self._seen.get(ticker)
                if seen is None or stamp > seen or (ticker, stamp) in self._late:
                    new.append((ticker, bar))
            for ticker, bar in new:
                self._strategy_bar(ticker, bar)

    @staticmethod
    def _bar_of(frame, stamp):
        row = frame.loc[stamp]
        return {"time": stamp, **{name: float(row[name]) for name in ("open", "high", "low", "close", "volume") if name in row}}

    def _strategy_bar(self, ticker, bar):
        self._call(self.strategy.on_bar, ticker, bar)
        self._seen[ticker] = max(bar["time"], self._seen.get(ticker, bar["time"]))
        self._late.discard((ticker, bar["time"]))

    def _on_time(self, now):
        self.acted = False
        self._call(self.strategy.on_time, now)
        if self.acted:
            self._save_state()

    def _finish_strategy(self):
        """After the last bar, before what is still open is closed."""

    def _stays_open(self, key, pos):
        """Whether a position is meant to be held overnight."""
        return False

    def _call(self, method, *args):
        """One call into the strategy at a time. Reports of what it does meanwhile wait until the call has returned, also
        when it raises."""
        with self.lock:
            self.in_strategy += 1
            try:
                method(*args)
            except Exception:
                self._unexpected_error(f"the strategy's {method.__name__}")
            finally:
                self.in_strategy -= 1
            self._deliver_reports()

    def _report(self, kind, key, pos=None, shares=0, price=None, unconfirmed=False, name=None):
        """key: of the position, or of an addition, whose own shares the strategy doesn't know as a position."""
        if key in self.left_over or (key.count("|") > 2 and name is None):
            return
        if name is not None:
            key = key.rsplit("|", 1)[0]
        ticker, setup = key.split("|")[:2]
        with self.lock:
            self.reports.append(Report(kind=kind, key=key, ticker=ticker, setup=setup, shares=int(shares),
                                       price=None if price is None else float(price), unconfirmed=unconfirmed, name=name))
            self._deliver_reports()

    def _deliver_reports(self):
        """A report leaves the queue, which is saved with the state, once the strategy has taken it."""
        if self.in_strategy or not self.reports:
            return
        while self.reports:
            self.in_strategy += 1
            try:
                self.strategy.on_report(self.reports[0])
            except Exception:
                self.reports.popleft()
                self._unexpected_error("the strategy's on_report")
            else:  # not when the engine is stopped in the middle: the report comes again after the restart
                self.reports.popleft()
            finally:
                self.in_strategy -= 1
        self._save_state()

    # --- lifecycle -------------------------------------------------------

    def prepare(self):
        now = self.now()
        self._seen, self._late = {}, set()  # the last bar the strategy had, and older ones it is still to get
        self._start_session(now)
        self._load_state()
        if self.tracks_orders:
            self.checks.read_flags(self.order_tickers)
            self._ask_for_lost_orders()
        self._after_load()
        self._check_broker_flat("before the open")
        self._catch_up()
        self.feed.start_session(self.session, self.tickers, self.close_time, now)
        self._save_state()

    def _after_load(self):
        pass

    def tick(self):
        now = self.now()
        with self.lock:
            try:
                self.feed.flush_due(now)
                if self.feed.backfill is not None:
                    self.feed.run_backfill(now)
                self._on_time(now)
            finally:  # an error in the feed must not keep the positions open
                if not self.done["final_retry"] and now.time() >= self._final_retry_at():
                    self.done["final_retry"] = True
                    if not self.guards_closes:
                        self._retry_failed_closes(final=True)
                if self.tracks_orders and self.done["final_retry"]:
                    self._guard_closes(self.now())
                if self.left_over and MARKET_OPEN <= now.time() < self._final_retry_at():
                    self._sell_left_over(self.now())
        if self.tracks_orders:
            self._look_at_broker()
        self.feed.watchdog(now)

    def finish(self, session_over=True):
        """End of session: anything still open is closed at its last close, unless it is meant to stay. A stop before
        the session ends (restart, SIGTERM, crash) only saves the state, so the next process picks the open positions
        up again."""
        with self.lock:
            self.inline_orders = True
            self.takes_entries = False
        self.drain_orders()
        with self.lock:
            if not session_over:
                self.log.warning("Stopped before the end of the session; %d open positions kept for the restart",
                               len(self.open_positions()))
                self._save_state()
                return
            self._finish_strategy()
            for key, pos in list(self.positions.items()):
                if pos.is_closed or self._stays_open(key, pos) or (self.guards_closes and not self.mock):
                    continue
                last = self.last_close(pos.ticker)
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
            self.log.info("Market closed today (%s); nothing to trade", today)
            return
        self.prepare()
        self.feed.start_stream()
        mode = "mock" if self.mock else "live"
        self._system_alert(f"{self.label} started for {today} ({mode}): {len(self.tickers)} tickers, "
                           f"{self._money_text()}", logging.INFO)
        session_over = False
        try:
            while self.now().time() < self.session_end:
                try:
                    self.tick()
                except Exception:
                    self._unexpected_error("tick")
                time_module.sleep(poll_seconds)
            session_over = True
        finally:
            self.finish(session_over)
            self.feed.stop()
            self._shut_down()
            for lane in self.order_lanes.values():
                lane.shutdown(wait=False)

    def _money_text(self):
        return f"${self.sizing.capital:,.0f} in {self.sizing.slots} slots of ${self.sizing.slot_money:,.0f}"

    def _shut_down(self):
        pass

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
        self.log.exception("%s unexpected error in %s", self.log_label, where)
        if where not in self.errors_alerted:
            self.errors_alerted.add(where)
            self._system_alert(f"ENGINE ERROR in {where}, the session goes on; check the log")

    def _handle_bar(self, ticker, bar):
        if not self._add_bar(ticker, bar):
            return
        self.log.info("5-min %-6s %s O=%.2f H=%.2f L=%.2f C=%.2f (%d min)", ticker, f"{bar['time']:%H:%M}",
                      bar["open"], bar["high"], bar["low"], bar["close"], bar.get("minutes", BAR_MINUTES))
        self._strategy_bar(ticker, bar)
        self._settle_pending_exits(ticker)
        self._retry_failed_closes(ticker)
        self._save_state()

    def _add_bar(self, ticker, bar):
        """Put a closed 5-min bar in its place; False when the ticker has a bar at that time or the session was over."""
        frame = self._bars[ticker]
        if bar["time"] in frame.index or bar["time"].time() >= self.close_time:
            return False
        late = not frame.empty and bar["time"] < frame.index[-1]
        columns = ["open", "high", "low", "close"] + (["volume"] if self.universe.volume else [])
        frame = pd.concat([frame, pd.DataFrame([[bar.get(name, float("nan")) for name in columns]], columns=columns,
                                               index=pd.DatetimeIndex([bar["time"]]))])
        self._bars[ticker] = frame.sort_index() if late else frame
        return True

    def _merge_backfill(self, gap_start, fetched):
        """Bars that came late go to the strategy one by one, in the order of their time over all tickers."""
        if fetched is None:
            return
        late, added = sorted((stamp, i, ticker) for i, ticker in enumerate(self.tickers) if ticker in fetched
                             for stamp in fetched[ticker].index if stamp not in self._bars[ticker].index), Counter()
        self._late.update((ticker, stamp) for stamp, _, ticker in late)
        self._save_state()
        for stamp, _, ticker in late:
            bar = self._bar_of(fetched[ticker], stamp)
            if self._add_bar(ticker, bar):
                added[ticker] += 1
                self._strategy_bar(ticker, bar)
        self._late.clear()
        for ticker, count in added.items():
            self.log.info("%s: backfilled %d bars from %s", ticker, count, f"{gap_start:%H:%M}")
        self._save_state()

    # --- intents ---------------------------------------------------------

    def _on_intent(self, intent):
        """What the strategy wants. An entry that is refused comes back at once as the reason, else None; what becomes of
        a sent order comes as a report."""
        self.acted = True
        if intent.kind == SYSTEM:
            self._system_alert(intent.message, intent.level)
        elif intent.kind == ENTER:
            return self._enter(intent)
        elif intent.kind == ADD:
            return self._add(intent)
        elif intent.kind == EXIT:
            self._exit(intent)
        elif intent.kind == MOVE_STOP:
            pos = self.positions.get(trade_key(intent.facts))
            if pos is not None and not pos.is_closed:
                pos.hard_stop_price = _D(str(intent.price))
                self.log.info("%s %s", self.log_label, intent.message)
        else:
            self.log.info("%s %s", self.log_label, intent.message)
        return None

    def open_positions(self):
        return [pos for pos in self.positions.values() if not pos.is_closed]

    def _plan_positions(self):
        """The positions that take slots: open, or their close isn't filled yet."""
        return [(key, pos) for key, pos in self.positions.items()
                if not pos.is_closed or key in self.closing or pos.exit_fill_pending
                or (pos.close_order_failed and not pos.close_order_reconciled)]

    def _slots_in_use(self):
        return (sum(self.slot_weights.get(key, 1) for key, pos in self._plan_positions())
                + sum(slots for slots, _ in self.reserved.values()))

    def _enter(self, intent):
        if intent.facts.ticker not in self.order_tickers:
            raise ValueError(f"{intent.facts.ticker} is not a ticker this strategy trades")
        if intent.facts.side not in (1, -1) or intent.facts.entry_time is None:
            raise ValueError(f"an entry needs a side (1 or -1) and an entry_time: {intent}")
        if not self.takes_entries or not MARKET_OPEN <= self.now().time() < self.close_time:
            return self._skip(intent, "the market is closed")
        key = trade_key(intent.facts)
        if key in self.entered:
            return self._skip(intent, ALREADY_SENT)
        if self._slots_in_use() >= self.sizing.slots:
            return self._skip(intent, f"all {self.sizing.slots} slots in use")
        why = self._refusal(intent.facts.ticker, intent.facts.side)
        if why is not None:
            self._system_alert(f"NOT TRADED {intent.facts.ticker} | {intent.facts.setup} | {why}")
            return self._skip(intent, why)
        shares = self.sizing.shares(intent.price)
        if shares < 1:
            why = f"one share costs more than a slot (${self.sizing.slot_money:,.0f})"
            self._system_alert(f"NOT TRADED {intent.facts.ticker} | {intent.facts.setup} | {why}")
            return self._skip(intent, why)
        if shares * float(intent.price) > self.sizing.slot_money * 1.001:
            why = f"{shares} shares at {float(intent.price):.2f} are more than a slot (${self.sizing.slot_money:,.0f})"
            self._system_alert(f"NOT TRADED {intent.facts.ticker} | {intent.facts.setup} | {why}")
            return self._skip(intent, why)
        self.entered[key] = True
        self._send_entry(intent, _D(str(intent.price)), shares, 1, _D(str(self.sizing.slot_money)))
        return None

    # --- more money into an open position -----------------------------------

    def _add(self, intent):
        """An ADD: limit orders for a few minutes, given up as soon as the position is to be closed. Live it holds up its
        ticker's order thread that long, so without parallel orders the whole engine."""
        key, now = trade_key(intent), self.now()
        add_key = f"{key}|{intent.name}"
        if not intent.name or not intent.money or intent.money <= 0:
            raise ValueError(f"an addition needs a name and money: {intent}")
        if add_key in self.added:
            return self._skip(intent, ALREADY_SENT)
        if not self.takes_entries or not MARKET_OPEN <= now.time() < min(self.close_time, self.context.close_orders_at):
            return self._skip(intent, "too late in the session")
        pos = self.positions.get(key)
        if pos is None or pos.is_closed or key in self.closing or key in self.exit_wanted or _side(pos) != intent.side:
            return self._skip(intent, "no such open position")
        shares = self.sizing.capped(int(intent.money / float(intent.price) + 1e-9))  # 3 x 33.1 at 33.1 is 3
        why = "less than one share" if shares < 1 else self._refusal(intent.ticker, intent.side)
        if why is not None:
            self._system_alert(f"NOT ADDED {intent.ticker} | {intent.setup} | {intent.name} | {why}")
            return self._skip(intent, why)
        self.added[add_key] = True
        price = _D(str(intent.price))
        if self.mock:
            self._grow(add_key, intent, price, shares)
            return None
        self.orders_out[add_key] = {
            "kind": ADD, "ids": [], "ticker": intent.ticker, "setup": intent.setup, "side": intent.side,
            "entry_time": intent.entry_time.isoformat(), "action": intent.action, "price": float(price),
            "money": float(intent.money), "name": intent.name}
        try:
            self._entry_going_out()
        except Exception:
            self.orders_out.pop(add_key, None)
            self._add_failed(add_key, intent, "the state could not be saved, not sent")
            self._unexpected_error("saving the state before an addition")
            return None
        until = now + timedelta(minutes=ADD_MINUTES)
        self._dispatch(intent.ticker, lambda: self._place_add(add_key, key, intent, price, shares, until))
        return None

    def _place_add(self, add_key, key, intent, price, shares, until):
        def unwanted():
            now = self.now()
            return (key in self.exit_wanted or now >= until or self.inline_orders
                    or now.time() >= self.context.close_orders_at)

        order = unresolved = None
        why = "nothing filled"
        try:
            money = float(within(3, self.client.get_accounts)["buying_power"])
            if unwanted():
                why = "no longer wanted"
            elif money < shares * float(price):
                why = f"${money:,.0f} buying power left"
            else:
                order = self._place_order(intent.ticker, shares, "BUY_OPEN" if intent.side == 1 else "SELL_SHORT", float(price),
                                          **ADD_OPTIONS, **self.entry_options, give_up=unwanted,
                                          note_id=lambda order_id: self._note_order(add_key, order_id))
        except Exception as exc:
            self.log.exception("%s addition failed for %s", self.log_label, intent.ticker)
            unresolved, why = getattr(exc, "client_order_id", None), f"{type(exc).__name__}"
        with self.lock:
            filled = int((order or {}).get("total_filled_qty") or 0)
            fill = self._fill_price(order) if filled else None
            if unresolved or (order or {}).get("still_working") or (filled and fill is None):
                self.orders_out[add_key]["lost"] = True  # all its orders are read again together, with their prices
                self.next_look = self.now() + timedelta(seconds=LOOK_AGAIN_SECONDS)
            else:
                self.orders_out.pop(add_key)
                if filled:
                    self._grow(add_key, intent, fill, filled, order.get("order_id"))
                else:
                    self._add_failed(add_key, intent, why)
            self._save_state()

    def _add_failed(self, add_key, intent, why):
        self._system_alert(f"NOT ADDED {intent.ticker} | {intent.setup} | {intent.name} | {why}")
        self._report(ADD_FAILED, add_key, name=intent.name)

    def _grow(self, add_key, intent, fill, shares, order_id=None):
        """The shares go into the position, at the average price of all of them; every exit then closes them too."""
        pos = self.positions.get(add_key.rsplit("|", 1)[0])
        self._record(intent.ticker, intent.setup, intent.action, fill, shares, f"add:{intent.name}",
                     signal_price=_D(str(intent.price)))
        self._notify(f"{'[SIMULATE] ' if self.mock else ''}ADDED {intent.action} {intent.ticker} x{shares} @ {fill:.2f} | "
                     f"{intent.setup} | {intent.name}")
        if pos is None or not self._unclosed(pos):
            self._sell_alone(add_key, intent, fill, shares, order_id)
        else:
            pos.entry_stock_price = (pos.entry_stock_price * pos.shares + fill * shares) / (pos.shares + shares)
            pos.shares += shares
            if self.mock:
                pos.simulated_entry_mid = pos.entry_stock_price
            else:
                pos.entry_fill_price = pos.entry_stock_price
            if pos.slot_capital is not None:
                pos.slot_capital += fill * shares
            self.last_fill[intent.ticker] = self.now()
        self._report(ADDED, add_key, shares=shares, price=fill, name=intent.name)

    def _sell_alone(self, add_key, intent, fill, shares, order_id):
        """An addition whose fills came to light only after its position was closed: closed on its own."""
        pos = self._add_position(add_key, intent.ticker, intent.side == 1, order_id, fill, shares, intent.entry_time, None)
        self.slot_weights[add_key] = 0
        if add_key not in self.left_over:  # else at the open
            self._system_alert(f"ADDED TOO LATE {intent.ticker} x{shares}: its position is closed, selling them")
            self._try_close(add_key, pos, self.other_exit, None)

    def _end_additions(self, key):
        """Before a position is closed: an addition the broker gave no answer for is cancelled and counted first."""
        if any(k.rsplit("|", 1)[0] == key and out["kind"] == ADD and out.get("lost") for k, out in self.orders_out.items()):
            self._ask_for_lost_orders(key)

    def _refusal(self, ticker, side):
        """Why no money may go into this stock now, whatever the strategy; None when it may."""
        if any(key.split("|")[0] == ticker and (key not in self.positions or self._unclosed(self.positions[key])
                                                or self.positions[key].exit_fill_pending) for key in self.left_over):
            return "a position of an earlier session is still open"
        if self.tracks_orders:
            if self.not_ours is None:
                return "the broker's positions could not be read"
            if self.not_ours.get(ticker):
                return f"the broker holds {self.not_ours[ticker]:+g} shares the engine didn't buy"
            frame = self.bars.get(ticker)
            if frame is None or frame.empty or self.now() > frame.index[-1] + timedelta(
                    minutes=BAR_MINUTES) + LATEST_BAR_AGE:
                return "no fresh bar (halted?)"
        return self.checks.refusal(ticker, side)

    def _send_entry(self, intent, price, shares, slots, budget, order_options=None, order_name=None):
        """order_name: the trades CSV's `order` when it isn't the intent's."""
        trade = intent.facts
        long = trade.side == 1
        action = "BUY_OPEN" if long else "SELL_SHORT"
        key = trade_key(trade)
        order_name = order_name or intent.order
        if self.mock:
            self._open(intent, key, long, f"mock-{key}", price, shares, slots, budget, order_name)
            return
        self.reserved[key] = (slots, price * shares)
        if self.tracks_orders:
            self.orders_out[key] = {
                "kind": ENTER, "ids": [], "ticker": trade.ticker, "setup": trade.setup, "side": trade.side, "stop": trade.stop,
                "entry_time": trade.entry_time.isoformat(), "action": intent.action, "price": float(price), "slots": slots,
                "budget": str(budget), "order": order_name}
        try:
            self._entry_going_out()
        except Exception:
            self.reserved.pop(key)
            self.orders_out.pop(key, None)
            self._system_alert(f"ENTRY FAILED {trade.ticker} | {trade.setup} | the state could not be saved, not sent")
            self._unexpected_error("saving the state before an entry")
            self._report(ENTRY_FAILED, key)
            return
        self._dispatch(trade.ticker, lambda: self._place_entry(intent, key, long, action, price, shares, slots,
                                                               budget, {**self.entry_options, **(order_options or {})},
                                                               order_name))

    def _entry_going_out(self):
        """Saved before the order is sent, so a crash while it is out is known after the restart."""
        self._save_state()

    def _place_order(self, ticker, shares, action, price, **options):
        return place_stock_order(self.client, ticker, shares, action, signal_price=price, **options)

    def _place_entry(self, intent, key, long, action, price, shares, slots, budget, order_options, order_name):
        """The entry order (an order thread when parallel); the position is added, and the reservation dropped, in
        one locked step, so the slots are never counted twice or not at all."""
        trade = intent.facts
        order = fill = unresolved = None
        try:
            if key in self.orders_out:
                order_options = {**order_options, "note_id": lambda order_id: self._note_order(key, order_id)}
            order = self._place_order(trade.ticker, shares, action, float(price), **order_options)
            filled = int(order.get("total_filled_qty", shares))
            if filled > 0:
                fill = self._fill_price(order) or price
        except Exception as exc:
            self.log.exception("%s %s order failed for %s", self.log_label, action, trade.ticker)
            unresolved = getattr(exc, "client_order_id", None)
        with self.lock:
            unconfirmed = bool(unresolved or (order is not None and order.get("still_working")))
            if unconfirmed and key in self.orders_out:  # the slot stays taken until the broker has said what became of it
                self.orders_out[key]["lost"] = True
                self.next_look = self.now() + timedelta(seconds=LOOK_AGAIN_SECONDS)
                self._system_alert(f"ENTRY UNCONFIRMED {trade.ticker} | {trade.setup} | {action} x{shares}: asking the "
                                   f"broker what became of it")
                self._save_state()
                return
            self.reserved.pop(key, None)
            self.orders_out.pop(key, None)
            if unconfirmed:
                self._system_alert(f"ENTRY UNCONFIRMED {trade.ticker} | {trade.setup} | {action} x{shares}: more may "
                                   f"fill than the engine tracks; check the broker")
            if order is None:
                self._system_alert(f"ENTRY FAILED {trade.ticker} | {trade.setup} | {action} x{shares}")
                self._report(ENTRY_FAILED, key, unconfirmed=unconfirmed)
                return
            if fill is None:
                self._system_alert(f"ENTRY FAILED {trade.ticker} | {trade.setup} | {action}: nothing filled")
                self._report(ENTRY_FAILED, key, unconfirmed=unconfirmed)
                return
            self._open(intent, key, long, order.get("order_id"), fill, filled, slots, budget, order_name,
                       unconfirmed)
            self._save_state()

    def _open(self, intent, key, long, order_id, fill, shares, slots, budget, order_name, unconfirmed=False):
        trade = intent.facts
        pos = self._add_position(key, trade.ticker, long, order_id, fill, shares, trade.entry_time, budget,
                                 stop=trade.stop)
        self.slot_weights[key] = slots
        self._record(trade.ticker, trade.setup, intent.action, fill, pos.shares,
                     order_name, signal_price=_D(str(intent.price)), slots=slots)
        self._notify(f"{'[SIMULATE] ' if self.mock else ''}{intent.action} {trade.ticker} x{pos.shares} "
                     f"@ {fill:.2f} | {trade.setup}" + (f" | {slots} slots" if slots > 1 else ""))
        self._report(FILLED, key, shares=pos.shares, price=fill, unconfirmed=unconfirmed)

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
            window_label=self.window_label, slot_capital=capital,
            simulated_entry_mid=fill if self.mock else None, entry_fill_price=None if self.mock else fill)
        self.position_monitor.add_position(pos)
        self.positions[key] = pos
        self.last_fill[ticker] = pos.entry_time
        return pos

    def _exit(self, intent):
        key = trade_key(intent.facts)
        self.exit_wanted.add(key)
        if self.parallel_orders and not self.inline_orders:
            self._dispatch(intent.facts.ticker, lambda: self._exit_on_order_thread(intent))
            return
        self._end_additions(key)
        pos = self._exit_position(intent)
        if pos is None:
            return
        self._close(pos, self.exit_reasons.get(intent.order, self.other_exit), intent.price, intent.action, intent.order,
                    setup=intent.facts.setup, order_options=self._exit_options(intent.order))

    def _exit_options(self, order):
        """How the exit goes out, decided when its order thread gets to it."""
        if order == MOC and self.exit_mode == exits.TIMED and not self.mock:
            now = self.now()
            return exits.timed_exit(now, self._closes_at(now))
        return None

    def _exit_position(self, intent):
        pos = self.positions.get(trade_key(intent.facts))
        if self.tracks_orders and self.now().time() >= self.close_time:  # it would wait for the next open
            self.log.info("%s after the close, left to _guard_closes: %s", self.log_label, intent.message)
            return None
        if self.tracks_orders and pos is not None and self._unclosed(pos) and trade_key(intent.facts) not in self.closing:
            return pos  # also when a close failed: the strategy asks for it again after a restart
        if pos is None or pos.is_closed:
            self.log.info("%s no open position for: %s", self.log_label, intent.message)
            return None
        return pos

    def _exit_on_order_thread(self, intent):
        """The exit's order without the lock (after the ticker's entry, on the same order thread); the position is
        marked closed first, so nothing else closes it meanwhile."""
        reason = self.exit_reasons.get(intent.order, self.other_exit)
        self._end_additions(trade_key(intent.facts))
        with self.lock:
            pos = self._exit_position(intent)
            if pos is None:
                return
            pos.is_closed, pos.close_order_failed = True, False
            self.closing.add(trade_key(intent.facts))
        self._send_close(pos, reason, intent.price, self._exit_options(intent.order))
        with self.lock:
            self.closing.discard(trade_key(intent.facts))
            self._record_close(pos, reason, intent.price, intent.action, intent.order, intent.facts.setup)
            self._save_state()

    def _close(self, pos, reason, price, action, order, setup=None, order_options=None):
        self._send_close(pos, reason, price, order_options)
        self._record_close(pos, reason, price, action, order, setup)

    def _send_close(self, pos, reason, price, order_options=None):
        override = _D(str(price)) if price is not None else None
        decided = self.now()  # the exit's order is looked for from here on after a restart
        try:
            with self._noted_exit(pos) as noted:
                self.position_monitor._close_position(pos, reason, exit_stock_price_override=override,
                                                      order_options={**(order_options or {}), **noted} or None)
        except Exception:
            self.log.exception("%s close failed for %s", self.log_label, pos.ticker)
            pos.is_closed, pos.exit_reason, pos.close_order_failed = True, reason, True
        pos.exit_time = self.now() if self.tracks_orders else decided
        if self.mock and override is not None and not pos.close_order_failed:
            pos.simulated_exit_mid = override  # PositionMonitor rounds its simulated fill to the cent

    def _record_close(self, pos, reason, price, action, order, setup=None):
        if self.tracks_orders:
            pos.exit_time = self.now()
        order_from_monitor = order != BY_HAND  # else _sold_by_hand has the right price already
        if self.tracks_orders and pos.exit_reason == MANUAL_CLOSE:
            order = BY_HAND
            price = None  # not the price it was sold at
            if pos.close_order_reconciled:  # sold, but the broker's list has no price for it yet
                self._system_alert(f"CLOSED BY HAND {pos.ticker} x{pos.shares}: price unknown, enter the P&L by hand")
                pos.close_order_failed = False
            elif not pos.close_order_failed and order_from_monitor:
                pos.exit_fill_price = self._hand_price(self._key_of(pos), pos, pos.shares, pos.exit_fill_price)
        if pos.close_order_failed:
            self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares} | {reason}: retried on the next bars, then "
                               f"at the end of the session")
            self._record(pos.ticker, setup or self._setup_of(pos), action, None, pos.shares, FAILED, signal_price=price)
            self._report(CLOSE_FAILED, self._key_of(pos), shares=pos.shares)
            return
        if self.tracks_orders and pos.exit_fill_pending:
            return  # its row comes with its price, from _settle_pending_exits
        override = _D(str(price)) if price is not None else None
        exit_price = pos.simulated_exit_mid if self.mock else (pos.exit_fill_price or override)
        self._record(pos.ticker, setup or self._setup_of(pos), action, exit_price, pos.shares, order,
                     pnl=self._pnl(pos, exit_price), signal_price=price)
        self._report_closed(self._key_of(pos), pos, exit_price)

    def _report_closed(self, key, pos, price):
        """Not while the exit order still works at the broker: _settle_pending_exits reports what became of it."""
        if not pos.exit_fill_pending:
            self._report(CLOSED, key, shares=pos.shares, price=price)

    def _retry_failed_closes(self, ticker=None, final=False):
        """Close orders that failed: again on each of the ticker's next bars (MAX_CLOSE_RETRIES times), and with a
        market order at the end of the session whatever the count. Nothing is sent after the last retry or the
        close: the last bar completes at the close, and an order then would fill at the next open."""
        if (not final and self.done["final_retry"]) or self.now().time() >= self.close_time:
            return
        for key, pos in list(self.positions.items()):
            if not (pos.is_closed and pos.close_order_failed) or pos.close_order_reconciled:
                continue
            if key in self.left_over or (ticker is not None and pos.ticker != ticker):
                continue
            if not self.tracks_orders and self.position_monitor.exit_needs_no_order(pos):  # the old process's order
                if not (pos.close_order_failed or pos.exit_fill_pending):
                    self._record_retried_close(key, pos)
                    self._report_closed(key, pos, pos.exit_fill_price)
                continue
            if not final and pos.close_retry_count >= MAX_CLOSE_RETRIES:
                if not pos.close_alert_sent:
                    pos.close_alert_sent = True
                    self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: {MAX_CLOSE_RETRIES} retries "
                                       f"failed, the end of the session tries a market order; close manually now")
                continue
            if self.now().time() >= self.close_time:  # the closes before this one can take minutes
                return
            if key in self.closing or self.late_closes.get(key, 0) is None:
                continue
            pos.close_retry_count += 1
            try:
                with self._noted_exit(pos) as noted:
                    self.position_monitor._close_stock_position(pos, END_OF_DAY if final else pos.exit_reason,
                                                                **({"order_options": noted} if noted else {}))
            except Exception:
                self.log.exception("%s close retry failed for %s", self.log_label, pos.ticker)
                pos.close_order_failed = True
            if pos.close_order_failed or pos.exit_fill_pending:  # a working order is recorded when it fills
                continue
            self._record_retried_close(key, pos)
            self._report_closed(key, pos, pos.simulated_exit_mid if self.mock else pos.exit_fill_price)

    def _record_retried_close(self, key, pos):
        exit_price = pos.simulated_exit_mid if self.mock else pos.exit_fill_price
        self._record(pos.ticker, key.split("|")[1], _exit_action(pos), exit_price, pos.shares, RETRY,
                     pnl=self._pnl(pos, exit_price))

    def _on_partial_close(self, part):
        """Without order tracking: the position monitor split off shares that were sold already (before a restart, or by
        hand): a closed position of their own, so that their P&L counts. Its other closes are recorded where they are sent."""
        if not part.is_qty_sync_close:
            return
        with self.lock:
            key = next((k for k, p in self.positions.items() if p.entry_order_id == part.entry_order_id), None)
            if key is None:
                return
            number = sum(k.startswith(f"{key}|part") for k in self.positions) + 1
            self.positions[f"{key}|part{number}"] = part
            self._record_retried_close(key, part)

    # --- what the broker knows -------------------------------------------------

    def _note_order(self, key, order_id):
        """An order is about to go out: its ID is saved first. An entry or addition whose ID can't be saved isn't
        sent; an exit is."""
        with self.lock:
            out = self.orders_out[key]
            out["ids"].append(order_id)
            try:
                self._save_state()
            except Exception:
                if out["kind"] != EXIT:
                    raise
                self._unexpected_error("saving the state before an exit")

    def _note_exit(self, key, pos, order_id, after_hours):
        """What must not be sent is stopped here: an order that would wait for the next open, and one for shares that
        the user has sold: it would open a position the other way. _look_at_broker then records the sale."""
        if not after_hours and self.now().time() >= self.close_time:
            raise RuntimeError(f"{pos.ticker}: the session is over, an order now would wait for the next open")
        held = self._broker_shares("before an exit order", asks=EXIT_LOOKS)
        if held is not None and held[pos.ticker] * _side(pos) <= 0 and not self._list_is_behind(key, pos):
            raise RuntimeError(f"{pos.ticker}: the broker holds nothing to close")
        self._note_order(key, order_id)

    def _fresh(self, ticker):
        return ticker in self.last_fill and self.now() < self.last_fill[ticker] + FRESH_FILL

    def _list_is_behind(self, key, pos):
        """The shares came in just now and the broker's orders show nothing that sold them."""
        if not self._fresh(pos.ticker):
            return False
        try:
            fills = self.client.get_filled_orders(pos.ticker, limit=50)
        except Exception:
            self.log.warning("%s could not read the filled orders of %s", self.log_label, pos.ticker, exc_info=True)
            return False
        closing = "sell" if _side(pos) == 1 else "buy"
        return average_fill(fills, closing, pos.entry_time, self.sold_apart.get(key, 0), 1) is None

    @contextmanager
    def _noted_exit(self, pos, after_hours=False):
        """While an exit's orders are out the state file has their IDs."""
        if not self.tracks_orders:
            yield {}
            return
        key = self._key_of(pos)
        with self.lock:
            self.orders_out[key] = {"kind": EXIT, "ids": [], "reason": pos.exit_reason}
        shares, apart = pos.shares, self.sold_apart.get(key, 0)
        try:
            yield {"note_id": lambda order_id: self._note_exit(key, pos, order_id, after_hours)}
        finally:
            with self.lock:
                self.orders_out.pop(key, None)
        missing = shares - pos.shares - (self.sold_apart.get(key, 0) - apart)
        if missing > 0:  # PositionMonitor found fewer shares at the broker and no price for the others
            self._record_part(key, pos, missing, self._hand_price(key, pos, missing))
        self._book_ended_exit(key, pos)

    def _book_ended_exit(self, key, pos):
        """What the exit's orders sold before they ended short; the position keeps the rest."""
        sold, price = pos.__dict__.pop("ended_exit", None) or (0, None)
        if self.tracks_orders and sold:
            with self.lock:
                self._record_part(key, pos, sold, price, PART)
                pos.shares -= sold

    def _hand_price(self, key, pos, shares, otherwise=None):
        """What the user got for `shares` shares, after those already recorded."""
        try:
            fills = self.client.get_filled_orders(pos.ticker, limit=50)
            price = average_fill(fills, "sell" if _side(pos) == 1 else "buy", pos.entry_time, self.sold_apart.get(key, 0), shares)
        except Exception:
            self.log.warning("%s could not read the filled orders of %s", self.log_label, pos.ticker, exc_info=True)
            price = None
        return otherwise if price is None else _D(str(price))

    def _sold_apart(self, part):
        """PositionMonitor's callback: a close is over (then `part` is the position itself), or it found that a part of the
        shares had been sold before."""
        key = next((k for k, p in self.positions.items() if p.entry_order_id == part.entry_order_id
                    and p.entry_time == part.entry_time and p.ticker == part.ticker), None)
        if key is not None and self.positions[key] is not part:
            pos = self.positions[key]
            self._record_part(key, pos, part.shares, self._hand_price(key, pos, part.shares, part.exit_fill_price))

    def _record_part(self, key, pos, shares, price, order=BY_HAND):
        with self.lock:
            self.sold_apart[key] = self.sold_apart.get(key, 0) + shares
            pnl = None if price is None else (_D(str(price)) - pos.entry_stock_price) * shares * _side(pos)
            self._record(pos.ticker, key.split("|")[1], _exit_action(pos), price, shares, order, pnl=pnl)

    def _ask_for_lost_orders(self, position=None):
        """Orders whose fate the engine doesn't know: those out when it stopped, and entries the broker gave no answer for.
        Before the first bar their reports only join the queue. position: only the additions to that one."""
        with self.lock:
            lost = [(key, out) for key, out in self.orders_out.items() if out.get("lost")
                    and (position is None or (out["kind"] == ADD and key.rsplit("|", 1)[0] == position))]
        for key, out in lost:
            label = f"{out['kind']} {key.split('|')[0]}"
            try:
                shares, price, order_id = what_became(self.client, out["ids"], label)
            except StillUnknown as exc:
                self.log.warning("%s %s", self.log_label, exc)
                if not out.get("alerted"):
                    out["alerted"] = True
                    self._system_alert(f"{label}: the broker doesn't say what became of its order; still asking, check the "
                                       f"broker")
                continue
            with self.lock:
                if self.orders_out.get(key) is not out:  # another thread has asked too
                    continue
                self.orders_out.pop(key)
                self.reserved.pop(key, None)
                self.in_strategy += not self.takes_entries  # the reports wait for _catch_up
                try:
                    if out["kind"] == ENTER:
                        self._entry_found(key, out, shares, price, order_id)
                    elif out["kind"] == ADD:
                        self._addition_found(key, out, shares, price, order_id)
                    else:
                        self._exit_found(key, out, shares, price, order_id)
                finally:
                    self.in_strategy -= not self.takes_entries
                self._deliver_reports()
                self._save_state()

    def _entry_found(self, key, out, shares, price, order_id):
        if not shares:
            self._system_alert(f"ENTRY FAILED {out['ticker']} | {out['setup']}: the broker has filled nothing")
            self._report(ENTRY_FAILED, key)
            self.left_over.discard(key)
            return
        intent = Intent(ENTER, f"{out['action']} {out['ticker']}", out["action"], ticker=out["ticker"], setup=out["setup"],
                        price=out["price"], side=out["side"], stop=out["stop"],
                        entry_time=datetime.fromisoformat(out["entry_time"]))
        self._system_alert(f"ENTRY FOUND {out['ticker']} | {out['setup']}: the broker has filled {shares} shares")
        self._open(intent, key, out["side"] == 1, order_id, _D(str(price)), shares, out["slots"], _D(out["budget"]),
                   out["order"])

    def _addition_found(self, add_key, out, shares, price, order_id):
        intent = Intent(ADD, f"{out['action']} {out['ticker']}", out["action"], ticker=out["ticker"], setup=out["setup"],
                        price=out["price"], side=out["side"], entry_time=datetime.fromisoformat(out["entry_time"]),
                        money=out["money"], name=out["name"])
        if shares:
            self._grow(add_key, intent, _D(str(price)), shares, order_id)
        else:
            self._add_failed(add_key, intent, "the broker has filled nothing")
        if add_key not in self.positions:
            self.left_over.discard(add_key)

    def _exit_found(self, key, out, shares, price, order_id):
        """An exit that was out when the engine stopped: what it sold is recorded, the rest is a failed close."""
        pos = self.positions.get(key)
        if pos is None:
            return
        pos.is_closed, pos.exit_reason, pos.exit_fill_pending = True, out["reason"], False
        pos.unresolved_order_id = None  # counted here; the next close must not take its price again
        if shares >= pos.shares:
            pos.exit_order_id, pos.exit_fill_price, pos.close_order_failed = order_id, _D(str(price)), False
            self._record_close(pos, out["reason"], None, _exit_action(pos), RETRY)
            return
        if shares:
            self._record_part(key, pos, shares, _D(str(price)), PART)
            pos.shares -= shares
        pos.close_order_failed = True

    def _look_at_broker(self):
        """Every two minutes: lost entries, and the broker's shares against the engine's. Requests go out without the lock;
        a ticker with anything going on meanwhile is left for the next look."""
        now = self.now()
        with self.lock:
            if self.next_look is None:
                self.next_look = now + timedelta(seconds=LOOK_SECONDS)
            if now < self.next_look or now.time() < MARKET_OPEN:
                return
            self.next_look = now + timedelta(seconds=LOOK_SECONDS)
        self._ask_for_lost_orders()
        with self.lock:
            before = self._quiet_holdings()
        held = self._broker_shares("during the session")
        self.unread_looks = 0 if held is not None else self.unread_looks + 1
        if held is None:
            if self.unread_looks == UNREAD_LOOKS:
                self._system_alert(f"the broker's positions could not be read {UNREAD_LOOKS} times in a row: shares sold by "
                                   f"hand go unnoticed")
            return
        short = {}
        with self.lock:
            same = {t: shares for t, shares in self._quiet_holdings().items() if before.get(t) == shares}
            for ticker, shares in same.items():
                self._compare(ticker, shares, held.get(ticker, 0), short)
        for ticker, missing in short.items():
            self._sold_by_hand(ticker, missing, same[ticker])

    def _quiet_holdings(self):
        """{ticker: signed shares the engine holds}, 0 included, without the tickers that have an order out."""
        busy = {key.split("|")[0] for key in (*self.orders_out, *self.closing, *self.reserved)}
        busy |= {pos.ticker for pos in self.positions.values() if pos.exit_fill_pending}
        held = {ticker: 0 for ticker in self.order_tickers if ticker not in busy}
        for pos in self.positions.values():
            if pos.ticker in held and self._unclosed(pos):
                held[pos.ticker] += pos.shares * _side(pos)
        return held

    def _compare(self, ticker, ours, theirs, short):
        """Shares sold by hand go to `short` once a second look has said the same."""
        side = -1 if ours < 0 else 1
        missing = int(abs(ours) - min(max(theirs * side, 0), abs(ours)))
        self.not_ours = {**(self.not_ours or {}), ticker: theirs - (ours - side * missing)}
        if not missing:
            self.short_of.pop(ticker, None)
            return
        before, looks = self.short_of.get(ticker, (None, 0))
        self.short_of[ticker] = (missing, looks + 1 if before == missing else 1)
        self.next_look = self.now() + timedelta(seconds=LOOK_AGAIN_SECONDS)
        if self.short_of[ticker][1] > 1:
            short[ticker] = missing

    def _sold_by_hand(self, ticker, missing, ours):
        """The broker holds fewer shares than the engine, twice in a row: the oldest position lost them first."""
        try:
            fills = self.client.get_filled_orders(ticker, limit=50)
        except Exception:
            self.log.warning("%s could not read the filled orders of %s", self.log_label, ticker, exc_info=True)
            fills = []
        with self.lock:
            if self._quiet_holdings().get(ticker) != ours:
                return
            found = []
            for key, pos in sorted(self.positions.items(), key=lambda item: item[1].entry_time):
                if pos.ticker != ticker or not self._unclosed(pos) or not missing:
                    continue
                shares = min(pos.shares, missing)
                missing -= shares
                price = average_fill(fills, "sell" if _side(pos) == 1 else "buy", pos.entry_time, self.sold_apart.get(key, 0),
                                     shares)
                if price is None and (self.short_of[ticker][1] < PRICE_LOOKS or self._fresh(ticker)):
                    return
                found.append((key, pos, shares, price))
            self.short_of.pop(ticker)
            for key, pos, shares, price in found:
                price = None if price is None else _D(str(price))
                self._system_alert(f"CLOSED BY HAND {ticker} x{shares} of {pos.shares}"
                                   + (f" @ {price:.2f}" if price is not None else ": price unknown, enter the P&L by hand"))
                if shares < pos.shares:
                    self._record_part(key, pos, shares, price)
                    pos.shares -= shares
                    continue
                pos.is_closed, pos.exit_reason, pos.close_order_failed = True, MANUAL_CLOSE, False
                pos.exit_fill_price = price
                self._record_close(pos, MANUAL_CLOSE, None, _exit_action(pos), BY_HAND)
            self._save_state()

    def _sell_left_over(self, now):
        """From the open, before any entry: what an earlier session couldn't close."""
        self._settle_late_exits(now)
        for key in sorted(self.left_over & set(self.positions)):  # the others: entries still to be asked for
            pos = self.positions[key]
            tried = self.late_closes.get(key, now)
            if not self._unclosed(pos) or key in self.closing or tried is None or now < tried:
                continue
            held = self._broker_shares("before selling what was left over")
            if held is None or held[pos.ticker] * _side(pos) <= 0:  # sold by hand: _look_at_broker records it
                self.late_closes[key] = now + timedelta(seconds=LATE_CLOSE_SECONDS)
                continue
            self._sync_overnight_shares(pos)
            self._try_close(key, pos, LEFT_OVER, None)

    def _sync_overnight_shares(self, pos):
        """The broker's share count wins over the position's (a split overnight changes it)."""
        try:
            held = self.client.get_open_positions()
        except Exception:
            self.log.warning("%s could not read the broker's positions before selling %s", self.log_label, pos.ticker,
                             exc_info=True)
            return
        if not isinstance(held, dict) or pos.ticker not in held:
            return
        qty = int(abs(float(held[pos.ticker].get("qty") or 0)))
        if self.tracks_orders and qty < pos.shares:
            return  # sold by hand: the close itself takes that into account
        same_ticker = [p for p in self.positions.values() if p.ticker == pos.ticker
                       and (not p.is_closed or (self.tracks_orders and self._unclosed(p)))]
        if qty and qty != pos.shares and len(same_ticker) == 1:
            self._system_alert(f"SHARES CHANGED overnight {pos.ticker}: {pos.shares} -> {qty} at the broker "
                               f"(split?); selling {qty}")
            pos.entry_stock_price = pos.entry_stock_price * pos.shares / qty
            pos.shares = qty

    # --- the end of the session ----------------------------------------------

    def _unclosed(self, pos):
        """Shares the engine still has to sell, with no order out for them."""
        return not pos.is_closed or (pos.close_order_failed and not pos.close_order_reconciled)

    def _guard_closes(self, now):
        """From shortly before the close nothing may stay open: market orders until the close, then, once the broker has
        ended the day's orders, extended-hours limit orders until shortly before the session ends."""
        close = self._closes_at(now)
        after, until = close + AFTER_CLOSE_WAIT, close + self.after_close - AFTER_CLOSE_WAIT
        if now < close:
            if now.time() < self.context.close_orders_at:
                return
        elif not after <= now < until:
            return
        self._settle_late_exits(now)
        for key, pos in list(self.positions.items()):
            if not self._unclosed(pos) or key in self.closing or self._stays_open(key, pos):
                continue
            tried = key in self.late_closes
            if tried and (self.late_closes[key] is None or now < self.late_closes[key]):
                continue
            if now < close:
                if not tried:
                    self._system_alert(f"STILL OPEN {pos.ticker} x{pos.shares} shortly before the close: market order")
                self._try_close(key, pos, END_OF_DAY, None)
            elif getattr(self.client, "supports_extended_hours", False):
                if (key, AFTER_CLOSE) not in self.alerted:
                    self.alerted.add((key, AFTER_CLOSE))
                    self._system_alert(f"STILL OPEN {pos.ticker} x{pos.shares} after the close: selling it with "
                                       f"extended-hours orders")
                self._try_close(key, pos, AFTER_CLOSE, until)

    def _settle_late_exits(self, now):
        """The orders that were still working: every few seconds now, not only with the ticker's next bar."""
        if now >= self.next_settle:
            self.next_settle = now + timedelta(seconds=5)
            self._settle_pending_exits()

    def _try_close(self, key, pos, reason, until):
        """Another order for a position that should be closed, on its ticker's order thread; the broker's shares are read
        before it goes out. until: the end of an after-hours try."""
        self.late_closes[key] = None
        self.exit_wanted.add(key)

        def job():
            self._end_additions(key)
            now = self.now()
            with self.lock:
                if not self._unclosed(pos) or key in self.closing or (until is None and now >= self._closes_at(now)):
                    self.late_closes[key] = now
                    return
                self.closing.add(key)
                pos.is_closed, pos.exit_reason = True, reason
                pos.close_order_failed = True  # until the order says otherwise, also for a state saved meanwhile
            options = {}
            if until is not None:
                options = exits.after_hours_exit(now, until, self.now)
                options["give_up"] = lambda: self.now() >= until or self.inline_orders  # also when the engine is stopped
            try:
                with self._noted_exit(pos, after_hours=until is not None) as noted:
                    self.position_monitor._close_stock_position(pos, reason, order_options={**options, **noted})
            except Exception:
                self.log.exception("%s close failed for %s", self.log_label, pos.ticker)
                pos.close_order_failed = True
            with self.lock:
                self.closing.discard(key)
                pos.close_retry_count += 1
                self.late_closes[key] = self.now() + timedelta(seconds=LATE_CLOSE_SECONDS if reason != LEFT_OVER else min(
                    LATE_CLOSE_SECONDS * 2 ** min(pos.close_retry_count, 10), LEFT_OVER_SECONDS))
                if not pos.close_order_failed or pos.close_order_reconciled:
                    order = LEFT_OVER if key in self.left_over else RETRY if until is None else AFTER_CLOSE
                    self._record_close(pos, reason, None, _exit_action(pos), order)
                self._save_state()

        self._dispatch(pos.ticker, job)

    def _settle_pending_exits(self, ticker=None):
        """Exit orders left working at the broker (a slow market order): once filled, the exit price over all the
        exit's fills is recorded (LATE_FILL row); one that ended short of the shares becomes a failed close."""
        if self.mock:
            return
        for key, pos in list(self.positions.items()):
            if not pos.exit_fill_pending or key in self.closing or (ticker is not None and pos.ticker != ticker):
                continue
            outcome = self.position_monitor.settle_pending_exit(pos)
            if outcome is None and self.tracks_orders and self.position_monitor._cancel_resting_exit(pos):
                outcome = self.position_monitor.settle_pending_exit(pos)  # a limit order may never fill
            if outcome == EXIT_FILLED:
                self._record(pos.ticker, key.split("|")[1], "SELL" if pos.signal == "BULLISH" else "COVER",
                             pos.exit_fill_price, pos.shares, LATE_FILL, pnl=self._pnl(pos, pos.exit_fill_price))
                self._notify(f"LATE FILL {pos.ticker} x{pos.shares} @ {pos.exit_fill_price:.2f} | "
                             f"{key.split('|')[1]}")
                self._report(CLOSED, key, shares=pos.shares, price=pos.exit_fill_price)
            elif outcome == EXIT_UNFILLED:
                self._book_ended_exit(key, pos)
                self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: the working exit order "
                                   f"{pos.exit_order_id} ended unfilled; retrying the close")
                self._report(CLOSE_FAILED, key, shares=pos.shares)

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
            self.log.warning("%s could not read the fill price of order %s", self.log_label, order_id, exc_info=True)
            return {}
        return status if isinstance(status, dict) else {}

    def _final_retry_at(self):
        return (datetime.combine(self.now().date(), self.close_time) - self.final_retry_lead).time()

    def _alert_unclosed(self):
        """After the close no order is sent (it would fill at the next open, unseen): each close still failed is
        alerted for a manual close instead."""
        for key, pos in self.positions.items():
            if self.guards_closes and not pos.is_closed and not self._stays_open(key, pos):
                self._system_alert(f"STILL OPEN {pos.ticker} x{pos.shares}: not closed by the end of the session; it is "
                                   f"sold at the next open")
            elif self.guards_closes and self._unclosed(pos) and not self._stays_open(key, pos):
                self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: still open at the broker after the close; it "
                                   f"is sold at the next open")
            elif pos.is_closed and pos.close_order_failed and not pos.close_order_reconciled:
                self._system_alert(f"CLOSE FAILED {pos.ticker} x{pos.shares}: still open at the broker after the "
                                   f"close; close it manually before the next open")
            elif pos.exit_fill_pending:
                self._system_alert(f"EXIT STILL WORKING {pos.ticker} x{pos.shares}: order {pos.exit_order_id} not "
                                   f"filled by the end of the session; check it at the broker")

    def _check_broker_flat(self, when):
        """Outside the session the broker should hold none of the engine's tickers beyond its open positions (any
        overnight holds) and the closes it knows failed; anything else (an order that filled unseen) is alerted for a
        manual close."""
        if self.mock:
            return
        held = self._broker_shares(when)
        if held is None:
            return
        known = {}
        for pos in self.positions.values():
            if not pos.is_closed or (pos.close_order_failed and not pos.close_order_reconciled):
                known[pos.ticker] = known.get(pos.ticker, 0) + pos.shares * (1 if pos.signal == "BULLISH" else -1)
        extra = {}
        for ticker in self.order_tickers:
            qty = held.get(ticker, 0) - known.get(ticker, 0)
            if qty:
                extra[ticker] = qty
        self.not_ours = extra
        if extra:
            listed = ", ".join(f"{t} {q:+g}" for t, q in sorted(extra.items()))
            self._system_alert(f"BROKER NOT FLAT {when}: {listed} shares the engine does not hold; close manually")

    def _broker_shares(self, when, asks=1):
        """{ticker: signed shares}, or None when they can't be read."""
        try:
            request = self.client.get_open_positions
            held = request() if asks == 1 else ask_until_answered(request, f"positions {when}", asks)
        except Exception:
            self.log.warning("%s could not read the broker's positions %s", self.log_label, when, exc_info=True)
            return None
        if not isinstance(held, dict):
            return None
        return {ticker: float(held.get(ticker, {}).get("qty") or 0) for ticker in self.order_tickers}

    def _key_of(self, pos):
        return next((key for key, p in self.positions.items() if p is pos), f"{pos.ticker}||")

    def _setup_of(self, pos):
        return self._key_of(pos).split("|")[1]

    @staticmethod
    def _pnl(pos, exit_price):
        if exit_price is None:
            return None
        side = 1 if pos.signal == "BULLISH" else -1
        return (_D(str(exit_price)) - pos.entry_stock_price) * pos.shares * side

    def _skip(self, intent, why):
        self.log.info("%s skipped (%s): %s", self.log_label, why, intent.message)
        return why

    # --- output ----------------------------------------------------------

    def _record(self, ticker, setup, action, price, shares, order, pnl=None, signal_price=None, slots=None):
        path = self.trades_dir / f"{self.file_prefix}_trades_{self.session}.csv"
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
        closed = [p for p in self.positions.values() if p.is_closed and p.exit_time is not None
                  and p.exit_time.date() == self.session]
        if closed:
            self._notify(f"{self.session} {self.label}: {len(closed)} trades closed, ${self._total_pnl(closed):+,.2f}")

    def _total_pnl(self, positions):
        return sum((self._pnl(p, p.simulated_exit_mid if self.mock else p.exit_fill_price) or Decimal("0")
                    for p in positions), Decimal("0"))

    def _system_alert(self, message, level=logging.WARNING):
        self.log.log(level, "SYSTEM %s", message)
        self._notify(message)

    def _notify(self, message):
        try:
            self.notify(f"[{self.label}] {message}")
        except Exception:
            self.log.exception("Notification failed")

    # --- state -----------------------------------------------------------

    def _strategy_state(self):
        return {**({} if self.account is None else {"account": self.account}), "session": self.session.isoformat(), "strategy": self.strategy.state(),
                "bars_seen": {t: stamp.isoformat() for t, stamp in self._seen.items()},
                "bars_late": [(t, stamp.isoformat()) for t, stamp in sorted(self._late)],
                "entered": list(self.entered), "added": list(self.added), "orders_out": self.orders_out, "left_over": sorted(self.left_over),
                "sold_apart": self.sold_apart, "reports": [asdict(report) for report in self.reports]}

    def _restore_strategy(self, state):
        """True when the state is today's and the strategy has taken it over."""
        if state.get("session") != self.session.isoformat():
            return False
        self.strategy.restore(state["strategy"])
        self._seen = {t: pd.Timestamp(stamp) for t, stamp in state["bars_seen"].items()}
        self._late = {(t, pd.Timestamp(stamp)) for t, stamp in state["bars_late"]}
        self.entered = dict.fromkeys(state["entered"], True)
        self.added = dict.fromkeys(state["added"], True)
        self.reports = deque(Report(**report) for report in state["reports"])
        self.left_over = set(state["left_over"])
        self._restore_orders(state)
        return True

    def _restore_orders(self, state):
        """The orders that were out when the engine stopped: _ask_for_lost_orders finds out what became of them."""
        self.sold_apart = dict(state.get("sold_apart", {}))
        self.orders_out = {key: {**out, "lost": True} for key, out in state.get("orders_out", {}).items()}
        self.reserved = {key: (out["slots"], _D(str(out["price"]))) for key, out in self.orders_out.items()
                         if out["kind"] == ENTER}

    def _extra_state(self):
        return {}

    def _restore_extra_state(self, state):
        pass

    def _held_keys(self, positions):
        """The positions of an earlier session that are meant to be still open."""
        return set()

    def _load_state(self):
        if not self.state_file.exists():
            return
        try:
            state = json.loads(self.state_file.read_text())
        except (OSError, ValueError):
            self.log.warning("Unreadable state file %s; starting fresh", self.state_file)
            return
        if self._of_another_account(state):
            return
        positions = {key: ActivePosition.from_dict(d) for key, d in state.get("positions", {}).items()}
        if not self._restore_strategy(state):
            failed = state.get("failed_closes", {})
            held = {k for k in self._held_keys(positions) if k not in failed}
            left = [p for key, p in positions.items() if (not p.is_closed or key in failed) and key not in held]
            if left and not self.tracks_orders:
                self._system_alert("positions from an earlier session are still open in the state file, check the "
                                   "broker: " + ", ".join(f"{p.ticker} x{p.shares}" for p in left))
            if self.tracks_orders:
                self._take_left_over(state, positions, failed)
                return
            self.positions = {key: p for key, p in positions.items() if key in held and not p.is_closed}
            self.slot_weights = {k: w for k, w in state.get("slot_weights", {}).items() if k in self.positions}
            for pos in self.positions.values():
                self.position_monitor.add_position(pos)
            return
        self.done.update(state.get("done", {}))
        self._restore_extra_state(state)
        self.slot_weights = dict(state.get("slot_weights", {}))
        for key, retries in state.get("failed_closes", {}).items():
            if key in positions:
                positions[key].close_order_failed, positions[key].close_retry_count = True, int(retries)
                positions[key].exit_unverified = not self.mock and not self.tracks_orders  # those know their orders' IDs
        self.positions = positions
        for pos in positions.values():
            self.position_monitor.add_position(pos)

    def _of_another_account(self, state):
        """Such a state is left alone, and stops the start while it has something open."""
        if self.account is None or state.get("account") == self.account:
            return False
        still_open = open_in_state(state)
        if still_open:
            raise RuntimeError(f"{self.state_file} is of account {state.get('account')} and has {', '.join(still_open)} open")
        self.log.info("%s is of account %s; starting fresh", self.state_file, state.get("account"))
        return True

    def _take_left_over(self, state, positions, failed):
        """What an earlier session couldn't close, also entries whose orders were out when the engine stopped."""
        self._restore_orders(state)
        for key, pos in positions.items():
            if pos.is_closed and not (key in failed or pos.exit_fill_pending or key in self.orders_out):
                continue
            pos.close_order_failed = key in failed
            self.positions[key] = pos
            self.position_monitor.add_position(pos)
        self.left_over = set(self.positions) | set(self.orders_out)
        self.slot_weights = {k: w for k, w in state.get("slot_weights", {}).items() if k in self.positions}
        for key in sorted(self.left_over):
            shares = f" x{self.positions[key].shares}" if key in self.positions else ": an entry order was out"
            self._system_alert(f"LEFT OVER {key.split('|')[0]}{shares} from an earlier session: closed at the open")

    def _save_state(self):
        with self.lock:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            state = self._strategy_state()
            state["done"] = self.done
            state["positions"] = {key: pos.to_dict() for key, pos in self.positions.items()}
            state["slot_weights"] = {k: w for k, w in self.slot_weights.items() if k in self.positions}
            state.update(self._extra_state())
            state["failed_closes"] = {key: pos.close_retry_count for key, pos in self.positions.items()
                                      if pos.is_closed and pos.close_order_failed}
            temp = self.state_file.with_name(f"{self.state_file.name}.{os.getpid()}.{threading.get_ident()}.tmp")
            temp.write_text(json.dumps(state, indent=1, default=str))
            temp.replace(self.state_file)
