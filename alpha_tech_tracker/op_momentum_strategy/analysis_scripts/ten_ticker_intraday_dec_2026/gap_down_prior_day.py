"""The gap-down buy (opens more than 0.5 ADR below the prior close: buy 09:35, sell the close) split by the day before: after a down day (prior close below its open) against after an up day, on BE and
on the other book tickers; BE by year and with nearby cutoffs; the runner-up, a weak close yesterday (bottom 30% of the range) with a gap down over 0.25 ADR.  $ a trade at $10k, the study's cost.
Ranges = 5-95% of 4,000 resamples of the days.  Run from the repo root.  usage: gap_down_prior_day.py [LAST]   (last session, default 2026-12-30)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import rule_pool  # noqa: E402,F401  (sets LAB_START to 2020 before the lab is imported)

TICKERS = "BE QBTS RGTI ASTS ALAB DELL PLTR SNDK CRWV APP MRNA CRWD".split()


def days(ticker, last):
    """One row a session: gap and prior open-to-close move in ADR, prior close's place in its range, $ of a buy from 09:35 to the close."""
    argv, sys.argv = sys.argv, ["ticker_switch_lab.py", ticker, "--end", last.isoformat()]
    try:
        import ticker_switch_lab as lab
    finally:
        sys.argv = argv
    lab.TICKER, lab.END = ticker, last; f, C, _ = lab.build(); r = lab.RAW; cost = .07 if ticker == "DELL" else lab.COSTV
    return pd.DataFrame(dict(ticker=ticker, day=pd.DatetimeIndex(f.day), gap=(r["O"][:, 0] - r["pc"]) / r["adr"], prior=(r["pC"] - r["pO"]) / r["pA"], place=(r["pC"] - r["pL"]) / np.maximum(r["pH"] - r["pL"], 1e-9), usd=((C[:, 77] / C[:, 0] - 1) * 100 - cost) * 100))


def show(x): return f"{x.mean():+.0f} ({len(x)}, {(x > 0).mean():.0%})" if len(x) else "-"


def line(q):
    x, y = q.usd, q.day.dt.year; return dict(all=show(x), error=round(x.std(ddof=1) / len(x) ** .5), total=round(x.sum()), before_2025=show(x[y < 2025]), y2025=show(x[y == 2025]), y2026=show(x[y == 2026]), deepest_fall=round((x.cumsum().cummax().clip(lower=0) - x.cumsum()).max()), without_best3=round(x.sort_values()[:-3].sum()))


def main():
    last = date.fromisoformat((sys.argv[1:] + ["2026-12-30"])[0]); pd.set_option("display.width", 230, "display.max_columns", 40)
    with ProcessPoolExecutor(5) as p: X = pd.concat(p.map(partial(days, last=last), TICKERS))
    G = X[X.gap < -.5]; red, weak = G.prior < 0, X[(X.gap < -.25) & (X.place < .3)]; be = lambda q: q[q.ticker == "BE"]
    print("=== BE"); print(pd.DataFrame({"the book's rule": line(be(G)), "after a down day": line(be(G[red])), "after an up day": line(be(G[~red])), "runner-up, weak close": line(be(weak))}).T.to_string())
    print(pd.DataFrame({k: q.groupby(q.day.dt.year).usd.sum().round() for k, q in (("rule", be(G)), ("down day", be(G[red])), ("up day", be(G[~red])), ("weak close", be(weak)))}).T.to_string()); print("last trades of BE and PLTR"); z = G[G.ticker.isin(["BE", "PLTR"])].sort_values("day").tail(16); print(z.assign(before=np.where(z.prior < 0, "down day", "up day"))[["day", "ticker", "gap", "before", "usd"]].round(2).to_string(index=False))
    B = be(X); print("\n=== BE, nearby cutoffs (gap in ADR, prior day's move in ADR)"); print(pd.DataFrame({f"gap > {c}, prior < {m}": line(B[(B.gap < -c) & (B.prior < m)]) for c in (.4, .5, .6, .7) for m in (.2, 0, -.2, -.4)}).T.to_string())
    print("\n=== every ticker"); print(pd.DataFrame({t: dict(down_day=show(q.usd[q.prior < 0]), up_day=show(q.usd[q.prior >= 0]), weak_close=show(weak.usd[weak.ticker == t])) for t, q in G.groupby("ticker")}).T.to_string())
    rng = np.random.default_rng(2); print("\n=== the 11 other tickers together, down day minus up day"); O = G[G.ticker != "BE"]
    for lab, q in (("all", O), ("2020-24", O[O.day < "2025"]), ("2025", O[O.day.dt.year == 2025]), ("2026", O[O.day >= "2026"])):
        r = q.prior < 0; a = pd.DataFrame(dict(day=q.day, rs=q.usd * r, rn=r * 1, gs=q.usd * ~r, gn=~r * 1)).groupby("day").sum().values; z = [u[0] / u[1] - u[2] / u[3] for u in (a[rng.integers(0, len(a), len(a))].sum(0) for _ in range(4000))]
        print(f"{lab}: after a down day {show(q.usd[r])}, after an up day {show(q.usd[~r])}, difference {np.median(z):+.0f} ({np.percentile(z, 5):+.0f} to {np.percentile(z, 95):+.0f})")
    print("weak close with a gap over 0.25 on the other 11:", show(weak.usd[weak.ticker != "BE"]))


if __name__ == "__main__":
    main()
