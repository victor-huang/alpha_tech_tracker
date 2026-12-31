"""Three checks on the 20 best Nasdaq-100 members of 2024.  1: APP's red-day bounce (app_red_day_bounce.py) unchanged on the others, by year, stage and QQQ.  2: does each ticker have its own
rules, and does its stage matter: every January 2022-26 the best five different rules on the years before (or the last year), without the stage, or chosen apart for days in an uptrend,
a downtrend and neither (known before the open: close and MA20 against MA50, MA50's slope), and traded the next year in that stage.  Also one shared set for all tickers.  3: what tells a rule's next year:
its past on the ticker, on the ticker in that stage, or on the other tickers.  7 bps, $10k a trade; ranges = 5-95% of 2,000 resamples of the months.  Run from the repo root.
usage: own_rule_and_stage.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402

RED, STAGES, YEARS = ("prior_fade_confirm", 0, "09:45", "close", "long", "all"), {1: "uptrend", -1: "downtrend", 0: "neither"}, range(2020, 2027)


def study(t):
    fill_gaps(t); S = Search(t, 7); yr, mon = np.asarray(S.days.year), pd.PeriodIndex(S.days, freq="M"); st = np.zeros(len(yr), int)
    for w, u in ((1, "up"), (-1, "down")):
        for sd in ("long", "short"):
            k = (sd, 0, "09:35", "close", sd, u)
            if k in S.at: st[S.on[:, S.at[k]] > 0] = w
    i = S.at[RED]; m = S.on[:, i] > 0; q = np.zeros(len(yr), bool)
    if ("qqq", 0, "09:45", "close", "long", "all") in S.at: q = S.on[:, S.at[("qqq", 0, "09:45", "close", "long", "all")]] > 0
    red = pd.DataFrame(dict(ticker=t, day=S.days[m], pnl=S.x[m, i] * 100, stage=st[m], qqq=q[m])); picks = []; whole = np.array([k[5] == "all" for k in S.keys]); every = np.ones(len(S.keys), bool)

    def trade(name, y, ids, days):
        for j in ids:
            w = days & (S.on[:, j] > 0)
            if w.any(): picks.append(pd.DataFrame(dict(how=name, ticker=t, fit=y, day=S.days[w], stage=st[w], pnl=S.x[w, j] * 100)))
    for y in range(2022, 2027):
        for lab, old in (("all years before", yr < y), ("last year only", yr == y - 1)):
            if old.sum() < 120: continue
            few = 40 if lab[0] == "a" else 15; a = S.stats(old.astype(np.float32)); trade(f"own rules, {lab}", y, S.shortlist(*a, few, whole, 5), yr == y); trade(f"own rules incl. stage rules, {lab}", y, S.shortlist(*a, few, every, 5), yr == y)
            for s in STAGES: trade(f"own rules per stage, {lab}", y, S.shortlist(*S.stats((old & (st == s)).astype(np.float32)), max(few // 2, 10), whole, 5), (yr == y) & (st == s))
    W = np.array([(yr == y) & (st == s) for y in YEARS for s in STAGES], np.float32); shape = (len(YEARS), 3, -1); j = np.flatnonzero(whole)
    return red, pd.concat(picks), [S.keys[c] for c in j], (W @ S.on[:, j]).reshape(shape), (W @ S.x[:, j]).reshape(shape) * 100, (W @ S.x[:, j] ** 2).reshape(shape) * 1e4, {y: {s: int(((yr == y) & (st == s)).sum()) for s in STAGES} for y in YEARS}, mon.nunique()


def ci(k, rng): m = k.groupby(k.day.dt.to_period("M")).pnl.agg(["sum", "size"]).values; u = m[rng.integers(0, len(m), (2000, len(m)))].sum(1); u = u[:, 0] / u[:, 1]; return f"{np.percentile(u, 5):+.0f} to {np.percentile(u, 95):+.0f}"


def main():
    pd.set_option("display.width", 220, "display.max_columns", 40, "display.max_rows", 200); rng = np.random.default_rng(7)
    with ProcessPoolExecutor(5) as p: R = list(p.map(study, TICKERS))
    red = pd.concat([q[0] for q in R]); red["y"] = red.day.dt.year; red["stage"] = red.stage.map(STAGES); o = red[red.ticker != "APP"]
    print("=== 1. APP's red-day bounce on the other 19: $ a trade", round(o.pnl.mean(), 1), "range", ci(o, rng), "trades", len(o)); print(o.groupby("y").pnl.agg(["size", "mean"]).round(1).T.to_string()); T = o.groupby("ticker").agg(trades=("pnl", "size"), per=("pnl", "mean"), total=("pnl", "sum")); T["years_up"] = o.groupby(["ticker", "y"]).pnl.sum().gt(0).groupby("ticker").sum(); T["years"] = o.groupby("ticker").y.nunique(); print(T.sort_values("per", ascending=False).round(1).to_string()); print("tickers up", (T.total > 0).sum())
    print("\nby stage and year"); print(o.groupby(["stage", "y"]).pnl.mean().unstack().assign(all=o.groupby("stage").pnl.mean(), n=o.groupby("stage").size()).round(1).to_string()); print("by QQQ at 09:45 and year"); print(o.groupby(["qqq", "y"]).pnl.mean().unstack().assign(all=o.groupby("qqq").pnl.mean(), n=o.groupby("qqq").size()).round(1).to_string()); print("QQQ up, range", ci(o[o.qqq], rng), "| APP by stage", red[red.ticker == "APP"].groupby("stage").pnl.agg(["size", "mean"]).round(0).to_dict())
    P = pd.concat([q[1] for q in R]); P["stage"] = P.stage.map(STAGES)
    # one shared set: the five best keys (one a signal) on the average t over the tickers' pooled trades
    pool = {}
    for r in R:
        for c, k in enumerate(r[2]): pool.setdefault(k, []).append((r, c))
    pool = {k: v for k, v in pool.items() if len(v) >= 15}; keys = list(pool); G = np.array([[sum(r[f][..., c] for r, c in pool[k]) for f in (3, 4, 5)] for k in keys])  # key, (n, sum, squares), year, stage
    rows = []
    for name, g in P.groupby("how"): rows.append(dict(how=name, **{str(y): k.pnl.mean() for y, k in g.groupby("fit")}, all=g.pnl.mean(), range=ci(g, rng), trades=len(g), tickers_up=(g.groupby("ticker").pnl.sum() > 0).sum()))
    for per in (False, True):
        r, tot = dict(how="one shared set" + (" per stage" if per else "") + ", all years before"), np.zeros(2)
        for y in range(2022, 2027):
            a = y - 2020; z = np.zeros(2)
            for s in (range(3) if per else [slice(None)]):
                n, v, q = (G[:, f, :a][:, :, s].reshape(len(keys), -1).sum(1) for f in range(3)); t = np.where(n >= 300, v / np.sqrt(np.maximum(q - v ** 2 / np.maximum(n, 1), 1e-9)), -9); used, five = set(), []
                for i in np.argsort(-t):
                    if keys[i][0] not in used: used.add(keys[i][0]); five.append(i)
                    if len(five) == 5: break
                z += [G[five, 1, a][:, s].sum(), G[five, 0, a][:, s].sum()]
            r[str(y)] = z[0] / z[1]; tot += z
        rows.append(dict(r, all=tot[0] / tot[1], trades=int(tot[1])))
    print("\n=== 2. rules picked on the past, traded the next year: $ a trade"); print(pd.DataFrame(rows).round(1).to_string(index=False)); g = P[P.how == "own rules per stage, all years before"]; print("own rules per stage, by stage"); print(g.groupby(["stage", "fit"]).pnl.mean().unstack().assign(all=g.groupby("stage").pnl.mean(), n=g.groupby("stage").size()).round(1).to_string())
    # 3: next year's average of a rule in a stage against the past averages
    out = []
    for r in R:
        cols = {k: c for c, k in enumerate(r[2])}; ks = [i for i, k in enumerate(keys) if k in cols]; c = [cols[keys[i]] for i in ks]; n, v = r[3][..., c], r[4][..., c]; gn, gv = G[ks, 0].transpose(1, 2, 0) - n, G[ks, 1].transpose(1, 2, 0) - v
        for y in range(2022, 2027):
            a = y - 2020
            for s in range(3):
                N, M_, A, B = n[a, s], n[:a, s].sum(0), n[:a].sum((0, 1)), gn[:a, s].sum(0); ok = (N >= 8) & (M_ >= 20) & (B >= 100)
                if ok.sum() < 200: continue
                rk = lambda z: pd.Series(z[ok]).rank().values; nx = rk(v[a, s] / np.maximum(N, 1)); f = {"this ticker, all stages": rk(v[:a].sum((0, 1)) / np.maximum(A, 1)), "this ticker, this stage": rk(v[:a, s].sum(0) / np.maximum(M_, 1)), "other tickers, all stages": rk(gv[:a].sum((0, 1)) / np.maximum(gn[:a].sum((0, 1)), 1)), "other tickers, this stage": rk(gv[:a, s].sum(0) / np.maximum(B, 1)), "other tickers, this stage, the same year": rk(gv[a, s] / np.maximum(gn[a, s], 1))}
                out.append(dict(ticker=r[0].ticker.iloc[0] if len(r[0]) else "", year=y, stage=list(STAGES.values())[s], **{k: np.corrcoef(nx, z)[0, 1] for k, z in f.items()}))
    C = pd.DataFrame(out); cols = list(C.columns[3:]); print("\n=== 3. rank correlation of a rule's average next year in a stage with its past on ... (0 = tells nothing)"); print(C.groupby("year")[cols].mean().T.assign(all=C[cols].mean(), cells_above_0=(C[cols] > 0).mean()).round(2).to_string()); print(C.groupby("stage")[cols].mean().round(2).T.to_string())


if __name__ == "__main__":
    main()
