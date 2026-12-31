"""Intraday rule families for one ticker, built around how it moves (intraday_move_profile.py), with QQQ as a second input.
Picks on 2026 H1, checks on 2026 H2, and shows 2022 / 2023 / 2024 / 2025 H1 / 2025 H2 as older out-of-sample periods.
SIP 5-min, split-adjusted, entry at the decision bar's close, one trade per rule per day, % of the position, net COST bps.
Families (each both ways, long only, short only):
  qqq@T        trade the ticker the way QQQ moved open -> T                         (T = 10:00 .. 15:00)
  rs@T / rsfade@T  follow / fade the ticker's move so far net of beta x QQQ's    (beta: prior 20 sessions of 5-min bars)
  pos@T / posfade@T  close in the top 20% of the day's range so far -> long, bottom 20% -> short (fade = the reverse)
  vwap@T       ticker and QQQ both above VWAP -> long, both below -> short
  qqq+vwap@T   QQQ's direction, only when the ticker is on the same side of its VWAP
  or30 / or60  first 5-min close beyond the 09:30-10:00 / 09:30-10:30 range (until 14:00), stop at the range midpoint
  or60+qqq     the or60 break only in QQQ's direction at the break
  early@T      09:40 / 09:45 / 09:50: the ticker's move so far, + 'qqq' only when QQQ agrees
Exits: 'close' (hold to 15:55's close) and 'stop' (stop on a 5-min close 0.3 ADR against the entry, else the close);
or30 / or60 use their own midpoint stop.
usage: intraday_rule_lab.py [TICKER] [--cost 10] [--top 15]"""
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
COST = (float(args[args.index("--cost") + 1]) if "--cost" in args else 10.0) / 100
TOP = int(args[args.index("--top") + 1]) if "--top" in args else 15
TB = {"10:00": 5, "10:30": 11, "11:00": 17, "12:00": 29, "13:00": 41, "14:00": 53, "15:00": 65}
PER = ["2022", "2023", "2024", "2025H1", "2025H2", "2026H1", "2026H2"]
PICK, CHECK = "2026H1", "2026H2"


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


def exit_pnl(c, b, side, stop_px=None):
    """% P&L from c[b] to the close (bar 77), out at the first 5-min close past stop_px."""
    e = c[b]
    if stop_px is not None:
        hit = np.nonzero(side * (c[b + 1:] - stop_px) < 0)[0]
        if len(hit):
            return side * (c[b + 1 + hit[0]] / e - 1) * 100 - COST
    return side * (c[77] / e - 1) * 100 - COST


