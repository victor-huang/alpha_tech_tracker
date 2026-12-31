"""Does following a gap at 10:00 (still going its way, 0.3 ADR stop, else the close) work better on bigger gaps?  The book's cutoff is 0.16 ADR; here its trades are split into gaps of
0.16-0.25, 0.25-0.5 and over 0.5 ADR, for the high-growth names and the 20 best Nasdaq-100 members of 2024.  % of $10k a trade, the study's cost.  Run from the repo root.  usage: gap_follow_size.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rules_to_2024 import TICKERS  # noqa: E402

GROWTH = "CRWV SNDK QBTS RGTI ASTS BE ALAB DELL CRWD MRNA".split()


def study(t):
    S = Search(t); i = {g: S.at[("gap_follow", g, "10:00", "stop", "both", "all")] for g in (.16, .25, .5)}; m = S.on[:, i[.16]] > 0; big, mid = S.on[:, i[.5]] > 0, S.on[:, i[.25]] > 0; side = S.on[:, S.at[("gap_follow", .16, "10:00", "stop", "long", "all")]] > 0
    return pd.DataFrame(dict(ticker=t, day=S.days[m], x=S.x[m, i[.16]], gap=np.where(big, "over 0.5", np.where(mid, "0.25-0.5", "0.16-0.25"))[m], way=np.where(side, "buy", "short")[m]))


def main():
    pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 200)
    with ProcessPoolExecutor(5) as p: X = pd.concat(p.map(study, list(dict.fromkeys(GROWTH + TICKERS))))
    X["y"] = X.day.dt.year; f = lambda g: pd.Series(dict(n=len(g), gain=g.x.sum(), per=g.x.mean(), err=g.x.std() / np.sqrt(max(len(g), 1)), right=(g.x > 0).mean() * 100, no_best3=np.sort(g.x)[:-3].sum()))
    for nm, l in (("CRWV", ["CRWV"]), ("9 other growth names", GROWTH[1:]), ("20 of the Nasdaq-100", TICKERS)): q = X[X.ticker.isin(l)]; print(f"\n=== {nm}"); print(q.groupby("gap").apply(f).round(2).to_string()); print(q.groupby(["gap", "y"]).x.mean().unstack().round(2).to_string()); print(q.groupby(["gap", "way"]).x.mean().unstack().round(2).to_string())
    print("\n=== the rule at 0.16 ADR, all gaps, by ticker"); print(X.groupby("ticker").apply(f).sort_values("gain", ascending=False).round(2).to_string()); print("CRWV by year"); print(X[X.ticker == "CRWV"].groupby("y").apply(f).round(2).to_string())
    print("\n=== % a trade by ticker"); T = X.groupby(["ticker", "gap"]).x.agg(["mean", "size"]).unstack().round(2); print(T.reindex(list(dict.fromkeys(GROWTH + TICKERS))).to_string()); d = T["mean"]; e = d.drop("CRWV"); print("over 0.5 better than 0.16-0.5 on", int((X[X.gap == "over 0.5"].groupby("ticker").x.mean() > X[X.gap != "over 0.5"].groupby("ticker").x.mean()).drop("CRWV").sum()), "of", len(e), "other tickers")
    print("\nCRWV trades over 0.5 ADR"); c = X[(X.ticker == "CRWV") & (X.gap == "over 0.5")]; print(" ".join(f"{str(d.date())[2:]}:{x:+.1f}" for d, x in zip(c.day, c.x)))


if __name__ == "__main__":
    main()
