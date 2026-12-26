"""The final narrow-range ORB rule on other candidate sets (momentum / hindsight winners / 2026 top performers / whole
universe) and universe restrictions (index members only, non-members, dv20 > $200M).  Net $ at $10k a trade."""
import numpy as np, pandas as pd
import lib
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values); x["net"] = x[V] - x.c
f = x[(np.sign(x.m0) * x.or1any_d > 0) & (x.or0 <= 0.2)]
sel = pd.read_pickle("sel_study1.pkl")
rows = {}
for k in ("mom63", "mom126", "HINDSIGHT"):
    rows[k + " top20"] = f.merge(sel[k].rename(columns={"next_month": "month"}), on=["month", "ticker"]).groupby("year").net.mean()
rows["2026 top-perf list (39)"] = f[f.ticker.isin(open("hindsight_2026_tickers.txt").read().split())].groupby("year").net.mean()
rows["whole universe"] = f.groupby("year").net.mean()
print("net $ per $10k trade by candidate set:"); print(pd.DataFrame(rows).T.round(1).to_string())
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl")
src = u.groupby(["month", "ticker"]).src.apply(set).reset_index()
mf = mf.merge(src.rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
mf["idx"] = mf.src.apply(lambda z: bool(z & {"SP500", "NDX"}))
rows = {}
for name, flt in {"index members only": lambda m: m.idx, "non-members": lambda m: ~m.idx,
                  "dv20 > $200M": lambda m: m.dv20 > 200e6, "final (dv20 > $50M)": lambda m: m.dv20 > 50e6}.items():
    m = mf[flt(mf) & (mf.dv20 > 50e6) & (mf.adr_pct < 0.15)]
    wl = m.sort_values("adr_pct", ascending=False).groupby("next_month").head(15)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
    d = f.merge(wl, on=["month", "ticker"])
    t = (d.groupby("year").net.sum() / 1000).round(1); t["n"] = len(d); t["$/trade"] = d.net.mean().round(1)
    rows[name] = t
print("\nADR top-15 watch list variants, net $k at $10k a trade:"); print(pd.DataFrame(rows).T.to_string())
