"""Ticker screen walk-forward: replay ticker_screen month by month over a year, with no hindsight (Finding 42).

At each month's first session the screen runs on the daily bars before it (top --top-volume by 126-session median
dollar volume, price >= --min-price, 60-session average range >= --min-range %), the passers are ranked by their last
--lookback sessions of core setups (drive long + overnight long on the nights the overnight trend filter allows, 5
bps) and the top --picks are held for the month, --capital split --picks ways a trade, not compounded.

Per-ticker trades are cached under --cache-dir (one CSV per ticker and window), so reruns and other settings are
quick; a later --end extends the latest earlier window from 30 sessions before its end (checked against the cache on
its last 10 sessions, else replayed in full) instead of replaying the year. The universe is today's listed stocks
plus, with --include-delisted, Alpaca's inactive ones (names delisted since; some may lack data). The price floor
uses the raw (unadjusted) close known at the time, not today's split-adjusted one. The ranking leaves out the
overnight hold entered on the last session before the month (it exits at the month's first open, after the pick). `--rank-shorts gated|all|switched` adds the monitor's drive short + re-entry
(on its gated days, every day, or every day in months that start with QQQ below its 200-day MA) to the ranking; the month's P&L here stays the core setups' (monthly_process_walk_forward
trades the shorts).

  python -m alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_screen_walk_forward --years 2022 2025
"""

import argparse
import os
import re
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.setup_portfolio_check import gated_sessions
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_screen import (
    CORE_LEGS,
    RANK_SHORTS,
    SHORT_GATE,
    SHORT_LEG,
    SWITCH_GATE,
    daily_stats,
    delisted_stocks,
    fetch_assets,
    fetch_daily,
    legs_job,
    screen,
    stock_universe,
)
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_stats_report import clamp_end_for_sip
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_daily_bars
from alpha_tech_tracker.op_momentum_strategy.trend_filters import MARKET_TICKER, market_trend, session_flags

DEFAULT_CACHE = Path(__file__).resolve().parents[1] / "backtest_result" / "ticker_screen_walk_forward"
MIN_TRADES = 10
LEGS_MARGIN_SESSIONS = 5
EXTEND_REPLAY_SESSIONS = 30
EXTEND_CHECK_SESSIONS = 10


def by_date(daily):
    """{ticker: daily bars} with plain date indexes."""
    return {t: f.set_axis([pd.Timestamp(i).date() for i in f.index], axis=0) for t, f in daily.items()}


def month_starts(sessions, year):
    """The first session of each month of the year."""
    starts = {}
    for day in sessions:
        if day.year == year:
            starts.setdefault(day.month, day)
    return [starts[m] for m in sorted(starts)]


def passers_by_month(daily, starts, top_volume, min_range, min_price, raw=None):
    """{month start: [screen passers on the bars before it]}; with `raw` (unadjusted daily bars) the price floor uses the
    raw close then, not the split-adjusted one."""
    out = {}
    for start in starts:
        stats = daily_stats({t: f[f.index < start] for t, f in daily.items()})
        if raw is not None:
            stats["close"] = [_last_close(raw.get(t), start) for t in stats.index]
        out[start] = screen(stats, top_volume, min_range, min_price).index.tolist()
    return out


def _last_close(frame, before):
    if frame is None:
        return float("nan")
    closes = frame[frame.index < before]["Close"]
    return float(closes.iloc[-1]) if len(closes) else float("nan")


def ranking_trades(core, past):
    """The trades the ranking may see: the past sessions' trades, less the overnight holds entered on the last one."""
    seen = core.day.isin(past)
    if past:
        seen &= ~((core.leg == "overnight long") & (core.day == past[-1]))
    return core[seen]


def cache_path(cache_dir, ticker, start, end, short=False):
    return cache_dir / f"{ticker}_{start}_{end}{'_short' if short else ''}.csv"


def replay_window(sessions, earlier, start):
    """(replay start, check sessions) to extend a window cached through `earlier` instead of replaying it from
    `start`: the replay starts EXTEND_REPLAY_SESSIONS sessions before `earlier` and must reproduce the cached trades
    on the last EXTEND_CHECK_SESSIONS sessions before it; None when the window is too short to be worth it."""
    before = [d for d in sessions if start <= d < earlier]
    if len(before) <= EXTEND_REPLAY_SESSIONS:
        return None
    return before[-EXTEND_REPLAY_SESSIONS], set(before[-EXTEND_CHECK_SESSIONS:])


