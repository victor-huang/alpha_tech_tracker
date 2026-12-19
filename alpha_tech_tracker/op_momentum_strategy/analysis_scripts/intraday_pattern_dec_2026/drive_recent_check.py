"""Has the SNDK / CRWV 09:35 drive kept working lately?  Fresh SIP 5-min bars (fetch_bars) through END,
SNDK 8-for-1 split on 2026-11-20 back-adjusted.  SNDK: drive, stop 0.3 ADR, exit at close (also: skip first bar < 0.05 ADR);
CRWV: drive, stop 0.3 ADR, 0.4 ADR trail.  $10k a trade, 10 bps RT.  Cross-checks against the packed bars where they overlap.
usage: drive_recent_check.py [START END]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp
from drive_fallback import COST, ride

START = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 10, 17)
END = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date(2026, 12, 17)
RULES = {"SNDK": (None, True), "CRWV": (0.4, False)}  # trail, tiny-bar skip variant
bars = fetch_bars(list(RULES), date(2026, 8, 1), END, source="alpaca", feed=DataFeed.SIP)
rows = []
for t, (trail, skip) in RULES.items():
    df = bars[t]
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
    g = {d: x for d, x in df.groupby(df.index.date)}
    days = sorted(d for d in g if len(g[d]) >= 70)
    rng = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days})
    adr = rng.rolling(20).mean().shift(1)
    for d in days:
        if d < START or np.isnan(adr[d]):
            continue
        x = g[d]; o, c = x.Open.values, x.Close.values; a = adr[d]
        d0 = int(np.sign(c[0] - o[0]))
        if d0 == 0:
            pnl, b_out, stopped = 0.0, 0, False
        else:
            b_out, bps, stopped = ride(c, 0, d0, a, trail)
            pnl = bps - COST
        tiny = abs(c[0] - o[0]) / a < 0.05
        rows.append(dict(ticker=t, day=pd.Timestamp(d), dir="L" if d0 > 0 else ("S" if d0 < 0 else "-"), pnl=pnl,
                         pnl_skip=0.0 if (skip and tiny) else pnl, stopped=stopped,
                         exit=str(x.index[b_out].time())[:5] if d0 else "", first_bar_adr=round(abs(c[0] - o[0]) / a, 2),
                         day_move_pct=round((c[-1] / o[0] - 1) * 100, 1), adr_pct=round(a / o[0] * 100, 1)))
r = pd.DataFrame(rows)
pd.set_option("display.width", 200); pd.set_option("display.max_rows", 200)
print(f"=== {START} .. {END}, $10k a trade, 10 bps RT")
for t in RULES:
    x = r[r.ticker == t]
    wk = x.groupby(x.day.dt.to_period("W-FRI")).pnl.sum()
    cum = x.pnl.cumsum()
    print(f"\n-- {t}: {len(x)} sessions, P&L ${x.pnl.sum():,.0f}" + (f" (skip tiny first bar: ${x.pnl_skip.sum():,.0f})" if RULES[t][1] else "")
          + f", win {(x.pnl > 0).mean():.0%}, stopped {x.stopped.mean():.0%}, avg win ${x[x.pnl > 0].pnl.mean():,.0f}, "
          f"avg loss ${x[x.pnl <= 0].pnl.mean():,.0f}, max drawdown ${(cum - cum.cummax()).min():,.0f}, avg ADR {x.adr_pct.mean():.1f}%")
    print("   by week:", {str(k.end_time.date()): round(v) for k, v in wk.items()})
    print("   longs ${:,.0f} ({}), shorts ${:,.0f} ({})".format(x[x.dir == "L"].pnl.sum(), (x.dir == "L").sum(), x[x.dir == "S"].pnl.sum(), (x.dir == "S").sum()))
both = r.groupby("day").pnl.sum()
print(f"\nboth: ${both.sum():,.0f}; by month:", r.groupby([r.day.dt.strftime('%Y-%m'), "ticker"]).pnl.sum().unstack().round(0).to_dict("index"))
print("\nlast 10 sessions:\n", r[r.day >= sorted(r.day.unique())[-10]].pivot_table(index="day", columns="ticker", values="pnl").round(0).to_string())
# cross-check vs packed bars / earlier results where they overlap
tr = pd.read_pickle("wave_swing_trades.pkl")
for t, rule in [("SNDK", "drive/eod"), ("CRWV", "drive/trail.4")]:
    old = tr[(tr.ticker == t) & (tr.rule == rule) & (tr.day >= pd.Timestamp(START))].groupby("day").bps.sum()
    new = r[r.ticker == t].set_index("day").pnl
    j = pd.concat([old.rename("packed"), new.rename("fresh")], axis=1).dropna()
    print(f"cross-check {t}: {len(j)} overlapping sessions, packed ${j.packed.sum():,.0f} vs fresh ${j.fresh.sum():,.0f}, "
          f"days differing by > $5: {(abs(j.packed - j.fresh) > 5).sum()}")
r.to_csv("drive_recent_check.csv", index=False)
