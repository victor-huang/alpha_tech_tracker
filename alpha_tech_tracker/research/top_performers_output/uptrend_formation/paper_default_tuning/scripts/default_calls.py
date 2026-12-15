"""The paper default (Large 15 with breakout slots, doubler switch to the top 7 caps, market cash rule) held as deep
in-the-money calls on the nearest monthly expiry at L x the stock exposure, Mar 2024 - Dec 2026 (Alpaca option prints
start Feb 2024).

Holdings: the same book as topn_test.py (25% trailing stop, checkpoints every 10 sessions), recorded at each close; the
account holds the book's names (or the top 7 while the switch is off, nothing while the cash rule is out) for the next
session. Each name: calls on the nearest standard monthly expiry at least MIN_DAYS calendar days away, strike nearest
S x (1 - 1/L) (premium ~ S / L); units = L x the name's book weight x account / S. Resized at checkpoints, rolled when
expiry is within ROLL_DAYS, closed on exits, the cash rule, or the day before a split. Idle money earns T-bills.
Option values: Black-Scholes at 60-day realized vol x MARKUP (deep in the money they are mostly intrinsic); each trade
pays HALF-spread x option value. A print check compares the model with real daily VWAP prints of the exact contracts.
usage (repo root, Alpaca keys set): PYTHONPATH=. python .../default_calls.py OUT_DIR   (env LEVERAGES=1,2,3,
HALF_SPREADS=0.005,0.01,0.02,0.03)"""
import os
import sys
from datetime import datetime, timedelta
from math import erf, exp, log, sqrt

import numpy as np
import pandas as pd
import yfinance as yf
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import OptionHistoricalDataClient
from alpaca.data.requests import OptionBarsRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.enums import AssetStatus

from alpha_tech_tracker.research import cash_rule
from alpha_tech_tracker.research.paper_lists import DOUBLER_RETURN, DOUBLER_SHARE_MIN
from alpha_tech_tracker.research.ranking_exits import EXIT_RULES, _exit_fires, daily_data
from alpha_tech_tracker.research.recommended_rules import RECOMMENDED, prepare_recommended_panel
from alpha_tech_tracker.research.sec_fundamentals import FundamentalsCache
from alpha_tech_tracker.research.selection_filters import parse_args, prepare_inputs, rank_variant
from alpha_tech_tracker.research.top_performers import AlpacaData
from alpha_tech_tracker.research.walk_forward_tuning import Setting, variant_for
from alpha_tech_tracker.trade_api.alpaca_client.client import AlpacaAPIClient, is_standard_contract

OUT = sys.argv[1]
YEARS = list(range(2017, 2027))
TOP = 15
START = pd.Timestamp("2024-03-01")
MIN_DAYS, ROLL_DAYS = 7, 3
MARKUP = 1.1
LEVERAGES = tuple(float(x) for x in os.environ.get("LEVERAGES", "1,2,3").split(","))
HALF_SPREADS = tuple(float(x) for x in os.environ.get("HALF_SPREADS", "0.005,0.01,0.02,0.03").split(","))
TOP7_2024_2026 = {2024: "AAPL MSFT GOOGL AMZN NVDA META TSLA", 2025: "AAPL NVDA MSFT GOOGL AMZN META TSLA",
                  2026: "NVDA AAPL GOOGL MSFT AMZN META AVGO"}
FundamentalsCache.load = lambda self, symbols, today: pd.read_pickle(self.path)["quarters"]


def ncdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def bs_call(S, K, T, r, v):
    if T <= 0 or v <= 0:
        return max(S - K, 0.0)
    d1 = (log(S / K) + (r + v * v / 2) * T) / (v * sqrt(T))
    return S * ncdf(d1) - K * exp(-r * T) * ncdf(d1 - v * sqrt(T))


def is_monthly(day):
    """Standard monthly expiry: the third Friday, or the Thursday before when that Friday is a holiday."""
    return (day.weekday() == 4 and 15 <= day.day <= 21) or (day.weekday() == 3 and 14 <= day.day <= 20)


# ---- the book, as in topn_test.py, with the holdings recorded at each close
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
book_weights, book_value = {}, {}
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
    book_value[dates[day]] = total
book_r = pd.Series(book_value).pct_change().fillna(0.0)

share = {}
for cp in checkpoints:
    tier = panel[(panel["checkpoint"] == cp) & (panel["tier"] == "Large")]["ret_250d"]
    share[cp] = (tier >= DOUBLER_RETURN).sum() / len(tier) if len(tier) else 0.0
