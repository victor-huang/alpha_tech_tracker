"""The book as a strategy for the shared runner (`strategies/runner.py`; the contract is in `strategies/base.py`): what it
knows before the open, when an entry time is decided, and what becomes of its trades.

Once the orders of an entry time have ended, the config's additions to open positions are decided (`strategies/additions.py`).

An entry time is decided once every ticker that has a rule then (and the ticker such a rule reads) has its bars, or 30 seconds
after the bar's end with those that have. Later than a minute after that, as after a restart, it is only reported as missed.

The fourth slot (config: `fourth_slot`) has rules and entry times of its own. It never holds up the book or changes what the
book does: it is decided after it, additions don't count its trades or add to them, and a ticker the book has traded is not for
it. It has one position at a time; when that is closed, a rule with a later entry time can have the slot."""

import logging
from dataclasses import replace
from datetime import datetime, time, timedelta
from typing import Optional

import pandas as pd

from ..strategies.additions import Additions, Position
from ..strategies.base import ADDED, ALREADY_SENT, CLOSED, ENTRY_FAILED, FILLED, Universe
from ..strategies.checks import entry_refusal
from ..strategies.daily_context import daily_bars, day_context, last_sessions
from ..wave_strategy.intents import ADD, BAR_CLOSE, ENTER, EXIT, INFO, MOC, SKIP, SYSTEM, Intent
from ..wave_strategy.intents import STOP as STOP_ORDER
from ..wave_strategy.session import BAR_MINUTES, ET, MARKET_OPEN
from .book import SHADOW, SLOT_TAKEN, DailyBook, Decision
from .config import BookConfig
from .ranks import FixedRanks
from .rules import LONG, RULE_TYPES, can_fire, evaluate, inputs
from .trades import CLOSE, STOP, TIME, PatternTrade

logger = logging.getLogger(__name__)

HISTORY_DAYS = 110  # calendar days: more than the 61 sessions the moving-average stage needs, with a data gap or two
BAR_WAIT = timedelta(seconds=30)  # after the end of the bar an entry or an exit is decided on, for one that hasn't come
MAX_LATE = timedelta(seconds=60)  # after that wait
MAX_CLOSE_DIFFERENCE = 0.01  # between the last 5-min bar's close and the official one, from the closing auction
MISSED = "missed: too late"
ADD_WITHIN = timedelta(minutes=5)  # of the entry time; the prices have moved on after that
SENT, OPEN, CLOSING, DONE = "sent", "open", "closing", "done"  # what became of a trade's orders


class _Part:
    """The book, or the fourth slot: its rules, its slots and the entry times it has decided."""

    def __init__(self, rules, book):
        self.rules = rules
        self.book = book
        self.entry_times = sorted({r.entry for r in rules})
        self.decided = set()

    def state(self) -> dict:
        return {"book": self.book.state(), "decided": sorted(t.isoformat() for t in self.decided)}

    def restore(self, state: dict):
        self.book.restore(state["book"])
        self.decided = {time.fromisoformat(t) for t in state["decided"]}


