"""How much hindsight is in the high-growth book's rules?  The search is repeated with only the first 1, 3 or 6 months of 2026 over rule_pool.py's rules.
Shortlist = the best 15 different rules by t-stat (correlation of daily P&L under 0.7), 3+ / 6+ / 10+ trades; "pick" = the best 3 of them.
"recent" ranks on the window only; "+ history" also wants the rule profitable before the window, in total and in 60% of the years (when it has 20+ trades there).
A rule is found when it, or a near twin (0.7+), is on the shortlist.  Chance = share of 400 resamples of the window's days in which that happens.
The same with 2020-25 alone, so that 2026 is a real test.  luck_both = how often random signs give some rule of the pool that is as good as this one before
2026 and in 2026.  Then: what the picks made afterwards, next to the book's rules; the same search at every month end since 2023; a stability score per rule, and whether
such a score, known at the time, told good rules from bad ones.  $ at $10k a trade.  Run from the repo root.  usage: rule_hindsight.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_pool import BOOK, pool  # noqa: E402

WINDOWS = {1: 3, 3: 6, 6: 10, 12: 15}  # months -> fewest trades
Y26, LIST, PICK, TWIN, DRAWS = pd.Timestamp("2026-01-01"), 15, 3, .7, 400


class Search:
    def __init__(self, ticker, bps=None):
        d, self.keys, X = pool(ticker, bps); self.ticker, self.days = ticker, pd.DatetimeIndex(d); self.on = (~np.isnan(X)).astype(np.float32); self.x = np.nan_to_num(X).astype(np.float32)
        z = self.x - self.x.mean(0); self.z = z / np.maximum(np.sqrt((z ** 2).sum(0)), 1e-9); self.at = {k: i for i, k in enumerate(self.keys)}

    def stats(self, w):
        """(trades, sum, t) of every rule with day weights w: (days,) or (draws, days)."""
        n, s, q = w @ self.on, w @ self.x, w @ self.x ** 2
        with np.errstate(all="ignore"): t = s / np.sqrt(np.maximum(n * q - s ** 2, 1e-9) / np.maximum(n - 1, 1))
        return n, s, t

    def ok_before(self, start):
        m = self.days < start; n, s, _ = self.stats(m.astype(np.float32)); good, years = np.zeros(len(n)), np.zeros(len(n))
        for y in set(self.days.year[m]):
            k, v, _ = self.stats((m & (self.days.year == y)).astype(np.float32)); years += k >= 3; good += (k >= 3) & (v > 0)
        return (n < 20) | ((s > 0) & (good >= .6 * years))

    def shortlist(self, n, s, t, fewest, allowed, size=LIST):
        t = np.where((n >= fewest) & (s > 0) & allowed, t, -np.inf); kept = []
        for i in np.argsort(-t)[:600]:
            if t[i] == -np.inf or len(kept) == size: break
            if not kept or (self.z[:, kept].T @ self.z[:, i]).max() < TWIN: kept.append(i)
        return kept

    def window(self, start, end): return ((self.days >= start) & (self.days < end)).astype(np.float32)

    def neighbours(self, i):
        a = self.keys[i]; return [j for j, k in enumerate(self.keys) if k[0] == a[0] and k[4:] == a[4:] and sum(u != v for u, v in zip(k[1:4], a[1:4])) == 1]


def halves(S, i, before):
    """$ in each half-year before a day with 5+ trades."""
    m = (S.days < before) & (S.on[:, i] > 0); h = S.days.year * 2 + (S.days.month > 6); g = pd.Series(S.x[m, i]).groupby(np.asarray(h)[m]); return g.sum()[g.size() >= 5]


def study(ticker):
    S = Search(ticker); rng = np.random.default_rng(11); out = dict(ticker=ticker, size=len(S.keys), found=[], zero=[], after=[], walk=[], score=[], card=[]); mine = {n: S.at[b[1:]] for n, b in BOOK.items() if b[0] == ticker}
    twins = {n: set(np.flatnonzero(S.z.T @ S.z[:, i] >= TWIN)) for n, i in mine.items()}; early = S.ok_before(Y26); w26 = S.window(Y26, pd.Timestamp("2027-01-01")); n26, s26, t26 = S.stats(w26)
    sample = rng.choice(np.flatnonzero(n26 >= 10), 150, replace=False); sample_twins = S.z.T @ S.z[:, sample] >= TWIN
    chance6 = {}
    for months, fewest in WINDOWS.items():
        end = Y26 + pd.DateOffset(months=months); w = S.window(Y26, end); idx = np.flatnonzero(w); st = S.stats(w); later = S.window(end, pd.Timestamp("2027-01-01")); L = S.stats(later)
        draws = np.zeros((DRAWS, len(w)), np.float32)
        for r in range(DRAWS): np.add.at(draws[r], rng.choice(idx, len(idx)), 1)
        R = S.stats(draws)
        for lens, allowed in (("recent", np.ones(len(early), bool)), ("+ history", early)):
            real = S.shortlist(*st, fewest, allowed); lists = [S.shortlist(R[0][r], R[1][r], R[2][r], fewest, allowed) for r in range(DRAWS)]
            base = np.mean([sample_twins[real].any(0).mean()]) if real else 0
            for n, i in mine.items():
                tw = twins[n]; place = next((p + 1 for p, j in enumerate(real) if j in tw), None); c15, c3 = np.mean([any(j in tw for j in x) for x in lists]), np.mean([any(j in tw for j in x[:PICK]) for x in lists])
                out["found"].append(dict(rule=n, months=months, lens=lens, trades=int(st[0][i]), made=st[1][i] * 100, t=st[2][i], place=place, chance15=c15, chance3=c3, base=base, after_n=int(L[0][i]), after=L[1][i] * 100))
                if months == 6 and lens == "+ history": chance6[n] = c15
            if months < 12:
                for p, j in enumerate(real[:PICK]): out["after"].append(dict(months=months, lens=lens, who="search", ticker=ticker, key=S.keys[j], n0=st[0][j], v0=st[1][j] * 100, n=L[0][j], v=L[1][j] * 100))
        if months < 12:
            for n, i in mine.items(): out["after"].append(dict(months=months, lens="-", who="book", ticker=ticker, key=n, n0=st[0][i], v0=st[1][i] * 100, n=L[0][i], v=L[1][i] * 100))
    # nothing of 2026: the search on 2020-25 alone, 20+ trades
    w = S.window(pd.Timestamp("2020-01-01"), Y26); idx = np.flatnonzero(w); st = S.stats(w); draws = np.zeros((DRAWS, len(w)), np.float32); every = np.ones(len(early), bool)
    for r in range(DRAWS): np.add.at(draws[r], rng.choice(idx, len(idx)), 1)
    R = S.stats(draws); real = S.shortlist(*st, 20, every); lists = [S.shortlist(R[0][r], R[1][r], R[2][r], 20, every) for r in range(DRAWS)]
    for n, i in mine.items():
        tw = twins[n]; out["zero"].append(dict(rule=n, trades=int(st[0][i]), made=st[1][i] * 100, t=st[2][i], place=next((p + 1 for p, j in enumerate(real) if j in tw), None), chance15=np.mean([any(j in tw for j in x) for x in lists]), chance3=np.mean([any(j in tw for j in x[:PICK]) for x in lists]), n26=int(n26[i]), in26=s26[i] * 100))
    for j in real[:PICK]: out["after"].append(dict(months=0, lens="2020-25 only", who="search", ticker=ticker, key=S.keys[j], n0=st[0][j], v0=st[1][j] * 100, n=n26[j], v=s26[j] * 100))
    for n, i in mine.items(): out["after"].append(dict(months=0, lens="-", who="book", ticker=ticker, key=n, n0=st[0][i], v0=st[1][i] * 100, n=n26[i], v=s26[i] * 100))
    # the search at every month end, traded for the next 3 months
    for asof in pd.date_range("2023-01-01", "2026-10-01", freq="MS"):
        nxt = S.stats(S.window(asof, asof + pd.DateOffset(months=3)))
        for months, fewest in WINDOWS.items():
            start = asof - pd.DateOffset(months=months); w = S.window(start, asof)
            if S.days[0] > start: continue
            st = S.stats(w); hist = S.ok_before(start)
            for lens, allowed in (("recent", np.ones(len(hist), bool)), ("+ history", hist)):
                j = S.shortlist(*st, fewest, allowed, PICK); out["walk"].append(dict(when=asof, months=months, lens=lens, n0=st[0][j].sum(), v0=st[1][j].sum() * 100, n=nxt[0][j].sum(), v=nxt[1][j].sum() * 100))
            e = st[0] >= fewest; out["walk"].append(dict(when=asof, months=months, lens="any rule", n0=st[0][e].sum(), v0=st[1][e].sum() * 100, n=nxt[0][e].sum(), v=nxt[1][e].sum() * 100))
    # the score's parts as known at the time, for the 40 best rules of the last 6 months, against the next 3 months
    for asof in pd.date_range("2023-01-01", "2026-10-01", freq="QS"):
        start = asof - pd.DateOffset(months=6)
        if S.days[0] > start - pd.DateOffset(months=12): continue
        st, before, nxt = S.stats(S.window(start, asof)), S.stats(S.window(pd.Timestamp("2020-01-01"), start)), S.stats(S.window(asof, asof + pd.DateOffset(months=3)))
        for i in S.shortlist(*st, 10, np.ones(len(S.keys), bool), 40):
            h, nb = halves(S, i, start), S.neighbours(i)
            if before[0][i] < 10 or not len(h) or not nb: continue
            out["score"].append(dict(when=asof, ticker=ticker, t=st[2][i], halves=(h > 0).mean(), near=np.mean(before[1][nb] > 0), kept=np.clip(before[1][i] / before[0][i] / (st[1][i] / st[0][i]), 0, 1), n=nxt[0][i], v=nxt[1][i] * 100))
    # the card: luck = how often the best of the pool looks as good as the rule in 2026 when every day's results get a random sign
    root = np.sqrt((S.x[w26 > 0] ** 2).sum(0)); use = n26 >= 10; flips = rng.choice([-1., 1.], (1000, int(w26.sum()))).astype(np.float32) @ S.x[w26 > 0][:, use] / root[use]; best = flips.max(1); b4 = S.stats(S.window(pd.Timestamp("2020-01-01"), Y26))
    b = w > 0; a = w26 > 0; two = (st[0] >= 10) & (n26 >= 10); rb, ra = (np.sqrt((S.x[m][:, two] ** 2).sum(0)) for m in (b, a))
    fb, fa = (rng.choice([-1., 1.], (1000, int(m.sum()))).astype(np.float32) @ S.x[m][:, two] / q for m, q in ((b, rb), (a, ra)))
    for n, i in mine.items():
        zb, za = (S.x[m, i].sum() / np.sqrt((S.x[m, i] ** 2).sum()) for m in (b, a)); lucky = ((fb >= zb) & (fa >= za)).any(1).mean()
        h, nb = halves(S, i, Y26), S.neighbours(i); per0, per1 = b4[1][i] / max(b4[0][i], 1) * 100, s26[i] / n26[i] * 100
        out["card"].append(dict(rule=n, n_before=int(b4[0][i]), per_before=per0, t_before=b4[2][i], n26=int(n26[i]), per26=per1, t26=t26[i], rank26=(np.where(n26 >= 10, t26, -9) > t26[i]).mean(), found6=chance6[n], halves=(h > 0).mean() if len(h) else np.nan, n_halves=len(h),
                                near=np.mean(b4[1][nb] > 0), kept=np.clip(per0 / per1, 0, 1), luck_both=lucky, notluck=1 - (best >= s26[i] / root[i]).mean()))
    return out


def main():
    pd.set_option("display.width", 250, "display.max_rows", 300, "display.max_columns", 40)
    with ProcessPoolExecutor(8) as p: res = list(p.map(study, dict.fromkeys(b[0] for b in BOOK.values())))
    get = lambda k: pd.DataFrame([x for r in res for x in r[k]]); print("rules searched a ticker:", {r["ticker"]: r["size"] for r in res})
    F = get("found")
    for lens in ("recent", "+ history"):
        g = F[F.lens == lens]; print(f"\n=== {lens}: trades / $ in the window, place on the shortlist, chance of the top {LIST} and top {PICK}")
        print(pd.DataFrame({m: g[g.months == m].set_index("rule").apply(lambda r: f"{r.trades:3d} {r.made:+6.0f} {'#' + str(int(r.place)) if r.place == r.place and r.place else '-':>4s} {r.chance15:4.0%} {r.chance3:4.0%}", axis=1) for m in WINDOWS}).to_string())
        print(g.groupby("months").agg(found=("place", lambda x: x.notna().sum()), top3=("place", lambda x: (x <= PICK).sum()), chance15=("chance15", "mean"), chance3=("chance3", "mean"), any_rule=("base", "mean")).round(2).to_string())
    print(f"\n=== nothing of 2026: found on 2020-25 alone? and what it made in 2026"); print(get("zero").round(2).to_string(index=False))
    A = get("after"); print("\n=== afterwards, to Dec 24 2026: the search's 3 picks a ticker, and the book's rules")
    G = A.groupby(["months", "who", "lens"]).agg(rules=("v", "size"), n0=("n0", "sum"), v0=("v0", "sum"), n=("n", "sum"), v=("v", "sum"), won=("v", lambda x: (x > 0).mean())); G["per0"], G["per"], G["per_rule"] = G.v0 / G.n0, G.v / G.n, G.v / G.rules; print(G.round(2).to_string())
    for m in (1, 3, 6): x = A[(A.months == m) & (A.lens == "+ history")]; print(f"{m} months + history, by ticker:", (x.groupby("ticker").v.sum() / x.groupby("ticker").n.sum()).round(0).to_dict()); print("   ", "; ".join(f"{r.ticker} {'/'.join(map(str, r.key))} {r.v0:+.0f} -> {r.v:+.0f}" for r in x.groupby("ticker").head(1).itertuples()))
    W = get("walk"); W["year"] = W.when.dt.year; f = lambda x: pd.Series(dict(before=x.v0.sum() / x.n0.sum(), after=x.v.sum() / x.n.sum(), months_up=(x.groupby("when").v.sum() > 0).mean())); print("\n=== the search at every month end 2023-26, top 3 a ticker: $ a trade in the window and in the next 3 months"); print(W.groupby(["months", "lens"]).apply(f).round(2).to_string())
    print(W[W.lens != "any rule"].groupby(["months", "lens", "year"]).apply(lambda x: x.v.sum() / x.n.sum()).unstack().round(0).to_string())
    C = get("card"); parts = ["found6", "halves", "near", "kept", "notluck"]; C["score"] = C[parts].mean(axis=1) * 100; print("\n=== the card"); print(C.sort_values("score", ascending=False).round(2).to_string(index=False)); print("t before 2026, over 2:", C[C.t_before > 2].rule.tolist())
    Z = get("score"); Z = Z[Z.n >= 3].copy(); Z["per"] = Z.v / Z.n; Z["score"] = Z[["halves", "near", "kept"]].mean(axis=1); print(f"\n=== does a score known at the time tell? {len(Z)} rule-quarters: $ a trade in the next 3 months by third, and rank correlation within ticker and quarter")
    for c in ("score", "halves", "near", "kept", "t"):
        th = Z.groupby("when")[c].rank(pct=True, method="first"); cut = pd.cut(th, [0, 1 / 3, 2 / 3, 1], labels=["low", "mid", "high"]); g = Z.groupby(cut); ic = Z.groupby(["ticker", "when"]).apply(lambda x: x[c].rank().corr(x.per.rank()) if len(x) > 5 else np.nan).dropna(); q = ic.groupby(level="when").mean()
        print(f"{c:8s}", (g.v.sum() / g.n.sum()).round(0).to_dict(), f"corr {ic.mean():+.3f}, quarters above zero {(q > 0).sum()}/{len(q)}, t {q.mean() / q.std() * len(q) ** .5:+.1f}")


if __name__ == "__main__":
    main()
