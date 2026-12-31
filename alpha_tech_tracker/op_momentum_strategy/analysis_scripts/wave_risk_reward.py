"""Wave count, consolidation breakouts and risk/reward on 5-min bars.

Feeds regular-hours 5-min bars one at a time into `alpha_tech_tracker.wave.Wave`,
so every metric at a bar only uses data known at that bar's close. Waves never
span the overnight gap: the wave in progress is ended at each session's last bar
and the next session starts a fresh one. Wave history and stats carry across the
whole run, so the lookback window can reach back into earlier sessions.

Lookback   = the last `--lookback-waves` finished waves, or (with `--lookback-bars`)
             the most recent finished waves covering at least that many bars.
Box        = walking back from the latest finished wave, at least `--min-box-waves`
             consecutive waves each no bigger than `--small-wave-ratio` x the median
             lookback wave size, spanning no more than `--max-box-height-ratio` x
             that median. The box runs from their lowest low to their highest high.
Breakout   = first close above the box high (long). Breakdown = first close below
             the box low (short). Each box fires at most once per side. A signal on a
             session's first bar from a box formed in an earlier session is labelled
             a gap breakout/breakdown. A same-direction repeat in the same session is
             suppressed when its box edge sits within `--repeat-overlap-bars` x the
             session's average bar range of the edge that already fired, unless the
             opposite side fired in between.
Long R/R   = entry at the close, stop `--box-stop-ratio` x box height below the box
             high (default 0.2; 1.0 = box low), or the most recent down-wave low
             below price when no box is active. Target at entry + the larger of
             the box height and the median up-wave size of the lookback (median
             up-wave size alone without a box). Short R/R mirrors it. Risk is floored
             at `--min-risk-pct` of price so a close sitting on the stop cannot blow up
             the ratio.
Wide box   = a box at least `--reversion-box-bars` x its average bar length (high-low
             of the 5-min bars inside it) tall trades as a range instead:
             fade short = first close within one bar length of the box high (stop one
             bar length above the high, target the box low); fade long mirrors it at
             the low. A close beyond that fade stop is the breakout/breakdown (stop back
             at the box edge). When it follows a fade on the same box it would stop the
             fade out and reverse it; that stop-and-reverse signal only fires with
             `--stop-and-reverse` (off by default, it lost in every test) and is otherwise
             kept in `reversal_skipped_signals`.
             A wide box retires when it breaks out or down rather than when the wave
             in progress outgrows the small-wave size.
Regime     = `--regime-switch ma-stack` (default) classifies every bar from its MAs:
             up when MA8 > MA20 > MA50 > MA200, down when fully reversed, range
             otherwise. Up only lets breakouts fire, down only breakdowns, range only
             fades; other signals are kept in `regime_skipped_signals`. `off` fires
             every signal.
             `--regime-switch opening-range` adds a session bias on top: after the
             first `--opening-range-bars` bars, a bar is bearish while its close is
             below the opening-range low and below MA200 by no more than
             `--max-ma200-distance-bars` x the average bar range, bullish on the
             mirror. A bearish bar only fades the top zone of any box (narrow or
             wide), a bullish bar only buys the bottom zone. Bars without a bias fall
             back to the ma-stack rules.
Opening    = `--opening-drive both|long|short` (off by default): a green first bar of the
drive        session fires drive long at its close with the stop at the bar's low, a red
             one fires drive short with the stop at its high. Not gated by the regime
             switch or repeat suppression. Target = the median wave size in the trade
             direction. In testing it was traded with a give-back exit (out once 32% of
             the best open profit is given back, after a move of 0.25 x risk), which
             this script does not model.
Drive fade = `--drive-fade both|long|short` (off by default): the opposite of the opening
             drive. A green first bar fires drive fade short at its close, a red one drive
             fade long. Stop beyond the first bar's extreme by `--drive-fade-stop-buffer`
             x its range (default 0.1); target the bar's other extreme (the opening move
             given back). Skipped when the close leaves no room to the target.
Pullback   = `--wave-pullback both|long|short` (off by default): when a finished wave is at
             least `--strong-wave-ratio` x the median lookback wave size, wait for the
             pullback to touch its 38.2% retracement, then the first bar closing back in
             the impulse direction (green for an up impulse) between the 61.8% level and
             the impulse extreme fires pullback long / short. Stop at the 78.6%
             retracement, target the impulse extreme. The levels are tunable:
             `--pullback-touch-fib`, `--pullback-floor-fib`, `--pullback-stop-fib`, and
             `--pullback-target-ext` (target = impulse start + ext x impulse size; 1.0 =
             the extreme, 1.272 / 1.618 = extensions). A setup is cancelled when price hits
             the stop or closes beyond the extreme first, and at the session close. Not
             gated by the regime switch or repeat suppression.
Deep bounce= `--deep-bounce both|long|short` (off by default): when a down wave at least
             `--deep-wave-ratio` x the median lookback wave size finishes, the first green
             bar fires bounce long while price is still below the target. Stop at the
             wave low - `--deep-bounce-stop-buffer` x wave size, target
             `--deep-bounce-target-fib` of the wave back up (0.5 = half way, 1.0 = its
             start). Mirror after a big up wave (bounce short on a red bar). Setups cancel on
             the stop, on a close past the target, and at the session close. Not gated by
             the regime switch.
Second wave= `--second-wave long` (off by default), the morning dip "second wave" long entry:
             when the wave module turns up from a down wave whose low came inside
             `--second-wave-window` (default 10:15-11:15) and that is at least
             `--second-wave-ratio` x the median lookback wave size (default 1.0), buy that
             bar's close (the turn is confirmed once price takes back 23.6% of the dip).
             Stop at the dip's lowest low - `--second-wave-stop-buffer` x the dip size
             (default 0.1), target `--second-wave-target-fib` of the dip back up (default
             0.618). One per session, and only until `--second-wave-latest-entry` (default
             12:00), so a turn confirmed in the afternoon is skipped. Not gated by the
             regime switch. Built on Finding 26 (the morning low lands at 10:35-10:45 and its
             rebound recovers about 73% of it); tested negative in Finding 27.
Overnight  = `--overnight-hold always|ma200|ma20-ma200|ma50-rising` (off by default): buy the
hold         session's last regular bar (the 15:55 bar close, a market-on-close order) and
             exit at the next session's first bar open (market-on-open). No stop or target.
             The filter uses daily moving averages of session closes including today's:
             ma200 = close above the daily MA200 (recommended), ma20-ma200 = above both,
             ma50-rising = daily MA50 above its level 10 sessions earlier. Half-day sessions
             (no 15:55 bar) are skipped. With a moving-average filter the scripts load about a
             year of warm-up history.
Switches   = `--no-box-signals` turns off every box signal (breakout, breakdown, fades;
             boxes and their R/R are still computed and drawn), so the opening drive or
             the wave pullback can run on their own. `--no-gap-signals` drops box signals
             fired on a session's first bar from an earlier session's box; they are kept
             in `gap_skipped_signals`.
Earnings   = `--earnings skip` drops signals whose trade carries an earnings reaction: the
             overnight hold entered the session before a reacting session, and intraday
             signals on the reacting session (release before the open -> that session,
             after the close -> the next). `--earnings only` keeps just those. Dropped
             signals are kept in `earnings_skipped_signals`; reacting sessions are marked
             on the chart. Release times: earnings_calendar.py (Yahoo, cached 7 days).
             The overnight hold skips the night into a release by default, even with
             `--earnings off`; `--overnight-include-earnings` holds through it.
Wave size  = a wave may only end once its range reaches `--min-wave-bar-ranges` x the
             average 5-min bar range % of the trailing `--volatility-window-bars` bars,
             so wave counts are comparable across tickers. `--min-wave-price-change`
             pins a fixed fraction instead.

Writes one interactive HTML chart per ticker (candles, MA 8/20/50/200, wave legs,
consolidation boxes, breakout/breakdown markers, long/short R/R panel) and prints
the latest snapshot.

  PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker \\
    python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward \\
    --tickers NVDA TSLA --days 5
"""

import argparse
import statistics
from dataclasses import dataclass
from datetime import date, time, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
from alpaca.data.enums import DataFeed
from plotly.subplots import make_subplots

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.earnings_calendar import (
    in_earnings_window,
    ticker_earnings_windows,
)
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_stats_report import (
    clamp_end_for_sip,
)
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import regular_bars
from alpha_tech_tracker.wave import Wave

DEFAULT_TICKERS = ["NVDA"]
BAR_INTERVAL = timedelta(minutes=5)
MA_PERIODS = (8, 20, 50, 200)
MA_COLORS = {8: "#e377c2", 20: "#1f77b4", 50: "#ff7f0e", 200: "#9467bd"}
BARS_PER_SESSION = 78
WARMUP_SESSIONS = 5  # MA200 needs ~2.6 sessions; the rest seeds the wave lookback
DEFAULT_DAYS = 5
DEFAULT_LOOKBACK_WAVES = 10
RR_DISPLAY_CAP = 10.0
# tuned for ~1-3 signals per session (QQQ/SNDK/NVDA/TSLA/JPM/COIN, Aug 21 - Oct 2 2026)
DEFAULT_MIN_BOX_WAVES = 2
DEFAULT_SMALL_WAVE_RATIO = 1.5
DEFAULT_MAX_BOX_HEIGHT_RATIO = 2.0
DEFAULT_REVERSION_BOX_BARS = 6.0
LONG_SIGNALS = ("breakout", "fade_long", "drive_long", "drive_fade_long", "pullback_long", "bounce_long",
                "second_wave_long", "overnight_long")