w_book = (pd.Series(share).reindex(idx, method="ffill") >= DOUBLER_SHARE_MIN).astype(float)
full_qqq = close["QQQ"].dropna()
state = cash_rule.cash_rule(full_qqq, inputs.dollar_volume["QQQ"].reindex(full_qqq.index) / full_qqq)
out_next = state["in_cash"].reindex(idx).fillna(False).astype(bool)

win = idx[idx >= START]
cps = {d for d in checkpoints if d >= win[0]}


def target_at(d):
    """Stock weights to hold from the close of d."""
    if out_next[d]:
        return {}
    if w_book[d] == 1.0:
        return book_weights[d]
    names = TOP7_2024_2026[d.year].split()
    return {n: 1.0 / len(names) for n in names}


targets = {d: target_at(d) for d in win}
names = sorted({n for t in targets.values() for n in t})
print("window", win[0].date(), win[-1].date(), "| names", len(names), "| cash-rule days out", int(out_next[win].sum()),
      "| switch-off days", int((w_book[win] == 0).sum()), flush=True)

# ---- prices: raw daily closes (options trade on raw prices), realized vol from adjusted closes, T-bill rate
stock = AlpacaData().data
frames = []
for i in range(0, len(names), 50):
    req = StockBarsRequest(symbol_or_symbols=names[i:i + 50], timeframe=TimeFrame.Day, start=datetime(2024, 1, 1),
                           end=datetime(2026, 12, 6), adjustment=Adjustment.RAW, feed=DataFeed.SIP)
    frames.append(stock.get_stock_bars(req).df[["close", "vwap"]].reset_index())
sb = pd.concat(frames)
sb["day"] = pd.to_datetime(sb["timestamp"]).dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
raw_c = sb.pivot_table(index="day", columns="symbol", values="close").reindex(win).ffill(limit=5)
raw_v = sb.pivot_table(index="day", columns="symbol", values="vwap").reindex(win)
adj = close[names].reindex(idx)
rv = (np.log(adj.ffill(limit=5)).diff().rolling(60, min_periods=40).std() * np.sqrt(252)).clip(lower=0.2).ffill()
factor = raw_c / adj.reindex(win)[raw_c.columns]
split_next = (factor.shift(-1) / factor - 1).abs() > 0.15
irx = yf.download("^IRX", start="2024-01-01", end="2026-12-06", progress=False, auto_adjust=False)["Close"]
irx = irx.squeeze() if hasattr(irx, "squeeze") else irx
irx.index = pd.to_datetime(irx.index).tz_localize(None)
rate = irx.reindex(win).ffill().bfill() / 100

api = AlpacaAPIClient(is_paper_trading=True)
_chains = {}


def monthly_chain(name, d):
    """{expiry: [(symbol, strike)]} of the standard monthly calls expiring MIN_DAYS..70 days after d, cached per month."""
    key = (name, d.strftime("%Y-%m"), d.day > 15)
    if key not in _chains:
        found = []
        for status in (AssetStatus.ACTIVE, AssetStatus.INACTIVE):
            found += api.get_options_contracts(name, expiration_date_gte=(d + timedelta(days=1)).date(),
                                               expiration_date_lte=(d + timedelta(days=75)).date(), option_type="call",
                                               limit=10000, fetch_all_pages=True, status=status)
        chain = {}
        for c in found:
            e = pd.Timestamp(c["expiration_date"])
            if is_standard_contract(c, name) and is_monthly(e):
                chain.setdefault(e, []).append((c["symbol"], float(c["strike_price"])))
        _chains[key] = chain
    return _chains[key]


def pick(name, d, lev):
    S = raw_c.at[d, name]
    if np.isnan(S):
        return None
    chain = {e: v for e, v in monthly_chain(name, d).items() if (e - d).days >= MIN_DAYS}
    if not chain:
        return None
    e = min(chain)
    want = S * (1 - 1 / lev)
    itm = [x for x in chain[e] if x[1] < S]
    if not itm:
        return None
    sym, K = min(itm, key=lambda x: abs(x[1] - want))
    return {"symbol": sym, "K": K, "expiry": e}


def value(name, leg, d, S=None):
    S = raw_c.at[d, name] if S is None else S
    return bs_call(S, leg["K"], max((leg["expiry"] - d).days, 0) / 365, rate[d], rv.at[d, name] * MARKUP)


