"""Write one dated watch-list folder: stats text, candidates, option OI, chart."""

import argparse
import io
import json
import subprocess
import sys
from argparse import Namespace
from contextlib import redirect_stdout
from pathlib import Path

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import ticker_stats_report as R

DEFAULT_TICKERS = [
    "QQQ", "SPOT", "PLTR", "LLY", "HOOD", "SPCX", "CRM", "MRNA", "CRWD", "COIN",
    "MSFT", "SNDK", "AMAT", "AMD", "CRWV", "FN", "APP", "META", "GOOGL", "SNPS", "RH",
    "MDB", "INTC",
]
LOG_ROOT = Path(__file__).resolve().parent.parent / "dt_stock_watch_list_log"
BANDS = [12, 16, 20]
SHORTLIST_SIZE = 3
REPORT_MODULE = (
    "alpha_tech_tracker.op_momentum_strategy.analysis_scripts.ticker_stats_report"
)
SCREENER_MODULE = "alpha_tech_tracker.op_momentum_strategy.ma_open_range_momentum_screener"
DEFAULT_WR_LOOKBACK = 10  # ~2 trading weeks


def _report_args(tickers, weeks, end, bands, skip_options=False):
    """Build the namespace collect_results expects, matching the CLI defaults."""
    return Namespace(
        tickers=tickers,
        weeks=weeks,
        or_bars=3,
        bands=bands,
        followthrough_adr_factor=0.25,
        followthrough_pct=0.8,
        expiry=None,
        end=end,
        feed="sip",
        trend_slope_lookback=R.TREND_SLOPE_LOOKBACK,
        trend_flat_pct=R.TREND_FLAT_PCT,
        trend_cross_lookback=R.TREND_CROSS_LOOKBACK,
        trend_thrust_vol=R.TREND_THRUST_VOL_MULT,
        skip_options=skip_options,
        regime_symbol="QQQ",
        chart_out=None,
    )


def write_stats_text(out_dir, tickers, weeks, end, chart_path, results):
    """Capture the report as the CLI prints it. The options-volume table is
    rendered from the already-fetched `results` rather than fetched a second
    time by the subprocess.
    """
    command = [
        sys.executable, "-m", REPORT_MODULE,
        "--tickers", *tickers,
        "--weeks", *[str(w) for w in weeks],
        "--chart-out", str(chart_path),
        "--skip-option-volume",
    ]
    if end:
        command += ["--end", end]
    completed = subprocess.run(command, capture_output=True, text=True)
    option_volume = io.StringIO()
    with redirect_stdout(option_volume):
        R._print_option_volume_table(
            results, R.OPTION_VOLUME_BASELINE, R.OPTION_VOLUME_MAX_DTE,
            R.OPTION_VOLUME_STRIKES, R.OPTION_VOLUME_SPIKE,
        )
    target = out_dir / "ticker_stats.txt"
    target.write_text(completed.stdout + option_volume.getvalue() + completed.stderr)
    return target, completed.returncode


