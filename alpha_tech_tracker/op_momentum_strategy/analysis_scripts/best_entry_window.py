"""Best time of day to buy or short each ticker, and how each ticker moves with QQQ.

Every 5-min bar of the last `--sessions` sessions is tried as a long and as a short
entry at its open. Sizes are in ADR, the ticker's mean regular-hours range over the 20
sessions before, so quiet and volatile names compare:

  run      furthest the price went the right way before going `--stop-adr` against
           the entry (or the close)
  success  price reached `--target-adr` before the stop
  P&L      +target, -stop, or the close if neither was hit, less `--cost-bps`

Entries are grouped by clock window. A ticker's best window is the one with the highest
average P&L among windows whose average run beats that side's all-day average.

The best of ~26 windows looks good by luck alone, so `--check-sessions` replays the
choice: each day it picks every ticker's best window from the prior `--sessions`
sessions only, then scores that window on the day itself.

Bar-order caveat: 5-min bars hide whether the high or low printed first, so a bar that
touches both the stop and the target counts as a stop.
"""

import argparse
import math
from collections import OrderedDict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from alpaca.data.enums import DataFeed

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.intraday_leg_timing import (
    ADR_SESSIONS,
    bucket_start,
    prior_session_adr,
    regular_sessions,
)
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_stats_report import (
    clamp_end_for_sip,
)
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import (
    fetch_bars,
    fetch_daily_bars,
)

DEFAULT_TICKERS = ["AMD", "APP", "LLY", "META", "QQQ", "SPCX", "MDB", "CRWV", "MSTR", "OKTA"]
SIDES = ("long", "short")
MIN_SESSION_BARS = 60  # drops days a ticker barely traded, e.g. SPCX before its listing
MIN_WINDOW_SESSION_SHARE = 0.8
WITH_CORR = 0.5
LOOSE_CORR = 0.2
RULE = "=" * 126


def is_half_day(day):
    """NYSE 13:00 closes: day after Thanksgiving, Christmas Eve, July 3."""
    black_friday = day.month == 11 and day.weekday() == 4 and 23 <= day.day <= 29
    return black_friday or (day.month, day.day) in ((12, 24), (7, 3))


def full_sessions(bars):
    return [
        (day, frame) for day, frame in regular_sessions(bars)
        if len(frame) >= MIN_SESSION_BARS and not is_half_day(day)
    ]


def entry_outcome(opens, highs, lows, closes, idx, stop, target):
    """(run, pnl, hit) in price units for a long entered at the open of bar `idx`.

    Shorts are passed in negated with highs and lows swapped.
    """
    entry = opens[idx]
    stopped = np.flatnonzero(lows[idx:] <= entry - stop)
    stop_at = idx + int(stopped[0]) if stopped.size else len(opens)
    run = max(float(highs[idx:stop_at].max()) - entry, 0.0) if stop_at > idx else 0.0
    if run >= target:
        return run, target, True
    if stopped.size:
        # A bar that opens through the stop fills at its open, not at the stop.
        fill = min(entry - stop, opens[stop_at]) if stop_at > idx else entry - stop
        return run, fill - entry, False
    return run, closes[-1] - entry, False


def session_windows(frame, adr_pct, stop_adr, target_adr, window_minutes, cost_bps):
    """One row per (side, window): that session's average over the window's entries."""
    o, h, l, c = (frame[col].to_numpy(dtype=float) for col in ("Open", "High", "Low", "Close"))
    views = {"long": (o, h, l, c), "short": (-o, -l, -h, -c)}
    windows = [bucket_start(stamp, window_minutes) for stamp in frame.index]
    cost_adr = cost_bps / 100 / adr_pct
    cells = OrderedDict()
    for side, (opens, highs, lows, closes) in views.items():
        for idx, window in enumerate(windows):
            adr_usd = o[idx] * adr_pct / 100
            run, pnl, hit = entry_outcome(
                opens, highs, lows, closes, idx, stop_adr * adr_usd, target_adr * adr_usd
            )
            cells.setdefault((side, window), []).append(
                (run / adr_usd, pnl / adr_usd - cost_adr, float(hit))
            )
    rows = []
    for (side, window), values in cells.items():
        run, pnl, hit = np.mean(values, axis=0)
        rows.append({"side": side, "window": window, "run": run, "pnl": pnl, "hit": hit})
    return rows


