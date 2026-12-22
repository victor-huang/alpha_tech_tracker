"""Report for trend_day_check.py outputs: which features flag big trend days (size) and which say their direction.
usage: trend_day_report.py FOCUS_TICKER   (pools every trend_feat_*.csv; buckets are quintiles within each ticker)"""
import glob
import sys

import numpy as np
import pandas as pd

FOCUS = sys.argv[1].upper() if len(sys.argv) > 1 else "PLTR"
A = pd.concat([pd.read_csv(p, parse_dates=["day"]) for p in sorted(glob.glob("trend_feat_*.csv"))], ignore_index=True)
A["late"] = A.day.dt.year >= 2025
PRE = ["nr7", "inside", "rng_adr", "adr5_20", "atr_pct", "bbw_pctl", "rsi14", "ret5", "ret20", "d_ma20", "d_ma50",
       "above200", "prev_o2c", "prev_pos", "vol_r", "up_streak", "q_ret1", "q_d_ma20", "q_rng5", "earn", "gap", "absgap"]
EARLY = ["rv30", "or30_adr", "m10", "q10", "b1"]
SIZE_ONLY = {"nr7", "inside", "rng_adr", "adr5_20", "atr_pct", "bbw_pctl", "vol_r", "q_rng5", "earn", "absgap", "rv30", "or30_adr"}


def spear(a, b):
    m = a.notna() & b.notna()
    return a[m].rank().corr(b[m].rank()) if m.sum() > 30 else np.nan


def table(df, title):
    print(f"\n=== {title}: {len(df)} sessions, trend days {df.trend.sum()} ({df.trend.mean():.1%})")
    print("rank corr with |open->close| (size) and with open->close (direction), 2020-24 / 2025-26; "
          "top-quintile trend-day rate vs base; trend-day up share in bottom / top quintile")
    rows = []
    for k in PRE + EARLY:
        e, l_ = df[~df.late], df[df.late]
        r = dict(feature=k, when="10:00" if k in EARLY else "pre-open",
                 size_e=spear(e[k], e.o2c.abs()), size_l=spear(l_[k], l_.o2c.abs()),
                 dir_e=spear(e[k], e.o2c), dir_l=spear(l_[k], l_.o2c))
        if df[k].nunique() <= 2:
            hi = df[k] == 1; lo = df[k] == 0
        else:
            qt = df.groupby("ticker")[k].transform(lambda s: pd.qcut(s.rank(method="first"), 5, labels=False) if s.notna().sum() > 50 else np.nan)
            hi, lo = qt == 4, qt == 0
        r["trend_hi"] = df.trend[hi].mean(); r["n_hi"] = int(hi.sum())
        t = df[df.trend == 1]
        r["up_lo"] = (t.dir[lo.reindex(t.index)] > 0).mean(); r["up_hi"] = (t.dir[hi.reindex(t.index)] > 0).mean()
        rows.append(r)
    R = pd.DataFrame(rows).set_index("feature")
    pd.set_option("display.width", 220)
    print(R.round(2).to_string())
    return R


P = A[A.ticker == FOCUS]
table(P, FOCUS)
table(A, f"pooled {A.ticker.nunique()} tickers ({', '.join(sorted(A.ticker.unique()))})")

# what PLTR's biggest 2026 non-gap trend days looked like before the open
t26 = P[(P.day.dt.year == 2026) & (P.trend == 1) & (P.absgap <= 0.5)].copy()
cols = ["day", "o2c", "gap", "earn", "nr7", "inside", "rng_adr", "adr5_20", "bbw_pctl", "rsi14", "ret5", "d_ma20",
        "prev_o2c", "q_ret1", "rv30", "m10", "q10"]
print(f"\n=== {FOCUS} 2026 non-gap trend days ({len(t26)}), and the median of all {FOCUS} 2026 sessions")
med = P[P.day.dt.year == 2026][cols[1:]].median()
print(t26.sort_values("o2c", key=abs, ascending=False)[cols].round(2).to_string(index=False))
print("median all " + "  ".join(f"{k}={v:.2f}" for k, v in med.items()))
print(f"direction: m10 sign = close sign on {np.mean(np.sign(t26.m10) == np.sign(t26.o2c)):.0%} of them; "
      f"q10 sign = close sign on {np.mean(np.sign(t26.q10) == np.sign(t26.o2c)):.0%}; "
      f"10:00 -> close kept going the m10 way on {np.mean(np.sign(t26.m10) == np.sign(t26.r1000)):.0%}")

# tradeable checks: follow the 10:00 move to the close on days a size flag says 'big day', $10k, after cost
print("\n=== follow the 09:30-10:00 move from 10:00 to the close ($ at $10k after cost; per ticker summed), by flag")


def follow(df, mask, thr=0.0):
    m = mask & (df.m10.abs() > thr)
    pnl = (np.sign(df.m10) * df.r1000 - df.cost) * 100
    return pnl[m]


flags = {"every day": pd.Series(True, index=A.index),
         "rv30 >= 1.5 (heavy first 30 min)": A.rv30 >= 1.5,
         "rv30 >= 2.0": A.rv30 >= 2.0,
         "|m10| >= 0.5 ADR": A.m10.abs() >= 0.5,
         "rv30 >= 1.5 & |m10| >= 0.5": (A.rv30 >= 1.5) & (A.m10.abs() >= 0.5),
         "m10 and QQQ@10 agree, |m10| >= 0.3": (np.sign(A.m10) == np.sign(A.q10)) & (A.m10.abs() >= 0.3),
         "NR7 / inside yesterday": (A.nr7 == 1) | (A.inside == 1),
         "squeeze (bbw pctl <= 0.2)": A.bbw_pctl <= 0.2,
         "earnings reaction day": A.earn == 1}
rows = []
for nm, m in flags.items():
    for tk, grp in [(FOCUS, A.ticker == FOCUS), ("pooled", pd.Series(True, index=A.index))]:
        s = follow(A, m & grp)
        y = A.day[s.index].dt.year
        by = s.groupby(y).sum()
        rows.append(dict(flag=nm, set=tk, n=len(s), usd=s.sum(), per=s.mean(), yrs=f"{(by > 0).sum()}/{len(by)}",
                         y2026=s[y == 2026].sum(), pre2025=s[y < 2025].sum()))
print(pd.DataFrame(rows).set_index(["flag", "set"]).round(0).to_string())
