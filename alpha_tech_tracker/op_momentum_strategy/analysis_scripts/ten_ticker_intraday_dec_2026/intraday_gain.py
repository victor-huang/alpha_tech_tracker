"""Where a ticker's yearly gain comes from: overnight (prior close -> open) vs intraday (open -> close), intraday by time
of day, by month, by MA stage, by gap; then long time windows (entry bar -> exit bar) for the year, after cost.
usage: intraday_gain.py TICKER [YEAR]"""
import os
import sys

os.environ.setdefault("LAB_START", "2020-01-01")
T = sys.argv[1].upper(); Y = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
sys.argv = [sys.argv[0], T]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

f, C, var = lab.build()
R = lab.RAW
O, pc, adr = R["O"], R["pc"], R["adr"]
o0 = O[:, 0]
yr = f.day.dt.year.values
cost = f.cost.values if "cost" in f else np.full(len(f), 0.15)
lg = lambda a, b: np.log(a / b) * 100
on, intra = lg(o0, pc), lg(C[:, 77], o0)
print(f"=== {T}: overnight vs intraday, sum of log returns % (compounded total in brackets)")
for y in sorted(set(yr)):
    m = yr == y
    print(f"  {y}: total {on[m].sum() + intra[m].sum():+6.1f}% [{np.expm1((on[m].sum() + intra[m].sum()) / 100) * 100:+5.0f}%]"
          f"  overnight {on[m].sum():+6.1f}%  intraday {intra[m].sum():+6.1f}%  (09:30 open -> 16:00 close)  days {m.sum()}")

m = yr == Y; d = f[m].reset_index(drop=True); Cy, oy = C[m], o0[m]
cuts = [("open", None), ("09:35", 0), ("10:00", 5), ("10:30", 11), ("11:30", 23), ("12:30", 35), ("13:30", 47),
        ("14:30", 59), ("15:00", 65), ("15:30", 71), ("16:00", 77)]
px = lambda b: oy if b is None else Cy[:, b]
print(f"\n-- {Y} intraday by time of day: sum of log returns %, share of days up, avg |move| %")
for (a, ba), (b, bb) in zip(cuts[:-1], cuts[1:]):
    r = lg(px(bb), px(ba))
    print(f"  {a}-{b}  sum {r.sum():+6.1f}%  up {np.mean(r > 0):.0%}  avg|r| {np.abs(r).mean():.2f}%")
r_on = on[m]; r_in = intra[m]
print(f"\n-- {Y} by month: overnight / intraday sum %")
mo = d.day.dt.month.values
print("  " + "  ".join(f"{k:2d}: {r_on[mo == k].sum():+5.1f}/{r_in[mo == k].sum():+5.1f}" for k in sorted(set(mo))))
print(f"\n-- {Y} by MA stage and gap (intraday sum %, days, avg)")
for nm, g in (("ma-up", d.st_ma == 1), ("ma-cons", d.st_ma == 0), ("ma-down", d.st_ma == -1),
              ("gap up >0.25 ADR", d.gap > 0.25), ("gap flat", d.gap.abs() <= 0.25), ("gap down <-0.25 ADR", d.gap < -0.25),
              ("first bar up", Cy[:, 0] > oy), ("first bar down", Cy[:, 0] <= oy),
              ("QQQ up at 10:00", (R["QC"][m][:, 5] > R["QO"][m])), ("QQQ down at 10:00", (R["QC"][m][:, 5] <= R["QO"][m]))):
    g = np.asarray(g)
    print(f"  {nm:22s} {r_in[g].sum():+6.1f}%  days {g.sum():3d}  avg {r_in[g].mean():+.2f}%  09:35->close avg {lg(Cy[g, 77], Cy[g, 0]).mean():+.2f}%")
print(f"\n-- {Y} long windows, entry bar close -> exit bar close, every day, after cost ($ at $10k)")
bars = [b for _, b in cuts[1:]]
rows = []
for i, a in enumerate(bars[:-1]):
    for b in bars[i + 1:]:
        for y in sorted(set(yr)):
            mm = yr == y
            pnl = ((C[mm, b] / C[mm, a] - 1) * 100 - cost[mm]) * 100
            rows.append(dict(win=f"{cuts[1 + bars.index(a)][0]}->{cuts[1 + bars.index(b)][0]}", year=y, usd=pnl.sum()))
w = pd.DataFrame(rows).pivot(index="win", columns="year", values="usd")
w["yrs+"] = (w[[c for c in w.columns if c != Y]] > 0).sum(1)
print((w.sort_values(Y, ascending=False) / 1e3).round(1).assign(**{"yrs+": w.sort_values(Y, ascending=False)["yrs+"]}).head(15).to_string())
