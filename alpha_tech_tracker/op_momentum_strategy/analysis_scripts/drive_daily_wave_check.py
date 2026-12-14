"""Opening drive with and without the daily wave model as a direction filter, per ticker.

"Does the drive work on this ticker, and does the daily wave model help it?" For each ticker over `--start`..`--end`:

  drive         first 5-min bar green -> long at its 09:35 close, red -> short; stop on a 5-min close past the first
                bar's low (long) / high (short), filled at that close; else out at the 16:00 close
  daily wave    the session's daily bars replayed day by day through alpha_tech_tracker.wave.Wave (extremes on closes;
                a wave ends once the close retraces `bounce` of its range, after `min_len` days and a `min_chg` move).
                Trend for a session = sign of the previous close vs the last completed wave's end (its high or low),
                known before the open. Several settings (`--wave-settings LEN:BOUNCE:MIN_CHG ...`)
  r10           sign of the 10-session return to the previous close: the momentum baseline the wave must beat

Reports, per ticker:
  books         compounded % by period, total sum / compounded %, max drawdown and win rate for: drive both ways,
                drive only with the daily wave (each setting), drive only with r10, drive long only, drive long only in
                daily up waves, buy and hold, and holding every session open -> close. Full capital per trade.
  with/against  drive bps per trade with vs against the daily wave (each setting) and r10, by period
  overnight     buy and hold split into overnight (previous close -> open) and intraday (open -> close)
and, for several tickers, a one-row-per-ticker summary.

Bars are split-adjusted Alpaca SIP 5-min bars fetched directly (needs ALPACA_API_KEY / ALPACA_SECRET_KEY), regular
hours, sessions whose first bar is 09:30; cached as pickles in `--cache-dir`. Cost `--cost-bps` round trip per trade
(default 2, the 2026-12-12 study's; 5–10 is closer to live fills). Findings and the SNDK / MU / FTNT results:
research/findings/sndk_5min_patterns_2025_2026.md.

  PYTHONPATH=/Users/victorhuang/work/alpha_tech_tracker \\
    python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.drive_daily_wave_check FTNT MU --start 2020-01-01

  # half-year periods, 5 bps, per-session rows to CSV
  ... drive_daily_wave_check SNDK --start 2025-04-01 --periods half --cost-bps 5 --csv-out sndk_sessions.csv
"""

import argparse
import datetime
import os

import numpy as np
import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward import regular_hours
from alpha_tech_tracker.wave import Wave

DEFAULT_COST_BPS = 2.0
DEFAULT_SETTINGS = ("3:0.236:0.10", "5:0.236:0.10", "5:0.382:0.10", "7:0.236:0.15", "3:0.382:0.15")
MAX_WAVE_DAYS = 250
MOMENTUM_SESSIONS = 10
WARMUP_DAYS = 120
DEFAULT_CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "market_data", "cache",
                                 "drive_daily_wave")


def parse_setting(text):
    """'LEN:BOUNCE:MIN_CHG' -> (int, float, float)."""
    try:
        length, bounce, min_chg = text.split(":")
        return int(length), float(bounce), float(min_chg)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected LEN:BOUNCE:MIN_CHG such as 3:0.236:0.10, got {text!r}")


def setting_label(setting):
    length, bounce, min_chg = setting
    return f"len{length} b{bounce:g} m{min_chg:g}"


