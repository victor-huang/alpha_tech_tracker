"""2026 daily equity of the paper default: recommended Large top-15 book (trail 25%, 10-day checkpoints) while the
doubler share >= 1.5%, else the year's top 7 (or QQQ); market cash rule (cash_rule.py) moves it all to T-bills.
Signals at a close act on the next session. Costs: 10 bps per unit traded and per switch.
"""
import sys
from datetime import date

import numpy as np
import pandas as pd
import yfinance as yf

from alpha_tech_tracker.research import cash_rule
from alpha_tech_tracker.research.paper_lists import DOUBLER_RETURN, DOUBLER_SHARE_MIN, TOP, TOP7_BY_YEAR
from alpha_tech_tracker.research.ranking_exits import EXIT_RULES, _exit_fires, daily_data
from alpha_tech_tracker.research.recommended_rules import RECOMMENDED, prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant

YEAR = 2026
SWITCH_COST = 1e-3
OUT = sys.argv[1]
TODAY = sys.argv[2]

FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]

args = parse_args(["--years", str(YEAR - 1), str(YEAR), "--today", TODAY])
inputs = prepare_inputs(args)
cost = args.cost_bps / 1e4
panel = prepare_recommended_panel(inputs.panel, inputs.close)
_, variant, exit_name = RECOMMENDED["Large"]
rule = EXIT_RULES[exit_name]
ranked = rank_variant(panel, variant, TOP)
ranked = ranked[ranked["tier"] == "Large"]
checkpoints = [cp for cp in inputs.checkpoints if cp.year == YEAR]

close = inputs.close
symbols = inputs.symbols
data = daily_data(close[symbols], inputs.dollar_volume[symbols])
dates = data.dates
first = dates.get_indexer([checkpoints[0]])[0]

by_cp = {cp: g.sort_values("rank") for cp, g in ranked.groupby("checkpoint")}
cp_idx = {dates.get_indexer([cp])[0]: cp for cp in checkpoints}
positions, peaks, cash = {}, {}, 1.0
value = pd.Series(np.nan, index=dates[first:])
holdings_log = []
for day in range(first, len(dates)):
    if day > first:
        for s in list(positions):
            j = data.columns[s]
            positions[s] *= 1 + data.returns[day, j]
            price = data.close[day, j]
            peaks[s] = max(peaks[s], price)
            if _exit_fires(rule, price, data.ma50[day, j], peaks[s], data.down_jump[day, j]):
                cash += positions.pop(s) * (1 - cost)
                peaks.pop(s)
                holdings_log.append((dates[day].date(), "stop", s))
    if day in cp_idx:
        cp = cp_idx[day]
        start_value = cash + sum(positions.values())
        g = by_cp.get(cp)
        held = list(positions)
        if g is not None:
            rank_of = dict(zip(g["symbol"], g["rank"]))
            held = sorted([s for s in held if rank_of.get(s, np.inf) <= TOP], key=rank_of.get)[:TOP]
            for s in g["symbol"]:
                if len(held) >= TOP:
                    break
                if s not in held:
                    held.append(s)
        else:
            held = []
        current = {s: v / start_value for s, v in positions.items()}
        target = {s: 1.0 / len(held) for s in held} if held else {}
        turnover = sum(abs(target.get(s, 0.0) - current.get(s, 0.0)) for s in set(target) | set(current))
        start_value *= 1 - cost * turnover
        peaks = {s: peaks[s] if s in current else data.close[day, data.columns[s]] for s in target}
        positions = {s: start_value * w for s, w in target.items()}
        cash = start_value - sum(positions.values())
        holdings_log.append((cp.date(), "checkpoint", ",".join(held)))
    value.iloc[day - first] = cash + sum(positions.values())
book_r = value.pct_change().fillna(value.iloc[0] - 1)

idx = value.index
qqq_r = close["QQQ"].pct_change().reindex(idx).fillna(0.0)
top7 = TOP7_BY_YEAR[YEAR]
top7_r = close[top7].pct_change().reindex(idx).fillna(0.0).mean(axis=1)
top7_r.iloc[0] = 0.0
qqq_r.iloc[0] = 0.0

share = {}
for cp in checkpoints:
    tier = panel[(panel["checkpoint"] == cp) & (panel["tier"] == "Large")]["ret_250d"]
    share[cp] = (tier >= DOUBLER_RETURN).sum() / len(tier) if len(tier) else 0.0
share = pd.Series(share)
w_book = (share.reindex(idx, method="ffill") >= DOUBLER_SHARE_MIN).astype(float)
w = w_book.shift(1).fillna(w_book.iloc[0])

full_qqq = close["QQQ"].dropna()
state = cash_rule.cash_rule(full_qqq, inputs.dollar_volume["QQQ"].reindex(full_qqq.index) / full_qqq)
off = state["in_cash"].reindex(idx).shift(1).fillna(False).astype(bool)

irx = yf.download("^IRX", start="2025-12-15", end="2026-12-06", progress=False, auto_adjust=False)["Close"]
irx = irx.squeeze() if hasattr(irx, "squeeze") else irx
irx.index = pd.to_datetime(irx.index).tz_localize(None)
tbill = (irx.reindex(idx).ffill().bfill() / 100 / 252)

series = {}
for alt_name, alt_r in (("top7", top7_r), ("QQQ", qqq_r)):
    base = w * book_r + (1 - w) * alt_r - w.diff().abs().fillna(0) * SWITCH_COST
    flips = off.astype(int).diff().abs().fillna(0) * SWITCH_COST
    series[f"default_{alt_name}"] = base.where(~off, tbill) - flips
series["large_book_only"] = book_r
series["QQQ_buy_hold"] = qqq_r
series["top7_buy_hold"] = top7_r
df = pd.DataFrame(series)
df["w_book"] = w
df["in_cash"] = off
df["tbill"] = tbill
df.to_pickle(OUT)
print("days", len(df), df.index[0].date(), df.index[-1].date())
print("doubler share by checkpoint:", {k.date().isoformat(): round(v, 4) for k, v in share.items() if k.month >= 10})
ev = state[(state["event"] != "") & (state.index >= "2025-06-01")]
print("cash rule events:", [(d.date().isoformat(), e) for d, e in ev["event"].items()])
print("last state:", state.tail(3).to_dict("index"))
for d, kind, what in holdings_log:
    if d >= date(2026, 11, 1):
        print(d, kind, what)
