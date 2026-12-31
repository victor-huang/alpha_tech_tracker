"""Patterns of a newly listed stock, from its own bars after the listing only (an older security may have used the symbol).
SIP 5-min bars; half-days are cut at their real close: they count for prior-day values but are not traded.
ADR = mean high - low of up to 20 prior sessions (at least 5), so the first 5 sessions are not traded.
$10k a trade, never compounded, net of COST bps round trip.  Stops trigger on a 5-min close.
  1 profile   overnight vs session by month, movement by hour, does the move so far carry on, link to QQQ
  2 fixed     rules fixed earlier on other tickers, run unchanged (nothing is chosen here, so every session is a test)
  3 search    entries x sides x exits: best on the first half of the sessions, then the second half; luck check = the
              day's gross results get random signs (the same sign for all rules on a day), best rule of the whole pool
  4 daily     buy the close / short the close after a day type, out at the next open, next close, or 3 / 5 closes later
usage: ipo_patterns.py TICKER LISTING_DATE [--end YYYY-MM-DD] [--cost 15]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

args = sys.argv[1:]
T, IPO = args[0].upper(), date.fromisoformat(args[1])
END = date.fromisoformat(args[args.index("--end") + 1]) if "--end" in args else date(2026, 12, 24)
COST = float(args[args.index("--cost") + 1]) if "--cost" in args else 15.0
FEE = COST  # $ on $10k: 1 bp = $1
TB = {"10:00": 5, "10:30": 11, "11:00": 17, "12:00": 29, "13:00": 41, "14:00": 53, "15:00": 65}
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 200)

bars = fetch_bars([T, "QQQ"], date(2026, 1, 2), END, source="alpaca", feed=DataFeed.SIP)


def sessions(t):
    x = bars[t]; x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
    return {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if d >= IPO}


g, q = sessions(T), sessions("QQQ")
D = pd.DataFrame({d: dict(o=x.Open.iloc[0], h=x.High.max(), l=x.Low.min(), c=x.Close.iloc[-1], n=len(x)) for d, x in g.items()}).T
D["qc"] = pd.Series({d: q[d].Close.iloc[-1] for d in g})
D["adr"] = (D.h - D.l).rolling(20, min_periods=5).mean().shift(1)
D["ma20"] = D.c.rolling(20, min_periods=10).mean().shift(1)
for k in "ohlc":
    D["p" + k] = D[k].shift(1)
D["padr"] = D.adr.shift(1)
D["on"] = (D.o / D.pc - 1) * 100; D["oc"] = (D.c / D.o - 1) * 100
D["mon"] = [f"{d.year}-{d.month:02d}" for d in D.index]
days = [d for d in D.index if D.n[d] == 78 and D.adr[d] > 0 and len(q[d]) == 78]
half = days[len(days) // 2]
print(f"{T}: listed {D.index[0]}, {len(D)} sessions to {D.index[-1]}, {len(days)} tradable; halves split at {half}; cost {COST:.0f} bps")

# ------------------------------------------------------------------ 1 profile
m = D.groupby("mon").agg(sessions=("o", "size"), overnight=("on", "sum"), session=("oc", "sum"), avg_abs_session=("oc", lambda s: s.abs().mean()),
                         range_pct=("h", lambda s: ((s - D.l[s.index]) / D.o[s.index]).mean() * 100), up_days=("oc", lambda s: (s > 0).mean() * 100))
m["stock"] = D.groupby("mon").apply(lambda s: (s.c.iloc[-1] / (s.pc.iloc[0] if s.pc.iloc[0] > 0 else s.o.iloc[0]) - 1) * 100)
print("\n1. by month, % added up"); print(m.round(1))
print(f"   total: overnight {D.on.sum():+.1f}, session {D.oc.sum():+.1f}; first open -> last close {(D.c.iloc[-1] / D.o.iloc[0] - 1) * 100:+.1f}%, "
      f"first close -> {(D.c.iloc[-1] / D.c.iloc[0] - 1) * 100:+.1f}%")
O = np.array([g[d].Open.values for d in days]); H = np.array([g[d].High.values for d in days]); L = np.array([g[d].Low.values for d in days])
C = np.array([g[d].Close.values for d in days]); V = np.array([g[d].Volume.values for d in days])
QO = np.array([q[d].Open.iloc[0] for d in days]); QC = np.array([q[d].Close.values for d in days])
X = D.loc[days]; o0 = O[:, 0]; adr = X.adr.values.astype(float); pc = X.pc.values.astype(float); n = len(days)
first = np.array([d < half for d in days])
seg = [("09:30-10:00", None, 5), ("10-11", 5, 17), ("11-12", 17, 29), ("12-13", 29, 41), ("13-14", 41, 53), ("14-15", 53, 65), ("15-16", 65, 77)]
print("\n   segment: avg |move| %, summed move % (first half / second half)")
for nm, a, b in seg:
    r = (C[:, b] / (o0 if a is None else C[:, a]) - 1) * 100
    print(f"   {nm:12s} {np.abs(r).mean():.2f}   {r[first].sum():+6.1f} / {r[~first].sum():+6.1f}")
hh, ll = H.argmax(1), L.argmin(1); rg = H.max(1) - L.min(1); pos = (C[:, -1] - L.min(1)) / rg
print(f"   high in the first hour {np.mean(hh < 12):.0%}, low {np.mean(ll < 12):.0%}, either {np.mean((hh < 12) | (ll < 12)):.0%}; "
      f"close in the top / bottom 20% of the range {np.mean((pos > .8) | (pos < .2)):.0%}")
print("   rank correlation with the rest of the day:   stock so far  |  QQQ so far   (first half, second half)")
rk = lambda a, b: pd.Series(a).rank().corr(pd.Series(b).rank())
for lab, b in {"09:35": 0, **TB}.items():
    s, qs, r = C[:, b] / o0 - 1, QC[:, b] / QO - 1, C[:, 77] / C[:, b] - 1
    print(f"     {lab}  {rk(s[first], r[first]):+.2f} {rk(s[~first], r[~first]):+.2f}   |  {rk(qs[first], r[first]):+.2f} {rk(qs[~first], r[~first]):+.2f}")
print(f"   gap -> rest of day {rk(X.on, X.oc):+.2f}; prior day's session -> this session {rk(X.pc / X.po, X.oc):+.2f}; "
      f"session R^2 with QQQ {np.corrcoef(X.oc.astype(float), QC[:, 77] / QO - 1)[0, 1] ** 2:.2f}")

# ------------------------------------------------------------------ trades
gap = (o0 - pc) / adr; sg = np.sign; vw = np.cumsum((H + L + C) / 3 * V, 1) / np.cumsum(V, 1)


def pnl(B, S, stop=None, until=77):
    """$ on $10k per session, gross (nan = no trade).  stop = distance in price; exits on a 5-min close."""
    out = np.full(n, np.nan)
    for i in range(n):
        s, b = S[i], int(B[i]) if np.ndim(B) else B
        if s == 0 or np.isnan(s):
            continue
        e, path = C[i, b], C[i, b + 1:until + 1]; x = path[-1]
        if stop is not None:
            hit = np.nonzero(s * (path - e) < -stop[i])[0]
            if len(hit):
                x = path[hit[0]]
        out[i] = s * (x / e - 1) * 1e4
    return out


def line(nm, x):
    y = x - FEE; k = ~np.isnan(y); a, b = y[k & first], y[k & ~first]; z = y[k]
    if not len(z):
        return f"  {nm:58s} no trades"
    t = z.mean() / (z.std(ddof=1) / np.sqrt(len(z))) if len(z) > 2 else np.nan
    cum = np.cumsum(z); dd = (cum - np.maximum.accumulate(np.r_[0, cum])[1:]).min()
    return (f"  {nm:58s} {a.sum():+7.0f}/{len(a):<3d} {b.sum():+7.0f}/{len(b):<3d} | {z.sum():+7.0f}/{len(z):<3d} {z.mean():+5.0f}/tr "
            f"win {np.mean(z > 0):.0%} t {t:+.1f} dd {dd:+.0f}")


s1, s3b, s6 = sg(C[:, 0] - o0), sg(C[:, 2] - o0), sg(C[:, 5] - o0)
q3, q6, q12 = sg(QC[:, 2] - QO), sg(QC[:, 5] - QO), sg(QC[:, 11] - QO)
st = 0.3 * adr
prevo2c = ((X.pc - X.po) / X.padr).values.astype(float); prevpos = ((X.pc - X.pl) / (X.ph - X.pl)).values.astype(float)
below = (X.pc < X.ma20).values
A = np.where(s3b == q3, s3b, 0)
fixed = {
    "SNDK drive 09:35, stop 0.3 ADR": pnl(0, s1, st),
    "SNDK/CRWV gap follow 10:00, stop 0.3 ADR": pnl(5, np.where((np.abs(gap) > .16) & (s6 == sg(gap)), s6, 0), st),
    "APP A: 09:45 stock and QQQ agree, both sides": pnl(2, A),
    "APP A long only": pnl(2, np.where(A > 0, 1, 0)),
    "APP B: 10:00 QQQ's way, both sides": pnl(5, q6),
    "APP B long only": pnl(5, np.where(q6 > 0, 1, 0)),
    "APP A, else B": np.where(A != 0, pnl(2, A), pnl(5, q6)),
    "QBTS/RGTI/ASTS agree 10:00 (gap way + MA20 side), stop 0.3": pnl(5, np.where((np.abs(gap) > .16) & (s6 == sg(gap)) & (sg(pc - X.ma20.values.astype(float)) == s6), s6, 0), st),
    "BE gap fade > 0.5 ADR, 09:35": pnl(0, np.where(np.abs(gap) > .5, -sg(gap), 0)),
    "PLTR gap-down buy < -0.5 ADR, 09:35": pnl(0, np.where(gap < -.5, 1, 0)),
    "CRWD bounce day: gap down > 0.5 ADR, first bar up, buy": pnl(0, np.where((gap < -.5) & (s1 > 0), 1, 0)),
    "ALAB prior big day fade (> 0.8 ADR), below MA20": pnl(0, np.where((np.abs(prevo2c) > .8) & below, -sg(prevo2c), 0)),
    "ALAB weak-close buy (bottom 20%), below MA20": pnl(0, np.where((prevpos < .2) & below, 1, 0)),
    "weak-close buy, all days": pnl(0, np.where(prevpos < .2, 1, 0)),
    "MRNA catch-up 10:30: QQQ up, stock down, buy": pnl(11, np.where((q12 > 0) & (C[:, 11] < o0), 1, 0)),
    "MRNA gap-up day, buy 09:35": pnl(0, np.where(gap > 0, 1, 0)),
    "15-min range breakout, stop 0.3 ADR": None,
    "baseline: long every day from 09:35": pnl(0, np.ones(n)),
    "baseline: short every day from 09:35": pnl(0, -np.ones(n)),
}


def breakout(k, last=53):
    B, S = np.zeros(n, int), np.zeros(n); hi, lo = H[:, :k].max(1), L[:, :k].min(1)
    for i in range(n):
        for b in range(k, last + 1):
            if C[i, b] > hi[i] or C[i, b] < lo[i]:
                B[i], S[i] = b, 1 if C[i, b] > hi[i] else -1; break
    return B, S


fixed["15-min range breakout, stop 0.3 ADR"] = pnl(*breakout(3), st)
print("\n2. rules fixed on other tickers, unchanged: $ / trades first half | second half | all"); [print(line(k, v)) for k, v in fixed.items()]

# ------------------------------------------------------------------ 3 search
E = {"drive@09:35": (0, s1), "gapgo@09:35": (0, np.where(np.abs(gap) > .16, sg(gap), 0)), "gapfade@09:35": (0, np.where(np.abs(gap) > .16, -sg(gap), 0)),
     "gapfade>.5@09:35": (0, np.where(np.abs(gap) > .5, -sg(gap), 0)), "prevday-go@09:35": (0, sg(prevo2c)), "prevday-fade@09:35": (0, -sg(prevo2c)),
     "prevbig-fade@09:35": (0, np.where(np.abs(prevo2c) > .5, -sg(prevo2c), 0)), "prevextreme-fade@09:35": (0, np.where(prevpos < .2, 1, np.where(prevpos > .8, -1, 0))),
     "agree@09:45": (2, A), "disagree-fade@09:45": (2, np.where(s3b == -q3, -s3b, 0)), "gapfollow@10:00": (5, np.where((np.abs(gap) > .16) & (s6 == sg(gap)), s6, 0)),
     "gapreject@10:00": (5, np.where((np.abs(gap) > .16) & (s6 == -sg(gap)), s6, 0)), "orb15": breakout(3), "orb30": breakout(6), "orb60": breakout(12)}
for lab, b in TB.items():
    sm, qm = sg(C[:, b] - o0), sg(QC[:, b] - QO)
    p = (C[:, b] - L[:, :b + 1].min(1)) / (H[:, :b + 1].max(1) - L[:, :b + 1].min(1)); ps = np.where(p > .8, 1, np.where(p < .2, -1, 0)); v = sg(C[:, b] - vw[:, b])
    big = np.abs(C[:, b] - o0) > .4 * adr
    for nm, s in dict(mom=sm, fade=-sm, bigmom=sm * big, bigfade=-sm * big, pos=ps, posfade=-ps, qqq=qm, agree=np.where(sm == qm, sm, 0), catchup=np.where(sm == -qm, qm, 0), vwap=np.where(v == sm, v, 0)).items():
        E[f"{nm}@{lab}"] = (np.full(n, b), s)
pool = {}
for nm, (B, S) in E.items():
    S = np.nan_to_num(np.asarray(S, float))
    for sd, s in (("both", S), ("long", np.where(S > 0, 1, 0)), ("short", np.where(S < 0, -1, 0))):
        if (s != 0).sum() >= 15:
            for ex, w in (("close", None), ("stop.3", st)):
                pool[f"{nm} {sd} /{ex}"] = pnl(B, s, w)
P = pd.DataFrame(pool); G = P.values; N = (~np.isnan(G)).sum(0); net = np.nan_to_num(G - FEE)
a, b, tot = net[first].sum(0), net[~first].sum(0), net.sum(0)
tval = np.nanmean(G - FEE, 0) / (np.nanstd(G, 0, ddof=1) / np.sqrt(N))
rng = np.random.default_rng(1); G0 = np.nan_to_num(G); fees = FEE * N; ff = FEE * (~np.isnan(G[first])).sum(0); fs = fees - ff
mx, mt, bp = [], [], []
for _ in range(4000):
    z = rng.choice([-1, 1], n)[:, None] * G0; za, zb = z[first].sum(0) - ff, z[~first].sum(0) - fs; zt = za + zb
    sd = np.sqrt((G0 ** 2).sum(0) / N - (zt / N + FEE) ** 2)
    mx.append(zt.max()); mt.append((zt / N / (sd / np.sqrt(N))).max()); bp.append(((za > 0) & (zb > 0)).sum())
print(f"\n3. search: {P.shape[1]} rules.  Top 12 on the first half, then the second half")
for j in np.argsort(-a)[:12]:
    print(line(P.columns[j], G[:, j]))
print(f"   rank correlation first half -> second half {rk(a, b):+.2f}; top 12: first {a[np.argsort(-a)[:12]].mean():+.0f} a rule, second {b[np.argsort(-a)[:12]].mean():+.0f}; all rules second {b.mean():+.0f}")
print(f"   positive in both halves {((a > 0) & (b > 0)).sum()}; with random signs {np.mean(bp):.0f} on average, 95th pct {np.percentile(bp, 95):.0f}")
print(f"   best total {tot.max():+.0f} (chance of a best this good by luck {np.mean(np.array(mx) >= tot.max()):.0%}); best t {tval.max():.1f} (luck {np.mean(np.array(mt) >= tval.max()):.0%})")
print("   top 15 with both halves positive (hindsight), by t")
ok = [j for j in np.argsort(-tval) if a[j] > 0 and b[j] > 0][:15]
for j in ok:
    print(line(P.columns[j], G[:, j]))

# ------------------------------------------------------------------ 4 daily
Z = D.iloc[5:].copy(); Z["r1"] = (Z.c / Z.pc - 1) * 100; hp = (Z.c - Z.l) / (Z.h - Z.l); mv = (Z.c - Z.pc) / Z.adr
ma = D.c.rolling(20, min_periods=10).mean().reindex(Z.index); dn = Z.c < Z.pc; up = Z.c > Z.pc
hi10, lo10 = D.c.rolling(10).max().reindex(Z.index), D.c.rolling(10).min().reindex(Z.index)
cond = {"every day": mv.notna(), "up day": up, "down day": dn, "up > 0.7 ADR": mv > .7, "down > 0.7 ADR": mv < -.7, "close in top 20% of range": hp > .8, "close in bottom 20%": hp < .2,
        "2 down days in a row": dn & dn.shift(1, fill_value=False), "3 down days in a row": dn & dn.shift(1, fill_value=False) & dn.shift(2, fill_value=False),
        "2 up days in a row": up & up.shift(1, fill_value=False), "above MA20": Z.c > ma, "below MA20": Z.c < ma, "10-day high close": Z.c >= hi10, "10-day low close": Z.c <= lo10}
fo, fc = D.o.shift(-1).reindex(Z.index), {k: D.c.shift(-k).reindex(Z.index) for k in (1, 3, 5)}
print("\n4. buy the close after ... : $ a trade net / trades / win% [first half $, second half $]; short = the mirror minus twice the cost")
cut = pd.Series([d < half for d in Z.index], index=Z.index)
for nm, w in cond.items():
    cells = []
    for lab, px in (("next open", fo), ("next close", fc[1]), ("3 closes", fc[3]), ("5 closes", fc[5])):
        r = ((px / Z.c - 1) * 1e4 - FEE)[w].dropna().astype(float); c1 = cut[r.index]
        cells.append(f"{lab} {r.mean():+5.0f}/{len(r):<3d}{np.mean(r > 0):4.0%} [{r[c1].mean():+5.0f},{r[~c1].mean():+5.0f}]")
    print(f"  {nm:26s} " + "  ".join(cells))
P.assign(day=days).to_pickle(f"ipo_patterns_{T}.pkl")
