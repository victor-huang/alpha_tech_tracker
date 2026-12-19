"""Can we tell when to switch consolidation filters per ticker?  Walk-forward on drive_consolidation.pkl.
Choices per ticker: 'none' (trade every drive) or skip the drive on days flagged by one consolidation measure.
Every R sessions pick the choice with the best trailing L-session P&L, apply it to the next R sessions (unseen).
Also: does a filter's value-add (vs none) in one block predict its value-add in the next block?
Cut points are the fixed 26H1 terciles from drive_consolidation.py (so 2025 here is not fully out of sample).
"""
import itertools

import numpy as np
import pandas as pd

df = pd.read_pickle("drive_consolidation.pkl").sort_values(["ticker", "day"])
FLAGS = [c for c in df.columns if c.startswith("cons_")]
CHOICES = ["none"] + FLAGS
for f in FLAGS:
    df["pnl_" + f] = np.where(df[f], 0.0, df.base)
df["pnl_none"] = df.base
EVAL_FROM = pd.Timestamp("2026-01-01")
pd.set_option("display.width", 250)

# fixed choices for reference
FIXED = {"SNDK": "none", "CRWV": "none", "MRNA": "cons_dist_ma20_adr", "SPOT": "cons_dist_ma20_adr", "AMD": "cons_dist_ma20_adr"}

res, picks_log = [], []
for (L, R) in itertools.product([20, 40, 60, 120], [5, 20]):
    for t, g in df.groupby("ticker"):
        g = g.reset_index(drop=True)
        P = g[["pnl_" + c for c in CHOICES]].values
        out = np.full(len(g), np.nan); chosen = [None] * len(g)
        for s in range(L, len(g), R):
            k = int(np.argmax(P[s - L:s].sum(0)))
            out[s:s + R] = P[s:s + R, k]
            for j in range(s, min(s + R, len(g))):
                chosen[j] = CHOICES[k]
        g["adaptive"] = out; g["chosen"] = chosen
        e = g[(g.day >= EVAL_FROM) & g.adaptive.notna()]
        res.append(dict(L=L, R=R, ticker=t, adaptive=e.adaptive.sum(), none=e.pnl_none.sum(),
                        fixed=e["pnl_" + FIXED[t]].sum(), best_hindsight=max(e["pnl_" + c].sum() for c in CHOICES),
                        switches=int((e.chosen != e.chosen.shift()).sum() - 1), n_choices_used=e.chosen.nunique()))
        if L == 60 and R == 20:
            picks_log.append(e.groupby(e.day.dt.strftime("%Y-%m")).chosen.first().rename(t))
r = pd.DataFrame(res)
print("=== walk-forward 2026 (Jan 1 - Dec 11), $ on $10k a trade, after 10 bps RT")
s = r.groupby(["L", "R"])[["adaptive", "none", "fixed", "best_hindsight"]].sum()
s["adaptive - none"] = s.adaptive - s.none
print(s.round(0).to_string())
print("\nby ticker, every L/R setting:\n", r.pivot_table(index=["L", "R"], columns="ticker", values="adaptive").round(0).to_string())
print("\nreference by ticker: none =", r.groupby("ticker").none.first().round(0).to_dict(),
      " fixed =", r.groupby("ticker").fixed.first().round(0).to_dict())
print("\nchoice picked each month (L=60, R=20):\n", pd.concat(picks_log, axis=1).fillna("").replace({"none": "none"}).apply(lambda c: c.str.replace("cons_", "")).to_string())

print("\n=== persistence: rank correlation of filter value-add (vs none) between consecutive blocks, averaged")
for B in [20, 40, 60]:
    ics, signs = [], []
    for t, g in df.groupby("ticker"):
        g = g.reset_index(drop=True)
        va = np.stack([g["pnl_" + f] - g.pnl_none for f in FLAGS], 1)
        blocks = [va[i:i + B].sum(0) for i in range(0, len(g) - B + 1, B)]
        for a, b in zip(blocks[:-1], blocks[1:]):
            if np.std(a) > 0 and np.std(b) > 0:
                ics.append(pd.Series(a).rank().corr(pd.Series(b).rank()))
            signs.extend(list(np.sign(a) == np.sign(b)))
    print(f"  block {B} sessions: rank IC {np.mean(ics):+.2f} (n={len(ics)}, share > 0: {np.mean(np.array(ics) > 0):.0%}); "
          f"value-add sign repeats {np.mean(signs):.0%}")
