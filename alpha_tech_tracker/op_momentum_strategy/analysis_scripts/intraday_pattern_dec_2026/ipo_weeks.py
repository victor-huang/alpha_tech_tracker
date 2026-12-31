"""Patterns of a stock listed only weeks ago: pick rules on the most recent sessions, test them on the earlier ones.
SIP 5-min bars after the listing, regular session, half-days cut at their close (they count as yesterday, but are not traded).
ADR = mean high - low of up to 20 prior sessions (at least 3).  $10k a trade, not compounded, net of COST bps round trip.
  1 profile   every session, where the move happens, does the move so far carry on
  2 fixed     rules fixed earlier on other tickers, unchanged, by week
  3 search    yesterday's candle / gap x entry x side x exit: picked on the sessions from SPLIT, tested on the earlier ones, and the reverse
  luck check  every session gets a random sign for all rules together (the move of the day kept, its direction made random)
usage: ipo_weeks.py TICKER LISTING_DATE SPLIT [--end YYYY-MM-DD] [--cost 15] [--min 5]"""
import sys
from datetime import date, time, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

a_ = sys.argv[1:]
opt = lambda k, d: a_[a_.index(k) + 1] if k in a_ else d
T, IPO, SPLIT = a_[0].upper(), date.fromisoformat(a_[1]), date.fromisoformat(a_[2])
END, COST, MIN = date.fromisoformat(opt("--end", "2026-12-24")), float(opt("--cost", 15)), int(opt("--min", 5))
bars = fetch_bars([T, "QQQ"], IPO - timedelta(days=7), END, source="alpaca", feed=DataFeed.SIP)


def ses(t):
    x = bars[t]; x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
    return {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if d >= IPO}


g, q = ses(T), ses("QQQ"); days = sorted(g); S = pd.Series; sg = np.sign
D = pd.DataFrame([dict(day=d, bars=len(g[d]), o=g[d].Open.iloc[0], h=g[d].High.max(), l=g[d].Low.min(), c=g[d].Close.iloc[-1], qqq=(q[d].Close.iloc[-1] / q[d].Open.iloc[0] - 1) * 100) for d in days])
D["adr"] = (D.h - D.l).rolling(20, min_periods=3).mean()                 # through that day; rules use the row before
D["gap%"] = (D.o / D.c.shift(1) - 1) * 100; D["session%"] = (D.c / D.o - 1) * 100; D["range%"] = (D.h - D.l) / D.o * 100
D["first30%"] = [(g[d].Close.iloc[5] / g[d].Open.iloc[0] - 1) * 100 for d in days]; D["after10%"] = [(g[d].Close.iloc[-1] / g[d].Close.iloc[5] - 1) * 100 for d in days]
D["high_at"] = [g[d].High.idxmax().strftime("%H:%M") for d in days]; D["low_at"] = [g[d].Low.idxmin().strftime("%H:%M") for d in days]
trade = [i for i in range(3, len(D)) if D.bars[i] == 78 and len(q[days[i]]) == 78]; late = np.array([days[i] >= SPLIT for i in trade]); n = len(trade)
print(f"{T}: {len(D)} sessions {days[0]}..{days[-1]}, {n} tradable: {(~late).sum()} before {SPLIT}, {late.sum()} from it; cost {COST:.0f} bps")
print("\n1. sessions"); print(D.drop(columns=["bars", "adr"]).round(1).to_string(index=False))
print(f"   first open -> last close {(D.c.iloc[-1] / D.o[0] - 1) * 100:+.1f}%; summed: overnight {D['gap%'].sum():+.1f}, sessions {D['session%'].sum():+.1f} (first 30 min {D['first30%'].sum():+.1f}, after 10:00 {D['after10%'].sum():+.1f})")
C = np.array([g[days[i]].Close.values for i in trade]); Q = np.array([q[days[i]].Close.values / q[days[i]].Open.iloc[0] - 1 for i in trade])
Y = D.iloc[[i - 1 for i in trade]].reset_index(drop=True); o0 = D.o.values[trade]; adr = Y.adr.values; gap = (o0 - Y.c.values) / adr; body = ((Y.c - Y.o) / Y.adr).values; pos = ((Y.c - Y.l) / (Y.h - Y.l)).values
rk = lambda a, b: S(a).rank().corr(S(b).rank())
print("   rank correlation with the rest of the day (earlier | recent): " + "; ".join(f"{t} {rk((C[:, b] / o0 - 1)[~late], (C[:, 77] / C[:, b] - 1)[~late]):+.2f} | {rk((C[:, b] / o0 - 1)[late], (C[:, 77] / C[:, b] - 1)[late]):+.2f}" for t, b in (("09:35", 0), ("10:00", 5), ("10:30", 11), ("12:00", 29), ("14:00", 53))))
wk = [days[i] - timedelta(days=days[i].weekday()) for i in trade]; uw = sorted(set(wk))
ret = lambda b, x, s: np.where(s == 0, np.nan, s * (C[:, x] / C[:, b] - 1) * 1e4)
m = lambda b: sg(C[:, b] - o0)
ag = np.where(m(2) == sg(Q[:, 2]), m(2), 0)
fixed = {"buy 09:35, close": ret(0, 77, np.ones(n)), "SPCX default: red day + gap up, 09:35-12:00": ret(0, 29, ((body < 0) & (gap > 0)) * 1), "SPCX small candle: fade QQQ at 10:00": ret(5, 77, np.where(abs(body) < .25, -sg(Q[:, 5]), 0)),
         "drive 09:35 (first bar's way), close": ret(0, 77, m(0)), "10:00 gap follow, close": ret(5, 77, np.where((abs(gap) > .16) & (m(5) == sg(gap)), m(5), 0)),
         "APP: 09:45 stock + QQQ up, buy, close": ret(2, 77, (ag > 0) * 1), "APP: 10:00 QQQ's way, close": ret(5, 77, sg(Q[:, 5])), "MRNA: gap up, buy 09:35, close": ret(0, 77, (gap > 0) * 1),
         "gap down, buy 09:35, close": ret(0, 77, (gap < 0) * 1), "15-min move's way at 09:45, close": ret(2, 77, m(2))}
