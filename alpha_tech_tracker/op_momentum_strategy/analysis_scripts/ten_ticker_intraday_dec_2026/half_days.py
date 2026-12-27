"""The half-the-days check on the book's 13 rules.  300 random splits of the days in two halves, for 2026 and for 2020-26 (halved within each year).
both: share of splits in which the rule makes money in both halves.  found: share in which the search on one half has the rule or a near twin among its best 15
(rule_hindsight.py); other half: what the listed rule then makes a trade on the days not used, next to all rules on the lists.
real: the correlation of the t-stats of all the ticker's rules between the halves, stepped up to the full days (2r / (1 + r)): how much of the difference between
rules is more than luck.  left: the rule's $ a trade after pulling its t-stat that far towards the average rule's.  As the rules were chosen with all these days
seen, only `left` allows for the choice, and roughly.  $10k a trade, the study's costs.  Run from the repo root.  usage: half_days.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import TWIN, Search  # noqa: E402
from rule_pool import BOOK  # noqa: E402

SPLITS, FEWEST = 300, {"2026": 5, "2020-26": 10}  # trades a half


def study(ticker):
    S = Search(ticker); rng = np.random.default_rng(21); out, lists = [], []; mine = {n: S.at[b[1:]] for n, b in BOOK.items() if b[0] == ticker}; every = np.ones(len(S.keys), bool)
    twins = {n: set(np.flatnonzero(S.z.T @ S.z[:, i] >= TWIN)) for n, i in mine.items()}
    for period, use in (("2026", S.days.year == 2026), ("2020-26", S.days.year >= 2020)):
        A = np.zeros((SPLITS, len(S.days)), np.float32)
        for y in set(S.days.year[use]):
            ix = np.flatnonzero(S.days.year == y)
            for r in range(SPLITS): A[r, rng.permutation(ix)[:len(ix) // 2]] = 1
        B = use.astype(np.float32) - A; a, b, full = S.stats(A), S.stats(B), S.stats(use.astype(np.float32)); few = FEWEST[period]; pool = full[0] >= 2 * few
        r = np.mean([np.corrcoef(a[2][k][m], b[2][k][m])[0, 1] for k in range(SPLITS) for m in [pool & (a[0][k] >= few) & (b[0][k] >= few)]]); real = max(0, 2 * r / (1 + r)); mean_t = full[2][pool].mean()
        short = [S.shortlist(a[0][k], a[1][k], a[2][k], few, every) for k in range(SPLITS)]
        lists.append(dict(ticker=ticker, period=period, real=real, an=sum(a[0][k][j].sum() for k, j in enumerate(short)), av=sum(a[1][k][j].sum() for k, j in enumerate(short)) * 100, bn=sum(b[0][k][j].sum() for k, j in enumerate(short)), bv=sum(b[1][k][j].sum() for k, j in enumerate(short)) * 100))
        for n, i in mine.items():
            hit = [(k, next(j for j in x if j in twins[n])) for k, x in enumerate(short) if any(j in twins[n] for j in x)]; per = full[1][i] / full[0][i] * 100; t = full[2][i]
            f = lambda s: sum(s[1][k][j] for k, j in hit) * 100 / max(sum(s[0][k][j] for k, j in hit), 1) if len(hit) >= 10 else np.nan
            out.append(dict(rule=n, period=period, trades=int(full[0][i]), per=per, t=t, both=np.mean((a[1][:, i] > 0) & (b[1][:, i] > 0)), found=len(hit) / SPLITS, used=f(a), other=f(b), real=real, left=per * (mean_t + real * (t - mean_t)) / t))
    return out, lists


def main():
    pd.set_option("display.width", 200)
    with ProcessPoolExecutor(8) as p: res = list(p.map(study, dict.fromkeys(b[0] for b in BOOK.values())))
    X, L = (pd.DataFrame([x for r in res for x in r[k]]) for k in (0, 1))
    for p in ("2026", "2020-26"):
        x = X[X.period == p].drop(columns="period").sort_values("left", ascending=False); l = L[L.period == p]; print(f"\n=== {p}"); print(x.round(2).to_string(index=False)); print(f"every rule on the lists: ${l.av.sum() / l.an.sum():+.0f} a trade on the half used, ${l.bv.sum() / l.bn.sum():+.0f} on the other half; book: {(x.per * x.trades).sum() / x.trades.sum():+.0f} a trade, left {(x.left * x.trades).sum() / x.trades.sum():+.0f}")


if __name__ == "__main__":
    main()
