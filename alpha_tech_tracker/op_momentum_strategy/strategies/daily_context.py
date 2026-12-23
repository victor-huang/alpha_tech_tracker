"""What is known about a ticker before a session opens: prior close, ADR, moving averages, stage, the prior session's bar.
The research lab (ticker_switch_lab.build) and the live strategy both take these values from here."""

from dataclasses import dataclass
from datetime import date, time
from typing import Optional

import numpy as np
import pandas as pd

from ..wave_strategy.session import REGULAR_CLOSE, session_close

ADR_SESSIONS = 20
SLOPE_SESSIONS = 10
MIN_PRICE = 10.0
MIN_BAR_SHARE = 0.9  # of a session's 5-min bars; with fewer the day is blank
FULL_SESSION_BARS = 78
EARLY_CLOSE_BARS = 42
UP, FLAT, DOWN = 1, 0, -1
_STAGE_NAMES = {UP: "up", FLAT: "flat", DOWN: "down"}


@dataclass(frozen=True)
class DayContext:
    ticker: str
    session: date
    tradable: bool
    skip_reason: Optional[str]
    prior_open: float
    prior_high: float
    prior_low: float
    prior_close: float
    close_before_prior: float
    raw_prior_close: float  # as traded that day, before any later split
    adr: float  # mean high - low of the last 20 sessions
    prior_adr: float  # the same, as known one session earlier
    ma20: float
    ma50: float
    stage: int  # UP, DOWN or FLAT


def stage_name(stage: int) -> str:
    return _STAGE_NAMES[stage]


def daily_bars(sessions) -> pd.DataFrame:
    """Daily open / high / low / close from {day: the session's 5-min bars}, half-days included. A session with too few of
    its bars is kept as a blank row, so the sessions after it get no prior values instead of wrong ones."""
    def expected(day):
        return EARLY_CLOSE_BARS if session_close(day.date()) < time(16, 0) else FULL_SESSION_BARS

    def ohlc(bars):
        o, h, l, c = (bars[n if n in bars else n.lower()] for n in ("Open", "High", "Low", "Close"))
        return o.values[0], h.max(), l.min(), c.values[-1]

    rows = {day: ohlc(bars) if len(bars) >= MIN_BAR_SHARE * expected(day) else (np.nan,) * 4
            for day, bars in sessions.items()}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["open", "high", "low", "close"]).sort_index()


def context_table(daily: pd.DataFrame) -> pd.DataFrame:
    """For each day of the daily bars, the values known before its open (nothing of the day itself)."""
    prior = daily.shift(1)
    adr = (daily.high - daily.low).rolling(ADR_SESSIONS).mean().shift(1)
    ma20 = daily.close.rolling(20).mean().shift(1)
    ma50 = daily.close.rolling(50).mean().shift(1)
    slope = ma50 - ma50.shift(SLOPE_SESSIONS)
    path = daily.close.diff().abs().rolling(20).sum().shift(1)
    with np.errstate(invalid="ignore"):
        up = (prior.close > ma50) & (ma20 > ma50) & (slope > 0)
        down = (prior.close < ma50) & (ma20 < ma50) & (slope < 0)
        efficiency = (daily.close.shift(1) - daily.close.shift(21)) / path
    return pd.DataFrame({
        "prior_open": prior.open, "prior_high": prior.high, "prior_low": prior.low, "prior_close": prior.close,
        "close_before_prior": daily.close.shift(2),
        "adr": adr, "prior_adr": adr.shift(1), "ma20": ma20, "ma50": ma50,
        "stage": np.where(up, UP, np.where(down, DOWN, FLAT)), "efficiency20": efficiency,
    }, index=daily.index)


def day_context(ticker: str, daily: pd.DataFrame, session: date, raw_factor: float = 1.0,
                min_price: float = MIN_PRICE) -> DayContext:
    """The ticker's values before `session`, from the daily bars before it (split-adjusted; later rows are ignored).
    raw_factor: the splits since, to undo the adjustment."""
    day = pd.Timestamp(session)
    before = daily[daily.index < day]
    with_session = before.reindex(before.index.append(pd.DatetimeIndex([day])))
    return context_at(ticker, before, context_table(with_session).iloc[-1], session, raw_factor, min_price)


def context_at(ticker: str, before: pd.DataFrame, row: pd.Series, session: date, raw_factor: float = 1.0,
               min_price: float = MIN_PRICE) -> DayContext:
    """The same from a row of context_table, for a run over many sessions. before: the daily bars before the session."""
    raw = row.prior_close * raw_factor
    reason = _skip_reason(before, session, row, raw, min_price)
    return DayContext(
        ticker=ticker, session=session, tradable=reason is None, skip_reason=reason, raw_prior_close=float(raw),
        stage=int(row.stage), **{name: float(row[name]) for name in (
            "prior_open", "prior_high", "prior_low", "prior_close", "close_before_prior", "adr", "prior_adr", "ma20",
            "ma50")})


def _skip_reason(before, session, row, raw, min_price) -> Optional[str]:
    if session_close(session) < REGULAR_CLOSE:
        return "early close"
    if len(before) < ADR_SESSIONS:
        return f"{len(before)} sessions of history, {ADR_SESSIONS} needed"
    blank = before.index[-ADR_SESSIONS:][before.close.iloc[-ADR_SESSIONS:].isna()]
    if len(blank):
        left = ADR_SESSIONS - (len(before) - 1 - before.index.get_loc(blank[-1]))
        return f"data gap on {blank[-1].date()}, back in {left} sessions"
    if np.isnan([row.adr, row.ma20, row.prior_close]).any():
        return "missing prior data"
    if raw < min_price:
        return f"prior close ${raw:.2f} below ${min_price:.0f}"
    return None