def trade_days(column):
    return pd.Series([date.fromisoformat(str(d)[:10]) for d in column], index=column.index, dtype=object)


def _comparable(trades):
    out = trades.copy()
    for name in out.columns:
        out[name] = out[name].round(6) if pd.api.types.is_float_dtype(out[name]) else out[name]
    out = out.fillna("").astype(str)
    return out.sort_values(list(out.columns)).reset_index(drop=True)


def spliced(old, new, day_column, earlier, check):
    """old's trades before `earlier` and new's from it on (old's last session can miss an overnight hold that exits
    after it), or None when the two differ on the check sessions (the later replay start changed the trades)."""
    old_days, new_days = trade_days(old[day_column]), trade_days(new[day_column])
    if not _comparable(old[old_days.isin(check)]).equals(_comparable(new[new_days.isin(check)][list(old.columns)])):
        return None
    return pd.concat([old[old_days < earlier], new[new_days >= earlier]], ignore_index=True)


def latest_earlier_end(names, prefix, end, suffix=""):
    """The latest end before `end` among cache names `<prefix><YYYY-MM-DD><suffix>`, or None."""
    pattern = re.compile(re.escape(prefix) + r"(\d{4}-\d{2}-\d{2})" + re.escape(suffix) + "$")
    ends = [date.fromisoformat(m.group(1)) for m in map(pattern.match, names) if m]
    earlier = [e for e in ends if e < end]
    return max(earlier) if earlier else None


def extend_legs(earlier, end, sessions, workers, legs):
    """{ticker: legs over its window through `end`} for the tickers in `earlier` ({ticker: (window start, earlier
    end, its cached legs)}), each replayed only from shortly before its earlier end (replay_window) and kept to the
    `legs` kinds; a ticker whose replay differs from its cache, or whose window is too short, is left out (it needs
    the full replay)."""
    plans = {t: replay_window(sessions, e, s) for t, (s, e, _) in earlier.items()}
    plans = {t: p for t, p in plans.items() if p}
    out = {}
    if not plans:
        return out
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for ticker, new in zip(plans, pool.map(legs_job, [(t, plans[t][0], end) for t in plans])):
            _, before, old = earlier[ticker]
            joined = spliced(old, new[new.leg.isin(legs)], "day", before, plans[ticker][1])
            if joined is None:
                print(f"{ticker}: the replay from {plans[ticker][0]} differs from the cache through {before}; "
                      f"replaying the whole window")
            else:
                out[ticker] = joined
    return out


def _read_legs(path):
    return pd.read_csv(path) if os.path.getsize(path) > 1 else pd.DataFrame(columns=["ticker", "day", "leg", "pct"])


def _extend_cached_legs(tickers, start, end, cache_dir, workers, with_short, sessions):
    """Writes the start..end cache files of the tickers whose earlier window with the same start extends cleanly
    (extend_legs)."""
    kinds = (False, True) if with_short else (False,)
    names = [p.name for p in cache_dir.glob("*.csv")]
    earlier = {}
    for ticker in tickers:
        found = latest_earlier_end(names, f"{ticker}_{start}_", end, ".csv")
        if found and all(cache_path(cache_dir, ticker, start, found, k).exists() for k in kinds):
            old = pd.concat([_read_legs(cache_path(cache_dir, ticker, start, found, k)) for k in kinds],
                            ignore_index=True)
            earlier[ticker] = (start, found, old)
    wanted = list(CORE_LEGS) + ([SHORT_LEG] if with_short else [])
    for ticker, legs in extend_legs(earlier, end, sessions, workers, wanted).items():
        legs[legs.leg.isin(CORE_LEGS)].to_csv(cache_path(cache_dir, ticker, start, end), index=False)
        if with_short:
            legs[legs.leg == SHORT_LEG].to_csv(cache_path(cache_dir, ticker, start, end, True), index=False)


