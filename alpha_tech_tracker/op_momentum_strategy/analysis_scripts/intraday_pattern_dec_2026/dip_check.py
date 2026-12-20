"""Buy-the-dip setups on one ticker, intraday and daily, 2020 .. 2026-12-17.  Fresh SIP 5-min bars, split-adjusted.
$10k a trade, 10 bps round trip.  Long only.

Intraday (one trade a session per setup, entries 09:45-14:30, exit at the close):
  hi25 / hi50   on a day trading above its open, a buy limit 0.25 / 0.5 ADR below the day's high so far; fills when a bar's
                low trades TT bps through it and the limit is above the open (research/findings/intraday_dip_buy_2026.md, B / B2)
  vwap          on a day above its open, a buy limit at the VWAP (as of the bar before)
  open-0.5      a buy limit 0.5 ADR below the open, 0.5 ADR stop on a 5-min close
  control       buy the close of the first bar (09:45 on) above the open: what the up-day dips must beat
Daily (enter at the close, exit at the close N sessions later):
  down-1ADR     after a day down >= 1 ADR (close to close), hold 1 / 5 / 10
  3 down        after 3 lower closes in a row, hold 5
  MA20 dip      close below the 20-day MA while above the 200-day MA, hold 10
  every day     buy every close, hold 1 / 5 / 10 (the control)
Daily trades overlap (each is its own $10k).  usage: dip_check.py TICKER [TT_BPS]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

TICKER = sys.argv[1].upper() if len(sys.argv) > 1 else "LLY"
TT = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
COST = 10.0
b1 = fetch_bars([TICKER], date(2019, 11, 1), date(2024, 12, 31), source="alpaca", feed=DataFeed.SIP)
b2 = fetch_bars([TICKER], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
df = pd.concat([b1[TICKER], b2[TICKER]])
df = df[~df.index.duplicated()].sort_index()
df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
for day_, ratio in sp.SPLITS.get(TICKER, []):
    pre = df.index.date < date.fromisoformat(day_)
    df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
    df.loc[pre, "Volume"] *= ratio
g = {d: x for d, x in df.groupby(df.index.date) if len(x) == 78}
days = sorted(g)
cl = pd.Series({d: g[d].Close.values[-1] for d in days})
adr = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days}).rolling(20).mean().shift(1)


def period(d):
    return str(d.year) if d.year < 2026 else ("26H1" if d.month <= 6 else "26H2")


rows = []
for d in days:
    if d.year < 2020 or np.isnan(adr[d]):
        continue
    x = g[d]; o, h, l, c, v = (x[col].values for col in ["Open", "High", "Low", "Close", "Volume"]); a = adr[d]
    vwap = np.cumsum((h + l + c) / 3 * v) / np.maximum(np.cumsum(v), 1)
    done = {}

    def take(name, entry, b, stop=None):
        if name in done:
            return
        exit_ = c[-1]
        if stop is not None:
            for k in range(b + 1, 78):
                if c[k] <= entry - stop:
                    exit_ = c[k]
                    break
        done[name] = (exit_ / entry - 1) * 1e4 - COST
    for b in range(3, 60):
        hi = h[:b].max()
        tt = c[b - 1] * TT / 1e4
        up = c[b - 1] > o[0]
        for name, off in [("hi25", 0.25), ("hi50", 0.5)]:
            lim = hi - off * a
            if up and lim > o[0] and l[b] <= lim - tt:
                take(name, min(lim, o[b]), b)
        if up and l[b] <= vwap[b - 1] - tt:
            take("vwap", min(vwap[b - 1], o[b]), b)
        lim = o[0] - 0.5 * a
        if l[b] <= lim - tt:
            take("open-0.5", min(lim, o[b]), b, stop=0.5 * a)
        if c[b] > o[0]:
            take("control", c[b], b)
    for name, pnl in done.items():
        rows.append(dict(kind="intraday", setup=name, day=d, period=period(d), pnl=pnl))

# daily
dc = cl.copy(); dc.index = pd.to_datetime(dc.index)
ret1 = dc.diff()
ma20, ma200 = dc.rolling(20).mean(), dc.rolling(200).mean()
adr_d = adr.copy(); adr_d.index = pd.to_datetime(adr_d.index)
down3 = (dc < dc.shift(1)) & (dc.shift(1) < dc.shift(2)) & (dc.shift(2) < dc.shift(3))
for i, d in enumerate(dc.index):
    if d.year < 2020:
        continue
    for n in (1, 5, 10):
        if i + n >= len(dc):
            continue
        pnl = (dc.iloc[i + n] / dc.iloc[i] - 1) * 1e4 - COST
        conds = {f"every day, hold {n}": True, f"down-1ADR, hold {n}": ret1.iloc[i] <= -adr_d.iloc[i + 1] if i + 1 < len(adr_d) else False}
        if n == 5:
            conds["3 down, hold 5"] = bool(down3.iloc[i])
        if n == 10:
            conds["MA20 dip in uptrend, hold 10"] = bool(dc.iloc[i] < ma20.iloc[i] and dc.iloc[i] > ma200.iloc[i])
        for name, ok in conds.items():
            if ok:
                rows.append(dict(kind="daily", setup=name, day=d.date(), period=period(d.date()), pnl=pnl))

r = pd.DataFrame(rows)
P = ["2020", "2021", "2022", "2023", "2024", "2025", "26H1", "26H2"]
pd.set_option("display.width", 250)
for kind in ["intraday", "daily"]:
    x = r[r.kind == kind]
    tot = x.pivot_table(index="setup", columns="period", values="pnl", aggfunc="sum").reindex(columns=P)
    avg = x.pivot_table(index="setup", columns="period", values="pnl", aggfunc="mean").reindex(columns=P)
    n = x.groupby("setup").size()
    tot["total"] = tot[P].sum(1); tot["trades"] = n; tot["$/trade"] = x.groupby("setup").pnl.mean()
    tot["periods +"] = (tot[P] > 0).sum(1)
    print(f"\n=== {TICKER} {kind} dip buys, $ total by period ($10k a trade, 10 bps{', trade-through ' + str(TT) + ' bps' if kind == 'intraday' else ''})")
    print(tot.round(0).to_string())
    print(f"--- $ a trade by period")
    print(avg.round(0).to_string())
