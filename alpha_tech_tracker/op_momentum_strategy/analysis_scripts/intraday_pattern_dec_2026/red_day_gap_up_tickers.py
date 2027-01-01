"""SPCX's default rule on many tickers, unchanged: yesterday's candle red, today opens above yesterday's close -> buy the 09:35
close, sell at 12:00.  $10k a trade, net of 15 bps, sessions with a prior close under $10 skipped, half-days cut at their close.
usage: red_day_gap_up_tickers.py run OUT.pkl TICKER ...      (trades per ticker, from 2024-11-01 or the ticker's first bar)
       red_day_gap_up_tickers.py report IN.pkl [IN.pkl ...]  (per ticker, per year, pooled with errors clustered by day)"""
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


def trades(t):
    x = fetch_bars([t], date(2024, 11, 1), date(2026, 12, 24), source="alpaca", feed=DataFeed.SIP)[t]
    x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))].copy()
    days = x.index.date; x["raw"] = x.Close
    for d_, r in sp.SPLITS.get(t, []):
        x.loc[days < date.fromisoformat(d_), ["Open", "High", "Low", "Close"]] /= r
    out, prev, rng, jump = [], None, [], []
    for d, y in x.groupby(days):
        if d < LISTED.get(t, date(2000, 1, 1)):
            continue
        y = y[y.index.time < session_close(d)]
        if not len(y):
            continue
        o, c = y.Open.iloc[0], y.Close.values
        if prev:
            if abs(o / prev[1] - 1) > .35:
                jump.append(str(d))
            if len(rng) >= 6 and len(y) == 78 and prev[2] >= 10 and abs(o / prev[1] - 1) <= .6:
                out.append(dict(t=t, day=d, red=prev[1] < prev[0], up=o > prev[1], pnl=(c[29] / c[0] - 1) * 1e4 - COST, adr=np.mean(rng[-20:]) / prev[1] * 100))
        prev = (o, c[-1], y.raw.iloc[-1]); rng.append(y.High.max() - y.Low.min())
    print(f"{t}: {len(out)} sessions" + (f"  gaps over 35%: {jump}" if jump else ""), flush=True); return out


if sys.argv[1] == "run":
    R = []
    for t in sys.argv[3:]:
        try:
            R += trades(t)
        except Exception as e:
            print(t, "failed:", repr(e)[:150], flush=True)
    pd.DataFrame(R).to_pickle(sys.argv[2]); sys.exit()

F = pd.concat([pd.read_pickle(f) for f in sys.argv[2:]]).drop_duplicates(["t", "day"]); F["y"] = [d.year for d in F.day]; R = F[F.red & F.up]
tv = lambda v: v.mean() / v.std(ddof=1) * len(v) ** .5
rows = []
for t, r in R.groupby("t"):
    a = F[F.t == t]; p = r.sort_values("day").pnl.values; cu = np.r_[0, np.cumsum(p)]
    rows.append(dict(t=t, adr=a.adr.mean(), n=len(p), usd=p.sum(), per=p.mean(), win=np.mean(p > 0) * 100, tstat=tv(p), dd=(cu - np.maximum.accumulate(cu)).min(), y25=r[r.y <= 2025].pnl.sum(),
                     n25=(r.y <= 2025).sum(), y26=r[r.y == 2026].pnl.sum(), n26=(r.y == 2026).sum(), h2=r[r.day >= date(2026, 6, 23)].pnl.mean(), every=a.pnl.mean(), edge=p.mean() - a.pnl.mean()))
Z = pd.DataFrame(rows).sort_values("per", ascending=False); pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200)
print(Z.round(dict(adr=1, usd=0, per=0, win=0, tstat=1, dd=0, y25=0, y26=0, h2=0, every=0, edge=0)).to_string(index=False))
O, OA = R[R.t != "SPCX"], F[F.t != "SPCX"]; Zo = Z[Z.t != "SPCX"]


def pool(nm, d):
    by = d.groupby("day").pnl.agg(["sum", "size"]); m = d.pnl.mean(); se = np.sqrt(((by["sum"] - m * by["size"]) ** 2).sum()) / len(d)
    print(f"  {nm:42s} {d.pnl.sum():+8.0f}/{len(d):<6d}{m:+5.0f}/tr win {np.mean(d.pnl > 0):.0%} t {m / se:+.1f}")


print(f"\n{len(Zo)} other tickers: {np.sum(Zo.usd > 0)} positive, {np.sum((Zo.y25 > 0) & (Zo.y26 > 0))} positive in both periods, {np.sum(Zo.tstat > 2)} with t > 2 (luck expects {len(Zo) * .025:.0f}); "
      f"rank correlation 2024-25 -> 2026 of $ a trade {(Zo.y25 / Zo.n25).rank().corr((Zo.y26 / Zo.n26).rank()):+.2f}")
pool("red day + gap up", O); pool("every day", OA); pool("red day + gap down", OA[OA.red & ~OA.up]); pool("green day + gap up", OA[~OA.red & OA.up])
for y in (2025, 2026):
    pool(f"red day + gap up, {y}", O[O.y == y])
pool("since SPCX's test began (Jun 23 2026)", O[O.day >= date(2026, 6, 23)]); s = set(R[R.t == "SPCX"].day); pool("only on SPCX's own signal days", O[O.day.isin(s)]); pool("all stocks 09:35 -> 12:00 on those days", OA[OA.day.isin(s)])
for lo, hi in ((0, 4), (4, 6), (6, 8), (8, 99)):
    pool(f"daily range {lo}-{hi}%", O[(O.adr >= lo) & (O.adr < hi)])