def write_hold_window_winrate(out_dir, tickers, end_date, wr_lookback):
    """Per-ticker win rate + median return at +15m/+30m/+1h/+2h/+5h/EOD, trailing
    `wr_lookback` sessions, via the MA-OR screener's single-date backtest action.
    """
    command = [
        sys.executable, "-m", SCREENER_MODULE, "backtest",
        "--date", str(end_date),
        "--tickers", *[t for t in tickers if t != "QQQ"],
        "--wr-lookback", str(wr_lookback),
        "--print-all",
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    target = out_dir / "hold_window_winrate.txt"
    target.write_text(completed.stdout + completed.stderr)
    return target, completed.returncode


def build_shortlist(results, week_count, benchmark_allows_longs):
    """Mechanically rank the enterable candidates on each side.

    Only the ranking is automated. The bias label has no demonstrated forecasting
    power, so a reviewer still has to weigh trend, option skew and volume.
    """
    rows = R.build_watchlist(results, week_count)
    enterable, blocked = {"long": [], "short": []}, {"long": [], "short": []}
    for row in rows:
        if row["bucket"] not in ("long-bias", "short-bias"):
            continue
        side = "long" if row["bucket"] == "long-bias" else "short"
        if side == "long" and benchmark_allows_longs is False:
            blocked[side].append((row, "benchmark regime"))
        elif row["gate"] != "ok":
            blocked[side].append((row, "MA20 extension"))
        else:
            enterable[side].append(row)
    for side in enterable:
        enterable[side].sort(key=lambda r: -r["edge"])
    return enterable, blocked


def _bands_payload(skew):
    return {
        str(band["band"]): {
            "strikes": band["strikes"],
            "strike_low": band["strike_low"],
            "strike_high": band["strike_high"],
            "call_open_interest": band["calls"],
            "put_open_interest": band["puts"],
            "call_put_ratio": band["call_put"],
            "put_call_ratio": band["put_call"],
        }
        for band in skew["bands"]
    }


def dump_option_open_interest(out_dir, results, context):
    """Snapshot the OI behind the report — Alpaca serves live values only, so this
    file is the sole record of the day's figures. Includes both the live-ATM
    skew and the week-pinned skew (see `compute_week_pin_price`).
    """
    payload = {
        "as_of": str(context["end_date"]),
        "expiry": str(context["expiry"]),
        "bands": BANDS,
        "note": "open interest is the prior session's OCC figure; see open_interest_date",
        "tickers": {},
    }
    for ticker, stats in results.items():
        skew = stats["option_skew"]
        pinned = stats.get("option_skew_pinned", {"error": "not computed"})
        entry = {}
        if "error" in skew:
            entry["error"] = skew["error"]
        else:
            entry["live_atm"] = {
                "reference_price": round(stats["spot"], 2) if stats["spot"] else None,
                "atm_strike": skew["atm_strike"],
                "open_interest_date": skew["open_interest_date"],
                "bands": _bands_payload(skew),
            }
        if "error" in pinned:
            entry["pinned_error"] = pinned["error"]
        else:
            entry["week_pinned"] = {
                "pin_price": round(stats["pin_price"], 2) if stats.get("pin_price") else None,
                "pin_asof": str(stats["pin_asof"]) if stats.get("pin_asof") else None,
                "atm_strike": pinned["atm_strike"],
                "open_interest_date": pinned["open_interest_date"],
                "bands": _bands_payload(pinned),
            }
        payload["tickers"][ticker] = entry
    target = out_dir / "option_open_interest.json"
    target.write_text(json.dumps(payload, indent=2))
    return target


def _candidate_table(rows):
    if not rows:
        return "_none enterable_\n"
    header = (
        "| tkr | intraday hit | EOD hit | avg EOD | worst | trend | C/P | vol | opt vol |\n"
        "|---|---:|---:|---:|---:|---|---:|---:|---:|\n"
    )
    lines = []
    for row in rows:
        eod = f"{row['eod_hit']:.0f}%" if row["eod_hit"] is not None else "n/a"
        vol = f"{row['vol_ratio']:.2f}x" if row["vol_ratio"] else "n/a"
        ratio = f"{row['call_put']:.2f}" if row["call_put"] is not None else "n/a"
        opt_vol = (
            f"{row['option_volume_ratio']:.2f}x"
            if row.get("option_volume_ratio") is not None else "n/a"
        )
        lines.append(
            f"| {row['ticker']} | {row['intraday_hit']:.0f}% | {eod} |"
            f" {row['edge']:+.2f}% | {row['worst']:+.2f}% | {row['trend']} |"
            f" {ratio} | {vol} | {opt_vol} |"
        )
    return header + "\n".join(lines) + "\n"


def _blocked_note(blocked):
    if not blocked:
        return ""
    parts = [f"{row['ticker']} ({reason}, {row['edge']:+.2f}%)" for row, reason in blocked]
    return f"\nBlocked: {', '.join(parts)}\n"


def _ratio_text(value):
    return f"{value:.1f}x" if value is not None else "n/a"


def _option_volume_spike_line(results):
    spikes = []
    for ticker, stats in (results or {}).items():
        row = stats.get("option_volume") or {}
        if row.get("spike_sides"):
            spikes.append(
                f"{ticker} ({_ratio_text(row['total_ratio'])} total,"
                f" calls {_ratio_text(row['call_ratio'])}, puts {_ratio_text(row['put_ratio'])})"
            )
    if not spikes:
        return "No options-volume spikes (2x+ vs the prior 10 sessions).\n"
    return f"**Options-volume spikes**: {', '.join(spikes)}\n"


def dump_option_volume(out_dir, results, context):
    """Daily option volume vs its baseline per ticker — historical, unlike OI."""
    payload = {"as_of": str(context["end_date"]), "tickers": {}}
    for ticker, stats in results.items():
        row = stats.get("option_volume")
        if row is None:
            continue
        payload["tickers"][ticker] = {
            key: (str(value) if key == "session" else value) for key, value in row.items()
        }
    target = out_dir / "option_volume.json"
    target.write_text(json.dumps(payload, indent=2))
    return target


def write_watchlist(out_dir, enterable, blocked, context, week_count, results=None):
    allows = context["benchmark_allows_longs"]
    gate_line = (
        f"{context['regime_symbol']} regime unavailable" if allows is None
        else f"{context['regime_symbol']} closed "
             f"{'ABOVE' if allows else 'BELOW'} its daily MA20 -> longs "
             f"{'allowed' if allows else 'BLOCKED'}"
    )
    if context.get("pending_close_note"):
        gate_line += f". {context['pending_close_note']}"
    body = f"""# Watch list — as of {context['end_date']}

Ranked over the trailing {week_count} week(s). **{gate_line}**

Direction is decided by each ticker's opening range at 09:45, not in advance. A
candidate only trades if its OR closes on the biased side.

{_option_volume_spike_line(results)}
## Long candidates

{_candidate_table(enterable['long'][:SHORTLIST_SIZE])}{_blocked_note(blocked['long'])}
## Short candidates

{_candidate_table(enterable['short'][:SHORTLIST_SIZE])}{_blocked_note(blocked['short'])}
## Review notes

_Fill in: which candidates the trend, option skew and volume columns agree with,
and which to drop despite a high ranking._

## Reliability

Recent-behaviour screen, not a forecast. A 2023-2026 walk-forward over 4,293
trades put ranking-based selection at +3.5bp per trade over taking every signal.
Average favourable excursion runs 1.5-2.2% per trade while holding to 15:50
captures near zero — any edge is in the exit, not the pick. See
`research/experiments/OR_WINRATE_STRATEGY_STUDY.md`.

## Files

| file | |
|---|---|
| `ticker_stats.txt` | full report output |
| `option_open_interest.json` | OI at bands {BANDS} for the {context['expiry']} expiry — live-ATM and week-pinned skew per ticker |
| `option_volume.json` | day's call/put option volume vs the prior 10-session average |
| `range_distribution.pdf` | 20-session daily range% histogram per ticker |
| `hold_window_winrate.txt` | per-ticker win rate + median return at +15m/+30m/+1h/+2h/+5h/EOD |
"""
    target = out_dir / "watchlist.md"
    target.write_text(body)
    return target


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tickers", nargs="+", default=DEFAULT_TICKERS)
    parser.add_argument("--weeks", nargs="+", type=int, default=[1, 2])
    parser.add_argument(
        "--end", help="Last session YYYY-MM-DD (default: today, clamped for SIP)"
    )
    parser.add_argument(
        "--rank-weeks", type=int,
        help="Window used to rank candidates (default: the longest --weeks value)",
    )
    parser.add_argument("--log-root", default=str(LOG_ROOT))
    parser.add_argument(
        "--skip-options", action="store_true",
        help="Skip the OI section — required when --end is a past date",
    )
    parser.add_argument(
        "--wr-lookback", type=int, default=DEFAULT_WR_LOOKBACK, dest="wr_lookback",
        help=f"Trading days of history for the hold-window win-rate table "
             f"(default: {DEFAULT_WR_LOOKBACK}, ~2 weeks)",
    )
    parser.add_argument(
        "--skip-winrate", action="store_true",
        help="Skip the hold-window win-rate table (ma_open_range_momentum_screener)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    rank_weeks = args.rank_weeks or max(args.weeks)

    report_args = _report_args(args.tickers, args.weeks, args.end, BANDS, args.skip_options)
    results, context = R.collect_results(report_args)

    out_dir = Path(args.log_root) / str(context["end_date"])
    out_dir.mkdir(parents=True, exist_ok=True)

    stats_path, code = write_stats_text(
        out_dir, args.tickers, args.weeks, args.end, out_dir / "range_distribution.pdf", results
    )
    if code != 0:
        print(f"WARNING: report exited {code}; see {stats_path}")

    enterable, blocked = build_shortlist(
        results, rank_weeks, context["benchmark_allows_longs"]
    )
    watchlist_path = write_watchlist(out_dir, enterable, blocked, context, rank_weeks, results)
    option_volume_path = dump_option_volume(out_dir, results, context)
    oi_path = (
        dump_option_open_interest(out_dir, results, context)
        if not args.skip_options else None
    )

    winrate_path = None
    if not args.skip_winrate:
        winrate_path, wr_code = write_hold_window_winrate(
            out_dir, args.tickers, context["end_date"], args.wr_lookback
        )
        if wr_code != 0:
            print(f"WARNING: hold-window win-rate screener exited {wr_code}; see {winrate_path}")

    print(f"\nwatch-list log written to {out_dir}")
    for path in (stats_path, watchlist_path, oi_path, option_volume_path, winrate_path,
                 out_dir / "range_distribution.pdf"):
        if path and path.exists():
            print(f"  {path.name:28} {path.stat().st_size:>9,} bytes")
    for side in ("long", "short"):
        picks = ", ".join(r["ticker"] for r in enterable[side][:SHORTLIST_SIZE]) or "none"
        print(f"  {side:>5} candidates: {picks}")


if __name__ == "__main__":
    main()
