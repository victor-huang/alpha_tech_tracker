"""Adding money to positions that are already open: which ones, and how much. Knows no strategy rules, brokers or orders.

Two sources: `idle`, the part of the capital no slot has used today, and `backup`, money on top of the capital. A slot stays
used for the day, also when its trade has been stopped or was only partly filled."""

from dataclasses import dataclass, field
from datetime import time
from math import inf
from typing import List, Optional, Sequence

IDLE, BACKUP = "idle", "backup"
SOURCES = (IDLE, BACKUP)
ALL_OPEN, JUST_OPENED = "all_open", "just_opened"
INTO = (ALL_OPEN, JUST_OPENED)


@dataclass(frozen=True)
class AdditionRule:
    name: str
    source: str
    trades: int  # entries filled today, stopped ones included: exactly this many
    no_more_entries: bool = False  # wait until nothing else can be entered today; idle money always has to
    latest: Optional[time] = None  # the last entry time that can trigger it
    share: float = 1.0  # idle: this part of the idle money, split evenly
    multiple: float = 1.0  # backup: money added, in multiples of what the position cost at its entry
    into: str = ALL_OPEN
    mode: str = "live"


@dataclass(frozen=True)
class Position:
    """An open position that may be enlarged. Leave out those known to refuse it (a restricted short)."""

    ticker: str
    cost: float  # at its entry, without additions
    entry: time  # its entry time
    added: float = 0.0


@dataclass(frozen=True)
class Addition:
    rule: AdditionRule
    ticker: str
    money: float

    def shares(self, price: float) -> int:
        """Whole shares, rounded down; can be 0. The margin keeps 3 x 33.1 of money at 33.1 from giving 2."""
        return int(self.money / price + 1e-9)


@dataclass
class Additions:
    """One day's additions. decide() is called at every entry time, once all its orders have ended, also when nothing was
    entered. A rule runs once a day: it counts as done before its orders are sent, so a restart doesn't send them again."""

    rules: Sequence[AdditionRule]
    capital: float
    slots: int
    backup_capital: float = 0.0
    max_position: float = 2.0  # one position, in slots, with everything added to it
    done: set = field(default_factory=set)
    used: dict = field(default_factory=lambda: {IDLE: 0.0, BACKUP: 0.0})

    def decide(self, now: time, trades: int, more_entries: bool, positions: Sequence[Position]) -> List[Addition]:
        """now: the scheduled entry time, not the clock; trades: entries filled today; more_entries: whether another one is still possible. The
        additions of shadow rules are returned too, sized as if each were the only rule: they use no money.
        Save state() together with what this returns, before the first order."""
        tickers = [p.ticker for p in positions]
        if len(set(tickers)) < len(tickers) or not all(0 < p.cost < inf and 0 <= p.added < inf for p in positions):
            raise ValueError(f"each position once, with its cost: {positions}")
        out, added = [], {p.ticker: p.added for p in positions}
        for rule in self.rules:
            if rule.mode == "off" or rule.name in self.done or not self._met(rule, now, trades, more_entries):
                continue
            self.done.add(rule.name)
            live = rule.mode == "live"
            left = self._money(rule.source, trades) - (self.used[rule.source] if live else 0.0)
            into = [p for p in positions if rule.into == ALL_OPEN or p.entry == now]
            amounts = self._amounts(rule, into, left, added if live else {})
            for position, money in zip(into, amounts):
                if money <= 0:
                    continue
                out.append(Addition(rule, position.ticker, money))
                if live:
                    self.used[rule.source] += money
                    added[position.ticker] += money
        return out

    def state(self) -> dict:
        return {"done": sorted(self.done), "used": dict(self.used)}

    def restore(self, state: dict):
        self.done, self.used = set(state["done"]), dict(state["used"])

    @property
    def _slot_money(self):
        return self.capital / self.slots

    @staticmethod
    def _met(rule, now, trades, more_entries):
        return (trades == rule.trades and not (rule.no_more_entries and more_entries)
                and (rule.latest is None or now <= rule.latest))

    def _money(self, source, trades):
        return max(self.slots - trades, 0) * self._slot_money if source == IDLE else self.backup_capital

    def _amounts(self, rule, positions, left, added):
        if not positions or left <= 0:
            return [0.0] * len(positions)
        if rule.source == IDLE:
            wanted = [left * rule.share / len(positions)] * len(positions)
        else:
            wanted = [p.cost * rule.multiple for p in positions]
        room = [self.max_position * self._slot_money - p.cost - added.get(p.ticker, 0.0) for p in positions]
        wanted = [max(min(w, r), 0.0) for w, r in zip(wanted, room)]
        short = min(1.0, left / sum(wanted)) if sum(wanted) else 0.0  # too little money: the same smaller part for each
        return [w * short for w in wanted]