def main():
    g, q = load(TICKER), load("QQQ")
    days = [d for d in sorted(g) if d in q]
    rng = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days})
    adr = rng.rolling(20).mean().shift(1)
    beta_d = {}
    for d in days:
        a = np.diff(np.log(g[d].Close.values)); b = np.diff(np.log(q[d].Close.values))
        beta_d[d] = np.cov(a, b)[0, 1] / max(b.var(), 1e-12)
    beta = pd.Series(beta_d).rolling(20).mean().shift(1)
    out = []
    for d in days:
        if d < pd.Timestamp("2022-01-01") or np.isnan(adr[d]) or np.isnan(beta[d]):
            continue
        x, y = g[d], q[d]
        o, h, l, c, v = x.Open.values, x.High.values, x.Low.values, x.Close.values, x.Volume.values
        qo, qh, ql, qc, qv = y.Open.values[0], y.High.values, y.Low.values, y.Close.values, y.Volume.values
        vw = np.cumsum((h + l + c) / 3 * v) / np.maximum(np.cumsum(v), 1)
        qvw = np.cumsum((qh + ql + qc) / 3 * qv) / np.maximum(np.cumsum(qv), 1)
        A, sd = adr[d], 0.3 * adr[d]
        rec = {}

        def add(name, b, side, stop_px="adr"):
            if side == 0:
                return
            sp_ = (c[b] - side * sd) if stop_px == "adr" else stop_px
            for ex, s in (("close", None), ("stop", sp_)):
                p = exit_pnl(c, b, side, s)
                rec[f"{name}/{ex}"] = p
                rec[f"{name} long/{ex}" if side > 0 else f"{name} short/{ex}"] = p

        for lab, b in TB.items():
            qd = np.sign(qc[b] / qo - 1)
            so = c[b] / o[0] - 1
            res = so - beta[d] * (qc[b] / qo - 1)
            lo_, hi_ = l[:b + 1].min(), h[:b + 1].max()
            pos = (c[b] - lo_) / max(hi_ - lo_, 1e-9)
            add(f"qqq@{lab}", b, qd)
            add(f"rs@{lab}", b, np.sign(res)); add(f"rsfade@{lab}", b, -np.sign(res))
            ps = 1 if pos > 0.8 else (-1 if pos < 0.2 else 0)
            add(f"pos@{lab}", b, ps); add(f"posfade@{lab}", b, -ps)
            va, vq = np.sign(c[b] - vw[b]), np.sign(qc[b] - qvw[b])
            add(f"vwap@{lab}", b, va if va == vq else 0)
            add(f"qqq+vwap@{lab}", b, qd if va == qd else 0)
        for k, nm in ((6, "or30"), (12, "or60")):
            hi_, lo_ = h[:k].max(), l[:k].min(); mid = (hi_ + lo_) / 2
            for b in range(k, 54):
                side = 1 if c[b] > hi_ else (-1 if c[b] < lo_ else 0)
                if side:
                    add(nm, b, side, stop_px=mid)
                    if nm == "or60" and np.sign(qc[b] / qo - 1) == side:
                        add("or60+qqq", b, side, stop_px=mid)
                    break
        for lab, b in (("09:40", 1), ("09:45", 2), ("09:50", 3)):
            sd_ = np.sign(c[b] - o[0])
            add(f"early@{lab}", b, sd_)
            add(f"early@{lab} qqq", b, sd_ if sd_ == np.sign(qc[b] / qo - 1) else 0)
        rec["long every day 10:00/close"] = (c[77] / c[5] - 1) * 100 - COST
        rec["day"], rec["per"] = d, per(d)
        out.append(rec)
    r = pd.DataFrame(out)
    rules = [k for k in r.columns if k not in ("day", "per")]
    tot = r.groupby("per")[rules].sum().T.reindex(columns=PER)
    tot["total"] = tot[PER].sum(1); tot["trades"] = r[rules].count()
    tot["%/trade"] = tot.total / tot.trades
    tot["pos periods"] = (tot[PER] > 0).sum(1)
    tot["26 %/trade"] = r[r.day.dt.year == 2026][rules].mean()
    pd.set_option("display.width", 260); pd.set_option("display.max_rows", 400); pd.set_option("display.max_columns", 30)
    print(f"=== {TICKER}: {len(rules)} rules, % of position added up per period, net {COST * 100:.0f} bps")
    top = tot.sort_values(PICK, ascending=False).head(TOP)
    print(f"\n-- top {TOP} by {PICK} (the pick period), then {CHECK} and the older periods")
    print(top.round(2))
    n = tot[PICK].sort_values(ascending=False).head(TOP).index
    print(f"top {TOP} by {PICK}: {CHECK} sum {tot.loc[n, CHECK].sum():+.1f}% (all-rule average x{TOP}: {tot[CHECK].mean() * TOP:+.1f}%), "
          f"rank corr {PICK}->{CHECK} {tot[PICK].rank().corr(tot[CHECK].rank()):+.2f}, "
          f"{PICK}->2022..25H2 total {tot[PICK].rank().corr(tot[PER[:5]].sum(1).rank()):+.2f}")
    both = tot[(tot[PICK] > 0) & (tot[CHECK] > 0)].sort_values("total", ascending=False)
    rng_ = np.random.default_rng(0)
    sh = [((tot[PICK].values > 0) & (rng_.permutation(tot[CHECK].values) > 0)).sum() for _ in range(500)]
    print(f"\n-- positive in both 2026 halves: {len(both)} of {len(tot)} (shuffled: {np.mean(sh):.1f} on average, "
          f"95th pct {np.percentile(sh, 95):.0f}); sorted by the all-period total")
    print(both.head(30).round(2))
    print("\n-- positive in 6+ of 7 periods")
    print(tot[tot["pos periods"] >= 6].sort_values("total", ascending=False).round(2))
    r.to_pickle(f"intraday_rule_lab_{TICKER}.pkl")


if __name__ == "__main__":
    main()
