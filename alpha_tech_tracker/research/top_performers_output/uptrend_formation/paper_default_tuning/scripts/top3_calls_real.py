"""Real-print 10%-ITM call sleeve (2024-03 onward) vs the model on the same contracts; based on the modeled on the large_top3 holdings beside the paper default, 2017-2026 (Black-Scholes, IV =
60-day realized vol x markup). The sleeve is reset to its target share of the account at each checkpoint."""
import os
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



from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import OptionHistoricalDataClient
from alpaca.data.requests import OptionBarsRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.enums import AssetStatus
from datetime import datetime

from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient, is_standard_contract
from alpha_tech_tracker.research.top_performers import AlpacaData

START = pd.Timestamp("2024-03-01")
win = idx[idx >= START]
cp_win = [d for d in win if d in cps]
win = win[win >= cp_win[0]]


def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def call(S, K, T, r, v):
    if T <= 0:
        return max(S - K, 0.0)
    d1 = (log(S / K) + (r + v * v / 2) * T) / (v * sqrt(T))
    return S * ncdf(d1) - K * exp(-r * T) * ncdf(d1 - v * sqrt(T))


def implied(price, S, K, T, r):
    lo, hi = 0.01, 5.0
    if price <= call(S, K, T, r, lo) or price >= call(S, K, T, r, hi):
        return np.nan
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if call(S, K, T, r, mid) < price else (lo, mid)
    return (lo + hi) / 2


held_names = sorted({n for d in win for n in holdings[d]})
stock = AlpacaData().data
frames = []
for i in range(0, len(held_names), 50):
    req = StockBarsRequest(symbol_or_symbols=held_names[i:i + 50], timeframe=TimeFrame.Day, start=datetime(2024, 1, 1),
                           end=datetime(2026, 12, 6), adjustment=Adjustment.RAW, feed=DataFeed.SIP)
    frames.append(stock.get_stock_bars(req).df[["close", "vwap"]].reset_index())
sb = pd.concat(frames)
sb["day"] = pd.to_datetime(sb["timestamp"]).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
raw_c = sb.pivot_table(index="day", columns="symbol", values="close").reindex(win).ffill(limit=5)
raw_v = sb.pivot_table(index="day", columns="symbol", values="vwap").reindex(win)
factor = (raw_c / px.reindex(win)[raw_c.columns])
split_next = (factor.shift(-1) / factor - 1).abs() > 0.15

api = AlpacaAPIClient(is_paper_trading=True)
contract_cache = {}


def pick_contract(name, d):
    S = raw_c.at[d, name]
    key = (name, d)
    if key not in contract_cache:
        found = []
        for status in (AssetStatus.ACTIVE, AssetStatus.INACTIVE):
            found += api.get_options_contracts(name, expiration_date_gte=(d + timedelta(days=40)).date(),
                                               expiration_date_lte=(d + timedelta(days=85)).date(), option_type="call",
                                               strike_price_gte=f"{0.75 * S:.2f}", strike_price_lte=f"{1.08 * S:.2f}", limit=10000,
                                               fetch_all_pages=True, status=status)
        found = [c for c in found if is_standard_contract(c, name)]
        if not found:
            contract_cache[key] = None
        else:
            exp_best = min({c["expiration_date"] for c in found},
                           key=lambda e: abs((pd.Timestamp(e) - d).days - 60))
            same = [c for c in found if c["expiration_date"] == exp_best]
            c = min(same, key=lambda c: abs(c["strike_price"] - 0.9 * S))
            contract_cache[key] = {"symbol": c["symbol"], "K": c["strike_price"], "expiry": pd.Timestamp(exp_best),
                                   "chain": [(x["symbol"], x["strike_price"]) for x in same]}
    return contract_cache[key]


