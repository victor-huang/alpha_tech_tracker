"""Which day-trade patterns worked for SNDK / CRWV in the last 3 months, and do they hold up inside that window?
Fresh SIP 5-min bars (fetch_bars) through END, split-adjusted. Periods: pre = Jun 1 - Sep 16, find = Sep 17 - Oct 31,
check = Nov 1 - END.  Rules:
  - wave_swing.py's 79 (10 entries x 8 exits, both directions)
  - opening-move filters: 09:35 drive / 10:00 follow / 10:00 fade when first-bar volume, 30-min volume or the gap agree
  - time entries: at 10:30 / 12:00 / 14:00 / 15:00 go with the day's move so far (open -> that close), or against it, to the close
  - gap fill: at 09:35 fade the gap toward the prior close, exit at the fill or the close
All stop 0.3 ADR on a 5-min close unless the rule has its own exit.  $10k a trade, 10 bps RT.
usage: recent_patterns.py [END]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp
import wave_swing as ws
from drive_fallback import ride

END = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 12, 17)
COST = 10.0
TICKERS = ["SNDK", "CRWV"]


def per(d):
    if d < date(2026, 9, 17):
        return "pre Jun-Sep16"
    return "find Sep17-Oct" if d < date(2026, 11, 1) else "check Nov-Dec"


P = ["pre Jun-Sep16", "find Sep17-Oct", "check Nov-Dec"]
bars = fetch_bars(TICKERS, date(2026, 4, 1), END, source="alpaca", feed=DataFeed.SIP)
rows = []
for t in TICKERS:
    df = bars[t]
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
        df.loc[pre, "Volume"] *= ratio
    g = {d: x for d, x in df.groupby(df.index.date) if len(x) == 78}
    days = sorted(g)
    rng = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days})
    adr = rng.rolling(20).mean().shift(1)
    v1 = pd.Series({d: g[d].Volume.iloc[0] for d in days}); v30 = pd.Series({d: g[d].Volume.iloc[:6].sum() for d in days})
    v1a, v30a = v1.rolling(20).mean().shift(1), v30.rolling(20).mean().shift(1)
    for k, d in enumerate(days):
        if d < date(2026, 6, 1) or np.isnan(adr[d]) or k == 0:
            continue
        x = g[d]; o, h, l, c, v = (x[col].values for col in ["Open", "High", "Low", "Close", "Volume"]); a = adr[d]
        pc = g[days[k - 1]].Close.values[-1]
        p = per(d)

        def add(rule, pnl):
            rows.append((t, d, p, rule, pnl))
        # 79 wave_swing rules
        for sname, sig in ws.signals(o, h, l, c, v, a).items():
            for ex in ws.EXITS:
                if sname == "drive" and ex == "sar":
                    continue
                tr, _ = ws.simulate(c, sig, a, ex)
                add(f"{sname}/{ex}", sum(dd * (c[bo] / c[bi] - 1) * 1e4 - COST for bi, bo, dd in tr))
        d0, d30 = int(np.sign(c[0] - o[0])), int(np.sign(c[5] - o[0]))
        gap = (o[0] - pc) / a
        drive = ride(c, 0, d0, a, None)[1] - COST if d0 else 0.0
        fol = ride(c, 5, d30, a, None)[1] - COST if d30 else 0.0
        fad = ride(c, 5, -d30, a, None)[1] - COST if d30 else 0.0
        for name, cond in [("bar1 vol > avg", v1[d] > v1a[d]), ("bar1 vol < avg", v1[d] <= v1a[d]),
                           ("gap with > 0.16", gap * d0 > 0.16), ("gap against", gap * d0 < -0.16)]:
            add(f"drive if {name}", drive if cond else 0.0)
        for name, cond in [("vol30 > avg", v30[d] > v30a[d]), ("vol30 < avg", v30[d] <= v30a[d]),
                           ("gap with > 0.16", gap * d30 > 0.16), ("vol30 > avg & gap with", v30[d] > v30a[d] and gap * d30 > 0.16)]:
            add(f"10:00 follow if {name}", fol if cond else 0.0)
            add(f"10:00 fade if {name}", fad if cond else 0.0)
        for hh, mm in [(10, 30), (12, 0), (14, 0), (15, 0)]:
            b = int(((hh - 9) * 60 + mm - 30) / 5) - 1  # bar closing at hh:mm
            dd = int(np.sign(c[b] - o[0]))
            if dd:
                add(f"{hh}:{mm:02d} with day -> close", ride(c, b, dd, a, None)[1] - COST)
                add(f"{hh}:{mm:02d} against day -> close", ride(c, b, -dd, a, None)[1] - COST)
                add(f"{hh}:{mm:02d} long -> close", ride(c, b, 1, a, None)[1] - COST)
                add(f"{hh}:{mm:02d} short -> close", ride(c, b, -1, a, None)[1] - COST)
        if abs(gap) >= 0.2:  # gap fill: fade the gap, exit at the prior close or EOD, stop 0.3 ADR
            dd = -int(np.sign(gap)); pnl = None
            for b in range(1, 78):
                if dd * (c[b] - pc) >= 0 or dd * (c[b] - c[0]) <= -0.3 * a or b == 77:
                    pnl = dd * (c[b] / c[0] - 1) * 1e4 - COST
                    break
            add("gap fill fade", pnl)
        else:
            add("gap fill fade", 0.0)
r = pd.DataFrame(rows, columns=["ticker", "day", "period", "rule", "pnl"])
r.to_pickle("recent_patterns.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
nd = r.groupby(["ticker", "period"]).day.nunique().unstack()
print("sessions:", nd.to_dict("index"))
for t in TICKERS:
    x = r[r.ticker == t].pivot_table(index="rule", columns="period", values="pnl", aggfunc="sum")[P]
    x["last 3m"] = x["find Sep17-Oct"] + x["check Nov-Dec"]
    n = len(x)
    print(f"\n=== {t}: {n} rules. Top 12 over the last 3 months ($ total, $10k a trade, 10 bps RT)")
    print(x.sort_values("last 3m", ascending=False).head(12).round(0).to_string())
    print(f"   rules positive over the last 3 months: {(x['last 3m'] > 0).sum()}/{n}; "
          f"positive in both find and check: {((x['find Sep17-Oct'] > 0) & (x['check Nov-Dec'] > 0)).sum()}; "
          f"in all three periods: {(x[P] > 0).all(1).sum()}")
    top = x.sort_values("find Sep17-Oct", ascending=False).head(10)
    print(f"   top 10 by the find half -> their check-half total ${top['check Nov-Dec'].sum():,.0f} "
          f"(average rule ${x['check Nov-Dec'].mean() * 10:,.0f} for 10); rank corr find->check "
          f"{x['find Sep17-Oct'].rank().corr(x['check Nov-Dec'].rank()):+.2f}, pre->last3m {x[P[0]].rank().corr(x['last 3m'].rank()):+.2f}")
    print("   positive in all three periods:\n", x[(x[P] > 0).all(1)].sort_values("last 3m", ascending=False).round(0).to_string())
both = r.pivot_table(index="rule", columns=["period"], values="pnl", aggfunc="sum")[P]
both["last 3m"] = both[P[1]] + both[P[2]]
bt = r.pivot_table(index="rule", columns=["ticker", "period"], values="pnl", aggfunc="sum")
ok = pd.concat([bt[(t, p)] > 0 for t in TICKERS for p in P], axis=1).all(1)
print("\n=== rules positive in all three periods on BOTH tickers:\n", both[ok].round(0).to_string() if ok.any() else "  none")