cell = lambda y: f"{np.nansum(y - COST):+6.0f}/{(~np.isnan(y)).sum():<2d}"
print("\n2. rules fixed on other tickers: $ / trades by week from " + "  ".join(f"{w:%m-%d}" for w in uw) + "  | earlier | recent | all")
for k, y in fixed.items():
    print(f"  {k:46s}" + " ".join(cell(y[[w == u for w in wk]]) for u in uw) + " | " + " | ".join(cell(z) for z in (y[~late], y[late], y)))

ma = D.c.rolling(8, min_periods=3).mean().values[[i - 1 for i in trade]]
ctx = {"any day": np.ones(n, bool), "yesterday green": body > 0, "yesterday red": body < 0, "yesterday big body": abs(body) > .5, "yesterday small body": abs(body) < .25, "yesterday strong close": pos > .7,
       "yesterday weak close": pos < .3, "gap up": gap > 0, "gap down": gap < 0, "big gap": abs(gap) > .25, "small gap": abs(gap) <= .25, "above MA8": Y.c.values > ma, "below MA8": Y.c.values < ma}
TB = {"09:35": 0, "09:45": 2, "10:00": 5, "10:30": 11, "11:00": 17, "12:00": 29, "13:00": 41, "14:00": 53, "15:00": 65}
R = {}
for et, b in TB.items():
    ent = {"buy": np.ones(n), "short": -np.ones(n), "go with the move": m(b), "fade the move": -m(b), "QQQ's way": sg(Q[:, b]), "against QQQ": -sg(Q[:, b])}
    if b == 0:
        ent.update({"gap's way": sg(gap), "fade the gap": -sg(gap), "yesterday's way": sg(body), "against yesterday": -sg(body)})
    for xt, x in (("10:30", 11), ("12:00", 29), ("14:00", 53), ("close", 77)):
        if x - b < 5:
            continue
        for en, s in ent.items():
            for cn, ok in ctx.items():
                for sd, w in ((("", s),) if en in ("buy", "short") else (("", s), (", longs", np.where(s > 0, 1, 0)), (", shorts", np.where(s < 0, -1, 0)))):
                    R[f"{en}{sd} {et}-{xt} | {cn}"] = ret(b, x, np.where(ok, w, 0))
