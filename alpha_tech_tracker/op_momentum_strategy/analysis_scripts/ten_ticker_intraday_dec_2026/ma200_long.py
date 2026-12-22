"""Long rules split by the prior close vs its 200-session average (prior closes only; the first 200 sessions have no
MA200 and are not traded). $10k a trade, after cost. usage: ma200_long.py TICKER"""
import os
import sys

os.environ.setdefault("LAB_START", "2019-01-01")
T = sys.argv[1].upper(); sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
R = lab.RAW; O, adr = R["O"], R["adr"]
o0 = O[:, 0]; yr = f.day.dt.year.values; n = len(f); cost = f.cost.values
close = pd.Series(C[:, 77])
ma200 = close.rolling(200).mean().shift(1).values          # through the prior session
pcl = close.shift(1).values
a200 = pcl > ma200; b200 = pcl < ma200; known = ~np.isnan(ma200)
keep = known & (yr >= 2020)
years = sorted(set(yr[keep]))
gap = f.gap.values; fb = C[:, 0] > o0
P35 = ((C[:, 77] / C[:, 0] - 1) * 100 - cost) * 100
PB = lab.single(C, var["gapfade@09:35/c"]) * 100           # gap fade; long side = gap down
gd = gap < -0.5
rules = {"buy every day": np.ones(n, bool), "first bar up": fb, "gap-down buy (> 0.5 ADR)": gd,
         "|gap| > 0.25 ADR": np.abs(gap) > 0.25, "MA-up stage (20/50)": f.st_ma.values == 1}
print(f"=== {T}: long 09:35 -> close, $k by year (trades); MA200 from prior closes; sessions with MA200 known, 2020+")
print(f"   days above MA200 by year: " + " ".join(f"{y}:{np.mean(a200[keep & (yr == y)]):.0%}" for y in years))
for nm, m in rules.items():
    p = PB if "gap-down" in nm else P35
    for tag, g in (("all", np.ones(n, bool)), ("> MA200", a200), ("< MA200", b200)):
        mm = m & g & keep
        x = np.where(mm, p, np.nan); t = x[~np.isnan(x)]
        cells = " ".join(f"{np.nansum(x[yr == y]) / 1e3:+5.1f}k/{mm[yr == y].sum():<3d}" for y in years)
        pos = sum(np.nansum(x[yr == y]) > 0 for y in years if mm[yr == y].sum())
        ny = sum(1 for y in years if mm[yr == y].sum())
        cum = np.cumsum(np.nan_to_num(x)); dd = (cum - np.maximum.accumulate(cum)).min()
        print(f"  {nm:26s} {tag:8s} {cells} | {t.sum() / 1e3:+6.1f}k {len(t):4d} {t.mean() if len(t) else 0:+5.0f}/tr yrs+ {pos}/{ny} dd {dd / 1e3:+.1f}k")