def collect_windows(bars, stop_adr, target_adr, window_minutes, cost_bps):
    """Window rows for every full session that has a 20-session ADR behind it."""
    sessions = full_sessions(bars)
    adr = prior_session_adr(sessions)
    rows = []
    for day, frame in sessions:
        if not adr.get(day):
            continue
        for row in session_windows(
            frame, adr[day], stop_adr, target_adr, window_minutes, cost_bps
        ):
            rows.append(dict(row, session=day, adr_pct=adr[day]))
    return pd.DataFrame(rows)


def _t_stat(values):
    spread = values.std(ddof=1)
    return values.mean() / spread * math.sqrt(len(values)) if len(values) > 1 and spread else 0.0


def summarize_windows(rows):
    """Average per (side, window), with each side's all-day average alongside."""
    grouped = rows.groupby(["side", "window"])
    out = grouped[["run", "hit", "pnl"]].mean()
    out["sessions"] = grouped.size()
    out["t"] = grouped["pnl"].apply(_t_stat)
    out["days_up"] = grouped["pnl"].apply(lambda pnl: (pnl > 0).mean())
    out = out.reset_index()
    for column in ("run", "hit", "pnl"):
        out[f"{column}_avg"] = out.groupby("side")[column].transform("mean")
    return out


def pick_best(summary, side=None):
    """Highest-P&L window among those whose run beats the side's all-day average."""
    pool = summary if side is None else summary[summary["side"] == side]
    if pool.empty:
        return None
    pool = pool[
        (pool["run"] > pool["run_avg"])
        & (pool["sessions"] >= MIN_WINDOW_SESSION_SHARE * pool["sessions"].max())
    ]
    return None if pool.empty else pool.loc[pool["pnl"].idxmax()]


def walk_forward(rows, sessions, check_sessions):
    """Score each day with the window picked from the `sessions` days before it."""
    days = sorted(rows["session"].unique())
    by_day = {day: frame for day, frame in rows.groupby("session")}
    results = []
    for pos in range(max(sessions, len(days) - check_sessions), len(days)):
        history = pd.concat([by_day[day] for day in days[pos - sessions:pos]])
        best = pick_best(summarize_windows(history))
        if best is None:
            continue
        today = by_day[days[pos]]
        same_side = today[today["side"] == best["side"]]
        picked = same_side[same_side["window"] == best["window"]]
        if picked.empty:
            continue
        results.append({
            "session": days[pos],
            "promised_hit": best["hit"], "promised_pnl": best["pnl"],
            "hit": picked["hit"].iloc[0], "pnl": picked["pnl"].iloc[0],
            "run": picked["run"].iloc[0],
            "any_hit": same_side["hit"].mean(), "any_pnl": same_side["pnl"].mean(),
            "any_run": same_side["run"].mean(),
            "pnl_pct": picked["pnl"].iloc[0] * picked["adr_pct"].iloc[0],
        })
    return pd.DataFrame(results)


def _beta(x, y):
    variance = x.var()
    return x.cov(y) / variance if len(x) > 1 and variance else float("nan")


def market_label(corr):
    if math.isnan(corr):
        return "n/a"
    if corr >= WITH_CORR:
        return "WITH"
    if corr >= LOOSE_CORR:
        return "loosely with"
    if corr > -LOOSE_CORR:
        return "independent"
    return "AGAINST"