def fetch_bars(ticker, start, end, cache_dir=DEFAULT_CACHE_DIR):
    """Regular-hours split-adjusted 5-min SIP bars, `start`..`end`, cached as a pickle per ticker and range."""
    path = os.path.join(cache_dir, f"{ticker}_{start}_{end}.pkl")
    if os.path.exists(path):
        return pd.read_pickle(path)
    client = StockHistoricalDataClient(os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY"))
    request = StockBarsRequest(
        symbol_or_symbols=[ticker], timeframe=TimeFrame(5, TimeFrameUnit.Minute),
        start=datetime.datetime.combine(start, datetime.time.min),
        end=datetime.datetime.combine(min(end + datetime.timedelta(days=1), datetime.date.today()), datetime.time.min),
        feed=DataFeed.SIP, adjustment=Adjustment.SPLIT,
    )
    raw = client.get_stock_bars(request).df.xs(ticker, level=0)
    raw.index = raw.index.tz_convert("America/New_York")
    bars = regular_hours(raw[["open", "high", "low", "close"]])
    if end < datetime.date.today():
        os.makedirs(cache_dir, exist_ok=True)
        bars.to_pickle(path)
    return bars


def split_sessions(bars):
    """Return {date: 5-min OHLC array (n x 4)} for sessions whose first bar is 09:30, in date order."""
    out = {}
    for day, frame in bars.groupby(bars.index.date):
        if frame.index[0].time() == datetime.time(9, 30) and len(frame) >= 2:
            out[day] = frame[["open", "high", "low", "close"]].to_numpy(float)
    return out


def drive_trade(session, cost_bps=DEFAULT_COST_BPS):
    """(direction, net bps) of the opening drive for one session; direction 0 (no trade) on a flat first bar."""
    o, h, l, c = session.T
    direction = int(np.sign(c[0] - o[0]))
    if direction == 0:
        return 0, np.nan
    stop = l[0] if direction > 0 else h[0]
    hit = np.flatnonzero(direction * (c[1:] - stop) < 0)
    exit_bar = 1 + hit[0] if len(hit) else len(c) - 1
    return direction, direction * (c[exit_bar] / c[0] - 1) * 1e4 - cost_bps


def daily_wave_trend(daily, setting):
    """Trend after each day's close (+1 / -1, 0 before the first completed wave) and the completed waves."""
    length, bounce, min_chg = setting
    trend, waves, current = [], [], None
    for day, row in daily.iterrows():
        bar = {key: row[key] for key in ("open", "high", "low", "close")}
        if current is None:
            current = _configured(Wave(day, bar, minimum_wave_price_change=min_chg), length, bounce)
        else:
            new_wave = current.count(day, bar, time_increment=datetime.timedelta(days=1))
            if new_wave is not None:
                waves.append(dict(start=current.start, end=current.end, confirmed=day,
                                  direction=1 if current.direction() == "up" else -1, high=current.high, low=current.low))
                current = _configured(new_wave, length, bounce)
        if waves:
            pivot = waves[-1]["high"] if waves[-1]["direction"] > 0 else waves[-1]["low"]
            trend.append(int(np.sign(row["close"] - pivot)))
        else:
            trend.append(0)
    return pd.Series(trend, index=daily.index), pd.DataFrame(waves)


def _configured(wave, length, bounce):
    wave.minimum_wave_length = length
    wave.bounce_threshold = bounce
    wave.maximum_wave_length = MAX_WAVE_DAYS
    return wave


def session_frame(bars, settings, start, cost_bps=DEFAULT_COST_BPS):
    """One row per session from `start`: drive direction / bps, the trends known at the open, open->close, overnight."""
    sessions = split_sessions(bars)
    days = pd.to_datetime(list(sessions))
    daily = pd.DataFrame([[s[0, 0], s[:, 1].max(), s[:, 2].min(), s[-1, 3]] for s in sessions.values()],
                         index=days, columns=["open", "high", "low", "close"])
    frame = pd.DataFrame(index=days)
    drives = [drive_trade(s, cost_bps) for s in sessions.values()]
    frame["drive_dir"] = [d for d, _ in drives]
    frame["drive_bps"] = [b for _, b in drives]
    for setting in settings:
        trend, _ = daily_wave_trend(daily, setting)
        frame[f"trend {setting_label(setting)}"] = trend.shift(1)
    frame["r10"] = np.sign(daily.close.pct_change(MOMENTUM_SESSIONS)).shift(1)
    frame["open_close"] = daily.close / daily.open - 1
    frame["overnight"] = daily.open / daily.close.shift(1) - 1
    return frame[frame.index >= pd.Timestamp(start)]


def period_labels(index, freq):
    if freq == "half":
        return np.array([f"{d.year}H{1 if d.month <= 6 else 2}" for d in index])
    return index.year.astype(str).to_numpy()


def books(frame, settings, cost_bps=DEFAULT_COST_BPS):
    """{book name: per-session return (fraction, 0 on sessions without a trade)}."""
    drive = frame.drive_bps.fillna(0) / 1e4
    direction = frame.drive_dir
    out = {"Drive both ways, every day": drive}
    for setting in settings:
        out[f"Drive only with the daily wave ({setting_label(setting)})"] = drive.where(
            direction == frame[f"trend {setting_label(setting)}"], 0)
    out[f"Drive only with the {MOMENTUM_SESSIONS}-session return"] = drive.where(direction == frame.r10, 0)
    out["Drive long only"] = drive.where(direction > 0, 0)
    first = setting_label(settings[0])
    out[f"Drive long only in daily up waves ({first})"] = drive.where((direction > 0) & (frame[f"trend {first}"] > 0), 0)
    out["Open -> close every session"] = frame.open_close - cost_bps / 1e4
    out["Buy and hold"] = (1 + frame.overnight.fillna(0)) * (1 + frame.open_close) - 1
    return out


def book_table(book_returns, labels):
    rows = []
    for name, ret in book_returns.items():
        row = {"book": name, "trades": int((ret != 0).sum()) if name.startswith("Drive") else np.nan}
        for label in dict.fromkeys(labels):
            row[label] = ((1 + ret[labels == label]).prod() - 1) * 100
        equity = (1 + ret).cumprod()
        row["sum %"] = ret.sum() * 100 if name.startswith("Drive") else np.nan
        row["compounded %"] = (equity.iloc[-1] - 1) * 100
        row["max DD %"] = ((equity / equity.cummax()) - 1).min() * 100
        row["win %"] = (ret[ret != 0] > 0).mean() * 100
        rows.append(row)
    return pd.DataFrame(rows)


def with_against_table(frame, settings, labels):
    """Drive bps per trade with vs against each direction source, by period, plus the overall difference and its t."""
    traded = frame[frame.drive_dir != 0]
    lab = pd.Series(labels, index=frame.index)[traded.index]
    rows = []
    sources = [(setting_label(s), f"trend {setting_label(s)}") for s in settings] + [("r10", "r10")]
    for name, col in sources:
        agree = traded.drive_dir == traded[col]
        for side, mask in (("with", agree), ("against", ~agree & (traded[col] != 0))):
            row = {"direction": name, "side": side, "trades": int(mask.sum())}
            for label in dict.fromkeys(labels):
                row[label] = traded.drive_bps[mask & (lab == label)].mean()
            row["all"] = traded.drive_bps[mask].mean()
            rows.append(row)
        w, a = traded.drive_bps[agree], traded.drive_bps[~agree & (traded[col] != 0)]
        diff = w.mean() - a.mean()
        rows[-1]["with - against"] = diff
        rows[-1]["t"] = diff / np.sqrt(w.var() / len(w) + a.var() / len(a)) if len(w) > 1 and len(a) > 1 else np.nan
    return pd.DataFrame(rows)


def overnight_table(frame, labels):
    rows = []
    for label in list(dict.fromkeys(labels)) + ["All"]:
        mask = np.ones(len(frame), bool) if label == "All" else labels == label
        night = 1 + frame.overnight[mask].fillna(0)
        day = 1 + frame.open_close[mask]
        total = (night * day).prod()
        rows.append({"period": label, "buy and hold %": (total - 1) * 100, "overnight %": (night.prod() - 1) * 100,
                     "intraday %": (day.prod() - 1) * 100,
                     "overnight share of log gain %": np.log(night).sum() / np.log(total) * 100 if total > 1 else np.nan,
                     "avg open->close bps": frame.open_close[mask].mean() * 1e4})
    return pd.DataFrame(rows)


def summary_row(ticker, frame, settings, book_returns):
    first = setting_label(settings[0])
    traded = frame[frame.drive_dir != 0]
    agree = traded.drive_dir == traded[f"trend {first}"]
    against = ~agree & (traded[f"trend {first}"] != 0)

    def comp(name):
        return ((1 + book_returns[name]).prod() - 1) * 100

    def dd(name):
        eq = (1 + book_returns[name]).cumprod()
        return ((eq / eq.cummax()) - 1).min() * 100

    night, day = 1 + frame.overnight.fillna(0), 1 + frame.open_close
    total = (night * day).prod()
    return {"ticker": ticker, "sessions": len(frame),
            "drive both %": comp("Drive both ways, every day"), "DD": dd("Drive both ways, every day"),
            f"with wave ({first}) %": comp(f"Drive only with the daily wave ({first})"),
            "DD ": dd(f"Drive only with the daily wave ({first})"),
            "with r10 %": comp(f"Drive only with the {MOMENTUM_SESSIONS}-session return"),
            "long only %": comp("Drive long only"), "long in up waves %": comp(f"Drive long only in daily up waves ({first})"),
            "with - against bps": traded.drive_bps[agree].mean() - traded.drive_bps[against].mean(),
            "buy and hold %": (total - 1) * 100,
            "overnight share %": np.log(night).sum() / np.log(total) * 100 if total > 1 else np.nan}


def check_ticker(ticker, bars, settings, start, freq="year", cost_bps=DEFAULT_COST_BPS):
    """Print the per-ticker report; return (session frame, summary row)."""
    frame = session_frame(bars, settings, start, cost_bps)
    labels = period_labels(frame.index, freq)
    book_returns = books(frame, settings, cost_bps)
    print(f"\n===== {ticker} {frame.index[0].date()} to {frame.index[-1].date()}, {len(frame)} sessions, "
          f"cost {cost_bps:g} bps round trip")
    print("\nBooks, compounded % by period (full capital per trade):")
    print(book_table(book_returns, labels).round(1).to_string(index=False))
    print("\nDrive bps per trade, with vs against the direction (known at the open):")
    print(with_against_table(frame, settings, labels).round(1).to_string(index=False))
    print("\nBuy and hold, overnight vs intraday:")
    print(overnight_table(frame, labels).round(1).to_string(index=False))
    return frame, summary_row(ticker, frame, settings, book_returns)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("tickers", nargs="+")
    parser.add_argument("--start", type=datetime.date.fromisoformat, default=datetime.date(2020, 1, 1))
    parser.add_argument("--end", type=datetime.date.fromisoformat, default=datetime.date.today())
    parser.add_argument("--periods", choices=("year", "half"), default="year")
    parser.add_argument("--cost-bps", type=float, default=DEFAULT_COST_BPS)
    parser.add_argument("--wave-settings", type=parse_setting, nargs="+",
                        default=[parse_setting(s) for s in DEFAULT_SETTINGS],
                        help="LEN:BOUNCE:MIN_CHG; the first one is used for the long-only and summary books")
    parser.add_argument("--cache-dir", default=DEFAULT_CACHE_DIR)
    parser.add_argument("--csv-out", help="write every ticker's per-session rows to this CSV")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    pd.set_option("display.width", 300)
    pd.set_option("display.max_columns", 40)
    fetch_start = args.start - datetime.timedelta(days=WARMUP_DAYS * 7 // 5)
    frames, summary = [], []
    for ticker in args.tickers:
        bars = fetch_bars(ticker, fetch_start, args.end, args.cache_dir)
        frame, row = check_ticker(ticker, bars, args.wave_settings, args.start, args.periods, args.cost_bps)
        frames.append(frame.assign(ticker=ticker))
        summary.append(row)
    if len(summary) > 1:
        print("\n===== Summary (compounded %, full capital per trade)")
        print(pd.DataFrame(summary).round(1).to_string(index=False))
    if args.csv_out:
        pd.concat(frames).to_csv(args.csv_out, index_label="day")


if __name__ == "__main__":
    main()
