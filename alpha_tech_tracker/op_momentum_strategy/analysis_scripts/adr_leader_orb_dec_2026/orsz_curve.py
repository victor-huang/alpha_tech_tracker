import numpy as np, pandas as pd, itertools, lib
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values); x["net"] = x[V] - x.c
x["with"] = np.sign(x.m0) * x.or1any_d > 0
x["orsz"] = x.or1any_risk / 1e4 / x.adr_pct
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
pd.set_option("display.width", 250)
for N in (10, 20):
    m = mf[(mf.dv20 > 50e6) & (mf.adr_pct < 0.15)]
    p = m.sort_values("adr_pct", ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
    d0 = x.merge(p, on=["month", "ticker"])
    rows = {}
    for w, lo, hi in itertools.product((False, True), (0,), (0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 9)):
        d = d0[(d0.orsz <= hi)]
        if w: d = d[d["with"]]
        t = d.groupby("year").net.mean().reindex(range(2017, 2027)).round(0)
        t["n/yr"] = len(d) / 10; t["17-24"] = d[d.year <= 2024].net.mean().round(1); t["gross"] = d[V].mean().round(1)
        rows[f"{'with' if w else 'any '} orsz<={hi}"] = t
    print(f"\n=== ADR top {N}: net $ per $10k trade by year (final quote cost)"); print(pd.DataFrame(rows).T.to_string())
