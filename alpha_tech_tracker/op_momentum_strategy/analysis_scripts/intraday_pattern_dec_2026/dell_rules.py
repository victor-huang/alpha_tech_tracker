"""The rules that did best on DELL (best_rules_by_cost.py), stress tested: by year, on 2019-01 .. 2019-09 (not used to find them), share of the
open-to-close gain, random days, nearby settings, other tickers.  $10k a trade.  DELL was relisted on 2018-12-28.  Run from the repo root.
usage: dell_rules.py [--ticker DELL] [--cost 7] [--others T ...]"""
import argparse
import os
import sys
from datetime import date, datetime

os.environ["LAB_START"] = "2019-01-01"
B = "alpha_tech_tracker/op_momentum_strategy/analysis_scripts/"
sys.path[:0] = [B + "ten_ticker_intraday_dec_2026", B]
import numpy as np
import pandas as pd
import hgtp_replay as h

ap = argparse.ArgumentParser(); ap.add_argument("--ticker", default="DELL"); ap.add_argument("--cost", type=float, default=7); ap.add_argument("--others", nargs="*", default=[]); a = ap.parse_args()
lab = h._lab(date(2026, 12, 24))
SPUN_OFF = {"DELL": ["2021-11-01"]}  # VMware left: the open is no gap


def table(sessions):
    days = sorted(sessions); x = {d: sessions[d] for d in days}
    f = pd.DataFrame({d: dict(o=z.Open.values[0], h=z.High.max(), l=z.Low.min(), c=z.Close.values[-1], n=len(z)) for d, z in x.items()}).T
    f["po"], f["ph"], f["pl"], f["pc"] = f.o.shift(), f.h.shift(), f.l.shift(), f.c.shift(); f["adr"] = (f.h - f.l).rolling(20, min_periods=10).mean().shift()
    f = f[(f.n == 78) & f.adr.notna()]; return f, np.array([x[d].Close.values for d in f.index])


def early(t):
    """2019-01 .. 2019-09 from Alpaca, in the lab's shape; full sessions keep 78 bars (a missing one repeats the last close)."""
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    x = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"]).get_stock_bars(StockBarsRequest(
        symbol_or_symbols=t, start=datetime(2018, 12, 28), end=datetime(2019, 10, 1), feed=DataFeed.SIP, adjustment=Adjustment.SPLIT, timeframe=TimeFrame(5, TimeFrameUnit.Minute))).df.droplevel(0)
    x.index = x.index.tz_convert("America/New_York"); x = x.between_time("09:30", "15:59").rename(columns=dict(open="Open", high="High", low="Low", close="Close")); out = {}
    for d, z in x.groupby(x.index.date):
        if len(z) >= 70 and z.index[-1].hour == 15:
            z = z.set_index(z.index.tz_localize(None)).reindex(pd.date_range(f"{d} 09:30", periods=78, freq="5min")); z["Close"] = z.Close.ffill(); z["Open"] = z.Open.fillna(z.Close); out[pd.Timestamp(d)] = z
    return out


def rules(f, C):
    day = C[:, 77]; p = lambda b, x, s=1: s * (C[:, x] / C[:, b] - 1) * 1e4 - a.cost
    pos = (f.pc - f.pl) / (f.ph - f.pl); red, weak, strong, gap = f.pc < f.po, pos < .3, pos > .7, (f.o - f.pc) / f.adr; up = lambda b: C[:, b] > f.o.values; dn = lambda b: C[:, b] < f.o.values
    R = {"buy every day 09:35-close": (p(0, 77), np.ones(len(f), bool)),
         "QQQ-free drive: first bar's way 09:35-close": (np.where(up(0), p(0, 77), p(0, 77, -1)), C[:, 0] != f.o.values),
         "big gap + first bar up, buy 09:35-14:00": (p(0, 53), (abs(gap) > .25) & up(0)),
         "weak close yesterday, buy 09:35-close": (p(0, 77), weak),
         "weak close + first bar up, buy 09:35-close": (p(0, 77), weak & up(0)),
         "red day + down at 09:45, buy to the close": (p(2, 77), red & dn(2)),
         "strong close + down at 10:00, short to the close": (p(5, 77, -1), strong & dn(5))}
    for t, b in (("09:35", 0), ("09:40", 1), ("10:00", 5), ("10:15", 8), ("10:30", 11)): R[f"  near: red day + down at {t}, buy to the close"] = (p(b, 77), red & dn(b))
    R["  near: red day + down at 09:45, buy to 14:00"] = (p(2, 53), red & dn(2)); R["  near: weak close + down at 09:45, buy to the close"] = (p(2, 77), weak & dn(2)); R["  near: any day down at 09:45, buy to the close"] = (p(2, 77), dn(2)); R["  near: red day + up at 09:45, buy to the close"] = (p(2, 77), red & up(2))
    R["  near: red day over 0.25 ADR + down at 09:45, buy"] = (p(2, 77), ((f.po - f.pc) / f.adr > .25) & dn(2))
    for t, b in (("09:45", 2), ("10:15", 8), ("10:30", 11)): R[f"  near: strong close + down at {t}, short to the close"] = (p(b, 77, -1), strong & dn(b))
    R["  near: green day + down at 10:00, short to the close"] = (p(5, 77, -1), (f.pc > f.po) & dn(5)); del day
    return {n: pd.Series(np.where(np.asarray(m), x, np.nan), f.index) for n, (x, m) in R.items()}


