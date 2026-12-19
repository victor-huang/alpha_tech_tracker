"""When does "10:00 follow when the gap agrees" make money?  2025-01 .. END, fresh SIP 5-min bars (fetch_bars), SNDK split-adjusted.
Rule: gap = (open - prior close) / ADR; d30 = sign(10:00 close - open); trade d30 at the 10:00 close when gap * d30 > 0.16,
stop 0.3 ADR on a 5-min close, else exit at the close.  $10k a trade, 10 bps RT.
Conditions (known at 10:00): direction, gap size, 30-min move size, 30-min volume vs 20-session average, the stock vs its daily
MA20 / MA50 in the trade's direction, QQQ gap and 30-min move same way, QQQ vs its MA50 (with the trade), ADR% vs its 60-session
median, prior day same way, day of week, the rule's own last 5 trades on this ticker.
Focus SNDK + CRWV; the same table for all 10 tickers pooled as a check.  A condition counts if it is better than the rest in 2025
AND 2026 on SNDK + CRWV, and in both years on the 10-ticker pool.
usage: gap_follow_when.py [END]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp
from drive_fallback import ride

END = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 12, 17)
COST = 10.0
FOCUS = ["SNDK", "CRWV"]
ALL = ["SNDK", "CRWV", "MRNA", "SPOT", "AMD", "META", "APP", "LLY", "PLTR", "COIN"]
bars = fetch_bars(ALL + ["QQQ"], date(2024, 9, 1), END, source="alpaca", feed=DataFeed.SIP)


def sessions(t):
    df = bars[t]
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
        df.loc[pre, "Volume"] *= ratio
    return {d: x for d, x in df.groupby(df.index.date) if len(x) == 78}


q = sessions("QQQ")
qd = sorted(q)
qc = pd.Series({d: q[d].Close.values[-1] for d in qd})
q_ma50 = qc.rolling(50).mean().shift(1)
q_prev = qc.shift(1)
rows = []
for t in ALL:
    g = sessions(t)
    days = sorted(g)
    hi = pd.Series({d: g[d].High.max() for d in days}); lo = pd.Series({d: g[d].Low.min() for d in days})
    cl = pd.Series({d: g[d].Close.values[-1] for d in days})
    adr = (hi - lo).rolling(20).mean().shift(1)
    adr_pct = adr / cl.shift(1)
    adr_med = adr_pct.rolling(60, min_periods=20).median()
    ma20, ma50 = cl.rolling(20).mean().shift(1), cl.rolling(50, min_periods=30).mean().shift(1)
    v30 = pd.Series({d: g[d].Volume.values[:6].sum() for d in days}); v30a = v30.rolling(20).mean().shift(1)
    last5 = []
    for k, d in enumerate(days):
        if k == 0 or d < date(2025, 1, 1) or np.isnan(adr[d]):
            continue
        x = g[d]; o, c = x.Open.values, x.Close.values; a = adr[d]; pc = cl[days[k - 1]]
        gap = (o[0] - pc) / a; d30 = int(np.sign(c[5] - o[0]))
        if d30 == 0 or gap * d30 <= 0.16:
            continue
        b_out, bps, stopped = ride(c, 5, d30, a, None)
        pnl = bps - COST
        qo = q[d].Open.values[0] if d in q else np.nan
        qgap = (qo - q_prev.get(d, np.nan)) / q_prev.get(d, np.nan) * 100 if d in q else np.nan
        q30 = (q[d].Close.values[5] / qo - 1) * 100 if d in q else np.nan
        prev_ret = (pc - cl[days[k - 2]]) if k >= 2 else np.nan
        rows.append(dict(ticker=t, day=pd.Timestamp(d), year=d.year, pnl=pnl, stopped=stopped, held_to_close=b_out == 77,
                         direction="long" if d30 > 0 else "short",
                         gap_adr=gap * d30, m30_adr=abs(c[5] - o[0]) / a, vol30=v30[d] / v30a[d] if v30a[d] > 0 else np.nan,
                         above_ma20_with=(pc - ma20[d]) * d30 > 0, above_ma50_with=(pc - ma50[d]) * d30 > 0 if not np.isnan(ma50[d]) else np.nan,
                         qqq_gap_with=qgap * d30 > 0.1 if not np.isnan(qgap) else np.nan,
                         qqq_30_with=q30 * d30 > 0 if not np.isnan(q30) else np.nan,
                         qqq_trend_with=((qc.get(qd[qd.index(d) - 1]) - q_ma50[d]) * d30 > 0) if d in q and not np.isnan(q_ma50.get(d, np.nan)) else np.nan,
                         vol_regime="high" if adr_pct[d] > adr_med[d] else "low",
                         prev_day_with=prev_ret * d30 > 0 if not np.isnan(prev_ret) else np.nan,
                         dow=pd.Timestamp(d).day_name()[:3],
                         rule_last5_up=(sum(last5[-5:]) > 0) if len(last5) >= 5 else np.nan))
        last5.append(pnl)
r = pd.DataFrame(rows)
r.to_pickle("gap_follow_when.pkl")
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)

f = r[r.ticker.isin(FOCUS)]
print(f"=== SNDK + CRWV, 10:00 follow when the gap agrees, {f.day.min().date()} .. {f.day.max().date()}")
print("totals:", f.groupby(["ticker", "year"]).pnl.agg(["size", "sum"]).round(0).to_dict("index"))
m = f.assign(m=f.day.dt.strftime("%Y-%m")).pivot_table(index="m", columns="ticker", values="pnl", aggfunc=["sum", "size"]).fillna(0)
m.columns = [f"{a} {b}" for a, b in m.columns]
qm = qc.groupby(pd.to_datetime(qc.index).strftime("%Y-%m")).agg(lambda s: (s.iloc[-1] / s.iloc[0] - 1) * 100)
m["both $"] = m["sum CRWV"] + m["sum SNDK"]
m["QQQ month %"] = qm.reindex(m.index).round(1)
print("\nby month ($, trades) with QQQ's move that month:\n", m.round(0).to_string())
print("months positive (both):", f"{(m['both $'] > 0).sum()}/{len(m)}")

conds = {
    "direction": lambda x: x.direction,
    "gap size": lambda x: pd.cut(x.gap_adr, [0.16, 0.4, 0.8, 99], labels=["0.16-0.4 ADR", "0.4-0.8", "> 0.8"]),
    "30-min move": lambda x: pd.cut(x.m30_adr, [0, 0.2, 0.4, 99], labels=["< 0.2 ADR", "0.2-0.4", "> 0.4"]),
    "30-min volume": lambda x: pd.cut(x.vol30, [0, 1, 1.5, 99], labels=["< avg", "1-1.5x", "> 1.5x"]),
    "stock vs MA20 with trade": lambda x: x.above_ma20_with.map({True: "with", False: "against"}),
    "stock vs MA50 with trade": lambda x: x.above_ma50_with.map({True: "with", False: "against"}),
    "QQQ gap same way (>0.1%)": lambda x: x.qqq_gap_with.map({True: "yes", False: "no"}),
    "QQQ 30-min same way": lambda x: x.qqq_30_with.map({True: "yes", False: "no"}),
    "QQQ vs MA50 with trade": lambda x: x.qqq_trend_with.map({True: "with", False: "against"}),
    "stock volatility vs 60d": lambda x: x.vol_regime,
    "prior day same way": lambda x: x.prev_day_with.map({True: "yes", False: "no"}),
    "day of week": lambda x: x.dow,
    "rule's last 5 trades": lambda x: x.rule_last5_up.map({True: "up", False: "down"}),
}


def table(x, name, fn):
    b = fn(x)
    t = x.assign(b=b).dropna(subset=["b"]).pivot_table(index="b", columns="year", values="pnl", aggfunc=["mean", "size"], observed=True)
    t.columns = [f"{'$/trade' if a == 'mean' else 'n'} {y}" for a, y in t.columns]
    return t


keep = []
for name, fn in conds.items():
    a = table(f, name, fn); b = table(r, name, fn)
    print(f"\n-- {name}")
    print(a.round(0).join(b.round(0), rsuffix=" (10 tickers)").to_string())
    for k in a.index:
        try:
            ok = all(a.loc[k, f"$/trade {y}"] > f[f.year == y].pnl.mean() and b.loc[k, f"$/trade {y}"] > r[r.year == y].pnl.mean()
                     and a.loc[k, f"n {y}"] >= 10 for y in (2025, 2026))
        except KeyError:
            ok = False
        if ok:
            keep.append((name, k, *[round(a.loc[k, f"$/trade {y}"]) for y in (2025, 2026)], *[round(b.loc[k, f"$/trade {y}"]) for y in (2025, 2026)]))
print("\nbaseline $/trade: SNDK+CRWV", f.groupby("year").pnl.mean().round(0).to_dict(), " 10 tickers", r.groupby("year").pnl.mean().round(0).to_dict())
print("\nconditions better than baseline in 2025 AND 2026, on SNDK+CRWV AND the 10-ticker pool:")
print(pd.DataFrame(keep, columns=["condition", "bucket", "S+C 2025", "S+C 2026", "10t 2025", "10t 2026"]).to_string(index=False) if keep else "  none")
