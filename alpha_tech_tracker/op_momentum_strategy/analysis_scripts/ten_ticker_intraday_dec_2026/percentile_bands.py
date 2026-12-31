"""Rules (or tickers) that were good but not the best: do they hold up better the year after?  For every ticker the rules of rule_pool.py with 15+ trades in a
year are ranked by that year's t-stat and cut in bands; each band is taken whole, so its number is what a random pick from it makes on average.  Filters on the
years before: none; "most" = profitable in total and in 60% of them; "every" = in each year with 5+ trades, two such years at least.
Tickers: the top 20% of the Nasdaq-100 by 2025 return (blind_pick.csv), and the ten around the 70th percentile (intraday_share_2025.csv).  7 bps, $10k a trade.
The same for choosing years 2022-24 on the first 20 tickers.  Run from the repo root.  usage: percentile_bands.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from blind_2025 import PICKS, SHARES  # noqa: E402
from rule_hindsight import Search  # noqa: E402

BANDS = {"best 1": None, "top 5%": (.95, 1.01), "85-95": (.85, .95), "75-85": (.75, .85), "65-75": (.65, .75), "45-55": (.45, .55), "bottom 20%": (-.01, .2)}


def study(ticker):
    S = Search(ticker, 7); out = []; day = lambda s: pd.Timestamp(s)
    if ticker == "WDC": k = (S.days >= "2025-02-24") & (S.days <= "2025-03-24"); S.on[k] = 0; S.x[k] = 0
    years = {y: S.stats(S.window(day(f"{y}-01-01"), day(f"{y + 1}-01-01"))) for y in range(2020, 2027)}
    for fit in (2022, 2023, 2024, 2025):
        n, s, t = years[fit]; e = n >= 15
        if (S.days.year == fit).sum() < 60 or not e.any(): continue
        old = [years[y] for y in range(2020, fit)]; good, seen = sum((o[0] >= 5) & (o[1] > 0) for o in old), sum(o[0] >= 5 for o in old); on, ov = sum(o[0] for o in old), sum(o[1] for o in old)
        filters = {"none": e, "most": e & (on >= 20) & (ov > 0) & (good >= .6 * seen) & (seen > 0), "every": e & (seen >= 2) & (good == seen) & (ov > 0)}; pct = np.full(len(n), np.nan); pct[e] = pd.Series(t[e]).rank(pct=True).values
        parts = {"year": years[fit + 1], **{f"Q{q + 1}": S.stats(S.window(day(f"{fit + 1}-{3 * q + 1:02d}-01"), day(f"{fit + 1}-{3 * q + 1:02d}-01") + pd.DateOffset(months=3))) for q in range(4)}}
        for f, ok in filters.items():
            for b, r in BANDS.items():
                m = np.zeros(len(n), bool)
                if r is None: j = np.where(ok, t, -np.inf).argmax(); m[j] = ok[j]
                else: m = ok & (pct > r[0]) & (pct <= r[1])
                if not m.any(): continue
                k = m.sum(); y = parts["year"]; act = m & (y[0] >= 5); out.append(dict(ticker=ticker, fit=fit, filter=f, band=b, rules=k, n0=n[m].sum() / k, v0=s[m].sum() * 100 / k, won=(y[1][act] > 0).sum(), active=act.sum(), **{f"n_{a}": z[0][m].sum() / k for a, z in parts.items()}, **{f"v_{a}": z[1][m].sum() * 100 / k for a, z in parts.items()}))
    return out


def table(x, rng):
    rows = []
    for (f, b), g in x.groupby(["filter", "band"], sort=False):
        a = g[["v_year", "n_year"]].values; z = a[rng.integers(0, len(a), (2000, len(a)))].sum(1); z = z[:, 0] / z[:, 1]
        rows.append({"filter": f, "band": b, "tickers": g.ticker.nunique(), "rules": g.rules.sum(), "$ when chosen": g.v0.sum() / g.n0.sum(), "$ next year": g.v_year.sum() / g.n_year.sum(), "5%": np.percentile(z, 5), "95%": np.percentile(z, 95), "rules up %": g.won.sum() / max(g.active.sum(), 1) * 100, "tickers up": (g.v_year > 0).sum(), **{q: g[f"v_{q}"].sum() / g[f"n_{q}"].sum() for q in ("Q1", "Q2", "Q3", "Q4")}})
    return pd.DataFrame(rows).set_index(["filter", "band"]).round(0).astype(int)


def main():
    pd.set_option("display.width", 200, "display.max_rows", 200); top = list(pd.read_csv(PICKS, index_col=0).index); R = pd.read_csv(SHARES, index_col=0); mid = list(R.index[R["rank"].between(26, 35)]); print("around the 70th percentile by 2025 return:", R.loc[mid].ret.round(0).to_dict())
    with ProcessPoolExecutor(8) as p: X = pd.DataFrame([r for x in p.map(study, top + mid) for r in x])
    rng = np.random.default_rng(6); w = X[X.fit == 2025]; print("\n=== top 20% tickers: rules by their 2025 rank, $ a trade in 2026"); print(table(w[w.ticker.isin(top)], rng).to_string())
    print("\n=== tickers around the 70th percentile: the same"); print(table(w[w.ticker.isin(mid)], rng).to_string())
    print("\n=== all four choosing years 2022-25, top 20% tickers: $ a trade the year after"); g = X[X.ticker.isin(top)]; print(table(g, rng).to_string()); t = g.groupby(["filter", "band", "fit"], sort=False)[["v_year", "n_year"]].sum(); print((t.v_year / t.n_year).unstack().rename(columns=lambda y: f"{y}->{y + 1}").round(0).astype(int).to_string())


if __name__ == "__main__":
    main()
