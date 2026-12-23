"""Replays the high-growth ticker patterns book with the strategy's own code (daily_context, rules, trades, book).

  book   the book over the cached SIP 5-min bars: every signal with its % a trade and what became of it
         --lab-settings  the study's backtest: rolling ranks, restricted shorts traded, stops until the close, only days
                         with all 78 bars and the lab's volume warm-up (backtest_result/hgtp_baseline/lab_signals.csv)
         without it      the live settings: the config's ranks, restricted shorts skipped, no stop check after 15:45, whole
                         shares of a slot (live_signals.csv)

P&L is after the study's cost: 15 bps a round trip, or 1 cent + 5 bps when that is more. Exits are at the last bar's close.
usage: hgtp_replay.py book [--config FILE] [--start 2020-01-01] [--end 2026-12-18] [--lab-settings] [--capital N ...]
                           [--out CSV]"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, time
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.book import DailyBook  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import load_config  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.ranks import FixedRanks, RollingRanks  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.rules import evaluate  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.trades import STOP, PatternTrade  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import short_sale_restricted  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import (  # noqa: E402
    FULL_SESSION_BARS, context_at, context_table, daily_bars,
)
from alpha_tech_tracker.op_momentum_strategy.strategies.slots import EvenSlots  # noqa: E402

OP = ROOT / "alpha_tech_tracker" / "op_momentum_strategy"
CONFIG = OP / "monitor_configs" / "2026-12-22_hgtp.json"
LAST_STOP_BAR = time(15, 40)
RESTRICTED = "short-sale restriction"
COLUMNS = ["day", "ticker", "rule", "side", "entry_bar", "exit_bar", "stopped", "entry", "exit", "pct", "score", "taken",
           "outcome"]


@lru_cache(maxsize=None)
def _lab(end):
    """The study's bar loader (its split table and session cuts). Its module reads the command line when imported."""
    sys.path.insert(0, str(OP / "analysis_scripts" / "ten_ticker_intraday_dec_2026"))
    argv, sys.argv = sys.argv, ["ticker_switch_lab.py", "QQQ", "--end", end.isoformat()]
    try:
        import ticker_switch_lab
    finally:
        sys.argv = argv
    return ticker_switch_lab


def _by_time(frame):
    rows = zip(frame.Open.values, frame.High.values, frame.Low.values, frame.Close.values)
    return {t.time(): dict(open=o, high=h, low=l, close=c) for t, (o, h, l, c) in zip(frame.index, rows)}


def _raw_factor(day, splits):
    factor = 1.0
    for split_day, ratio in splits:
        if day < pd.Timestamp(split_day):
            factor *= ratio
    return factor


def _volume_warm(sessions, reference):
    """Days on which the lab's 20-day relative volume exists; it has no value on the first 20 full days."""
    full = [d for d in sorted(sessions) if len(sessions[d]) == FULL_SESSION_BARS and d in reference]
    volume = pd.Series({d: sessions[d].Volume.values[:6].sum() for d in full})
    return set((volume / volume.rolling(20).mean().shift(1)).dropna().index)


def _bar_number(t):
    return ((t.hour - 9) * 60 + t.minute - 30) // 5


def run_trade(signal, day, bars, last_stop_bar=None):
    trade = PatternTrade(signal.ticker, signal.spec.rule, signal.side, datetime.combine(day, signal.spec.decision_bar),
                         signal.entry_price, signal.stop, last_stop_bar)
    for t, bar in bars.items():
        if trade.on_bar(datetime.combine(day, t), bar["close"]):
            return trade
    last = max(bars)
    trade.close_at(datetime.combine(day, last), bars[last]["close"])
    return trade


def ticker_signals(ticker, rules, start, end, lab_settings):
    """[(day, signal, facts)] of one ticker's rules."""
    lab = _lab(end)
    sessions = lab.load(ticker, full_only=False)
    reference = lab.load("QQQ")  # days with all bars
    daily = daily_bars(sessions)
    table = context_table(daily)
    splits = lab.sp.SPLITS.get(ticker, [])
    warm = _volume_warm(sessions, reference) if lab_settings else None
    out = []
    for i, day in enumerate(daily.index):
        if day < pd.Timestamp(start) or day not in reference or (lab_settings and day not in warm):
            continue
        factor = _raw_factor(day, splits)
        ctx = context_at(ticker, daily.iloc[:i], table.iloc[i], day.date(), factor)
        if not ctx.tradable:
            continue
        own = _by_time(sessions[day])
        bars = {ticker: own, "QQQ": _by_time(reference[day])}
        for spec in rules:
            signal = evaluate(spec, ctx, bars)
            if signal is None:
                continue
            seen = {name: {t: b for t, b in x.items() if t <= spec.decision_bar} for name, x in bars.items()}
            assert evaluate(spec, ctx, seen) == signal, f"{spec.key} {day.date()} looks ahead"
            trade = run_trade(signal, day.date(), own, None if lab_settings else LAST_STOP_BAR)
            cost = max(0.15, 1.0 / own[time(9, 30)]["open"] + 0.05)
            low = min(b["low"] for b in seen[ticker].values())
            out.append((day, signal, dict(
                pct=signal.side * (trade.exit_price / trade.entry_price - 1) * 100 - cost,
                entry=signal.entry_price * factor, exit=trade.exit_price * factor,
                entry_bar=_bar_number(trade.entry_time), exit_bar=_bar_number(trade.exit_time),
                stopped=trade.exit_reason == STOP,
                restricted=signal.side == -1 and short_sale_restricted(low, ctx.prior_close, ctx.prior_low,
                                                                       ctx.close_before_prior))))
    return out