names = list(R); G = np.array([R[k] for k in names]).T; has = ~np.isnan(G); G0 = np.nan_to_num(G)
NL, NE = has[late].sum(0), has[~late].sum(0); keep = (NL >= MIN) & (NE >= MIN); names = [k for k, z in zip(names, keep) if z]; G, G0, has, NL, NE = G[:, keep], G0[:, keep], has[:, keep], NL[keep], NE[keep]


def tv(z, mask, N):
    x = G0[mask] * z[mask][:, None]; mu = x.sum(0) / N; return (mu - COST) / np.sqrt(np.maximum((x ** 2).sum(0) / N - mu ** 2, 400) / (N - 1))


one = np.ones(n); L, E = G0[late].sum(0) - COST * NL, G0[~late].sum(0) - COST * NE; tl, te, ta = tv(one, late, NL), tv(one, ~late, NE), tv(one, one > 0, NL + NE)
show = lambda j: print(f"  {names[j]:62s} {L[j]:+6.0f}/{NL[j]:<2d} {np.mean(G[late, j][has[late, j]] > COST):4.0%} | {E[j]:+6.0f}/{NE[j]:<2d} {np.mean(G[~late, j][has[~late, j]] > COST):4.0%} | {L[j] + E[j]:+6.0f}/{NL[j] + NE[j]:<2d} t {ta[j]:+.1f}")


def distinct(order, k):
    out = []
    for j in order:
        if all(np.corrcoef(G0[:, j], G0[:, i])[0, 1] < .8 for i in out):
            out.append(j)
        if len(out) == k:
            break
    return out


print(f"\n3. {len(names)} rules with {MIN}+ trades on each side.  $ / trades, won: RECENT | EARLIER | all")
for lab, key, back in (("picked on the RECENT sessions by $", L, E), ("picked on the EARLIER sessions by $", E, L)):
    top = distinct(np.argsort(-key), 15); print(f" best 15 different rules {lab}"); [show(j) for j in top]
    print(f"   picked side {key[top].mean():+.0f} a rule -> other side {back[top].mean():+.0f}, {(back[top] > 0).sum()} of 15 positive; all rules there {back.mean():+.0f}")
print(f" rank correlation of all rules, recent -> earlier {rk(L, E):+.2f}")
mn = np.minimum(tl, te); print(" best 15 by the weaker side's t (hindsight: uses both sides)"); [show(j) for j in distinct(np.argsort(-mn), 15)]
r_ = np.random.default_rng(5); bl, bm, bt, be = [], [], [], []
for _ in range(3000):
    z = r_.choice([-1.0, 1.0], n); a, b = (z[late] @ G0[late]) - COST * NL, (z[~late] @ G0[~late]) - COST * NE
    bl.append(a.max()); bm.append(np.minimum(tv(z, late, NL), tv(z, ~late, NE)).max()); bt.append((a + b).max()); be.append(((a > 0) & (b > 0)).mean())
print(f" luck: best recent total {L.max():+.0f} matched {np.mean(np.array(bl) >= L.max()):.0%} of the time; best total {(L + E).max():+.0f} {np.mean(np.array(bt) >= (L + E).max()):.0%}; best weaker-side t {mn.max():.1f} {np.mean(np.array(bm) >= mn.max()):.0%}; "
      f"positive on both sides {((L > 0) & (E > 0)).mean():.0%} of rules, by luck {np.mean(be):.0%}")
pd.DataFrame(G, index=[days[i] for i in trade], columns=names).to_pickle(f"ipo_weeks_{T}.pkl")
