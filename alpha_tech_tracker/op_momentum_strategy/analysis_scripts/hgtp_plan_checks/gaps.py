import pandas as pd
P = pd.read_pickle("picks.pkl"); g = []
for t in P.ticker.unique():
    d = pd.read_pickle(f"{t}.pkl"); s = (d["dly"].open / d["ctx"].pc - 1) * 100
    x = P[P.ticker == t]; g.append(pd.DataFrame({"day": x.day.values, "key": x.key.values, "gap": s.reindex(x.day).values, "px": x.entry_raw.values}))
g = pd.concat(g, ignore_index=True); print("largest real overnight gaps the book traded (%):"); print(g.reindex(g.gap.abs().sort_values(ascending=False).index).head(6).round(1).to_string(index=False))
r = g[g.day >= "2026-07-01"].groupby("key").px.median().round(0); print("\nmedian entry price since July 2026:", r.to_dict())
