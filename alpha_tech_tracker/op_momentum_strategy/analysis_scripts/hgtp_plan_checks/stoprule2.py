"""The two-part stop rule together: drawdown over 25% of capital at any time, or P&L below zero after 250 trades."""
import numpy as np, pandas as pd
P = pd.read_pickle("picks.pkl"); P["usd"] = P.pct * 100; X = P[P.day >= "2024-01-01"]
days = pd.DatetimeIndex(sorted(pd.read_pickle("BE.pkl")["dly"].index)); days = days[days >= "2024-01-01"]
g = X.groupby("day").usd.agg(["sum", "size"]).reindex(days, fill_value=0); rng = np.random.default_rng(11); N, B, H = 20000, 5, 504
for nm, src in (("2024-26", g), ("2026", g[g.index >= "2026-01-01"])):
    s, n = src["sum"].values.astype(float), src["size"].values.astype(float); m0 = s.sum() / n.sum()
    st = rng.integers(0, len(s) - B, (N, H // B + 1)); idx = (st[:, :, None] + np.arange(B)).reshape(N, -1)[:, :H]
    cn = n[idx].cumsum(1)
    for tgt in (79, 43, 20, 0, -20):
        eq = (s[idx] - n[idx] * (m0 - tgt)).cumsum(1); dd = np.maximum.accumulate(np.maximum(eq, 0), 1) - eq
        hit = dd > 7500; first = np.where(hit.any(1), hit.argmax(1), H)
        k = np.array([np.searchsorted(c, 250) for c in cn]); neg = eq[np.arange(N), np.minimum(k, H - 1)] < 0
        t_neg = np.where(neg, k, H); t = np.minimum(first, t_neg)
        by = lambda d: (t <= d).mean()
        loss = -eq[np.arange(N), np.minimum(t, H - 1)][t < H]
        print(f"{nm} days, true edge ${tgt:+d}: stop fires within 1 year {by(251):.0%}, 2 years {by(503):.0%}; P&L when it fires: median ${-np.median(loss):+,.0f}")
