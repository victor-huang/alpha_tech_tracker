"""Trades the wave setup strategy (the monitor's signals) with stock orders: intraday, and with `overnight_holds`
the overnight setups too (bought with a few limit orders at the close decision, sold with limit orders from the open,
then a market order).

The strategy (`wave_strategy.strategy.WaveSetupStrategy`) decides; this runner turns its intents into positions. What
any strategy needs is in `strategies.runner.StrategyRunner`; here is what only the wave plan has: the shared balance
(a fixed per-trade size, balance / slots; skip when every slot is taken or the free balance is short), the drive long
gate, the overnight holds, the QQQ sleeve, and a strategy that keeps its own bars and clock. Orders go through
`order_executor.place_stock_order`, closes through `PositionMonitor._close_position` (no OR exit rules: the strategy's
exit intents drive every close). Mock execution fills at the strategy's own prices (signal bar close, stop, target,
close), so a mock day matches the monitor's alert CSV one to one. The strategy keeps its reference prices in live mode
too; broker fills are recorded on the positions only.

Run it with `op_momentum_trade_engine run|start --strategy wave-setups` (`cli/wave.py`).
"""

import logging
from decimal import Decimal
from pathlib import Path

import pandas as pd

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.earnings_calendar import load_releases
from alpha_tech_tracker.op_momentum_strategy.cli.daemon import _LOG_DIR
from alpha_tech_tracker.op_momentum_strategy.config import _notify
from alpha_tech_tracker.op_momentum_strategy.models import _D
from alpha_tech_tracker.op_momentum_strategy.position_sizer import (
    InsufficientBuyingPowerError,
    InsufficientSlotBudgetError,
    PositionSizer,
)
from alpha_tech_tracker.op_momentum_strategy.short_setups import DEFAULT_SHORT_SETUPS
from alpha_tech_tracker.op_momentum_strategy.strategies.runner import FINAL_RETRY_LEAD, StrategyRunner, trade_key
from alpha_tech_tracker.op_momentum_strategy.wave_strategy import drive_gate, qqq_sleeve
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.intents import (
    BAR_CLOSE,
    MOC,
    MOO,
    STOP,
    TARGET,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import (
    MARKET_OPEN,
    PRE_OPEN_ALERT,
    _now_et,
)
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.strategy import DEFAULT_CLOSE_DECISION_BAR, WaveSetupStrategy
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.qqq_sleeve import SLEEVE_SETUP, SLEEVE_TICKER, is_sleeve_key
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.trades import InlineExecutor

logger = logging.getLogger(__name__)

DEFAULT_STATE = Path(_LOG_DIR) / "wave_strategy_engine_state.json"
DEFAULT_BALANCE = 20000
DEFAULT_SLOTS = 10
EXIT_REASONS = {STOP: "wave_stop", TARGET: "wave_target", BAR_CLOSE: "wave_giveback", MOC: "wave_close",
                MOO: "wave_open"}
DEFAULT_OVERNIGHT_LIMIT_ATTEMPTS = 2
# whole shares leave part of a slot idle on high-priced tickers: round to the nearest share up to this much over it
DEFAULT_MAX_OVERFILL = 0.15
CLOSE_LIMIT, OPEN_LIMIT = "close_limit", "open_limit"


class WaveStrategyRunner(StrategyRunner):
    label = "wave engine"
    log_label = "WAVE"
    file_prefix = "wave_strategy_engine"
    window_label = "WAVE"
    exit_reasons = EXIT_REASONS
    other_exit = "wave_exit"
    guards_closes = False  # failed closes are retried once, 3 minutes before the close
    entry_options = {}
    final_retry_lead = FINAL_RETRY_LEAD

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
        self._set_up(execution_client, mock, state_file, trades_dir, notify, now, parallel_orders)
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
        self.qqq_sleeve = qqq_sleeve_mode
        self.sleeve_closes = []
        setups_by_ticker, short_tickers = self._with_sleeve_ticker(setups_by_ticker, short_tickers, state_file)
        self.executor = executor or InlineExecutor()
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
        self._connect(market_data_client)
        self.sizer = PositionSizer(execution_client)
        self.done = {"pre_open": False, "close": False, "final_retry": False}

    @property
    def tickers(self):
        return self.strategy.tickers

    @property
    def order_tickers(self):
        return self.strategy.tickers

    @property
    def bars(self):
        return self.strategy.bars

    @property
    def session(self):
        return self.strategy.session

    @property
    def close_time(self):
        return self.strategy.close_time

    @property
    def session_end(self):
        return self.strategy.session_end

    def last_close(self, ticker):
        return self.strategy.last_close(ticker)

    # --- the strategy: it keeps its own bars and clock and isn't told what became of its orders -----

    def _start_session(self, now):
        self.strategy.start_session(now.date(), self.feed.session_bars(self.tickers, now))

    def _after_load(self):
        self._decide_drive_gate()
        self._load_sleeve_closes()

    def _catch_up(self):
        self.strategy.prepare()
        self.strategy.catch_up()
        if self.mock:
            self._sell_sleeve_at_open()

    def _add_bar(self, ticker, bar):
        return self.strategy.add_bar(ticker, bar)

    def _strategy_bar(self, ticker, bar):
        self.strategy.on_bar_exits(ticker, bar)
        self.strategy.on_bar_shorts(ticker, bar)
        if self.strategy.takes_entries(bar["time"]):
            self.strategy.submit_evaluations(ticker, bar["time"])
        if self.mock and ticker == SLEEVE_TICKER:
            self._sell_sleeve_at_open()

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

    def _entry_going_out(self):
        pass

    def _on_time(self, now):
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

    def _finish_strategy(self):
        self.strategy.close_leftovers()

    def _stays_open(self, key, pos):
        return is_sleeve_key(key) or key in self._overnight_keys()

    def _report(self, *args, **kwargs):
        pass

    def _money_text(self):
        return f"${self.balance:,.0f} in {self.slots} slots of ${self.per_trade:,.0f}"

    def _shut_down(self):
        self.executor.shutdown(wait=False)

    def wait_pending(self):
        self.strategy.wait_pending()

    # --- entries and exits ---------------------------------------------------------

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
        self._send_entry(intent, price, shares, slots, budget,
                         self._overnight_order_options(market_fallback=False) if overnight else None,
                         CLOSE_LIMIT if overnight else None)

    def _exit(self, intent):
        if intent.order != MOO:
            return super()._exit(intent)
        if self.parallel_orders and not self.inline_orders:  # live: the hold is sold from the open (tick)
            logger.info("WAVE %s", intent.message)
            return None
        pos = self._exit_position(intent)
        if pos is None:
            return None
        # the 09:25 alert has no price: a live hold is sold from the open (tick), a mock one at the first bar's
        # open, which the strategy's next MOO intent carries
        if intent.price is None or not self.mock:
            logger.info("WAVE %s", intent.message)
            return None
        self._close(pos, EXIT_REASONS[MOO], intent.price, intent.action, OPEN_LIMIT, setup=intent.trade.setup)
        return None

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
                order = self._place_order(SLEEVE_TICKER, shares, "BUY_OPEN", price,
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

    # --- output and state --------------------------------------------------------

    def _session_summary(self):
        session = self.strategy.session
        closed = {key: p for key, p in self.positions.items() if p.is_closed and p.exit_time is not None
                  and p.exit_time.date() == session}
        if not closed:
            return
        plan = [p for key, p in closed.items() if not is_sleeve_key(key)]
        sleeve = [p for key, p in closed.items() if is_sleeve_key(key)]
        text = f"{session} wave engine: {len(plan)} trades closed, ${self._total_pnl(plan):+,.2f}"
        if sleeve:
            text += f" | {SLEEVE_SETUP} ${self._total_pnl(sleeve):+,.2f}"
        self._notify(text)

    def _strategy_state(self):
        return self.strategy.state()

    def _restore_strategy(self, state):
        return self.strategy.restore(state)

    def _extra_state(self):
        return {} if self.drive_gate is None else {"drive_gate": self.drive_gate.to_dict()}

    def _restore_extra_state(self, state):
        if self.drive_long_gate != drive_gate.OFF:
            self.drive_gate = drive_gate.gate_from_state(state, self.strategy.session)

    def _held_keys(self, positions):
        return (self._overnight_keys() if self.overnight_holds else set()) | {k for k in positions if is_sleeve_key(k)}
