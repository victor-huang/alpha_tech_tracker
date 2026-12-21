"""The two QBTS 10:00 rules year by year, 2020 on, on the 10 fixed tickers (each from its first full year of bars).
gapfollow@10:00: gap > 0.16 ADR and the 09:30-10:00 move the same way -> trade that way at 10:00 (s = 0.3 ADR stop, c = to close)
trend20@10:00:   the 09:30-10:00 move's way when the prior close is on that side of its 20-day average
% of the position added up, net 15 bps a round trip; $ at $10k a trade = % x 100.
usage: rules_by_year.py [TICKER ...]"""
import os
import sys

os.environ["LAB_START"] = "2020-01-01"
sys.argv = [sys.argv[0], "X"] + sys.argv[1:]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

TICKERS = [a.upper() for a in sys.argv[2:]] or ["QBTS", "RGTI", "ASTS", "CIFR", "SMR", "SNDK", "APLD", "IREN", "OKLO", "BE"]
RULES = ["gapfollow@10:00/s", "gapfollow@10:00/c", "trend20@10:00/c", "trend20@10:00/s"]
rows = []
for t in TICKERS:
    lab.TICKER = t
    try:
        f, C, var = lab.build()
    except Exception as e:  # noqa: BLE001
        print(t, "failed", e); continue
    for r in RULES:
        x = lab.single(C, var[r])
        for y, v in pd.Series(x).groupby(f.day.dt.year.values):
            rows.append({"ticker": t, "rule": r, "year": y, "pct": np.nansum(v), "n": int(np.sum(~np.isnan(v))),
                         "win": np.nanmean(v > 0) if np.sum(~np.isnan(v)) else np.nan})
        print(t, r, "done", flush=True)
d = pd.DataFrame(rows)
d.to_pickle("rules_by_year.pkl")
pd.set_option("display.width", 220)
for r in RULES:
    p = d[d.rule == r].pivot(index="ticker", columns="year", values="pct").reindex(TICKERS)
    p["total"] = p.sum(1); p["pre-2026"] = p[[c for c in p.columns if isinstance(c, (int, np.integer)) and c < 2026]].sum(1)
    n = d[d.rule == r].groupby("year").n.sum()
    print(f"\n=== {r}: % added up by year")
    print(p.round(0).to_string())
    tot = d[d.rule == r].groupby("year").pct.sum()
    print("all tickers:", " ".join(f"{y}:{v:+.0f}% ({n[y]} tr, {v / n[y]:+.2f}%/tr)" for y, v in tot.items()))
    cells = d[(d.rule == r) & (d.n >= 10)]
    print(f"ticker-years with 10+ trades positive: {(cells.pct > 0).sum()} of {len(cells)}; "
          f"excl. 2026: {(cells[cells.year < 2026].pct > 0).sum()} of {(cells.year < 2026).sum()}")
