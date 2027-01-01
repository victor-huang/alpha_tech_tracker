"""The high-growth book's recipe run as if on 2025-12-31: tickers and rules from data up to that day only, traded through 2026.
Tickers: Nasdaq-100 members that day, the top 20% by 2025 return (blind_pick.csv: 20 names), 5 drawn at random (seed fixed beforehand); all 20 are run to show
what the draw did.  Rules: rule_pool.py's, ranked by t-stat on 2025 (15+ trades), profitable before 2025 in total and in 60% of the years when there are 20+
trades; the best one a ticker, or the best three different ones.  Other ways to choose are shown next to it.  $10k a trade, not compounded.
Run from the repo root.  --intraday .6: only names whose open -> close moves made that share of the 2025 gain (log returns, intraday_share_2025.csv), 5 drawn again with the same seed.
usage: blind_2025.py [--bps 7] [--intraday SHARE]"""
import argparse
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402

PICKS = "logs/stock_pattern_20261212/blind_pick.csv"
SHARES, SEED = "logs/stock_pattern_20261212/intraday_share_2025.csv", 20251231
CUT, BEFORE, END = pd.Timestamp("2026-01-01"), pd.Timestamp("2025-01-01"), pd.Timestamp("2027-01-01")
MAIN = "2025, earlier years agree"


def study(job):
    ticker, bps = job; S = Search(ticker, bps); w = lambda a, b: S.window(pd.Timestamp(a), pd.Timestamp(b)); every = np.ones(len(S.keys), bool)
    if ticker == "WDC":  # SanDisk left on 2025-02-24: a false gap, and a wrong average range for a month
        k = (S.days >= "2025-02-24") & (S.days <= "2025-03-24"); S.on[k] = 0; S.x[k] = 0
    ways = {MAIN: (w(BEFORE, CUT), 15, S.ok_before(BEFORE)), "2025 only": (w(BEFORE, CUT), 15, every), "2020-25 as one": (w("2020-01-01", CUT), 30, every), "last 6 months, earlier agree": (w("2025-07-01", CUT), 10, S.ok_before(pd.Timestamp("2025-07-01")))}
    y26 = S.stats(w(CUT, END)); rows, daily = [], {}; t0 = S.stats(w("2020-01-01", BEFORE))
    for way, (win, fewest, ok) in ways.items():
        st = S.stats(win)
        for p, i in enumerate(S.shortlist(*st, fewest, ok, 3)):
            rows.append(dict(ticker=ticker, way=way, place=p + 1, rule="/".join(map(str, S.keys[i])), n0=int(st[0][i]), v0=st[1][i] * 100, t0=st[2][i], n_old=int(t0[0][i]), v_old=t0[1][i] * 100, n=int(y26[0][i]), v=y26[1][i] * 100))
            daily[way, p + 1] = pd.Series(S.x[:, i] * 100, S.days)[S.days >= CUT]
    e = S.stats(w(BEFORE, CUT))[0] >= 15; rows.append(dict(ticker=ticker, way="any rule (average)", place=1, n=y26[0][e].mean(), v=y26[1][e].mean() * 100))
    i = S.at[("long", 0, "09:35", "close", "long", "all")]; rows.append(dict(ticker=ticker, way="buy 09:35, sell the close, daily", place=1, n=int(y26[0][i]), v=y26[1][i] * 100))
    best = np.where(y26[0] >= 15, y26[2], -9).argmax(); rows.append(dict(ticker=ticker, way="best rule of 2026 (hindsight)", place=1, rule="/".join(map(str, S.keys[best])), n=int(y26[0][best]), v=y26[1][best] * 100))
    return rows, daily


def fall(x): c = x.cumsum(); return (c - c.cummax().clip(lower=0)).min()


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--bps", type=float, default=7); ap.add_argument("--intraday", type=float); a = ap.parse_args(); bps = a.bps; pd.set_option("display.width", 230, "display.max_colwidth", 60, "display.max_rows", 200)
    P = pd.read_csv(PICKS, index_col=0); 
    if a.intraday:
        share = pd.read_csv(SHARES, index_col=0).share; P = P[share.reindex(P.index) >= a.intraday].copy(); P["drawn"] = P.index.isin(random.Random(SEED).sample(sorted(P.index), 5)); print("pass the filter:", share[P.index].round(2).to_dict())
    drawn = P.index[P.drawn].tolist(); total = f"all {len(P)}"
    with ProcessPoolExecutor(8) as p: res = dict(zip(P.index, p.map(study, [(t, bps) for t in P.index])))
    R = pd.DataFrame([x for r, _ in res.values() for x in r]); one = R[(R.way == MAIN) & (R.place == 1)].set_index("ticker")
    print(f"{bps:g} bps a round trip; drawn: {drawn}\n\n=== {MAIN}: the best rule of every ticker, and 2026"); show = one.assign(drawn=P.drawn, per0=one.v0 / one.n0, per=one.v / one.n)[["drawn", "rule", "n_old", "v_old", "n0", "v0", "t0", "per0", "n", "v", "per"]]; print(show.sort_values("drawn", ascending=False, kind="stable").round(1).to_string())
    print("\n=== 2026 by way of choosing: P&L / trades / $ a trade / tickers up")
    for who, names in (("the 5 drawn", drawn), (total, list(P.index))):
        for way in R.way.unique():
            for k in ((1, 3) if (R[R.way == way].place > 1).any() else (1,)):
                x = R[(R.way == way) & (R.place <= k) & R.ticker.isin(names)]; g = x.groupby("ticker").v.sum(); print(f"{who:12s} {way:34s} best {k}: {x.v.sum():+9,.0f} / {x.n.sum():6,.0f} / {x.v.sum() / x.n.sum():+6.1f} / {(g > 0).sum()} of {len(g)}" + (f"   (when chosen {x.v0.sum() / x.n0.sum():+.0f} a trade)" if x.v0.notna().all() else ""))
    book = pd.concat([res[t][1][MAIN, 1] for t in drawn if (MAIN, 1) in res[t][1]], axis=1).fillna(0).sum(axis=1).sort_index(); print(f"\nthe 5-ticker book: {book.sum():+,.0f}, drawdown {fall(book):+,.0f}, worst day {book.min():+,.0f}, sharpe {book.mean() / book.std() * 252 ** .5:.2f}, days with a trade {(book != 0).sum()}"); print("by month", book.resample("M").sum().round(0).astype(int).tolist())
    v = one.v.reindex(P.index).fillna(0); every = np.array([v[list(c)].sum() for c in combinations(P.index, 5)]); print(f"every possible draw of 5 of the {len(P)} ({len(every):,}): median {np.median(every):+,.0f}, 5-95% {np.percentile(every, 5):+,.0f} to {np.percentile(every, 95):+,.0f}, above zero {(every > 0).mean():.0%}; this draw beats {(every < v[drawn].sum()).mean():.0%}")


if __name__ == "__main__":
    main()