OVERNIGHT_HOLD_MODES = ("off", "always", "ma200", "ma20-ma200", "ma50-rising")
OVERNIGHT_ENTRY_TIME = time(15, 55)
OVERNIGHT_WARMUP_SESSIONS = 210  # daily MA200 plus a margin
OVERNIGHT_NOMINAL_RISK_PCT = 0.01  # no stop: R is measured against 1% of the entry price
EARNINGS_MODES = ("off", "skip", "only")
DEEP_BOUNCE_MODES = ("off", "both", "long", "short")
DEFAULT_DEEP_WAVE_RATIO = 2.0
DEFAULT_DEEP_BOUNCE_TARGET_FIB = 0.5
DEFAULT_DEEP_BOUNCE_STOP_BUFFER = 0.1
SECOND_WAVE_MODES = ("off", "long")
DEFAULT_SECOND_WAVE_WINDOW = (time(10, 15), time(11, 15))
DEFAULT_SECOND_WAVE_RATIO = 1.0
DEFAULT_SECOND_WAVE_TARGET_FIB = 0.618
DEFAULT_SECOND_WAVE_STOP_BUFFER = 0.1
DEFAULT_SECOND_WAVE_LATEST_ENTRY = time(12, 0)
WAVE_PULLBACK_MODES = ("off", "both", "long", "short")
DEFAULT_STRONG_WAVE_RATIO = 2.0
PULLBACK_TOUCH_FIB = 0.382
PULLBACK_FLOOR_FIB = 0.618
PULLBACK_STOP_FIB = 0.786
OPENING_DRIVE_MODES = ("off", "both", "long", "short")
DRIVE_FADE_MODES = ("off", "both", "long", "short")
DEFAULT_DRIVE_FADE_STOP_BUFFER = 0.1
REGIME_SIGNALS = {"up": ("breakout",), "down": ("breakdown",), "range": ("fade_long", "fade_short")}
REGIME_SWITCHES = ("ma-stack", "opening-range", "off")
DEFAULT_OPENING_RANGE_BARS = 3
DEFAULT_MAX_MA200_DISTANCE_BARS = 10.0
BOX_COLORS = {"breakout": "rgba(31, 119, 180, {alpha})", "reversion": "rgba(255, 127, 14, {alpha})"}
UPPER_EDGE_SIGNALS = ("breakout", "fade_short")
DEFAULT_BOX_STOP_RATIO = 0.2
SESSION_LENGTH_MS = int(6.5 * 3600 * 1000)
DEFAULT_MIN_WAVE_BAR_RANGES = 2.0
DEFAULT_OUT_DIR = Path("charts") / "wave_rr"


@dataclass
class WaveRiskRewardParams:
    lookback_waves: Optional[int] = DEFAULT_LOOKBACK_WAVES
    lookback_bars: Optional[int] = None
    min_box_waves: int = DEFAULT_MIN_BOX_WAVES
    small_wave_ratio: float = DEFAULT_SMALL_WAVE_RATIO
    max_box_height_ratio: float = DEFAULT_MAX_BOX_HEIGHT_RATIO
    min_risk_pct: float = 0.001
    box_stop_ratio: float = DEFAULT_BOX_STOP_RATIO
    reversion_box_bars: float = DEFAULT_REVERSION_BOX_BARS
    regime_switch: str = "ma-stack"
    stop_and_reverse: bool = False
    opening_drive: str = "off"
    drive_fade: str = "off"
    drive_fade_stop_buffer: float = DEFAULT_DRIVE_FADE_STOP_BUFFER
    wave_pullback: str = "off"
    deep_bounce: str = "off"
    overnight_hold: str = "off"
    earnings: str = "off"
    overnight_skip_earnings: bool = True
    deep_wave_ratio: float = DEFAULT_DEEP_WAVE_RATIO
    deep_bounce_target_fib: float = DEFAULT_DEEP_BOUNCE_TARGET_FIB
    deep_bounce_stop_buffer: float = DEFAULT_DEEP_BOUNCE_STOP_BUFFER
    second_wave: str = "off"
    second_wave_window: tuple = DEFAULT_SECOND_WAVE_WINDOW
    second_wave_ratio: float = DEFAULT_SECOND_WAVE_RATIO
    second_wave_target_fib: float = DEFAULT_SECOND_WAVE_TARGET_FIB
    second_wave_stop_buffer: float = DEFAULT_SECOND_WAVE_STOP_BUFFER
    second_wave_latest_entry: time = DEFAULT_SECOND_WAVE_LATEST_ENTRY
    second_wave_once_per_session: bool = True
    box_signals: bool = True
    gap_signals: bool = True
    strong_wave_ratio: float = DEFAULT_STRONG_WAVE_RATIO
    pullback_touch_fib: float = PULLBACK_TOUCH_FIB
    pullback_floor_fib: float = PULLBACK_FLOOR_FIB
    pullback_stop_fib: float = PULLBACK_STOP_FIB
    pullback_target_ext: float = 1.0
    opening_range_bars: int = DEFAULT_OPENING_RANGE_BARS
    max_ma200_distance_bars: float = DEFAULT_MAX_MA200_DISTANCE_BARS
    minimum_wave_price_change: Optional[float] = None
    min_wave_bar_ranges: float = DEFAULT_MIN_WAVE_BAR_RANGES
    volatility_window_bars: int = BARS_PER_SESSION
    repeat_overlap_bars: float = 1.0


def regular_hours(bars):
    """Each day's bars from 09:30 up to its close (16:00, or 13:00 on early-close days),
    renamed to lowercase OHLC columns."""
    frame = regular_bars(bars)
    return frame.rename(columns=str.lower)[["open", "high", "low", "close"]]


def add_moving_averages(bars, periods=MA_PERIODS):
    frame = bars.copy()
    for period in periods:
        frame[f"ma_{period}"] = frame["close"].rolling(period, min_periods=period).mean()
    return frame


def wave_start_price(wave):
    return float(wave.df["open"].iloc[0])


def wave_end_price(wave):
    direction = wave.direction()
    if direction == "up":
        return float(wave.high)
    if direction == "down":
        return float(wave.low)
    return float(wave.df["close"].iloc[-1])


def wave_end_time(wave):
    direction = wave.direction()
    if direction == "up":
        return wave.high_date
    if direction == "down":
        return wave.low_date
    return wave.df.index[-1]


def select_lookback_waves(finished_waves, lookback_waves=None, lookback_bars=None):
    """Most recent finished waves, oldest first, by wave count or by covered bar count."""
    if lookback_bars is None:
        return list(finished_waves[-lookback_waves:]) if lookback_waves else list(finished_waves)

    selected = []
    covered_bars = 0
    for wave in reversed(finished_waves):
        selected.append(wave)
        covered_bars += wave.length()
        if covered_bars >= lookback_bars:
            break
    return selected[::-1]


def find_consolidation(waves, min_box_waves, small_wave_ratio, max_box_height_ratio):
    """Box formed by the trailing run of small waves in `waves` (oldest first), or None."""
    if len(waves) < min_box_waves:
        return None

    median_size = statistics.median(wave.price_range() for wave in waves)
    if median_size <= 0:
        return None

    box_waves = []
    box_low = box_high = None
    for wave in reversed(waves):
        if wave.price_range() > small_wave_ratio * median_size:
            break
        low = wave.low if box_low is None else min(box_low, wave.low)
        high = wave.high if box_high is None else max(box_high, wave.high)
        if high - low > max_box_height_ratio * median_size:
            break
        box_waves.append(wave)
        box_low, box_high = low, high

    if len(box_waves) < min_box_waves:
        return None

    return {
        "start": box_waves[-1].start,
        "end": box_waves[0].df.index[-1],
        "low": float(box_low),
        "high": float(box_high),
        "num_waves": len(box_waves),
        "median_wave_size": float(median_size),
        "bar_length": float(pd.concat([wave.df["high"] - wave.df["low"] for wave in box_waves]).mean()),
    }


def is_reversion_box(box, reversion_box_bars):
    return box["bar_length"] > 0 and box["high"] - box["low"] >= reversion_box_bars * box["bar_length"]


def risk_reward(
    direction, entry, waves, box=None, min_risk_pct=0.001, box_stop_ratio=DEFAULT_BOX_STOP_RATIO
):
    """Stop, target and reward/risk for a long ("up") or short ("down") entry at `entry`.

    With a box the stop sits `box_stop_ratio` x box height back inside the box from the
    breakout edge (below the high for longs, above the low for shorts), and the target is
    the larger of the box height and the median wave size in the trade direction. Returns
    None when there is no stop on the losing side of `entry` or no wave history in the
    trade direction to size the target from.
    """
    is_long = direction == "up"
    stop = None
    if box:
        box_stop_distance = box_stop_ratio * (box["high"] - box["low"])
        stop = box["high"] - box_stop_distance if is_long else box["low"] + box_stop_distance
    else:
        swing_direction = "down" if is_long else "up"
        for wave in reversed(waves):
            swing = wave.low if is_long else wave.high
            if wave.direction() == swing_direction and (swing < entry if is_long else swing > entry):
                stop = float(swing)
                break

    target_sizes = [wave.price_range() for wave in waves if wave.direction() == direction]
    if stop is None or not target_sizes:
        return None

    risk = entry - stop if is_long else stop - entry
    if risk < 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    reward = statistics.median(target_sizes)
    if box:
        reward = max(reward, box["high"] - box["low"])
    target = entry + reward if is_long else entry - reward

    return {
        "entry": entry,
        "stop": stop,
        "target": target,
        "risk": risk,
        "reward": reward,
        "rr": reward / risk,
    }