def half_hour_returns(bars):
    """Open-to-close % of every 30-min block, regular hours only (no overnight gap)."""
    out = {}
    for _, frame in full_sessions(bars):
        blocks = frame.groupby(frame.index.floor("30min"))
        out.update(((blocks["Close"].last() / blocks["Open"].first() - 1) * 100).to_dict())
    return pd.Series(out, dtype=float)


def market_relation(daily, bench_daily, intraday, bench_intraday, sessions):
    """How the ticker's daily and 30-min moves line up with the benchmark's."""
    pair = pd.concat([
        bench_daily["Close"].pct_change().mul(100).rename("bench"),
        daily["Close"].pct_change().mul(100).rename("ticker"),
    ], axis=1, join="inner").sort_index().tail(sessions).dropna()
    if len(pair) < 3:
        return None
    first_day = pair.index[0]
    blocks = pd.concat(
        [bench_intraday.rename("bench"), intraday.rename("ticker")], axis=1, join="inner"
    )
    blocks = blocks[[stamp.date() >= first_day for stamp in blocks.index]]
    up, down = pair[pair["bench"] > 0], pair[pair["bench"] < 0]
    beta = _beta(pair["bench"], pair["ticker"])
    corr = pair["bench"].corr(pair["ticker"])
    return {
        "sessions": len(pair),
        "label": market_label(corr),
        "corr": corr,
        "beta": beta,
        "intraday_corr": blocks["bench"].corr(blocks["ticker"]),
        "intraday_beta": _beta(blocks["bench"], blocks["ticker"]),
        "same_way": (np.sign(pair["bench"]) == np.sign(pair["ticker"])).mean(),
        "up_days": len(up), "down_days": len(down),
        "on_up": up["ticker"].mean(), "on_down": down["ticker"].mean(),
        "against_up": (up["ticker"] < 0).mean(), "against_down": (down["ticker"] > 0).mean(),
        "bench_up": up["bench"].mean(), "bench_down": down["bench"].mean(),
        "own_drift": (pair["ticker"] - beta * pair["bench"]).mean(),
        "total": ((1 + pair["ticker"] / 100).prod() - 1) * 100,
    }


def window_text(start, minutes):
    end = start.hour * 60 + start.minute + minutes
    return f"{start:%H:%M}-{end // 60:02d}:{end % 60:02d}"


def _print_best(reports, args):
    print(f"\n{RULE}\nBEST TIME TO BUY / SHORT   (last {args.sessions} sessions;"
          f" target {args.target_adr:g}xADR, stop {args.stop_adr:g}xADR,"
          f" cost {args.cost_bps:g} bps)\n{RULE}")
    print(f"{'tkr':6} {'n':>3} {'ADR':>6} {'side':>6} {'window ET':>12} {'avg run':>8}"
          f" {'all-day':>8} {'run xADR':>9} {'success':>8} {'all-day':>8} {'P&L/trade':>10}"
          f" {'all-day':>8} {'green days':>11} {'t':>5}")
    for ticker, report in reports.items():
        adr = report["adr"]
        for side in SIDES:
            best = pick_best(report["summary"], side)
            lead = f"{ticker:6} {report['sessions']:>3} {adr:>5.1f}% {side:>6}"
            if best is None:
                print(f"{lead} {'none':>12}")
                continue
            print(f"{lead} {window_text(best['window'], args.window_minutes):>12}"
                  f" {best['run'] * adr:>7.2f}% {best['run_avg'] * adr:>7.2f}%"
                  f" {best['run']:>9.2f} {best['hit']:>8.0%} {best['hit_avg']:>8.0%}"
                  f" {best['pnl'] * adr:>+9.2f}% {best['pnl_avg'] * adr:>+7.2f}%"
                  f" {best['days_up']:>11.0%} {best['t']:>5.1f}")


