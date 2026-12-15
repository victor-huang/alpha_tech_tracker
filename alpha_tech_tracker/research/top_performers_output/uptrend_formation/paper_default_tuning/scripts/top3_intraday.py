"""large_top3 split into intraday (open->close) and overnight (close->next open), 2017-2026, and an intraday-only
day-margin overlay on the paper default. Holdings are the large_top3 book's at the previous close."""
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

from alpha_tech_tracker.research.concentration import LISTS
from alpha_tech_tracker.research.ranking_exits import daily_data
from alpha_tech_tracker.research.recommended_rules import prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant
from alpha_tech_tracker.research.top_performers import AlpacaData

OUT = sys.argv[1]
YEARS = list(range(2017, 2027))
TOP = 3
FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]

args = parse_args(["--years", *map(str, YEARS), "--today", "2026-12-08"])
inputs = prepare_inputs(args)
cost = args.cost_bps / 1e4
panel = prepare_recommended_panel(inputs.panel, inputs.close)
spec = LISTS["large_score_only"]
ranked = rank_variant(panel, spec.variant, TOP)
ranked = ranked[ranked["tier"] == "Large"]
checkpoints = [cp for cp in inputs.checkpoints if cp.year in YEARS]
close = inputs.close
symbols = inputs.symbols
data = daily_data(close[symbols], inputs.dollar_volume[symbols])
dates = data.dates
first = dates.get_indexer([checkpoints[0]])[0]
cp_idx = {dates.get_indexer([cp])[0]: cp for cp in checkpoints}
by_cp = {cp: g.sort_values("rank") for cp, g in ranked.groupby("checkpoint")}

positions, peaks, cash = {}, {}, 1.0
value = pd.Series(np.nan, index=dates[first:])
weights = {}
for day in range(first, len(dates)):
    if day > first:
        for s in list(positions):
            j = data.columns[s]
            positions[s] *= 1 + data.returns[day, j]
            price = data.close[day, j]
            peaks[s] = max(peaks[s], price)
            if price / peaks[s] - 1 <= -0.25:
                cash += positions.pop(s) * (1 - cost)
                peaks.pop(s)
    if day in cp_idx:
        cp = cp_idx[day]
        start_value = cash + sum(positions.values())
        g = by_cp.get(cp)
        held = []
        if g is not None:
            rank_of = dict(zip(g["symbol"], g["rank"]))
            held = sorted([s for s in positions if rank_of.get(s, np.inf) <= TOP], key=rank_of.get)[:TOP]
            for s in g["symbol"]:
                if len(held) >= TOP:
                    break
                if s not in held:
                    held.append(s)
        current = {s: v / start_value for s, v in positions.items()}
        target = {s: 1.0 / len(held) for s in held} if held else {}
        turnover = sum(abs(target.get(s, 0.0) - current.get(s, 0.0)) for s in set(target) | set(current))
        start_value *= 1 - cost * turnover
        peaks = {s: peaks[s] if s in current else data.close[day, data.columns[s]] for s in target}
        positions = {s: start_value * w for s, w in target.items()}
        cash = start_value - sum(positions.values())
    total = cash + sum(positions.values())
    value.iloc[day - first] = total
    weights[dates[day]] = {s: v / total for s, v in positions.items()}
book_r = value.pct_change().fillna(value.iloc[0] - 1)

held_syms = sorted({s for w in weights.values() for s in w} | {"QQQ"})
print("symbols held:", len(held_syms), flush=True)
client = AlpacaData().data
frames = []
for i in range(0, len(held_syms), 50):
    req = StockBarsRequest(symbol_or_symbols=held_syms[i:i + 50], timeframe=TimeFrame.Day,
                           start=datetime(2016, 12, 1), end=datetime(2026, 12, 9), adjustment=Adjustment.ALL,
                           feed=DataFeed.SIP)
    frames.append(client.get_stock_bars(req).df[["open", "close"]].reset_index())
bars = pd.concat(frames)
bars["day"] = pd.to_datetime(bars["timestamp"]).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
o = bars.pivot_table(index="day", columns="symbol", values="open")
c = bars.pivot_table(index="day", columns="symbol", values="close")
idx = value.index
o, c = o.reindex(idx), c.reindex(idx)
intraday = c / o - 1
overnight = o / c.shift(1) - 1

rows = []
prev = None
for d in idx:
    w = weights.get(prev, {}) if prev is not None else {}
    rid = sum(wt * intraday.at[d, s] for s, wt in w.items() if pd.notna(intraday.at[d, s]))
    ron = sum(wt * overnight.at[d, s] for s, wt in w.items() if pd.notna(overnight.at[d, s]))
    gap = max([abs(overnight.at[d, s]) for s in w if pd.notna(overnight.at[d, s])], default=0.0)
    rows.append({"day": d, "exposure": sum(w.values()), "intraday": rid, "overnight": ron, "max_gap": gap,
                 "n": len(w)})
    prev = d
res = pd.DataFrame(rows).set_index("day")
res["book"] = book_r
res["qqq_intraday"] = intraday["QQQ"].fillna(0.0)
res["qqq_overnight"] = overnight["QQQ"].fillna(0.0)
qqq_c = close["QQQ"]
res["qqq_above_200"] = (qqq_c > qqq_c.rolling(200).mean()).shift(1).reindex(idx).fillna(False)
res.to_pickle(OUT)
print("check: book vs (1+on)(1+id)-1 corr",
      round(np.corrcoef(res["book"].iloc[1:], ((1 + res["overnight"]) * (1 + res["intraday"]) - 1).iloc[1:])[0, 1], 3))
