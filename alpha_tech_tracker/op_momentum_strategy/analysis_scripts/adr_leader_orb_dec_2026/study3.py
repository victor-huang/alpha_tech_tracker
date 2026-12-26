"""ADR-leader ORB family: monthly top-N by ADR% (prior month-end, pit universe), dv20 floor, ORB exit variants.
net $k by year at $10k a trade."""
import numpy as np, pandas as pd
import lib
x = pd.read_pickle("orb_x.pkl")
s = lib.sessions()
mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
# adr over last 20 sessions ending at month end (adr_pct in the row is through prior day; fine)
def pick(N, dvmin, score="adr_pct", filt=None):
    m = mf[(mf.dv20 > dvmin)]
    if filt is not None: m = m[filt(m)]
    return m.sort_values(score, ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
def yr(df, col, cost):
    return (df.groupby("year")[col].apply(lambda g: (g - cost).sum() / 1000)).reindex(range(2017, 2027))
pd.set_option("display.width", 260)
res = {}
for N in (5, 10, 20):
    for dv in (20e6, 50e6, 100e6, 250e6):
        p = pick(N, dv); d = x.merge(p, on=["month", "ticker"])
        res[(f"N{N} dv{int(dv/1e6)}M", "orb_b0")] = d
p = pick(10, 50e6)
d = x.merge(p, on=["month", "ticker"])
for col in ("orb_eod", "orb_t35", "drive_b0", "drive_eod"):
    res[("N10 dv50M", col)] = d
res[("N10 dv50M up50", "orb_b0")] = x.merge(pick(10, 50e6, filt=lambda m: m.pma50 > 0), on=["month", "ticker"])
res[("N10 dv50M long", "orb_b0")] = d[d.dir > 0]
res[("N10 dv50M short", "orb_b0")] = d[d.dir < 0]
res[("N10 dv50M trend-with", "orb_b0")] = d[d.pma50 * d.dir > 0]
res[("N10 dv50M trend-against", "orb_b0")] = d[d.pma50 * d.dir < 0]
for cost in (10, 20):
    T = pd.DataFrame({f"{k[0]} | {k[1]}": yr(v.dropna(subset=[k[1]]), k[1], cost) for k, v in res.items()}).T.round(1)
    T["17-24"] = T.loc[:, 2017:2024].sum(1).round(1); T["pos17-24"] = (T.loc[:, 2017:2024] > 0).sum(1)
    T["n/yr"] = [round(v[k[1]].notna().sum() / 10) for k, v in res.items()]
    T["gross"] = [round(v[k[1]].mean(), 1) for k, v in res.items()]
    print(f"\n=== cost {cost} bps"); print(T.to_string())
# who is picked in 2026 and Jan 2027 candidates
p = pick(10, 50e6); print("\n2026 picks by month:"); print(p[p.month.str.startswith("2026")].groupby("month").ticker.apply(" ".join).to_string())
