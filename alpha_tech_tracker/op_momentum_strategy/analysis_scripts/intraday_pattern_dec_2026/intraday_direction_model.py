"""Can a multi-feature model predict a stock's intraday direction?  Walk-forward, no hindsight.
At a decision bar (09:35 = bar 0, or 10:00 = bar 5) build features known at that bar's close, predict the sign of
close(16:00) - close(decision bar), trade that way to the close (also with a 0.3 ADR stop on 5-min closes).
Model: L2-regularised logistic regression (numpy IRLS), standardised on the training window.  Each month it is refit on the
previous TRAIN sessions (default 250) and predicts the month.  Trade only when |p - 0.5| >= threshold.
$10k a trade, 10 bps RT; P&L in % of the position (added up).  Baselines: follow the move so far, fade it, long, short.
Features (prior-day items shifted so they are known before the open):
  gap, first-bar move, move so far, 30-min range and close position, first-bar / 30-min volume vs 20-session average,
  distance from VWAP, the same move minus QQQ's, QQQ gap / move so far / vs MA50 / prior day, prior day close-to-close and
  open->close, 5-day return, distance from daily MA20 / MA50, ADR vs its 60-day median, last 10 sessions' follow-through
  rate and rest-of-day drift, Monday / Friday.  Moves in ADR units.
usage: intraday_direction_model.py [TICKER] [--train 250] [--lam 3]"""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp
from drive_fallback import ride

args = sys.argv[1:]
TICKER = args[0].upper() if args and not args[0].startswith("--") else "APP"
TRAIN = int(args[args.index("--train") + 1]) if "--train" in args else 250
LAM = float(args[args.index("--lam") + 1]) if "--lam" in args else 3.0
COST = 0.10  # % round trip
THRESH = [0.0, 0.05, 0.10]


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


g, q = load(TICKER), load("QQQ")
days = [d for d in sorted(g) if d in q]
cl = pd.Series({d: g[d].Close.values[-1] for d in days})
op = pd.Series({d: g[d].Open.values[0] for d in days})
adr = pd.Series({d: g[d].High.max() - g[d].Low.min() for d in days}).rolling(20).mean().shift(1)
adr_pct = adr / cl.shift(1)
adr_rel = adr_pct / adr_pct.rolling(60, min_periods=20).median()
v1 = pd.Series({d: g[d].Volume.values[0] for d in days}); v30 = pd.Series({d: g[d].Volume.values[:6].sum() for d in days})
v1a, v30a = v1.rolling(20).mean().shift(1), v30.rolling(20).mean().shift(1)
ma20, ma50 = cl.rolling(20).mean().shift(1), cl.rolling(50).mean().shift(1)
qcl = pd.Series({d: q[d].Close.values[-1] for d in days}); qma50 = qcl.rolling(50).mean().shift(1)
# rest-of-day behaviour per session (known after the close -> shifted)
c5 = pd.Series({d: g[d].Close.values[5] for d in days})
rest = (cl - c5) / adr
follow = np.sign(c5 - op) * np.sign(cl - c5) > 0
follow10 = follow.astype(float).rolling(10).mean().shift(1)
drift10 = rest.rolling(10).mean().shift(1)


def feats(k, d, b):
    x = g[d]; o, h, l, c, v = (x[col].values for col in ["Open", "High", "Low", "Close", "Volume"]); a = adr[d]
    qx = q[d]; qo, qc = qx.Open.values[0], qx.Close.values
    pc, ppc = cl[days[k - 1]], cl[days[k - 2]]
    hi, lo = h[:b + 1].max(), l[:b + 1].min()
    vw = np.cumsum((h + l + c) / 3 * v) / np.maximum(np.cumsum(v), 1)
    so_far = (c[b] - o[0]) / a
    return {"gap": (o[0] - pc) / a, "bar1": (c[0] - o[0]) / a, "so_far": so_far, "range_so_far": (hi - lo) / a,
            "pos_in_range": (c[b] - lo) / (hi - lo) - 0.5 if hi > lo else 0.0,
            "vol1": np.log(v1[d] / v1a[d]) if v1a[d] > 0 else 0.0,
            "vol_so_far": np.log(v[:b + 1].sum() / (v30a[d] * (b + 1) / 6)) if v30a[d] > 0 else 0.0,
            "vwap_dist": (c[b] - vw[b]) / a,
            "vs_qqq": (c[b] / o[0] - 1) / adr_pct[d] - (qc[b] / qo - 1) / adr_pct[d],
            "qqq_gap": (qo / qcl[days[k - 1]] - 1) * 100, "qqq_so_far": (qc[b] / qo - 1) * 100,
            "qqq_trend": (qcl[days[k - 1]] / qma50[d] - 1) * 100, "qqq_prev": (qcl[days[k - 1]] / qcl[days[k - 2]] - 1) * 100,
            "prev_ret": (pc - ppc) / a, "prev_oc": (pc - op[days[k - 1]]) / a, "ret5": (pc / cl[days[k - 6]] - 1) / adr_pct[d],
            "dist_ma20": (pc - ma20[d]) / a, "dist_ma50": (pc - ma50[d]) / a, "adr_rel": adr_rel[d],
            "follow10": follow10[d], "drift10": drift10[d], "mon": float(d.dayofweek == 0), "fri": float(d.dayofweek == 4)}


def fit(X, y, lam):
    """L2 logistic regression via IRLS; X standardised, intercept unpenalised."""
    n, p = X.shape
    Xb = np.c_[np.ones(n), X]
    w = np.zeros(p + 1)
    pen = np.r_[0.0, np.full(p, lam)]
    for _ in range(50):
        z = Xb @ w; pr = 1 / (1 + np.exp(-z))
        W = pr * (1 - pr)
        grad = Xb.T @ (pr - y) + pen * w
        H = (Xb * W[:, None]).T @ Xb + np.diag(pen)
        step = np.linalg.solve(H, grad)
        w -= step
        if np.abs(step).max() < 1e-6:
            break
    return w