def reversion_box_risk_reward(direction, entry, waves, box, min_risk_pct=0.001):
    """Stop, target and reward/risk for a long ("up") or short ("down") entry in a wide box.

    Up to one bar length beyond the box edge a long fades toward the box high with its stop
    one bar length below the box low. Past one bar length above the high it is a breakout:
    stop back at the box high, target the larger of the box height and the median up-wave
    size. Shorts mirror it. Returns None when `entry` is past the stop or the target.
    """
    is_long = direction == "up"
    bar_length = box["bar_length"]
    height = box["high"] - box["low"]
    if is_long and entry > box["high"] + bar_length:
        stop, target = box["high"], entry + _breakout_reward(direction, waves, height)
    elif not is_long and entry < box["low"] - bar_length:
        stop, target = box["low"], entry - _breakout_reward(direction, waves, height)
    elif is_long:
        stop, target = box["low"] - bar_length, box["high"]
    else:
        stop, target = box["high"] + bar_length, box["low"]

    risk = entry - stop if is_long else stop - entry
    reward = target - entry if is_long else entry - target
    if risk < 0 or reward <= 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    return {
        "entry": entry,
        "stop": stop,
        "target": target,
        "risk": risk,
        "reward": reward,
        "rr": reward / risk,
    }


def _breakout_reward(direction, waves, box_height):
    sizes = [wave.price_range() for wave in waves if wave.direction() == direction]
    return max(box_height, statistics.median(sizes)) if sizes else box_height


def ma_stack_regime(row):
    """"up" when MA8 > MA20 > MA50 > MA200, "down" when fully reversed, else "range".

    Bars before every MA has filled its period count as range.
    """
    values = [row.get(f"ma_{period}") for period in MA_PERIODS]
    if any(value is None or pd.isna(value) for value in values):
        return "range"
    if all(faster > slower for faster, slower in zip(values, values[1:])):
        return "up"
    if all(faster < slower for faster, slower in zip(values, values[1:])):
        return "down"
    return "range"


def opening_range_bias(close, or_high, or_low, ma_200, avg_bar_range, max_ma200_distance_bars):
    """"bearish" below the opening range and just under MA200, "bullish" on the mirror, else None."""
    if ma_200 is None or pd.isna(ma_200):
        return None
    max_distance = max_ma200_distance_bars * avg_bar_range
    if close < or_low and close < ma_200 and ma_200 - close <= max_distance:
        return "bearish"
    if close > or_high and close > ma_200 and close - ma_200 <= max_distance:
        return "bullish"
    return None


def _bias_fade_signal(box, close, bias):
    """Fade with the bias on any box: short its top zone when bearish, buy its bottom zone when bullish."""
    bar_length = box["bar_length"]
    if bias == "bearish":
        name, edge = "fade_short", box["high"]
    else:
        name, edge = "fade_long", box["low"]
    in_zone = edge - bar_length <= close <= edge + bar_length
    return name if in_zone and box[f"{name}_at"] is None else None


def regime_allows(signal_name, regime):
    return signal_name in REGIME_SIGNALS[regime]


def opening_drive_signal(bar, mode):
    """(signal name, stop) for the session's first bar: green -> drive_long, red -> drive_short."""
    if bar["close"] > bar["open"] and mode in ("both", "long"):
        return "drive_long", bar["low"]
    if bar["close"] < bar["open"] and mode in ("both", "short"):
        return "drive_short", bar["high"]
    return None


def opening_drive_risk_reward(direction, entry, stop, waves, min_risk_pct=0.001):
    """Stop at the first bar's extreme, target the median wave size in the trade direction."""
    sizes = [wave.price_range() for wave in waves if wave.direction() == direction]
    is_long = direction == "up"
    risk = entry - stop if is_long else stop - entry
    if not sizes or risk < 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    reward = statistics.median(sizes)
    return {
        "entry": entry,
        "stop": stop,
        "target": entry + reward if is_long else entry - reward,
        "risk": risk,
        "reward": reward,
        "rr": reward / risk,
    }


def drive_fade_signal(bar, mode, stop_buffer=DEFAULT_DRIVE_FADE_STOP_BUFFER):
    """(signal name, stop, target) fading the session's first bar: green -> drive_fade_short, red ->
    drive_fade_long; stop beyond the bar's extreme by stop_buffer x its range, target its other extreme."""
    size = bar["high"] - bar["low"]
    if bar["close"] > bar["open"] and mode in ("both", "short"):
        return "drive_fade_short", bar["high"] + stop_buffer * size, bar["low"]
    if bar["close"] < bar["open"] and mode in ("both", "long"):
        return "drive_fade_long", bar["low"] - stop_buffer * size, bar["high"]
    return None


def drive_fade_risk_reward(direction, entry, stop, target, min_risk_pct=0.001):
    """R/R for a drive fade; None when the entry leaves no room to the target."""
    is_long = direction == "up"
    risk = entry - stop if is_long else stop - entry
    reward = target - entry if is_long else entry - target
    if risk <= 0 or reward <= 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    return {"entry": entry, "stop": stop, "target": target, "risk": risk, "reward": reward, "rr": reward / risk}


def new_pullback_setup(impulse, lookback, strong_wave_ratio, mode, touch_fib=PULLBACK_TOUCH_FIB,
                       floor_fib=PULLBACK_FLOOR_FIB, stop_fib=PULLBACK_STOP_FIB, target_ext=1.0):
    """Pullback setup for a just-finished `impulse` wave at least `strong_wave_ratio` x the median
    size of the other lookback waves, or None. The retracement levels travel with the setup."""
    direction = impulse.direction()
    if direction not in ("up", "down") or mode == "off":
        return None
    if (mode == "long" and direction != "up") or (mode == "short" and direction != "down"):
        return None
    others = [wave.price_range() for wave in lookback if wave is not impulse]
    if len(others) < 2:
        return None
    median_size = statistics.median(others)
    if median_size <= 0 or impulse.price_range() < strong_wave_ratio * median_size:
        return None
    return {
        "direction": direction, "low": float(impulse.low), "high": float(impulse.high), "touched": False,
        "touch_fib": touch_fib, "floor_fib": floor_fib, "stop_fib": stop_fib, "target_ext": target_ext,
    }


def fib_level(setup, fraction):
    """Price `fraction` of the way back from the impulse extreme towards its start."""
    size = setup["high"] - setup["low"]
    return setup["high"] - fraction * size if setup["direction"] == "up" else setup["low"] + fraction * size


def advance_pullback_setup(setup, bar):
    """Feed one bar to `setup`: "fire" on a bounce from the retracement zone, "cancel", or None."""
    up = setup["direction"] == "up"
    extreme = setup["high"] if up else setup["low"]
    stop = fib_level(setup, setup.get("stop_fib", PULLBACK_STOP_FIB))
    if (bar["low"] <= stop) if up else (bar["high"] >= stop):
        return "cancel"
    touch = fib_level(setup, setup.get("touch_fib", PULLBACK_TOUCH_FIB))
    if (bar["low"] <= touch) if up else (bar["high"] >= touch):
        setup["touched"] = True
    floor = fib_level(setup, setup.get("floor_fib", PULLBACK_FLOOR_FIB))
    bounced = bar["close"] > bar["open"] if up else bar["close"] < bar["open"]
    in_zone = (floor <= bar["close"] < extreme) if up else (extreme < bar["close"] <= floor)
    if setup["touched"] and bounced and in_zone:
        return "fire"
    if (bar["close"] >= extreme) if up else (bar["close"] <= extreme):
        return "cancel"
    return None


def pullback_risk_reward(setup, entry, min_risk_pct=0.001):
    """Stop at the setup's stop retracement, target impulse start + target_ext x impulse size."""
    up = setup["direction"] == "up"
    stop = fib_level(setup, setup.get("stop_fib", PULLBACK_STOP_FIB))
    extension = setup.get("target_ext", 1.0) * (setup["high"] - setup["low"])
    target = setup["low"] + extension if up else setup["high"] - extension
    risk = entry - stop if up else stop - entry
    reward = target - entry if up else entry - target
    if risk <= 0 or reward <= 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    return {"entry": entry, "stop": stop, "target": target, "risk": risk, "reward": reward, "rr": reward / risk}


def new_bounce_setup(wave, lookback, deep_wave_ratio, mode, target_fib=DEFAULT_DEEP_BOUNCE_TARGET_FIB,
                     stop_buffer=DEFAULT_DEEP_BOUNCE_STOP_BUFFER):
    """Bounce setup after a just-finished `wave` at least `deep_wave_ratio` x the median size of the
    other lookback waves: a down wave sets up a long, an up wave a short. None otherwise."""
    side = {"down": "up", "up": "down"}.get(wave.direction())
    if side is None or mode == "off" or (mode == "long" and side != "up") or (mode == "short" and side != "down"):
        return None
    others = [w.price_range() for w in lookback if w is not wave]
    if len(others) < 2:
        return None
    median_size = statistics.median(others)
    if median_size <= 0 or wave.price_range() < deep_wave_ratio * median_size:
        return None
    return {"side": side, "low": float(wave.low), "high": float(wave.high),
            "target_fib": target_fib, "stop_buffer": stop_buffer}


def bounce_levels(setup):
    """(stop, target) for a bounce setup."""
    size = setup["high"] - setup["low"]
    if setup["side"] == "up":
        return setup["low"] - setup["stop_buffer"] * size, setup["low"] + setup["target_fib"] * size
    return setup["high"] + setup["stop_buffer"] * size, setup["high"] - setup["target_fib"] * size


