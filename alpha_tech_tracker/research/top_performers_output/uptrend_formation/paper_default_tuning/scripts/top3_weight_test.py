"""Paper default (Large 15 with slots + doubler switch to the top 7 + market cash rule), 2017-2026, with the book's
top 3 names at each checkpoint given TOP3_SHARES of the book and the other TOP - 3 splitting the rest equally
(TOP=15 default; 3 / TOP = equal weights). Rebalanced to these weights at every checkpoint; 10 bps per unit traded.
TOP3_BY=score (default): the 3 held names with the best 180-day score; rank: the book's ranks 1-3, which with
breakout slots on are the big-jump slot names.
usage (repo root): PYTHONPATH=. python .../top3_weight_test.py OUT.pkl   (env TOP3_SHARES=0.2,0.3,0.4,0.5,0.6)"""
import os
import sys

import numpy as np
import pandas as pd
import yfinance as yf

from alpha_tech_tracker.research import cash_rule
from alpha_tech_tracker.research.paper_lists import DOUBLER_RETURN, DOUBLER_SHARE_MIN
from alpha_tech_tracker.research.ranking_exits import EXIT_RULES, _exit_fires, daily_data
from alpha_tech_tracker.research.recommended_rules import RECOMMENDED, prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant
from alpha_tech_tracker.research.walk_forward_tuning import Setting, variant_for

OUT = sys.argv[1]
TOP3_BY = os.environ.get("TOP3_BY", "score")
TOP = int(os.environ.get("TOP", "15"))
YEARS = list(range(2017, 2027))
SWITCH_COST = 1e-3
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
symbols = inputs.symbols
data = daily_data(close[symbols], inputs.dollar_volume[symbols])
dates = data.dates
first = dates.get_indexer([checkpoints[0]])[0]
cp_idx = {dates.get_indexer([cp])[0]: cp for cp in checkpoints}
idx = dates[first:]


def book_returns(variant, top, top3_share):
    ranked = rank_variant(panel, variant, top)
    ranked = ranked[ranked["tier"] == "Large"]
    by_cp = {cp: g.sort_values("rank") for cp, g in ranked.groupby("checkpoint")}
    positions, peaks, cash = {}, {}, 1.0
    value = pd.Series(np.nan, index=idx)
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
        if day in cp_idx:
            cp = cp_idx[day]
            start_value = cash + sum(positions.values())
            g = by_cp.get(cp)
            held = []
            if g is not None:
                rank_of = dict(zip(g["symbol"], g["rank"]))
                held = sorted([s for s in positions if rank_of.get(s, np.inf) <= top], key=rank_of.get)[:top]
                for s in g["symbol"]:
                    if len(held) >= top:
                        break
                    if s not in held:
                        held.append(s)
                order_of = rank_of if TOP3_BY == "rank" else {k: -v for k, v in zip(g["symbol"], g["score"])}
                held.sort(key=order_of.get)
            current = {s: v / start_value for s, v in positions.items()}
            target = weights(held, top3_share)
            turnover = sum(abs(target.get(s, 0.0) - current.get(s, 0.0)) for s in set(target) | set(current))
            start_value *= 1 - cost * turnover
            peaks = {s: peaks[s] if s in current else data.close[day, data.columns[s]] for s in target}
            positions = {s: start_value * w for s, w in target.items()}
            cash = start_value - sum(positions.values())
        value.iloc[day - first] = cash + sum(positions.values())
    return value.pct_change().fillna(value.iloc[0] - 1)


def weights(held, top3_share):
    if len(held) <= 3:
        return {s: 1.0 / len(held) for s in held}
    rest = (1.0 - top3_share) / (len(held) - 3)
    return {s: top3_share / 3 if i < 3 else rest for i, s in enumerate(held)}


qqq_r = close["QQQ"].pct_change().reindex(idx).fillna(0.0)
top7_r = pd.Series(0.0, index=idx)
for y in YEARS:
    names = TOP7[y].split()
    r = close[names].pct_change().reindex(idx)
    m = idx.year == y
    top7_r[m] = r[m].fillna(0.0).mean(axis=1)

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
flips = off.astype(int).diff().abs().fillna(0) * SWITCH_COST

irx = yf.download("^IRX", start="2016-12-01", end="2026-12-06", progress=False, auto_adjust=False)["Close"]
irx = irx.squeeze() if hasattr(irx, "squeeze") else irx
irx.index = pd.to_datetime(irx.index).tz_localize(None)
tbill = irx.reindex(idx).ffill().bfill() / 100 / 252

series = {"QQQ": qqq_r, "top7": top7_r}
variant = variant_for(Setting(lookback=180, vol_power=0.5, clean=False, slots=True))
for share3 in [float(x) for x in os.environ.get("TOP3_SHARES", "0.2,0.3,0.4,0.5,0.6").split(",")]:
    b = book_returns(variant, TOP, share3)
    series[f"book_top3_{share3:g}"] = b
    base = w * b + (1 - w) * top7_r - w.diff().abs().fillna(0) * SWITCH_COST
    series[f"default_top3_{share3:g}"] = base.where(~off, tbill) - flips
    print("done", share3, flush=True)
df = pd.DataFrame(series)
df["w_book"] = w
df["in_cash"] = off
df.to_pickle(OUT)
print("book share of days:", round(w.mean(), 3), "cash days:", int(off.sum()))
