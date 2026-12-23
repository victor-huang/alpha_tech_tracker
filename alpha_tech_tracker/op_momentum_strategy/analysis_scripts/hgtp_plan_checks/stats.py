import numpy as np, pandas as pd
P = pd.read_pickle("picks.pkl"); L = pd.read_pickle("ledger_all.pkl"); L = L[L.warm]
P["usd"] = P.pct * 100; P["y"] = P.day.dt.year
for nm, m in (("2020-23", P.y <= 2023), ("2024-26", P.y >= 2024), ("all", P.y > 0)):
    x = P[m].usd; yrs = P[m].y.nunique()
    print(f"{nm}: {len(x)} trades ({len(x)/yrs:.0f}/yr), ${x.sum():,.0f}, ${x.mean():.0f}/trade, sd ${x.std():.0f}, t {x.mean()/(x.std()/len(x)**.5):.2f}")
a = P[P.y <= 2023].usd; n26 = int((P.y == 2026).sum())
print("2026 trades", n26, "| $5.7k a year over that many trades =", round(5700 / n26, 1), "$/trade; 2020-23 rate x 2026 frequency = $", round(a.mean() * n26))
need = ((1.645 + 0.842) * a.std() / a.mean()) ** 2
print(f"trades to tell +${a.mean():.0f}/trade from zero (5% one-sided, 80% power): {need:.0f} = {need / n26:.1f} years at the 2026 rate")
rng = np.random.default_rng(1)
for n in (100, 200, 462):
    s = rng.choice(a.values, (20000, n)).sum(1); z = rng.choice(a.values - a.mean(), (20000, n)).sum(1)
    print(f"  after {n} trades: edge real -> P&L 5th pct ${np.percentile(s,5):,.0f}, median ${np.median(s):,.0f}, P(<0) {np.mean(s<0):.0%}; NO edge -> P(>0) {np.mean(z>0):.0%}, 95th pct ${np.percentile(z,95):,.0f}")
print("extra 10 bps a round trip costs $10 a trade =", f"{10 / a.mean():.0%} of the 2020-23 edge")
r = P[P.y <= 2023].groupby("key").usd.agg(["size", "sum", "mean"]).round(0); print(r.to_string())
print("\nby rule, trades in 2026:", P[P.y == 2026].key.value_counts().to_dict())
