"""Small candle yesterday (|close - open| < 0.25 ADR): at 10:00 trade against QQQ's move since the open, hold to the close.
Robustness on one ticker, what drives it, and the same rule unchanged on other tickers.  $10k a trade, net of 15 bps.
usage: small_candle_qqq_fade.py TICKER START REPORT_REACTION_DATE [--others A B ...] (others from 2024-11-01)"""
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


def ses(t, start, first=None):
    x = fetch_bars([t], start, END, source="alpaca", feed=DataFeed.SIP)[t]
    x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))].copy()
    for d_, r in sp.SPLITS.get(t, []):
        x.loc[x.index.date < date.fromisoformat(d_), ["Open", "High", "Low", "Close"]] /= r
    return {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if first is None or d >= first}


def table(t, q, start, first=None):
    rows, hist, prev = [], [], None
    for d, y in ses(t, start, first).items():
        o, c = y.Open.iloc[0], y.Close.values; hist.append(y.High.max() - y.Low.min())
        if prev and len(hist) >= 7 and len(y) == 78 and d in q and len(q[d]) == 78:
            a = np.mean(hist[-21:-1]); z = q[d]
            rows.append(dict(day=d, body=abs(prev[1] - prev[0]) / a, rel=hist[-2] / a, green=prev[1] > prev[0], a=a, o=o, C=c, Q=z.Close.values / z.Open.iloc[0] - 1))
        prev = (o, c[-1])
    f = pd.DataFrame(rows); f["q"] = [r[5] * 1e4 for r in f.Q]; f["m"] = [(c[5] / o - 1) * 1e4 for c, o in zip(f.C, f.o)]; return f


def tr(d, b=5, e=77, side=None, stop=None):
    out = []
    for r in d.itertuples():
        s = -np.sign(r.Q[b]) if side is None else side(r)
        x = r.C[e]
        if stop:
            hit = [c for c in r.C[b + 1:e + 1] if s * (c - r.C[b]) < -stop * r.a]
            x = hit[0] if hit else x
        out.append(s * (x / r.C[b] - 1) * 1e4 if s else np.nan)
    return np.array(out, float)


def st(nm, d, p, cost=COST):
    k = ~np.isnan(p); d, p = d[k], p[k] - cost
    if len(p) < 4:
        return print(f"  {nm:50s} {len(p)} trades")
    w = (d.day < SPLIT).values; cu = np.r_[0, np.cumsum(p)]
    print(f"  {nm:50s} {p[w].sum():+6.0f}/{w.sum():<3d} {p[~w].sum():+6.0f}/{(~w).sum():<3d}| {p.sum():+6.0f}/{len(p):<4d}{p.mean():+5.0f}/tr win {np.mean(p > 0):3.0%} t {p.mean() / p.std(ddof=1) * len(p) ** .5:+.1f} "
          f"dd {(cu - np.maximum.accumulate(cu)).min():+6.0f} worst {p.min():+5.0f} w/o best 3 {np.sort(p)[:-3].sum():+6.0f}")


q = ses("QQQ", date(2026, 1, 2)); F = table(T, q, date(2026, 1, 2), START); R = F[F.body < .25]
print(f"{T}: {len(F)} sessions, {len(R)} after a small candle; before {SPLIT} | since | all"); base = tr(R); st("THE RULE", R, base)
print(" what drives it"); st("QQQ up at 10:00 -> short", R[R.q > 0], tr(R[R.q > 0])); st("QQQ down at 10:00 -> buy", R[R.q < 0], tr(R[R.q < 0]))
st("all other days (body >= 0.25)", F[F.body >= .25], tr(F[F.body >= .25])); st("every day", F, tr(F))
st("against the STOCK's own move instead", R, tr(R, side=lambda r: -np.sign(r.m)))
same = np.sign(R.q) == np.sign(R.m); st("stock moved with QQQ", R[same], tr(R[same])); st("stock moved the other way", R[~same], tr(R[~same]))
st("yesterday small and green", R[R.green], tr(R[R.green])); st("yesterday small and red", R[~R.green], tr(R[~R.green]))
st("small body, wide range (> 0.9 ADR)", R[R.rel > .9], tr(R[R.rel > .9])); st("small body, narrow range", R[R.rel <= .9], tr(R[R.rel <= .9]))
st("always buy after a small candle", R, tr(R, side=lambda r: 1)); st("always short after a small candle", R, tr(R, side=lambda r: -1))
print(" settings")
for k in (.1, .15, .2, .3, .35, .4, .5):
    st(f"body < {k} ADR", F[F.body < k], tr(F[F.body < k]))
st("body 0.25 - 0.5 ADR", F[F.body.between(.25, .5)], tr(F[F.body.between(.25, .5)]))
for k in (10, 20, 30, 50):
    st(f"QQQ moved > {k / 100:.1f}%", R[R.q.abs() > k], tr(R[R.q.abs() > k]))
for nm, b in (("09:35", 0), ("09:45", 2), ("09:50", 3), ("09:55", 4), ("10:05", 6), ("10:10", 7), ("10:15", 8), ("10:30", 11), ("11:00", 17)):
    st(f"decide and enter at {nm}", R, tr(R, b=b))
for nm, k in (("10:05", 6), ("10:15", 8)):
    st(f"QQQ's way fixed at 10:00, fill at {nm}", R, tr(R, b=k, side=lambda r: -np.sign(r.q)))
for nm, e in (("11:00", 17), ("12:00", 29), ("13:00", 41), ("14:00", 53), ("15:00", 65)):
    st(f"out at {nm}", R, tr(R, e=e))
for k in (.2, .3, .5, .75):
    st(f"stop {k} ADR", R, tr(R, stop=k))
for k in (25, 40):
    st(f"cost {k} bps", R, base, cost=k)
s = pd.Series(base - COST, index=pd.to_datetime(R.day)); print("by month: " + "  ".join(f"{i:%b} {v.sum():+.0f}/{len(v)}" for i, v in s.groupby(pd.Grouper(freq="M"))))
print("best / worst: " + "  ".join(f"{d:%m-%d} {v:+.0f}" for d, v in pd.concat([s.sort_values()[-4:][::-1], s.sort_values()[:4]]).items()))
g = np.random.default_rng(2); al = tr(F) - COST; al = al[~np.isnan(al)]
print(f"random {len(R)} days of the {len(al)} (fading QQQ) do as well {np.mean([g.choice(al, len(R), replace=False).sum() >= s.sum() for _ in range(20000)]):.1%}; random directions on these days {np.mean([(g.choice([-1, 1], len(R)) * base - COST).sum() >= s.sum() for _ in range(20000)]):.1%}")
if OTH:
    q2 = ses("QQQ", date(2024, 11, 1)); al, ba = [], []; print("same rule on other tickers, from 2024-11 (small-candle days | all days)")
    for t in OTH:
        f = table(t, q2, date(2024, 11, 1)); z, k = tr(f[f.body < .25]) - COST, tr(f) - COST; z, k = z[~np.isnan(z)], k[~np.isnan(k)]; al.append(z); ba.append(k)
        print(f"  {t:5s} {z.sum():+7.0f}/{len(z):<4d}{z.mean():+5.0f}/tr win {np.mean(z > 0):.0%} | {k.mean():+5.0f}/tr")
    z, k = np.concatenate(al), np.concatenate(ba); print(f"  all   {z.sum():+7.0f}/{len(z)} {z.mean():+.0f}/tr | {k.mean():+.0f}/tr; positive {sum(u.sum() > 0 for u in al)}/{len(al)}")
