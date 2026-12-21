"""Prior-big-day fade check: thresholds, MA stage, long vs short, by year; gap fade overlap; last 3 months.
Rule: yesterday open->close beyond X ADR -> at the 09:35 bar's close trade against it, hold to close. $10k a trade.
usage: prevbig_check.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
R = lab.RAW
O, adr = R["O"], R["adr"]
n = len(f)
yr = f.day.dt.year.values
years = sorted(set(yr))
st = f.st_ma.values
po2c = np.r_[np.nan, (C[:-1, 77] - O[:-1, 0]) / adr[:-1]]


def run(S):
    return lab.single(C, (np.zeros(n, int), np.nan_to_num(S).astype(int), np.full(n, 77))) * 100


def line(name, x):
    cells = []
    for y in years:
        m = (yr == y) & ~np.isnan(x)
        cells.append(f"{np.nansum(x[m]) / 1e3:+5.1f}k/{m.sum():<3d}")
    t = x[~np.isnan(x)]
    cum = np.nancumsum(np.nan_to_num(x)); dd = (cum - np.maximum.accumulate(cum)).min()
    tst = t.mean() / t.std() * np.sqrt(len(t)) if len(t) > 2 else np.nan
    pos = sum(np.nansum(x[yr == y]) > 0 for y in years if (~np.isnan(x[yr == y])).sum())
    print(f"  {name:28s} " + " ".join(cells) + f" | {t.sum() / 1e3:+6.1f}k {len(t):4d} {t.mean():+5.0f}/tr win {np.mean(t > 0):.0%}"
          f" t {tst:+.1f} dd {dd / 1e3:+.1f}k yrs+ {pos}")


print(f"=== {T}: {n} sessions {f.day.iloc[0].date()}..{f.day.iloc[-1].date()}   cells: $ / trades by year " + " ".join(map(str, years)))
for th in (0.6, 0.8, 1.0, 1.2):
    x = run(-np.sign(po2c) * (np.abs(po2c) > th))
    print(f"-- threshold {th} ADR")
    for nm, m in (("all", np.ones(n, bool)), ("ma-up", st == 1), ("ma-cons", st == 0), ("ma-down", st == -1)):
        line(f"fade|{nm}", np.where(m, x, np.nan))
    if th == 0.8:
        d = st == -1
        line("fade|ma-down long (big down day)", np.where(d & (po2c < 0), x, np.nan))
        line("fade|ma-down short (big up day)", np.where(d & (po2c > 0), x, np.nan))
        PB = np.where(d, x, np.nan)
        GF = np.where(d, lab.single(C, var["gapfade@09:35/c"]) * 100, np.nan)
        GA = lab.single(C, var["gapfade@09:35/c"]) * 100
        both = ~np.isnan(PB) & ~np.isnan(GF)
        print(f"  overlap with gapfade|ma-down: {both.sum()} of {(~np.isnan(PB)).sum()} prevbig trades;"
              f" same side {np.mean(np.sign(PB[both]) == np.sign(GF[both])) if both.any() else 0:.0%} of P&L sign")
        line("gapfade|ma-down", GF)
        line("gapfade|all", GA)
        line("prevbig|down + gapfade|all", np.where(~np.isnan(PB), PB, GA))
        last = f.day >= f.day.iloc[-1] - pd.Timedelta(days=91)
        for nm, x2 in (("prevbig|ma-down", PB), ("gapfade|all", GA)):
            t = x2[last.values & ~np.isnan(x2)]
            print(f"  last 3 months {nm:18s} {t.sum() / 1e3:+.1f}k / {len(t)} trades")
        print(f"  MA-down share of sessions by year: " + " ".join(f"{y}:{np.mean(st[yr == y] == -1):.0%}" for y in years))
