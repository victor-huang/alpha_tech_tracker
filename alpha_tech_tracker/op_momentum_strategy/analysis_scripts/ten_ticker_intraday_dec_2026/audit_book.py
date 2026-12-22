"""Independent rebuild of the top3 book's 7 rules from raw 5-min bars (own code, not ticker_switch_lab / pattern_persistence),
compared trade by trade with the persistence pickles. Daily values come from the true previous trading session
(not the previous kept row). Also checks 5-min open/close against Alpaca daily bars. usage: audit_book.py"""
import os
from datetime import date, time, datetime
import numpy as np
import pandas as pd
import sys
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker/alpha_tech_tracker/op_momentum_strategy/analysis_scripts/intraday_pattern_dec_2026")
from alpaca.data.enums import DataFeed, Adjustment  # noqa: E402
from alpaca.data.historical import StockHistoricalDataClient  # noqa: E402
from alpaca.data.requests import StockBarsRequest  # noqa: E402
from alpaca.data.timeframe import TimeFrame  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars  # noqa: E402
import sndk_patterns as sp  # noqa: E402

END = date(2026, 12, 18)


def bars(t):
    ps = [fetch_bars([t], date(2019, 10, 1), date(2024, 12, 31), source="alpaca", feed=DataFeed.SIP),
          fetch_bars([t], date(2024, 11, 1), END, source="alpaca", feed=DataFeed.SIP)]
    df = pd.concat([p[t] for p in ps if t in p and p[t] is not None and len(p[t])])
    df = df[~df.index.duplicated()].sort_index()
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    raw = pd.Series(1.0, index=df.index)
    for d_, r in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(d_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= r; raw[pre] = r
    df["raw"] = raw
    return df


def daily(df):
    g = df.groupby(df.index.date)
    d = pd.DataFrame({"o": g.Open.first(), "h": g.High.max(), "l": g.Low.min(), "c": g.Close.last(), "n": g.size(),
                      "raw": g.raw.first()})
    d.index = pd.to_datetime(d.index)
    return d


def rebuild(t):
    df = bars(t); D = daily(df)
    q = daily(bars("QQQ")) if False else None
    # previous trading session (every session with bars, full or not)
    D["pc"] = D.c.shift(1); D["ph"] = D.h.shift(1); D["pl"] = D.l.shift(1); D["po"] = D.o.shift(1)
    rng = D.h - D.l
    full = D.n == 78
    # lab computes ADR / MAs over kept full sessions only; rebuild both ways
    Df = D[full].copy()
    Df["adr"] = (Df.h - Df.l).rolling(20).mean().shift(1)
    Df["ma20"] = Df.c.rolling(20).mean().shift(1); Df["ma50"] = Df.c.rolling(50).mean().shift(1)
    Df["ma50s"] = Df.ma50 - Df.ma50.shift(10)
    Df["pc_row"] = Df.c.shift(1); Df["po_row"] = Df.o.shift(1); Df["ph_row"] = Df.h.shift(1); Df["pl_row"] = Df.l.shift(1)
    Df["adr_row_prev"] = Df.adr.shift(1)
    up = (Df.pc_row > Df.ma50) & (Df.ma20 > Df.ma50) & (Df.ma50s > 0)
    dn = (Df.pc_row < Df.ma50) & (Df.ma20 < Df.ma50) & (Df.ma50s < 0)
    Df["st"] = np.where(up, 1, np.where(dn, -1, 0))
    out = []
    by = {d: x for d, x in df.groupby(df.index.date)}
    for d, r in Df.iterrows():
        x = by[d.date()]
        if d < pd.Timestamp("2020-01-01") or np.isnan(r.adr) or np.isnan(r.ma20) or r.pc_row * r.raw < 10:
            continue
        C = x.Close.values; o0 = x.Open.values[0]
        cost = max(0.15, 1.0 / o0 + 0.05)
        gap = (o0 - r.pc_row) / r.adr
        res = {"day": d, "gap": gap, "true_pc_differs": not np.isclose(r.pc_row, r.pc)}
        # BE gap fade 09:35 -> close
        if abs(gap) > 0.5:
            s = -np.sign(gap); res["gapfade"] = s * (C[77] / C[0] - 1) * 100 - cost
        # agree @10:00 with 0.3 ADR stop on closes
        s5 = np.sign(C[5] - o0); gs = np.sign(gap)
        if abs(gap) > 0.16 and s5 == gs and np.sign(r.pc_row - r.ma20) == s5 and s5 != 0:
            stop = C[5] - s5 * 0.3 * r.adr; ex = C[77]
            for b in range(6, 78):
                if s5 * (C[b] - stop) < 0:
                    ex = C[b]; break
            res["agree"] = s5 * (ex / C[5] - 1) * 100 - cost
        # prev-row based (lab uses the previous kept row)
        po2c = (r.pc_row - r.po_row) / r.adr_row_prev if not np.isnan(r.adr_row_prev) else np.nan
        if r.st == -1 and abs(po2c) > 0.8:
            s = -np.sign(po2c); res["prevbig"] = s * (C[77] / C[0] - 1) * 100 - cost
        pos = (r.pc_row - r.pl_row) / max(r.ph_row - r.pl_row, 1e-9)
        if r.st == -1 and pos < 0.2:
            res["weak"] = (C[77] / C[0] - 1) * 100 - cost
        if gap < -0.5 and C[0] > o0:
            res["bounce"] = (C[77] / C[0] - 1) * 100 - cost
        out.append(res)
    return pd.DataFrame(out).set_index("day"), D, Df


def pk(t, k, long=False):
    d = pd.read_pickle(f"persistence_{t}{'_long' if long else ''}.pkl")
    return pd.Series(d["X"][:, d["names"].index(k)] / 100, index=pd.to_datetime(d["day"]))


checks = [("QBTS", "agree", "agree@10:00/s|all", False), ("RGTI", "agree", "agree@10:00/s|all", False),
          ("ASTS", "agree", "agree@10:00/s|all", False), ("BE", "gapfade", "gapfade@09:35/c|all", False),
          ("ALAB", "prevbig", "prevbig-fade@09:35/c|ma-down", False), ("ALAB", "weak", "prevweak-buy@09:35/c|ma-down", True)]
cl = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
print("rule          lab trades  rebuild trades  same days  max |diff| %   lab $   rebuild $   trades after a dropped/stale prior session")
cache = {}
for t, mine, key, lg in checks + [("CRWD", "bounce", None, False)]:
    if t not in cache:
        cache[t] = rebuild(t)
    A, D, Df = cache[t]
    if key is None:
        g, dr = pk("CRWD", "gapfade@09:35/c|all", True), pk("CRWD", "drive@09:35/c|all", True)
        L = g.where(g.notna() & dr.notna()).dropna()
    else:
        L = pk(t, key, lg).dropna()
    M = A[mine].dropna() if mine in A else pd.Series(dtype=float)
    both = L.index.intersection(M.index)
    diff = (L[both] - M[both]).abs().max() if len(both) else np.nan
    stale = int(A.loc[M.index, "true_pc_differs"].sum()) if len(M) else 0
    print(f"{t:5s} {mine:8s} {len(L):6d} {len(M):14d} {len(both):10d} {diff:12.6f} {L.sum() * 100:+8.0f} {M.sum() * 100:+10.0f}   {stale}")
    only_l, only_m = L.index.difference(M.index), M.index.difference(L.index)
    if len(only_l) or len(only_m):
        print(f"      only in lab: {[str(x.date()) for x in only_l[:5]]}  only in rebuild: {[str(x.date()) for x in only_m[:5]]}")
# 5-min vs official daily open / close
print("\n5-min first open / last close vs Alpaca daily bar (split-adjusted), 2024-2026 sessions, median and 95th pct |diff| bps")
for t in ["QBTS", "RGTI", "ASTS", "BE", "ALAB", "CRWD"]:
    D = cache[t][1]
    r = StockBarsRequest(symbol_or_symbols=t, timeframe=TimeFrame.Day, start=datetime(2024, 1, 1), end=datetime(2026, 12, 19),
                         adjustment=Adjustment.SPLIT, feed=DataFeed.SIP)
    o = cl.get_stock_bars(r).df.reset_index(); o.index = pd.to_datetime(o.timestamp.dt.tz_convert("America/New_York").dt.date)
    j = D.join(o[["open", "close"]], how="inner"); j = j[j.n == 78]
    do = ((j.o / j.open - 1).abs() * 1e4); dc = ((j.c / j.close - 1).abs() * 1e4)
    print(f"  {t:5s} open: median {do.median():5.1f} p95 {do.quantile(.95):6.1f}   close: median {dc.median():5.1f} p95 {dc.quantile(.95):6.1f}   n {len(j)}")
