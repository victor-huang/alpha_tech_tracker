"""One day's selection: which of the signals become trades."""

from dataclasses import dataclass
from datetime import time
from typing import Callable, List, Mapping, Optional, Sequence

from .rules import RuleSpec, Signal, can_fire

TAKEN = "taken"
CAPPED = "no slot left"
SLOT_TAKEN = "the fourth slot is taken"
SAME_TRADE = "same trade as another rule"
TICKER_TRADED = "ticker already traded today"
SHADOW = "shadow rule"


@dataclass(frozen=True)
class Decision:
    signal: Signal
    outcome: str  # TAKEN, one of the reasons above, or the refusal's reason
    score: Optional[float] = None  # None: not a signal of its own

    @property
    def taken(self) -> bool:
        return self.outcome == TAKEN


class DailyBook:
    """At most `slots` trades a day: a slot is used once, also when its trade ends early. Entry times are offered in order;
    within one the best score goes first, ties in the config's order. The fourth slot is a book of its own with one slot. The signals of shadow rules are only reported: they
    are not entered, take no slot and don't stand in a live rule's way. One book per session; state() and restore() carry it
    over a restart."""

    def __init__(self, slots: int, ranks, traded: Optional[set] = None, capped: str = CAPPED):
        """traded: another book's, when a ticker has only one trade a day over both. capped: the reason when no slot is left."""
        self.slots = slots
        self.capped = capped
        self.ranks = ranks
        self.holders = set()  # tickers that use a slot
        self.traded = set() if traded is None else traded  # tickers done for the day

    @property
    def used(self) -> int:
        return len(self.holders)

    def state(self) -> dict:
        return {"holders": sorted(self.holders), "traded": sorted(self.traded)}

    def restore(self, state: dict):
        self.holders = set(state["holders"])
        self.traded.clear()
        self.traded.update(state["traded"])

    def select(self, signals: Sequence[Signal], enter: Callable[[Signal], Optional[str]]) -> List[Decision]:
        """The signals of one entry time, in the config's order. enter(signal) sends the entry and returns None, or why it
        was refused; a refused signal leaves its slot to the next one. While enter() runs, and when it raises, the ticker
        counts as entered."""
        own, decisions = [], []
        for signal in signals:
            if signal.spec.mode != "live":
                decisions.append(Decision(signal, SHADOW, self.ranks.score(signal.spec)))
            elif any(self._same_trade(signal, other) for other in own):
                decisions.append(Decision(signal, SAME_TRADE))
            else:
                own.append(signal)
        for signal in sorted(own, key=lambda s: -self.ranks.score(s.spec)):
            decisions.append(Decision(signal, self._offer(signal, enter), self.ranks.score(signal.spec)))
        return decisions

    def free_slot(self, ticker: str):
        """The ticker's sent entry failed, or its trade in the fourth slot is over: the slot can be used at a later entry time,
        the ticker stays done for the day. A second report of the same changes nothing."""
        self.holders.discard(ticker)

    def more_entries(self, rules: Sequence[RuleSpec], contexts: Mapping, after: time) -> bool:
        """Whether a live rule can still open a trade after this entry time. contexts: DayContext by ticker."""
        return self.used < self.slots and any(
            r.mode == "live" and r.entry > after and r.ticker not in self.traded and r.ticker in contexts
            and can_fire(r, contexts[r.ticker]) for r in rules)

    def _offer(self, signal, enter) -> str:
        if signal.ticker in self.traded:
            return TICKER_TRADED
        if self.used >= self.slots:
            return self.capped
        self.holders.add(signal.ticker)  # before sending: a crash on the way must not lead to a second order
        self.traded.add(signal.ticker)
        refusal = enter(signal)
        if refusal is None:
            return TAKEN
        self.holders.discard(signal.ticker)
        self.traded.discard(signal.ticker)
        return refusal

    @staticmethod
    def _same_trade(a, b) -> bool:
        return (a.ticker, a.side, a.entry_price, a.stop) == (b.ticker, b.side, b.entry_price, b.stop)
