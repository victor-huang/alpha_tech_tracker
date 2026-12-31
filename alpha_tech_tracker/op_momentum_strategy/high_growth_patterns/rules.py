"""The entry rules, one pure function per rule type. They see a ticker's prior-session values and the session's 5-min bars
by start time ({ticker: {time: bar}}, a bar being a mapping with open / high / low / close), and read only the 09:30 bar and
the decision bar, the one that ends at the rule's entry time; a `whole_day` rule also the bars in between, with their volume."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from math import isfinite
from typing import Callable, Dict, Mapping, Optional

from ..strategies.daily_context import MIN_BAR_SHARE, DayContext, stage_name
from ..wave_strategy.session import BAR_MINUTES, MARKET_OPEN

LONG, SHORT = 1, -1
SIDES = {"both": (LONG, SHORT), "long": (LONG,), "short": (SHORT,)}


@dataclass(frozen=True)
class RuleSpec:
    """One ticker's rule, as configured."""

    ticker: str
    rule: str
    entry: time  # when the decision bar has ended
    side: str = "both"
    stage: str = "all"  # or "up" / "down": the moving-average stage the ticker has to be in
    params: Mapping[str, float] = field(default_factory=dict)
    stop_adr: Optional[float] = None  # stop distance in ADR; None = no stop
    exit: Optional[time] = None  # closed when the bar that ends then has ended; None = held to the close
    rank: float = 0.0
    mode: str = "live"

    @property
    def key(self) -> str:
        return f"{self.ticker}:{self.rule}"

    @property
    def decision_bar(self) -> time:
        return (datetime.combine(date.min, self.entry) - timedelta(minutes=BAR_MINUTES)).time()


@dataclass(frozen=True)
class Signal:
    spec: RuleSpec
    side: int
    entry_price: float  # the decision bar's close
    stop: Optional[float]

    @property
    def ticker(self) -> str:
        return self.spec.ticker

    @property
    def key(self) -> str:
        return self.spec.key


@dataclass(frozen=True)
class RuleType:
    decide: Callable
    params: tuple
    distance: Callable  # how far the day is past the rule's cutoff, in the cutoff's unit; negative: not reached
    reference: Optional[str] = None  # another ticker whose bars it reads
    long_only: bool = False
    short_only: bool = False
    whole_day: bool = False  # reads all bars up to the decision, and their volume


RULE_TYPES: Dict[str, RuleType] = {}


def rule_type(name, *params, distance, reference=None, long_only=False, short_only=False, whole_day=False):
    def register(decide):
        RULE_TYPES[name] = RuleType(decide, params, distance, reference, long_only, short_only, whole_day)
        return decide
    return register


def _sign(x) -> int:
    return int(x > 0) - int(x < 0)


def _minutes(t) -> int:
    """Since the open."""
    return (t.hour - MARKET_OPEN.hour) * 60 + t.minute - MARKET_OPEN.minute


class _View:
    """What a rule may look at."""

    def __init__(self, spec, ctx, bars):
        own = bars.get(spec.ticker, {})
        reference = RULE_TYPES[spec.rule].reference
        other = bars.get(reference, {})
        self.ctx = ctx
        self.first, self.last = own.get(MARKET_OPEN), own.get(spec.decision_bar)
        self.reference_first, self.reference_last = other.get(MARKET_OPEN), other.get(spec.decision_bar)
        needed = [self.first, self.last]
        if reference is not None:
            needed += [self.reference_first, self.reference_last]
        self.complete = all(bar is not None for bar in needed)
        if RULE_TYPES[spec.rule].whole_day:
            self.bars = [bar for start, bar in own.items() if start <= spec.decision_bar]
            expected = _minutes(spec.entry) // BAR_MINUTES
            self.complete = (self.complete and len(self.bars) >= MIN_BAR_SHARE * expected
                             and all(isfinite(bar.get("volume", float("nan"))) for bar in self.bars)
                             and sum(bar["volume"] for bar in self.bars) > 0)

    @property
    def gap(self):
        return (self.first["open"] - self.ctx.prior_close) / self.ctx.adr

    @property
    def prior_move(self):
        return (self.ctx.prior_close - self.ctx.prior_open) / self.ctx.prior_adr

    @property
    def prior_share(self):
        """Where the prior session closed in its range: 0 = at the low."""
        return (self.ctx.prior_close - self.ctx.prior_low) / max(self.ctx.prior_high - self.ctx.prior_low, 1e-9)

    @property
    def move(self):
        return self.last["close"] - self.first["open"]

    @property
    def vwap_distance(self):
        """The price against the day's VWAP, in ADR."""
        volume = sum(bar["volume"] for bar in self.bars)
        vwap = sum((bar["high"] + bar["low"] + bar["close"]) / 3 * bar["volume"] for bar in self.bars) / volume
        return (self.last["close"] - vwap) / self.ctx.adr

    @property
    def reference_move(self):
        return self.reference_last["close"] - self.reference_first["open"]


def _past_gap(v, gap_adr):
    return abs(v.gap) - gap_adr


def _smaller_move(v):
    """In %: of the ticker and QQQ, the one closer to changing its sign."""
    return min(abs(v.move) / v.first["open"], abs(v.reference_move) / v.reference_first["open"]) * 100


@rule_type("gap_fade", "gap_adr", distance=_past_gap)
def _gap_fade(v, gap_adr):
    return -_sign(v.gap) if abs(v.gap) > gap_adr else 0


@rule_type("gap_down_bounce", "gap_adr", distance=lambda v, gap_adr: -v.gap - gap_adr, long_only=True)
def _gap_down_bounce(v, gap_adr):
    return LONG if v.gap < -gap_adr and v.first["close"] > v.first["open"] else 0


