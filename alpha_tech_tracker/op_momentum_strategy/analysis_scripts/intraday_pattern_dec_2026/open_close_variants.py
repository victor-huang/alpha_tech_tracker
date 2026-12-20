"""Can the 'buy the open, sell the close every day' long be improved with a different entry or an earlier exit?
Fresh SIP 5-min bars, split-adjusted, $10k a trade, 10 bps RT, long only.  Periods: the stretch it was found on
(default MRNA after the 2026-08-19 gap) plus earlier years as checks.  Stops, trails and targets act on 5-min closes,
in ADR units (20-session average daily range).
Entries:  open | 09:35 if the first bar is green | 09:35 any day | 09:35 if green, else 10:00 if 09:30-10:00 is up |
          10:00 if 09:30-10:00 is up | open on gap-up days | open on gap-down days | limit 0.25 ADR below the open (fills on a
          touch, else no trade)
Exits:    close | 12:00 | 14:00 | 15:00 | stop 0.3 / 0.5 ADR | trail 0.4 / 0.6 ADR | target 1 ADR (stop 0.5) |
          stop 0.5 + trail 0.6
usage: open_close_variants.py [TICKER] [--focus START END]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

args = sys.argv[1:]
TICKER = args[0].upper() if args and not args[0].startswith("--") else "MRNA"
FOCUS = (pd.Timestamp(args[args.index("--focus") + 1]), pd.Timestamp(args[args.index("--focus") + 2])) if "--focus" in args \
    else (pd.Timestamp("2026-08-21"), pd.Timestamp("2026-12-17"))
COST = 10.0
b1 = fetch_bars([TICKER], date(2019, 11, 1), date(2024, 12, 31), source="alpaca", feed=DataFeed.SIP)
b2 = fetch_bars([TICKER], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
df = pd.concat([b1[TICKER], b2[TICKER]])
df = df[~df.index.duplicated()].sort_index()
df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
for day_, ratio in sp.SPLITS.get(TICKER, []):
    pre = df.index.date < date.fromisoformat(day_)
    df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
g = {pd.Timestamp(d): x for d, x in df.groupby(df.index.date) if len(x) == 78}
days = sorted(g)
cl = pd.Series({d: g[d].Close.values[-1] for d in days})
adr = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days}).rolling(20).mean().shift(1)

EXITS = {"close": dict(), "12:00": dict(bar=29), "14:00": dict(bar=53), "15:00": dict(bar=65),
         "stop .3": dict(stop=0.3), "stop .5": dict(stop=0.5), "trail .4": dict(trail=0.4), "trail .6": dict(trail=0.6),
         "target 1 (stop .5)": dict(target=1.0, stop=0.5), "stop .5 + trail .6": dict(stop=0.5, trail=0.6)}


def hold(c, entry, b0, a, bar=77, stop=None, trail=None, target=None):
    """Long from `entry` after bar b0 (entry at the open: b0 = -1).  Returns % net."""
    best = 0.0
    for b in range(b0 + 1, bar + 1):
        gain = c[b] - entry; best = max(best, gain)
        if (stop is not None and gain <= -stop * a) or (trail is not None and best > 0 and gain <= best - trail * a) \
                or (target is not None and gain >= target * a) or b == bar:
            return (c[b] / entry - 1) * 100 - COST / 100
    return (c[bar] / entry - 1) * 100 - COST / 100


def label(d):
    if d.year < 2026:
        return str(d.year)
    if FOCUS[0] <= d <= FOCUS[1]:
        return "focus"
    return "26 other" if not (pd.Timestamp("2026-08-19") <= d < FOCUS[0]) else "skip"


rows = []
for k, d in enumerate(days):
    if d.year < 2020 or np.isnan(adr[d]) or label(d) == "skip":
        continue
    x = g[d]; o, l, c = x.Open.values, x.Low.values, x.Close.values; a = adr[d]; pc = cl[days[k - 1]]
    green, up30 = c[0] > o[0], c[5] > o[0]
    ent = {"open": (o[0], -1), "09:35 any day": (c[0], 0)}
    if green:
        ent["09:35 if green"] = (c[0], 0)
    if green:
        ent["09:35 green, else 10:00 if up"] = (c[0], 0)
    elif up30:
        ent["09:35 green, else 10:00 if up"] = (c[5], 5)
    if up30:
        ent["10:00 if up"] = (c[5], 5)
    if o[0] > pc:
        ent["open, gap-up days"] = (o[0], -1)
    if o[0] < pc:
        ent["open, gap-down days"] = (o[0], -1)
    lim = o[0] - 0.25 * a
    hit = np.where(l <= lim)[0]
    if len(hit) and hit[0] <= 59:
        ent["limit 0.25 ADR below open"] = (min(lim, o[hit[0]]), hit[0])  # fills at the limit (or the bar's open if it gapped through)
    for en, (px, b0) in ent.items():
        for ex, kw in EXITS.items():
            if kw.get("bar", 77) <= b0:
                continue
            rows.append((label(d), en, ex, hold(c, px, b0, a, **kw)))
r = pd.DataFrame(rows, columns=["period", "entry", "exit", "pct"])
P = ["focus", "26 other", "2025", "2024", "2023", "2022", "2021", "2020"]
tot = r.pivot_table(index=["entry", "exit"], columns="period", values="pct", aggfunc="sum").reindex(columns=P)
ntr = r[r.period == "focus"].groupby(["entry", "exit"]).size()
base = tot.loc[("open", "close")]
better = tot.sub(base, axis=1)
tot["trades (focus)"] = ntr
tot["periods beating open->close"] = (better[P] > 0).sum(1)
tot["sum 2020-25 + 26 other"] = tot[[p for p in P if p != "focus"]].sum(1)
pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200)
print(f"=== {TICKER}: % of the position added up per period (net of 10 bps). focus = {FOCUS[0].date()} .. {FOCUS[1].date()}; "
      "26 other = 2026 outside the focus (and the gap days)")
print("baseline open -> close:", base.round(1).to_dict())
print("\nall variants, sorted by the focus stretch:")
print(tot.sort_values("focus", ascending=False).round(1).to_string())
