"""The project's M1 opening-range rule (09:30 / 3 bars) on one ticker as stock trades, approximated (no QQQ regime filter).
Long at the 09:45 close if close > OR mid, > MA20, > MA200 (5-min); short if close <= OR low + 20% range and < MA20.
Exit: close-basis stop at entry -/+ 0.15 x OR range, MA20 trail on 5-min closes, else 15:55 close. Plus plain variants.
usage: or_m1_check.py [TICKER]"""
import sys
from datetime import date, time
import numpy as np, pandas as pd
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp
T = sys.argv[1] if len(sys.argv) > 1 else "APP"
parts = [fetch_bars([T], a, b, source="alpaca", feed=DataFeed.SIP)[T] for a, b in
         [(date(2019, 11, 1), date(2024, 12, 31)), (date(2024, 11, 1), date(2026, 12, 17))]]
df = pd.concat(parts); df = df[~df.index.duplicated(keep="last")].sort_index()
df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
for d_, r in sp.SPLITS.get(T, []):
    pre = df.index.date < date.fromisoformat(d_); df.loc[pre, ["Open", "High", "Low", "Close"]] /= r
df["ma20"] = df.Close.rolling(20).mean(); df["ma200"] = df.Close.rolling(200).mean()
COST = 0.10
rows = []
for d, g in df.groupby(df.index.date):
    if len(g) != 78 or d < date(2021, 1, 1): continue
    o, h, l, c = g.Open.values, g.High.values, g.Low.values, g.Close.values
    m20, m200 = g.ma20.values, g.ma200.values
    hi, lo = h[:3].max(), l[:3].min(); rg = hi - lo; mid = (hi + lo) / 2; e = c[2]
    if rg <= 0: continue
    def run(side, stop_mult=0.15, trail=True):
        stop = e - side * stop_mult * rg
        for b in range(3, 77):
            if side * (c[b] - stop) < 0 or (trail and side * (c[b] - m20[b]) < 0):
                return side * (c[b] / e - 1) * 100 - COST
        return side * (c[76] / e - 1) * 100 - COST
    def hold(side): return side * (c[77] / e - 1) * 100 - COST
    m1 = 1 if (e > mid and e > m20[2] and e > m200[2]) else (-1 if (e <= lo + 0.2 * rg and e < m20[2]) else 0)
    simple = 1 if e > mid else -1
    rec = dict(day=d, m1=run(m1) if m1 else np.nan, m1_long=run(1) if m1 == 1 else np.nan,
               m1_short=run(-1) if m1 == -1 else np.nan, m1_hold=hold(m1) if m1 else np.nan,
               mid_hold=hold(simple), mid_trail=run(simple), mid_long_hold=hold(1) if simple == 1 else np.nan)
    rows.append(rec)
r = pd.DataFrame(rows); r["day"] = pd.to_datetime(r.day)
r["per"] = np.where(r.day.dt.year >= 2025, r.day.dt.year.astype(str) + np.where(r.day.dt.month <= 6, "H1", "H2"), r.day.dt.year.astype(str))
cols = ["m1", "m1_long", "m1_short", "m1_hold", "mid_hold", "mid_trail", "mid_long_hold"]
t = r.groupby("per")[cols].sum().T.round(1)
t["total"] = r[cols].sum().round(1); t["trades"] = r[cols].count(); t["%/trade"] = (t.total / t.trades).round(3)
t["hit"] = (r[cols].gt(0).sum() / r[cols].count() * 100).round(1)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); print(T, "(% of position summed, net 10 bps)"); print(t)