f, C = table(lab.load(a.ticker, full_only=False)); keep = ~f.index.isin(pd.to_datetime(SPUN_OFF.get(a.ticker, []))); f, C = f[keep], C[keep]; R = rules(f, C)
e, EC = table(early(a.ticker)); ok = e.index < f.index[0]; e, EC = e[ok], EC[ok]; RE = rules(e, EC)
per = {"2019 early": None, "2020-25": (f.index >= "2020") & (f.index < "2026"), "2026": f.index >= "2026", "H2 26": f.index >= "2026-07", "since Sep 25": f.index >= "2026-09-25"}
get = lambda n, k: (RE[n] if k == "2019 early" else R[n][per[k]]).dropna()
oc = ((f.c / f.o - 1) * 1e4)["2026"].sum(); rng = np.random.default_rng(8)
print(f"{a.ticker}, cost {a.cost:.0f} bps; {len(e)} sessions {e.index[0].date()}..{e.index[-1].date()} not used before, {len(f)} from {f.index[0].date()}; 2026 open -> close {oc:+,.0f} before costs")
for n in R:
    print(f"{n:55s}" + " | ".join(f"{k} {get(n, k).sum():+7,.0f}/{len(get(n, k)):<4d}{get(n, k).mean():+4.0f} {(get(n, k) > 0).mean():.0%} t{get(n, k).mean() / get(n, k).std() * len(get(n, k)) ** .5:+.1f}" for k in per))
    if not n.startswith(" "):
        r = R[n].dropna(); y = r["2020":].groupby(r["2020":].index.year).sum().round(0).astype(int); z = r["2026"]; m = z.resample("M").sum(); q = z.cumsum()
        print(f"      by year {y.to_dict()}; 2026 months up {(m > 0).sum()}/12, without the 5 best {z.sort_values()[:-5].sum():+,.0f}, drawdown {(q - q.cummax().clip(lower=0)).min():+,.0f} (since 2020 {(r['2020':].cumsum() - r['2020':].cumsum().cummax()).min():+,.0f}); {z.sum() / oc:.0%} of the 2026 open -> close gain on {len(z) / (f.index >= '2026').sum():.0%} of days")
two = R["red day + down at 09:45, buy to the close"].fillna(0) + R["strong close + down at 10:00, short to the close"].fillna(0); hit = R["red day + down at 09:45, buy to the close"].notna() & R["strong close + down at 10:00, short to the close"].notna()
print(f"\nthe red-day buy and the strong-close short together: by year {two['2020':].groupby(two['2020':].index.year).sum().round(0).astype(int).to_dict()}; both on the same day {hit.sum()}")
for n, b in (("red day + down at 09:45, buy to the close", 2), ("strong close + down at 10:00, short to the close", 5), ("weak close + first bar up, buy 09:35-close", 0)):
    s = -1 if "short" in n else 1; pool = pd.Series(s * (C[:, 77] / C[:, b] - 1) * 1e4 - a.cost, f.index); print("random days as good:", n, {k: f"{np.mean([rng.choice(pool[per[k]].values, len(get(n, k)), replace=False).sum() >= get(n, k).sum() for _ in range(3000)]):.0%}" for k in ("2020-25", "2026")})
if a.others:
    show = [n for n in R if not n.startswith(" ")][2:]; A = {n: [] for n in show}
    for t in a.others:
        r = rules(*table(lab.load(t, full_only=False)))
        for n in show: A[n].append([r[n]["2020":"2025"].mean(), r[n]["2026"].mean()])
    print(f"\n{len(a.others)} other tickers, $ a trade 2020-25 / 2026, positive"); [print(f"  {n:52s} {np.nanmean(A[n], 0).round(1)} {(np.array(A[n]) > 0).sum(0)}") for n in show]
    n = "red day + down at 09:45, buy to the close"; print("  red-day buy:", {t: tuple(np.round(v).astype(int)) for t, v in zip(a.others, A[n])})
