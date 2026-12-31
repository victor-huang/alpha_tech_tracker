"""Red day, then a gap up: buy at 09:35, sell at 12:00.  Robustness on one ticker and the same rule unchanged on others.
Yesterday's regular-session candle closed below its open, today opens above yesterday's close.  $10k a trade, net of 15 bps.
usage: red_day_gap_up.py TICKER START SPLIT [--others A B ...] (others from 2024-11-01)"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close
import sndk_patterns as sp

T, START, SPLIT = sys.argv[1].upper(), date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
OTH = [z.upper() for z in sys.argv[sys.argv.index("--others") + 1:]] if "--others" in sys.argv else []
COST, END = 15, date(2026, 12, 24)


def table(t, start, first=None):
    x = fetch_bars([t], start, END, source="alpaca", feed=DataFeed.SIP)[t]
    x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))].copy()
    for d_, r in sp.SPLITS.get(t, []):
        x.loc[x.index.date < date.fromisoformat(d_), ["Open", "High", "Low", "Close"]] /= r
    rows, hist, prev = [], [], None
    for d, y in x.groupby(x.index.date):
        if first and d < first:
            continue
        y = y[y.index.time < session_close(d)]; o, c = y.Open.iloc[0], y.Close.values
        if prev and len(hist) >= 6 and len(y) == 78:
            a = np.mean(hist[-20:]); rows.append(dict(day=d, gap=(o - prev[1]) / a, body=(prev[1] - prev[0]) / a, o=o, C=c))
        prev = (o, c[-1]); hist.append(y.High.max() - y.Low.min())
    return pd.DataFrame(rows)


def st(nm, d, b=0, e=29, side=1, cost=COST, mid=SPLIT, price0=None):
    p = np.array([side * (r.C[e] / (r.o if price0 else r.C[b]) - 1) * 1e4 for r in d.itertuples()]) - cost
    if len(p) < 3:
        return p
    w = (d.day < mid).values; cu = np.r_[0, np.cumsum(p)]
    print(f"  {nm:44s} {p[w].sum():+6.0f}/{w.sum():<3d} {p[~w].sum():+6.0f}/{(~w).sum():<3d}| {p.sum():+6.0f}/{len(p):<4d}{p.mean():+5.0f}/tr win {np.mean(p > 0):3.0%} t {p.mean() / p.std(ddof=1) * len(p) ** .5:+.1f} "
          f"dd {(cu - np.maximum.accumulate(cu)).min():+6.0f} w/o best 3 {np.sort(p)[:-3].sum():+6.0f}")
    return p


F = table(T, date(2026, 1, 2), START); red, gu = F.body < 0, F.gap > 0; R = F[red & gu]
print(f"{T}: {len(F)} sessions; first half | second half (from {SPLIT}) | all")
p = st("red day + gap up, 09:35 -> 12:00", R)
st("  red day + gap down", F[red & ~gu]); st("  green day + gap up", F[~red & gu]); st("  green day + gap down", F[~red & ~gu]); st("  every day", F)
st("  mirror: green day + gap down, short", F[~red & ~gu], side=-1)
for g_ in (.05, .1, .2, .3):
    st(f"gap > {g_} ADR", F[red & (F.gap > g_)])
for b_ in (.1, .25, .5):
    st(f"red body > {b_} ADR", F[(F.body < -b_) & gu])
for nm, e in (("10:00", 5), ("10:30", 11), ("11:00", 17), ("13:00", 41), ("close", 77)):
    st(f"out at {nm}", R, e=e)
for nm, b in (("09:40", 1), ("09:45", 2), ("10:00", 5)):
    st(f"in at {nm}", R, b=b)
for k in (25, 40):
    st(f"cost {k} bps", R, cost=k)
s = pd.Series(p, index=pd.to_datetime(R.day)); print("by month: " + "  ".join(f"{i:%b} {v.sum():+.0f}/{len(v)}" for i, v in s.groupby(pd.Grouper(freq="M"))))
if OTH:
    print("same rule on other tickers, from 2024-11"); al, ba = [], []
    for t in OTH:
        f = table(t, date(2024, 11, 1)); r = f[(f.body < 0) & (f.gap > 0)]
        z = np.array([(u.C[29] / u.C[0] - 1) * 1e4 for u in r.itertuples()]) - COST; k = np.array([(u.C[29] / u.C[0] - 1) * 1e4 for u in f.itertuples()]) - COST
        al.append(z); ba.append(k); print(f"  {t:5s} {z.sum():+7.0f}/{len(z):<4d}{z.mean():+5.0f}/tr win {np.mean(z > 0):.0%} | every day {k.mean():+5.0f}/tr")
    z, k = np.concatenate(al), np.concatenate(ba); print(f"  all   {z.sum():+7.0f}/{len(z)} {z.mean():+.0f}/tr; every day {k.mean():+.0f}/tr; tickers positive {sum(q.sum() > 0 for q in al)}/{len(al)}")
