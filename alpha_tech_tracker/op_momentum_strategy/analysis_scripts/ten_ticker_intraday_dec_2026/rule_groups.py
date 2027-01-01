"""The rule pool in groups: by idea (ten groups, buy and short) and by likeness of the daily P&L.  Does a whole group keep working where a single rule doesn't, and does trading only
when the groups agree give more $ a trade?  A group's trade = the average of its rules
that go in at one entry time (each entry time is a trade of its own: averaging over entry times would water down a losing 09:35 trade with the later entries that only fire
because it is losing, which looks ahead).  The 20 best Nasdaq-100 members of 2024; chosen or fitted on 2020-24, checked on
2025 and 2026; 7 bps, $10k a trade; ranges = 5-95% of 2,000 resamples of the months.  Run from the repo root.  usage: rule_groups.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import TWIN, Search  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402

GROUPS = {"follow the gap": "gap_go gap_follow gap_trend", "gap + first bar": "gap_bar_up gap_bar_down", "fade the gap": "gap_fade gap_fade_confirm", "gap against yesterday": "red_gap_up green_gap_down", "follow the early move": "move", "fade the early move": "fade",
          "go with QQQ": "qqq qqq_agree", "stock and QQQ apart": "qqq_catchup qqq_leader_fade", "daily trend": "trend_agree trend_pullback", "follow yesterday": "prior_dir prior_dir_confirm prior_big_follow prior_strong_buy prior_strong_above prior_weak_short prior_weak_below",
          "fade yesterday": "prior_dir_fade prior_fade_confirm prior_big_fade prior_weak_buy prior_weak_above prior_strong_short prior_strong_below", "every day": "long short"}
OF = {s: g for g, v in GROUPS.items() for s in v.split()}
PERIODS = {"2020-24": (2020, 2024), "2025": (2025, 2025), "2026": (2026, 2026)}


def study(t):
    fill_gaps(t); S = Search(t, 7); yr = np.asarray(S.days.year); side = np.array([k[4] for k in S.keys]); grp = np.array([OF[k[0]] for k in S.keys]); stage = np.array([k[5] for k in S.keys]); entry = np.array([k[2] for k in S.keys]); n = S.on.sum(0); one = np.flatnonzero((side != "both") & (n >= 30))
    z = S.z[:, one[np.argsort(-n[one])]]; near = z.T @ z >= TWIN; free, heads = np.ones(len(one), bool), 0
    for h in range(len(one)):
        if free[h]: heads += 1; free &= ~near[h]
    ev = np.sort(np.linalg.eigvalsh(z @ z.T))[::-1]; rows = []
    for g in GROUPS:
        for sd in ("long", "short"):
            for st in ("all", "up", "down"):
              for en in ("09:35", "09:45", "10:00", "10:30"):
                i = one[(grp[one] == g) & (side[one] == sd) & (stage[one] == st) & (entry[one] == en)]
                if not len(i): continue
                k = S.on[:, i].sum(1); d = k > 0; rows.append(pd.DataFrame(dict(ticker=t, group=g, side="buy" if sd == "long" else "short", stage=st, entry=en, day=S.days[d], pnl=S.x[d][:, i].sum(1) / k[d] * 100, rules=len(i))))
    # agreement at 10:00: every group's past average for the rules that fire, buys less shorts, rules in at 10:00 and out at the close
    j = one[np.array([S.keys[i][2] == "10:00" and S.keys[i][3] == "close" and S.keys[i][5] == "all" for i in one])]; old = yr <= 2024; N = S.on[old][:, j].sum(0); mean = (S.x[old][:, j].sum(0) + .07 * N) / (N + 60) * 100; sg = np.where(side[j] == "long", 1, -1); base = S.at[("long", 0, "10:00", "close", "long", "all")]; up = S.x[:, base] * 100 + 7; score, votes = np.zeros(len(S.days)), np.zeros(len(S.days))
    for g in GROUPS:
        m = grp[j] == g
        if not m.any(): continue
        a = S.on[:, j[m]] * (sg[m] * mean[m]); c = a.sum(1) / np.maximum(S.on[:, j[m]].sum(1), 1); score += c; votes += np.sign(c)
    V = pd.DataFrame(dict(ticker=t, day=S.days, score=score, votes=votes, up=up)); return rows, V, dict(ticker=t, rules=len(S.keys), one_sided=len(one), different=heads, main=int(np.searchsorted(np.cumsum(ev) / ev.sum(), .8)) + 1), pd.Series(np.abs(up)).mean()


def cells(g, rng):
    r = {}
    for p, (a, b) in PERIODS.items():
        k = g[(g.day.dt.year >= a) & (g.day.dt.year <= b)]
        if not len(k): r[f"$ {p}"] = np.nan; continue
        m = k.groupby(k.day.dt.to_period("M")).pnl.agg(["sum", "size"]).values; u = m[rng.integers(0, len(m), (2000, len(m)))].sum(1); u = u[:, 0] / u[:, 1]; r.update({f"n {p}": len(k), f"$ {p}": k.pnl.mean(), f"range {p}": f"{np.percentile(u, 5):+.0f} to {np.percentile(u, 95):+.0f}"})
    return r


def main():
    pd.set_option("display.width", 220, "display.max_rows", 300, "display.max_columns", 40); rng = np.random.default_rng(3)
    with ProcessPoolExecutor(5) as p: R = list(p.map(study, TICKERS))
    X = pd.concat([f for q in R for f in q[0]], ignore_index=True); X["y"] = X.day.dt.year; X["p"] = np.where(X.y <= 2024, "2020-24", X.y.astype(str)); C = pd.DataFrame([q[2] for q in R]); C["avg_move"] = [q[3] for q in R]; print("=== how many different rules: one-sided rules with 30+ trades, how many of them are not twins (0.7+), how many main patterns give 80% of the variation"); print(C.round(0).to_string(index=False)); print(C.drop(columns="ticker").mean().round(0).to_dict())
    A = X[X.stage == "all"]; print("\n=== the groups over 20 tickers: $ a trade"); T = pd.DataFrame([dict(group=g, side=s, **cells(k, rng), years_up=(k.groupby("y").pnl.sum() > 0).sum()) for (g, s), k in A.groupby(["group", "side"], sort=False)]); E = A.groupby(["group", "side", "entry", "p"]).pnl.mean().unstack(); print(T.sort_values("$ 2020-24", ascending=False).round(1).to_string(index=False))
    print("\n=== by entry time, the best twelve of 2020-24"); print(E.sort_values("2020-24", ascending=False).head(12).round(1).to_string()); print("rank correlation", E.rank().corr().round(2).iloc[0].to_dict()); B = X.groupby(["group", "side", "stage"], sort=False); T2 = pd.DataFrame([dict(group=g, side=s, stage=st, **cells(k, rng), years_up=(k.groupby("y").pnl.sum() > 0).sum()) for (g, s, st), k in B]); print("\n=== with the MA20 / MA50 stage, the best ten of 2020-24"); print(T2.sort_values("$ 2020-24", ascending=False).head(10).round(1).to_string(index=False)); w = T2.dropna(); print("rank correlation of 2020-24 with 2025", round(w["$ 2020-24"].rank().corr(w["$ 2025"].rank()), 2), "2026", round(w["$ 2020-24"].rank().corr(w["$ 2026"].rank()), 2))
    print("\n=== each ticker's best groups on 2020-24 (group x side x stage x entry, 60+ trades), then")
    old = X[X.y <= 2024].groupby(["ticker", "group", "side", "stage", "entry"]).pnl.agg(["mean", "std", "size"]).query("size >= 60"); old["t"] = old["mean"] / old["std"] * np.sqrt(old["size"]); K = X.set_index(["ticker", "group", "side", "stage", "entry"])
    for nm, by in (("t-stat", "t"), ("$ a trade", "mean")):
        for top in (1, 3): s = old.sort_values(by, ascending=False).groupby("ticker").head(top).index; k = K[K.index.isin(s)].reset_index(); print(f"best {top} by {nm}:", {a: (round(b, 1) if not isinstance(b, str) else b) for a, b in cells(k, rng).items()})
    s = old.sort_values("t", ascending=False).groupby("ticker").head(1).index; k = K[K.index.isin(s)].reset_index(); k["p"] = np.where(k.y <= 2024, "before", k.y.astype(str)); print(k.groupby(["ticker", "group", "side", "stage", "entry", "p"]).pnl.agg(["mean", "size"]).unstack().round(0).to_string())
    V = pd.concat([q[1] for q in R]); V["pnl"] = np.sign(V.score) * V.up - 7; V = V[V.score != 0]; V["strength"] = V.score.abs(); print("\n=== trade at 10:00 the way the groups lean (their 2020-24 averages), out at the close"); q = V[V.day < "2025"]
    for nm, c in (("every day", 0), ("strongest 30%", .7), ("strongest 10%", .9), ("strongest 3%", .97)): print(f"{nm:14s}", {a: (round(b, 1) if not isinstance(b, str) else b) for a, b in cells(V[V.strength >= q.strength.quantile(c)], rng).items()})
    for v in (5, 7, 8): print(f"{v}+ groups net agree", {a: (round(b, 1) if not isinstance(b, str) else b) for a, b in cells(V[V.votes.abs() >= v], rng).items()})


if __name__ == "__main__":
    main()
