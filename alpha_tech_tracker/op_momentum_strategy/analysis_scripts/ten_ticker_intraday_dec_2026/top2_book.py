"""Top-2 ticker book over the tested tickers (QBTS, RGTI, ASTS, BE). $10k a trade, after costs, $10 filter.

Each month start, using only earlier sessions: for every ticker, score each of its 520 rules (persistence pool), keep
the ticker's best rule; trade the 2 tickers with the best positive scores, each with its own rule, for the month.
Schemes (score):
  R12  total $ over the last 12 months (10+ trades)
  R3   total $ over the last 3 months (5+ trades)
  ST   t-stat of all earlier trades (30+ trades, t >= 1.5)
  FIX  hindsight benchmark, not tradable as a test: each ticker's rule from this study (agree on QBTS / RGTI / ASTS,
       gap fade on BE), the top 2 tickers by that rule's last-12-month total (all its tickers if fewer than 2 positive)
Writes top2_book_months.csv (month, scheme, picks, $) and prints monthly and yearly P&L.
usage: top2_book.py"""
import numpy as np
import pandas as pd

TICK = ["QBTS", "RGTI", "ASTS", "BE"]
FIXR = {"QBTS": "agree@10:00/s|all", "RGTI": "agree@10:00/s|all", "ASTS": "agree@10:00/s|all", "BE": "gapfade@09:35/c|all"}
D = {}
for t in TICK:
    d = pd.read_pickle(f"persistence_{t}.pkl")
    mon = pd.to_datetime(d["day"]).to_period("M")
    X = d["X"]
    months = sorted(set(mon))
    S = np.array([np.nansum(X[mon == m], 0) for m in months])
    Q = np.array([np.nansum(X[mon == m] ** 2, 0) for m in months])
    N = np.array([np.sum(~np.isnan(X[mon == m]), 0) for m in months])
    D[t] = {"names": d["names"], "months": months, "S": S, "Q": Q, "N": N, "first": months[0]}
allm = sorted(set(m for t in TICK for m in D[t]["months"]))


def window(t, m, back):
    """sums over the months before m (back months, or all if None)"""
    ms = D[t]["months"]
    idx = [i for i, x in enumerate(ms) if x < m and (back is None or x >= m - back)]
    if not idx:
        return None
    return D[t]["S"][idx].sum(0), D[t]["Q"][idx].sum(0), D[t]["N"][idx].sum(0)


def month_pnl(t, rule, m):
    ms = D[t]["months"]
    if m not in ms:
        return 0.0, 0
    i, j = ms.index(m), D[t]["names"].index(rule)
    return D[t]["S"][i, j], int(D[t]["N"][i, j])


def pick(scheme, m):
    cands = []
    for t in TICK:
        if scheme == "FIX":
            w = window(t, m, 12)
            if w is None:
                continue
            j = D[t]["names"].index(FIXR[t])
            cands.append((w[0][j], t, FIXR[t]))
            continue
        back, minn = {"R12": (12, 10), "R3": (3, 5), "ST": (None, 30)}[scheme]
        w = window(t, m, back)
        if w is None:
            continue
        s, q, n = w
        with np.errstate(invalid="ignore", divide="ignore"):
            if scheme == "ST":
                mu = s / n; sd = np.sqrt(np.maximum(q / n - mu ** 2, 0) * n / np.maximum(n - 1, 1))
                score = np.where((n >= minn), mu / (sd / np.sqrt(n)), -np.inf)
                score = np.where(score >= 1.5, score, -np.inf)
            else:
                score = np.where(n >= minn, s, -np.inf)
        j = int(np.argmax(score))
        if np.isfinite(score[j]) and score[j] > 0:
            cands.append((score[j], t, D[t]["names"][j]))
    cands.sort(reverse=True)
    if scheme == "FIX":
        pos = [c for c in cands if c[0] > 0]
        return [(t, r) for _, t, r in (pos[:2] if len(pos) >= 2 else cands[:2])]
    return [(t, r) for _, t, r in cands[:2]]


rows = []
for sch in ("R12", "R3", "ST", "FIX"):
    for m in allm:
        if m < pd.Period("2020-03", "M"):
            continue
        ps = pick(sch, m)
        v, k = 0.0, 0
        for t, r in ps:
            a, b = month_pnl(t, r, m); v += a; k += b
        rows.append({"scheme": sch, "month": str(m), "year": m.year, "$": v, "trades": k,
                     "picks": "; ".join(f"{t}:{r}" for t, r in ps)})
R = pd.DataFrame(rows)
R.to_csv("top2_book_months.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 400); pd.set_option("display.max_colwidth", 80)

print("=== top-2 ticker book, QBTS / RGTI / ASTS / BE, $10k a trade after costs; tickers enter when they trade at $10+")
print("    (BE from 2020, ASTS from 2021, RGTI from 2024-12, QBTS mostly from 2025)")
print("\n-- yearly P&L ($, trades, $/trade, months positive, worst month, max drawdown on monthly closes)")
for sch in ("R12", "R3", "ST", "FIX"):
    x = R[R.scheme == sch]
    eq = x["$"].cumsum().values; dd = (eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min()
    print(f"\n{sch}" + (" (hindsight benchmark)" if sch == "FIX" else ""))
    g = x.groupby("year")
    t = pd.DataFrame({"P&L $": g["$"].sum().round(0), "trades": g.trades.sum(),
                      "$/trade": (g["$"].sum() / g.trades.sum().replace(0, np.nan)).round(0),
                      "months +": g["$"].apply(lambda s: f"{(s > 0).sum()}/{(s != 0).sum()}"),
                      "worst month": g["$"].min().round(0)})
    t.loc["total"] = [round(x["$"].sum()), x.trades.sum(), round(x["$"].sum() / max(1, x.trades.sum())),
                      f"{(x['$'] > 0).sum()}/{(x['$'] != 0).sum()}", round(x["$"].min())]
    print(t.to_string() + f"\n   max drawdown {dd:+,.0f}")

print("\n-- monthly P&L ($) by scheme")
P = R.pivot(index="month", columns="scheme", values="$").round(0)[["R12", "R3", "ST", "FIX"]]
print(P.to_string())
print("\n-- picks, last 12 months")
for sch in ("R12", "ST", "FIX"):
    print(f"\n{sch}")
    print(R[(R.scheme == sch)].tail(12)[["month", "$", "trades", "picks"]].to_string(index=False))
