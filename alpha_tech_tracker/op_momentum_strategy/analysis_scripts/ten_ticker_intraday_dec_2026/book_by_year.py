"""The current book (DELL for CRWD, CRWD in the shared 4th slot) by year: P&L, average deployed capital and the return on it, with the mock engine's
doubling, with the idle-slot split only, and flat $10k a trade.  Deployed = the most money open at once on a day, averaged over the days with a trade
(the wave engine's measure, Finding 46).  Not compounded.  Run from the repo root.  usage: book_by_year.py [--end 2026-12-24]"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from doubling_method import PLANS, build  # noqa: E402  (sets the bar history first)
import pandas as pd  # noqa: E402
from spcx_book import fall  # noqa: E402

SHOWN = {"mock's doubling": PLANS["just opened, until 10:00 (the mock)"], "all three doubled": PLANS["all three (the study)"], "idle split only": PLANS["idle only"], "flat $10k": lambda m, d: []}


def deployed(d, added):
    """The most money open at once that day."""
    z = [(t.entry_bar, t.exit_bar, 1e4) for t in d.book + d.slot] + [(max(k, t.entry_bar), t.exit_bar, u) for t, k, u in added]
    return max((sum(u for a, b, u in z if a <= bar < b) for bar in {a for a, _, _ in z}), default=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); m, D, days = build(ap.parse_args().end)
    for name, plan in SHOWN.items():
        rows = []
        for d in D:
            added = [y for y in plan(m, d) if y[2]]
            rows.append((sum(t.pct for t in d.book + d.slot) * 100 + sum(m.added(t, k) * u / 1e4 for t, k, u in added), deployed(d, added)))
        f = pd.DataFrame(rows, days, ["pnl", "deployed"]); g = f.groupby(f.index.year)
        o = pd.DataFrame({"pnl": g.pnl.sum(), "days traded": g.deployed.apply(lambda x: (x > 0).sum()), "avg deployed": g.deployed.apply(lambda x: x[x > 0].mean())}); o["return %"] = o.pnl / o["avg deployed"] * 100
        early = o[o.index <= 2024]
        print(f"\n{name}: total {f.pnl.sum():+,.0f}, a year {o.pnl.mean():+,.0f}, deployed {o['avg deployed'].mean():,.0f}, return on it {o['return %'].mean():+.1f}% (2020-24 {early['return %'].mean():+.1f}%), most cash {f.deployed.max():,.0f}, "
              f"drawdown {fall(f.pnl):+,.0f}, worst day {f.pnl.min():+,.0f}, sharpe {f.pnl.mean() / f.pnl.std() * 252 ** .5:.2f}"); print(o.round(1).to_string())


if __name__ == "__main__":
    main()