def run_book(config, start, end, lab_settings=False, workers=6):
    """Every signal of the config's live rules, with what the book did with it."""
    rules = [r for r in config.rules if r.mode == "live"]
    order = {r.key: i for i, r in enumerate(rules)}
    by_ticker = {t: [r for r in rules if r.ticker == t] for t in dict.fromkeys(r.ticker for r in rules)}
    with ProcessPoolExecutor(workers) as pool:
        jobs = [pool.submit(ticker_signals, t, specs, start, end, lab_settings) for t, specs in by_ticker.items()]
        found = [x for job in jobs for x in job.result()]
    days = {}
    for day, signal, facts in found:
        days.setdefault(day, []).append((signal, facts))
    ranks = RollingRanks() if lab_settings else FixedRanks()
    rows = []
    for day in sorted(days):
        facts = {s.key: f for s, f in days[day]}
        signals = sorted((s for s, _ in days[day]), key=lambda s: order[s.key])
        book = DailyBook(config.slots, ranks)

        def enter(signal):
            return RESTRICTED if facts[signal.key]["restricted"] and not lab_settings else None

        decisions = []
        for entry in sorted({s.spec.entry for s in signals}):
            decisions += book.select([s for s in signals if s.spec.entry == entry], enter)
        for d in decisions:
            f = facts[d.signal.key]
            rows.append(dict(f, day=day, ticker=d.signal.ticker, rule=d.signal.spec.rule, side=d.signal.side, score=d.score,
                             taken=d.taken, outcome=d.outcome))
        for d in decisions:  # the day's results count from the next day on
            if d.score is not None:
                ranks.record(d.signal.spec, facts[d.signal.key]["pct"])
    ledger = pd.DataFrame(rows, columns=COLUMNS)
    return ledger.sort_values(["day", "entry_bar", "ticker", "rule"], kind="stable").reset_index(drop=True)


def dollars(taken, capital=None, slots=3):
    """P&L of each trade: at $10k a trade, or in whole shares of a slot of `capital`."""
    if capital is None:
        return taken.pct * 100
    shares = taken.entry.map(EvenSlots(capital, slots).shares)
    return shares * taken.entry * taken.pct / 100


def summary(label, usd, days, capital):
    daily = usd.groupby(days).sum()
    equity = daily.cumsum()
    months = daily.resample("M").sum()
    return (f"{label:28s} {len(usd):5d} trades  ${usd.sum():+10,.0f}  max drawdown {(equity - equity.cummax()).min() / capital:6.1%}  "
            f"worst day {daily.min() / capital:6.1%}  months up {(months > 0).sum()}/{(months != 0).sum()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    book = commands.add_parser("book")
    book.add_argument("--config", default=str(CONFIG))
    book.add_argument("--start", type=date.fromisoformat, default=date(2020, 1, 1))
    book.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 18))
    book.add_argument("--lab-settings", action="store_true")
    book.add_argument("--capital", type=float, nargs="+", default=[30_000, 10_000])
    book.add_argument("--out")
    args = parser.parse_args()
    config = load_config(args.config)
    ledger = run_book(config, args.start, args.end, args.lab_settings)
    taken = ledger[ledger.taken]
    print(f"{len(ledger)} signals; not taken: {ledger[~ledger.taken].outcome.value_counts().to_dict()}")
    print(summary("$10k a trade", dollars(taken), taken.day, 30_000))
    if not args.lab_settings:
        for capital in args.capital:
            print(summary(f"${capital:,.0f}, whole shares", dollars(taken, capital, config.slots), taken.day, capital))
    if args.out:
        ledger.to_csv(args.out, index=False)


if __name__ == "__main__":
    main()
