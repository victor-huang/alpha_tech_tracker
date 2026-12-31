"""Are the 13 rules of the high-growth book fading?  Every signal of every rule at $10k with the study's cost: the last stretch (from --start) against 2025 to then and all of its history, where
the stretch stands among all earlier runs of as many trades of the same rule, quarters, days right, average win and loss, the ticker's daily move; then all rules together and the book as traded
(3 slots, the mock's additions) by month and by 63-session window.  Ranges = 5-95% of 4,000 resamples of the days.  Run from the repo root.
--md prints only the tables of research/findings/high-grow-engine-rules-eval-log.md (baseline before FROZEN, new trades since; a few seconds).
usage: recent_review.py [--start 2026-10-01] [--end 2026-12-30] [--md]"""
import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402


def rules(ticker, end):
    import rule_pool as rp
    from rule_hindsight import Search
    rp.END = end; S = Search(ticker); out = []
    for n, b in rp.BOOK.items():
        if b[0] == ticker: i = S.at[b[1:]]; m = S.on[:, i] > 0; out.append(pd.DataFrame(dict(rule=n, day=S.days[m], x=S.x[m, i] * 100)))
    k = S.at[("long", 0, "09:35", "close", "long", "all")]; return pd.concat(out), pd.DataFrame(dict(ticker=ticker, day=S.days, o=S.x[:, k]))


FROZEN = pd.Timestamp("2026-12-28")  # first session of the 13-rule book on the mock engine


def md(X):
    """The eval log's tables: the baseline by period, and every rule since FROZEN against its own record."""
    usd = lambda v: f"{'−' if round(v) < 0 else '+'}${abs(v):,.0f}"; old = X[X.day < FROZEN]; p = np.where(old.day < "2025", "2020–24", np.where(old.day < "2026", "2025", "Q" + old.day.dt.quarter.astype(str) + " 2026")); P = ["2020–24", "2025", "Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026"]; order = [*dict.fromkeys(X.rule)]; cell = lambda g: f"{usd(g.x.mean())} ({len(g)})" if len(g) else "–"
    print("| Rule | " + " | ".join(P) + " |\n|" + " --- |" * 7)
    for n in order + ["All"]: k = (old.rule == n) | (n == "All"); print(f"| {n} | " + " | ".join(cell(old[k & (p == q)]) for q in P) + " |")
    print("\n| Rule | Trades | A trade | Error | Days right | Average win | Average loss |\n|" + " --- |" * 7)
    for n in order + ["All"]: x = old[((old.rule == n) | (n == "All")) & (old.day >= "2025")].x; print(f"| {n} | {len(x)} | {usd(x.mean())} | ±${x.std(ddof=1) / len(x) ** .5:.0f} | {(x > 0).mean():.0%} | {usd(x[x > 0].mean())} | {usd(x[x <= 0].mean())} |")
    print(f"\nsince {FROZEN.date()}, to {X.day.max().date()}\n| Rule | Trades | Total | A trade | Baseline | Earlier runs no better |\n|" + " --- |" * 6)
    for n in order + ["All"]:
        k = (X.rule == n) | (n == "All"); x, e = X[k & (X.day >= FROZEN)].x.values, X[k & (X.day < FROZEN)].x.values; b = X[k & (X.day < FROZEN) & (X.day >= "2025")].x.mean(); c = len(x)
        print(f"| {n} | {c} | " + (f"{usd(x.sum())} | {usd(x.mean())} | {usd(b)} | {np.mean([e[i:i + c].mean() <= x.mean() for i in range(len(e) - c + 1)]):.0%} |" if c else f"– | – | {usd(b)} | – |"))


def ci(z, rng): u = z[rng.integers(0, len(z), (4000, len(z)))].mean(1); return f"{np.percentile(u, 5):+.0f} to {np.percentile(u, 95):+.0f}"


