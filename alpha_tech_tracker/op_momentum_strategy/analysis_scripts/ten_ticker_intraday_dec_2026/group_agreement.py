"""rule_groups.py's agreement trade, year by year: every rule that goes in at 10:00 and out at the close votes with its average of the years before, averaged within its group, the
groups added up (buys less shorts); trade the lean when it is among the strongest 10% of the years it was fitted on.  Refitted every January on the years before (from 2022, so two years or more).
Also with a cut per ticker (so calm tickers trade as often as wild ones), and next to always buying on the same days.  7 bps, $10k a trade.  Run from the repo root.  usage: group_agreement.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_groups import GROUPS, OF  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402


def study(t):
    fill_gaps(t); S = Search(t, 7); yr = np.asarray(S.days.year); j = np.array([i for i, k in enumerate(S.keys) if k[2] == "10:00" and k[3] == "close" and k[5] == "all" and k[4] != "both"]); on, x = S.on[:, j], S.x[:, j]; sg = np.array([1 if S.keys[i][4] == "long" else -1 for i in j]); grp = np.array([OF[S.keys[i][0]] for i in j])
    up = S.x[:, S.at[("long", 0, "10:00", "close", "long", "all")]] * 100 + 7; out = []
    for y in range(2022, 2027):
        old = yr < y
        if old.sum() < 200: continue
        N = on[old].sum(0); mean = (x[old].sum(0) + .07 * N) / (N + 60) * 100; score = np.zeros(len(yr))
        for g in GROUPS:
            m = grp == g
            if m.any(): score += (on[:, m] * (sg[m] * mean[m])).sum(1) / np.maximum(on[:, m].sum(1), 1)
        f = pd.DataFrame(dict(ticker=t, day=S.days, fit=y, score=score, up=up)); f["own"] = f.score.abs() >= np.quantile(np.abs(score[old]), .9); out.append(f[yr <= y])
    return pd.concat(out)


def main():
    pd.set_option("display.width", 200); rng = np.random.default_rng(5)
    with ProcessPoolExecutor(5) as p: V = pd.concat(list(p.map(study, TICKERS)))
    V["pnl"] = np.sign(V.score) * V.up - 7; V["y"] = V.day.dt.year; V["s"] = V.score.abs(); old = V[V.y < V.fit]; new = V[V.y == V.fit]
    for c in (.7, .9, .97):
        cut = old.groupby("fit").s.quantile(c); k = new[new.s >= new.fit.map(cut)]; b = old[old.s >= old.fit.map(cut)]; print(f"\n=== strongest {round((1 - c) * 100)}%, one cut for all tickers"); print(show(k, rng).assign(fitted=b.groupby("fit").pnl.mean()).round(1).to_string())
        if c == .9: K = k
    print("\n=== strongest 10% of each ticker"); print(show(new[new.own], rng).round(1).to_string())
    for nm, k in (("one cut", K), ("cut per ticker", new[new.own])):
        m = k.groupby(k.day.dt.to_period("M")).pnl.agg(["sum", "size"]); u = m.values[rng.integers(0, len(m), (4000, len(m)))].sum(1); d = k.groupby("day").pnl.sum().sort_values(ascending=False); t = k.groupby("ticker").pnl.agg(["sum", "size"]).sort_values("sum", ascending=False)
        print(f"\n{nm}, 2022-26: {len(k)} trades on {k.day.nunique()} days, ${k.pnl.mean():+.1f} a trade, range", np.percentile(u[:, 0] / u[:, 1], [5, 95]).round(1), "months up", (m["sum"] > 0).sum(), "of", len(m), f"| total {k.pnl.sum():+,.0f}, best five days {d.head(5).sum():+,.0f}", [str(i.date()) for i in d.index[:5]]); print("without the best five days:", round(k[~k.day.isin(d.index[:5])].pnl.mean(), 1), "| by ticker", {i: (int(r["sum"]), int(r["size"])) for i, r in t.iterrows()})


def show(k, rng): return k.groupby("y").apply(lambda g: pd.Series(dict(trades=len(g), days=g.day.nunique(), per=g.pnl.mean(), right=(g.pnl > 0).mean() * 100, total=g.pnl.sum(), buys=(g.score > 0).mean() * 100, always_buy=(g.up - 7).mean(), tickers_up=(g.groupby("ticker").pnl.sum() > 0).sum())))


if __name__ == "__main__":
    main()
