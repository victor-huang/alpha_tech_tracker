"""The book as a strategy for the shared runner (`strategies/runner.py`; the contract is in `strategies/base.py`): what it
knows before the open, when an entry time is decided, and what becomes of its trades.

An entry time is decided once every ticker that has a rule then (and the ticker such a rule reads) has its bars, or 30 seconds
after the bar's end with those that have. Later than a minute after that, as after a restart, it is only reported as missed."""

import logging
from datetime import datetime, time, timedelta
from typing import Optional

import pandas as pd

from ..strategies.base import ALREADY_SENT, CLOSED, ENTRY_FAILED, FILLED, Universe
from ..strategies.checks import entry_refusal
from ..strategies.daily_context import daily_bars, day_context
from ..wave_strategy.intents import BAR_CLOSE, ENTER, EXIT, INFO, MOC, SKIP, SYSTEM, Intent
from ..wave_strategy.intents import STOP as STOP_ORDER
from ..wave_strategy.session import BAR_MINUTES, ET, MARKET_OPEN
from .book import SHADOW, DailyBook, Decision
from .config import BookConfig
from .ranks import FixedRanks
from .rules import LONG, RULE_TYPES, can_fire, evaluate
from .trades import PatternTrade

HISTORY_DAYS = 110  # calendar days: more than the 61 sessions the moving-average stage needs, with a data gap or two
BAR_WAIT = timedelta(seconds=30)  # after the decision bar's end, for a ticker whose bar hasn't come
MAX_LATE = timedelta(seconds=60)  # after that wait
MISSED = "missed: too late"
SENT, OPEN, CLOSING, DONE = "sent", "open", "closing", "done"  # what became of a trade's orders


