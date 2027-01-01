"""Pick a new listing's rules on the SECOND half of its sessions and test them on the FIRST half.
Pool = ipo_patterns_<T>.pkl (intraday) + ipo_daily_candles_<T>.pkl (daily candles) + a daily-context pool built here:
yesterday's candle / today's gap x an intraday entry x side x exit (10:00, 12:00, close).
$10k a trade, net of 15 bps.  Rules need MIN trades in the second half.  Luck check: every calendar week gets a random sign
for all rules together (5,000 draws).  'since' = results from the session after the latest earnings report.
usage: ipo_recent_first.py TICKER LISTING_DATE LATEST_REACTION_DATE [--split YYYY-MM-DD]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

a_ = sys.argv[1:]
T, IPO, ER = a_[0].upper(), date.fromisoformat(a_[1]), date.fromisoformat(a_[2])
SPLIT = date.fromisoformat(a_[a_.index("--split") + 1]) if "--split" in a_ else date(2026, 9, 22)
COST, MIN = 15.0, 12
bars = fetch_bars([T, "QQQ"], date(2026, 1, 2), date(2026, 12, 24), source="alpaca", feed=DataFeed.SIP)


def ses(t):
    x = bars[t]; x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
    return {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if d >= IPO}


g, q = ses(T), ses("QQQ"); days = sorted(g)
o, h, l, c = (np.array(z, float) for z in zip(*[(y.Open.iloc[0], y.High.max(), y.Low.min(), y.Close.iloc[-1]) for y in (g[d] for d in days)]))
S = pd.Series; rng = h - l; adr = S(rng).rolling(20, min_periods=5).mean().values
ma8, ma20 = S(c).rolling(8, min_periods=5).mean().values, S(c).rolling(20, min_periods=10).mean().values
body, pos = (c - o) / adr, (c - l) / rng; chg = np.r_[np.nan, c[1:] - c[:-1]]
nr = rng <= S(rng).rolling(5).min().values; ins = np.r_[False, (h[1:] <= h[:-1]) & (l[1:] >= l[:-1])]
R = {}
for t in range(6, len(days)):
    x = g[days[t]]
    if len(x) != 78 or len(q[days[t]]) != 78:
        continue
    p = t - 1; C = x.Close.values; Q = q[days[t]].Close.values / q[days[t]].Open.iloc[0] - 1; gap = (o[t] - c[p]) / adr[p]
    ctx = {"any day": True, "yesterday up": chg[p] > 0, "yesterday down": chg[p] < 0, "yesterday green": body[p] > 0, "yesterday red": body[p] < 0,
           "yesterday big body": abs(body[p]) > .5, "yesterday small body": abs(body[p]) < .25, "yesterday quiet": nr[p] or ins[p],
           "yesterday strong close": pos[p] > .7, "yesterday weak close": pos[p] < .3, "above MA8": c[p] > ma8[p], "below MA8": c[p] < ma8[p],
           "above MA20": c[p] > ma20[p], "below MA20": c[p] < ma20[p], "gap up": gap > .1, "gap down": gap < -.1, "small gap": abs(gap) <= .1}
    m = lambda b: np.sign(C[b] - o[t])
    ent = {"every@09:35": (0, 1), "first bar@09:35": (0, m(0)), "gap way@09:35": (0, np.sign(gap)), "yesterday's way@09:35": (0, np.sign(body[p])),
           "agree QQQ@09:45": (2, m(2) if m(2) == np.sign(Q[2]) else 0), "move@10:00": (5, m(5)), "move@10:30": (11, m(11)), "QQQ way@10:00": (5, np.sign(Q[5])),
           "move@12:00": (29, m(29)), "QQQ way@12:00": (29, np.sign(Q[29])), "move@13:00": (41, m(41)), "move@14:00": (53, m(53)), "QQQ way@14:00": (53, np.sign(Q[53])),
           "agree QQQ@14:00": (53, m(53) if m(53) == np.sign(Q[53]) else 0)}
    for en, (b, s) in ent.items():
        for xl, xb in (("10:00", 5), ("12:00", 29), ("close", 77)):
            if xb - b < 3:
                continue
            r = (C[xb] / C[b] - 1) * 1e4
            for cn, ok in ctx.items():
                if not ok or s == 0:
                    continue
                for act, k in (("go", s), ("fade", -s)):
                    if en == "every@09:35":
                        nm = f"{'buy' if k > 0 else 'short'}@09:35 -> {xl} | {cn}"; R.setdefault(nm, []).append((days[t], k * r)); continue
                    R.setdefault(f"{en} {act} -> {xl} | {cn} | both", []).append((days[t], k * r))
                    R.setdefault(f"{en} {act} -> {xl} | {cn} | {'long' if k > 0 else 'short'}", []).append((days[t], k * r))
n_ctx = len(R)
P = pd.read_pickle(f"ipo_patterns_{T}.pkl").set_index("day")
for k in P:
    y = P[k].dropna(); R["[intraday] " + k] = list(zip(y.index, y.values))
Z = pd.read_pickle(f"ipo_daily_candles_{T}.pkl")
for k, v in Z["trades"].items():
    R["[candle] " + k] = [(Z["days"][t], pnl + COST) for t, pnl, _ in v]

ix = {d: i for i, d in enumerate(days)}; names = [k for k, v in R.items() if sum(d >= SPLIT for d, _ in v) >= MIN]; J = len(names)
G = np.full((len(days), J), np.nan)
for j, k in enumerate(names):
    for d, v in R[k]:
        G[ix[d], j] = v
late = np.array([d >= SPLIT for d in days]); since = np.array([d >= ER for d in days])
wk = np.unique([d.isocalendar()[0] * 100 + d.isocalendar()[1] for d in days], return_inverse=True)[1]; nw = wk.max() + 1


def parts(mask):
    y = np.where(mask[:, None], np.nan_to_num(G), 0); return np.array([y[wk == i].sum(0) for i in range(nw)]), (~np.isnan(G[mask])).sum(0), (y ** 2).sum(0)


(Wl, Nl, Ql), (We, Ne, Qe) = parts(late), parts(~late)
tf = lambda gross, N, Q2: (gross / np.maximum(N, 1) - COST) / np.sqrt(np.maximum(Q2 / np.maximum(N, 1) - (gross / np.maximum(N, 1)) ** 2, 1e-9) / np.maximum(N - 1, 1))
A, B = We.sum(0) - COST * Ne, Wl.sum(0) - COST * Nl; tl, te = tf(Wl.sum(0), Nl, Ql), tf(We.sum(0), Ne, Qe); ok = Ne >= 8
print(f"{T}: pick on {SPLIT}..{days[-1]} ({late.sum()} sessions), test on {days[6]}..{SPLIT} ({(~late).sum() - 6}); {J} rules with {MIN}+ late trades ({n_ctx} context rules built)")


def row(j):
    y = G[:, j] - COST; s = y[since]; s = s[~np.isnan(s)]
    return f"  {names[j][:84]:84s} {B[j]:+6.0f}/{Nl[j]:<3d}{B[j] / Nl[j]:+5.0f} t{tl[j]:+.1f} | {A[j]:+6.0f}/{Ne[j]:<3d}{A[j] / max(Ne[j], 1):+5.0f} t{te[j]:+.1f} | since report {s.sum():+6.0f}/{len(s)}"


def distinct(order, k):
    out = []
    for j in order:
        y = np.nan_to_num(G[late, j])
        if all(np.corrcoef(y, np.nan_to_num(G[late, i]))[0, 1] < .8 for i in out):
            out.append(j)
        if len(out) == k:
            break
    return out


cand = [j for j in np.argsort(-tl) if ok[j]]; top = distinct(cand, 25)
print("\nA. best 25 different rules on the second half, by t:  second half $ / trades, $ a trade | FIRST half (test) | since the latest report"); [print(row(j)) for j in top]
print(f"   the 25: second half {B[top].mean():+.0f} a rule ({np.mean(B[top] / Nl[top]):+.0f}/tr), first half {A[top].mean():+.0f} ({np.mean(A[top] / Ne[top]):+.0f}/tr), {np.sum(A[top] > 0)} of 25 positive; "
      f"all rules in the first half {A[ok].mean():+.0f} ({np.mean(A[ok] > 0):.0%} positive)")
topd = distinct([j for j in np.argsort(-B) if ok[j]], 25); print(f"   best 25 by $: second half {B[topd].mean():+.0f}, first half {A[topd].mean():+.0f}, {np.sum(A[topd] > 0)} of 25 positive")
rk = lambda a, b: S(a).rank().corr(S(b).rank()); print(f"   rank correlation of all rules, second -> first half {rk(tl[ok], te[ok]):+.2f}")
mn = np.minimum(tl, te); rg = np.random.default_rng(4); ml, mm, cnt = [], [], []
for _ in range(5000):
    z = rg.choice([-1, 1], nw); a, b = tf(z @ Wl, Nl, Ql), tf(z @ We, Ne, Qe); ml.append(b[ok].max() * 0 + a[ok].max()); mm.append(np.minimum(a, b)[ok].max())
    cnt.append(((a > 1.5) & (b > 1) & ok).sum())
print(f"   best second-half t {tl[ok].max():.1f}: luck gives one as good {np.mean(np.array(ml) >= tl[ok].max()):.0%} of the time")
print("\nB. picked on the second half (t > 1.5) that also passed the first (t > 1), by the weaker half")
ps = [j for j in np.argsort(-mn) if ok[j] and tl[j] > 1.5 and te[j] > 1]; [print(row(j)) for j in distinct(ps, 15)]
print(f"   {len(ps)} rules pass; luck {np.mean(cnt):.0f} on average, as many {np.mean(np.array(cnt) >= len(ps)):.0%} of the time; best weaker-half t {mn[ok].max():.1f}, luck as good {np.mean(np.array(mm) >= mn[ok].max()):.0%}")
print("\nC. the earlier leads"); [print(row(names.index(k))) for k in ("[candle] break of yesterday's range, after narrow / inside day: fade | both | day", "[intraday] agree@09:45 long /close") if k in names]
pd.DataFrame(G, index=days, columns=names).to_pickle(f"ipo_recent_first_{T}.pkl")
