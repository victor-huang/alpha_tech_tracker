"""Paper default (Large 15 with slots, doubler switch to the top 7, market cash rule) with extra intraday exposure:
held normally overnight, and levered to L x from the open to the close on day-trading margin (no interest), 2017-2026.

Holdings at each close are the book's (as topn_test.py), the top 7 while the switch is off, nothing while the cash rule
is out. Their next-day intraday return (open -> close, Alpaca Adjustment.ALL daily bars) is added (L - 1) times; the
extra shares cost COST bps a side each day (buy at the open, sell at the close). Also: the gated version (only while
QQQ closed above its 200-day average the day before) and the intraday / overnight split of the plain default.
usage (repo root): PYTHONPATH=. python .../default_intraday.py TOPN_PICKLE OUT_DIR
TOPN_PICKLE = topn_test.py's output (its default_slots_15_top7 column is the plain default)."""
import os
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

from alpha_tech_tracker.research import cash_rule
from alpha_tech_tracker.research.paper_lists import DOUBLER_RETURN, DOUBLER_SHARE_MIN
from alpha_tech_tracker.research.ranking_exits import EXIT_RULES, _exit_fires, daily_data
from alpha_tech_tracker.research.recommended_rules import RECOMMENDED, prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant
from alpha_tech_tracker.research.top_performers import AlpacaData
from alpha_tech_tracker.research.walk_forward_tuning import Setting, variant_for

TOPN, OUT = sys.argv[1], sys.argv[2]
YEARS = list(range(2017, 2027))
TOP = 15
LEVERAGES = (2.0, 3.0)
COSTS_BPS = (0, 2, 5, 10)
TOP7 = {
    2017: "AAPL GOOGL MSFT AMZN META INTC CMCSA", 2018: "AAPL GOOGL MSFT AMZN META INTC CMCSA",
    2019: "MSFT AAPL AMZN GOOGL META INTC CSCO", 2020: "AAPL MSFT GOOGL AMZN META INTC CSCO",
    2021: "AAPL MSFT AMZN GOOGL META TSLA NVDA", 2022: "AAPL MSFT GOOGL AMZN TSLA META NVDA",
    2023: "AAPL MSFT GOOGL AMZN TSLA NVDA META", 2024: "AAPL MSFT GOOGL AMZN NVDA META TSLA",
    2025: "AAPL NVDA MSFT GOOGL AMZN META TSLA", 2026: "NVDA AAPL GOOGL MSFT AMZN META AVGO",
}
FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]

args = parse_args(["--years", *map(str, YEARS), "--today", "2026-12-04"])
inputs = prepare_inputs(args)
cost = args.cost_bps / 1e4
panel = prepare_recommended_panel(inputs.panel, inputs.close)
rule = EXIT_RULES[RECOMMENDED["Large"][2]]
checkpoints = [cp for cp in inputs.checkpoints if cp.year in YEARS]
close = inputs.close
data = daily_data(close[inputs.symbols], inputs.dollar_volume[inputs.symbols])
dates = data.dates
first = dates.get_indexer([checkpoints[0]])[0]
cp_idx = {dates.get_indexer([cp])[0]: cp for cp in checkpoints}
idx = dates[first:]

ranked = rank_variant(panel, variant_for(Setting(lookback=180, vol_power=0.5, clean=False, slots=True)), TOP)
ranked = ranked[ranked["tier"] == "Large"]
by_cp = {cp: g.sort_values("rank") for cp, g in ranked.groupby("checkpoint")}
positions, peaks, cash = {}, {}, 1.0
book_weights = {}
for day in range(first, len(dates)):
    if day > first:
        for s in list(positions):
            j = data.columns[s]
            positions[s] *= 1 + data.returns[day, j]
            peaks[s] = max(peaks[s], data.close[day, j])
            if _exit_fires(rule, data.close[day, j], data.ma50[day, j], peaks[s], data.down_jump[day, j]):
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
    book_weights[dates[day]] = {s: v / total for s, v in positions.items()}

share = {}
for cp in checkpoints:
    tier = panel[(panel["checkpoint"] == cp) & (panel["tier"] == "Large")]["ret_250d"]
    share[cp] = (tier >= DOUBLER_RETURN).sum() / len(tier) if len(tier) else 0.0
