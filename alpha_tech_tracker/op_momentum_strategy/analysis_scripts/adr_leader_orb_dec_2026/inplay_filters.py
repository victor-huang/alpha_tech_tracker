"""Which filters lift the in-play ORB edge (choose on 2017-24, check 25-26). Gross bps mean by bucket and year."""
import sys
import numpy as np, pandas as pd
F = sys.argv[1] if len(sys.argv) > 1 else "inplay_N60_a0.0.pkl"
COL = sys.argv[2] if len(sys.argv) > 2 else "orb_b0"
r = pd.read_pickle(F)
r["year"] = pd.to_datetime(r.day).dt.year
r = r.dropna(subset=[COL])
r["rank"] = r.groupby("day").v0r.rank(ascending=False)
d = r.dir
B = {
    "rank": pd.cut(r["rank"], [0, 5, 10, 20, 40, 60]),
    "v0r": pd.cut(r.v0r, [1, 2, 3, 5, 10, 1e9]),
    "adr_pct": pd.cut(r.adr_pct * 100, [0, 2, 3, 4, 6, 100]),
    "dir": d.map({1: "long", -1: "short"}),
    "gap_with": pd.cut(r.gap * d, [-99, -0.3, 0, 0.3, 1, 99]),
    "m0_size": pd.cut(np.abs(r.m0), [0, 0.1, 0.2, 0.4, 99]),
    "trend50_with": np.where(r.pma50 * d > 0, "with", "against"),
    "qqq_m0_with": np.where(r.q_m0 * d > 0, "with", "against"),
    "qqq_trend_with": np.where(r.q_pma50 * d > 0, "with", "against"),
    "price": pd.cut(r.price, [0, 10, 20, 50, 150, 1e6]),
}
pd.set_option("display.width", 250)
for k, b in B.items():
    t = r.assign(b=b).pivot_table(index="b", columns="year", values=COL, aggfunc="mean", observed=True).round(1)
    n = r.assign(b=b).groupby("b", observed=True).size()
    t["17-24"] = r.assign(b=b)[r.year <= 2024].groupby("b", observed=True)[COL].mean().round(1)
    t["25-26"] = r.assign(b=b)[r.year >= 2025].groupby("b", observed=True)[COL].mean().round(1)
    t["n"] = n
    print(f"\n-- {k} ({COL} gross bps)"); print(t.to_string())
