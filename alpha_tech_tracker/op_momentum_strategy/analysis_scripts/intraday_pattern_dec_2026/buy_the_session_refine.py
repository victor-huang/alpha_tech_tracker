"""Can "buy 09:35, sell the close" be refined?  ANT's days by type (up / flat / down from the 09:35 fill to the close, flat = within
0.25 ADR), how each trade stood through the day, and skip / early-exit rules, each also run on other tickers (change against the plain rule).
$10k a trade, net of 15 bps.  ADR = mean range of up to 20 prior sessions (at least 3).  Exits are 5-min closes.
usage: buy_the_session_refine.py TICKER [TICKER ...]   (the others; ANT is always run)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import numpy as np
import pandas as pd

import sndk_patterns as sp
from buy_the_session_tickers import COST, sessions

AT = {"10:00": 5, "10:30": 11, "12:00": 29, "14:00": 53, "15:00": 65}


def one(t):
    q = {d: y for d, y in sessions("QQQ").items() if len(y) == 78}; rows, prev, rng = [], None, []
    splits = [(date.fromisoformat(d), r) for d, r in sp.SPLITS.get(t, [])]
    for d, y in sessions(t).items():
        if not len(y):
            continue
        k = np.prod([r for s, r in splits if d < s]); o, h, l, c = (y[z].values / k for z in ("Open", "High", "Low", "Close"))
        if len(rng) >= 3 and len(y) == 78 and d in q and prev[2] >= 10:
            e, adr = c[0], np.mean(rng[-20:]); run = (c / e - 1) * 1e4; Q = q[d].Close.values / q[d].Open.iloc[0] - 1; end = run[-1]
            vw = np.cumsum((h + l + c) / 3 * y.Volume.values) / np.cumsum(y.Volume.values)
            cut = lambda b, bad: run[b] if bad else end
            first = lambda hit: run[1:][hit][0] if hit.any() else end
            peak = np.maximum.accumulate(c)[1:]; r = dict(t=t, day=d, adr=adr / e * 100, adr_bp=adr / e * 1e4, end=end, up=run[1:].max(), dn=run[1:].min(), qday=Q[-1] * 100, **{f"at {n}": run[b] for n, b in AT.items()})
            sk = lambda ok: end if ok else np.nan
            r.update({"R skip a gap down": sk(o[0] > prev[1]), "R skip after a red day": sk(prev[1] > prev[0]), "R skip if the first bar is red": sk(c[0] > o[0]), "R skip if QQQ is down at 09:35": sk(Q[0] > 0),
                      "R skip if both are red at 09:35": sk(c[0] > o[0] or Q[0] > 0)})
            for n in ("10:00", "10:30", "12:00", "14:00"):
                r[f"R out at {n} if below the entry"] = cut(AT[n], run[AT[n]] < 0)
            for n in ("10:30", "12:00"):
                b = AT[n]; r[f"R out at {n} if down > 0.25 ADR"] = cut(b, c[b] < e - .25 * adr); r[f"R out at {n} if below VWAP"] = cut(b, c[b] < vw[b]); r[f"R out at {n} if below entry and QQQ down"] = cut(b, run[b] < 0 and Q[b] < 0)
            r["R stop at the first bar's low"] = first(c[1:] < l[0]); r["R stop 0.5 ADR"] = first(c[1:] < e - .5 * adr); r["R stop at entry once up 0.3 ADR"] = first((peak > e + .3 * adr) & (c[1:] < e))
            r["R trail 0.4 ADR from the high"] = first(c[1:] < peak - .4 * adr); r["R take profit at 0.5 ADR"] = first(c[1:] > e + .5 * adr); r["R take profit at 0.8 ADR"] = first(c[1:] > e + .8 * adr)
            rows.append(r)
        prev = (o[0], c[-1], c[-1] * k); rng.append(h.max() - l.min())
    return rows


def main():
    with ProcessPoolExecutor(4) as pool:
        F = pd.DataFrame([r for x in pool.map(one, ["ANT", *[t for t in sys.argv[1:] if t != "ANT"]]) for r in x])
    F["type"] = np.where(F.end > .25 * F.adr_bp, "up", np.where(F.end < -.25 * F.adr_bp, "down", "flat")); A, O = F[F.t == "ANT"], F[F.t != "ANT"]
    pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40); ats = [f"at {n}" for n in AT]
    print("ANT, % from the 09:35 fill (before costs), best / worst 5-min close, QQQ's day"); Z = A[["day", "type", "adr", *ats, "end", "up", "dn", "qday"]].copy(); Z[[*ats, "end", "up", "dn"]] /= 100
    print(Z.round(1).to_string(index=False))
    for nm, X in (("ANT", A), (f"{O.t.nunique()} others", O)):
        g = X.groupby("type"); print(f"\n{nm} by day type: days, share, net $ a trade, then average % at each time and best / worst")
        S = pd.DataFrame(dict(days=g.size(), share=g.size() / len(X) * 100, net=g.end.mean() - COST, total=g.end.sum() - COST * g.size())).join(g[[*ats, "end", "up", "dn"]].mean() / 100); print(S.reindex(["up", "flat", "down"]).round(dict(share=0, net=0, total=0)).round(2).to_string())
        print("  below the entry at ... -> closed below it / $ from there to the close:   " + ";  ".join(f"{n} {np.mean(X[X[f'at {n}'] < 0].end < 0):.0%} of {(X[f'at {n}'] < 0).sum()}, {(X.end - X[f'at {n}'])[X[f'at {n}'] < 0].mean():+.0f}" for n in AT))
        print("  above it                                                              " + ";  ".join(f"{n} {np.mean(X[X[f'at {n}'] >= 0].end < 0):.0%} of {(X[f'at {n}'] >= 0).sum()}, {(X.end - X[f'at {n}'])[X[f'at {n}'] >= 0].mean():+.0f}" for n in AT))
    late = A.day >= date(2026, 12, 14)
    print("\nrefinements: ANT $ / trades, won, worst, first 12 / last 8 sessions | others: $ a session against the plain rule, tickers it helps")
    base = O.end - COST; bt = base.groupby(O.t).mean()
    for k in ["end", *[c for c in F if c.startswith("R ")]]:
        a = A[k] - COST; v = O[k] - COST; m = v.fillna(0).groupby(O.t).mean(); dd = v.fillna(0).groupby(O.day).sum() - base.groupby(O.day).sum(); n = v.notna().sum()
        print(f"  {'plain rule' if k == 'end' else k[2:]:44s} {a.sum():+6.0f}/{a.notna().sum():<2d} {np.mean(a.dropna() > 0):4.0%} worst {a.min():+5.0f}  {a[~late].sum():+6.0f} / {a[late].sum():+6.0f} | {v.mean():+4.0f} a trade ({n}), change {dd.sum() / len(O):+5.1f} t {dd.mean() / max(dd.std(ddof=1), 1e-9) * len(dd) ** .5:+.1f}, helps {(m > bt).sum()}/{len(bt)}")


if __name__ == "__main__":
    main()
