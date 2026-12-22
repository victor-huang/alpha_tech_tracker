"""Conditional long rules (no stop, to the close unless noted), chosen on 2026, shown on every year. $10k a trade, after
cost. Conditions use only what is known at the entry bar. usage: long_filters.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper(); sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
R = lab.RAW; O, QO, QC, adr, vw = R["O"], R["QO"], R["QC"], R["adr"], R["vw"]
o0 = O[:, 0]; yr = f.day.dt.year.values; years = sorted(set(yr)); n = len(f)
cost = f.cost.values
gap = f.gap.values; up = f.st_ma.values == 1; down = f.st_ma.values == -1
fb = C[:, 0] > o0                                  # first 5-min bar up
s10 = C[:, 5] > o0; q10 = QC[:, 5] > QO            # stock / QQQ up at 10:00
q35 = QC[:, 0] > QO
pnl = lambda a, b: ((C[:, b] / C[:, a] - 1) * 100 - cost) * 100
P35, P10, P1530, P1500 = pnl(0, 77), pnl(5, 77), pnl(71, 77), pnl(65, 77)
day_up_1500 = C[:, 65] > o0
day_up_1530 = C[:, 71] > o0
rules = {
    "buy every day 09:35": (P35, np.ones(n, bool)),
    "MA-up days 09:35": (P35, up),
    "gap up > 0.25 ADR 09:35": (P35, gap > 0.25),
    "gap down < -0.25 ADR 09:35": (P35, gap < -0.25),
    "|gap| > 0.25 ADR 09:35": (P35, np.abs(gap) > 0.25),
    "|gap| > 0.5 ADR 09:35": (P35, np.abs(gap) > 0.5),
    "first bar up 09:35": (P35, fb),
    "first bar up & QQQ bar up 09:35": (P35, fb & q35),
    "MA-up & first bar up 09:35": (P35, up & fb),
    "MA-up & |gap| > 0.25 09:35": (P35, up & (np.abs(gap) > 0.25)),
    "gap up > 0.25 & first bar up 09:35": (P35, (gap > 0.25) & fb),
    "QQQ up at 10:00 -> buy 10:00": (P10, q10),
    "stock & QQQ up at 10:00 -> 10:00": (P10, q10 & s10),
    "MA-up & stock & QQQ up 10:00": (P10, up & q10 & s10),
    "stock above VWAP 10:00 & QQQ up": (P10, (C[:, 5] > vw[:, 5]) & q10),
    "day up at 15:00 -> buy 15:00": (P1500, day_up_1500),
    "day up at 15:30 -> buy 15:30": (P1530, day_up_1530),
    "MA-up & day up 15:30 -> 15:30": (P1530, up & day_up_1530),
}
print(f"=== {T}: conditional long rules, $k by year (trades), $10k a trade after cost; sorted by 2026")
rows = []
for nm, (p, m) in rules.items():
    x = np.where(m, p, np.nan)
    r = {"rule": nm}
    for y in years:
        mm = (yr == y) & m
        r[y] = np.nansum(x[yr == y]) / 1e3; r[f"n{y}"] = mm.sum()
    t = x[~np.isnan(x)]
    r["pre"] = sum(r[y] for y in years if y != 2026); r["yrs+"] = sum(r[y] > 0 for y in years if y != 2026)
    r["$/tr26"] = r[2026] * 1e3 / max(r["n2026"], 1)
    rows.append(r)
d = pd.DataFrame(rows).sort_values(2026, ascending=False)
show = d[["rule"] + years + ["pre", "yrs+", "n2026", "$/tr26"]]
print(show.round(1).to_string(index=False))
