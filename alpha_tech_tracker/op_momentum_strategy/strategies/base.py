"""What a strategy and its runner (`runner.py`) tell each other. The strategy decides; it knows no broker, order or file.

An ADD puts more money into an open position, once for each name. It is checked and refused like an ENTER, and given up when
it isn't filled within minutes; an EXIT ends it at once and closes all the shares.

The strategy gives its orders as `Intent`s (`wave_strategy/intents.py`) through `sink`, which the runner sets. An ENTER that
is refused comes back at once as the reason (a text), None means it was sent. What becomes of a sent order comes back
through `on_report`, after the call that sent it has returned. The runner makes one call at a time.

Restarts: the runner calls state() while orders are going out, also inside sink, so note an entry before giving it to sink.
After a restart the reports not yet taken come first, before today's bars are in context.bars; then the bars after the last
one the strategy finished. So the bar and the report being handled when it stopped come again. A second ENTER of the same key
(ticker, setup, entry time) is refused with ALREADY_SENT: the first one counts, so its slot is not for another signal. The
entry time has to be the same after a restart: the signal's, not the clock's.

An error in the strategy is alerted and the day goes on; the bar or report it was handling doesn't come again."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Callable, Mapping, Optional, Protocol, Tuple

FILLED = "filled"  # an entry: `shares` can be fewer than asked for
ENTRY_FAILED = "entry_failed"  # nothing filled
CLOSED = "closed"  # once filled: later than the EXIT when the order takes long
CLOSE_FAILED = "close_failed"  # the runner goes on trying; CLOSED follows when it succeeds
ADDED = "added"  # an ADD: `shares` more in the position, can be fewer than asked for
ADD_FAILED = "add_failed"  # nothing added, the position is as before
ALREADY_SENT = "this entry was already sent"  # sink's answer to a second ENTER of the same key, or ADD of the same name
REPORTS = (FILLED, ENTRY_FAILED, CLOSED, CLOSE_FAILED, ADDED, ADD_FAILED)


@dataclass(frozen=True)
class Universe:
    traded: Tuple[str, ...]
    read: Tuple[str, ...] = ()  # bars only, no orders
    history_days: int = 20  # calendar days of 5-min bars before today
    volume: bool = False  # the bars have a volume column

    def __post_init__(self):
        both = set(self.traded) & set(self.read)
        if both or len(set(self.traded)) < len(self.traded) or len(set(self.read)) < len(self.read):
            raise ValueError(f"a ticker is listed twice: {self.traded} / {self.read}")


@dataclass(frozen=True)
class SessionContext:
    """`bars` is the runner's own: {ticker: 5-min bars by start time}, growing during the day, up to the bar of the current
    on_bar call (a bar that comes late is put in its place, before newer ones). At start_session it ends with the previous
    session, and no orders can be given yet."""

    session: date
    close_time: time
    half_day: bool
    close_orders_at: time  # when to give the orders that close the day's positions
    bars: Mapping = field(repr=False)
    now: Callable[[], datetime] = field(repr=False)


@dataclass(frozen=True)
class Report:
    kind: str
    key: str  # ticker|setup|entry time, as in the runner's state
    ticker: str
    setup: str
    shares: int = 0
    price: Optional[float] = None  # the fill
    unconfirmed: bool = False  # more may have filled at the broker than the runner knows of: don't use the slot again
    name: Optional[str] = None  # of the addition

    def __post_init__(self):
        if self.kind not in REPORTS:
            raise ValueError(f"unknown report {self.kind!r}")


class Strategy(Protocol):
    sink: Callable

    def universe(self) -> Universe: ...

    def start_session(self, context: SessionContext): ...

    def on_bar(self, ticker: str, bar: Mapping):
        """A finished 5-min bar (time = its start). After a start during the session the day's earlier bars come first, late:
        compare with context.now()."""

    def on_time(self, now: datetime):
        """About once a second, from the start of the engine to the end of the session."""

    def on_report(self, report: Report): ...

    def state(self) -> dict:
        """All it needs to go on after a restart, for JSON."""

    def restore(self, state: dict):
        """A state() of the same session. Called after start_session and before the first on_bar, which then only gets the
        bars that came after it."""