def _print_grid(reports, side):
    windows = sorted({w for r in reports.values() for w in r["summary"]["window"]})
    print(f"\n{side.upper()} success rate by entry window (start, ET); * = that ticker's best window")
    print(f"{'tkr':6}" + "".join(f"{window:%H:%M}".rjust(7) for window in windows))
    for ticker, report in reports.items():
        rows = report["summary"]
        rows = rows[rows["side"] == side].set_index("window")
        best = pick_best(report["summary"], side)
        line = f"{ticker:6}"
        for window in windows:
            mark = "*" if best is not None and best["window"] == window else " "
            line += f"{rows['hit'][window]:>6.0%}{mark}" if window in rows.index else f"{'-':>6} "
        print(line.rstrip())


def _print_market(relations, benchmark, sessions):
    print(f"\n{RULE}\nMOVES WITH OR AGAINST {benchmark}   (last {sessions} daily closes)\n{RULE}")
    if not relations:
        print("no ticker besides the benchmark")
        return
    row = max(relations.values(), key=lambda r: r["sessions"])
    print(f"{benchmark}: {row['up_days']} up days averaging {row['bench_up']:+.2f}%,"
          f" {row['down_days']} down days averaging {row['bench_down']:+.2f}%")
    print(f"{'tkr':6} {'n':>3} {'verdict':>13} {'corr':>6} {'beta':>6} {'same way':>9}"
          f" {'on up days':>11} {'(fell)':>7} {'on down days':>13} {'(rose)':>7}"
          f" {'30m corr':>9} {'30m beta':>9} {'own drift/day':>14} {'total':>8}")
    for ticker, r in sorted(relations.items(), key=lambda item: -item[1]["corr"]):
        print(f"{ticker:6} {r['sessions']:>3} {r['label']:>13} {r['corr']:>+6.2f} {r['beta']:>+6.2f}"
              f" {r['same_way']:>9.0%} {r['on_up']:>+10.2f}% {r['against_up']:>7.0%}"
              f" {r['on_down']:>+12.2f}% {r['against_down']:>7.0%} {r['intraday_corr']:>+9.2f}"
              f" {r['intraday_beta']:>+9.2f} {r['own_drift']:>+13.2f}% {r['total']:>+7.1f}%")


def _print_check(checks, sessions):
    print(f"\n{RULE}\nDOES THE BEST WINDOW HOLD UP?   (each day: pick from the prior"
          f" {sessions} sessions, score on that day)\n{RULE}")
    print(f"{'tkr':6} {'days':>5} {'promised':>9} {'success':>8} {'any time':>9} {'run xADR':>9}"
          f" {'any time':>9} {'promised P&L':>13} {'P&L xADR':>9} {'any time':>9}"
          f" {'P&L %':>8} {'t':>5}")
    scored = {ticker: check for ticker, check in checks.items() if not check.empty}
    if not scored:
        print("not enough history")
        return
    for ticker, check in list(scored.items()) + [("ALL", pd.concat(scored.values()))]:
        # Tickers move together, so ALL is tested on its daily averages.
        t = _t_stat(check.groupby("session")["pnl"].mean())
        m = check.drop(columns="session").mean()
        print(f"{ticker:6} {len(check):>5} {m['promised_hit']:>9.0%} {m['hit']:>8.0%}"
              f" {m['any_hit']:>9.0%} {m['run']:>9.2f} {m['any_run']:>9.2f}"
              f" {m['promised_pnl']:>+13.3f} {m['pnl']:>+9.3f} {m['any_pnl']:>+9.3f}"
              f" {m['pnl_pct']:>+7.3f}% {t:>5.1f}")


def _print_legend(args):
    chance = args.stop_adr / (args.stop_adr + args.target_adr)
    print(f"\n{'-' * 126}")
    print("ADR = average (high-low)/open of the prior 20 sessions; run = best move your way before the stop")
    print(f"success = reached the target before the stop; a random walk with no closing bell scores {chance:.0%}")
    print("all-day / any time = the same side entered at every bar of the day; green days = share of"
          " sessions the window averaged a profit")
    print("t = average P&L against day-to-day noise; the best of ~26 windows needs about 3+ to stand out")
    print("beta = ticker move per 1% benchmark move; own drift = average daily move left after beta;"
          " (fell)/(rose) = days it went the other way")


