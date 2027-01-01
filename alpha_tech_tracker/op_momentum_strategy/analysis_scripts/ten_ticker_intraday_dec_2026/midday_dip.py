"""The midday dip buy: a ticker in an uptrend (close and MA20 above a rising MA50) is more than 0.3 ADR below the day's VWAP at 12:30 ET (9:30 Pacific): buy, sell at the close.
1. Every entry time from 12:00 to 14:30, all tickers.  2. By ticker at 12:30.  3. The steadiness check for new rules.  4. ALAB, APP, BE (the first in that order that dips, one a day) next to the book and the
shared fourth slot: in the slot when it is free at 12:30, in an unused book slot, in a slot of its own.  A ticker the book or the slot still holds is skipped.
$ a trade at $10k less COST of midday_rules.py (10 bps; DELL 7).  Writes the trades to logs/stock_pattern_20261212/midday_dip_trades.csv.  Run from the repo root.  usage: midday_dip.py"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

THREE, FAR, NOON30 = ["ALAB", "APP", "BE"], .3, 35
OUT = Path("logs/stock_pattern_20261212/midday_dip_trades.csv")


def dips(ticker):
    """Every uptrend dip of one ticker at each entry time, and how many uptrend days it had."""
    import midday_rules as M  # sets LAB_FILL
    sys.argv = ["ticker_switch_lab.py", ticker, "--end", M.LAST.isoformat()]
    import ticker_switch_lab as lab
    lab.TICKER, lab.END = ticker, M.LAST; f, C, _ = lab.build(); r = lab.RAW; out = []
    for e, b in M.ENTRY.items():
        far = (C[:, b] - r["vw"][:, b]) / r["adr"]; k = (f.st_ma.values == 1) & (far < -FAR)
        out.append(pd.DataFrame(dict(ticker=ticker, day=pd.DatetimeIndex(f.day), at=e, far=far, entry=C[:, b], exit=C[:, 77], usd=(C[:, 77] / C[:, b] - 1) * 1e4 - M.COST.get(ticker, 10)))[k])
    return pd.concat(out)


def book():
    """One row a session: the flat book's and the slot's $, and their trades as (ticker, exit bar)."""
    from doubling_method import build
    import midday_rules as M
    os.environ.pop("LAB_FILL", None)  # the book's own bars, as in its study
    _, D, days = build(M.LAST); of = lambda x: [(t.ticker, t.exit_bar) for t in x]
    return pd.DataFrame(dict(book=[sum(t.pct for t in d.book) * 100 for d in D], slot=[sum(t.pct for t in d.slot) * 100 for d in D], held=[of(d.book) for d in D], used=[of(d.slot) for d in D]), days)


def text(x): return f"{x.mean():+.0f} ({len(x)}, {(x > 0).mean():.0%})" if len(x) else "-"


def periods(q): d = q.day; return {"all": text(q.usd), "2020-24": text(q.usd[d < "2025"]), "2025": text(q.usd[(d >= "2025") & (d < "2026")]), "2026": text(q.usd[d >= "2026"])}


def main():
    import midday_rules as M
    from rule_health_book import steadiness
    pd.set_option("display.width", 230, "display.max_columns", 40)
    with ProcessPoolExecutor(1) as one: B = one.submit(book); B = B.result()
    with ProcessPoolExecutor(5) as p: X = pd.concat(p.map(dips, M.TICKERS)).reset_index(drop=True)
    print(f"=== 1 entry time (ET), {len(M.TICKERS)} tickers"); print(pd.DataFrame({e: periods(X[X["at"] == e]) for e in M.ENTRY}).T.to_string())
    X = X[X["at"] == "12:30"].sort_values("day"); days = X.groupby("day").usd.sum().sort_values(ascending=False)
    print(f"total {X.usd.sum():+,.0f}; the best 5 days {days[:5].sum() / days.sum():.0%} of it, the best one {days.index[0].date()} {days.iloc[0]:+,.0f}")
    print("\n=== 2 by ticker, 12:30"); print(pd.DataFrame({t: periods(g) for t, g in X.groupby("ticker")}).T.assign(total=X.groupby("ticker").usd.sum().round()).sort_values("total", ascending=False).to_string())
    B["busy"] = [any(e > NOON30 for _, e in u) for u in B.used]
    q = X[X.ticker.isin(THREE) & X.day.isin(B.index)].copy(); q["rank"] = q.ticker.map(THREE.index); q = q.sort_values(["day", "rank"]); k = B.loc[q.day]
    q = q[[not any(n == t and e > NOON30 for n, e in a + b) for t, a, b in zip(q.ticker, k.held, k.used)]]; k = B.loc[q.day]; busy = k.busy.values; room = k.held.map(len).values < 3
    ways = {"fourth slot when free": q[~busy], "unused book slot": q[room], "slot of its own": q}; ways = {n: x.groupby("day").head(1) for n, x in ways.items()}
    s = {"all 15 tickers": X, "ALAB, APP, BE, every dip": X[X.ticker.isin(THREE)], **{f"the three, {n}": x for n, x in ways.items()}}
    print("\n=== 3 steadiness: must make money without its best tenth and in most half-years"); print(pd.DataFrame([dict(rule=n, **steadiness(x.set_index("day").usd.sort_index())) for n, x in s.items()]).round(1).to_string(index=False))
    print("\n=== 4 with the book (flat $10k a trade, not compounded)"); rng = np.random.default_rng(4); rows = {}; both = B.book + B.slot
    fall = lambda p: (p.cumsum() - p.cumsum().cummax().clip(lower=0)).min()
    for n, base, x in [("book", B.book, None), ("book + unused book slot", B.book, ways["unused book slot"]), ("book + slot of its own", B.book, ways["slot of its own"]), ("book + fourth slot", both, None), ("... + dip when it is free", both, ways["fourth slot when free"]), ("... + slot of its own", both, ways["slot of its own"])]:
        a = pd.Series(0., B.index) if x is None else x.set_index("day").usd.reindex(B.index).fillna(0); p = base + a; z = a.values[rng.integers(0, len(a), (3000, len(a)))].sum(1)
        rows[n] = dict(total=f"{p.sum():+,.0f}", fall=f"{fall(p):,.0f}", sharpe=round(p.mean() / p.std() * 252 ** .5, 2), dip="-" if x is None else f"{a.sum():+,.0f}", trades=0 if x is None else len(x), of_2026=0 if x is None else int((x.day >= "2026").sum()), a_trade="-" if x is None else round(x.usd.mean()), range_5_95="-" if x is None else "{:+,.0f} to {:+,.0f}".format(*np.percentile(z, [5, 95])))
    print(pd.DataFrame(rows).T.to_string()); w = ways["fourth slot when free"]; print("fourth slot free at 12:30:", f"{(~B.busy).mean():.0%} of days, {(~B.busy)['2026':].mean():.0%} in 2026"); print("the dip by year:", w.groupby(w.day.dt.year).usd.agg(["size", "sum"]).round().astype(int).T.to_dict())
    OUT.parent.mkdir(parents=True, exist_ok=True); pd.concat([x.assign(way=n) for n, x in ways.items()]).drop(columns="rank").round(4).to_csv(OUT, index=False); print("trades:", OUT)


if __name__ == "__main__":
    main()
