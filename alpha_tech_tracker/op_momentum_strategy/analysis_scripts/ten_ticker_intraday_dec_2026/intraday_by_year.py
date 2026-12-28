"""Did the 20 best Nasdaq-100 members of 2024 keep their intraday gain?  Per ticker and year since 2023: the sum of the open -> close moves, the sum of the overnight moves,
the stock's own return, and the average size of a day's open -> close move; then how each year ranks against the next.  Percent, before costs, dividends left out.
Run from the repo root.  usage: intraday_by_year.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = ["ticker_switch_lab.py", "APP", "--end", "2026-12-24"]
import pandas as pd  # noqa: E402
import ticker_switch_lab as lab  # noqa: E402

TICKERS = "APP MSTR PLTR NVDA AXON AVGO CEG MRVL NFLX DASH META ARM TTD TSLA FTNT ISRG AMZN BKNG TMUS COST".split()
DRAWN = ["AXON", "ARM", "TTD", "ISRG", "META"]


def one(t):
    g = lab.load(t, full_only=False); d = pd.DataFrame({k: (x.Open.iloc[0], x.Close.iloc[-1]) for k, x in g.items()}, index=["o", "c"]).T.sort_index(); d["day"] = (d.c / d.o - 1) * 100; d["night"] = (d.o / d.c.shift() - 1) * 100
    y = d.groupby(d.index.year); return pd.DataFrame(dict(t=t, day=y.day.sum(), night=y.night.sum(), size=y.day.apply(lambda s: s.abs().mean()), up=y.day.apply(lambda s: (s > 0).mean() * 100), n=y.size(), stock=(y.c.last() / y.c.last().shift() - 1) * 100)).loc[2023:]


def main():
    pd.set_option("display.width", 220, "display.max_columns", 40)
    with ProcessPoolExecutor(5) as p: X = pd.concat(list(p.map(one, TICKERS))); X.index.name = "y"
    X = X[X.n > 200]
    for c in ("day", "night", "stock", "size"):
        W = X.reset_index().pivot(index="t", columns="y", values=c).reindex(TICKERS); print(f"\n=== {c}"); print(W.round(1).to_string()); print("average", W.mean().round(1).to_dict(), "median", W.median().round(1).to_dict(), "up", (W > 0).sum().to_dict(), "\nfive drawn", W.loc[DRAWN].mean().round(1).to_dict())
        print("rank correlation", {f"{a}->{b}": round(W[a].rank().where(W[b].notna()).corr(W[b].rank().where(W[a].notna())), 2) for a, b in ((2023, 2024), (2024, 2025), (2025, 2026), (2024, 2026))})
        if c == "day": print("up all three years:", list(W.index[(W[[2024, 2025, 2026]] > 0).all(1)]), "down in both 2025 and 2026:", list(W.index[(W[[2025, 2026]] < 0).all(1)]), "top half of 2024 ->", W.loc[W[2024].nlargest(10).index].mean().round(1).to_dict(), "bottom half ->", W.loc[W[2024].nsmallest(10).index].mean().round(1).to_dict())


if __name__ == "__main__":
    main()
