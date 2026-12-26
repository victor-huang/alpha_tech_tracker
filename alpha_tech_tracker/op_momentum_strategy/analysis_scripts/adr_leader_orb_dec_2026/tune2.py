"""Filters known at entry that raise gross bps (chosen on 2017-24, final quote cost), on ADR-leader picks (N, lb)."""
import itertools
import numpy as np, pandas as pd
import lib
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values); x["net"] = x[V] - x.c
x["with"] = np.sign(x.m0) * x.or1any_d > 0
x["orsz"] = x.or1any_risk / 1e4 / x.adr_pct
x["j"] = x.or1any_j
s = lib.sessions()
s["rng60"] = s.groupby("ticker").rng.transform(lambda z: z.rolling(60, min_periods=40).mean().shift(1))
mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
rows = []
for N, lb in itertools.product((5, 10, 20, 40), ("adr_pct", "rng60")):
    m = mf[(mf.dv20 > 50e6) & (mf[lb] < 0.15)]
    p = m.sort_values(lb, ascending=False).groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
    d0 = x.merge(p, on=["month", "ticker"])
    for orsz, v0, w, jmax, amin in itertools.product((9, 0.3, 0.2), (0, 1.0, 1.5), (False, True), (65, 3), (0, 0.06)):
        d = d0[(d0.orsz <= orsz) & (d0.v0r >= v0) & (d0.j <= jmax) & (d0.adr_pct >= amin)]
        if w: d = d[d["with"]]
        if len(d) < 400: continue
        t = (d.groupby("year").net.sum() / 1000).reindex(range(2017, 2027)).fillna(0)
        g = d.groupby("year")[V].mean().reindex(range(2017, 2027))
        rows.append(dict(N=N, lb=lb, orsz=orsz, v0=v0, w=w, jmax=jmax, amin=amin, n_yr=len(d) / 10, gross=d[V].mean(), cost=d.c.mean(),
                         net_tr17_24=d[d.year <= 2024].net.mean(), pos=(t.loc[2017:2024] > 0).sum(), k17_24=t.loc[2017:2024].sum(),
                         net_tr25=d[d.year == 2025].net.mean(), net_tr26=d[d.year == 2026].net.mean(), k2025=t[2025], k2026=t[2026]))
R = pd.DataFrame(rows); R.to_pickle("tune2.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
R = R[R.n_yr >= 150]
print("by 2017-24 net $/trade (n/yr >= 150), positive years; OOS 2025 / 2026 net $/trade and $k:")
print(R.sort_values("net_tr17_24", ascending=False).head(40).round(1).to_string(index=False))
print("\ncorr(rank net_tr17_24, rank net 25+26):", round(np.corrcoef(R.net_tr17_24.rank(), (R.net_tr25 + R.net_tr26).rank())[0, 1], 2))
for k in ("orsz", "v0", "w", "jmax", "amin", "N", "lb"):
    print(k, R.groupby(k)[["net_tr17_24", "net_tr25", "net_tr26"]].median().round(1).to_dict("index"))
