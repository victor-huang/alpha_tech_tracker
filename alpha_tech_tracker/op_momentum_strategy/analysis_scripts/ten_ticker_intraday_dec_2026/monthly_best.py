"""Each month's best rules through a year: do the same ones come back?  Tickers: Nasdaq-100 members on the last day of the year before, the 20 best by that year's
return, five drawn at random (seed YYYY1231).  At every month end the five different rules (daily P&L correlation under 0.7, 5+ trades) with the biggest total P&L of
the month, i.e. the biggest share of the month's |open -> close| moves.  Then how often a month's rule or a near twin is among the next month's five, what the picks
have in common, and what they made the next month; next to the same days in shuffled order (200 times).  7 bps, $10k a trade.
A full session with a few 5-min bars missing (AXON: one a day is usual) is kept, the last price carried forward.
Run from the repo root with the ALPACA_* keys.  usage: monthly_best.py [YEAR]"""
import os
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import TWIN, Search  # noqa: E402
from rule_pool import END  # noqa: E402

YEAR = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
FIVE, FEWEST, SHUFFLES = 5, 5, 200


def draw():
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    from alpha_tech_tracker.research.index_membership import members_as_of
    m = sorted(members_as_of(f"{YEAR - 1}-12-31", ["NDX100"]) - {"GOOG"}); c = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
    x = c.get_stock_bars(StockBarsRequest(symbol_or_symbols=m, timeframe=TimeFrame.Day, start=pd.Timestamp(f"{YEAR - 2}-12-20"), end=pd.Timestamp(f"{YEAR}-01-01"), adjustment=Adjustment.ALL, feed=DataFeed.SIP)).df.close.unstack(0)
    x.index = pd.DatetimeIndex(x.index.date); r = (x[:f"{YEAR - 1}-12-31"].iloc[-1] / x[:f"{YEAR - 2}-12-31"].iloc[-1] - 1).dropna().sort_values(ascending=False).head(20)
    return r, random.Random((YEAR - 1) * 10000 + 1231).sample(sorted(r.index), 5)


def fill_gaps(ticker):
    """Patch the lab's loader: sessions of 60-77 bars that start at 09:30 and end near 16:00 get the missing bars at the last close, volume 0."""
    argv, sys.argv = sys.argv, ["ticker_switch_lab.py", ticker, "--end", END.isoformat()]
    try:
        import ticker_switch_lab as lab
    finally:
        sys.argv = argv
    load = lab.load

    def filled(t, full_only=True):
        g = load(t, full_only)
        if full_only: return g
        for d, x in g.items():
            if 60 <= len(x) < 78 and x.index[0].strftime("%H:%M") == "09:30" and x.index[-1].strftime("%H:%M") >= "15:45":
                y = x.reindex(pd.date_range(x.index[0], periods=78, freq="5min")); y["Close"] = y.Close.ffill(); y["Volume"] = y.Volume.fillna(0)
                for c in ("Open", "High", "Low"): y[c] = y[c].fillna(y.Close)
                g[d] = y
        return g
    lab.load = filled


def study(ticker):
    fill_gaps(ticker); S = Search(ticker, 7); days = S.days; ix = np.flatnonzero((days >= f"{YEAR}-01-01") & (days < f"{YEAR + 1}-02-01")); mon = pd.PeriodIndex(days[ix], freq="M"); months = mon.unique(); M = np.array([mon == m for m in months], np.float32); assert len(months) == 13 and M.sum(1).min() >= 15, (ticker, M.sum(1))
    move = S.x[:, S.at[("long", 0, "09:35", "close", "long", "all")]][ix] + .07; sig = np.array([k[0] for k in S.keys]); side = np.array([k[4] for k in S.keys]); every = np.ones(len(S.keys), bool); rng = np.random.default_rng(8)

    def run(order):
        on, x = S.on[ix][order], S.x[ix][order]; n, v = M @ on, M @ x; picks = [S.shortlist(n[k], v[k], v[k], FEWEST, every, FIVE) for k in range(12)]; tw = lambda a, b: (S.z[:, a].T @ S.z[:, b]) >= TWIN
        back = np.mean([tw(picks[k], picks[k + 1]).any(1).mean() for k in range(11)]); kind = np.mean([np.isin(sig[picks[k]], sig[picks[k + 1]]).mean() for k in range(11)]); sd = np.mean([np.mean([(side[a] == side[picks[k + 1]]).mean() for a in picks[k]]) for k in range(11)])
        nn, nv = sum(n[k + 1][picks[k]].sum() for k in range(12)), sum(v[k + 1][picks[k]].sum() for k in range(12)); flat = np.concatenate(picks); T = tw(flat, flat); mth = np.repeat(np.arange(12), [len(p) for p in picks]); most = max(len(set(mth[t])) for t in T)
        return dict(back=back, kind=kind, side=sd, per=nv / nn * 100, most=most), picks, n, v
    real, picks, n, v = run(np.arange(len(ix))); null = pd.DataFrame([run(np.r_[rng.permutation(np.flatnonzero(mon.year == YEAR)), np.flatnonzero(mon.year > YEAR)])[0] for _ in range(SHUFFLES)]); rows = []
    room = M @ np.abs(move)
    for k in range(12):
        for p, i in enumerate(picks[k]):
            again = [str(months[q])[5:] for q in range(12) if q != k and (S.z[:, i] @ S.z[:, picks[q]] >= TWIN).any()]
            rows.append(dict(ticker=ticker, month=str(months[k]), place=p + 1, rule="/".join(map(str, S.keys[i])), signal=sig[i], side=side[i], entry=S.keys[i][2], exit=S.keys[i][3], stage=S.keys[i][5], drift=(M[k] @ move), room=room[k], n=n[k][i], v=v[k][i] * 100, n1=n[k + 1][i], v1=v[k + 1][i] * 100, room1=room[k + 1], again=",".join(again)))
    pool = {a: Counter(np.array([k[j] for k in S.keys])) for a, j in (("signal", 0), ("entry", 2), ("exit", 3), ("side", 4), ("stage", 5))}
    return rows, real, null, {a: {q: c / len(S.keys) for q, c in p.items()} for a, p in pool.items()}