def advance_bounce_setup(setup, bar):
    """Feed one bar to a bounce setup: "fire" on the first bar closing the bounce's way, "cancel", or None."""
    up = setup["side"] == "up"
    stop, target = bounce_levels(setup)
    if (bar["low"] <= stop) if up else (bar["high"] >= stop):
        return "cancel"
    if (bar["close"] >= target) if up else (bar["close"] <= target):
        return "cancel"
    if (bar["close"] > bar["open"]) if up else (bar["close"] < bar["open"]):
        return "fire"
    return None


def bounce_risk_reward(setup, entry, min_risk_pct=0.001):
    up = setup["side"] == "up"
    stop, target = bounce_levels(setup)
    risk = entry - stop if up else stop - entry
    reward = target - entry if up else entry - target
    if risk <= 0 or reward <= 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    return {"entry": entry, "stop": stop, "target": target, "risk": risk, "reward": reward, "rr": reward / risk}


def new_second_wave_setup(dip, lookback, window=DEFAULT_SECOND_WAVE_WINDOW, min_ratio=DEFAULT_SECOND_WAVE_RATIO,
                          target_fib=DEFAULT_SECOND_WAVE_TARGET_FIB, stop_buffer=DEFAULT_SECOND_WAVE_STOP_BUFFER):
    """Morning dip setup from a just-finished down wave `dip` whose low time falls inside `window` and whose
    size is at least `min_ratio` x the median size of the other lookback waves. None otherwise."""
    if dip.direction() != "down" or not window[0] <= dip.low_date.time() <= window[1]:
        return None
    others = [w.price_range() for w in lookback if w is not dip]
    if len(others) < 2:
        return None
    median_size = statistics.median(others)
    size = dip.price_range()
    if median_size <= 0 or size < min_ratio * median_size:
        return None
    return {"low": float(dip.low), "high": float(dip.high), "wick_low": float(dip.df["low"].min()),
            "low_time": dip.low_date, "ratio": size / median_size, "target_fib": target_fib,
            "stop_buffer": stop_buffer}


def second_wave_risk_reward(setup, entry, min_risk_pct=0.001):
    """Long R/R: stop below the dip's lowest low, target `target_fib` of the dip back up; None without room."""
    size = setup["high"] - setup["low"]
    stop = setup["wick_low"] - setup["stop_buffer"] * size
    target = setup["low"] + setup["target_fib"] * size
    risk, reward = entry - stop, target - entry
    if risk <= 0 or reward <= 0:
        return None
    risk = max(risk, entry * min_risk_pct)
    return {"entry": entry, "stop": stop, "target": target, "risk": risk, "reward": reward, "rr": reward / risk}


def overnight_filter_ok(mode, closes):
    """Whether the overnight hold is allowed, given session closes up to and including today's."""
    def moving_average(n, sessions_back=0):
        history = closes[:len(closes) - sessions_back] if sessions_back else closes
        return statistics.mean(history[-n:]) if len(history) >= n else None

    if mode == "always":
        return True
    if mode == "ma200":
        ma200 = moving_average(200)
        return ma200 is not None and closes[-1] > ma200
    if mode == "ma20-ma200":
        ma20, ma200 = moving_average(20), moving_average(200)
        return ma200 is not None and closes[-1] > ma20 and closes[-1] > ma200
    if mode == "ma50-rising":
        now, before = moving_average(50), moving_average(50, sessions_back=10)
        return before is not None and now > before
    return False


def needs_earnings_calendar(params):
    return params.earnings != "off" or (params.overnight_hold != "off" and params.overnight_skip_earnings)


def overnight_needs_history(mode):
    return mode in ("ma200", "ma20-ma200", "ma50-rising")


def _box_signal(box, close):
    """Signal the close triggers in `box`, or None; each box fires each signal once."""
    if box["mode"] == "reversion":
        bar_length = box["bar_length"]
        upper_stop, lower_stop = box["high"] + bar_length, box["low"] - bar_length
        candidates = (
            ("breakout", close > upper_stop),
            ("breakdown", close < lower_stop),
            ("fade_short", box["high"] - bar_length <= close <= upper_stop),
            ("fade_long", lower_stop <= close <= box["low"] + bar_length),
        )
    else:
        candidates = (("breakout", close > box["high"]), ("breakdown", close < box["low"]))
    for name, triggered in candidates:
        if triggered and box[f"{name}_at"] is None:
            return name
    return None


def _end_wave_at_session_close(wave):
    wave.end = wave.df.index[-1]


def _new_wave(timestamp, bar, minimum_wave_price_change):
    return Wave(timestamp, bar, minimum_wave_price_change=minimum_wave_price_change)


def _repeat_is_suppressed(previous, edge, session, tolerance):
    return previous is not None and previous["session"] == session and abs(edge - previous["edge"]) < tolerance