def build_legs(gate):
    legs, open_legs = [], {}
    for d in win:
        on = True if gate == "none" else bool(~in_cash[d])
        want = [n for n in holdings[d] if not np.isnan(raw_c.at[d, n])] if (on and d in cps) else None
        for n in list(open_legs):
            leg = open_legs[n]
            dte = (leg["expiry"] - d).days
            split_soon = bool(split_next.at[d, n]) if n in split_next.columns else False
            if n not in holdings[d] or not on or split_soon or (want is not None and (n not in want or dte < 21)):
                leg["close"] = d
                legs.append(open_legs.pop(n))
        if want is not None:
            for n in want:
                if n in open_legs or (n in split_next.columns and bool(split_next.at[d, n])):
                    continue
                c = pick_contract(n, d)
                if c is not None:
                    open_legs[n] = {"name": n, **c, "open": d}
    for leg in open_legs.values():
        leg["close"] = win[-1]
        legs.append(leg)
    return legs


legs_by_gate = {g: build_legs(g) for g in ("none", "cash")}
all_syms = sorted({sym for ls in legs_by_gate.values() for l in ls for sym, _ in l["chain"]})
print("legs:", {g: len(v) for g, v in legs_by_gate.items()}, "contracts:", len(all_syms), flush=True)
opt = OptionHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
obars = {}
for i in range(0, len(all_syms), 50):
    req = OptionBarsRequest(symbol_or_symbols=all_syms[i:i + 50], timeframe=TimeFrame.Day,
                            start=datetime(2024, 2, 1), end=datetime(2026, 12, 6))
    for sym, rows in opt.get_option_bars(req).data.items():
        obars[sym] = {pd.Timestamp(b.timestamp).tz_convert("America/New_York").tz_localize(None).normalize():
                      (b.vwap, b.volume) for b in rows}


IV_LOG = []


def day_iv(leg, d, T):
    """Volume- and strike-distance-weighted implied vol of the same-expiry calls that traded on day d."""
    n, K = leg["name"], leg["K"]
    S = raw_v.at[d, n]
    if np.isnan(S) or T <= 0:
        return None, 0
    num = den = 0.0
    vol_total = 0
    for sym, k in leg["chain"]:
        bar = obars.get(sym, {}).get(d)
        if bar is None or bar[1] <= 0 or not (0.8 * K <= k <= 1.2 * K):
            continue
        iv = implied(bar[0], S, k, T, rate[d])
        if np.isnan(iv):
            continue
        w = bar[1] * exp(-abs(k / K - 1) / 0.05)
        num += w * iv
        den += w
        vol_total += bar[1]
    return (num / den if den > 0 else None), vol_total


def leg_values(leg, mode, markup=1.15):
    """Per-share option value at each close: Black-Scholes at the day's IV read from real prints of nearby strikes
    (carried forward on days with no prints), or the model IV (60-day realized x markup)."""
    n, K = leg["name"], leg["K"]
    days = win[(win >= leg["open"]) & (win <= leg["close"])]
    out, iv_prev, priced = {}, None, 0
    for d in days:
        S = raw_c.at[d, n]
        T = (leg["expiry"] - d).days / 365
        if mode == "model":
            out[d] = call(S, K, T, rate[d], rv.at[d, n] * markup)
            continue
        iv, vol = day_iv(leg, d, T)
        if iv is not None:
            priced += 1
            IV_LOG.append({"name": n, "day": d, "iv": iv, "rv60": rv.at[d, n], "volume": vol,
                           "entry": d == leg["open"], "exit": d == leg["close"]})
        else:
            iv = iv_prev if iv_prev is not None else rv.at[d, n] * 1.15
        out[d] = call(S, K, T, rate[d], iv)
        iv_prev = iv
    leg.setdefault("priced_days", priced)
    leg.setdefault("days", len(days))
    return pd.Series(out)


