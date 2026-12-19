"""Trend-day score from day_type_discovery.pkl (cut points = the 26H1 terciles printed by day_type_discovery.py, fixed):
drive score = gap with the first bar > 0.18 ADR + prior close > 0.76 ADR from daily MA20 on the first bar's side
              + first-bar volume > 1.04x its 20-session average.
10:00 score = 09:30-10:00 volume > 1.02x average + gap with the 30-min direction > 0.16 ADR.
TAG env picks the .pkl (e.g. TAG=_set2). Shows trend-day share and $ a trade by score, by ticker and period."""
import os

import pandas as pd

df = pd.read_pickle(f"day_type_discovery{os.environ.get('TAG', '')}.pkl")
P = ["26H1 find", "26H2 check", "2025"]
df["s_drive"] = (df.gap_with_drive > 0.18).astype(int) + (df.ma20_with_drive > 0.76).astype(int) + (df.bar1_vol > 1.04).astype(int)
df["s_30"] = (df.vol30 > 1.02).astype(int) + (df.gap_with_30 > 0.16).astype(int)
df["trend_with_drive"] = ((df.dtype == "trend up") & (df.drive_dir > 0)) | ((df.dtype == "trend down") & (df.drive_dir < 0))
df["trend_with_30"] = ((df.dtype == "trend up") & (df.dir30 > 0)) | ((df.dtype == "trend down") & (df.dir30 < 0))
pd.set_option("display.width", 250)
for s, tr, tw in [("s_drive", "drive", "trend_with_drive"), ("s_30", "follow30", "trend_with_30")]:
    print(f"\n=== {tr} by {s}: share of days that turned into a trend day in the trade's direction, $ a trade, days")
    g = df.groupby([s, "period"]).agg(trend=(tw, "mean"), usd=(tr, "mean"), n=(tr, "size")).unstack().reindex(columns=P, level=1)
    print(g.round(2).to_string())
    print(f"\n{tr}: $ total by ticker, all days vs score >= 1 vs score >= 2")
    out = {}
    for t, x in df.groupby("ticker"):
        for lab, m in [("all", x[s] >= 0), (">=1", x[s] >= 1), (">=2", x[s] >= 2)]:
            for p in P:
                out[(t, lab, p)] = x[m & (x.period == p)][tr].sum()
    o = pd.Series(out).unstack([1, 2]).round(0)
    print(o.to_string())
    print("total:", o.sum().round(0).to_dict())
