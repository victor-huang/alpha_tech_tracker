"""Tune the ADR-leader ORB on 2017-24 (provisional quote cost), report 25-26.  Variants: N, dv floor, ADR lookback,
with-bar0 filter, v0r floor, ADR cap."""
import itertools
import numpy as np, pandas as pd
import lib
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values)
x["net"] = x[V] - x.c
x["with"] = np.sign(x.m0) * x.or1any_d > 0
s = lib.sessions()
s["rng60"] = s.groupby("ticker").rng.transform(lambda z: z.rolling(60, min_periods=40).mean().shift(1))
mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
rows = []
for N, dv, lb, cap in itertools.product((5, 10, 15, 20, 30), (20e6, 50e6, 100e6), ("adr_pct", "rng60"), (1.0, 0.15)):
    m = mf[(mf.dv20 > dv) & (mf[lb] < cap)]
    p = m.sort_values(lb, ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
    d0 = x.merge(p, on=["month", "ticker"])
    for flt, v0 in itertools.product(("all", "with"), (0, 1.0)):
        d = d0
        if flt == "with": d = d[d["with"]]
        if v0: d = d[d.v0r >= v0]
        t = (d.groupby("year").net.sum() / 1000).reindex(range(2017, 2027)).fillna(0)
        cap_k = N * 10
        rows.append(dict(N=N, dv=int(dv / 1e6), lb=lb, cap=cap, flt=flt, v0=v0, n_yr=len(d) / 10, gross=d[V].mean(), cost=d.c.mean(),
                         k17_24=t.loc[2017:2024].sum(), ret17_24=t.loc[2017:2024].mean() / cap_k * 100, pos=(t.loc[2017:2024] > 0).sum(),
                         worst=t.loc[2017:2024].min(), k2025=t[2025], k2026=t[2026], r25=t[2025] / cap_k * 100, r26=t[2026] / cap_k * 100))
R = pd.DataFrame(rows); R.to_pickle("tune.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
R["per_trade17_24"] = R.k17_24 * 1000 / (R.n_yr * 8)
print("top 30 by 2017-24 avg return on capital (%/yr), out-of-sample 2025 / 2026 return %:")
print(R.sort_values("ret17_24", ascending=False).head(30).round(1).to_string(index=False))
print("\nspearman-ish: corr(ret17_24, r25+r26) =", round(np.corrcoef(R.ret17_24.rank(), (R.r25 + R.r26).rank())[0, 1], 2))
print("share with pos>=7: ", (R.pos >= 7).mean().round(2), " of those 2025>0:", (R[R.pos >= 7].k2025 > 0).mean().round(2), " 2026>0:", (R[R.pos >= 7].k2026 > 0).mean().round(2))