def analyze_bars(bars, params=None, earnings_windows=None):
    """Replay regular-hours bars (lowercase OHLC + MA columns) through Wave bar by bar.

    Returns the per-bar snapshot frame, every wave, the consolidation boxes seen and
    the breakout/breakdown/fade signals. A narrow box retires once the wave in progress
    grows past the small-wave size, so a trend leg that has not finished yet still ends
    the box; a wide box retires once it breaks out or down.

    With `params.earnings` skip or only and `earnings_windows` (earnings_calendar.earnings_windows),
    signals whose trade carries an earnings reaction are dropped (skip) or kept alone (only);
    the dropped ones are in `earnings_skipped_signals`. With `--earnings off`, overnight holds
    into a release are still skipped unless `params.overnight_skip_earnings` is False.
    """
    params = params or WaveRiskRewardParams()
    waves = []
    boxes = []
    signals = []
    suppressed_signals = []
    regime_skipped_signals = []
    reversal_skipped_signals = []
    gap_skipped_signals = []
    snapshots = []
    current_box = None
    retired_box_keys = set()
    last_fired = {}
    session_bar_index = or_high = or_low = None
    pullback_setup = None
    bounce_setup = None
    second_wave_session = None
    session_closes = []
    previous_close = None

    bar_range = bars["high"] - bars["low"]
    avg_bar_range_pct = (bar_range / bars["close"]).rolling(
        params.volatility_window_bars, min_periods=1
    ).mean()
    avg_bar_range = bar_range.rolling(params.volatility_window_bars, min_periods=1).mean()
    session_avg_bar_range = bar_range.groupby(bars.index.date).transform(
        lambda session: session.expanding().mean()
    )

    for timestamp, row in bars.iterrows():
        bar = {key: float(row[key]) for key in ("open", "high", "low", "close")}
        session = timestamp.date()
        if params.minimum_wave_price_change is not None:
            min_wave_change = params.minimum_wave_price_change
        else:
            min_wave_change = params.min_wave_bar_ranges * float(avg_bar_range_pct[timestamp])

        is_session_open_bar = not waves or session != waves[-1].df.index[-1].date()
        new_wave = None
        if is_session_open_bar:
            session_bar_index, or_high, or_low = 0, bar["high"], bar["low"]
        else:
            session_bar_index += 1
            if session_bar_index < params.opening_range_bars:
                or_high, or_low = max(or_high, bar["high"]), min(or_low, bar["low"])
        opening_range_done = session_bar_index >= params.opening_range_bars
        if not waves:
            waves.append(_new_wave(timestamp, bar, min_wave_change))
        elif is_session_open_bar:
            _end_wave_at_session_close(waves[-1])
            new_wave = _new_wave(timestamp, bar, min_wave_change)
            waves[-1].next_wave = new_wave
            waves.append(new_wave)
        else:
            waves[-1].minimum_wave_price_change = min_wave_change
            new_wave = waves[-1].count(timestamp, bar, time_increment=BAR_INTERVAL)
            if new_wave:
                waves.append(new_wave)
        # the bar on which the turn became known (the wave itself is back-dated to the bar after the extreme)
        waves[-1].confirmed_at = getattr(waves[-1], "confirmed_at", None) or timestamp

        if is_session_open_bar:
            bounce_setup = None
        elif new_wave and params.deep_bounce != "off":
            bounce_lookback = select_lookback_waves(waves[:-1], params.lookback_waves, params.lookback_bars)
            bounce_setup = new_bounce_setup(
                waves[-2], bounce_lookback, params.deep_wave_ratio, params.deep_bounce,
                params.deep_bounce_target_fib, params.deep_bounce_stop_buffer,
            ) or bounce_setup

        if is_session_open_bar:
            pullback_setup = None
        elif new_wave and params.wave_pullback != "off":
            impulse_lookback = select_lookback_waves(waves[:-1], params.lookback_waves, params.lookback_bars)
            pullback_setup = new_pullback_setup(
                waves[-2], impulse_lookback, params.strong_wave_ratio, params.wave_pullback,
                params.pullback_touch_fib, params.pullback_floor_fib, params.pullback_stop_fib,
                params.pullback_target_ext,
            ) or pullback_setup

        current_wave = waves[-1]
        lookback = select_lookback_waves(waves[:-1], params.lookback_waves, params.lookback_bars)
        box = find_consolidation(
            lookback, params.min_box_waves, params.small_wave_ratio, params.max_box_height_ratio
        )

        box_key = (box["start"], box["end"]) if box else None
        if box_key is None or box_key in retired_box_keys:
            current_box = None
        elif current_box is None or box_key != (current_box["start"], current_box["end"]):
            current_box = dict(
                box,
                mode="reversion" if is_reversion_box(box, params.reversion_box_bars) else "breakout",
                active_until=timestamp,
                breakout_at=None,
                breakdown_at=None,
                fade_short_at=None,
                fade_long_at=None,
            )
            boxes.append(current_box)
        else:
            current_box["active_until"] = timestamp
        active_box = current_box

        close = bar["close"]
        bias = None
        if params.regime_switch == "opening-range" and opening_range_done:
            bias = opening_range_bias(
                close, or_high, or_low, row.get("ma_200"), float(avg_bar_range[timestamp]),
                params.max_ma200_distance_bars,
            )
        regime = f"or-{bias}" if bias else ma_stack_regime(row)
        if active_box and (bias or active_box["mode"] == "reversion"):
            long_rr = reversion_box_risk_reward("up", close, lookback, active_box, params.min_risk_pct)
            short_rr = reversion_box_risk_reward("down", close, lookback, active_box, params.min_risk_pct)
        else:
            long_rr = risk_reward(
                "up", close, lookback, active_box, params.min_risk_pct, params.box_stop_ratio
            )
            short_rr = risk_reward(
                "down", close, lookback, active_box, params.min_risk_pct, params.box_stop_ratio
            )

        if not active_box or not params.box_signals:
            name = None
        elif bias:
            name = _bias_fade_signal(active_box, close, bias)
        else:
            name = _box_signal(active_box, close)
        signal = None
        if name:
            reversed_fade = {"breakout": "fade_short", "breakdown": "fade_long"}.get(name)
            signal = {
                "time": timestamp,
                "signal": name,
                "gap": is_session_open_bar and active_box["end"].date() < session,
                "price": close,
                "box_low": active_box["low"],
                "box_high": active_box["high"],
                "box_mode": active_box["mode"],
                "reverses": reversed_fade if reversed_fade and active_box[f"{reversed_fade}_at"] else None,
                "risk_reward": long_rr if name in LONG_SIGNALS else short_rr,
                "regime": regime,
                "bias": bias,
            }
            active_box[f"{name}_at"] = timestamp
            edge = active_box["high"] if name in UPPER_EDGE_SIGNALS else active_box["low"]
            tolerance = params.repeat_overlap_bars * float(session_avg_bar_range[timestamp])
            if signal["gap"] and not params.gap_signals:
                gap_skipped_signals.append(signal)
                signal = None
            elif params.regime_switch != "off" and not bias and not regime_allows(name, regime):
                regime_skipped_signals.append(signal)
                signal = None
            elif signal["reverses"] and not params.stop_and_reverse:
                reversal_skipped_signals.append(signal)
                signal = None
            elif _repeat_is_suppressed(last_fired.get(name), edge, session, tolerance):
                suppressed_signals.append(signal)
                signal = None
            else:
                signals.append(signal)
                last_fired = {name: {"edge": edge, "session": session}}

        drive_signal = None
        if params.opening_drive != "off" and session_bar_index == 0:
            drive = opening_drive_signal(bar, params.opening_drive)
            if drive:
                drive_name, drive_stop = drive
                drive_signal = {
                    "time": timestamp,
                    "signal": drive_name,
                    "gap": False,
                    "price": close,
                    "box_low": bar["low"],
                    "box_high": bar["high"],
                    "box_mode": "opening",
                    "reverses": None,
                    "risk_reward": opening_drive_risk_reward(
                        "up" if drive_name == "drive_long" else "down", close, drive_stop, lookback,
                        params.min_risk_pct,
                    ),
                    "regime": regime,
                    "bias": bias,
                }
                signals.append(drive_signal)

        fade_signal = None
        if params.drive_fade != "off" and session_bar_index == 0:
            fade = drive_fade_signal(bar, params.drive_fade, params.drive_fade_stop_buffer)
            fade_rr = fade and drive_fade_risk_reward(
                "up" if fade[0] == "drive_fade_long" else "down", close, fade[1], fade[2], params.min_risk_pct)
            if fade_rr:
                fade_signal = {
                    "time": timestamp,
                    "signal": fade[0],
                    "gap": False,
                    "price": close,
                    "box_low": bar["low"],
                    "box_high": bar["high"],
                    "box_mode": "opening",
                    "reverses": None,
                    "risk_reward": fade_rr,
                    "regime": regime,
                    "bias": bias,
                }
                signals.append(fade_signal)

        pullback_signal = None
        if pullback_setup:
            outcome = advance_pullback_setup(pullback_setup, bar)
            if outcome == "fire":
                pullback_signal = {
                    "time": timestamp,
                    "signal": "pullback_long" if pullback_setup["direction"] == "up" else "pullback_short",
                    "gap": False,
                    "price": close,
                    "box_low": pullback_setup["low"],
                    "box_high": pullback_setup["high"],
                    "box_mode": "impulse",
                    "reverses": None,
                    "risk_reward": pullback_risk_reward(pullback_setup, close, params.min_risk_pct),
                    "regime": regime,
                    "bias": bias,
                }
                signals.append(pullback_signal)
            if outcome:
                pullback_setup = None

        if is_session_open_bar and previous_close is not None:
            session_closes.append(previous_close)
        previous_close = close
        overnight_signal = None
        if (params.overnight_hold != "off" and timestamp.time() >= OVERNIGHT_ENTRY_TIME
                and overnight_filter_ok(params.overnight_hold, session_closes + [close])):
            overnight_signal = {
                "time": timestamp,
                "signal": "overnight_long",
                "gap": False,
                "price": close,
                "box_low": None,
                "box_high": None,
                "box_mode": "overnight",
                "reverses": None,
                "risk_reward": {"entry": close, "stop": None, "target": None,
                                "risk": close * OVERNIGHT_NOMINAL_RISK_PCT, "reward": None, "rr": None},
                "regime": regime,
                "bias": bias,
            }
            signals.append(overnight_signal)

        bounce_signal = None
        if bounce_setup:
            outcome = advance_bounce_setup(bounce_setup, bar)
            if outcome == "fire":
                bounce_signal = {
                    "time": timestamp,
                    "signal": "bounce_long" if bounce_setup["side"] == "up" else "bounce_short",
                    "gap": False,
                    "price": close,
                    "box_low": bounce_setup["low"],
                    "box_high": bounce_setup["high"],
                    "box_mode": "deep wave",
                    "reverses": None,
                    "risk_reward": bounce_risk_reward(bounce_setup, close, params.min_risk_pct),
                    "regime": regime,
                    "bias": bias,
                }
                signals.append(bounce_signal)
            if outcome:
                bounce_setup = None

        second_wave_signal = None
        if (params.second_wave != "off" and new_wave and not is_session_open_bar
                and timestamp.time() <= params.second_wave_latest_entry
                and not (params.second_wave_once_per_session and second_wave_session == session)):
            dip_lookback = select_lookback_waves(waves[:-1], params.lookback_waves, params.lookback_bars)
            dip_setup = new_second_wave_setup(
                waves[-2], dip_lookback, params.second_wave_window, params.second_wave_ratio,
                params.second_wave_target_fib, params.second_wave_stop_buffer,
            )
            dip_rr = dip_setup and second_wave_risk_reward(dip_setup, close, params.min_risk_pct)
            if dip_rr:
                second_wave_signal = {
                    "time": timestamp,
                    "signal": "second_wave_long",
                    "gap": False,
                    "price": close,
                    "box_low": dip_setup["low"],
                    "box_high": dip_setup["high"],
                    "box_mode": "morning dip",
                    "reverses": None,
                    "risk_reward": dip_rr,
                    "regime": regime,
                    "bias": bias,
                    "dip_low_time": dip_setup["low_time"],
                    "dip_ratio": dip_setup["ratio"],
                }
                signals.append(second_wave_signal)
                second_wave_session = session

        if active_box:
            if active_box["mode"] == "reversion":
                retire = active_box["breakout_at"] is not None or active_box["breakdown_at"] is not None
            else:
                retire = current_wave.price_range() > params.small_wave_ratio * active_box["median_wave_size"]
            if retire:
                retired_box_keys.add(box_key)
                current_box = None

        snapshot = {
            "time": timestamp,
            "close": close,
            "wave_number": len(waves),
            "lookback_waves": len(lookback),
            "lookback_up_waves": sum(1 for wave in lookback if wave.direction() == "up"),
            "lookback_down_waves": sum(1 for wave in lookback if wave.direction() == "down"),
            "current_wave_direction": current_wave.direction(),
            "current_wave_length": current_wave.length(),
            "box_low": active_box["low"] if active_box else None,
            "box_high": active_box["high"] if active_box else None,
            "box_mode": active_box["mode"] if active_box else None,
            "regime": regime,
            "bias": bias,
            "or_high": or_high if opening_range_done else None,
            "or_low": or_low if opening_range_done else None,
            "signal": " + ".join(
                _signal_label(fired)
                for fired in (signal, drive_signal, fade_signal, pullback_signal, bounce_signal, second_wave_signal,
                              overnight_signal)
                if fired
            ) or None,
            "min_wave_price_change": min_wave_change,
        }
        for period in MA_PERIODS:
            column = f"ma_{period}"
            if column in row:
                snapshot[column] = None if pd.isna(row[column]) else float(row[column])
        for side, result in (("long", long_rr), ("short", short_rr)):
            for field in ("stop", "target", "rr"):
                snapshot[f"{side}_{field}"] = result[field] if result else None
        snapshots.append(snapshot)

    earnings_skipped_signals = []
    if earnings_windows is not None:
        kept = []
        for fired in signals:
            mode = params.earnings
            if mode == "off" and fired["signal"] == "overnight_long" and params.overnight_skip_earnings:
                mode = "skip"
            inside = in_earnings_window(fired, earnings_windows)
            dropped = (mode == "skip" and inside) or (mode == "only" and not inside)
            (earnings_skipped_signals if dropped else kept).append(fired)
        signals = kept

    if waves:
        snapshot_frame = pd.DataFrame(snapshots).set_index("time")
    else:
        snapshot_frame = pd.DataFrame()
    return {
        "snapshots": snapshot_frame,
        "waves": waves,
        "boxes": boxes,
        "signals": signals,
        "suppressed_signals": suppressed_signals,
        "regime_skipped_signals": regime_skipped_signals,
        "reversal_skipped_signals": reversal_skipped_signals,
        "gap_skipped_signals": gap_skipped_signals,
        "earnings_skipped_signals": earnings_skipped_signals,
        "earnings_windows": earnings_windows,
    }


