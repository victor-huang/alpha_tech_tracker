"""A new rule for one ticker from a recent stretch of days: its intraday profile, the best different rules of rule_pool.py on that stretch (12+ trades), what they made on the days before it
(not used to choose), the coin-flip check, the rules that made money in every quarter of the stretch, and setup_families.py's eleven setups.  $10k a trade in %, the study's cost for the ticker.
Run from the repo root.  With END the days after it are a second test ("later").  usage: new_rule.py [TICKER] [START] [END] [--bps N]"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
BPS = float(sys.argv.pop(sys.argv.index("--bps") + 1)) if "--bps" in sys.argv else None; sys.argv = [a for a in sys.argv if a != "--bps"]  # round-trip cost instead of the study's
TICKER, START, END = (sys.argv[1:] + ["CRWV", "2026-07-01", "2026-12-31"][len(sys.argv) - 1:])[:3]
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import setup_families as sf  # noqa: E402
from rule_hindsight import Search  # noqa: E402
import rule_pool  # noqa: E402
from rule_pool import BOOK  # noqa: E402

FEWEST, DRAWS = 12, 1000


def line(z):
    if len(z) < 2: return dict(n=len(z), gain=z.sum())
    return dict(n=len(z), gain=z.sum(), per=z.mean(), err=z.std(ddof=1) / np.sqrt(len(z)), right=(z > 0).mean() * 100, no_best3=np.sort(z)[:-3].sum())


def main():
    pd.set_option("display.width", 330, "display.max_columns", 40, "display.max_colwidth", 60); rule_pool.END = date(2026, 12, 30); S = Search(TICKER, BPS); new = np.asarray((S.days >= START) & (S.days <= END)); late = np.asarray(S.days > END); q = pd.PeriodIndex(S.days, freq="Q"); g = sys.modules["ticker_switch_lab"].load(TICKER, full_only=False)
    C = np.array([np.r_[g[d].Open.iloc[0], g[d].Close.values[[0, 5, 11, 29, 53, 77]]] for d in S.days]); seg = (C[:, 1:] / C[:, :-1] - 1) * 100; o = (C[:, -1] / C[:, 0] - 1) * 100; prior = pd.Series({d: x.Close.iloc[-1] for d, x in g.items()}).sort_index().shift(1).reindex(S.days).values; night = (C[:, 0] / prior - 1) * 100
    P = pd.DataFrame(seg, columns=["09:30-35", "-10:00", "-10:30", "-12:00", "-14:00", "-16:00"]); P["open-close"], P["night"], P["size"], P["up"] = o, night, np.abs(o), (o > 0) * 100.; P["per"] = np.where(new, "stretch", np.where(late, "later", "before")); print("=== average % by part of the day"); print(P.groupby("per").mean().round(2).to_string()); print("sums by month, open to close:", {str(k): round(v, 1) for k, v in pd.Series(o).groupby(pd.PeriodIndex(S.days, freq="M")).sum().items()}); print("last price", round(C[-1, -1], 2))
    base = S.at[("long", 0, "09:35", "close", "long", "all")]; cost = o * 0 + 0; first5 = (C[:, -1] / C[:, 1] - 1) * 100; cost = float(np.nanmedian(first5 - S.x[:, base])); print("cost %", round(cost, 3))
    n, v, t = S.stats(new.astype(np.float32)); ok = n >= FEWEST; five = S.shortlist(n, v, t, FEWEST, ok, 8); old = np.asarray(S.days < START); y26 = old & np.asarray(S.days >= "2025")
    book = [S.at[b[1:]] for b in BOOK.values() if b[0] == TICKER]
    def row(i): on = S.on[:, i] > 0; x = S.x[:, i]; return dict(rule="/".join(map(str, S.keys[i])), t=t[i], **{f"new_{k}": u for k, u in line(x[on & new]).items()}, **{f"old_{k}": u for k, u in line(x[on & old]).items()}, **{f"since25_{k}": u for k, u in list(line(x[on & y26]).items())[:3]}, **{f"later_{k}": u for k, u in list(line(x[on & late]).items())[:3]}, caught=x[on & new].sum() / np.abs(o[new]).sum() * 100, quarters=" ".join(f"{x[on & (q == k)].sum():+.0f}" for k in sorted(set(q))[-8:]))
    print("\n=== the best different rules of the new stretch; old = the days before it; quarters", [str(k) for k in sorted(set(q))[-8:]]); print(pd.DataFrame([row(i) for i in five]).round(2).to_string(index=False)); print("book's rule now:"); print(pd.DataFrame([row(i) for i in book]).round(2).to_string(index=False))
    # luck
    on, gr = S.on[new][:, ok], (S.x[new] + cost * S.on[new])[:, ok]; N = on.sum(0); rng = np.random.default_rng(12); e = rng.choice([-1., 1.], (DRAWS, new.sum())).astype(np.float32); T = e @ gr - cost * N; Q = (gr ** 2).sum(0) - 2 * cost * (e @ gr) + cost ** 2 * N; tt = T / np.sqrt(np.maximum(N * Q - T ** 2, 1e-9) / (N - 1)); best = tt.max(1); print(f"\ncoin flips over {ok.sum()} rules: best t {np.median(best):.1f} (5-95% {np.percentile(best, 5):.1f} to {np.percentile(best, 95):.1f}); real {t[ok].max():.1f}, reached by luck in {(best >= t[ok].max()).mean():.0%}; rules with t above 2: real {(t[ok] > 2).sum()}, luck {np.median((tt > 2).sum(1)):.0f}")
    n0, v0, t0 = S.stats(old.astype(np.float32)); m = ok & (n0 >= FEWEST); r = lambda z: pd.Series(z).rank(); print("rank correlation new / old:", round(r(t[m]).corr(r(t0[m])), 2)); k = m & (t >= np.quantile(t[ok], .95)); print(f"top 5% of the new stretch ({k.sum()} rules): {v[k].sum() / n[k].sum():+.2f}% a trade, on the days before {v0[k].sum() / n0[k].sum():+.2f}%; all rules {v[m].sum() / n[m].sum():+.2f}% and {v0[m].sum() / n0[m].sum():+.2f}%")
    if late.any(): n1, v1, _ = S.stats(late.astype(np.float32)); print(f"after the stretch: top 5% {v1[k].sum() / n1[k].sum():+.2f}% a trade, all rules {v1[ok].sum() / n1[ok].sum():+.2f}%")
    both = np.where(m & (v > 0) & (v0 > 0), np.minimum(t, t0), -9); keep = S.shortlist(n, np.ones(len(n)), both, FEWEST, both > 0, 6); print("\n=== good in both stretches (the weaker t of the two; seen everything, so hindsight)"); print(pd.DataFrame([row(i) for i in keep]).round(2).to_string(index=False))
    F = sf.study(TICKER); F = F[F.set == 1]; F["x"] = (F.pnl + sf.COST) / 100 - cost; F["new"] = (F.day >= START) & (F.day <= END); F["late"] = F.day > END; print("\n=== eleven classic setups, % a trade"); print(F.assign(way=np.where(F.side > 0, "buy", "short"), p=np.where(F.new, "new", np.where(F.late, "later", "old"))).groupby(["setup", "way", "p"]).x.agg(["size", "mean", "sum"]).unstack().round(2).to_string())


if __name__ == "__main__":
    main()
