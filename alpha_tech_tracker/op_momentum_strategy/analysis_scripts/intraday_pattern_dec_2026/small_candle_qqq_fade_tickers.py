"""The small-candle QQQ fade on many tickers, unchanged: yesterday's |close - open| < 0.25 ADR -> at 10:00 trade against QQQ's
move since its open, hold to the close.  $10k a trade, net of 15 bps, prior close >= $10, half-days cut at their close.
usage: small_candle_qqq_fade_tickers.py run OUT.pkl TICKER ... | report IN.pkl [IN.pkl ...]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close
import sndk_patterns as sp

COST, LISTED = 15.0, {"SPCX": date(2026, 6, 12)}


def load(t):
    x = fetch_bars([t], date(2024, 11, 1), date(2026, 12, 24), source="alpaca", feed=DataFeed.SIP)[t]
    x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))].copy(); days = x.index.date; x["raw"] = x.Close
    for d_, r in sp.SPLITS.get(t, []):
        x.loc[days < date.fromisoformat(d_), ["Open", "High", "Low", "Close"]] /= r
    return {d: y[y.index.time < session_close(d)] for d, y in x.groupby(days) if d >= LISTED.get(t, date(2000, 1, 1))}


if sys.argv[1] == "run":
    q = {d: (y.Close.iloc[5] / y.Open.iloc[0] - 1) * 1e4 for d, y in load("QQQ").items() if len(y) == 78}; R = []
    for t in sys.argv[3:]:
        prev, rng = None, []
        for d, y in load(t).items():
            if not len(y):
                continue
            o, c = y.Open.iloc[0], y.Close.values
            if prev and len(rng) >= 6 and len(y) == 78 and d in q and prev[2] >= 10:
                a = np.mean(rng[-20:]); R.append(dict(t=t, day=d, body=abs(prev[1] - prev[0]) / a, q=q[d], move=(c[-1] / c[5] - 1) * 1e4, adr=a / prev[1] * 100))
            prev = (o, c[-1], y.raw.iloc[-1]); rng.append(y.High.max() - y.Low.min())
    pd.DataFrame(R).to_pickle(sys.argv[2]); sys.exit()

F = pd.concat([pd.read_pickle(f) for f in sys.argv[2:]]).drop_duplicates(["t", "day"]); F = F[F.q != 0].copy(); F["y"] = [d.year for d in F.day]
F["pnl"] = -np.sign(F.q) * F.move - COST; F["go"] = np.sign(F.q) * F.move - COST; R = F[F.body < .25]; rows = []
for t, r in R.groupby("t"):
    p = r.sort_values("day").pnl; b = r[r.q.abs() > 20].pnl
    rows.append(dict(t=t, adr=r.adr.mean(), n=len(p), usd=p.sum(), per=p.mean(), win=np.mean(p > 0) * 100, tstat=p.mean() / p.std() * len(p) ** .5, y25=r[r.y <= 2025].pnl.sum(), y26=r[r.y == 2026].pnl.sum(),
                     since_jun23=r[r.day >= date(2026, 6, 23)].pnl.mean(), other_days=F[(F.t == t) & (F.body >= .25)].pnl.mean(), n_big=len(b), big=b.mean()))
Z = pd.DataFrame(rows).sort_values("per", ascending=False); pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200)
print(Z.round(dict(adr=1, usd=0, per=0, win=0, tstat=1, y25=0, y26=0, since_jun23=0, other_days=0, big=0)).to_string(index=False)); Zo, O, OA = Z[Z.t != "SPCX"], R[R.t != "SPCX"], F[F.t != "SPCX"]


def pool(nm, d, k="pnl"):
    by = d.groupby("day")[k].agg(["sum", "size"]); m = d[k].mean(); se = np.sqrt(((by["sum"] - m * by["size"]) ** 2).sum()) / len(d)
    print(f"  {nm:44s} {d[k].sum():+8.0f}/{len(d):<6d}{m:+5.0f}/tr win {np.mean(d[k] > 0):.0%} t {m / se:+.1f}")


print(f"\n{len(Zo)} others: {np.sum(Zo.usd > 0)} positive, {np.sum((Zo.y25 > 0) & (Zo.y26 > 0))} positive in both periods, {np.sum(Zo.tstat > 2)} with t > 2; QQQ > 0.2% version: {np.sum(Zo.big > 0)} positive")
pool("the rule", O); pool("the opposite: QQQ's way", O, "go"); pool("all days, fade QQQ", OA); pool("QQQ moved > 0.2%", O[O.q.abs() > 20]); pool("QQQ up -> short", O[O.q > 0]); pool("QQQ down -> buy", O[O.q < 0])
for y in (2025, 2026):
    pool(f"the rule, {y}", O[O.y == y])
pool("since Jun 23 2026", O[O.day >= date(2026, 6, 23)]); s = set(R[R.t == "SPCX"].day); pool("all others on SPCX's signal days", OA[OA.day.isin(s)])
for lo, hi in ((0, 4), (4, 6), (6, 8), (8, 99)):
    pool(f"daily range {lo}-{hi}%", O[(O.adr >= lo) & (O.adr < hi)])