def auc(p, y):
    r = pd.Series(p).rank().values
    n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) if n1 and n0 else np.nan


pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
for b, label in [(0, "09:35"), (5, "10:00")]:
    rows = []
    for k, d in enumerate(days):
        if k < 60 or np.isnan(adr[d]) or np.isnan(ma50[d]) or np.isnan(follow10[d]) or np.isnan(adr_rel[d]) or np.isnan(qma50[d]):
            continue
        c = g[d].Close.values; a = adr[d]
        f = feats(k, d, b)
        if b == 0:
            for kk in ["so_far", "range_so_far", "pos_in_range", "vol_so_far"]:
                f.pop(kk)
        move = (c[-1] / c[b] - 1) * 100
        rows.append(dict(day=d, y=int(move > 0), move=move,
                         up_stop=ride(c, b, 1, a, None)[1] / 100, dn_stop=ride(c, b, -1, a, None)[1] / 100,
                         dir_so_far=np.sign(c[b] - g[d].Open.values[0]), **f))
    D = pd.DataFrame(rows).set_index("day")
    FEATS = [c_ for c_ in D.columns if c_ not in ("y", "move", "up_stop", "dn_stop", "dir_so_far")]
    D["month"] = D.index.to_period("M")
    months = sorted(D.month.unique())
    preds, coefs = [], []
    for m in months:
        hist = D[D.month < m].tail(TRAIN)
        if len(hist) < 150:
            continue
        mu, sd = hist[FEATS].mean(), hist[FEATS].std().replace(0, 1)
        w = fit(((hist[FEATS] - mu) / sd).values, hist.y.values.astype(float), LAM)
        coefs.append(pd.Series(w[1:], index=FEATS, name=str(m)))
        cur = D[D.month == m]
        z = np.c_[np.ones(len(cur)), ((cur[FEATS] - mu) / sd).values] @ w
        preds.append(pd.Series(1 / (1 + np.exp(-z)), index=cur.index))
    P = pd.concat(preds)
    T = D.loc[P.index].copy(); T["p"] = P
    T["period"] = [str(x.year) if x.year < 2025 else f"{x.year}H{1 if x.month <= 6 else 2}" for x in T.index]
    print(f"\n==================== {TICKER}, decide at {label}, trade to the close; test {T.index[0].date()} .. {T.index[-1].date()}, "
          f"{len(T)} sessions; train {TRAIN} sessions, lambda {LAM}")
    print(f"overall AUC {auc(T.p.values, T.y.values):.3f}; accuracy at p=0.5 {((T.p > 0.5) == (T.y == 1)).mean():.1%} "
          f"(up-day share {T.y.mean():.1%})")
    out = {}
    for th in THRESH:
        dirn = np.where(T.p - 0.5 >= th, 1, np.where(0.5 - T.p >= th, -1, 0))
        pnl = dirn * T.move - COST * (dirn != 0)
        pnl_stop = np.where(dirn > 0, T.up_stop, np.where(dirn < 0, T.dn_stop, 0)) - COST * (dirn != 0)
        s = pd.DataFrame({"pnl": pnl, "stop": pnl_stop, "n": dirn != 0, "hit": (dirn * np.sign(T.move)) > 0}, index=T.index)
        grp = s.groupby(T.period)
        out[f"model |p-.5|>={th:.2f}"] = grp.pnl.sum()
        out[f"  same, 0.3 ADR stop"] = grp.stop.sum()
        out[f"  trades"] = grp.n.sum()
        out[f"  hit rate %"] = grp.apply(lambda x: x.hit[x.n].mean() * 100)
        print(f"threshold {th:.2f}: trades {int(s.n.sum())}, hit rate {s.hit[s.n].mean():.1%}, total {s.pnl.sum():+.1f}% "
              f"({s.pnl[s.n].mean():+.3f}% a trade), with stop {s.stop.sum():+.1f}%; 2025-26: {s.pnl['2025':].sum():+.1f}%")
    base = {"follow the move so far": T.dir_so_far * T.move - COST * (T.dir_so_far != 0),
            "fade the move so far": -T.dir_so_far * T.move - COST * (T.dir_so_far != 0),
            "long every day": T.move - COST, "short every day": -T.move - COST}
    tab = pd.DataFrame({k: v.groupby(T.period).sum() for k, v in base.items()})
    for k, v in out.items():
        if not k.startswith("  ") or k.strip() != "same, 0.3 ADR stop" or True:
            pass
    res = pd.DataFrame({k: v for k, v in out.items() if k.startswith("model")})
    res = res.join(tab)
    res.loc["total"] = res.sum()
    print("% added up by period (model rows: trade to the close):")
    print(res.round(1).to_string())
    hr = pd.DataFrame({th: (lambda dirn: pd.Series((dirn * np.sign(T.move)) > 0, index=T.index)[dirn != 0].groupby(T.period[dirn != 0]).mean() * 100)(
        np.where(T.p - 0.5 >= th, 1, np.where(0.5 - T.p >= th, -1, 0))) for th in THRESH})
    hr.columns = [f"hit % at {th:.2f}" for th in THRESH]
    print(hr.round(1).to_string())
    C = pd.DataFrame(coefs)
    st = pd.DataFrame({"mean coef": C.mean(), "share of months > 0": (C > 0).mean()}).sort_values("mean coef")
    print("standardised coefficients (positive = predicts up), averaged over the monthly fits:")
    print(st.round(2).to_string())