def _signal_label(signal):
    name = signal["signal"].replace("_", " ")
    return f"gap {name}" if signal["gap"] else name


def _signal_range_text(signal):
    if signal["box_mode"] == "opening":
        return f"first bar {signal['box_low']:.2f}-{signal['box_high']:.2f}"
    if signal["box_mode"] == "impulse":
        return f"impulse {signal['box_low']:.2f}-{signal['box_high']:.2f}"
    if signal["box_mode"] == "deep wave":
        return f"deep wave {signal['box_low']:.2f}-{signal['box_high']:.2f}"
    if signal["box_mode"] == "morning dip":
        return f"morning dip {signal['box_low']:.2f}-{signal['box_high']:.2f}"
    if signal["box_mode"] == "overnight":
        return "market-on-close entry"
    return f"{signal['box_mode']} box {signal['box_low']:.2f}-{signal['box_high']:.2f}"


def _rr_text(signal, width=""):
    rr = signal["risk_reward"]
    if signal["signal"] == "overnight_long":
        return "hold to next open"
    if not rr:
        return "R/R n/a"
    return f"R/R {rr['rr']:{width}.2f}  stop {rr['stop']:.2f}  target {rr['target']:.2f}"


def _fmt(value, spec=".2f"):
    return "n/a" if value is None or pd.isna(value) else format(value, spec)


def _bar_hover_text(snapshot):
    ma_text = " ".join(
        f"MA{period} {_fmt(snapshot.get(f'ma_{period}'))}" for period in MA_PERIODS
    )
    box_text = (
        f"{snapshot['box_mode']} box {_fmt(snapshot['box_low'])}-{_fmt(snapshot['box_high'])}"
        if snapshot["box_low"] is not None and not pd.isna(snapshot["box_low"]) else "no box"
    )
    return (
        f"close {_fmt(snapshot['close'])}  regime {snapshot['regime']}<br>{ma_text}<br>"
        f"wave #{snapshot['wave_number']} {snapshot['current_wave_direction']}"
        f" ({snapshot['current_wave_length']} bars)<br>"
        f"lookback {snapshot['lookback_waves']} waves:"
        f" {snapshot['lookback_up_waves']} up / {snapshot['lookback_down_waves']} down<br>"
        f"{box_text}<br>"
        f"long R/R {_fmt(snapshot['long_rr'])} (stop {_fmt(snapshot['long_stop'])},"
        f" tgt {_fmt(snapshot['long_target'])})<br>"
        f"short R/R {_fmt(snapshot['short_rr'])} (stop {_fmt(snapshot['short_stop'])},"
        f" tgt {_fmt(snapshot['short_target'])})"
    )


def _chart_time(timestamp):
    """ET wall-clock time without tz, so plotly's hour rangebreaks line up with market hours."""
    return timestamp.tz_localize(None) if timestamp.tzinfo else timestamp


def _missing_session_opens(index):
    """09:30 of each weekday with no bars (holidays) between the first and last bar.

    Paired with a session-length `dvalue` so the holiday break covers only 09:30-16:00;
    a full-day break would overlap the overnight hour break, which plotly renders wrongly.
    """
    sessions = set(index.date)
    weekdays = pd.bdate_range(index[0].date(), index[-1].date())
    return [f"{day:%Y-%m-%d} 09:30" for day in weekdays if day.date() not in sessions]


def _wave_leg_trace(waves, direction, color):
    xs, ys, texts = [], [], []
    for wave in waves:
        if wave.direction() != direction:
            continue
        start, end = wave_start_price(wave), wave_end_price(wave)
        text = (
            f"{direction} wave {wave.start:%m-%d %H:%M} -> {wave_end_time(wave):%H:%M}<br>"
            f"{start:.2f} -> {end:.2f} ({(end / start - 1) * 100:+.2f}%, {wave.length()} bars)"
        )
        xs += [_chart_time(wave.start), _chart_time(wave_end_time(wave)), None]
        ys += [start, end, None]
        texts += [text, text, None]
    return go.Scatter(
        x=xs, y=ys, text=texts, hoverinfo="text", mode="lines+markers",
        line=dict(color=color, width=2), marker=dict(size=4), name=f"{direction} waves",
    )


def build_chart(ticker, bars, result, display_start):
    shown_bars = bars[bars.index >= display_start]
    snapshots = result["snapshots"].loc[shown_bars.index]
    waves = [wave for wave in result["waves"] if wave.start >= display_start]
    boxes = [box for box in result["boxes"] if box["active_until"] >= display_start]
    signals = [signal for signal in result["signals"] if signal["time"] >= display_start]

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.75, 0.25]
    )
    times = shown_bars.index.tz_localize(None)
    fig.add_trace(go.Candlestick(
        x=times, open=shown_bars["open"], high=shown_bars["high"],
        low=shown_bars["low"], close=shown_bars["close"], name=ticker, hoverinfo="skip",
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=times, y=snapshots["close"], mode="markers", marker=dict(opacity=0),
        text=[_bar_hover_text(row) for _, row in snapshots.iterrows()], hoverinfo="text",
        name="bar stats", showlegend=False,
    ), row=1, col=1)
    for period in MA_PERIODS:
        fig.add_trace(go.Scatter(
            x=times, y=shown_bars[f"ma_{period}"], mode="lines",
            line=dict(color=MA_COLORS[period], width=1), name=f"MA{period}", hoverinfo="skip",
        ), row=1, col=1)
    for column, label in (("or_high", "OR high"), ("or_low", "OR low")):
        fig.add_trace(go.Scatter(
            x=times, y=snapshots[column], mode="lines", connectgaps=False,
            line=dict(color="grey", width=1, dash="dot"), name=label, hoverinfo="skip",
            legendgroup="opening range", showlegend=column == "or_high",
        ), row=1, col=1)
    fig.add_trace(_wave_leg_trace(waves, "up", "#2ca02c"), row=1, col=1)
    fig.add_trace(_wave_leg_trace(waves, "down", "#d62728"), row=1, col=1)

    for box in boxes:
        fig.add_shape(
            type="rect", xref="x", yref="y", x0=_chart_time(max(box["start"], display_start)),
            x1=_chart_time(box["active_until"]), y0=box["low"], y1=box["high"],
            fillcolor=BOX_COLORS[box["mode"]].format(alpha=0.15),
            line=dict(color=BOX_COLORS[box["mode"]].format(alpha=0.6), width=1),
        )

    marker_styles = (
        ("breakout", "triangle-up", "#2ca02c"),
        ("breakdown", "triangle-down", "#d62728"),
        ("gap breakout", "triangle-up-open", "#2ca02c"),
        ("gap breakdown", "triangle-down-open", "#d62728"),
        ("fade long", "triangle-up", "#17becf"),
        ("fade short", "triangle-down", "#ff7f0e"),
        ("gap fade long", "triangle-up-open", "#17becf"),
        ("gap fade short", "triangle-down-open", "#ff7f0e"),
        ("drive long", "diamond", "#2ca02c"),
        ("drive short", "diamond", "#d62728"),
        ("drive fade long", "diamond-open", "#2ca02c"),
        ("drive fade short", "diamond-open", "#d62728"),
        ("pullback long", "circle", "#2ca02c"),
        ("pullback short", "circle", "#d62728"),
        ("bounce long", "star", "#2ca02c"),
        ("bounce short", "star", "#d62728"),
        ("second wave long", "hexagon", "#2ca02c"),
        ("overnight long", "square", "#9467bd"),
    )
    for kind, symbol, color in marker_styles:
        picked = [signal for signal in signals if _signal_label(signal) == kind]
        texts = []
        for signal in picked:
            rr_text = _rr_text(signal)
            reverses_text = f" (stops & reverses {signal['reverses'].replace('_', ' ')})" if signal["reverses"] else ""
            texts.append(
                f"{kind}{reverses_text} {signal['time']:%m-%d %H:%M} @ {signal['price']:.2f}<br>"
                f"{_signal_range_text(signal)}<br>{rr_text}"
            )
        fig.add_trace(go.Scatter(
            x=[_chart_time(signal["time"]) for signal in picked], y=[signal["price"] for signal in picked],
            mode="markers", marker=dict(symbol=symbol, size=13, color=color, line=dict(width=2, color=color)),
            text=texts, hoverinfo="text", name=kind,
        ), row=1, col=1)

    reaction_days = sorted((result.get("earnings_windows") or {}).get("reaction", ()))
    for day in reaction_days:
        opening = shown_bars.index[shown_bars.index.date == day]
        if len(opening):
            fig.add_vline(x=_chart_time(opening[0]), line=dict(color="#8c564b", width=1, dash="dash"), row=1, col=1)
            fig.add_annotation(x=_chart_time(opening[0]), y=1, yref="y domain", text="earnings", showarrow=False,
                               font=dict(color="#8c564b", size=10), xanchor="left", row=1, col=1)

    for side, color in (("long", "#2ca02c"), ("short", "#d62728")):
        fig.add_trace(go.Scatter(
            x=times, y=snapshots[f"{side}_rr"].clip(upper=RR_DISPLAY_CAP), mode="lines",
            line=dict(color=color, width=1), name=f"{side} R/R",
        ), row=2, col=1)
    fig.add_shape(
        type="line", xref="paper", yref="y2", x0=0, x1=1, y0=1, y1=1,
        line=dict(color="grey", width=1, dash="dot"),
    )

    rangebreaks = [
        dict(bounds=["sat", "mon"]),
        dict(bounds=[16, 9.5], pattern="hour"),
        dict(values=_missing_session_opens(shown_bars.index), dvalue=SESSION_LENGTH_MS),
    ]
    fig.update_xaxes(rangebreaks=rangebreaks, rangeslider_visible=False)
    fig.update_yaxes(title_text="price", row=1, col=1)
    fig.update_yaxes(title_text=f"R/R (cap {RR_DISPLAY_CAP:g})", row=2, col=1)
    fig.update_layout(
        title=f"{ticker} waves, consolidation and risk/reward"
              f" ({shown_bars.index[0]:%Y-%m-%d} .. {shown_bars.index[-1]:%Y-%m-%d})",
        height=900, hovermode="closest",
    )
    return fig


