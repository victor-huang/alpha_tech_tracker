"""Search day-trade patterns for any tickers with the SNDK / CRWV method: pick on 2026 H1, check on 2026 H2, hold out 2025.
Fresh SIP 5-min bars (fetch_bars) through END, split-adjusted with sndk_patterns.SPLITS.  $10k a trade, 10 bps RT
(gross shown too).  Rules (all stop 0.3 ADR on a 5-min close unless the rule has its own exit):
  - wave_swing.py's 79 (10 entries x 8 exits, both directions)
  - opening-move filters: 09:35 drive / 10:00 follow / 10:00 fade when first-bar volume, 30-min volume or the gap agree
  - the section 13 / 14 rules: 10:00 gap follow, + 30-min move > 0.4 ADR, + 30-min volume > 1.5x, drive -> 10:00 handover
  - time entries: at 10:30 / 12:00 / 14:00 / 15:00 with or against the day's move so far, long, short, to the close
  - gap fill: at 09:35 fade the gap toward the prior close, exit at the fill or the close
Reports per ticker: stock context, the top rules by 26H1 and how they did on 26H2 and 2025, rank correlation, rules positive in
all three periods (vs chance), and the named rules.  Writes ticker_pattern_search_<TICKERS>.pkl in the working directory.
usage: ticker_pattern_search.py TICKER [TICKER ...] [--end YYYY-MM-DD]"""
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

args = sys.argv[1:]
END = date(2026, 12, 17)
if "--end" in args:
    i = args.index("--end"); END = date.fromisoformat(args[i + 1]); del args[i:i + 2]
TICKERS = [a.upper() for a in args] or ["LLY", "MRNA"]
COST = 10.0
P = ["find 26H1", "check 26H2", "holdout 2025"]
NAMED = ["drive/eod", "drive/trail.4", "10:00 gap follow", "10:00 gap follow, 30-min > 0.4 ADR",
         "10:00 gap follow, vol30 > 1.5x", "drive -> 10:00 handover"]


def per(d):
    return "holdout 2025" if d.year == 2025 else ("find 26H1" if d < date(2026, 7, 1) else "check 26H2")


bars = fetch_bars(TICKERS, date(2024, 11, 1), END, source="alpaca", feed=DataFeed.SIP)
rows, ctx = [], {}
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
    cl = pd.Series({d: g[d].Close.values[-1] for d in days})
    adr = rng.rolling(20).mean().shift(1)
    v1 = pd.Series({d: g[d].Volume.iloc[0] for d in days}); v30 = pd.Series({d: g[d].Volume.iloc[:6].sum() for d in days})
    v1a, v30a = v1.rolling(20).mean().shift(1), v30.rolling(20).mean().shift(1)
    for p in P:
        dd_ = [d for d in days if d >= date(2025, 1, 1) and per(d) == p]
        if dd_:
            ctx[(t, p)] = dict(sessions=len(dd_), move_pct=(cl[dd_[-1]] / g[dd_[0]].Open.values[0] - 1) * 100,
                               adr_pct=float(np.mean([adr[d] / cl[days[days.index(d) - 1]] for d in dd_ if not np.isnan(adr[d])]) * 100))
    for k, d in enumerate(days):
        if d < date(2025, 1, 1) or np.isnan(adr[d]) or k == 0:
            continue
        x = g[d]; o, h, l, c, v = (x[col].values for col in ["Open", "High", "Low", "Close", "Volume"]); a = adr[d]
        pc = cl[days[k - 1]]
        p = per(d)

        def add(rule, pnl, n):
            rows.append((t, d, p, rule, pnl, n))
        for sname, sig in ws.signals(o, h, l, c, v, a).items():
            for ex in ws.EXITS:
                if sname == "drive" and ex == "sar":
                    continue
                tr, _ = ws.simulate(c, sig, a, ex)
                add(f"{sname}/{ex}", sum(dd * (c[bo] / c[bi] - 1) * 1e4 - COST for bi, bo, dd in tr), len(tr))
        d0, d30 = int(np.sign(c[0] - o[0])), int(np.sign(c[5] - o[0]))
        gap = (o[0] - pc) / a; m30 = abs(c[5] - o[0]) / a
        if d0:
            b_out, bps, _ = ride(c, 0, d0, a, None)
            drive = bps - COST
        else:
            b_out, drive = 0, 0.0
        fol = ride(c, 5, d30, a, None)[1] - COST if d30 else 0.0
        fad = ride(c, 5, -d30, a, None)[1] - COST if d30 else 0.0
        for name, cond in [("bar1 vol > avg", v1[d] > v1a[d]), ("bar1 vol < avg", v1[d] <= v1a[d]),
                           ("gap with > 0.16", gap * d0 > 0.16), ("gap against", gap * d0 < -0.16)]:
            add(f"drive if {name}", drive if cond else 0.0, int(bool(cond) and d0 != 0))
        for name, cond in [("vol30 > avg", v30[d] > v30a[d]), ("vol30 < avg", v30[d] <= v30a[d]),
                           ("vol30 > avg & gap with", v30[d] > v30a[d] and gap * d30 > 0.16)]:
            add(f"10:00 follow if {name}", fol if cond else 0.0, int(bool(cond) and d30 != 0))
            add(f"10:00 fade if {name}", fad if cond else 0.0, int(bool(cond) and d30 != 0))
        fire = d30 != 0 and gap * d30 > 0.16
        add("10:00 gap follow", fol if fire else 0.0, int(fire))
        add("10:00 fade if gap with > 0.16", fad if fire else 0.0, int(fire))
        add("10:00 gap follow, 30-min > 0.4 ADR", fol if fire and m30 > 0.4 else 0.0, int(fire and m30 > 0.4))
        add("10:00 gap follow, vol30 > 1.5x", fol if fire and v30[d] > 1.5 * v30a[d] else 0.0, int(fire and v30[d] > 1.5 * v30a[d]))
        # handover: drive at 09:35; at 10:00 on a gap signal keep a same-way drive, flip an opposite one, or enter if out
        open10 = d0 if (d0 and b_out > 5) else 0
        if not fire:
            ho, n = drive, int(d0 != 0)
        elif open10 == d30:
            ho, n = drive, 1
        elif open10 == -d30:
            ho, n = d0 * (c[5] / c[0] - 1) * 1e4 - COST + fol, 2
        else:
            ho, n = drive + fol, int(d0 != 0) + 1
        add("drive -> 10:00 handover", ho, n)
        for hh, mm in [(10, 30), (12, 0), (14, 0), (15, 0)]:
            b = int(((hh - 9) * 60 + mm - 30) / 5) - 1
            dd = int(np.sign(c[b] - o[0]))
            for name, direction in [("with day", dd), ("against day", -dd), ("long", 1), ("short", -1)]:
                add(f"{hh}:{mm:02d} {name} -> close", ride(c, b, direction, a, None)[1] - COST if direction else 0.0, int(direction != 0))
        if abs(gap) >= 0.2:
            dd = -int(np.sign(gap)); pnl = 0.0
            for b in range(1, 78):
                if dd * (c[b] - pc) >= 0 or dd * (c[b] - c[0]) <= -0.3 * a or b == 77:
                    pnl = dd * (c[b] / c[0] - 1) * 1e4 - COST
                    break
            add("gap fill fade", pnl, 1)
        else:
            add("gap fill fade", 0.0, 0)