w_book = (pd.Series(share).reindex(idx, method="ffill") >= DOUBLER_SHARE_MIN).astype(float)
full_qqq = close["QQQ"].dropna()
state = cash_rule.cash_rule(full_qqq, inputs.dollar_volume["QQQ"].reindex(full_qqq.index) / full_qqq)
out_next = state["in_cash"].reindex(idx).fillna(False).astype(bool)
above200 = (full_qqq > full_qqq.rolling(200).mean()).reindex(idx).fillna(False)


def held_at(d):
    """Stock weights held from the close of d into the next session."""
    if out_next[d]:
        return {}
    if w_book[d] == 1.0:
        return book_weights[d]
    names = TOP7[d.year].split()
    return {n: 1.0 / len(names) for n in names}


held = {d: held_at(d) for d in idx}
syms = sorted({s for w in held.values() for s in w} | {"QQQ"})
client = AlpacaData().data
frames = []
for i in range(0, len(syms), 50):
    req = StockBarsRequest(symbol_or_symbols=syms[i:i + 50], timeframe=TimeFrame.Day, start=datetime(2016, 12, 1),
                           end=datetime(2026, 12, 9), adjustment=Adjustment.ALL, feed=DataFeed.SIP)
    frames.append(client.get_stock_bars(req).df[["open", "close"]].reset_index())
bars = pd.concat(frames)
bars["day"] = pd.to_datetime(bars["timestamp"]).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
o = bars.pivot_table(index="day", columns="symbol", values="open").reindex(index=idx, columns=syms)
c = bars.pivot_table(index="day", columns="symbol", values="close").reindex(index=idx, columns=syms)
intraday, overnight = c / o - 1, o / c.shift(1) - 1
missing = [s for s in syms if c[s].isna().all()]
print("no Alpaca daily bars:", missing, flush=True)

rows = []
for prev, d in zip(idx[:-1], idx[1:]):
    w = held[prev]
    rows.append({"day": d, "exposure": sum(w.values()),
                 "intraday": sum(wt * intraday.at[d, s] for s, wt in w.items() if pd.notna(intraday.at[d, s])),
                 "overnight": sum(wt * overnight.at[d, s] for s, wt in w.items() if pd.notna(overnight.at[d, s])),
                 "gated": bool(above200[prev])})
split = pd.DataFrame(rows).set_index("day")
base = pd.read_pickle(TOPN)["default_slots_15_top7"].reindex(split.index).fillna(0.0)
split["default"] = base
split.to_pickle(os.path.join(OUT, "default_intraday.pkl"))
print("check: default vs (1+overnight)(1+intraday)-1 corr",
      round(np.corrcoef(base, (1 + split.overnight) * (1 + split.intraday) - 1)[0, 1], 3), flush=True)


def stats(r):
    eq = (1 + r).cumprod()
    yr = {y: ((1 + g).prod() - 1) * 100 for y, g in r.groupby(r.index.year)}
    return {"CAGR %": (eq.iloc[-1] ** (252 / len(r)) - 1) * 100, "max DD %": ((eq / eq.cummax()) - 1).min() * 100,
            "worst day %": r.min() * 100, **yr}


on = split.exposure > 0
res = [{"version": "plain default", **stats(base)},
       {"version": "its intraday part only", **stats(split.intraday)},
       {"version": "its overnight part only", **stats(split.overnight)}]
for lev in LEVERAGES:
    for bps in COSTS_BPS:
        extra = (lev - 1) * (split.intraday - 2 * bps / 1e4 * split.exposure)
        res.append({"version": f"{lev:g}x intraday, {bps} bps", **stats(base + extra.where(on, 0.0))})
        res.append({"version": f"{lev:g}x intraday, {bps} bps, QQQ > 200d only",
                    **stats(base + extra.where(on & split.gated, 0.0))})
table = pd.DataFrame(res)
table.to_csv(os.path.join(OUT, "default_intraday.csv"), index=False)
pd.set_option("display.width", 250)
print(table.round(1).to_string(index=False))
