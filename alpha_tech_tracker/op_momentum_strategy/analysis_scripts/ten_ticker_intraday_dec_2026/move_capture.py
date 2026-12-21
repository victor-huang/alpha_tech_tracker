"""How much of a ticker's intraday move a rule catches in one year. $10k a trade, after costs, $10 filter (lab defaults).

Available move per session ($ at $10k, hindsight, not tradable):
  range   high - low of the day (% of the low)
  leg     the best single trade with perfect timing: the largest rise from a low, or fall from a high, on 5-min highs/lows
  o2c     |open -> close| (perfect direction, held all day)
Rules: gap fade (BE's lead), the 2026-picked top 3 (in-sample), the oracle (best of the 80 variants each day, hindsight).
usage: move_capture.py TICKER [YEAR]"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper()
Y = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
m = (f.day.dt.year == Y).values
P = {k: lab.single(C, v) for k, v in var.items()}
F = f[m].copy()
mon = F.day.dt.month.values
gf = P["gapfade@09:35/c"][m] * 100
top3 = ["posfade@10:30/c", "posfade@14:00/s", "fade@13:00/c"] if T == "BE" else []
t3 = np.nansum(np.column_stack([P[k][m] for k in top3]), 1) * 100 if top3 else np.zeros(m.sum())
allv = np.column_stack([P[k][m] for k in P]) * 100
oracle = np.nanmax(np.where(np.isnan(allv), -np.inf, allv), 1)
oracle = np.maximum(oracle, 0)  # the oracle may also stay out
o935 = np.abs(C[m, 77] / C[m, 0] - 1) * 1e4 - F.cost.values * 100  # perfect direction from 09:35, after cost

F["range$"] = F.rng * 100; F["leg$"] = F.leg * 100; F["o2c$"] = F.o2c.abs() * 100
F["o935$"] = o935; F["gapfade$"] = np.nan_to_num(gf); F["gf_n"] = ~np.isnan(gf)
F["top3$"] = t3; F["oracle$"] = oracle; F["big_gap"] = np.abs(F.gap) > 0.5
F["mon"] = mon

print(f"=== {T} {Y}: {m.sum()} sessions, median price ${F.px.median():.0f}, avg ADR {F.adr_pct.mean():.1f}%; "
      f"$ at $10k a trade")
print("\n-- move available per session (average %) and what was caught ($ total)")
g = F.groupby("mon")
tab = pd.DataFrame({
    "days": g.size(),
    "range%": g.rng.mean().round(1), "leg%": g.leg.mean().round(1), "|o2c|%": g.o2c.apply(lambda x: x.abs().mean()).round(1),
    "|gap|%": g.apply(lambda d: (d.gap.abs() * d.adr_pct).mean()).round(1),
    "leg $": g["leg$"].sum().round(0), "o2c $": g["o2c$"].sum().round(0),
    "oracle $": g["oracle$"].sum().round(0), "top3 $ (in-sample)": g["top3$"].sum().round(0),
    "gapfade $": g["gapfade$"].sum().round(0), "gapfade n": g.gf_n.sum(),
})
tot = tab.sum()
for c_ in ("range%", "leg%", "|o2c|%", "|gap|%"):
    tot[c_] = round(F[{"range%": "rng", "leg%": "leg"}.get(c_, "rng")].mean(), 1) if c_ in ("range%", "leg%") else tot[c_]
tot["|o2c|%"] = round(F.o2c.abs().mean(), 1); tot["|gap|%"] = round((F.gap.abs() * F.adr_pct).mean(), 1)
tab.loc["year"] = tot
pd.set_option("display.width", 250)
print(tab.to_string())

L, O, OR = F["leg$"].sum(), F["o2c$"].sum(), F["oracle$"].sum()
print("\n-- share of the available move caught (P&L / hindsight move)")
for nm, v in (("oracle: best of 80 variants each day (hindsight)", OR), ("perfect direction 09:35 -> close, after cost", F["o935$"].sum()),
              ("top 3 picked on 2026 (in-sample)", F["top3$"].sum()), ("gap fade 09:35 (BE's lead)", F["gapfade$"].sum())):
    print(f"   {nm:<52} {v:+10,.0f} $   {v / L * 100:5.1f}% of best legs   {v / O * 100:5.1f}% of |open->close|")

print("\n-- where the move is: big-gap days (|gap| > 0.5 ADR, gap fade trades) vs the rest")
for nm, d in (("big-gap days", F[F.big_gap]), ("other days", F[~F.big_gap])):
    print(f"   {nm:<13} {len(d):3d} days  leg ${d['leg$'].sum():9,.0f} ({d['leg$'].sum() / L * 100:4.1f}% of the year's)  "
          f"avg leg {d.leg.mean():4.1f}%  gap fade ${d['gapfade$'].sum():+8,.0f}  oracle ${d['oracle$'].sum():9,.0f}")
d = F[F.big_gap]
fill = -np.sign(d.gap.values) * d.o2c.values
print(f"   on big-gap days the open -> close went against the gap {np.mean(fill > 0) * 100:.0f}% of the time; "
      f"gap fade won {np.mean(d['gapfade$'] > 0) * 100:.0f}%, avg win ${d['gapfade$'][d['gapfade$'] > 0].mean():+.0f}, "
      f"avg loss ${d['gapfade$'][d['gapfade$'] < 0].mean():+.0f}")
print("   gap up vs gap down: " + "  ".join(
    f"{nm} {len(x)} days, gap fade ${x['gapfade$'].sum():+,.0f} ({x['gapfade$'].mean():+.0f}/trade)"
    for nm, x in (("gap up", d[d.gap > 0]), ("gap down", d[d.gap < 0]))))

print("\n-- biggest leg days and what gap fade did")
cols = ["day", "gap", "o2c", "rng", "leg", "gapfade$", "oracle$"]
big = F.sort_values("leg", ascending=False).head(12)[cols].copy()
big["day"] = big.day.dt.strftime("%m-%d"); big["gap"] = big.gap.round(2)
print(big.round(1).to_string(index=False))
F.to_csv(f"move_capture_{T}_{Y}.csv", index=False)
