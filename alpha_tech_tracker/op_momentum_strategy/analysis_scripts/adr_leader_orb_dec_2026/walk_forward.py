"""Yearly walk-forward of the parameter choice: for each test year Y (2019..2026), pick (N, K, side filter) with the best
daily-P&L Sharpe over 2017..Y-1 (expanding), trade it in Y.  Fixed $10k a trade, final quote cost."""
import itertools
import numpy as np, pandas as pd
import lib
V = "or1any_eod"
x = pd.read_pickle("orb2_x.pkl").dropna(subset=[V])
x["stopped"] = x[V] <= -0.98 * x.or1any_risk
x["c"] = lib.final_cost(x.year.values, x.stopped.values); x["net"] = x[V] - x.c
x["with"] = np.sign(x.m0) * x.or1any_d > 0
s = lib.sessions(); mf = lib.month_features(s)
u = pd.read_pickle("universe.pkl").drop_duplicates(["month", "ticker"])
mf = mf.merge(u[["month", "ticker"]].rename(columns={"month": "next_month"}), on=["next_month", "ticker"])
m = mf[(mf.dv20 > 50e6) & (mf.adr_pct < 0.15)].sort_values("adr_pct", ascending=False)
days = pd.DatetimeIndex(sorted(s[(s.ticker == "QQQ") & (s.year >= 2017)].day.unique()))
daily = {}
for N in (5, 10, 15, 20, 30):
    wl = m.groupby("next_month").head(N)[["next_month", "ticker"]].rename(columns={"next_month": "month"})
    d0 = x.merge(wl, on=["month", "ticker"])
    for K, w in itertools.product((0.15, 0.2, 0.25, 0.3, 0.4, 9), (False, True)):
        d = d0[d0.or0 <= K]
        if w: d = d[d["with"]]
        daily[(N, K, w)] = d.groupby("day").net.sum().reindex(days).fillna(0)
D = pd.DataFrame(daily)
rows = []
for Y in range(2019, 2027):
    past = D[D.index.year < Y]
    sh = past.mean() / past.std()
    best = sh.idxmax()
    fut = D.loc[D.index.year == Y, best]
    rows.append(dict(year=Y, pick=best, past_sharpe=round(sh.max() * np.sqrt(252), 2), oos_k=round(fut.sum() / 1000, 1),
                     oos_sharpe=round(fut.mean() / fut.std() * np.sqrt(252), 2), median_cfg_k=round(D[D.index.year == Y].sum().median() / 1000, 1)))
r = pd.DataFrame(rows); print(r.to_string(index=False))
print("OOS total 2019-26 $k:", r.oos_k.sum().round(1), "  years positive:", (r.oos_k > 0).sum(), "/", len(r))
