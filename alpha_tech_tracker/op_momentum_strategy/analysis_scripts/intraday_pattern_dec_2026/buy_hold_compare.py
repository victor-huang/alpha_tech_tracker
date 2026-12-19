"""SNDK / CRWV: the drive + 10:00 gap follow plans against buy and hold over the same sessions.  Reads drive_gap_combo.pkl
(run drive_gap_combo.py first) and the split-adjusted daily bars from pnl_period_chart.daily().
Buy and hold two ways: $10k bought at the first session's open and held (compounds), and $10k held long, reset to $10k each
day (the plans' size, not compounded).  By period with the largest drop.  Output: buy_hold_compare_out.txt.
usage: buy_hold_compare.py"""
import pandas as pd

import pnl_period_chart as pc

PERIODS = {"2025": ("2025-01-01", "2025-12-31"), "26H1": ("2026-01-01", "2026-06-30"), "26H2": ("2026-07-01", "2026-12-31"),
           "last 3m": ("2026-09-18", "2026-12-31")}


def row(t, name, s):
    cum = s.cumsum()
    return dict(ticker=t, plan=name, total=s.sum(), **{k: s[a:b].sum() for k, (a, b) in PERIODS.items()},
                max_drop=(cum - cum.cummax()).min())


rows, both = [], {}
r = pc.r
for t in ["SNDK", "CRWV"]:
    x = r[r.ticker == t]
    days = sorted(x.day.unique())
    d = pc.daily(t)
    d = d[(d.index >= days[0]) & (d.index <= days[-1])]
    eq = 10000 * d.Close / d.Open.iloc[0]
    ret = d.Close.pct_change(); ret.iloc[0] = d.Close.iloc[0] / d.Open.iloc[0] - 1
    series = {"buy & hold $10k (compounds)": eq.diff().fillna(eq.iloc[0] - 10000), "held long $10k a day": ret * 10000}
    for p in ["drive", "gap", "handover", "sleeves"]:
        series[pc.PLANS[p]] = x[x.plan == p].groupby("day").pnl.sum()
    for name, s in series.items():
        rows.append(row(t, name, s)); both.setdefault(name, []).append(s)
    print(f"{t}: {days[0].date()} .. {days[-1].date()}, open {d.Open.iloc[0]:.2f} -> close {d.Close.iloc[-1]:.2f} "
          f"({(d.Close.iloc[-1] / d.Open.iloc[0] - 1) * 100:+.0f}%), peak close {d.Close.max():.2f} on {d.Close.idxmax().date()}, "
          f"close vs peak {(d.Close.iloc[-1] / d.Close.max() - 1) * 100:.0f}%")
for name, ss in both.items():
    rows.append(row("both", name, pd.concat(ss, axis=1).fillna(0).sum(axis=1)))
pd.set_option("display.width", 200)
print(pd.DataFrame(rows).set_index(["ticker", "plan"]).round(0).to_string())
