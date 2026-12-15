"""Modeled 10%-ITM call sleeve on the large_top3 holdings beside the paper default, 2017-2026 (Black-Scholes, IV =
60-day realized vol x markup). The sleeve is reset to its target share of the account at each checkpoint."""
import itertools
import sys
from datetime import timedelta
from math import erf, exp, log, sqrt

import numpy as np
import pandas as pd
import yfinance as yf

from alpha_tech_tracker.research.concentration import LISTS
from alpha_tech_tracker.research.ranking_exits import daily_data
from alpha_tech_tracker.research.recommended_rules import prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant

SCRATCH = sys.argv[1]
YEARS = list(range(2017, 2027))
TOP = 3
FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]

args = parse_args(["--years", *map(str, YEARS), "--today", "2026-12-04"])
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

# large_top3 book holdings at each close (after stops and the checkpoint)
positions, peaks, cash = {}, {}, 1.0
holdings, book_val = {}, {}
for day in range(first, len(dates)):
    if day > first:
        for s in list(positions):
            j = data.columns[s]
            positions[s] *= 1 + data.returns[day, j]
            peaks[s] = max(peaks[s], data.close[day, j])
            if data.close[day, j] / peaks[s] - 1 <= -0.25:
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
    holdings[dates[day]] = list(positions)
    book_val[dates[day]] = cash + sum(positions.values())
idx = dates[first:]
book_r = pd.Series(book_val).pct_change().fillna(0.0)
names = sorted({s for h in holdings.values() for s in h})
px = close[names].ffill(limit=5)
rv = np.log(px).diff().rolling(60, min_periods=40).std() * np.sqrt(252)
rv = rv.clip(lower=0.20).ffill()
px, rv = px.reindex(idx), rv.reindex(idx)

irx = yf.download("^IRX", start="2016-12-01", end="2026-12-06", progress=False, auto_adjust=False)["Close"]
irx = irx.squeeze() if hasattr(irx, "squeeze") else irx
irx.index = pd.to_datetime(irx.index).tz_localize(None)
rate = irx.reindex(idx).ffill().bfill() / 100
tb = rate / 252

pdf = pd.read_pickle(f"{SCRATCH}/stopcash_main.pkl")
core_r = pdf["default_tbill_15"].reindex(idx).fillna(0.0)
in_cash = pdf["in_cash"].reindex(idx).fillna(False).astype(bool)
book_on = (pdf["w_book"].reindex(idx).fillna(1.0) == 1.0) & ~in_cash
cps = set(checkpoints)


def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def call(S, K, T, r, v):
    if T <= 0:
        return max(S - K, 0.0)
    d1 = (log(S / K) + (r + v * v / 2) * T) / (v * sqrt(T))
    return S * ncdf(d1) - K * exp(-r * T) * ncdf(d1 - v * sqrt(T))


def simulate(pct, instrument, spread, markup, gate):
    """Account value: core (paper default) + sleeve (calls or stock on the top-3 holdings)."""
    half = spread / 2 if instrument == "call" else cost
    core, side_cash, opts = 1.0 - 0.0, 0.0, {}
    out, sleeve_out = [], []

    def price(name, o, d):
        S = px.at[d, name]
        if instrument == "stock":
            return S
        T = (o["expiry"] - d).days / 365
        return call(S, o["K"], T, rate[d], rv.at[d, name] * markup)

    started = False
    for i, d in enumerate(idx):
        if i > 0:
            core *= 1 + core_r[d]
            side_cash *= 1 + tb[d]
        on = True if gate == "none" else (bool(~in_cash[d]) if gate == "cash" else bool(book_on[d]))
        for n in list(opts):
            if n not in holdings[d] or not on or np.isnan(px.at[d, n]):
                o = opts.pop(n)
                p = price(n, o, d) if not np.isnan(px.at[d, n]) else o["last"]
                side_cash += o["units"] * p * (1 - half)
            else:
                opts[n]["last"] = price(n, opts[n], d)
        if d in cps:
            started = True
            core += side_cash
            side_cash = 0.0
            sleeve_val = sum(o["units"] * o["last"] for o in opts.values())
            total = core + sleeve_val
            want = [n for n in holdings[d] if not np.isnan(px.at[d, n])] if on else []
            per = pct * total / len(want) if want else 0.0
            for n in list(opts):
                o = opts[n]
                if n not in want or (instrument == "call" and (o["expiry"] - d).days < 21):
                    core += o["units"] * o["last"] * (1 - half)
                    opts.pop(n)
            for n in want:
                if n in opts:
                    o = opts[n]
                    delta = per - o["units"] * o["last"]
                    core -= delta + abs(delta) * half
                    o["units"] = per / o["last"]
                else:
                    S = px.at[d, n]
                    o = {"K": 0.9 * S, "expiry": d + timedelta(days=60)}
                    o["last"] = price(n, o, d)
                    o["units"] = per / o["last"]
                    core -= per * (1 + half)
                    opts[n] = o
        sleeve_val = sum(o["units"] * o["last"] for o in opts.values())
        out.append(core + side_cash + sleeve_val)
        sleeve_out.append(sleeve_val + side_cash)
    return pd.Series(out, index=idx), pd.Series(sleeve_out, index=idx)


def stats(eq):
    r = eq.pct_change().fillna(eq.iloc[0] - 1)
    yr = (1 + r).groupby(r.index.year).prod() - 1
    cagr = eq.iloc[-1] ** (252 / len(eq)) - 1
    return cagr, (eq / eq.cummax() - 1).min(), yr


rows = []
configs = [(0.0, "none", 0, 1.0, "none")]
configs += [(p, "stock", 0, 1.0, g) for p in (0.20,) for g in ("none", "cash")]
configs += [(p, "call", s, m, g) for p, s, m, g in itertools.product((0.10, 0.15, 0.20), (0.01, 0.02, 0.04),
                                                                     (1.0, 1.15, 1.3), ("none", "cash"))]
for pct, inst, spread, markup, gate in configs:
    eq, _ = simulate(pct, "stock" if inst == "none" else inst, spread, markup, gate)
    c, dd, yr = stats(eq)
    rows.append({"sleeve": pct, "instrument": inst, "spread": spread, "iv_markup": markup, "gate": gate,
                 "CAGR%": round(100 * c, 1), "worst_drop%": round(100 * dd, 1),
                 **{str(y): round(100 * v, 1) for y, v in yr.items()}})
res = pd.DataFrame(rows)
res.to_csv(f"{SCRATCH}/top3_calls.csv", index=False)
pd.set_option("display.width", 250)
print(res.to_string(index=False))

# sleeve-alone check: 100% calls on top3 vs the top3 stock book, 2% spread, 1.15 markup, no gate
eq, _ = simulate(1.0, "call", 0.02, 1.15, "none")
c, dd, yr = stats(eq)
cb, ddb, yrb = stats((1 + book_r.reindex(idx).fillna(0)).cumprod())
print("calls alone 2%/1.15:", round(100 * c, 1), round(100 * dd, 1), (yr * 100).round(0).astype(int).tolist())
print("top3 stock alone   :", round(100 * cb, 1), round(100 * ddb, 1), (yrb * 100).round(0).astype(int).tolist())