class HighGrowthTickerPatternsStrategy:
    sink = None  # set by the runner

    def __init__(self, config: BookConfig):
        """The bars have to be split-adjusted as of the session."""
        self.config = config
        self.entry_times = sorted({r.entry for r in config.active_rules})

    # --- the runner's calls -----------------------------------------------------

    def universe(self) -> Universe:
        return Universe(self.config.tickers, self.config.reference_tickers, HISTORY_DAYS)

    def start_session(self, context):
        self.context = context
        self.started = context.now()
        self.book = DailyBook(self.config.slots, FixedRanks())
        self.decided = set()  # entry times
        self.decisions = []  # since the start of the engine
        self.trades = {}  # ticker -> PatternTrade
        self.status = {}  # ticker -> SENT, OPEN, CLOSING or DONE
        self.day = {t: self._day_context(t) for t in self.config.tickers}
        self._report_blocked()

    def on_bar(self, ticker, bar):
        self._check_stop(ticker)
        self._decide_due(bar["time"])

    def on_time(self, now):
        self._decide_due()
        for ticker, status in list(self.status.items()):
            if status != OPEN:
                continue
            if not self.trades[ticker].is_open:  # an exit that was not sent, or not finished, before a restart
                self._exit(ticker)
            elif now.time() >= self.context.close_orders_at:
                self._close(ticker)

    def on_report(self, report):
        trade = self.trades.get(report.ticker)
        if trade is None or trade.rule != report.setup:
            raise ValueError(f"a report on a trade that was never sent: {report}")
        status = self.status[report.ticker]
        if report.kind == FILLED and status == SENT:
            self.status[report.ticker] = OPEN
            self._check_stop(report.ticker)  # bars that closed while the order was out
        elif report.kind == ENTRY_FAILED and status == SENT:
            self.status[report.ticker] = DONE
            if not report.unconfirmed:
                self.book.free_slot(report.ticker)
        elif report.kind == CLOSED:
            self.status[report.ticker] = DONE
        # CLOSE_FAILED: the runner goes on trying

    def state(self) -> dict:
        return {"book": self.book.state(), "decided": sorted(t.isoformat() for t in self.decided),
                "trades": {ticker: trade.to_dict() for ticker, trade in self.trades.items()}, "status": dict(self.status)}

    def restore(self, state: dict):
        self.book.restore(state["book"])
        self.decided = {time.fromisoformat(t) for t in state["decided"]}
        self.trades = {ticker: PatternTrade.from_dict(d) for ticker, d in state["trades"].items()}
        # an exit without its report may never have been sent: it is given again, and the runner knows if it was
        self.status = {ticker: OPEN if status == CLOSING else status for ticker, status in state["status"].items()}

    # --- before the open --------------------------------------------------------

    def _day_context(self, ticker):
        frame = self.context.bars[ticker]
        sessions = {pd.Timestamp(day): bars for day, bars in frame.groupby(frame.index.date)} if len(frame) else {}
        return day_context(ticker, daily_bars(sessions), self.context.session)

    def _report_blocked(self):
        if self.context.half_day:
            self._say(SYSTEM, "no trades today: early close", level=logging.INFO)
            return
        blocked = [f"{t} ({ctx.skip_reason})" for t, ctx in self.day.items() if not ctx.tradable]
        blocked += [f"{r.key} ({self.day[r.ticker].stage_unknown})" for r in self.config.active_rules
                    if r.stage != "all" and self.day[r.ticker].tradable and self.day[r.ticker].stage_unknown]
        if blocked:
            self._say(SYSTEM, "not traded today: " + ", ".join(blocked))

    # --- entries ----------------------------------------------------------------

    def _decide_due(self, bar_time=None):
        """The entry times in order: a later one waits for the one before it. bar_time: of the bar that has just come. After a
        start during the session the day's bars come one after the other: an entry time waits for its own."""
        for entry in self.entry_times:
            if entry in self.decided:
                continue
            now, ends = self.context.now(), self._at(entry)
            if bar_time is not None and bar_time < ends - timedelta(minutes=BAR_MINUTES):
                return
            rules = [r for r in self.config.active_rules if r.entry == entry and can_fire(r, self.day[r.ticker])]
            missing = self._missing(rules)
            if now < ends or (missing and now < ends + BAR_WAIT):
                return
            late = now >= ends + BAR_WAIT + MAX_LATE or self.started >= ends + BAR_WAIT
            self._decide(entry, rules, missing, late)
            self.decided.add(entry)

    def _missing(self, rules):
        """The tickers these rules need that have no 09:30 or decision bar yet."""
        needed = {}
        for rule in rules:
            for ticker in (rule.ticker, RULE_TYPES[rule.rule].reference):
                if ticker is not None:
                    needed.setdefault(ticker, rule.decision_bar)
        return [t for t, bar in needed.items() if not {MARKET_OPEN, bar} <= set(self._today(t).index.time)]

    def _decide(self, entry, rules, missing, late):
        for ticker in missing:
            self._say(SKIP, f"SKIP {entry:%H:%M} {ticker} | no 09:30 or no {rules[0].decision_bar:%H:%M} bar", ticker)
        bars = {t: {stamp.time(): row for stamp, row in zip(frame.index, frame.to_dict("records"))}
                for t, frame in ((t, self._today(t)) for t in self.config.tickers + self.config.reference_tickers)}
        signals = [s for s in (evaluate(r, self.day[r.ticker], bars) for r in rules) if s is not None]
        if late:
            decisions = [Decision(s, MISSED) for s in signals if s.ticker not in self.book.traded]
            self._say(INFO, f"{entry:%H:%M} came too late to trade: {len(decisions)} signals missed")
        else:
            decisions = self.book.select(signals, self._enter)
        self.decisions += decisions
        for d in decisions:
            if not d.taken:
                score = "" if d.score is None else f" | score {d.score:.2f}"
                self._say(INFO if d.outcome == SHADOW else SKIP,
                          f"SKIP {entry:%H:%M} {self._words(d.signal)} | {d.outcome}{score}", d.signal.ticker)

    def _enter(self, signal) -> Optional[str]:
        """Sends the entry; the reason when it is refused, here or by the runner."""
        ticker, today = signal.ticker, self._today(signal.ticker)
        refusal = entry_refusal(signal.side, self.day[ticker], today["open"].iloc[0], today["low"].min())
        if refusal is not None:
            self._say(SYSTEM, f"NOT TRADED {self._words(signal)} | {refusal}", ticker)
            return refusal
        trade = PatternTrade(ticker, signal.spec.rule, signal.side, self._at(signal.spec.decision_bar),
                             signal.entry_price, signal.stop)
        self.trades[ticker], self.status[ticker] = trade, SENT  # before it is sent: the runner saves state() on the way
        refusal = self._send(ENTER, trade, "BUY" if signal.side == LONG else "SHORT", BAR_CLOSE, signal.entry_price,
                             self._words(signal))
        if refusal is None or refusal == ALREADY_SENT:
            return None
        del self.trades[ticker], self.status[ticker]
        return refusal

    # --- exits --------------------------------------------------------------------

    def _check_stop(self, ticker):
        """Over all bars since the entry: some may have come while the order was out, or late."""
        trade = self.trades.get(ticker)
        if trade is None or self.status[ticker] != OPEN:
            return
        today = self._today(ticker)
        for stamp, close in today["close"].items():
            if trade.on_bar(stamp, float(close)):
                self._exit(ticker)
                return

    def _close(self, ticker):
        self.trades[ticker].close_at(*self._latest(ticker))
        self._exit(ticker)

    def _latest(self, ticker):
        """(time, price) of the last bar; without one today, of the entry."""
        today, trade = self._today(ticker), self.trades[ticker]
        if today.empty:
            return trade.entry_time, trade.entry_price
        return today.index[-1], float(today["close"].iloc[-1])

    def _exit(self, ticker):
        """The exit of a trade that is over, at the latest price."""
        trade = self.trades[ticker]
        self.status[ticker] = CLOSING
        self._send(EXIT, trade, "SELL" if trade.side == LONG else "COVER",
                   STOP_ORDER if trade.exit_reason == "stop" else MOC, self._latest(ticker)[1],
                   f"{ticker} | {trade.rule} | {trade.exit_reason}")

    # --- helpers --------------------------------------------------------------------

    def _today(self, ticker):
        frame = self.context.bars[ticker]
        return frame[frame.index >= self._at(MARKET_OPEN)]

    def _at(self, clock) -> datetime:
        return ET.localize(datetime.combine(self.context.session, clock))

    @staticmethod
    def _words(signal):
        stop = "" if signal.stop is None else f" | stop {signal.stop:.2f}"
        return (f"{signal.ticker} | {signal.spec.rule} {'long' if signal.side == LONG else 'short'} "
                f"@ {signal.entry_price:.2f}{stop}")

    def _send(self, kind, trade, action, order, price, text):
        return self.sink(Intent(kind, f"{action} {text}", action, ticker=trade.ticker, setup=trade.rule, price=price,
                                order=order, side=trade.side, stop=trade.stop, entry_time=trade.entry_time))

    def _say(self, kind, message, ticker=None, level=logging.WARNING):
        self.sink(Intent(kind, message, ticker=ticker, level=level))
