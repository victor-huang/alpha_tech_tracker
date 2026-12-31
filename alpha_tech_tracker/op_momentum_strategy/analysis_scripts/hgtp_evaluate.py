"""The high-growth ticker patterns book evaluated again on the cached bars: each rule's trades, by year and lately, the rank it
would get now beside the one in the config, and the book at other numbers of slots.

  --slots 3 5          the book with so many slots, the capital split evenly
  --live LOGS          the engine's own trades beside the backtest (its trades CSVs)
  --write-config FILE  a new config with the ranks measured here; an existing file is never overwritten, and the engine's
                       config is only ever changed by you

A rank only decides which signal goes first when more fire than slots are left. Not meant for after a bad month: recent results
did not predict the next ones in the study. $10k a trade, after the study's cost.
usage: hgtp_evaluate.py [--config FILE] [--start 2020-01-01] [--end 2026-12-18] [--slots N ...] [--live LOGS] [--write-config FILE]"""
import argparse
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.hgtp_replay import (  # noqa: E402
    BOOK, DATA_END, dollars, run_book, summary,
)
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.hgtp_report import _drawdown, load_trades  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import load_config, parse_config  # noqa: E402

FEW = 30  # trades below which a rank is mostly luck


def with_every_rule(config):
    """Shadow rules evaluated like live ones, a fourth slot in shadow too."""
    return replace(config, fourth_slot="off" if config.fourth_slot == "off" else "live", rules=tuple(replace(r, mode="live") for r in config.book_rules),
                   fourth_slot_rules=tuple(replace(r, mode="live") for r in config.fourth_slot_rules if r.mode != "off"))


def rule_rows(signals, config, live=None):
    """One row a rule, over all its signals, also those that found no slot: that is what a rank is about. Signals the book must
    refuse (a restricted short, a possible split) don't count."""
    rows = []
    for rule in config.active_rules:
        own = signals[(signals.ticker == rule.ticker) & (signals.rule == rule.rule) & signals.tradable]
        usd = own.pct.values * 100
        row = dict(rule=rule.key, mode=rule.mode, signals=len(usd), taken=int(own.taken.sum()))
        if len(usd):
            row.update({"$/trade": usd.mean(), "win %": np.mean(usd > 0) * 100, "drawdown": _drawdown(usd),
                        "last 30": usd[-30:].mean(), "last 60": usd[-60:].mean()})
        if live is not None:
            mine = live[live.key == rule.key].per_unit
            row.update({"live": len(mine), "live $/trade": mine.mean() if len(mine) else np.nan})
        row.update({"rank now": rule.rank, "rank here": round(own.pct.mean(), 2) if len(usd) else np.nan})
        rows.append(row)
    return pd.DataFrame(rows)


def of_book(signals, config):
    """Without the fourth slot's."""
    return signals[~(signals.ticker + ":" + signals.rule).isin([r.key for r in config.fourth_slot_rules])]


def by_year(signals, config):
    taken = signals[signals.taken]
    table = (taken.pct * 100).groupby([taken.ticker + ":" + taken.rule, taken.day.dt.year]).sum().unstack(fill_value=0)
    table = table.reindex([r.key for r in config.active_rules]).fillna(0)
    book = table.loc[[r.key for r in config.book_rules]].sum()
    if config.fourth_rules:
        table.loc["fourth slot"] = table.loc[[r.key for r in config.fourth_rules]].sum()
    table.loc["book"] = book
    return table


def new_config(raw, rows):
    """The config file's content with the new ranks; rules without a signal here keep theirs."""
    ranks = {r["rule"]: r["rank here"] for r in rows.to_dict("records") if r["signals"]}
    rules = [{**r, "rank": ranks.get(f"{r['ticker']}:{r['rule']}", r.get("rank", 0.0))} for r in raw["rules"]]
    out = {**raw, "rules": rules}
    parse_config(out)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(BOOK))
    parser.add_argument("--start", type=date.fromisoformat, default=date(2020, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=DATA_END)
    parser.add_argument("--slots", type=int, nargs="+", default=[])
    parser.add_argument("--live", metavar="LOGS")
    parser.add_argument("--write-config", metavar="FILE")
    args = parser.parse_args(argv)
    if args.end > DATA_END:
        parser.error(f"the study's bars end on {DATA_END}")
    if args.write_config and Path(args.write_config).exists():
        parser.error(f"{args.write_config} exists; a new config gets a new name")
    config = load_config(args.config)
    signals = run_book(with_every_rule(config), args.start, args.end)
    signals["tradable"] = signals.taken | signals.outcome.isin(["no slot left", "the fourth slot is taken", "ticker already traded today",
                                                                "same trade as another rule"])
    live = None if args.live is None else load_trades(args.live, "hgtp_engine")[0]
    rows = rule_rows(signals, config, live)
    print(f"{args.start} to {args.end}, $10k a trade\n")
    print(rows.to_string(index=False, float_format=lambda x: f"{x:,.2f}" if abs(x) < 10 else f"{x:,.0f}", na_rep=""))
    few = [r["rule"] for r in rows.to_dict("records") if r["signals"] < FEW]
    if few:
        print(f"\nFewer than {FEW} signals, the rank is mostly luck: {', '.join(few)}")
    print("\nBy year, taken trades:")
    print(by_year(signals, config).round(0).astype(int).to_string())
    print()
    for slots in sorted({config.slots, *args.slots}):
        book = signals if slots == config.slots else run_book(replace(with_every_rule(config), slots=slots, additions=()), args.start, args.end)
        book = of_book(book, config)
        taken = book[book.taken]
        print(summary(f"{slots} slots of ${config.capital / slots:,.0f}", dollars(taken, config.capital, slots), taken.day,
                      config.capital))
    if args.write_config:
        text = json.dumps(new_config(json.loads(Path(args.config).read_text()), rows), indent=1)
        with open(args.write_config, "x") as handle:
            handle.write(text + "\n")
        print(f"\n{args.write_config} written; compare it with {args.config} before you use it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