@rule_type("prior_big_fade", "move_adr", distance=lambda v, move_adr: abs(v.prior_move) - move_adr)
def _prior_big_fade(v, move_adr):
    return -_sign(v.prior_move) if abs(v.prior_move) > move_adr else 0


@rule_type("prior_weak_close_buy", "range_share", distance=lambda v, range_share: range_share - v.prior_share, long_only=True)
def _prior_weak_close_buy(v, range_share):
    return LONG if v.prior_share < range_share else 0


@rule_type("qqq_agree_long", distance=_smaller_move, reference="QQQ", long_only=True)
def _qqq_agree_long(v):
    return LONG if v.move > 0 and v.reference_move > 0 else 0


@rule_type("qqq_catchup_long", distance=_smaller_move, reference="QQQ", long_only=True)
def _qqq_catchup_long(v):
    return LONG if v.move < 0 and v.reference_move > 0 else 0


@rule_type("gap_follow", "gap_adr", distance=_past_gap)
def _gap_follow(v, gap_adr):
    side = _sign(v.gap)
    return side if abs(v.gap) > gap_adr and _sign(v.move) == side else 0


@rule_type("gap_trend_agree", "gap_adr", distance=_past_gap)
def _gap_trend_agree(v, gap_adr):
    side = _gap_follow(v, gap_adr)
    return side if side == _sign(v.ctx.prior_close - v.ctx.ma20) else 0


@rule_type("gap_first_bar_up_long", "gap_adr", distance=_past_gap, long_only=True)
def _gap_first_bar_up_long(v, gap_adr):
    """A gap either way, bought when the first bar closes above its open."""
    return LONG if abs(v.gap) > gap_adr and v.first["close"] > v.first["open"] else 0


@rule_type("prior_strong_close_short", "range_share", distance=lambda v, range_share: v.prior_share - range_share,
           short_only=True)
def _prior_strong_close_short(v, range_share):
    """The prior session closed near its high, and the ticker is below today's open at the entry time."""
    return SHORT if v.prior_share > range_share and v.move < 0 else 0


@rule_type("down_day_gap_down_buy", "gap_adr", distance=lambda v, gap_adr: -v.gap - gap_adr, long_only=True)
def _down_day_gap_down_buy(v, gap_adr):
    """gap_fade's buy, only when the prior session closed below its open."""
    return LONG if v.gap < -gap_adr and v.prior_move < 0 else 0


@rule_type("up_day_gap_down_short", distance=lambda v: min(v.prior_move, -v.gap), short_only=True)
def _up_day_gap_down_short(v):
    """The prior session closed above its open, and today opens below that close."""
    return SHORT if v.prior_move > 0 and v.gap < 0 else 0


@rule_type("down_day_gap_up_buy", distance=lambda v: min(-v.prior_move, v.gap), long_only=True)
def _down_day_gap_up_buy(v):
    """The prior session closed below its open, and today opens above that close."""
    return LONG if v.prior_move < 0 and v.gap > 0 else 0


@rule_type("gap_down_below_ma8_buy", distance=lambda v: min(v.ctx.ma8 - v.ctx.prior_close, v.ctx.prior_close - v.first["open"]) / v.ctx.adr,
           long_only=True)
def _gap_down_below_ma8_buy(v):
    """The prior session closed below the 8-day average, and today opens below that close."""
    return LONG if v.ctx.prior_close < v.ctx.ma8 and v.gap < 0 else 0


@rule_type("vwap_dip_buy", "vwap_adr", distance=lambda v, vwap_adr: -v.vwap_distance - vwap_adr, long_only=True, whole_day=True)
def _vwap_dip_buy(v, vwap_adr):
    """The price is that far below the day's volume-weighted average price."""
    return LONG if v.vwap_distance < -vwap_adr else 0


def can_fire(spec: RuleSpec, ctx: DayContext) -> bool:
    """Whether the rule can give a signal this session at all, as far as the prior sessions tell."""
    return ctx.tradable and spec.stage in ("all", stage_name(ctx.stage))


def evaluate(spec: RuleSpec, ctx: DayContext, bars: Mapping[str, Mapping[time, Mapping]]) -> Optional[Signal]:
    """The rule's signal at its entry time, or None: no signal, a ticker that isn't traded today, or a missing bar."""
    if not can_fire(spec, ctx):
        return None
    view = _View(spec, ctx, bars)
    if not view.complete:
        return None
    side = RULE_TYPES[spec.rule].decide(view, **spec.params)
    if side not in SIDES[spec.side]:
        return None
    price = view.last["close"]
    stop = None if spec.stop_adr is None else price - side * spec.stop_adr * ctx.adr
    return Signal(spec=spec, side=side, entry_price=price, stop=stop)


def inputs(spec: RuleSpec, ctx: DayContext, bars: Mapping[str, Mapping[time, Mapping]]) -> dict:
    """What the rule saw, for the decision log; without the bars, only the prior sessions' values."""
    view = _View(spec, ctx, bars)
    out = {"stage": stage_name(ctx.stage), "prior_close": ctx.prior_close, "adr": ctx.adr, "ma20": ctx.ma20}
    if view.complete and ctx.tradable:
        kind = RULE_TYPES[spec.rule]
        out.update(open=view.first["open"], price=view.last["close"], gap_adr=view.gap, move_adr=view.move / ctx.adr,
                   prior_move_adr=view.prior_move, prior_range_share=view.prior_share,
                   distance=kind.distance(view, **spec.params))
        if kind.reference is not None:
            out["reference_move_pct"] = view.reference_move / view.reference_first["open"] * 100
    return out
