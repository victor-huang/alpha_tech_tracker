"""Can the 09:35 drive and the 10:00 gap follow be combined on SNDK and CRWV?  2025-01 .. END, fresh SIP 5-min bars
(fetch_bars), SNDK split-adjusted.  $10k a trade, 10 bps RT per trade, not compounded.

drive:  first bar's direction at the 09:35 close, stop 0.3 ADR on a 5-min close; SNDK exit at the close, CRWV 0.4 ADR trail.
gap:    at the 10:00 close, the 09:30-10:00 direction when the gap went the same way by > 0.16 ADR; stop 0.3 ADR, exit at the close.
strong: gap with the 30-min move > 0.4 ADR.

Plans (per ticker):
  drive / gap / strong        each alone
  sleeves                     drive and gap as two separate $10k trades (up to $20k a ticker)
  handover                    one $10k slot: drive at 09:35; at 10:00 if gap fires: drive open the same way -> keep it,
                              drive open the other way -> close it and take gap, drive already out -> take gap
  handover+strong             handover, the gap leg only when strong
  cut+gap                     handover, and also close the drive at 10:00 when the 30-min move is against it
  gap-day wait                skip the drive when |gap| > 0.16 ADR (known at 09:30); gap at 10:00 on those days
  drive-or-gap                drive on days the first bar goes the gap's way or the gap is small; else wait for gap at 10:00
usage: drive_gap_combo.py [END]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp
from drive_fallback import ride

END = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 12, 17)
COST = 10.0
TRAIL = {"SNDK": None, "CRWV": 0.4}
bars = fetch_bars(list(TRAIL), date(2024, 9, 1), END, source="alpaca", feed=DataFeed.SIP)


def sessions(t):
    df = bars[t]
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
        df.loc[pre, "Volume"] *= ratio
    return {d: x for d, x in df.groupby(df.index.date) if len(x) == 78}


rows = []
for t, trail in TRAIL.items():
    g = sessions(t)
    days = sorted(g)
    hi = pd.Series({d: g[d].High.max() for d in days}); lo = pd.Series({d: g[d].Low.min() for d in days})
    cl = pd.Series({d: g[d].Close.values[-1] for d in days})
    adr = (hi - lo).rolling(20).mean().shift(1)
    for k, d in enumerate(days):
        if k == 0 or d < date(2025, 1, 1) or np.isnan(adr[d]):
            continue
        c = g[d].Close.values; o0 = g[d].Open.values[0]; a = adr[d]
        gap = (o0 - cl[days[k - 1]]) / a
        d0 = int(np.sign(c[0] - o0)); d30 = int(np.sign(c[5] - o0)); m30 = abs(c[5] - o0) / a
        # drive
        drv, drv_open10, drv_cut = 0.0, 0, 0.0
        if d0:
            b_out, bps, _ = ride(c, 0, d0, a, trail)
            drv = bps - COST
            if b_out > 5:
                drv_open10 = d0
                drv_cut = d0 * (c[5] / c[0] - 1) * 1e4 - COST  # closed at the 10:00 close
        # gap follow
        fire = d30 != 0 and gap * d30 > 0.16
        gp = ride(c, 5, d30, a, None)[1] - COST if fire else 0.0
        strong = fire and m30 > 0.4
        sg = gp if strong else 0.0

        def handover(leg_fire, leg_pnl, cut_against):
            if drv_open10 and cut_against and d30 != drv_open10:
                return drv_cut + (leg_pnl if leg_fire else 0.0), 1 + bool(leg_fire)
            if not leg_fire:
                return drv, int(d0 != 0)
            if drv_open10 == d30:
                return drv, 1
            if drv_open10 == -d30:
                return drv_cut + leg_pnl, 2
            return drv + leg_pnl, int(d0 != 0) + 1

        big_gap = abs(gap) > 0.16
        p = {"drive": (drv, int(d0 != 0)), "gap": (gp, int(fire)), "strong": (sg, int(strong)),
             "sleeves": (drv + gp, int(d0 != 0) + int(fire)),
             "handover": handover(fire, gp, False), "handover+strong": handover(strong, sg, False),
             "cut+gap": handover(fire, gp, True),
             "gap-day wait": (gp, int(fire)) if big_gap else (drv, int(d0 != 0)),
             "drive-or-gap": (drv, int(d0 != 0)) if (not big_gap or gap * d0 > 0) else (gp, int(fire))}
        state = ("no gap signal" if not fire else "drive open same way" if drv_open10 == d30 else
                 "drive open other way" if drv_open10 == -d30 else "drive already out" if d0 else "no drive")
        for name, (pnl, n) in p.items():
            rows.append(dict(ticker=t, day=pd.Timestamp(d), plan=name, pnl=pnl, trades=n, state=state,
                             drv=drv, drv_cut=drv_cut, gp=gp))
r = pd.DataFrame(rows)
r.to_pickle("drive_gap_combo.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
r["period"] = np.where(r.day.dt.year == 2025, "2025", np.where(r.day < pd.Timestamp("2026-07-01"), "26H1", "26H2"))
last3 = r.day >= r.day.max() - pd.Timedelta(days=91)
PLANS = list(dict.fromkeys(r.plan))


def summary(x):
    out = []
    for name in PLANS:
        y = x[x.plan == name]
        daily = y.groupby("day").pnl.sum()
        cum = daily.cumsum()
        m = daily.groupby(daily.index.strftime("%Y-%m")).sum()
        per = y.groupby("period").pnl.sum()
        out.append(dict(plan=name, trades=int(y.trades.sum()), total=daily.sum(), **{p: per.get(p, 0) for p in ["2025", "26H1", "26H2"]},
                        last_3m=y[last3.loc[y.index]].pnl.sum(), months_up=f"{(m > 0).sum()}/{len(m)}",
                        worst_month=m.min(), max_dd=(cum - cum.cummax()).min(),
                        per_trade=daily.sum() / max(y.trades.sum(), 1)))
    return pd.DataFrame(out).set_index("plan").round(0)


print(f"=== SNDK + CRWV, {r.day.min().date()} .. {r.day.max().date()}, $10k a trade, 10 bps RT")
for t in TRAIL:
    print(f"\n-- {t}\n", summary(r[r.ticker == t]).to_string())
print("\n-- both\n", summary(r).to_string())

print("\nwhere the gap signal lands vs the drive at 10:00 (handover's choice), $ total and days:")
x = r[r.plan == "drive"]
s = x.groupby(["ticker", "state"]).agg(days=("pnl", "size"), drive_full=("drv", "sum"), drive_cut_10am=("drv_cut", "sum"), gap=("gp", "sum"))
print(s.round(0).to_string())
print("\nboth tickers by period, same table:")
print(x.groupby(["state", "period"]).agg(days=("pnl", "size"), drive_full=("drv", "sum"), drive_cut_10am=("drv_cut", "sum"),
                                         gap=("gp", "sum")).round(0).unstack("period").to_string())
m = r[r.plan.isin(["drive", "gap", "sleeves", "handover", "cut+gap"])].pivot_table(
    index=r.day.dt.strftime("%Y-%m"), columns="plan", values="pnl", aggfunc="sum").round(0)
print("\nboth tickers by month:\n", m[["drive", "gap", "sleeves", "handover", "cut+gap"]].to_string())
