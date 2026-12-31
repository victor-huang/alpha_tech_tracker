"""Buy a dip after 10:30 and sell the close: which dips, picked on 2020-25, hold in 2026 and in 2016-19?  One trade a day at a bar's close.
Dip measures in ADR (20 sessions): below the day's high so far, below the open, below yesterday's close; bought at once or on the turn
(a close above the last bar's high); by daily context.  "Against the clock" = $ a trade above buying every day of the period at the same time.
$10k a trade.  2016-01 .. 2019-09 comes from Alpaca (saved as m5_2016_<T>.pkl in the output folder).  Run from the repo root.
usage: dip_buy.py TICKER [--cost 5]"""
import argparse
import os
import sys
from datetime import date, datetime
from pathlib import Path

os.environ["LAB_START"] = "2016-01-04"
B = "alpha_tech_tracker/op_momentum_strategy/analysis_scripts/"
sys.path[:0] = [B + "ten_ticker_intraday_dec_2026", B]
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument("ticker"); ap.add_argument("--cost", type=float, default=5)
OUT = Path("logs/stock_pattern_20261212")


def old_bars(t):
    p = OUT / f"m5_2016_{t}.pkl"
    if p.exists():
        return pd.read_pickle(p)
    from concurrent.futures import ThreadPoolExecutor
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    cli = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
    get = lambda y: cli.get_stock_bars(StockBarsRequest(symbol_or_symbols=t, start=datetime(y, 1, 1), end=datetime(y, 12, 31) if y < 2019 else datetime(2019, 9, 25), feed=DataFeed.SIP,
                                                        timeframe=TimeFrame(5, TimeFrameUnit.Minute), adjustment=Adjustment.SPLIT)).df.reset_index()
    with ThreadPoolExecutor(4) as ex: x = pd.concat(ex.map(get, range(2016, 2020)))
    x.index = pd.DatetimeIndex(x.timestamp).tz_convert("America/New_York"); x = x[["open", "high", "low", "close"]].between_time("09:30", "15:59").sort_index(); x.to_pickle(p); return x


def days_table(t):
    """Daily facts and the 78 five-minute highs, lows and closes of each full session, 2016 on (each part has its own warm-up)."""
    import hgtp_replay as h
    grid = pd.date_range("2000-01-03 09:30", periods=78, freq="5min").time; new, old = {}, {}
    for d, z in old_bars(t).groupby(lambda i: i.date()):
        z = z.copy(); z.index = z.index.time; full = len(z) >= 70 and z.index[-1] >= grid[-3]
        old[pd.Timestamp(d)] = (z.open.iloc[0], z.reindex(grid).assign(close=lambda q: q.close.ffill()) if full else None, z.high.max(), z.low.min(), z.close.iloc[-1])
    for d, z in h._lab(date(2026, 12, 24)).load(t, full_only=False).items():
        q = pd.DataFrame(dict(high=z.High.values, low=z.Low.values, close=z.Close.values)); new[pd.Timestamp(d)] = (z.Open.values[0], q if len(z) == 78 else None, q.high.max(), q.low.min(), q.close.iloc[-1])
    F, M = [], []
    for part in (old, new):
        f = pd.DataFrame({d: dict(o=v[0], h=v[2], l=v[3], c=v[4], ok=v[1] is not None) for d, v in sorted(part.items())}).T.infer_objects()
        f["pc"], f["adr"], f["ma20"] = f.c.shift(), (f.h - f.l).astype(float).rolling(20).mean().shift(), f.c.astype(float).rolling(20).mean().shift()
        f = f[f.ok.astype(bool) & f.adr.notna()]
        for d in f.index:
            q = part[d][1]; c = q.close.values.astype(float); M.append((np.fmax(q.high.values.astype(float), c), np.fmin(q.low.values.astype(float), c), c))
        F.append(f)
    f = pd.concat(F).astype(float); return f, np.array([m[0] for m in M]), np.array([m[1] for m in M]), np.array([m[2] for m in M])


def signals(f, H, L, C, first=12, last=59):
    """{rule: entry bar of each day, -1 = none}.  first 12 = the bar closing 10:35, last 59 = 14:30."""
    adr = f.adr.values[:, None]; o, pc = f.o.values[:, None], f.pc.values[:, None]; hi = np.maximum.accumulate(H, 1); t = np.arange(78)
    dep = {"below the high": (hi - C) / adr, "below the open": (o - C) / adr, "below yesterday's close": (pc - C) / adr}
    turn = np.c_[np.zeros(len(C), bool), C[:, 1:] > H[:, :-1]]; win = (t >= first) & (t <= last)
    gd = f.o.values < f.pc.values; up = f.pc.values > f.ma20.values
    ctx = {"any day": np.ones(len(f), bool), "gap down": gd, "gap up": ~gd, "above MA20": up, "below MA20": ~up}; R = {}
    for n, x in dep.items():
        for k in ((.3, .5, .75, 1.) if n == "below the high" else (.1, .25, .5, .75)):
            hit = x >= k; seen = np.logical_or.accumulate(hit, 1)
            for how, m in (("at once", hit & win), ("on the turn", seen & turn & win)):
                b = np.where(m.any(1), m.argmax(1), -1)
                for c, w in ctx.items(): R[f"{k:g} ADR {n}, {how} | {c}"] = np.where(w, b, -1)
    return R


