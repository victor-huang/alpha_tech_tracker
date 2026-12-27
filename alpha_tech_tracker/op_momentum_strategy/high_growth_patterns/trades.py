"""An open trade of the book: a stop that only a 5-min close can hit, else held to its exit time or the close."""

from dataclasses import asdict, dataclass
from datetime import datetime, time, timedelta
from typing import Optional

from ..wave_strategy.session import BAR_MINUTES

STOP, CLOSE, TIME = "stop", "close", "time"
LAST_STOP_BAR = time(15, 40)  # after its close the position is already on its way out: the closing order goes at 15:48


@dataclass
class PatternTrade:
    ticker: str
    rule: str
    side: int
    entry_time: datetime  # start of the decision bar
    entry_price: float
    stop: Optional[float] = None
    last_stop_bar: Optional[time] = LAST_STOP_BAR  # stops are not checked on bars that start later; None: until the close
    exit_at: Optional[time] = None  # over at the close of the bar that ends then; None: held to the close
    exit_time: Optional[datetime] = None  # start of the bar at whose close it ended
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None

    @property
    def is_open(self) -> bool:
        return self.exit_reason is None

    def on_bar(self, bar_time: datetime, close: float) -> bool:
        """True when this bar closes beyond the stop or is the last one before the exit time: the trade is over, at its close."""
        if not self.is_open or bar_time <= self.entry_time:
            return False
        if self._beyond_stop(bar_time, close):
            self._end(bar_time, close, STOP)
            return True
        if self.exit_at is not None and (bar_time + timedelta(minutes=BAR_MINUTES)).time() >= self.exit_at:
            self._end(bar_time, close, TIME)
            return True
        return False

    def _beyond_stop(self, bar_time, close) -> bool:
        if self.stop is None:
            return False
        if self.last_stop_bar is not None and bar_time.time() > self.last_stop_bar:
            return False
        return self.side * (close - self.stop) < 0

    def close_at(self, bar_time: datetime, price: float, reason: str = CLOSE):
        if self.is_open:
            self._end(bar_time, price, reason)

    def _end(self, bar_time, price, reason):
        self.exit_time, self.exit_price, self.exit_reason = bar_time, price, reason

    def to_dict(self) -> dict:
        d = asdict(self)
        for name in ("entry_time", "exit_time", "last_stop_bar", "exit_at"):
            d[name] = d[name].isoformat() if d[name] is not None else None
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "PatternTrade":
        d = dict(d)
        for name in ("entry_time", "exit_time"):
            d[name] = datetime.fromisoformat(d[name]) if d[name] else None
        d["last_stop_bar"] = time.fromisoformat(d["last_stop_bar"]) if d["last_stop_bar"] else None
        d["exit_at"] = time.fromisoformat(d["exit_at"]) if d.get("exit_at") else None
        return cls(**d)
