"""Quiet-day fade: after a narrow or inside daily candle, fade the first 5-min close beyond that candle's high / low (by 15:00),
hold to the close.  Robustness of the rule found on SPCX (ipo_daily_candles.py): quiet-day definitions, entry delay, stops,
targets, cost, months, trade list; with other tickers given, the same rule unchanged on them.
$10k a trade, both sides, net of COST bps.  Narrow = smallest range of the last 5 sessions.
usage: quiet_day_fade.py TICKER START [--others A B C ...] [--ostart YYYY-MM-DD] [--end YYYY-MM-DD] [--cost 15]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

D_ = "/Users/victorhuang/work/alpha_tech_tracker"
sys.path.insert(0, D_)
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close
import sndk_patterns as sp

a_ = sys.argv[1:]
T, START = a_[0].upper(), date.fromisoformat(a_[1])
opt = lambda k, d: a_[a_.index(k) + 1] if k in a_ else d
END, COST = date.fromisoformat(opt("--end", "2026-12-24")), float(opt("--cost", 15))
OST = date.fromisoformat(opt("--ostart", "2025-01-02")); others = []
if "--others" in a_:
    for z in a_[a_.index("--others") + 1:]:
        if z.startswith("--"):
            break
        others.append(z.upper())


def load(t, start, first=None):
    x = fetch_bars([t], start, END, source="alpaca", feed=DataFeed.SIP)[t]
    x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))].copy()
    for day_, r in sp.SPLITS.get(t, []):
        x.loc[x.index.date < date.fromisoformat(day_), ["Open", "High", "Low", "Close"]] /= r
    g = {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if first is None or d >= first}
    return sorted(g), g


def table(t, start, first=None):
    days, g = load(t, start, first)
    h, l = (np.array([getattr(g[d], k).max() if k == "High" else getattr(g[d], k).min() for d in days]) for k in ("High", "Low"))
    cl = np.array([g[d].Close.iloc[-1] for d in days]); rng = h - l
    adr = pd.Series(rng).rolling(20, min_periods=5).mean().values
    mn = {k: rng <= pd.Series(rng).rolling(k).min().values for k in (3, 4, 5, 7)}
    ins = np.r_[False, (h[1:] <= h[:-1]) & (l[1:] >= l[:-1])]
    rows = []
    for t_ in range(8, len(days)):
        x = g[days[t_]]
        if len(x) != 78:
            continue
        C = x.Close.values; p = t_ - 1
        b = next((b for b in range(66) if C[b] > h[p] or C[b] < l[p]), None)
        if b is None:
            rows.append(dict(day=days[t_], s=0)); continue
        s = -1 if C[b] > h[p] else 1  # fade side
        rows.append(dict(day=days[t_], s=s, b=b, C=C, H=x.High.values, L=x.Low.values, adr=adr[p], hi=h[p], lo=l[p], rel=rng[p] / adr[p], inside=ins[p],
                         gapout=not (l[p] <= x.Open.iloc[0] <= h[p]), **{f"nr{k}": mn[k][p] for k in mn}))
    return pd.DataFrame(rows)


def pnl(r, delay=0, stop=None, target=None, until=77):
    b = int(r.b) + delay; e = r.C[b]
    for k in range(b + 1, until + 1):
        c = r.C[k]
        if stop is not None and r.s * (c - e) < -stop * r.adr:
            return r.s * (c / e - 1) * 1e4
        if target is not None and r.s * (c - target(r)) > 0:
            return r.s * (c / e - 1) * 1e4
    return r.s * (r.C[until] / e - 1) * 1e4


def stat(nm, p, day=None, mid=None, cost=COST):
    p = np.asarray(p, float) - cost
    if len(p) < 3:
        return print(f"  {nm:52s} {len(p)} trades")
    cu = np.r_[0, np.cumsum(p)]; dd = (cu - np.maximum.accumulate(cu)).min()
    hv = "" if mid is None else f" halves {p[np.array(day) < mid].sum():+6.0f} {p[np.array(day) >= mid].sum():+6.0f} |"
    print(f"  {nm:52s}{hv} {p.sum():+7.0f}/{len(p):<4d}{p.mean():+5.0f}/tr win {np.mean(p > 0):3.0%} t {p.mean() / p.std(ddof=1) * len(p) ** .5:+.1f} dd {dd:+6.0f} worst {p.min():+5.0f}")


F = table(T, date(2026, 1, 2) if START.year == 2026 else START, START); X = F[F.s != 0]
mid = F.day.iloc[len(F) // 2]; Q = X[(X.nr5 == True) | (X.inside == True)]
run = lambda d, **k: [pnl(r, **k) for r in d.itertuples()]
print(f"{T} from {F.day.iloc[0]}: {len(F)} sessions, {len(X)} with a break; halves split at {mid}; cost {COST:.0f} bps")
print("what counts as quiet"); defs = {"narrow (5) or inside [the rule]": Q, "inside day only": X[X.inside == True], "narrow, 3 sessions": X[X.nr3 == True], "narrow, 4": X[X.nr4 == True],
       "narrow, 5": X[X.nr5 == True], "narrow, 7": X[X.nr7 == True]}
for k in (.6, .7, .8, .9):
    defs[f"range < {k} ADR"] = X[X.rel < k]
defs["range 0.8-1.2 ADR"] = X[X.rel.between(.8, 1.2)]; defs["range > 1.2 ADR"] = X[X.rel > 1.2]; defs["not quiet (all other days)"] = X.drop(Q.index)
for k, d in defs.items():
    stat(k, run(d), d.day, mid)
print("the rule, varied")
stat("fade a break up (short)", run(Q[Q.s < 0]), Q[Q.s < 0].day, mid); stat("fade a break down (buy)", run(Q[Q.s > 0]), Q[Q.s > 0].day, mid)
stat("opened inside yesterday's range", run(Q[Q.gapout == False]), Q[Q.gapout == False].day, mid); stat("opened outside it", run(Q[Q.gapout == True]), Q[Q.gapout == True].day, mid)
stat("break by 10:00", run(Q[Q.b <= 5]), Q[Q.b <= 5].day, mid); stat("break after 10:00", run(Q[Q.b > 5]), Q[Q.b > 5].day, mid)
for k in (1, 2, 3, 6):
    stat(f"enter {5 * k} min later", run(Q, delay=k), Q.day, mid)
for k in (.2, .3, .5, .75):
    stat(f"stop {k} ADR (5-min close)", run(Q, stop=k), Q.day, mid)
stat("out at the middle of yesterday's candle", run(Q, target=lambda r: (r.hi + r.lo) / 2), Q.day, mid)
stat("out at its other end", run(Q, target=lambda r: r.lo if r.s < 0 else r.hi), Q.day, mid)
stat("out at 12:00 (breaks before 11:30)", run(Q[Q.b < 24], until=29), Q[Q.b < 24].day, mid)
for k in (5, 25, 40):
    stat(f"cost {k} bps", run(Q), Q.day, mid, cost=k)
p = pd.Series(np.array(run(Q)) - COST, index=pd.to_datetime(Q.day))
print("by month: " + "  ".join(f"{i:%b} {v.sum():+.0f}/{len(v)}" for i, v in p.groupby(pd.Grouper(freq="M"))))
print(f"without the best 2 trades {p.sort_values()[:-2].sum():+.0f}, best 5 {p.sort_values()[:-5].sum():+.0f}")
rg = np.random.default_rng(5); al = np.array(run(X)) - COST
print(f"random {len(Q)} of the {len(X)} break days do as well {np.mean([rg.choice(al, len(Q), replace=False).sum() >= p.sum() for _ in range(20000)]):.1%} of the time")
print("last 10: " + "  ".join(f"{d:%m-%d} {'sell' if s < 0 else 'buy'} {9 * 60 + 35 + 5 * b >= 0 and f'{(575 + 5 * int(b)) // 60}:{(575 + 5 * int(b)) % 60:02d}'} {v:+.0f}" for (d, v), s, b in list(zip(p.items(), Q.s, Q.b))[-10:]))
if others:
    print(f"\nthe same rule, unchanged, on other tickers from {OST} (fade quiet-day breaks | fade all other breaks)"); al = []
    for t in others:
        try:
            f = table(t, OST)
        except Exception as e:
            print(t, "failed", e); continue
        x = f[f.s != 0]; qd = x[(x.nr5 == True) | (x.inside == True)]; r = np.array(run(qd)) - COST; z = np.array(run(x.drop(qd.index))) - COST; al.append(r)
        y = pd.to_datetime(qd.day).dt.year.values
        print(f"  {t:5s} {r.sum():+7.0f}/{len(r):<4d}{r.mean():+5.0f}/tr win {np.mean(r > 0):3.0%}  (" + ", ".join(f"{k}: {r[y == k].sum():+.0f}" for k in sorted(set(y))) + f") | {z.mean():+5.0f}/tr on {len(z)}")
    stat("all of them", np.concatenate(al) + COST)
