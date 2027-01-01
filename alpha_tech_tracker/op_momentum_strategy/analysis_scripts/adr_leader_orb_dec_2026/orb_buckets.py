"""Buckets for the adr-leader or1any ORB (gross bps by year)."""
import sys
import numpy as np, pandas as pd
import lib
N = int(sys.argv[1]) if len(sys.argv) > 1 else 20
V = sys.argv[2] if len(sys.argv) > 2 else "or1any_eod"
P = V.rsplit("_", 1)[0]
x = pd.read_pickle("orb2_x.pkl")
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
mf = mf[mf.dv20 > 50e6]
p = mf.sort_values("adr_pct", ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
d = x.merge(p, on=["month", "ticker"]).dropna(subset=[V])
d = d.merge(s[["ticker", "day", "m15", "m30", "r0", "rng", "pma20", "r5", "r21", "q_m0", "q_gap", "gap_pct"]], on=["ticker", "day"])
dd = d[P + "_d"]
or0 = (d.m0.abs())  # not range; use risk in ADR units
d["risk_adr"] = d[P + "_risk"] / 1e4 / d.adr_pct
B = {
    "entry bar j": pd.cut(d[P + "_j"], [0, 1, 2, 4, 8, 20, 66]),
    "risk (OR size) in ADR": pd.cut(d.risk_adr, [0, 0.1, 0.2, 0.3, 0.5, 9]),
    "side": dd.map({1: "long", -1: "short"}),
    "gap with side (ADR)": pd.cut(d.gap * dd, [-99, -0.5, -0.1, 0.1, 0.5, 99]),
    "v0r": pd.cut(d.v0r, [0, 0.7, 1, 1.5, 2.5, 1e9]),
    "bar0 dir with side": np.where(np.sign(d.m0) * dd > 0, "with", "against"),
    "stock vs MA50 with side": np.where(d.pma50 * dd > 0, "with", "against"),
    "QQQ vs MA50 with side": np.where(d.q_pma50 * dd > 0, "with", "against"),
    "QQQ bar0 with side": np.where(d.q_m0 * dd > 0, "with", "against"),
    "r5 with side": np.where(d.r5 * dd > 0, "with", "against"),
    "adr level %": pd.cut(d.adr_pct * 100, [0, 5, 7, 10, 15, 100]),
    "dow": pd.to_datetime(d.day).dt.day_name().str[:3],
}
pd.set_option("display.width", 250)
print(f"adr top {N}, {V}; overall gross by year:"); print(d.groupby("year")[V].mean().round(1).to_dict())
for k, b in B.items():
    z = d.assign(b=b)
    t = z.pivot_table(index="b", columns="year", values=V, aggfunc="mean", observed=True).round(0)
    t["17-24"] = z[z.year <= 2024].groupby("b", observed=True)[V].mean().round(1)
    t["25-26"] = z[z.year >= 2025].groupby("b", observed=True)[V].mean().round(1)
    t["share"] = (z.groupby("b", observed=True).size() / len(z)).round(2)
    print(f"\n-- {k}"); print(t.to_string())
