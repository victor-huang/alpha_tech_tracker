"""How often would a whole-book stop rule fire by bad luck (edge is real) and how often would it catch a dead book?
Resamples 5-day blocks of 2024-26 book days, each trade's P&L shifted so the mean is the target; $30k capital, $10k a trade."""
import numpy as np, pandas as pd
P = pd.read_pickle("picks.pkl"); L = pd.read_pickle("ledger_all.pkl")
P["usd"] = P.pct * 100; X = P[P.day >= "2024-01-01"].copy()
days = pd.DatetimeIndex(sorted(pd.read_pickle("BE.pkl")["dly"].index)); days = days[(days >= "2024-01-01")]
g = X.groupby("day").usd.agg(["sum", "size"]).reindex(days, fill_value=0)
mu = X.usd.mean(); rng = np.random.default_rng(7); N, B = 20000, 5
print(f"source days {len(g)}, trades {len(X)} ({len(X)/len(g)*252:.0f} a year), mean ${mu:.0f}, sd ${X.usd.std():.0f}")
g26 = g[g.index >= "2026-01-01"]
for nm, src in (("2024-26 days", g), ("2026 days (462 trades)", g26)):
    s, n = src["sum"].values.astype(float), src["size"].values.astype(float); m0 = s.sum() / n.sum(); H = 252; k = H // B + 1
    st = rng.integers(0, len(s) - B, (N, k)); idx = (st[:, :, None] + np.arange(B)).reshape(N, -1)[:, :H]
    cn = n[idx].cumsum(1)
    print(f"\n{nm}: about {n.mean()*252:.0f} trades a year")
    for tgt in (43, 0, -20):
        pnl = s[idx] - n[idx] * (m0 - tgt); eq = pnl.cumsum(1); dd = np.maximum.accumulate(np.maximum(eq, 0), 1) - eq
        row = [f"{(dd.max(1) > lim*30000).mean():.0%}" for lim in (.15, .20, .25, .30)]
        at = lambda T: np.array([e[np.searchsorted(c, T)] if c[-1] >= T else np.nan for e, c in zip(eq[:6000], cn[:6000])])
        a100, a250 = at(100), at(250)
        print(f"  true edge ${tgt:+d}/trade: P(drawdown within a year over 15/20/25/30% of capital) = {' / '.join(row)}; P(P&L < 0 after 100 trades) {np.nanmean(a100 < 0):.0%}, after 250 {np.nanmean(a250 < 0):.0%}; year-end median ${np.median(eq[:, -1]):+,.0f}, P(<0) {(eq[:, -1] < 0).mean():.0%}")
