"""Buy a gap down at 09:35, sell the close, by the smallest gap traded (in ADR): is the cutoff robust?  $10k a trade, 2016 on.
Run from the repo root.  usage: gap_size.py TICKER [--cost 8]"""
import argparse

import numpy as np
import pandas as pd

import dip_buy

ap = argparse.ArgumentParser(); ap.add_argument("ticker"); ap.add_argument("--cost", type=float, default=8); a = ap.parse_args()
f, H, L, C = dip_buy.days_table(a.ticker); gap = (f.pc - f.o) / f.adr; p = pd.Series((C[:, -1] / C[:, 0] - 1) * 1e4 - a.cost, f.index); y = f.index.year
per = {"2016-19": y < 2020, "2020-25": (y >= 2020) & (y < 2026), "2026": y == 2026, "H2 26": f.index >= "2026-07-01"}
cell = lambda q: f"{q.sum():+7,.0f}/{len(q):<4d}{q.mean():+4.0f}"
print(f"{a.ticker}, cost {a.cost:.0f} bps: $ / trades, $ a trade")
for k in (0, .1, .15, .2, .25, .3, .35, .4, .5, .75):
    m = (gap > k).values; v = p[m].groupby(y[m]).sum(); print(f"  gap over {k:<4g} " + " | ".join(f"{n} {cell(p[m & w])}" for n, w in per.items()) + f" | years up {(v > 0).sum()}/{len(v)}")
print("by gap size")
for lo, hi in ((0, .1), (.1, .25), (.25, .4), (.4, .6), (.6, np.inf)):
    m = ((gap > lo) & (gap <= hi)).values; print(f"  {lo:g} to {hi:g} " + " | ".join(f"{n} {cell(p[m & w])}" for n, w in per.items()))
m = (gap > .25).values; print("over 0.25 by year", p[m].groupby(y[m]).sum().round(0).astype(int).to_dict(), "won 2026", round((p[m & per["2026"]] > 0).mean(), 2), "2020-25", round((p[m & per["2020-25"]] > 0).mean(), 2), "since Sep 25", cell(p[m & (f.index >= "2026-09-25")]), "2026 without the best 5", round(p[m & per["2026"]].sort_values()[:-5].sum()), "worst trade 2026", round(p[m & per["2026"]].min()))
