"""Frozen rules carried from earlier tickers, run unchanged (never fitted to this ticker). $10k a trade, lab costs and
$10 filter. Rows: $ total / trades ($ a trade) by year.
  agree         10:00 gap follow + 20-day trend agree, 0.3 ADR stop (QBTS)
  agree|ma-up   the same on MA-up days only (ASTS stage run)
  or30/s        09:30-10:00 range break, stop at the other side (ASTS 2024-26)
  orb5/s        first 5-min bar break, stop at the other side (ASTS 2024-26)
  gapgo|ma-up   09:35 gap go to the close on MA-up days (QBTS, RGTI 2026 per-trade watch)
usage: frozen_rules.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
yr = f.day.dt.year.values
years = sorted(set(yr))
P = {k: lab.single(C, v) for k, v in var.items()}
up = f.st_ma.values == 1
g_ = ~np.isnan(P["gapfollow@10:00/s"]); t_ = ~np.isnan(P["trend20@10:00/c"])
agree = np.where(g_ & t_, P["mom@10:00/s"], np.nan)
rules = {"agree": agree, "agree|ma-up": np.where(up, agree, np.nan), "or30/s": P["or30/s"], "orb5/s": P["orb5/s"],
         "gapgo|ma-up": np.where(up, P["gapgo@09:35/c"], np.nan)}


def cell(x, m):
    v = x[m]; n = int(np.sum(~np.isnan(v))); s = np.nansum(v) * 100
    return f"{s / 1000:+.1f}k/{n} ({s / n:+.0f})" if n else "-"


print(f"=== {T} frozen rules: {len(f)} sessions {f.day.min():%Y-%m-%d}..{f.day.max():%Y-%m-%d}")
print(f"{'rule':<13}" + "".join(f"{y:>20}" for y in years) + f"{'total':>22}")
for k, x in rules.items():
    print(f"{k:<13}" + "".join(f"{cell(x, yr == y):>20}" for y in years) + f"{cell(x, np.ones(len(f), bool)):>22}")
