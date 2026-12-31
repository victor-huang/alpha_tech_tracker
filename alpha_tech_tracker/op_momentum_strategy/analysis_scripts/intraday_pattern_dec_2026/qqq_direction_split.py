"""The QQQ-direction rule split by side: at 10:00 trade the ticker the way QQQ moved 09:30-10:00, hold to the close.
Shows both sides, the long side (QQQ up), the short side (QQQ down), long on QQQ-down days and long every day, by period
from 2022-04 (the direction model's first test month), % of the position added up, net 10 bps.
usage: qqq_direction_split.py [TICKER]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

TICKER = sys.argv[1] if len(sys.argv) > 1 else "APP"

def load(t):
    b1 = fetch_bars([t], date(2019, 11, 1), date(2024, 12, 31), source="alpaca", feed=DataFeed.SIP)
    b2 = fetch_bars([t], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
    df = pd.concat([b1[t], b2[t]])
    df = df[~df.index.duplicated()].sort_index()
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
        df.loc[pre, "Volume"] *= ratio
    return {pd.Timestamp(d): x for d, x in df.groupby(df.index.date) if len(x) == 78}


g, q = load(TICKER), load("QQQ")
days = [d for d in sorted(g) if d in q]
COST = 0.10
rows = []
for d in days:
    if d < pd.Timestamp("2022-04-01"): continue
    a, x = g[d].Close.values, q[d]
    qd = np.sign(x.Close.values[5] / x.Open.values[0] - 1)
    if qd == 0: continue
    r = (a[-1] / a[5] - 1) * 100
    rows.append(dict(day=d, qd=qd, pnl=qd * r - COST, long_all=r - COST, short_all=-r - COST))
r = pd.DataFrame(rows)
r["per"] = np.where(r.day.dt.year >= 2025, r.day.dt.year.astype(str) + np.where(r.day.dt.month <= 6, "H1", "H2"), r.day.dt.year.astype(str))
out = {}
out["both sides (the rule)"] = r.pnl
out["  long  (QQQ up at 10:00)"] = r.pnl.where(r.qd > 0)
out["  short (QQQ down at 10:00)"] = r.pnl.where(r.qd < 0)
out["control: long on QQQ-down days"] = r.long_all.where(r.qd < 0)
out["control: long every day"] = r.long_all
t = pd.DataFrame({k: v.groupby(r.per).sum() for k, v in out.items()}).T.round(1)
t["total"] = [v.sum() for v in out.values()]; t["trades"] = [v.count() for v in out.values()]
t["% a trade"] = (t.total / t.trades).round(3); t["hit %"] = [round((v > 0).sum() / v.count() * 100, 1) for v in out.values()]
t["total"] = t.total.round(1)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(TICKER, "10:00 -> close in QQQ's 09:30-10:00 direction, % of position added up, net 10 bps, 2022-04 ..")
print(t)