r = pd.DataFrame(rows, columns=["ticker", "day", "period", "rule", "pnl", "n"])
r.to_pickle(f"ticker_pattern_search_{'_'.join(TICKERS)}.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300)
rng_ = np.random.default_rng(0)
for t in TICKERS:
    print(f"\n=========== {t}")
    print("context:", {p: {k: round(v, 1) for k, v in ctx[(t, p)].items()} for p in P if (t, p) in ctx})
    y = r[r.ticker == t]
    x = y.pivot_table(index="rule", columns="period", values="pnl", aggfunc="sum")[P]
    nt = y.pivot_table(index="rule", columns="period", values="n", aggfunc="sum")[P]
    x["trades"] = nt.sum(1)
    x["gross all"] = x[P].sum(1) + COST * x.trades
    n = len(x)
    top = x.sort_values(P[0], ascending=False).head(10)
    print(f"{n} rules. Top 10 by 26H1 ($ total, net of 10 bps; 'gross all' = all three periods before cost):")
    print(top.round(0).to_string())
    print(f"top 10 by 26H1 -> 26H2 total ${top[P[1]].sum():,.0f}, 2025 total ${top[P[2]].sum():,.0f}  "
          f"(all-rule average x10: 26H2 ${x[P[1]].mean() * 10:,.0f}, 2025 ${x[P[2]].mean() * 10:,.0f})")
    print(f"rank corr 26H1 -> 26H2 {x[P[0]].rank().corr(x[P[1]].rank()):+.2f}, 26H1 -> 2025 {x[P[0]].rank().corr(x[P[2]].rank()):+.2f}")
    allpos = x[(x[P] > 0).all(1)]
    # chance: shuffle each period's column independently
    sims = [((pd.DataFrame({p: rng_.permutation(x[p].values) for p in P}) > 0).all(1)).sum() for _ in range(500)]
    print(f"positive in all three periods: {len(allpos)}/{n} (shuffled columns: {np.mean(sims):.1f} on average, 95th pct {np.percentile(sims, 95):.0f})")
    if len(allpos):
        print(allpos.sort_values(P[1], ascending=False).round(0).to_string())
    print("named rules:")
    print(x.loc[[k for k in NAMED if k in x.index]].round(0).to_string())
