"""Chosen system (N10, dv>$50M, ADR<15%, or1any_eod) by market regime.  Net $/trade (provisional quote cost) by regime."""
import numpy as np, pandas as pd
import lib
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values); x["net"] = x[V] - x.c
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
m = mf[(mf.dv20 > 50e6) & (mf.adr_pct < 0.15)]
p = m.sort_values("adr_pct", ascending=False).groupby("next_month").head(10)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
d = x.merge(p, on=["month", "ticker"])
q = s[s.ticker == "QQQ"].set_index("day")
d = d.join(q[["adr_pct", "r21", "pma50", "r63"]].add_prefix("Q_"), on="day")
d["set_adr"] = d.groupby("day").adr_pct.transform("median")
B = {"QQQ vs MA50": np.where(d.Q_pma50 > 0, "above", "below"),
     "QQQ 1-month": pd.cut(d.Q_r21, [-9, -0.05, 0, 0.05, 9]),
     "QQQ ADR%": pd.qcut(d.Q_adr_pct, 4),
     "set median ADR%": pd.qcut(d.set_adr, 4),
     "trade side": d.or1any_d.map({1: "long", -1: "short"})}
pd.set_option("display.width", 250)
for k, b in B.items():
    z = d.assign(b=b)
    t = z.pivot_table(index="b", columns="year", values="net", aggfunc="mean", observed=True).round(0)
    t["all"] = z.groupby("b", observed=True).net.mean().round(1); t["n"] = z.groupby("b", observed=True).size()
    print(f"\n-- {k}: net $ per $10k trade"); print(t.to_string())
