"""First-bar-up buy + gap-down buy, both 09:35 -> close, $10k a trade after cost. On a day both fire the trades are
identical: 'one trade a day' takes $10k, 'both trade' $20k. usage: crwd_combo.py [TICKER]"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = (sys.argv[1] if len(sys.argv) > 1 else "CRWD").upper(); sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
o0 = lab.RAW["O"][:, 0]; day = f.day; yr = day.dt.year.values; years = sorted(set(yr)); cost = f.cost.values
P = ((C[:, 77] / C[:, 0] - 1) * 100 - cost) * 100
FB = C[:, 0] > o0; GD = f.gap.values < -0.5
both = FB & GD
last = np.asarray(day >= day.iloc[-1] - pd.Timedelta(days=91))
print(f"=== {T}: {len(f)} sessions {day.iloc[0].date()}..{day.iloc[-1].date()}; first bar up {FB.sum()}, gap down {GD.sum()},"
      f" both {both.sum()}")
print("  cells: $ / trades by year " + " ".join(map(str, years)))


def show(nm, x, k):
    cum = np.cumsum(x); dd = (cum - np.maximum.accumulate(cum)).min()
    cells = " ".join(f"{x[yr == y].sum() / 1e3:+5.1f}k/{k[yr == y].sum():<3d}" for y in years)
    pos = sum(x[yr == y].sum() > 0 for y in years)
    tr = x[k > 0] / k[k > 0]
    print(f"  {nm:28s} {cells} | {x.sum() / 1e3:+6.1f}k {k.sum():4d} {x.sum() / k.sum():+5.0f}/tr win {np.mean(tr > 0):.0%}"
          f" yrs+ {pos}/{len(years)} dd {dd / 1e3:+.1f}k last3m {x[last].sum() / 1e3:+.1f}k/{k[last].sum()}")
    return x


z = np.zeros(len(f))
show("first-bar-up buy", np.where(FB, P, 0), FB.astype(int))
show("gap-down buy", np.where(GD, P, 0), GD.astype(int))
show("  overlap days only", np.where(both, P, 0), both.astype(int))
one = show("combo: one trade a day", np.where(FB | GD, P, 0), (FB | GD).astype(int))
two = show("combo: both trade", np.where(FB, P, 0) + np.where(GD, P, 0), FB.astype(int) + GD.astype(int))
for nm, x in (("one trade a day", one), ("both trade", two)):
    m = pd.Series(x, index=day.values).resample("M").sum() / 1e3
    g = pd.DataFrame({"y": m.index.year, "m": m.index.month, "v": m.values}).pivot(index="y", columns="m", values="v")
    g["Year"] = g.sum(1)
    print(f"\n-- {nm}, by month ($k); months positive {(m > 0).sum()}/{(m != 0).sum()}")
    print(g.round(1).to_string())