def main():
    a = ap.parse_args(); f, H, L, C = days_table(a.ticker); R = signals(f, H, L, C); y = f.index.year; last = C[:, -1:]; P = (last / C - 1) * 1e4 - a.cost
    per = {"2016-19": y < 2020, "2020-25": (y >= 2020) & (y < 2026), "2026": y == 2026}; clock = {k: P[m].mean(0) for k, m in per.items()}; rows = []
    for n, b in R.items():
        r = dict(rule=n); g = b >= 0; p = np.where(g, P[np.arange(len(b)), b], np.nan)
        for k, m in per.items():
            q = p[m & g]; r.update({f"{k} n": len(q), f"{k} $": q.sum(), f"{k} avg": q.mean() if len(q) else np.nan, f"{k} t": q.mean() / q.std() * len(q) ** .5 if len(q) > 5 else np.nan, f"{k} vs clock": (q - clock[k][b[m & g]]).mean() if len(q) else np.nan})
        yr = pd.Series(p, f.index).groupby(y).sum(); r["years up"] = f"{(yr > 0).sum()}/11"; r["won 26"] = np.nanmean(p[per["2026"]] > 0) if 0 else (p[per["2026"] & g] > 0).mean(); r["years"] = yr.round(0).astype(int).to_dict(); r["time"] = np.median(b[g]); rows.append(r)
    T = pd.DataFrame(rows).set_index("rule"); print(f"{a.ticker}: {len(f)} sessions {({k: int(m.sum()) for k, m in per.items()})}, {len(T)} dip rules, cost {a.cost:.0f} bps")
    print("buying every day at a fixed time, $ a trade to the close: " + " | ".join(f"{k} " + " ".join(f"{s} {clock[k][b]:+.0f}" for s, b in (("09:35", 0), ("10:35", 12), ("11:30", 23), ("13:00", 41), ("14:30", 59))) for k in per))
    show = lambda i: print("  " + f"{i:52s}" + " | ".join(f"{k} {T.loc[i, k + ' $']:+7,.0f}/{T.loc[i, k + ' n']:<4d}{T.loc[i, k + ' avg']:+4.0f} t{T.loc[i, k + ' t']:+.1f} clock {T.loc[i, k + ' vs clock']:+4.0f}" for k in per) + f" | up {T.loc[i, 'years up']} entry {pd.Timestamp('2000-01-01 09:35') + pd.Timedelta(minutes=5 * T.loc[i, 'time']):%H:%M}")
    E = T[(T["2020-25 n"] >= 90) & (T["2026 n"] >= 15) & (T["2016-19 n"] >= 40)]; pick = E.sort_values("2020-25 t", ascending=False)
    print("\nbest 15 picked on 2020-25 (by t), then 2026 and 2016-19"); [show(i) for i in pick.index[:15]]
    for k in ("2026", "2016-19"): print(f"   top 15 in {k}: average {pick[k + ' avg'][:15].mean():+.0f} a trade, {(pick[k + ' $'][:15] > 0).sum()} positive; all {len(E)} rules {E[k + ' avg'].mean():+.0f}, {(E[k + ' $'] > 0).mean():.0%} positive; rank correlation with 2020-25 {E['2020-25 avg'].rank().corr(E[k + ' avg'].rank()):+.2f}")
    print("\nbest 10 of 2026 by $"); [show(i) for i in E.sort_values("2026 $", ascending=False).index[:10]]
    good = E[(E["2016-19 $"] > 0) & (E["2020-25 $"] > 0) & (E["2026 $"] > 0)]; print(f"\npositive in all three periods: {len(good)} of {len(E)}"); [show(i) for i in good.assign(w=good[[k + " t" for k in per]].min(1)).sort_values("w", ascending=False).index[:12]]
    rng = np.random.default_rng(4); idx = [list(T.index).index(i) for i in E.index]; Bm = np.array([list(R.values())[i] for i in idx]); g = Bm >= 0; Q = np.where(g, P[np.arange(len(f))[None], np.maximum(Bm, 0)] + a.cost, 0); m = per["2020-25"]; n = g[:, m].sum(1); best, both = [], []
    for _ in range(300):
        s = rng.choice([-1., 1.], len(f)); X = Q * s - a.cost * g; x = X[:, m]; best.append((x.sum(1) / np.sqrt((x ** 2).sum(1))).max()); both.append(np.all([X[:, w].sum(1) > 0 for w in per.values()], 0).mean())
    real = (lambda x: (x.sum(1) / np.sqrt((x ** 2).sum(1))).max())((Q - a.cost * g)[:, m]); print(f"\nluck: best 2020-25 t {real:.2f}, random day directions do as well {np.mean(np.array(best) >= real):.0%}; positive in all three periods {len(good) / len(E):.0%}, luck {np.median(both):.0%} (5-95% {np.percentile(both, 5):.0%}-{np.percentile(both, 95):.0%})")


if __name__ == "__main__":
    main()