def _print_ticker_summary(ticker, result, display_start, chart_path):
    snapshots = result["snapshots"]
    shown_waves = [wave for wave in result["waves"] if wave.df.index[-1] >= display_start]
    shown_signals = [signal for signal in result["signals"] if signal["time"] >= display_start]
    suppressed = [signal for signal in result["suppressed_signals"] if signal["time"] >= display_start]
    regime_skipped = [signal for signal in result["regime_skipped_signals"] if signal["time"] >= display_start]
    reversal_skipped = [signal for signal in result["reversal_skipped_signals"] if signal["time"] >= display_start]
    gap_skipped = [signal for signal in result["gap_skipped_signals"] if signal["time"] >= display_start]
    earnings_skipped = [signal for signal in result["earnings_skipped_signals"] if signal["time"] >= display_start]
    last = snapshots.iloc[-1]

    print("\n" + "=" * 100)
    print(
        f"{ticker}   {len(shown_waves)} waves"
        f" ({sum(1 for w in shown_waves if w.direction() == 'up')} up /"
        f" {sum(1 for w in shown_waves if w.direction() == 'down')} down)"
        + "".join(
            f"   {sum(1 for s in shown_signals if s['signal'] == name)} {name.replace('_', ' ')}"
            for name in ("breakout", "breakdown", "fade_long", "fade_short", "drive_long", "drive_short",
                         "drive_fade_long", "drive_fade_short", "pullback_long", "pullback_short", "bounce_long", "bounce_short",
                         "second_wave_long", "overnight_long")
            if not name.startswith(("drive", "pullback", "bounce", "second_wave", "overnight"))
            or any(s["signal"] == name for s in shown_signals)
        )
        + f"   ({sum(1 for s in shown_signals if s['gap'])} gap,"
        f" {sum(1 for s in shown_signals if s['reverses'])} stop-and-reverse,"
        f" {len(suppressed)} repeats suppressed, {len(regime_skipped)} skipped by regime,"
        f" {len(reversal_skipped)} stop-and-reverse skipped"
        + (f", {len(gap_skipped)} gap skipped" if gap_skipped else "")
        + (f", {len(earnings_skipped)} earnings skipped" if earnings_skipped else "") + ")"
    )
    reaction_days = sorted(d for d in (result.get("earnings_windows") or {}).get("reaction", ())
                           if d >= display_start.date())
    if reaction_days:
        print("earnings reaction sessions: " + ", ".join(f"{d:%Y-%m-%d}" for d in reaction_days))
    print("=" * 100)
    for signal in shown_signals:
        rr_text = _rr_text(signal, width="5")
        print(
            f"  {signal['time']:%Y-%m-%d %H:%M}  {_signal_label(signal):14}  @ {signal['price']:.2f}"
            f"  {signal['regime']:5}"
            f"  {_signal_range_text(signal):31}  {rr_text}"
            + ("  (stop & reverse)" if signal["reverses"] else "")
        )
    print(f"latest {snapshots.index[-1]:%Y-%m-%d %H:%M}")
    print("  " + _bar_hover_text(last).replace("<br>", "\n  "))
    print(f"chart: {chart_path}")


