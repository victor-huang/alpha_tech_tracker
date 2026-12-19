"""Is the SNDK / CRWV drive + 10:00 gap follow losing its edge?  Reads drive_gap_combo.pkl (run drive_gap_combo.py first).
By quarter: $ a day the plan traded, % won, days; last 3 months (from 2026-09-18) vs before with a t-stat of the difference
and the trend of the monthly averages.  Output: edge_decay_check_out.txt."""
import numpy as np
import pandas as pd

r = pd.read_pickle("drive_gap_combo.pkl")
r["q"] = r.day.dt.to_period("Q").astype(str)
pd.set_option("display.width", 250)
plans = ["drive", "gap", "strong", "handover", "sleeves"]
for t in ["SNDK", "CRWV", None]:
    x = r if t is None else r[r.ticker == t]
    rows = {}
    for p in plans:
        y = x[(x.plan == p) & (x.trades > 0)]
        g = y.groupby("q")
        rows[(p, "$/day")] = g.pnl.mean().round(0)
        rows[(p, "win")] = g.pnl.apply(lambda s: (s > 0).mean() * 100).round(0)
        rows[(p, "days")] = g.size()
    print(f"\n=== {t or 'both'}: by quarter ($ a trading day the plan traded, % of those days won, days)")
    print(pd.DataFrame(rows).to_string())
print("\n=== last 3 months (from 2026-09-18) vs before, $ a day traded")
cut = pd.Timestamp("2026-09-18")
for t in ["SNDK", "CRWV"]:
    for p in plans:
        y = r[(r.ticker == t) & (r.plan == p) & (r.trades > 0)]
        a, b = y[y.day < cut].pnl, y[y.day >= cut].pnl
        tstat = (b.mean() - a.mean()) / np.sqrt(a.var() / len(a) + b.var() / len(b))
        m = y.groupby(y.day.dt.to_period("M")).pnl.mean()
        slope = np.polyfit(np.arange(len(m)), m.values, 1)[0]
        print(f"{t} {p:9s} before {a.mean():6.0f} (n={len(a):3d})  recent {b.mean():6.0f} (n={len(b):3d})  diff t={tstat:5.2f}   monthly-avg trend {slope:+5.1f} $/day per month")