def simulate(lev, half, log_legs=None):
    cash_acc, legs, equity, trades = 1.0, {}, [], 0
    for i, d in enumerate(win):
        if i:
            cash_acc *= 1 + rate[d] / 252
        vals = {n: value(n, leg, d) for n, leg in legs.items()}
        E = cash_acc + sum(leg["units"] * vals[n] for n, leg in legs.items())
        equity.append(E)
        tw = targets[d]
        resize = d in cps or (i and (out_next[win[i - 1]] != out_next[d] or w_book[win[i - 1]] != w_book[d]))
        for n in list(legs):
            leg = legs[n]
            roll = (leg["expiry"] - d).days <= ROLL_DAYS
            split = bool(split_next.at[d, n]) if n in split_next.columns else False
            if n not in tw or roll or split:
                cash_acc += leg["units"] * vals[n] * (1 - half)
                trades += 1
                if log_legs is not None:
                    log_legs.append({**leg, "name": n, "close": d})
                del legs[n]
        for n, wt in tw.items():
            if n not in raw_c.columns or np.isnan(raw_c.at[d, n]) or (n in split_next.columns and split_next.at[d, n]):
                continue
            units_target = lev * wt * E / raw_c.at[d, n]
            if n not in legs:
                c = pick(n, d, lev)
                if c is None:
                    continue
                legs[n] = {**c, "units": 0.0, "open": d}
                vals[n] = value(n, legs[n], d)
            elif not resize:
                continue
            delta = units_target - legs[n]["units"]
            cash_acc -= delta * vals[n] + abs(delta) * vals[n] * half
            legs[n]["units"] = units_target
            trades += 1
    eq = pd.Series(equity, index=win)
    return eq, trades


def stats(eq):
    r = eq.pct_change().fillna(0.0)
    cagr = eq.iloc[-1] ** (252 / len(eq)) - 1
    yr = {y: ((1 + g).prod() - 1) * 100 for y, g in r.groupby(r.index.year)}
    return cagr * 100, (eq / eq.cummax() - 1).min() * 100, yr


rows = []
legs_log = []
for lev in LEVERAGES:
    for half in HALF_SPREADS:
        eq, trades = simulate(lev, half, legs_log if (lev == 3.0 and half == 0.01) else None)
        c, dd, yr = stats(eq)
        rows.append({"leverage": lev, "half spread %": half * 100, "CAGR %": c, "max DD %": dd,
                     "trades/yr": trades / (len(win) / 252), **{str(k): v for k, v in yr.items()}})
        print(rows[-1], flush=True)
res = pd.DataFrame(rows)
res.to_csv(os.path.join(OUT, "default_calls.csv"), index=False)

# ---- print check: model vs real VWAP prints of the 3x contracts
syms = sorted({l["symbol"] for l in legs_log})
opt = OptionHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
prints = {}
for i in range(0, len(syms), 50):
    req = OptionBarsRequest(symbol_or_symbols=syms[i:i + 50], timeframe=TimeFrame.Day, start=datetime(2024, 2, 1),
                            end=datetime(2026, 12, 6))
    for sym, bars in opt.get_option_bars(req).data.items():
        prints[sym] = {pd.Timestamp(b.timestamp).tz_convert("America/New_York").tz_localize(None).normalize(): (b.vwap, b.volume)
                       for b in bars}
check = []
for l in legs_log:
    for d in win[(win >= l["open"]) & (win <= l["close"])]:
        bar = prints.get(l["symbol"], {}).get(d)
        S = raw_v.at[d, l["name"]] if l["name"] in raw_v.columns else np.nan
        if bar is None or np.isnan(S):
            continue
        model = value(l["name"], l, d, S=S)
        check.append({"name": l["name"], "day": d, "print": bar[0], "volume": bar[1], "model": model,
                      "intrinsic": max(S - l["K"], 0), "gap %": (bar[0] / model - 1) * 100})
chk = pd.DataFrame(check)
chk.to_csv(os.path.join(OUT, "default_calls_print_check.csv"), index=False)
leg_days = sum(len(win[(win >= l["open"]) & (win <= l["close"])]) for l in legs_log)
print(f"\n3x legs {len(legs_log)}, leg-days {leg_days}, days with a print {len(chk)} ({len(chk) / max(leg_days, 1):.0%})")
if len(chk):
    print("print vs model gap %: median", round(chk["gap %"].median(), 2), "quartiles",
          chk["gap %"].quantile([.25, .75]).round(2).tolist(), "| median daily volume", chk["volume"].median())
    chk["tv % of S"] = (chk["print"] - chk["intrinsic"]) / (chk["intrinsic"] + 1e-9)
pd.set_option("display.width", 250)
print(res.round(1).to_string(index=False))
