"""One ticker's whole rule universe (rule_pool.py) month by month through 2025-26: do rules turn smoothly from making to losing money?
Share of rules making money and the average $ a trade by month, buys and shorts apart, next to the stock's open -> close drift; how much one month's ranking says about
the months after it; the length of winning streaks; the best rules of each quarter before and after it.  All of it next to the same days in shuffled order
(200 times), in which nothing can last.  $10k a trade after the study's costs.  Run from the repo root.  usage: rule_turns.py [TICKER]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402

SHUFFLES = 200


def monthly(on, x, M):
    n, v = M @ on, M @ x * 100
    with np.errstate(all="ignore"): return n, np.where(n >= 2, v / n, np.nan)  # $ a trade by month x rule, 2+ trades


def lag_corr(per, lags):
    out = []
    for lag in lags:
        r = []
        for a, b in zip(per[:-lag], per[lag:]):
            k = ~np.isnan(a) & ~np.isnan(b)
            if k.sum() > 50: r.append(np.corrcoef(np.argsort(np.argsort(a[k])), np.argsort(np.argsort(b[k])))[0, 1])
        out.append(np.mean(r))
    return np.array(out)


def streaks(per):
    """(chance that a winning month is followed by one, share of winning months, average length of a winning streak)"""
    w = np.where(np.isnan(per), np.nan, per > 0); a, b = w[:-1], w[1:]; k = ~np.isnan(a) & ~np.isnan(b); stay = b[k & (a == 1)].mean(); return stay, np.nanmean(w), 1 / (1 - stay)


def main():
    ticker = sys.argv[1].upper() if len(sys.argv) > 1 else "DELL"; pd.set_option("display.width", 200); S = Search(ticker); keep = S.days >= "2025-01-01"; days = S.days[keep]; on, x = S.on[keep], S.x[keep]
    hold = x[:, S.at[("long", 0, "09:35", "close", "long", "all")]]; use = on.sum(0) >= 24; on, x = on[:, use], x[:, use]; keys = [k for k, u in zip(S.keys, use) if u]
    side = np.array([{"long": 1, "short": -1}.get(k[4], 0) for k in keys]); per_m = pd.PeriodIndex(days, freq="M"); months = per_m.unique(); M = np.array([(per_m == m) for m in months], np.float32); n, per = monthly(on, x, M)
    T = pd.DataFrame({"stock open->close %": [hold[per_m == m].sum() for m in months], "rules making money %": np.nanmean(np.where(np.isnan(per), np.nan, per > 0), 1) * 100, "avg $/trade": np.nanmean(per, 1), "buys: making money %": np.nanmean(np.where(np.isnan(per), np.nan, per > 0)[:, side > 0], 1) * 100, "shorts: making money %": np.nanmean(np.where(np.isnan(per), np.nan, per > 0)[:, side < 0], 1) * 100}, index=months)
    print(f"=== {ticker}: {use.sum()} rules with 24+ trades in {days[0].date()}..{days[-1].date()} ({(side > 0).sum()} buys, {(side < 0).sum()} shorts)"); print(T.round(0).astype(int).to_string())
    print("correlation with the stock's drift that month: buys %.2f, shorts %.2f; drift this month with the next %.2f" % (T.iloc[:, 3].corr(T.iloc[:, 0]), T.iloc[:, 4].corr(T.iloc[:, 0]), T.iloc[:-1, 0].reset_index(drop=True).corr(T.iloc[1:, 0].reset_index(drop=True))))
    lags = (1, 2, 3, 6); real, st = lag_corr(per, lags), streaks(per); rng = np.random.default_rng(3); z, zs = [], []
    for _ in range(SHUFFLES): p = rng.permutation(len(days)); q = monthly(on[p], x[p], M)[1]; z.append(lag_corr(q, lags)); zs.append(streaks(q))
    z, zs = np.array(z), np.array(zs); print("\nrank correlation of the rules' $ a trade between months, by months apart (shuffled days: 5-95%)"); [print(f"  {l} apart: {real[i]:+.2f}  ({np.percentile(z[:, i], 5):+.2f} to {np.percentile(z[:, i], 95):+.2f})") for i, l in enumerate(lags)]
    print("a winning month is followed by another: %.0f%% of the time (winning months in all: %.0f%%); average winning streak %.1f months | shuffled %.0f%% (%.0f to %.0f), %.1f" % (st[0] * 100, st[1] * 100, st[2], zs[:, 0].mean() * 100, *np.percentile(zs[:, 0], [5, 95]) * 100, zs[:, 2].mean()))
    q = pd.PeriodIndex(days, freq="Q"); qs = q.unique(); Q = np.array([(q == k) for k in qs], np.float32); nq, vq = Q @ on, Q @ x * 100; pq = np.where(nq >= 5, vq / np.maximum(nq, 1), np.nan); print("\nthe best 5% of rules of each quarter: $ a trade in every quarter")
    rows = []
    for i, k in enumerate(qs): top = np.flatnonzero(pq[i] >= np.nanpercentile(pq[i], 95)); rows.append([vq[j, top].sum() / nq[j, top].sum() for j in range(len(qs))] + [f"{(side[top] > 0).mean():.0%}"])
    print(pd.DataFrame(rows, index=[f"best of {k}" for k in qs], columns=[*map(str, qs), "buys"]).round(0).to_string())
    big = [r[i + o] for o in (-3, -2, -1, 0, 1, 2, 3) for i, r in enumerate(rows) if 0 <= i + o < len(qs)]; cnt = [sum(0 <= i + o < len(qs) for i in range(len(qs))) for o in (-3, -2, -1, 0, 1, 2, 3)]; e = np.cumsum([0] + cnt); path = [np.mean(big[a:b]) for a, b in zip(e, e[1:])]; print("average by quarters from the best one, -3..+3:", np.round(path).astype(int).tolist())
    # the month path around a quarter's winners: are the months next to it still good?
    near = []
    for i, k in enumerate(qs):
        top = np.flatnonzero(pq[i] >= np.nanpercentile(pq[i], 95)); a = months.get_loc(k.asfreq("M", "start"))
        for o in range(-3, 6):
            if 0 <= a + o < len(months) and n[a + o, top].sum(): near.append((o, (M[a + o] @ x[:, top]).sum() * 100, n[a + o, top].sum()))
    G = pd.DataFrame(near, columns=["o", "v", "n"]).groupby("o").sum(); print("by month from the quarter's first month (0-2 = the quarter itself):", (G.v / G.n).round(0).astype(int).to_dict())
    pd.to_pickle(dict(T=T, months=months, path=G.v / G.n, rows=rows, qs=qs, keys=keys, per=per, x=x, on=on, days=days), f"logs/stock_pattern_20261212/rule_turns_{ticker}.pkl")
    for nm, sig in ((("gap + bar up"), ("gap_bar_up", .25, "09:35", "14:00", "long", "all")), ("strong-close short", ("prior_strong_below", .3, "10:00", "close", "short", "all"))):
        if ticker == "DELL": j = keys.index(sig); print(nm, "by month:", [f"{v:+.0f}/{int(c)}" for v, c in zip(M @ x[:, j] * 100, n[:, j])])


if __name__ == "__main__":
    main()
