"""How does a rule that looks good fade?  rule_pool.py's rules on the book's 11 tickers and the 20 names of blind_2025.py, one cost for all (10 bps).
1 luck or decay: rules chosen on the odd days of the 6 months before a month start; the even days of the same months show what they were really worth then,
  the months after it what was left.  2 the path after choosing on all days: by weeks and by trade number.  3 signs: known when choosing (the last two months of
the window, the stock's trend and range), or after the first 10 trades.  4 what goes with it afterwards: the stock's drift and range.  5 the book's 13 rules by quarter.
The best 3 different rules a ticker, 10+ trades (6+ for odd days), profitable before the window.  $ at $10k a trade.  Run from the repo root.  usage: rule_decay.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from blind_2025 import PICKS  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rule_pool import BOOK  # noqa: E402

WEEKS = [0, 14, 28, 56, 91, 182]  # days after choosing


def study(ticker):
    S = Search(ticker, 10); days, out = S.days, dict(split=[], path=[], sign=[], book=[]); odd = np.arange(len(days)) % 2 == 1
    hold = S.x[:, S.at[("long", 0, "09:35", "close", "long", "all")]]; rng = pd.Series(np.abs(hold)).rolling(20).mean().values
    for asof in pd.date_range("2022-01-01", "2026-10-01", freq="MS"):
        start = asof - pd.DateOffset(months=6)
        if days[0] > start - pd.DateOffset(months=1): continue
        w, ok = S.window(start, asof), S.ok_before(start); after = [(days >= asof + pd.Timedelta(days=a)) & (days < asof + pd.Timedelta(days=b)) for a, b in zip(WEEKS, WEEKS[1:])]; base = dict(asof=asof, ticker=ticker)
        for flip in (odd, ~odd):
            for i in S.shortlist(*S.stats(w * flip), 6, ok, 3):
                f = lambda m: (S.on[m, i].sum(), S.x[m, i].sum() * 100); e = (w > 0) & ~flip
                out["split"].append(dict(base, **{f"{a}_{k}": v for a, m in (("chosen", (w > 0) & flip), ("real", e), ("m1_3", after[0] | after[1] | after[2] | after[3]), ("m4_6", after[4])) for k, v in zip("nv", f(m))}))
        for i in S.shortlist(*S.stats(w), 10, ok, 3):
            t = np.flatnonzero((S.on[:, i] > 0) & (days >= asof) & (days < asof + pd.Timedelta(days=365))); x = S.x[t, i] * 100; wk = np.digitize((days[t] - asof).days, WEEKS) - 1
            for q in range(len(t)): out["path"].append(dict(base, q=q, week=wk[q], v=x[q], rule=i))
            tw = np.flatnonzero((S.on[:, i] > 0) & (w > 0)); late = days[tw] >= asof - pd.DateOffset(months=2); xw = S.x[tw, i] * 100; nxt = (days >= asof) & (days < asof + pd.DateOffset(months=3)); on = S.on[nxt, i] > 0
            if on.sum() < 3 or late.sum() < 3 or (~late).sum() < 3: continue
            side = np.sign({"long": 1, "short": -1}.get(S.keys[i][4], 0)); inw = w > 0
            out["sign"].append(dict(base, side=side, late=xw[late].mean(), early=xw[~late].mean(), per=xw.mean(), top=np.sort(xw)[-2:].sum() / xw.sum(), n_window=len(xw), drift=side * hold[inw].mean() * 100, rng=np.nanmean(rng[inw][-20:]) / np.nanmean(rng[inw]),
                                    drift_after=side * hold[nxt].mean() * 100, rng_after=np.nanmean(np.abs(hold[nxt])) / np.nanmean(np.abs(hold[inw])), n=on.sum(), v=(S.x[nxt, i][on] * 100).sum()))
    for n, b in BOOK.items():
        if b[0] == ticker:
            i = S.at[b[1:]]; m = (S.on[:, i] > 0) & (days >= "2025-01-01"); g = pd.Series(S.x[m, i] * 100, days[m]).groupby(pd.PeriodIndex(days[m], freq="Q")); out["book"] += [dict(rule=n, q=str(k), n=v[0], v=v[1]) for k, v in g.agg(["size", "sum"]).iterrows()]
    return out


def boot(x, num, den, rng):
    """5-95% of $ a trade, whole months of choosing drawn together."""
    g = x.groupby("asof")[[num, den]].sum().values; r = g[rng.integers(0, len(g), (2000, len(g)))].sum(1); return np.percentile(r[:, 0] / r[:, 1], [5, 95]).round(0)


def main():
    pd.set_option("display.width", 220, "display.max_rows", 200); rng = np.random.default_rng(5); T = list(dict.fromkeys([b[0] for b in BOOK.values()] + list(pd.read_csv(PICKS, index_col=0).index)))
    with ProcessPoolExecutor(8) as p: res = list(p.map(study, T))
    get = lambda k: pd.DataFrame([x for r in res for x in r[k]]); per = lambda d: {"2022-25": d["asof"] < "2026", "2026": d["asof"] >= "2026"}
    X = get("split"); print(f"{len(T)} tickers, 10 bps\n\n=== 1 luck or decay: $ a trade (5-95%)")
    for k, m in per(X).items():
        x = X[m]; print(f"chosen {k:8s}{len(x):6d} rules | " + " | ".join(f"{nm} {x[a + '_v'].sum() / x[a + '_n'].sum():+5.0f} ({boot(x, a + '_v', a + '_n', rng)[0]:+.0f} to {boot(x, a + '_v', a + '_n', rng)[1]:+.0f})" for a, nm in (("chosen", "days used to choose"), ("real", "other days, same months"), ("m1_3", "months 1-3 after"), ("m4_6", "months 4-6 after"))))
    P = get("path"); P["one"] = 1; print("\n=== 2 the path after choosing: $ a trade by weeks, and by trade number")
    for k, m in per(P).items():
        x = P[m]; g = x[x.week < 5].groupby("week"); print(k, "weeks 1-2 / 3-4 / 5-8 / 9-13 / 14-26:", (g.v.mean()).round(0).tolist(), "trades", g.size().tolist()); y = x[x.q < 40]; print("   trades 1-5, 6-10, ...:", y.groupby(y.q // 5).v.mean().round(0).tolist())
    Z = get("sign"); Z["per_after"] = Z.v / Z.n; Z["fade"] = Z.late - Z.early; Z["one"] = 1; signs = {"last 2 months below the 4 before": Z.fade < 0, "last 2 months lost money": Z.late < 0, "2 best trades over half the profit": Z.top > .5, "under 20 trades in the window": Z.n_window < 20, "stock drifted the rule's way": Z.drift > 0, "daily moves shrinking": Z.rng < .9, "very high $ a trade (top third)": Z.per > Z.per.quantile(2 / 3)}
    late = {"AFTER: stock drifted against the rule": Z.drift_after < 0, "AFTER: daily moves smaller than before": Z.rng_after < .9}
    print("\n=== 3-4 $ a trade in the next 3 months, with the sign / without it (one-sided rules only for the drift)")
    for n, s in {**signs, **late}.items():
        q = Z[Z.side != 0] if "drift" in n else Z; s = s.reindex(q.index); print(f"{n:42s}" + " | ".join(f"{k}: {q[m & s].v.sum() / q[m & s].n.sum():+5.0f} / {q[m & ~s].v.sum() / q[m & ~s].n.sum():+5.0f}  ({(m & s).sum()} / {(m & ~s).sum()})" for k, m in per(q).items()))
    print("\nthe difference with - without, all years, 5-95% (half-years of choosing drawn together, as the 3-month results overlap)")
    for n, s in {**signs, **late}.items():
        q = Z[Z.side != 0] if "drift" in n else Z; s = s.reindex(q.index); h = q["asof"].dt.year * 2 + (q["asof"].dt.month > 6); G = [q[s].groupby(h[s])[["v", "n"]].sum(), q[~s].groupby(h[~s])[["v", "n"]].sum()]; ix = sorted(set(h)); G = [u.reindex(ix).fillna(0).values for u in G]
        c = rng.integers(0, len(ix), (3000, len(ix))); r = [u[c].sum(1) for u in G]; d = r[0][:, 0] / r[0][:, 1] - r[1][:, 0] / r[1][:, 1]; e = [u.sum(0) for u in G]; print(f"{n:42s}{e[0][0] / e[0][1] - e[1][0] / e[1][1]:+5.0f}  ({np.percentile(d, 5):+.0f} to {np.percentile(d, 95):+.0f})")
    P = P.sort_values(["ticker", "asof", "rule", "q"]); g = P.groupby(["ticker", "asof", "rule"]); f = pd.DataFrame(dict(first=g.v.apply(lambda v: v.iloc[:10].sum() if len(v) >= 15 else np.nan), n=g.v.apply(lambda v: len(v.iloc[10:30])), v=g.v.apply(lambda v: v.iloc[10:30].sum()))).dropna().reset_index()
    print("\nafter the first 10 trades: $ a trade of trades 11-30"); [print(f"  {k}: first 10 made money {f[m & (f['first'] > 0)].v.sum() / f[m & (f['first'] > 0)].n.sum():+.0f} ({(m & (f['first'] > 0)).sum()}), lost {f[m & (f['first'] <= 0)].v.sum() / f[m & (f['first'] <= 0)].n.sum():+.0f} ({(m & (f['first'] <= 0)).sum()})") for k, m in per(f).items()]
    B = get("book"); B["c"] = (B.v / B.n).round(0).astype(int).astype(str) + " (" + B.n.astype(int).astype(str) + ")"; print("\n=== 5 the book's rules, $ a trade (trades)"); print(B.pivot(index="rule", columns="q", values="c").fillna("-").to_string()); t = B.groupby("q")[["v", "n"]].sum(); print((t.v / t.n).round(0).to_dict())


if __name__ == "__main__":
    main()