def main():
    pd.set_option("display.width", 230, "display.max_rows", 400, "display.max_colwidth", 60); r, names = draw(); print(f"top 20 of {YEAR - 1}:", (r * 100).round(0).astype(int).to_dict(), "\ndrawn:", names)
    with ProcessPoolExecutor(5) as p: res = list(p.map(study, names))
    X = pd.DataFrame([x for q in res for x in q[0]]); X["share"] = X.v / X.room
    print("\n=== the best rule of every month (share of the month's open -> close moves it caught; next month)")
    for t, g in X[X.place == 1].groupby("ticker", sort=False): print(t); print(g.assign(share=g.share.round(0), v=g.v.round(0), v1=g.v1.round(0), drift=g.drift.round(0))[["month", "drift", "rule", "n", "v", "share", "n1", "v1", "again"]].to_string(index=False))
    a, b = X.groupby(["ticker", "month"], sort=False).apply(lambda g: pd.Series(dict(v=g.v.mean(), room=g.room.iloc[0], v1=g.v1.mean(), room1=g.room1.iloc[0]))).groupby("ticker", sort=False).sum(), X.groupby("ticker", sort=False)[["v", "n", "v1", "n1"]].sum()
    print("\n=== all five rules a month: share of the moves caught / $ a trade, in the month and in the next"); print(pd.DataFrame(dict(caught=a.v / a.room, next=a.v1 / a.room1, per=b.v / b.n, per_next=b.v1 / b.n1, picks_up_next=X[X.n1 > 0].groupby("ticker", sort=False).v1.apply(lambda s: (s > 0).mean() * 100))).round(1).to_string()); print(f"together: $ a trade {X.v.sum() / X.n.sum():+.0f} -> {X.v1.sum() / X.n1.sum():+.0f}; total {X.v.sum():+,.0f} -> {X.v1.sum():+,.0f}; next month up {(X[X.n1 > 0].v1 > 0).mean():.0%}")
    print("\n=== do they come back? real / shuffled days 5-95%"); lab = dict(back="the rule or a twin is in the next month's five", kind="same signal type in the next month's five", side="same side as a pick of the next month", most="most months any one rule (with twins) was picked", per="$ a trade next month")
    for k, nm in lab.items():
        z = sum(q[2][k].values for q in res) / len(res); f = 1 if k in ("most", "per") else 100; print(f"{nm:50s} {np.mean([q[1][k] for q in res]) * f:6.1f}  ({np.percentile(z, 5) * f:.1f} to {np.percentile(z, 95) * f:.1f})   by ticker {[round(q[1][k] * f, 1) for q in res]}")
    print("\n=== what the picks have in common: share of picks / share of all rules, %")
    for c in ("side", "entry", "exit", "stage", "signal"): w = X[c].value_counts(normalize=True) * 100; print(c, {k: f"{v:.0f}/{np.mean([q[3][c].get(k, 0) for q in res]) * 100:.0f}" for k, v in w.head(12).items()})
    s = X.groupby(["month", "ticker"], sort=False).apply(lambda g: pd.Series(dict(buys=(g.side == "long").mean() - (g.side == "short").mean(), drift=g.drift.iloc[0]))); print("correlation of the month's drift with buys less shorts among the picks:", round(s.buys.corr(s.drift), 2))
    print("\nsides by month:"); print(X.groupby(["month", "side"], sort=False).size().unstack(fill_value=0).to_string()); print("\nmost repeated (rule with twins picked in 3+ other months):"); g = X.assign(k=X.again.str.split(",").apply(lambda q: len([u for u in q if u]))); print(g[g.k >= 3].sort_values("k", ascending=False).drop_duplicates(["ticker", "again"])[["ticker", "month", "rule", "again", "v", "v1"]].head(25).round(0).to_string(index=False))
    X.to_csv(f"logs/stock_pattern_20261212/monthly_best_{YEAR}.csv", index=False)


if __name__ == "__main__":
    main()