def cached_legs(tickers, start, end, cache_dir, workers, with_short=False, sessions=None):
    """Core-leg trades per ticker over start..end (and the drive short + re-entry's with with_short), from the cache
    or computed (and cached: the core legs and the short leg in their own files). With `sessions`, a ticker cached
    through an earlier end with the same start is extended from there (extend_legs) instead of replayed in full."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    kinds = (False, True) if with_short else (False,)

    def missing_now():
        return [t for t in tickers if not all(cache_path(cache_dir, t, start, end, k).exists() for k in kinds)]

    missing = missing_now()
    if missing and sessions:
        _extend_cached_legs(missing, start, end, cache_dir, workers, with_short, sessions)
        missing = missing_now()
    if missing:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for ticker, legs in zip(missing, pool.map(legs_job, [(t, start, end) for t in missing])):
                legs[legs.leg.isin(CORE_LEGS)].to_csv(cache_path(cache_dir, ticker, start, end), index=False)
                legs[legs.leg == SHORT_LEG].to_csv(cache_path(cache_dir, ticker, start, end, True), index=False)
    paths = [cache_path(cache_dir, t, start, end, k) for t in tickers for k in kinds]
    frames = [pd.read_csv(p) for p in paths if os.path.getsize(p) > 1]
    legs = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["ticker", "day", "leg", "pct"])
    legs["day"] = [date.fromisoformat(str(d)[:10]) for d in legs.day]
    return legs


def core_trades(legs, night_ok):
    """Drive long trades, and overnight long trades on the nights the trend filter allows."""
    night = (legs.leg == "overnight long") & legs.day.map(night_ok).fillna(False).astype(bool)
    return legs[(legs.leg == "drive long") | night][["ticker", "day", "leg", "pct"]]


def short_trades(legs, rank_shorts, start, end):
    """The drive short + re-entry trades the ranking counts: none, those on the days its gate was on, or all (also for
    `switched`, which counts them only in some months: see short_months)."""
    shorts = legs[legs.leg == SHORT_LEG][["ticker", "day", "leg", "pct"]]
    if rank_shorts == "none":
        return shorts.iloc[:0]
    return shorts[shorts.day.isin(gated_sessions(start, end, SHORT_GATE))] if rank_shorts == "gated" else shorts


def short_months(rank_shorts, starts, end):
    """The month starts whose ranking counts the short trades: all of them, or for `switched` those where QQQ closed
    below its 200-day MA the session before (the SWITCH_GATE was on)."""
    if rank_shorts != "switched":
        return set(starts)
    return set(starts) & gated_sessions(starts[0], end, SWITCH_GATE)


def walk(core, passers, sessions, starts, picks, lookback, capital, shorts=None, short_starts=None):
    """(month trades with a dollars column, {month start: picks}) for the monthly re-pick; the ranking sees the core
    trades plus `shorts` in the months in short_starts (default: every month), the month trades the core."""
    parts, chosen = [], {}
    with_shorts = core if shorts is None or shorts.empty else pd.concat([core, shorts], ignore_index=True)
    short_starts = set(starts) if short_starts is None else set(short_starts)
    ends = starts[1:] + [sessions[-1] + timedelta(days=1)]
    for start, stop in zip(starts, ends):
        past = [d for d in sessions if d < start][-lookback:]
        seen = ranking_trades(with_shorts if start in short_starts else core, past)
        trailing = seen[seen.ticker.isin(passers[start])].groupby("ticker").pct.agg(["sum", "size"])
        trailing = trailing[trailing["size"] >= MIN_TRADES].sort_values("sum", ascending=False)
        chosen[start] = trailing.index[:picks].tolist()
        month = core[core.ticker.isin(chosen[start]) & (core.day >= start) & (core.day < stop)]
        parts.append(month.assign(month=start.strftime("%Y-%m"), dollars=month.pct / 100 * capital / picks))
    return pd.concat(parts, ignore_index=True), chosen


def summary(trades):
    """Trades, won %, per trade %, P&L $, max drawdown $ of the daily P&L, months positive."""
    if trades.empty:
        return {"trades": 0, "won %": 0.0, "per trade %": 0.0, "P&L $": 0, "max DD $": 0, "months +": 0}
    equity = trades.groupby("day").dollars.sum().sort_index().cumsum()
    months = trades.groupby("month").dollars.sum()
    return {"trades": len(trades), "won %": round(100 * (trades.pct > 0).mean(), 1),
            "per trade %": round(trades.pct.mean(), 3), "P&L $": round(trades.dollars.sum()),
            "max DD $": round((equity - equity.cummax()).min()), "months +": int((months > 0).sum())}


def run_year(year, universe, args):
    end = clamp_end_for_sip(min(date(year, 12, 31), args.end or date.today()), DataFeed.SIP)
    qqq = fetch_daily_bars([MARKET_TICKER], date(year - 2, 1, 1), end)[MARKET_TICKER]
    sessions = sorted(qqq.index)
    starts = month_starts(sessions, year)
    daily = by_date(fetch_daily(universe, date(year - 1, 5, 1), end))
    raw = by_date(fetch_daily(universe, date(year - 1, 5, 1), end, Adjustment.RAW))
    passers = passers_by_month(daily, starts, args.top_volume, args.min_range, args.min_price, raw)
    candidates = sorted({t for names in passers.values() for t in names})
    legs_start = [d for d in sessions if d < starts[0]][-(args.lookback + LEGS_MARGIN_SESSIONS)]
    print(f"{year}: {len(universe)} stocks, {len(candidates)} pass the screen in some month; trades {legs_start}..{end}")
    legs = cached_legs(candidates, legs_start, end, Path(args.cache_dir), args.workers, args.rank_shorts != "none",
                       sessions)
    night_ok = session_flags(market_trend(pd.DataFrame({"close": qqq["Close"].astype(float)}, index=qqq.index)),
                             sorted(set(legs.day)), "overnight_ok")
    year_sessions = [d for d in sessions if d >= legs_start]
    core = core_trades(legs, night_ok)
    shorts = short_trades(legs, args.rank_shorts, legs_start, end)
    short_starts = short_months(args.rank_shorts, starts, end)
    if args.rank_shorts == "switched":
        print(f"{year}: shorts in the ranking in {', '.join(f'{d:%b}' for d in sorted(short_starts)) or 'no month'}")
    return walk(core, passers, year_sessions, starts, args.picks, args.lookback, args.capital, shorts, short_starts)


def screen_universe(include_delisted):
    """Today's listed stocks, plus the delisted ones when include_delisted."""
    listed = stock_universe(fetch_assets())
    return listed + delisted_stocks(fetch_assets("inactive"), listed) if include_delisted else listed


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--years", type=int, nargs="+", required=True)
    parser.add_argument("--end", type=date.fromisoformat, help="Last session (default: today); keeps the trade cache's "
                                                                "window stable across days")
    parser.add_argument("--include-delisted", action="store_true",
                        help="Add Alpaca's inactive (delisted) NYSE / Nasdaq stocks to the universe")
    parser.add_argument("--top-volume", type=int, default=150)
    parser.add_argument("--min-range", type=float, default=4.0)
    parser.add_argument("--min-price", type=float, default=10.0)
    parser.add_argument("--lookback", type=int, default=63)
    parser.add_argument("--picks", type=int, default=5)
    parser.add_argument("--rank-shorts", choices=RANK_SHORTS, default="none",
                        help="Add the drive short + re-entry to the ranking: on its gated days, every day, or every day "
                             "but only in months that start with QQQ below its 200-day MA (switched)")
    parser.add_argument("--capital", type=float, default=10000.0)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--cache-dir", default=str(DEFAULT_CACHE))
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    universe = screen_universe(args.include_delisted)
    pd.set_option("display.width", 250)
    totals = {}
    for year in args.years:
        trades, chosen = run_year(year, universe, args)
        by_ticker = trades.groupby(["month", "ticker"]).pct.sum()
        print(f"\n=== {year}: top {args.picks} of the top {args.top_volume} by $ volume with a {args.min_range:g}%+ range, "
              f"{args.lookback}-session lookback, ${args.capital:,.0f}")
        for start, names in chosen.items():
            month = start.strftime("%Y-%m")
            dollars = trades[trades.month == month].dollars.sum()
            print(f"{month}: ${dollars:+,.0f} | " + ", ".join(f"{t} {by_ticker.get((month, t), 0):+.1f}%" for t in names))
        totals[year] = summary(trades)
    print("\n=== summary")
    print(pd.DataFrame(totals).T.to_string())


if __name__ == "__main__":
    main()