def book(end):
    from doubling_method import PLANS, build
    m, D, days = build(end); plan = PLANS["just opened, until 10:00 (the mock)"]; rows = []
    for d in D: rows.append((sum(t.pct for t in d.book) * 100, sum(m.added(t, k) * u / 1e4 for t, k, u in plan(m, d) if u), len(d.book)))
    return pd.DataFrame(rows, days, ["flat", "added", "trades"])


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--start", type=pd.Timestamp, default=pd.Timestamp("2026-10-01")); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 30)); ap.add_argument("--md", action="store_true"); a = ap.parse_args(); sys.argv = sys.argv[:1]
    pd.set_option("display.width", 230, "display.max_columns", 40); rng = np.random.default_rng(4); names = "QBTS RGTI ASTS BE ALAB DELL PLTR SNDK CRWV APP MRNA".split()
    with ProcessPoolExecutor(5) as p: B = None if a.md else p.submit(book, a.end); R = list(p.map(partial(rules, end=a.end), names)); B = B and B.result()
    X = pd.concat([r[0] for r in R]).sort_values("day"); M = pd.concat([r[1] for r in R])
    if a.md: return md(X)
    print("last session", X.day.max().date(), M.day.max().date()); rows = []
    for n, g in X.groupby("rule", sort=False):
        z, new = g.x.values, (g.day >= a.start).values; l, e, c = z[new], z[~new], z[(~new) & (g.day >= "2025").values]; k = len(l); r = dict(rule=n, n_all=len(e), all=e.mean(), n_25=len(c), since25=c.mean(), n_new=k)
        if k: w = np.array([e[i:i + k].mean() for i in range(len(e) - k + 1)]); r.update(new=l.mean(), total=l.sum(), right_25=(c > 0).mean() * 100, right_new=(l > 0).mean() * 100, win_25=c[c > 0].mean(), win_new=l[l > 0].mean() if (l > 0).any() else 0, loss_25=c[c <= 0].mean(), loss_new=l[l <= 0].mean() if (l <= 0).any() else 0, worse_runs=(w <= l.mean()).mean() * 100 if len(w) else np.nan, gap_in_errors=(l.mean() - c.mean()) / np.sqrt(l.var(ddof=1) / k + c.var(ddof=1) / len(c)) if k > 2 else np.nan)
        rows.append(r)
    print("\n=== each rule, $ a trade: all before, 2025 to the start, the new stretch; worse_runs = % of its earlier runs of as many trades that were no better"); print(pd.DataFrame(rows).round(1).to_string(index=False))
    q = pd.PeriodIndex(X.day, freq="Q"); mo = pd.PeriodIndex(X.day, freq="M"); s = X.day >= "2025"; print("\n=== total $ by quarter"); print(X[s].groupby(["rule", q[s]], sort=False).x.sum().unstack().round(0).to_string()); print("trades"); print(X[s].groupby(["rule", q[s]], sort=False).x.size().unstack().fillna(0).astype(int).to_string()); s = X.day >= a.start; print("by month"); print(X[s].groupby(["rule", mo[s]], sort=False).x.agg(["size", "sum"]).unstack().round(0).to_string())
    print("\n=== all rules together, every signal"); print(pd.DataFrame({str(k): dict(n=len(g), per=g.x.mean(), range=ci(g.x.values, rng), right=(g.x > 0).mean() * 100, win=g.x[g.x > 0].mean(), loss=g.x[g.x <= 0].mean(), rules_up=(g.groupby("rule").x.sum() > 0).sum(), rules=g.rule.nunique()) for k, g in X[X.day >= "2024"].groupby(pd.PeriodIndex(X[X.day >= "2024"].day, freq="Q"))}).T.to_string())
    M["q"] = pd.PeriodIndex(M.day, freq="Q"); print("\naverage size of the 09:35 to close move, %"); print(M[M.day >= "2025"].groupby(["ticker", "q"]).o.apply(lambda v: v.abs().mean()).unstack().round(1).to_string())
    B["all"] = B.flat + B.added; f = B[B.index >= "2025"]; print("\n=== the book as traded, by month"); print(f.groupby(f.index.to_period("M"))[["flat", "added", "all", "trades"]].sum().round(0).T.to_string())
    n = int((B.index >= a.start).sum()); last = B[B.index >= a.start]; print(f"\nlast {n} sessions: flat {last.flat.sum():+,.0f}, with additions {last['all'].sum():+,.0f}, trades {last.trades.sum()}, $ a trade flat {last.flat.sum() / last.trades.sum():+.0f}, worst fall {(last['all'].cumsum().cummax().clip(lower=0) - last['all'].cumsum()).max():,.0f}")
    for lab, since in (("since 2025", "2025"), ("since 2024", "2024")):
        for c in ("flat", "all"): w = B[(B.index >= since) & (B.index < a.start)][c].rolling(n).sum().dropna(); print(f"{lab} {c}: earlier {n}-session windows median {w.median():+,.0f}, 5-95% {w.quantile(.05):+,.0f} to {w.quantile(.95):+,.0f}, share no better than now {(w <= last[c].sum()).mean():.0%}")
    y = B[(B.index >= "2026") & (B.index < a.start)]; print("Jan-Sep 2026: flat", round(y.flat.sum()), "all", round(y["all"].sum()), "trades", y.trades.sum(), "$ a trade", round(y.flat.sum() / y.trades.sum(), 1))


if __name__ == "__main__":
    main()