class HighGrowthTickerPatternsStrategy:
    sink = None  # set by the runner

    def __init__(self, config: BookConfig, official_closes=None, journal=None):
        """The bars have to be split-adjusted as of the session, and so do official_closes(tickers, day) -> {ticker: close},
        with which the history's last session is checked. journal(row) takes one dict for each rule at its entry time, also
        when it didn't fire, and for each addition (journal.py)."""
        self.config = config
        self.journal = journal
        self.official_closes = official_closes
        self.fourth_keys = {r.key for r in config.fourth_slot_rules}  # also of a slot that is off

    @property
    def book(self) -> DailyBook:
        return self.main.book

    @property
    def decided(self) -> set:
        """The book's entry times that are decided."""
        return self.main.decided

    def _in_fourth(self, ticker) -> bool:
        return f"{ticker}:{self.trades[ticker].rule}" in self.fourth_keys

    # --- the runner's calls -----------------------------------------------------

    def universe(self) -> Universe:
        return Universe(self.config.tickers, self.config.reference_tickers, HISTORY_DAYS,
                        volume=any(RULE_TYPES[r.rule].whole_day for r in self.config.active_rules))

    def start_session(self, context):
        self.context = context
        self.started = context.now()
        self.main = _Part(self.config.book_rules, DailyBook(self.config.slots, FixedRanks()))
        self.fourth = _Part(self.config.fourth_rules, DailyBook(1, FixedRanks(), self.main.book.traded, SLOT_TAKEN))
        self.decisions = []  # since the start of the engine
        self.trades = {}  # ticker -> PatternTrade
        self.status = {}  # ticker -> SENT, OPEN, CLOSING or DONE
        self.additions = Additions(self.config.additions, self.config.capital, self.config.slots, self.config.backup_capital,
                                   self.config.max_position)
        self.added_for = set()  # the entry times whose additions are decided
        self.fills = {}  # ticker -> (shares, price) of the entry
        self.grown = {}  # ticker -> money added to it
        self.pending = []  # additions decided but not sent yet
        self.added = []  # all additions of the day, shadow ones too, with what became of them
        self.day = {t: self._day_context(t) for t in self.config.tickers}
        self._check_closes()
        self._report_blocked()

    def on_bar(self, ticker, bar):
        self._check_stop(ticker)
        self._decide_due(bar["time"])

    def on_time(self, now):
        self._decide_due()
        self._add_due(now)
        for ticker, status in list(self.status.items()):
            if status != OPEN:
                continue
            if not self.trades[ticker].is_open:  # an exit that was not sent, or not finished, before a restart
                self._exit(ticker)
            elif self._closing_due(ticker, now):
                self._close(ticker)
            elif self._overdue(ticker, now):  # its last bar hasn't come
                self._close(ticker, TIME)

    def on_report(self, report):
        trade = self.trades.get(report.ticker)
        if trade is None or trade.rule != report.setup:
            raise ValueError(f"a report on a trade that was never sent: {report}")
        status = self.status[report.ticker]
        if report.kind == FILLED and status == SENT:
            self.status[report.ticker] = OPEN
            self.fills[report.ticker] = (report.shares, report.price)
            self._check_stop(report.ticker)  # bars that closed while the order was out
        elif report.kind == ENTRY_FAILED and status == SENT:
            self.status[report.ticker] = DONE
            if not report.unconfirmed:
                (self.fourth if self._in_fourth(report.ticker) else self.main).book.free_slot(report.ticker)
        elif report.kind == CLOSED:
            self.status[report.ticker] = DONE
            self.fourth.book.free_slot(report.ticker)  # nothing for a trade of the book, whose slots are used once a day
        elif report.kind == ADDED:
            for row in self.added:
                if (row["ticker"], row["name"]) == (report.ticker, report.name):
                    row.update(filled=report.shares, fill_price=report.price)
        # CLOSE_FAILED: the runner goes on trying

    def state(self) -> dict:
        return {**self.main.state(), "fourth": self.fourth.state(),
                "trades": {ticker: trade.to_dict() for ticker, trade in self.trades.items()}, "status": dict(self.status),
                "fills": dict(self.fills), "grown": dict(self.grown), "additions": self.additions.state(),
                "added_for": sorted(t.isoformat() for t in self.added_for), "pending": list(self.pending),
                "added": [dict(row) for row in self.added]}

    def restore(self, state: dict):
        self.main.restore(state)
        if "fourth" in state:  # not in a state from before there was one
            self.fourth.restore(state["fourth"])
        self.trades = {ticker: PatternTrade.from_dict(d) for ticker, d in state["trades"].items()}
        self.fills = {ticker: tuple(fill) for ticker, fill in state["fills"].items()}
        self.grown, self.pending, self.added = dict(state["grown"]), list(state["pending"]), list(state["added"])
        self.additions.restore(state["additions"])
        self.added_for = {time.fromisoformat(t) for t in state["added_for"]}
        # an exit without its report may never have been sent: it is given again, and the runner knows if it was
        self.status = {ticker: OPEN if status == CLOSING else status for ticker, status in state["status"].items()}

    # --- before the open --------------------------------------------------------

    def _day_context(self, ticker):
        frame = self.context.bars[ticker]
        sessions = {pd.Timestamp(day): bars for day, bars in frame.groupby(frame.index.date)} if len(frame) else {}
        return day_context(ticker, daily_bars(sessions), self.context.session)

    def _check_closes(self):
        """A ticker whose prior close is not the official one isn't traded: its history may miss a split or bars."""
        tickers = [t for t, ctx in self.day.items() if ctx.tradable]
        if self.official_closes is None or not tickers:
            return
        day = last_sessions(self.context.session, 1)[0]
        try:
            official = self.official_closes(tickers, day)
        except Exception as exc:
            self._say(SYSTEM, f"the prior closes were not checked, no official ones ({type(exc).__name__})")
            return
        unknown = [t for t in tickers if not official.get(t)]
        if unknown:
            self._say(SYSTEM, "the prior close was not checked, no official one: " + ", ".join(unknown))
        for ticker in set(tickers) - set(unknown):
            ours = self.day[ticker].prior_close
            if abs(ours / official[ticker] - 1) > MAX_CLOSE_DIFFERENCE:
                self.day[ticker] = replace(self.day[ticker], tradable=False, skip_reason=(
                    f"prior close {ours:.2f}, officially {official[ticker]:.2f}"))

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
        for part in (self.main, self.fourth):
            self._decide_part(part, bar_time)

    def _decide_part(self, part, bar_time):
        """The entry times in order: a later one waits for the one before it. bar_time: of the bar that has just come. After a
        start during the session the day's bars come one after the other: an entry time waits for its own."""
        for entry in part.entry_times:
            if entry in part.decided:
                continue
            if part is self.fourth and any(t <= entry and t not in self.main.decided for t in self.main.entry_times):
                return  # the book first: they may want the same ticker
            now, ends = self.context.now(), self._at(entry)
            if bar_time is not None and bar_time < ends - timedelta(minutes=BAR_MINUTES):
                return
            rules = [r for r in part.rules if r.entry == entry and can_fire(r, self.day[r.ticker])]
            missing = self._missing(rules)
            if now < ends or (missing and now < ends + BAR_WAIT):
                return
            late = now >= ends + BAR_WAIT + MAX_LATE or self.started >= ends + BAR_WAIT
            self._decide(part, entry, rules, missing, late)
            part.decided.add(entry)

    def _missing(self, rules):
        """The tickers these rules need that have no 09:30 or decision bar yet."""
        needed = {}
        for rule in rules:
            for ticker in (rule.ticker, RULE_TYPES[rule.rule].reference):
                if ticker is not None:
                    needed.setdefault(ticker, rule.decision_bar)
        return [t for t, bar in needed.items() if not {MARKET_OPEN, bar} <= set(self._today(t).index.time)]

    def _decide(self, part, entry, rules, missing, late):
        for ticker in missing:
            self._say(SKIP, f"SKIP {entry:%H:%M} {ticker} | no 09:30 or no {rules[0].decision_bar:%H:%M} bar", ticker)
        bars = {t: {stamp.time(): row for stamp, row in zip(frame.index, frame.to_dict("records"))}
                for t, frame in ((t, self._today(t)) for t in self.config.tickers + self.config.reference_tickers)}
        signals = [s for s in (evaluate(r, self.day[r.ticker], bars) for r in rules) if s is not None]
        if late:
            decisions = [Decision(s, MISSED) for s in signals if s.ticker not in part.book.traded]
            self._say(INFO, f"{entry:%H:%M}{' fourth slot' if part is self.fourth else ''} came too late to trade: {len(decisions)} signals missed")
        else:
            decisions = part.book.select(signals, self._enter)
        self.decisions += decisions
        self._write_down(part, entry, bars, missing, decisions)
        for d in decisions:
            if not d.taken:
                score = "" if d.score is None else f" | score {d.score:.2f}"
                self._say(INFO if d.outcome == SHADOW else SKIP,
                          f"SKIP {entry:%H:%M} {self._words(d.signal)} | {d.outcome}{score}", d.signal.ticker)

    def _write_down(self, part, entry, bars, missing, decisions):
        """One row for each rule of this entry time. Whatever goes wrong here must not keep the book from trading."""
        if self.journal is None:
            return
        done = {d.signal.key: d for d in decisions}
        for rule in (r for r in part.rules if r.entry == entry):
            try:
                ctx, d = self.day[rule.ticker], done.get(rule.key)
                row = dict(entry=f"{entry:%H:%M}", kind="rule", name=rule.key, ticker=rule.ticker, mode=rule.mode)
                if d is not None:
                    row.update(outcome=d.outcome, side=d.signal.side, stop=d.signal.stop, score=d.score)
                elif not ctx.tradable:
                    row["outcome"] = f"not traded: {ctx.skip_reason}"
                elif not can_fire(rule, ctx):
                    row["outcome"] = f"stage unknown: {ctx.stage_unknown}" if ctx.stage_unknown else "other stage"
                elif {rule.ticker, RULE_TYPES[rule.rule].reference} & set(missing):
                    row["outcome"] = "no bar"
                else:
                    row["outcome"] = "no signal"
                self.journal({**row, **inputs(rule, ctx, bars)})
            except Exception:
                logger.exception("the decision log has no row for %s", rule.key)

    def _write_down_addition(self, row):
        self.added.append(row)
        if self.journal is None:
            return
        try:
            self.journal(dict(entry=row["entry"], kind="addition", name=row["name"], ticker=row["ticker"], mode=row["mode"],
                              outcome=row["outcome"], side=self.trades[row["ticker"]].side, price=row["price"],
                              money=row["money"], shares=row["shares"]))
        except Exception:
            logger.exception("the decision log has no row for %s %s", row["name"], row["ticker"])

    def _enter(self, signal) -> Optional[str]:
        """Sends the entry; the reason when it is refused, here or by the runner."""
        ticker, today = signal.ticker, self._today(signal.ticker)
        refusal = entry_refusal(signal.side, self.day[ticker], today["open"].iloc[0], today["low"].min())
        if refusal is not None:
            self._say(SYSTEM, f"NOT TRADED {self._words(signal)} | {refusal}", ticker)
            return refusal
        trade = PatternTrade(ticker, signal.spec.rule, signal.side, self._at(signal.spec.decision_bar),
                             signal.entry_price, signal.stop, exit_at=signal.spec.exit)
        self.trades[ticker], self.status[ticker] = trade, SENT  # before it is sent: the runner saves state() on the way
        refusal = self._send(ENTER, trade, "BUY" if signal.side == LONG else "SHORT", BAR_CLOSE, signal.entry_price,
                             self._words(signal))
        if refusal is None or refusal == ALREADY_SENT:
            return None
        del self.trades[ticker], self.status[ticker]
        return refusal

    # --- more money into open positions -----------------------------------------------

    def _add_due(self, now):
        """The entry times in order, each once none of the day's entries is out any more."""
        for entry in self.main.entry_times:
            if entry in self.added_for:
                continue
            ends = self._at(entry)
            if entry not in self.decided:
                break
            if now < ends + ADD_WITHIN:
                last_bar = ends - timedelta(minutes=BAR_MINUTES)
                status_of = {t: status for t, status in self.status.items() if not self._in_fourth(t)}
                behind = {t for t, status in status_of.items() if status == OPEN
                          and (self._today(t).empty or self._latest(t)[0] < last_bar)}
                if SENT in status_of.values() or (behind and now < ends + BAR_WAIT):
                    break
                self._decide_additions(entry, behind)
            self.added_for.add(entry)
        while self.pending:
            row = self.pending[0]
            row["outcome"] = self._send_addition(row, now) or "sent"
            self.pending.pop(0)
            self._write_down_addition(row)
            if row["outcome"] != "sent":
                self._say(SKIP, f"SKIP {row['entry']} {row['ticker']} | {row['name']} | {row['outcome']}", row["ticker"])

    def _decide_additions(self, entry, behind):
        """behind: positions whose price and stop aren't known at this entry time."""
        positions = []
        for ticker, trade in self.trades.items():
            if self._in_fourth(ticker) or self.status[ticker] != OPEN or not trade.is_open or ticker in behind:
                continue
            today, (shares, price) = self._today(ticker), self.fills[ticker]
            if entry_refusal(trade.side, self.day[ticker], today["open"].iloc[0], today["low"].min()) is None:
                positions.append(Position(ticker, shares * price, (trade.entry_time + timedelta(minutes=BAR_MINUTES)).time(),
                                          self.grown.get(ticker, 0.0)))
        more = self.book.more_entries(self.main.rules, self.day, entry)
        filled = sum(not self._in_fourth(t) for t in self.fills)
        for a in self.additions.decide(entry, filled, more, positions):
            price = self._latest(a.ticker)[1]
            row = dict(entry=f"{entry:%H:%M}", name=a.rule.name, mode=a.rule.mode, ticker=a.ticker, money=a.money, price=price,
                       shares=a.shares(price))
            if a.rule.mode == "live":
                self.grown[a.ticker] = self.grown.get(a.ticker, 0.0) + a.money
                self.pending.append(row)
            else:
                self._write_down_addition(dict(row, outcome=SHADOW))
                self._say(INFO, f"SHADOW {row['entry']} {a.ticker} | {a.rule.name} | ${a.money:,.0f} at {price:.2f}", a.ticker)

    def _send_addition(self, row, now) -> Optional[str]:
        ticker, trade = row["ticker"], self.trades[row["ticker"]]
        if self.status[ticker] != OPEN or not trade.is_open:
            return "the position is closed"
        if now >= self._at(time.fromisoformat(row["entry"])) + ADD_WITHIN:
            return MISSED
        action = "BUY" if trade.side == LONG else "SHORT"
        refusal = self.sink(Intent(
            ADD, f"ADD {action} {ticker} | {trade.rule} | {row['name']} ${row['money']:,.0f}", action, ticker=ticker,
            setup=trade.rule, price=row["price"], order=BAR_CLOSE, side=trade.side, entry_time=trade.entry_time,
            money=row["money"], name=row["name"]))
        return None if refusal == ALREADY_SENT else refusal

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

    def _overdue(self, ticker, now) -> bool:
        exit_at = self.trades[ticker].exit_at
        return exit_at is not None and now >= self._at(exit_at) + BAR_WAIT

    def _closing_due(self, ticker, now) -> bool:
        """From the closing-order time on, once the ticker's last bar that ended by then is in, or BAR_WAIT later without it: the
        clock is often ahead of the bar by a second, and the exit would get the price of five minutes before."""
        due = self._at(self.context.close_orders_at)
        if now < due:
            return False
        last_bar = due - timedelta(minutes=due.minute % BAR_MINUTES + BAR_MINUTES)
        return now >= due + BAR_WAIT or self._latest(ticker)[0] >= last_bar

    def _close(self, ticker, reason=CLOSE):
        self.trades[ticker].close_at(*self._latest(ticker), reason)
        self._exit(ticker)

    def _latest(self, ticker):
        """(time, price) of the last bar; without one today, of the entry."""
        today, trade = self._today(ticker), self.trades[ticker]
        if today.empty:
            return trade.entry_time, trade.entry_price
        return today.index[-1], float(today["close"].iloc[-1])

    def _exit(self, ticker):
        """The exit of a trade that is over, at the latest price. MOC is worked until the close, so an exit during the session goes
        out like any other order."""
        trade = self.trades[ticker]
        self.status[ticker] = CLOSING
        self._send(EXIT, trade, "SELL" if trade.side == LONG else "COVER",
                   {STOP: STOP_ORDER, TIME: BAR_CLOSE}.get(trade.exit_reason, MOC), self._latest(ticker)[1],
                   f"{ticker} | {trade.rule} | {trade.exit_reason}")

    # --- helpers --------------------------------------------------------------------

    def _today(self, ticker):
        frame = self.context.bars[ticker]
        return frame[frame.index >= self._at(MARKET_OPEN)]

    def _at(self, clock) -> datetime:
        return ET.localize(datetime.combine(self.context.session, clock))

    def _words(self, signal):
        stop = "" if signal.stop is None else f" | stop {signal.stop:.2f}"
        return (f"{signal.ticker} | {signal.spec.rule} {'long' if signal.side == LONG else 'short'} "
                f"@ {signal.entry_price:.2f}{stop}{' | fourth slot' if signal.key in self.fourth_keys else ''}")

    def _send(self, kind, trade, action, order, price, text):
        return self.sink(Intent(kind, f"{action} {text}", action, ticker=trade.ticker, setup=trade.rule, price=price,
                                order=order, side=trade.side, stop=trade.stop, entry_time=trade.entry_time))

    def _say(self, kind, message, ticker=None, level=logging.WARNING):
        self.sink(Intent(kind, message, ticker=ticker, level=level))
