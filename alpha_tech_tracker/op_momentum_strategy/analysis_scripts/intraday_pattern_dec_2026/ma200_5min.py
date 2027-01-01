"""A ticker's price against its 5-min 200-bar average (regular session bars only, about 2.6 sessions), from its listing on.
  A  rest of day by side and distance      B  rules: follow / fade the side, stretch, cross, touch-and-bounce
  C  the side as a filter on the ticker's other rules (red day + gap up, small-candle QQQ fade, quiet-day fade)
$10k a trade, net of 15 bps, to the close unless named.  Distances in ADR (mean range of up to 20 prior sessions).
Luck check: every calendar week gets a random sign for all part-B rules together.
usage: ma200_5min.py TICKER LISTING_DATE SPLIT REPORT_REACTION_DATE"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

T = sys.argv[1].upper(); IPO, SPLIT, ER = (date.fromisoformat(z) for z in sys.argv[2:5]); COST = 15
bars = fetch_bars([T, "QQQ"], date(2026, 1, 2), date(2026, 12, 24), source="alpaca", feed=DataFeed.SIP)


def ses(t):
    x = bars[t]; x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0)) & (x.index.date >= IPO)]
    return x[[u.time() < session_close(u.date()) for u in x.index]].copy()


X, Q = ses(T), ses("QQQ"); X["m"] = X.Close.rolling(200).mean()
g, q = dict(list(X.groupby(X.index.date))), dict(list(Q.groupby(Q.index.date))); days = sorted(g); rows = []
rng = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days}); adr = rng.rolling(20, min_periods=5).mean().shift(1)
nr = rng <= rng.rolling(5).min()
for i, d in enumerate(days):
    x = g[d]
    if i < 6 or len(x) != 78 or np.isnan(x.m.iloc[0]) or len(q[d]) != 78:
        continue
    p = g[days[i - 1]]; pp = g[days[i - 2]]
    rows.append(dict(day=d, a=adr[d], o=x.Open.iloc[0], C=x.Close.values, H=x.High.values, L=x.Low.values, M=x.m.values, Q=q[d].Close.values / q[d].Open.iloc[0] - 1,
                     body=(p.Close.iloc[-1] - p.Open.iloc[0]) / adr[d], gap=x.Open.iloc[0] - p.Close.iloc[-1], ph=p.High.max(), pl=p.Low.min(), pm=p.m.iloc[-1], pm2=p.m.iloc[0],
                     quiet=nr[days[i - 1]] or (p.High.max() <= pp.High.max() and p.Low.min() >= pp.Low.min())))
F = list(pd.DataFrame(rows).itertuples()); print(f"{T}: {len(F)} sessions with a 5-min MA200, {F[0].day}..{F[-1].day}; halves split {SPLIT}; report {ER}; cost {COST} bps")
dist = lambda r, b: (r.C[b] - r.M[b]) / r.a
TB = {"09:35": 0, "10:00": 5, "10:30": 11, "12:00": 29, "14:00": 53}


def st(nm, tr):
    """tr: list of (day, gross bps)"""
    if len(tr) < 4:
        return print(f"  {nm:60s} {len(tr)} trades")
    d = np.array([z[0] for z in tr]); p = np.array([z[1] for z in tr], float) - COST; w = d < SPLIT; e = d >= ER; cu = np.r_[0, np.cumsum(p)]
    print(f"  {nm:60s} {p[w].sum():+6.0f}/{w.sum():<3d}{p[~w].sum():+6.0f}/{(~w).sum():<3d}| {p.sum():+6.0f}/{len(p):<4d}{p.mean():+5.0f}/tr win {np.mean(p > 0):3.0%} t {p.mean() / p.std(ddof=1) * len(p) ** .5:+.1f} "
          f"dd {(cu - np.maximum.accumulate(cu)).min():+6.0f} | since report {p[e].sum():+6.0f}/{e.sum()}")


ret = lambda r, b, e=77: (r.C[e] / r.C[b] - 1) * 1e4
print("\nA. what SPCX does next (gross bps to the close, up %), by distance from the average".replace("SPCX", T)); ed = [-9, -1.5, -.75, -.25, .25, .75, 1.5, 9]
for lab, b in TB.items():
    c = []
    for lo, hi in zip(ed, ed[1:]):
        v = np.array([ret(r, b) for r in F if lo <= dist(r, b) < hi]); c.append(f"{v.mean():+5.0f} {np.mean(v > 0):4.0%} ({len(v):2d})" if len(v) else "      -        ")
    ab, be = [np.array([ret(r, b) for r in F if s * dist(r, b) > 0]) for s in (1, -1)]
    print(f"  {lab}  " + "  ".join(c) + f"  || above {ab.mean():+4.0f} ({len(ab)})  below {be.mean():+4.0f} ({len(be)})")
print("         columns: < -1.5 | -1.5..-0.75 | -0.75..-0.25 | within 0.25 | 0.25..0.75 | 0.75..1.5 | > 1.5 ADR")

R = {}
for lab, b in TB.items():
    for act, k in (("follow", 1), ("fade", -1)):
        for nm, ok in {"any distance": lambda z: True, "within 0.5 ADR": lambda z: abs(z) < .5, "more than 1 ADR away": lambda z: abs(z) > 1, "more than 1.5 ADR away": lambda z: abs(z) > 1.5}.items():
            for sd, ss in (("both", 0), ("long", 1), ("short", -1)):
                t = [(r.day, k * np.sign(dist(r, b)) * ret(r, b)) for r in F if ok(dist(r, b)) and (ss == 0 or k * np.sign(dist(r, b)) == ss)]
                R[f"{act} the side @{lab}, {nm} | {sd}"] = t
    for nm, sl in (("average rising", 1), ("average falling", -1)):
        R[f"price and slope agree @{lab}, {nm}"] = [(r.day, sl * ret(r, b)) for r in F if np.sign(r.M[b] - r.pm2) == sl and np.sign(dist(r, b)) == sl]
        R[f"price against slope @{lab}, {nm} (buy dips / short rips)"] = [(r.day, sl * ret(r, b)) for r in F if np.sign(r.M[b] - r.pm2) == sl and np.sign(dist(r, b)) == -sl]


def first(r, kind):
    s0 = np.sign(r.o - r.M[0])
    for b in range(1, 66):
        s = np.sign(r.C[b] - r.M[b])
        if kind == "cross" and s == -s0:
            return b, s
        near = r.L[b] <= r.M[b] if s0 > 0 else r.H[b] >= r.M[b]
        if kind == "bounce" and s == -s0:
            return None                                  # it closed through: no bounce
        if kind == "bounce" and near and s == s0 and abs(r.o - r.M[0]) > .1 * r.a:
            return b, s
        if kind == "cross2" and s == -s0 and np.sign(r.C[b - 1] - r.M[b - 1]) == -s0:
            return b, s


for kind, nm in (("cross", "first close through the average, go"), ("cross2", "2 closes through the average, go"), ("bounce", "touches it and closes back on its side, go")):
    e = [(r, first(r, kind)) for r in F]; e = [(r, z) for r, z in e if z]
    for sd, ss in (("both", 0), ("long", 1), ("short", -1)):
        R[f"{nm} | {sd}"] = [(r.day, s * ret(r, b)) for r, (b, s) in e if ss in (0, s)]
        R[f"{nm.replace('go', 'fade')} | {sd}"] = [(r.day, -s * ret(r, b)) for r, (b, s) in e if ss in (0, -s)]
R["gap across the average, go @09:35"] = [(r.day, np.sign(r.gap) * ret(r, 0)) for r in F if np.sign(r.o - r.M[0]) == -np.sign(r.o - r.gap - r.pm)]
R["gap across the average, fade @09:35"] = [(d, -v) for d, v in R["gap across the average, go @09:35"]]
R = {k: v for k, v in R.items() if len(v) >= 12}; ks = list(R); sc = lambda v: (lambda p: p.mean() / p.std(ddof=1) * len(p) ** .5)(np.array([z[1] for z in v]) - COST)
tv = {k: sc(v) for k, v in R.items()}; half = {k: (sum(z[1] - COST for z in v if z[0] < SPLIT), sum(z[1] - COST for z in v if z[0] >= SPLIT)) for k, v in R.items()}
print("\nB. main rules ($ / trades: first half, second half | all)")
for k in ks:
    if ("any distance | both" in k) or "touches" in k and "both" in k or "through" in k and "both" in k or "gap across" in k:
        st(k, R[k])
print("  -- best 12 of all by t"); [st(k, R[k]) for k in sorted(ks, key=lambda k: -tv[k])[:12]]
di = {r.day: i for i, r in enumerate(F)}; G = np.zeros((len(F), len(ks)))
for j, k in enumerate(ks):
    for d, v in R[k]:
        G[di[d], j] = v
N = np.array([len(R[k]) for k in ks]); S2 = (G ** 2).sum(0); wk = np.unique([r.day.isocalendar()[1] for r in F], return_inverse=True)[1]; W = np.array([G[wk == i].sum(0) for i in range(wk.max() + 1)])
rg = np.random.default_rng(1); mx = [np.max((lambda m: (m - COST) / np.sqrt((S2 / N - m ** 2) / (N - 1)))(rg.choice([-1, 1], len(W)) @ W / N)) for _ in range(5000)]
print(f"  {len(ks)} rules, positive in both halves {sum(a > 0 and b > 0 for a, b in half.values())}; best t {max(tv.values()):.1f}, luck gives one as good {np.mean(np.array(mx) >= max(tv.values())):.0%} of the time")

print("\nC. as a filter on the other rules (side known at entry)")


def quiet(r):
    b = next((b for b in range(66) if r.C[b] > r.ph or r.C[b] < r.pl), None)
    return None if b is None or not r.quiet else (b, -1 if r.C[b] > r.ph else 1, 77)


for nm, fn in {"red day + gap up, buy 09:35 -> 12:00": lambda r: (0, 1, 29) if r.body < 0 and r.gap > 0 else None,
               "small candle, against QQQ 10:00": lambda r: (5, -np.sign(r.Q[5]), 77) if abs(r.body) < .25 else None, "quiet-day fade": quiet}.items():
    e = [(r, fn(r)) for r in F]; e = [(r, z) for r, z in e if z and z[1]]; f = lambda ok: [(r.day, s * ret(r, b, x)) for r, (b, s, x) in e if ok(r, b, s)]
    st(nm, f(lambda r, b, s: True)); st("   price above the average", f(lambda r, b, s: dist(r, b) > 0)); st("   price below the average", f(lambda r, b, s: dist(r, b) < 0))
    st("   trade with the side (buy above, short below)", f(lambda r, b, s: s * dist(r, b) > 0)); st("   trade against the side", f(lambda r, b, s: s * dist(r, b) < 0))
    st("   within 0.75 ADR of it", f(lambda r, b, s: abs(dist(r, b)) < .75)); st("   further than 0.75 ADR", f(lambda r, b, s: abs(dist(r, b)) >= .75))
r = X.iloc[-1]; print(f"\nnow: close {r.Close:.2f}, 5-min MA200 {r.m:.2f}, {(r.Close - r.m) / rng[-20:].mean():+.2f} ADR")
