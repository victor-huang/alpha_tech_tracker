"""Summarise the per-ticker pattern runs over a ticker list (pattern_persistence pickles, both pools), aiming at rules
that make a lot per trade and hold out of sample.
  A  frozen rules from earlier tickers, unchanged (no fitting on these tickers)
  B  per ticker: rules picked on 2020-2025 (20+ trades, positive in >= 70% of years, >= +$60 a trade), run on 2026;
     and rules picked on 2026 (10+ trades, >= +$100 a trade), run on 2020-2025
  C  cross-ticker: each rule's $/trade and share of tickers positive, pick half the tickers -> test the other half
usage: spx_scan.py T1 T2 ...  (pickles persistence_<T>.pkl / persistence_<T>_long.pkl in this folder)"""
import sys

import numpy as np
import pandas as pd

TK = [t.upper() for t in sys.argv[1:]]
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 30)


def load(t):
    out = {}
    for suf in ("", "_long"):
        d = pd.read_pickle(f"persistence_{t}{suf}.pkl")
        day = pd.to_datetime(d["day"])
        for i, n in enumerate(d["names"]):
            k = n + (" [L]" if suf else "")
            out[k] = pd.Series(d["X"][:, i], index=day).dropna()
    return out


def fmt(s):
    return f"{s.sum() / 1e3:+.1f}k/{len(s)} ({s.mean():+.0f})" if len(s) else ""


DATA = {t: load(t) for t in TK}
ALL = {}
for t in TK:
    for k, s in DATA[t].items():
        ALL.setdefault(k, {})[t] = s

# ---- A: frozen rules
print("=== A: rules from the earlier tickers, unchanged ($ total / trades ($/trade), 2020-26, $10k a trade)")
FROZEN = {"agree@10:00 (QBTS)": "agree@10:00/s|all", "gap fade (BE)": "gapfade@09:35/c|all",
          "gap-down buy (PLTR)": "gapfade@09:35/c|all [L]", "prior-big fade|MA-down (ALAB)": "prevbig-fade@09:35/c|ma-down",
          "weak-close buy|MA-down (ALAB)": "prevweak-buy@09:35/c|ma-down [L]", "weak-close buy|all": "prevweak-buy@09:35/c|all [L]"}
rows = []
for t in TK:
    D = DATA[t]; r = {"ticker": t}
    for nm, k in FROZEN.items():
        r[nm] = fmt(D.get(k, pd.Series(dtype=float)))
    gl, dr = D.get("gapfade@09:35/c|all [L]"), D.get("drive@09:35/c|all [L]")  # long pool: buy side only
    r["bounce (CRWD)"] = fmt(gl[gl.index.isin(dr.index)]) if gl is not None and dr is not None else ""
    rows.append(r)
print(pd.DataFrame(rows).set_index("ticker").to_string())
tot = {}
for nm, k in list(FROZEN.items()):
    ss = [DATA[t][k] for t in TK if k in DATA[t]]
    if ss:
        s = pd.concat(ss); tot[nm] = (s.sum(), len(s), s.mean(), sum(x.sum() > 0 for x in ss), len(ss),
                                      s[s.index.year == 2026].sum())
print("\n   pooled over the tickers: $ total, trades, $/trade, tickers positive, 2026 $")
for nm, (a, n, m, p, q, y) in tot.items():
    print(f"   {nm:32s} {a / 1e3:+8.1f}k {n:6d} {m:+6.0f}  {p}/{q}  2026 {y / 1e3:+.1f}k")


# ---- B: per ticker, high $/trade picks out of sample
def yrs_pos(s):
    y = s.groupby(s.index.year).sum()
    return (y > 0).mean() if len(y) else 0


print("\n=== B1: per ticker, picked on 2020-2025 (20+ trades, positive in >= 70% of years, >= +$60 a trade), run on 2026")
rows = []
for t in TK:
    picks = []
    for k, s in DATA[t].items():
        e = s[s.index.year <= 2025]
        if len(e) >= 20 and e.mean() >= 60 and yrs_pos(e) >= 0.7:
            picks.append((k, e.mean(), len(e), s[s.index.year == 2026]))
    picks.sort(key=lambda x: -x[1])
    oos = pd.concat([p[3] for p in picks]) if picks else pd.Series(dtype=float)
    rows.append(dict(ticker=t, n_picks=len(picks), fit_per=np.mean([p[1] for p in picks]) if picks else np.nan,
                     oos_2026=fmt(oos), top=", ".join(f"{p[0]} ({p[1]:+.0f}->{p[3].mean():+.0f}/{len(p[3])})" for p in picks[:3])))
B1 = pd.DataFrame(rows).set_index("ticker"); print(B1.to_string())

print("\n=== B2: per ticker, picked on 2026 (10+ trades, >= +$100 a trade), run on 2020-2025")
rows = []
allo = []
for t in TK:
    picks = []
    for k, s in DATA[t].items():
        l_ = s[s.index.year == 2026]; e = s[s.index.year <= 2025]
        if len(l_) >= 10 and l_.mean() >= 100:
            picks.append((k, l_.mean(), len(l_), e))
    picks.sort(key=lambda x: -x[1])
    oos = pd.concat([p[3] for p in picks]) if picks else pd.Series(dtype=float)
    allo.append(oos)
    rows.append(dict(ticker=t, n_picks=len(picks), fit_per=np.mean([p[1] for p in picks]) if picks else np.nan,
                     oos_2020_25=fmt(oos), top=", ".join(f"{p[0]} ({p[1]:+.0f}->{p[3].mean():+.0f}/{len(p[3])})" for p in picks[:3])))
print(pd.DataFrame(rows).set_index("ticker").to_string())

# ---- C: cross-ticker rules
print("\n=== C: rules across tickers (2020-26): pooled $/trade, tickers positive; split the tickers in two halves "
      "(alphabetical odd / even): pick on one half, show the other")
rows = []
half = {t: i % 2 for i, t in enumerate(sorted(TK))}
for k, per in ALL.items():
    if len(per) < len(TK) * 0.8:
        continue
    s = pd.concat(per.values())
    if len(s) < 100:
        continue
    a = pd.concat([v for t, v in per.items() if half[t] == 0]); b = pd.concat([v for t, v in per.items() if half[t] == 1])
    rows.append(dict(rule=k, n=len(s), usd=s.sum(), per=s.mean(), tk_pos=np.mean([v.sum() > 0 for v in per.values()]),
                     per_a=a.mean(), per_b=b.mean(), n_a=len(a), n_b=len(b),
                     per_26=s[s.index.year == 2026].mean(), per_early=s[s.index.year <= 2025].mean(),
                     yrs=f"{(s.groupby(s.index.year).sum() > 0).sum()}/{s.index.year.nunique()}"))
C = pd.DataFrame(rows).set_index("rule")
print("-- top 25 by pooled $/trade (100+ trades)")
print(C.sort_values("per", ascending=False).head(25).round(2).to_string())
print("\n-- top 10 picked on half A ($/trade), shown on half B")
print(C.sort_values("per_a", ascending=False).head(10)[["per_a", "n_a", "per_b", "n_b", "tk_pos", "per_26"]].round(1).to_string())
print("\n-- top 10 picked on half B, shown on half A")
print(C.sort_values("per_b", ascending=False).head(10)[["per_b", "n_b", "per_a", "n_a", "tk_pos", "per_26"]].round(1).to_string())
C.to_csv("spx_scan_rules.csv")
