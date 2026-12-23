"""One day's selection: which of the signals become trades."""

from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence

from .rules import Signal

TAKEN = "taken"
CAPPED = "no slot left"
SAME_TRADE = "same trade as another rule"
TICKER_TRADED = "ticker already traded today"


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
    within one the best score goes first, ties in the config's order."""

    def __init__(self, slots: int, ranks):
        self.slots = slots
        self.ranks = ranks
        self.used = 0
        self.traded = set()

    def select(self, signals: Sequence[Signal], enter: Callable[[Signal], Optional[str]]) -> List[Decision]:
        """The signals of one entry time, in the config's order. enter(signal) sends the entry and returns None, or why it
        was refused; a refused signal leaves its slot to the next one."""
        own, decisions = [], []
        for signal in signals:
            if any(self._same_trade(signal, other) for other in own):
                decisions.append(Decision(signal, SAME_TRADE))
            else:
                own.append(signal)
        for signal in sorted(own, key=lambda s: -self.ranks.score(s.spec)):
            decisions.append(Decision(signal, self._offer(signal, enter), self.ranks.score(signal.spec)))
        return decisions

    def free_slot(self):
        """A sent entry that failed: its slot can be used at a later entry time, its ticker stays done for the day."""
        self.used -= 1

    def _offer(self, signal, enter) -> str:
        if signal.ticker in self.traded:
            return TICKER_TRADED
        if self.used >= self.slots:
            return CAPPED
        refusal = enter(signal)
        if refusal is not None:
            return refusal
        self.used += 1
        self.traded.add(signal.ticker)
        return TAKEN

    @staticmethod
    def _same_trade(a, b) -> bool:
        return (a.ticker, a.side, a.entry_price, a.stop) == (b.ticker, b.side, b.entry_price, b.stop)
