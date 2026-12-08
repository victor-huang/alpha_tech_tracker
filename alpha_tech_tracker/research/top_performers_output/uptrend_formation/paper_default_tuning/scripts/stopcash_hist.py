"""Paper default (Large book + doubler switch to top 7 / QQQ + market cash rule), 2017-2026, with and without the
breakout slots, at 15 and 10 names. Signals act the next session; 10 bps per unit traded; 0.1% per switch."""
import sys

import numpy as np
import pandas as pd
import yfinance as yf

import importlib.util
from alpha_tech_tracker.research.ranking_exits import EXIT_RULES, daily_data
from alpha_tech_tracker.research.recommended_rules import RECOMMENDED, prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant
from alpha_tech_tracker.research.walk_forward_tuning import Setting, variant_for

OUT = sys.argv[1]
DOUBLER_RETURN, DOUBLER_SHARE_MIN = 1.0, 0.015
_spec = importlib.util.spec_from_file_location("cash_rule", "/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/research/cash_rule.py")
cash_rule = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cash_rule)
YEARS = list(range(2005, 2020))
SWITCH_COST = 1e-3
TOP7 = {2005: 'MSFT GOOGL INTC CSCO DELL~2013 EBAY QCOM', 2006: 'GOOGL MSFT INTC CSCO AMGN QCOM AAPL', 2007: 'GOOGL MSFT CSCO INTC CMCSA ORCL AAPL', 2008: 'GOOGL MSFT AAPL CSCO INTC ORCL QCOM', 2009: 'GOOGL MSFT CSCO ORCL INTC AAPL AMGN', 2010: 'GOOGL MSFT AAPL CSCO ORCL INTC QCOM', 2011: 'GOOGL AAPL MSFT ORCL INTC CSCO AMZN', 2012: 'GOOGL AAPL MSFT ORCL INTC CSCO QCOM', 2013: 'AAPL GOOGL MSFT ORCL AMZN QCOM CSCO', 2014: 'GOOGL AAPL MSFT AMZN FB INTC QCOM', 2015: 'AAPL MSFT GOOGL FB INTC AMZN CSCO', 2016: 'AAPL GOOGL MSFT AMZN FB INTC GILD', 2017: 'AAPL GOOGL MSFT AMZN FB INTC CMCSA', 2018: 'AAPL GOOGL MSFT AMZN FB INTC CMCSA', 2019: 'MSFT AAPL AMZN GOOGL FB INTC CSCO'}

FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]

args = parse_args(["--years", *map(str, YEARS)])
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


EXITS = {"none": None, "trail15": ("trail", 0.15), "trail20": ("trail", 0.20), "trail25": ("trail", 0.25),
         "trail30": ("trail", 0.30), "trail35": ("trail", 0.35), "ma10": ("ma", 10), "ma20": ("ma", 20), "ma50": ("ma", 50)}
_c5 = close[symbols].ffill(limit=5)
MA = {n: _c5.rolling(n, min_periods=int(n * 0.8)).mean().reindex(dates).values for n in (10, 20, 50)}
EXIT_COUNT = {}


def fires(exit_rule, day, j, price, peak):
    if exit_rule is None:
        return False
    kind, x = exit_rule
    if kind == "trail":
        return price / peak - 1 <= -x
    m = MA[x][day, j]
    return bool(m == m and price < m)


def book_returns(variant, top, exit_rule, tag, mode):
    n_exits = 0
    ranked = rank_variant(panel, variant, top)
    ranked = ranked[ranked["tier"] == "Large"]
    by_cp = {cp: g.sort_values("rank") for cp, g in ranked.groupby("checkpoint")}
    positions, peaks, entry, cash, sleeve = {}, {}, {}, 1.0, 0.0
    sleeve_cost = cost if mode == "qqq" else 0.0
    value = pd.Series(np.nan, index=idx)
    for day in range(first, len(dates)):
        if day > first:
            k = day - first
            if mode == "qqq":
                sleeve *= 1 + qqq_r.iloc[k]
            elif mode == "tbill":
                sleeve *= 1 + tbill.iloc[k]
            for s in positions:
                j = data.columns[s]
                positions[s] *= 1 + data.returns[day, j]
                peaks[s] = max(peaks[s], data.close[day, j])
            stopped = [s for s in positions
                       if fires(exit_rule, day, data.columns[s], data.close[day, data.columns[s]], peaks[s])]
            for s in stopped:
                n_exits += 1
                proceeds = positions.pop(s) * (1 - cost)
                peaks.pop(s)
                entry.pop(s)
                if mode in ("qqq", "tbill"):
                    sleeve += proceeds * (1 - sleeve_cost)
                elif mode == "top3" and positions:
                    best = sorted(positions, key=lambda x: data.close[day, data.columns[x]] / entry[x], reverse=True)[:3]
                    for b in best:
                        positions[b] += proceeds * (1 - cost) / len(best)
                else:
                    cash += proceeds
        if day in cp_idx:
            cp = cp_idx[day]
            start_value = cash + sleeve * (1 - sleeve_cost) + sum(positions.values())
            sleeve = 0.0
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
            current = {s: v / start_value for s, v in positions.items()}
            target = {s: 1.0 / len(held) for s in held} if held else {}
            turnover = sum(abs(target.get(s, 0.0) - current.get(s, 0.0)) for s in set(target) | set(current))
            start_value *= 1 - cost * turnover
            peaks = {s: peaks[s] if s in current else data.close[day, data.columns[s]] for s in target}
            entry = {s: entry[s] if s in current else data.close[day, data.columns[s]] for s in target}
            positions = {s: start_value * w for s, w in target.items()}
            cash = start_value - sum(positions.values())
        value.iloc[day - first] = cash + sleeve + sum(positions.values())
    EXIT_COUNT[tag] = n_exits / (len(value) / 252)
    return value.pct_change().fillna(value.iloc[0] - 1)


qqq_r = close["QQQ"].pct_change().reindex(idx).fillna(0.0)
top7_r = pd.Series(0.0, index=idx)
for y in YEARS:
    names = [n for n in TOP7[y].split() if n in close.columns]
    if len(names) < 7: print('top7 missing', y, set(TOP7[y].split()) - set(names))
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

irx = yf.download("^IRX", start="2004-12-01", end="2020-07-01", progress=False, auto_adjust=False)["Close"]
irx = irx.squeeze() if hasattr(irx, "squeeze") else irx
irx.index = pd.to_datetime(irx.index).tz_localize(None)
tbill = irx.reindex(idx).ffill().bfill() / 100 / 252

series = {"QQQ": qqq_r, "top7": top7_r}
variant = variant_for(Setting(lookback=180, vol_power=0.5, clean=False, slots=True))
for mode in sys.argv[2].split(","):
    for top in (15, 12):
        tag = f"{mode}_{top}"
        b = book_returns(variant, top, EXITS["trail25"], tag, mode)
        series[f"book_{tag}"] = b
        base = w * b + (1 - w) * top7_r - w.diff().abs().fillna(0) * SWITCH_COST
        series[f"default_{tag}"] = base.where(~off, tbill) - flips
        print("done", tag, round(EXIT_COUNT[tag], 1), "exits/yr", flush=True)
df = pd.DataFrame(series)
df["w_book"] = w
df["in_cash"] = off
df.attrs['exits_per_year'] = EXIT_COUNT
df.to_pickle(OUT)
print("book share of days:", round(w.mean(), 3), "cash days:", int(off.sum()))
