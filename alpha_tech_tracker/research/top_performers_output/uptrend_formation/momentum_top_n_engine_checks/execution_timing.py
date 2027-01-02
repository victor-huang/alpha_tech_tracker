"""What the paper default earns when its trades fill later than the backtest assumes, 2017-2026.

The backtest decides on a close and trades at that same close: the book, the trailing stop, the doubler switch and the
cash rule. An engine can only trade from the next open on. Both later fills are measured here with the same decisions:
next_open holds the old positions overnight and the new ones from the open, next_close keeps the old ones one day longer.
Costs and T-bill income are those of the base series.

usage (repo root, Alpaca keys set): PYTHONPATH=. python .../execution_timing.py OUT.csv"""
import os
import sys

import pandas as pd

OUT_CSV = sys.argv[1]
TUNING = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "paper_default_tuning")
SERIES = os.path.join(TUNING, "default_intraday.pkl")
# default_intraday.py up to its own tables: the weights held at each close and the overnight / intraday returns
source = open(os.path.join(TUNING, "scripts", "default_intraday.py")).read().split("missing = [s for s in syms")[0]
sys.argv = ["default_intraday.py", SERIES, TUNING]
exec(compile(source, "default_intraday.py", "exec"))

cc = c / c.shift(1) - 1
held_weights = pd.DataFrame([held[d] for d in idx], index=idx).reindex(columns=syms).fillna(0.0)


def drift(w, r):
    v = w * (1 + r.fillna(0))
    return v / (v.sum() + 1 - w.sum())


rows = []
for k in range(1, len(idx)):
    d, now = idx[k], held_weights.iloc[k - 1]
    old = drift(held_weights.iloc[k - 2], cc.loc[idx[k - 1]]) if k >= 2 else now
    night, session, full = overnight.loc[d].fillna(0), intraday.loc[d].fillna(0), cc.loc[d].fillna(0)
    rows.append({"day": d, "same": (now * full).sum(), "open": (1 + (old * night).sum()) * (1 + (now * session).sum()) - 1,
                 "close": (old * full).sum(), "traded": (now - old).abs().sum(),
                 "orders": int(((now - old).abs() > 0.002).sum())})
t = pd.DataFrame(rows).set_index("day")
t["same_close"] = pd.read_pickle(SERIES)["default"].reindex(t.index).fillna(0)
t["next_open"] = t["same_close"] + t["open"] - t["same"]
t["next_close"] = t["same_close"] + t["close"] - t["same"]


def stats(r):
    e = (1 + r).cumprod()
    return {"CAGR %": (e.iloc[-1] ** (252 / len(r)) - 1) * 100, "max DD %": (e / e.cummax() - 1).min() * 100,
            **{y: ((1 + g).prod() - 1) * 100 for y, g in r.groupby(r.index.year)}}


table = pd.DataFrame({n: stats(t[n]) for n in ("same_close", "next_open", "next_close")}).T.round(1)
table.to_csv(OUT_CSV, index_label="fill")
print(table.to_string())
active = t[t["traded"] > 0.02]
print(f"days with trades a year {len(active) / len(t) * 252:.0f}, bought + sold a year {t['traded'].sum() / len(t) * 252:.0f}x "
      f"the account, orders on such a day: median {active['orders'].median():.0f}, most {active['orders'].max()}")
