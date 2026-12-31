"""ORB (b0 stop) on (a) daily in-play top N and (b) monthly 10-name leader sets, all days vs in-play days (v0r >= K).
$k net at $10k a trade by year; costs 5 / 10 bps RT."""
import sys
import numpy as np, pandas as pd
import lib
COL = sys.argv[1] if len(sys.argv) > 1 else "orb_b0"
s = lib.sessions()
o = pd.read_pickle("orb_all.pkl")
x = o.merge(s[["ticker", "day", "month", "year", "v0r", "adr_pct", "gap", "m0", "pma50", "pma200", "r63", "dv20", "q_pma50", "q_m0"]], on=["ticker", "day"])
x = x.dropna(subset=[COL])
x.to_pickle("orb_x.pkl")
sel = pd.read_pickle("sel_study1.pkl")
def yr(df, cost):
    t = df.groupby("year")[COL].apply(lambda g: ((g - cost) / 1e4 * 1e4).sum() / 1000)
    return t.reindex(range(2017, 2027))
rows = {}
for N in (3, 5, 10, 20):
    for K in (1, 2, 3):
        d = x[x.v0r >= K].sort_values("v0r", ascending=False).groupby("day").head(N)
        rows[f"inplay top{N} v0r>={K}"] = d
for sn, sl in sel.items():
    sl10 = sl.groupby("next_month").head(10).rename(columns={"next_month": "month"})
    d = x.merge(sl10, on=["month", "ticker"])
    rows[f"{sn}10 all days"] = d
    for K in (1.5, 2, 3):
        rows[f"{sn}10 v0r>={K}"] = d[d.v0r >= K]
pd.set_option("display.width", 250)
for cost in (5, 10):
    T = pd.DataFrame({k: yr(v, cost) for k, v in rows.items()}).T.round(1)
    T["17-24"] = T.loc[:, 2017:2024].sum(1).round(1); T["pos17-24"] = (T.loc[:, 2017:2024] > 0).sum(1)
    T["trades/yr"] = [round(len(v) / 10) for v in rows.values()]
    T["bps gross"] = [round(v[COL].mean(), 1) for v in rows.values()]
    print(f"\n=== {COL} net $k at $10k/trade, cost {cost} bps"); print(T.to_string())