def parse_args():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    parser.add_argument("--sessions", type=int, default=20, help="Trailing sessions (default: 20)")
    parser.add_argument("--benchmark", default="QQQ")
    parser.add_argument("--end", help="Last session YYYY-MM-DD (default: latest complete)")
    parser.add_argument("--feed", default="sip", choices=["sip", "iex"])
    parser.add_argument("--window-minutes", type=int, default=30)
    parser.add_argument("--target-adr", type=float, default=0.5, help="Target, xADR (default: 0.5)")
    parser.add_argument("--stop-adr", type=float, default=0.25, help="Stop, xADR (default: 0.25)")
    parser.add_argument("--cost-bps", type=float, default=2.0, help="Round-trip cost (default: 2)")
    parser.add_argument(
        "--check-sessions", type=int, default=120,
        help="Days replayed to test whether the best window persists; 0 skips it (default: 120)",
    )
    parser.add_argument("--csv-out", help="Write every ticker/side/window row to this CSV")
    return parser.parse_args()


def main():
    args = parse_args()
    feed = DataFeed.SIP if args.feed == "sip" else DataFeed.IEX
    end = clamp_end_for_sip(date.fromisoformat(args.end) if args.end else date.today(), feed)
    needed = args.sessions + args.check_sessions + ADR_SESSIONS
    start = end - timedelta(days=int(needed * 1.6) + 10)
    tickers = list(dict.fromkeys(args.tickers))
    symbols = list(dict.fromkeys(tickers + [args.benchmark]))
    bars = fetch_bars(symbols, start, end, allow_intraday=True, feed=feed)
    daily = fetch_daily_bars(symbols, start, end, feed=feed)  # split-adjusted
    if args.benchmark not in bars or args.benchmark not in daily:
        raise SystemExit(f"no bars for benchmark {args.benchmark}")

    reports, checks = OrderedDict(), OrderedDict()
    for ticker in tickers:
        rows = collect_windows(
            bars[ticker], args.stop_adr, args.target_adr, args.window_minutes, args.cost_bps
        ) if ticker in bars else pd.DataFrame()
        if rows.empty:
            print(f"{ticker}: not enough 5-min history, skipped")
            continue
        recent_days = sorted(rows["session"].unique())[-args.sessions:]
        recent = rows[rows["session"].isin(recent_days)]
        reports[ticker] = {
            "sessions": len(recent_days),
            "adr": recent.groupby("session")["adr_pct"].first().mean(),
            "summary": summarize_windows(recent),
        }
        if args.check_sessions:
            checks[ticker] = walk_forward(rows, args.sessions, args.check_sessions)
    if not reports:
        raise SystemExit("no ticker has enough history")

    bench_blocks = half_hour_returns(bars[args.benchmark])
    relations = {}
    for ticker in reports:
        if ticker == args.benchmark or ticker not in daily:
            continue
        relation = market_relation(
            daily[ticker], daily[args.benchmark], half_hour_returns(bars[ticker]),
            bench_blocks, args.sessions,
        )
        if relation:
            relations[ticker] = relation

    print(f"\nBest entry window through {end} | feed={args.feed}")
    _print_best(reports, args)
    for side in SIDES:
        _print_grid(reports, side)
    _print_market(relations, args.benchmark, args.sessions)
    if args.check_sessions:
        _print_check(checks, args.sessions)
    _print_legend(args)

    if args.csv_out:
        out = Path(args.csv_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        pd.concat(
            [r["summary"].assign(ticker=t, adr_pct=r["adr"]) for t, r in reports.items()]
        ).to_csv(out, index=False)
        print(f"\nwindows written to {out}")


if __name__ == "__main__":
    main()