def _time_window(text):
    """'HH:MM-HH:MM' -> (time, time)."""
    try:
        start, end = (time.fromisoformat(part.strip()) for part in text.split("-"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected HH:MM-HH:MM, got {text!r}")
    if end < start:
        raise argparse.ArgumentTypeError(f"window end {end:%H:%M} is before its start {start:%H:%M}")
    return start, end


def add_strategy_arguments(parser):
    """Signal options shared by this script and the backtest; read back with params_from_args."""
    lookback = parser.add_mutually_exclusive_group()
    lookback.add_argument(
        "--lookback-waves", type=int, default=DEFAULT_LOOKBACK_WAVES,
        help=f"Finished waves in the stats window (default: {DEFAULT_LOOKBACK_WAVES})",
    )
    lookback.add_argument(
        "--lookback-bars", type=int,
        help="Use the most recent finished waves covering at least this many bars instead",
    )
    parser.add_argument(
        "--min-box-waves", type=int, default=DEFAULT_MIN_BOX_WAVES,
        help=f"Consecutive small waves a box needs (default: {DEFAULT_MIN_BOX_WAVES})",
    )
    parser.add_argument(
        "--small-wave-ratio", type=float, default=DEFAULT_SMALL_WAVE_RATIO,
        help="Box waves must be <= this x the median lookback wave size"
             f" (default: {DEFAULT_SMALL_WAVE_RATIO:g})",
    )
    parser.add_argument(
        "--max-box-height-ratio", type=float, default=DEFAULT_MAX_BOX_HEIGHT_RATIO,
        help="Box height must be <= this x the median lookback wave size"
             f" (default: {DEFAULT_MAX_BOX_HEIGHT_RATIO:g})",
    )
    parser.add_argument(
        "--box-stop-ratio", type=float, default=DEFAULT_BOX_STOP_RATIO,
        help="Stop distance back inside the box from the breakout edge, as a fraction of"
             f" box height (default: {DEFAULT_BOX_STOP_RATIO:g}; 1.0 = opposite box edge)",
    )
    parser.add_argument(
        "--reversion-box-bars", type=float, default=DEFAULT_REVERSION_BOX_BARS,
        help="Boxes at least this many average in-box bar lengths tall are traded as a range"
             f" (fade the edges, stop-and-reverse on the break) (default: {DEFAULT_REVERSION_BOX_BARS:g})",
    )
    parser.add_argument(
        "--regime-switch", default="ma-stack", choices=REGIME_SWITCHES,
        help="ma-stack: trend up (MA8>MA20>MA50>MA200) fires only breakouts, trend down only"
             " breakdowns, range only fades; opening-range: below the opening range and near"
             " MA200 only shorts box tops, above it only buys box bottoms, otherwise ma-stack;"
             " off: fire every signal (default: ma-stack)",
    )
    parser.add_argument(
        "--stop-and-reverse", action="store_true",
        help="Fire the breakout/breakdown that stops a wide-box fade out and reverses it"
             " (default: off)",
    )
    parser.add_argument(
        "--drive-fade", default="off", choices=DRIVE_FADE_MODES,
        help="Fade the session's first bar: green -> drive fade short, red -> drive fade long; stop beyond the"
             " bar's extreme, target its other extreme; both, long or short (default: off)",
    )
    parser.add_argument(
        "--drive-fade-stop-buffer", type=float, default=DEFAULT_DRIVE_FADE_STOP_BUFFER,
        help="Drive fade stop beyond the first bar's extreme, as a fraction of its range"
             f" (default: {DEFAULT_DRIVE_FADE_STOP_BUFFER:g})",
    )
    parser.add_argument(
        "--opening-drive", default="off", choices=OPENING_DRIVE_MODES,
        help="Signal on the session's first bar: green -> drive long, red -> drive short, stop at"
             " the bar's extreme; both, long or short (default: off)",
    )
    parser.add_argument(
        "--overnight-hold", default="off", choices=OVERNIGHT_HOLD_MODES,
        help="Buy the session's 15:55 close and exit at the next open; always, or filtered by the daily"
             " trend: ma200 (close above the daily MA200, recommended), ma20-ma200, ma50-rising (default: off)",
    )
    parser.add_argument(
        "--earnings", default="off", choices=EARNINGS_MODES,
        help="Earnings calendar (Yahoo, cached): skip drops trades that carry an earnings reaction (the"
             " overnight hold into a release and intraday signals on the reacting session), only keeps them"
             " alone; the reacting sessions are marked on the chart (default: off)",
    )
    parser.add_argument(
        "--overnight-include-earnings", dest="overnight_skip_earnings", action="store_false",
        help="Hold overnight into an earnings release too (by default the overnight hold skips the session"
             " before a reacting session, even with --earnings off)",
    )
    parser.add_argument(
        "--deep-bounce", default="off", choices=DEEP_BOUNCE_MODES,
        help="Buy the first green bar after a deep down wave (short the mirror after a big up wave);"
             " both, long or short (default: off)",
    )
    parser.add_argument(
        "--deep-wave-ratio", type=float, default=DEFAULT_DEEP_WAVE_RATIO,
        help=f"A wave is deep when it is at least this many x the median lookback wave size (default: {DEFAULT_DEEP_WAVE_RATIO:g})",
    )
    parser.add_argument(
        "--deep-bounce-target-fib", type=float, default=DEFAULT_DEEP_BOUNCE_TARGET_FIB,
        help="Deep bounce target as a fraction of the wave back from its extreme (0.5 = half way, 1.0 = its"
             f" start) (default: {DEFAULT_DEEP_BOUNCE_TARGET_FIB:g})",
    )
    parser.add_argument(
        "--deep-bounce-stop-buffer", type=float, default=DEFAULT_DEEP_BOUNCE_STOP_BUFFER,
        help="Deep bounce stop beyond the wave extreme, as a fraction of the wave size"
             f" (default: {DEFAULT_DEEP_BOUNCE_STOP_BUFFER:g})",
    )
    parser.add_argument(
        "--second-wave", default="off", choices=SECOND_WAVE_MODES,
        help="Morning dip \"second wave\" long entry: buy the wave module's turn up from a morning dip (default: off)",
    )
    parser.add_argument(
        "--second-wave-window", type=_time_window,
        default=DEFAULT_SECOND_WAVE_WINDOW,
        help="The dip's low must fall inside this HH:MM-HH:MM window (default: "
             f"{DEFAULT_SECOND_WAVE_WINDOW[0]:%H:%M}-{DEFAULT_SECOND_WAVE_WINDOW[1]:%H:%M})",
    )
    parser.add_argument(
        "--second-wave-ratio", type=float, default=DEFAULT_SECOND_WAVE_RATIO,
        help=f"Minimum dip size as a multiple of the median lookback wave size (default: {DEFAULT_SECOND_WAVE_RATIO:g})",
    )
    parser.add_argument(
        "--second-wave-target-fib", type=float, default=DEFAULT_SECOND_WAVE_TARGET_FIB,
        help=f"Target as a fraction of the dip back up from its low (default: {DEFAULT_SECOND_WAVE_TARGET_FIB:g})",
    )
    parser.add_argument(
        "--second-wave-stop-buffer", type=float, default=DEFAULT_SECOND_WAVE_STOP_BUFFER,
        help="Stop below the dip's lowest low, as a fraction of the dip size"
             f" (default: {DEFAULT_SECOND_WAVE_STOP_BUFFER:g})",
    )
    parser.add_argument(
        "--second-wave-latest-entry", type=time.fromisoformat, default=DEFAULT_SECOND_WAVE_LATEST_ENTRY,
        help="Skip a turn confirmed on a bar starting after this HH:MM; a turn on that bar itself enters at its close"
             f" (default: {DEFAULT_SECOND_WAVE_LATEST_ENTRY:%H:%M})",
    )
    parser.add_argument(
        "--no-box-signals", dest="box_signals", action="store_false",
        help="Turn off every box signal (breakouts, breakdowns, fades); boxes are still drawn",
    )
    parser.add_argument(
        "--no-gap-signals", dest="gap_signals", action="store_false",
        help="Drop box signals fired on a session's first bar from an earlier session's box",
    )
    parser.add_argument(
        "--wave-pullback", default="off", choices=WAVE_PULLBACK_MODES,
        help="Buy the bounce after a strong up wave pulls back to its 38.2-61.8%% retracement"
             " (short the mirror); stop at 78.6%%, target the impulse extreme; both, long or short"
             " (default: off)",
    )
    parser.add_argument(
        "--strong-wave-ratio", type=float, default=DEFAULT_STRONG_WAVE_RATIO,
        help="A wave is an impulse when it is at least this many x the median lookback wave size"
             f" (default: {DEFAULT_STRONG_WAVE_RATIO:g})",
    )
    for flag, default, meaning in (
        ("--pullback-touch-fib", PULLBACK_TOUCH_FIB, "retracement the pullback must touch"),
        ("--pullback-floor-fib", PULLBACK_FLOOR_FIB, "deepest retracement an entry bar may close at"),
        ("--pullback-stop-fib", PULLBACK_STOP_FIB, "retracement where the stop sits (1.0 = impulse start)"),
        ("--pullback-target-ext", 1.0, "target = impulse start + this x impulse size (1.0 = impulse extreme)"),
    ):
        parser.add_argument(flag, type=float, default=default, help=f"Wave pullback: {meaning} (default: {default:g})")
    parser.add_argument(
        "--opening-range-bars", type=int, default=DEFAULT_OPENING_RANGE_BARS,
        help=f"5-min bars in the opening range, normally 3-6 (default: {DEFAULT_OPENING_RANGE_BARS})",
    )
    parser.add_argument(
        "--max-ma200-distance-bars", type=float, default=DEFAULT_MAX_MA200_DISTANCE_BARS,
        help="opening-range bias only applies within this many average bar ranges of MA200"
             f" (default: {DEFAULT_MAX_MA200_DISTANCE_BARS:g})",
    )
    parser.add_argument(
        "--min-risk-pct", type=float, default=0.001,
        help="Risk floor as a fraction of price (default: 0.001 = 0.1%%)",
    )
    parser.add_argument(
        "--min-wave-bar-ranges", type=float, default=DEFAULT_MIN_WAVE_BAR_RANGES,
        help="Wave minimum size before it may end, in average 5-min bar ranges"
             f" (default: {DEFAULT_MIN_WAVE_BAR_RANGES:g})",
    )
    parser.add_argument(
        "--volatility-window-bars", type=int, default=BARS_PER_SESSION,
        help=f"Trailing bars for the average bar range (default: {BARS_PER_SESSION})",
    )
    parser.add_argument(
        "--min-wave-price-change", type=float,
        help="Fixed wave minimum (high-low)/low, overriding --min-wave-bar-ranges",
    )
    parser.add_argument(
        "--repeat-overlap-bars", type=float, default=1.0,
        help="Suppress a same-direction repeat whose box edge is within this many session"
             " average bar ranges of the edge that fired (default: 1.0)",
    )


def params_from_args(args):
    return WaveRiskRewardParams(
        lookback_waves=None if args.lookback_bars else args.lookback_waves,
        lookback_bars=args.lookback_bars,
        min_box_waves=args.min_box_waves,
        small_wave_ratio=args.small_wave_ratio,
        max_box_height_ratio=args.max_box_height_ratio,
        min_risk_pct=args.min_risk_pct,
        box_stop_ratio=args.box_stop_ratio,
        reversion_box_bars=args.reversion_box_bars,
        regime_switch=args.regime_switch,
        stop_and_reverse=args.stop_and_reverse,
        opening_drive=args.opening_drive,
        drive_fade=args.drive_fade,
        drive_fade_stop_buffer=args.drive_fade_stop_buffer,
        wave_pullback=args.wave_pullback,
        strong_wave_ratio=args.strong_wave_ratio,
        pullback_touch_fib=args.pullback_touch_fib,
        pullback_floor_fib=args.pullback_floor_fib,
        pullback_stop_fib=args.pullback_stop_fib,
        pullback_target_ext=args.pullback_target_ext,
        deep_bounce=args.deep_bounce,
        overnight_hold=args.overnight_hold,
        earnings=args.earnings,
        overnight_skip_earnings=args.overnight_skip_earnings,
        deep_wave_ratio=args.deep_wave_ratio,
        deep_bounce_target_fib=args.deep_bounce_target_fib,
        deep_bounce_stop_buffer=args.deep_bounce_stop_buffer,
        second_wave=args.second_wave,
        second_wave_window=args.second_wave_window,
        second_wave_ratio=args.second_wave_ratio,
        second_wave_target_fib=args.second_wave_target_fib,
        second_wave_stop_buffer=args.second_wave_stop_buffer,
        second_wave_latest_entry=args.second_wave_latest_entry,
        box_signals=args.box_signals,
        gap_signals=args.gap_signals,
        opening_range_bars=args.opening_range_bars,
        max_ma200_distance_bars=args.max_ma200_distance_bars,
        minimum_wave_price_change=args.min_wave_price_change,
        min_wave_bar_ranges=args.min_wave_bar_ranges,
        volatility_window_bars=args.volatility_window_bars,
        repeat_overlap_bars=args.repeat_overlap_bars,
    )


def parse_args():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    parser.add_argument(
        "--days", type=int, default=DEFAULT_DAYS,
        help=f"Trailing sessions to display (default: {DEFAULT_DAYS})",
    )
    parser.add_argument("--end", help="Last session YYYY-MM-DD (default: today)")
    parser.add_argument("--feed", default="sip", choices=["sip", "iex"])
    add_strategy_arguments(parser)
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    return parser.parse_args()


def main():
    args = parse_args()
    params = params_from_args(args)
    feed = DataFeed.SIP if args.feed == "sip" else DataFeed.IEX
    requested_end = date.fromisoformat(args.end) if args.end else date.today()
    end_date = clamp_end_for_sip(requested_end, feed)
    warmup = OVERNIGHT_WARMUP_SESSIONS if overnight_needs_history(args.overnight_hold) else WARMUP_SESSIONS
    start_date = end_date - timedelta(days=int((args.days + warmup) * 1.6) + 5)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    all_bars = fetch_bars(args.tickers, start_date, end_date, allow_intraday=True, feed=feed)

    for ticker in args.tickers:
        raw_bars = all_bars.get(ticker)
        if raw_bars is None or raw_bars.empty:
            print(f"{ticker}: no bars between {start_date} and {end_date}")
            continue
        bars = add_moving_averages(regular_hours(raw_bars))
        sessions = sorted(set(bars.index.date))
        display_start = bars.index[bars.index.date >= sessions[-min(args.days, len(sessions))]][0]

        windows = ticker_earnings_windows(ticker, bars) if needs_earnings_calendar(params) else None
        result = analyze_bars(bars, params, windows)
        chart_path = out_dir / f"{ticker}_{display_start:%Y-%m-%d}_{bars.index[-1]:%Y-%m-%d}.html"
        build_chart(ticker, bars, result, display_start).write_html(str(chart_path))
        _print_ticker_summary(ticker, result, display_start, chart_path)


if __name__ == "__main__":
    main()
