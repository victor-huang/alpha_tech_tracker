"""How does a ticker move inside the session, and how much of it follows QQQ?  By period (default 2025 halves, 2026 halves).
SIP 5-min bars, regular session, split-adjusted with sndk_patterns.SPLITS.
  - size: |open->close|, day range, best one-way leg, as % of the open
  - where the movement is: average |move| in each hour segment, share of the day's range
  - when the day's high / low print (hour buckets) and how often the close is in the top / bottom 20% of the range (trend days)
  - how early the day is decided: at 10:00 / 10:30 / 11:00 / 12:00 / 13:00 / 14:00 / 15:00, how often the move so far has the
    close's sign, and the rank correlation of (ticker so far) and (QQQ so far) with the ticker's rest of day
  - QQQ link: 5-min return correlation and beta, R^2 of open->close on QQQ's open->close
usage: intraday_move_profile.py [TICKER] [--from 2025-01-01]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

args = sys.argv[1:]
TICKER = args[0].upper() if args and not args[0].startswith("--") else "APP"
FROM = pd.Timestamp(args[args.index("--from") + 1]) if "--from" in args else pd.Timestamp("2025-01-01")
CHECK_BARS = {"10:00": 5, "10:30": 11, "11:00": 17, "12:00": 29, "13:00": 41, "14:00": 53, "15:00": 65}
SEGS = [("09:30-10:00", 0, 6), ("10:00-11:00", 6, 18), ("11:00-12:00", 18, 30), ("12:00-13:00", 30, 42),
        ("13:00-14:00", 42, 54), ("14:00-15:00", 54, 66), ("15:00-16:00", 66, 78)]


def load(t):
    b1 = fetch_bars([t], date(2019, 11, 1), date(2024, 12, 31), source="alpaca", feed=DataFeed.SIP)
    b2 = fetch_bars([t], date(2024, 11, 1), date(2026, 12, 17), source="alpaca", feed=DataFeed.SIP)
    df = pd.concat([b1[t], b2[t]])
    df = df[~df.index.duplicated()].sort_index()
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
        df.loc[pre, "Volume"] *= ratio
    return {pd.Timestamp(d): x for d, x in df.groupby(df.index.date) if len(x) == 78}


def per(d):
    return f"{d.year}{'H1' if d.month <= 6 else 'H2'}" if d.year >= 2025 else str(d.year)


def best_leg(c):
    best = 0.0
    run_min, run_max = c[0], c[0]
    for x in c[1:]:
        best = max(best, x - run_min, run_max - x)
        run_min, run_max = min(run_min, x), max(run_max, x)
    return best


def main():
    g, q = load(TICKER), load("QQQ")
    days = [d for d in sorted(g) if d in q and d >= FROM]
    rows, bars5 = [], []
    for d in days:
        x, y = g[d], q[d]
        o, h, l, c = x.Open.values, x.High.values, x.Low.values, x.Close.values
        qo, qc = y.Open.values[0], y.Close.values
        r = dict(day=d, per=per(d), oc=(c[-1] / o[0] - 1) * 100, rng=(h.max() - l.min()) / o[0] * 100,
                 leg=best_leg(np.r_[o[0], c]) / o[0] * 100, q_oc=(qc[-1] / qo - 1) * 100,
                 hi_hr=int(np.argmax(h)) // 12, lo_hr=int(np.argmin(l)) // 12,
                 cpos=(c[-1] - l.min()) / max(h.max() - l.min(), 1e-9))
        for lab, a, b in SEGS:
            start = o[0] if a == 0 else c[a - 1]
            r["seg " + lab] = abs(c[b - 1] / start - 1) * 100
        for lab, b in CHECK_BARS.items():
            r["so " + lab] = (c[b] / o[0] - 1) * 100
            r["qso " + lab] = (qc[b] / qo - 1) * 100
            r["rest " + lab] = (c[-1] / c[b] - 1) * 100
        rows.append(r)
        ra = np.diff(np.log(np.r_[o[0], c])); rq = np.diff(np.log(np.r_[qo, qc]))
        bars5.append(pd.DataFrame({"per": r["per"], "a": ra, "q": rq}))
    r = pd.DataFrame(rows); b5 = pd.concat(bars5)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    G = r.groupby("per")
    print(f"=== {TICKER} intraday profile from {FROM.date()} ({len(r)} sessions)")
    size = pd.DataFrame({"sessions": G.size(), "sum open->close %": G.oc.sum(), "avg |open->close| %": G.oc.apply(lambda s: s.abs().mean()),
                         "up days %": G.oc.apply(lambda s: (s > 0).mean() * 100), "avg range %": G.rng.mean(),
                         "avg best leg %": G.leg.mean(),
                         "trend days % (close top/bottom 20%)": G.cpos.apply(lambda s: ((s > 0.8) | (s < 0.2)).mean() * 100),
                         "QQQ sum open->close %": G.q_oc.sum()})
    print("\n-- size of the moves"); print(size.round(2).T)
    seg = G[[c for c in r if c.startswith("seg ")]].mean()
    seg.columns = [c[4:] for c in seg.columns]
    print("\n-- average |move| inside each segment, % (where the movement is)"); print(seg.round(2).T)
    hrs = ["09:30", "10:30", "11:30", "12:30", "13:30", "14:30", "15:30"]
    hi = pd.crosstab(r.per, r.hi_hr, normalize="index").reindex(columns=range(7), fill_value=0) * 100
    lo = pd.crosstab(r.per, r.lo_hr, normalize="index").reindex(columns=range(7), fill_value=0) * 100
    hi.columns = lo.columns = hrs
    print("\n-- day's HIGH prints in hour starting (% of sessions)"); print(hi.round(0))
    print("\n-- day's LOW prints in hour starting (% of sessions)"); print(lo.round(0))
    dec = {}
    for lab in CHECK_BARS:
        dec[(lab, "so-far sign = close sign %")] = G.apply(lambda s: (np.sign(s["so " + lab]) == np.sign(s.oc)).mean() * 100)
        dec[(lab, f"corr({TICKER} so far, rest)")] = G.apply(lambda s: s["so " + lab].rank().corr(s["rest " + lab].rank()))
        dec[(lab, f"corr(QQQ so far, {TICKER} rest)")] = G.apply(lambda s: s["qso " + lab].rank().corr(s["rest " + lab].rank()))
        dec[(lab, f"{TICKER} rest same way as QQQ so far %")] = G.apply(
            lambda s: (np.sign(s["qso " + lab]) == np.sign(s["rest " + lab])).mean() * 100)
    dec = pd.DataFrame(dec).T
    print("\n-- how early the day is decided, and who predicts the rest of the day"); print(dec.round(2))
    qq = {}
    for p, s in b5.groupby("per"):
        qq[p] = {"5-min corr with QQQ": s.a.corr(s.q), "5-min beta to QQQ": np.cov(s.a, s.q)[0, 1] / s.q.var()}
    for p, s in G:
        qq[p]["R^2 open->close on QQQ"] = s.oc.corr(s.q_oc) ** 2
        res = s.oc - qq[p]["5-min beta to QQQ"] * s.q_oc
        qq[p]["sum own (ex-QQQ) open->close %"] = res.sum()
    print("\n-- link to QQQ"); print(pd.DataFrame(qq).round(2))
    mon = r.groupby(r.day.dt.to_period("M")).agg(sessions=("oc", "size"), sum_oc=("oc", "sum"), q_sum_oc=("q_oc", "sum"),
                                                 avg_abs_oc=("oc", lambda s: s.abs().mean()), avg_leg=("leg", "mean"))
    print("\n-- by month"); print(mon.round(2)[mon.index.year == 2026])
    r.to_pickle(f"intraday_move_profile_{TICKER}.pkl")


if __name__ == "__main__":
    main()
