"""Buy-only rules for a stock that drifts up during the session (found on FTNT): every day, first 5-min bar up, open below yesterday's
close, both, either.  By year from LAB_START (default 2016-01-04), share of the open-to-close gain captured, against random days of the
same stock, and on other tickers.  $10k a trade.  Run from the repo root.
usage: drift_rules.py TICKER [--cost 8] [--others T ...]"""
import argparse
import os
import sys
from datetime import date

os.environ.setdefault("LAB_START", "2016-01-04")
B = "alpha_tech_tracker/op_momentum_strategy/analysis_scripts/"
sys.path[:0] = [B + "ten_ticker_intraday_dec_2026", B]
import numpy as np
import pandas as pd
import hgtp_replay as h

ap = argparse.ArgumentParser(); ap.add_argument("ticker"); ap.add_argument("--cost", type=float, default=8); ap.add_argument("--others", nargs="*", default=[]); a = ap.parse_args()
lab = h._lab(date(2026, 12, 24))


def table(t):
    s = lab.load(t, full_only=False); k = sorted(s); rows = []
    for p, d in zip(k, k[1:]):
        x = s[d]
        if len(x) == 78:
            c = x.Close.values; rows.append((pd.Timestamp(d), x.Open.values[0], s[p].Close.values[-1], c[0], c[53], c[77]))
    return pd.DataFrame(rows, columns=["d", "o", "pc", "c0", "c14", "c"]).set_index("d")


def rules(f):
    up, dn = f.c0 > f.o, f.o < f.pc; cl, two = (f.c / f.c0 - 1) * 1e4 - a.cost, (f.c14 / f.c0 - 1) * 1e4 - a.cost
    return {"every day": cl, "first bar up": cl[up], "gap down": cl[dn], "gap down + first bar up": cl[dn & up], "gap down or first bar up": cl[dn | up], "gap down, sell 14:00": two[dn],
            "neither (gap up, first bar down)": cl[~dn & ~up]}


PER = {"2016-19": ("2016", "2019"), "2020-25": ("2020", "2025"), "2026": ("2026", "2026"), "H2 26": ("2026-07", "2026-12"), "since Sep 25": ("2026-09-25", "2026-12")}
f = table(a.ticker); R = rules(f); oc = (f.c / f.o - 1) * 1e4; cut = lambda x, k: x[PER[k][0]:PER[k][1]]
print(f"{a.ticker} {f.index[0].date()}..{f.index[-1].date()} {len(f)} full sessions, cost {a.cost:.0f} bps; sessions a year {f.groupby(f.index.year).size().to_dict()}")
print("open -> close, summed, no cost: " + "  ".join(f"{k} {cut(oc, k).sum():+,.0f}" for k in PER)); print("   by year", oc.groupby(oc.index.year).sum().round(0).astype(int).to_dict())
rng = np.random.default_rng(5); base = R["every day"]
for n, r in R.items():
    t = lambda x: x.mean() / x.std() * len(x) ** .5
    print(f"\n{n}\n   " + " | ".join(f"{k} {cut(r, k).sum():+,.0f}/{len(cut(r, k))} {cut(r, k).mean():+.0f} won {(cut(r, k) > 0).mean():.0%} t {t(cut(r, k)):+.1f}" for k in PER))
    y = r.groupby(r.index.year).sum(); e = r["2026"].cumsum()
    print(f"   by year {y.round(0).astype(int).to_dict()}  up {(y > 0).sum()}/{len(y)}; 2026 months up {(r['2026'].resample('M').sum() > 0).sum()}/12, max drawdown 2026 {(e - e.cummax().clip(lower=0)).min():+,.0f}, all {(r.cumsum() - r.cumsum().cummax()).min():+,.0f}; without the best 5 days: 2026 {r['2026'].sort_values()[:-5].sum():+,.0f}")
    print(f"   captured of 2026 open -> close: {r['2026'].sum() / oc['2026'].sum():.0%} on {len(r['2026']) / len(base['2026']):.0%} of days; random days of the same number do as well: " + ", ".join(
        f"{k} {np.mean([rng.choice(cut(base, k).values, len(cut(r, k)), replace=False).sum() >= cut(r, k).sum() for _ in range(2000)]):.0%}" for k in list(PER)[:3] if len(r) < len(base)))
if a.others:
    print(f"\nother tickers, $ a trade (trades): 2016-19 | 2020-25 | 2026"); A = {n: [] for n in R}
    for t in a.others:
        try: r = rules(table(t))
        except Exception as e: print(t, "no data", str(e)[:60]); continue
        print(f"  {t:5s} " + "  ".join(f"{n}: " + " | ".join(f"{cut(r[n], k).mean():+.0f}({len(cut(r[n], k))})" if len(cut(r[n], k)) else "-" for k in list(PER)[:3]) for n in ("every day", "first bar up", "gap down", "gap down + first bar up")))
        for n in R: A[n].append([cut(r[n], k).mean() for k in list(PER)[:3]])
    for n in R: z = np.array(A[n], float); print(f"  average {n:34s} {np.round(np.nanmean(z, 0), 1)}  positive {(z > 0).sum(0)} of {(~np.isnan(z)).sum(0)}")
