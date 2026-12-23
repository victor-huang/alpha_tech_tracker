"""Per-rule figures the monitoring compares live trades with: the 12 rules of the book, $10k a trade. The study's own table
(findings doc, section 12.6) has seven rules, from the book before the fix of section 19.4. Needs picks.pkl (slots.py) and
live_picks.pkl (live_settings.py). "p5" = 5th percentile of the mean of 30 trades drawn from the rule's own trades."""
import numpy as np
import pandas as pd


def table(file, name):
    P = pd.read_pickle(file).sort_values(["day", "b"]); out = []
    for key, g in P.groupby("key"):
        u = g.pct.values * 100; eq = np.r_[0, u.cumsum()]; r = {"rule": key, "trades": len(u), "2026": int((g.day.dt.year == 2026).sum()),
             "$/trade": u.mean(), "sd": u.std(ddof=1), "win %": np.mean(u > 0) * 100, "max DD": (eq - np.maximum.accumulate(eq)).min()}
        for n in (30, 60):
            m = np.random.default_rng(0).choice(u, (20000, n)).mean(1)
            r[f"p5 of {n}"] = np.percentile(m, 5); r[f"mean of {n} < 0, %"] = np.mean(m < 0) * 100
        out.append(r)
    T = pd.DataFrame(out).sort_values("$/trade", ascending=False)
    print(f"{name}: {T.trades.sum()} trades, ${(T.trades * T['$/trade']).sum():,.0f}"); print(T.round(0).to_string(index=False)); print()


table("picks.pkl", "lab settings")
table("live_picks.pkl", "live settings")
