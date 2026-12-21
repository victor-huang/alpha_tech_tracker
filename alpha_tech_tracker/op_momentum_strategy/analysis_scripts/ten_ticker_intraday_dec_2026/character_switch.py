"""Switch on the stock's recent character instead of the rules' recent P&L. $10k a trade, after costs, $10 filter.

Character measures (each session, from the previous LOOK sessions only):
  cont   share of sessions where the 10:00 close continued the 09:30-10:00 direction to the close
  fill   share of big-gap sessions (|gap| > 0.5 ADR) where the open -> close went against the gap
Question 1: does the character persist? correlation of each month's measure with the next month's.
Question 2: switch: cont > HI -> follow the 30-min move at 10:00 (mom@10:00/s); cont < LO -> fade it (fade@10:00/s);
            fill > 0.5 -> gap fade at 09:35; fill < 0.5 -> gap go at 09:35 (both to the close, big gaps only).
usage: character_switch.py TICKER [LOOK]"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
LOOK = int(sys.argv[2]) if len(sys.argv) > 2 else 60
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

HI, LO = 0.52, 0.48
f, C, var = lab.build()
n = len(f)
o0 = C[:, 77] / (1 + f.o2c.values / 100)
yr = f.day.dt.year.values
years = sorted(set(yr))
cont = (np.sign(C[:, 5] - o0) == np.sign(C[:, 77] - C[:, 5])).astype(float)
big = np.abs(f.gap.values) > 0.5
fill = np.where(big, (np.sign(C[:, 77] - o0) == -np.sign(f.gap.values)).astype(float), np.nan)
rc = pd.Series(cont).rolling(LOOK, min_periods=LOOK).mean().shift(1).values
rf = pd.Series(fill).rolling(LOOK * 3, min_periods=15).mean().shift(1).values  # gaps are rarer: 3x the window

mon = f.day.dt.to_period("M").values
M = pd.DataFrame({"m": mon, "cont": cont, "fill": fill}).groupby("m").mean()
print(f"=== {T}: {n} sessions; look-back {LOOK} sessions (gap fill {LOOK * 3})")
print(f"-- Q1: does the character persist? month vs next month: cont corr {M.cont.autocorr():+.2f}, "
      f"gap fill corr {M.fill.autocorr():+.2f}; overall cont {np.mean(cont) * 100:.0f}%, fill {np.nanmean(fill) * 100:.0f}%")

P = {k: lab.single(C, v) * 100 for k, v in var.items()}
mom, fade = P["mom@10:00/s"], P["fade@10:00/s"]
gf, gg = P["gapfade@09:35/c"], np.where(big, P["gapgo@09:35/c"], np.nan)
sw30 = np.where(rc > HI, mom, np.where(rc < LO, fade, np.nan))
swg = np.where(rf > 0.5, gf, np.where(rf < 0.5, gg, np.nan))
rows = {"10:00 follow, always": mom, "10:00 fade, always": fade, "10:00 switch on cont": sw30,
        "gap fade, always": gf, "gap go, always (big gaps)": gg, "gap switch on fill": swg}
print("-- Q2: $ by year (trades); switch rows use only the earlier sessions")
for k, x in rows.items():
    v = [np.nansum(x[yr == y]) for y in years]; t = [int(np.sum(~np.isnan(x[yr == y]))) for y in years]
    print(f"   {k:<28}" + "".join(f"{y}: {a / 1000:+5.1f}k ({b:3d})  " for y, a, b in zip(years, v, t)) +
          f"total {sum(v) / 1000:+.1f}k, {np.nansum(x) / max(1, np.sum(~np.isnan(x))):+.0f}/tr")
on = ~np.isnan(rc)
for nm, msk in (("cont > 52%", rc > HI), ("cont < 48%", rc < LO), ("in between", (rc >= LO) & (rc <= HI))):
    print(f"   when trailing {nm:<11}: {msk.sum():4d} sessions, next-session continuation {np.mean(cont[msk & on]) * 100:4.1f}%")