def simulate(gate, pct, spread, mode, markup=1.15):
    legs = legs_by_gate[gate]
    vals = [leg_values(l, mode, markup) for l in legs]
    by_open = {}
    for l, v in zip(legs, vals):
        by_open.setdefault(l["open"], []).append((l, v))
    half = spread / 2
    core, side, live, out = 1.0, 0.0, [], []
    for i, d in enumerate(win):
        if i > 0:
            core *= 1 + core_r[d]
            side *= 1 + tb[d]
        still = []
        for l, v, units in live:
            if d > l["close"]:
                continue
            if d == l["close"] and not (d in cps):
                side += units * v[d] * (1 - half)
                continue
            still.append([l, v, units])
        live = still
        if d in cps:
            core += side
            side = 0.0
            closing = [x for x in live if x[0]["close"] == d]
            for l, v, units in closing:
                core += units * v[d] * (1 - half)
            live = [x for x in live if x[0]["close"] != d]
            live += [[l, v, 0.0] for l, v in by_open.get(d, [])]
            total = core + sum(u * v[d] for _, v, u in live)
            per = pct * total / len(live) if live else 0.0
            for x in live:
                l, v, units = x
                delta = per - units * v[d]
                core -= delta + abs(delta) * half
                x[2] = per / v[d]
        out.append(core + side + sum(u * v[d] for _, v, u in live if d in v.index))
    return pd.Series(out, index=win)


def stats(eq):
    r = eq.pct_change().fillna(eq.iloc[0] - 1)
    yr = (1 + r).groupby(r.index.year).prod() - 1
    return eq.iloc[-1] ** (252 / len(eq)) - 1, (eq / eq.cummax() - 1).min(), yr


_ = simulate("none", 0.1, 0.0, "real")
legs = legs_by_gate["none"]
log_df = pd.DataFrame(IV_LOG)
log_df.to_csv(f"{SCRATCH}/top3_calls_real_iv.csv", index=False)
log_df["ratio"] = log_df["iv"] / log_df["rv60"]
print("legs", len(legs), "| entries with prints", int(log_df["entry"].sum()), "| exits with prints", int(log_df["exit"].sum()),
      "| days with prints", sum(l["priced_days"] for l in legs), "of", sum(l["days"] for l in legs))
print("IV / realized 60d over priced days: median", round(log_df["ratio"].median(), 2), "quartiles",
      log_df["ratio"].quantile([.25, .75]).round(2).tolist(), "| at entries", round(log_df.loc[log_df["entry"], "ratio"].median(), 2))
print("by year:", log_df.groupby(log_df["day"].dt.year)["ratio"].median().round(2).to_dict())
IV_LOG.clear()
rows = []
base = (1 + core_r.reindex(win).fillna(0)).cumprod()
c, dd, yr = stats(base)
rows.append({"setup": "paper default only", "CAGR%": 100 * c, "worst%": 100 * dd, **{str(k): 100 * v for k, v in yr.items()}})
for gate in ("none", "cash"):
    for pct in (0.10, 0.15, 0.20):
        for spread in (0.0, 0.01, 0.02, 0.04):
            c, dd, yr = stats(simulate(gate, pct, spread, "real"))
            rows.append({"setup": f"real prints {int(pct*100)}% {gate} spread {spread:.0%}", "CAGR%": 100 * c,
                         "worst%": 100 * dd, **{str(k): 100 * v for k, v in yr.items()}})
        for markup in (1.0, 1.15, 1.3):
            c, dd, yr = stats(simulate(gate, pct, 0.02, "model", markup))
            rows.append({"setup": f"model x{markup} {int(pct*100)}% {gate} spread 2%", "CAGR%": 100 * c,
                         "worst%": 100 * dd, **{str(k): 100 * v for k, v in yr.items()}})
res = pd.DataFrame(rows).round(1)
res.to_csv(f"{SCRATCH}/top3_calls_real.csv", index=False)
pd.set_option("display.width", 250)
print(res.to_string(index=False))
legs_df = pd.DataFrame([{k: v for k, v in l.items()} for l in legs_by_gate["none"]])
legs_df.to_csv(f"{SCRATCH}/top3_calls_real_legs.csv", index=False)
