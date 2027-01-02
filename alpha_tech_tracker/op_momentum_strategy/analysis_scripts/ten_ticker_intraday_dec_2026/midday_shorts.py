"""The short side of midday_rules.py on its own: entries every 15 minutes from 13:00 to 14:45 ET (10:00-11:45 Pacific), all 15 tickers, without shorts under the short-sale restriction (10% down today by the entry,
or yesterday).  Always short; the best rules picked on 2020-24 and with everything in view, with a coin-flip check; each ticker's five best rules to 2025 traded in 2026; shorts far from the day's VWAP.
$ a trade at $10k after COST of midday_rules.py, no borrow fee.  Errors count all tickers' trades of a day as one.  Run from the repo root.  usage: midday_shorts.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import midday_rules as M  # noqa: E402  (sets LAB_FILL)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

M.ENTRY = {f"{13 + m // 60}:{m % 60:02d}": 41 + m // 5 for m in range(0, 106, 15)}
FLIPS, FEWEST = 100, 400


def shorts(ticker):
    """(ticker, days, keys, % after cost, trade mask, share of the shorts left out by the restriction)."""
    d, keys, X, on = M.rules(ticker); lab = sys.modules["ticker_switch_lab"]; r = lab.RAW; k = [i for i, x in enumerate(keys) if x[3] == "short" or "short" in x[0]]; keys, X, on = [keys[i] for i in k], X[:, k], on[:, k]; every = on.sum()
    close = pd.Series({x: v.Close.iloc[-1] for x, v in lab.load(ticker, full_only=False).items()}).sort_index()  # every session: the lab's own rows skip half-days
    yesterday = r["pL"] <= .9 * close.shift(2).reindex(d).values
    for e, b in M.ENTRY.items(): bad = (yesterday | (r["L"][:, :b + 1].min(1) <= .9 * r["pc"]))[:, None] & np.array([x[1] == e for x in keys]); X[bad] = 0; on[bad] = False
    return ticker, d, keys, X, on, 1 - on.sum() / every


def main():
    pd.set_option("display.width", 230, "display.max_columns", 40, "display.max_colwidth", 75)
    with ProcessPoolExecutor(5) as p: R = list(p.map(shorts, M.TICKERS))
    keys = R[0][2]; days = pd.DatetimeIndex(sorted(set().union(*[r[1] for r in R]))); S, N, K = (np.zeros((len(days), len(keys)), np.float32) for _ in range(3))
    for t, d, _, X, on, _ in R: k = days.get_indexer(d); S[k] += X; N[k] += on; K[k] += M.COST.get(t, 10) / 100 * on
    print(f"{len(keys)} short rules; left out by the restriction:", {r[0]: f"{r[5]:.0%}" for r in R})

    def pooled(w, s=S): s, n = s[w], N[w]; c = n.sum(0); m = s.sum(0) / np.maximum(c, 1); e = np.sqrt(((s - m * n) ** 2).sum(0)) / np.maximum(c, 1); return c, m * 100, m / np.maximum(e, 1e-9)
    Q = {k: pooled(np.asarray(w)) for k, w in {"2020-24": days < "2025", "2025": (days >= "2025") & (days < "2026"), "2026": days >= "2026", "all": days >= "2020"}.items()}
    line = lambda i: dict(rule=" / ".join(keys[i]), **{k: f"{v[1][i]:+.0f} ({int(v[0][i])}, t {v[2][i]:.1f})" for k, v in Q.items()}, tickers_up=sum(X[np.asarray(d >= "2025")][:, i].sum() > 0 for _, d, _, X, _, _ in R))
    table = lambda title, ix: print(f"\n=== {title}\n" + pd.DataFrame([line(i) for i in ix]).to_string(index=False)); find = lambda *want: [i for i, k in enumerate(keys) if all(w in (None, v) for w, v in zip(want, k))]
    table("always short, to the close", find("always short", None, "close", None, "all")); ok = Q["2020-24"][0] >= 300; t = np.where(ok, Q["2020-24"][2], -9); table("picked on 2020-24", M.pick(t, S[days < "2025"], 10)); top = t >= np.quantile(t[ok], .95)
    for name, m in (("top 5%", top), ("all rules", np.ones(len(keys), bool))): print(name, {k: round(float((v[1] * v[0])[m].sum() / v[0][m].sum()), 1) for k, v in Q.items()})
    many = Q["all"][0] >= FEWEST; t = np.where(many, Q["all"][2], -9); table("best with everything in view (hindsight)", M.pick(t, S, 10)); rng = np.random.default_rng(1)
    luck = np.array([pooled(slice(None), rng.choice([-1, 1], len(days)).astype(np.float32)[:, None] * (S + K) - K)[2][many].max() for _ in range(FLIPS)]); print(f"best t {t.max():.2f}, as good by luck in {(luck >= t.max()).mean():.0%}")
    out, sums = [], np.zeros(2)
    for name, d, _, X, on, _ in R:
        old = np.asarray(d < "2026"); n, _, t = M.stat(X, on, old); k = M.pick(np.where(n >= 25, t, -9), X[old], 5); sums += on[~old][:, k].sum(), X[~old][:, k].sum() * 100
        if k: out.append(dict(ticker=name, rule=" / ".join(keys[k[0]]), to_2025=M.show(X, on, old, k[0]), in_2026=M.show(X, on, ~old, k[0])))
    print("\n=== each ticker's best rule to 2025\n" + pd.DataFrame(out).to_string(index=False)); print(f"the five best of each in 2026: {sums[1] / sums[0]:+.0f} a trade ({sums[0]:.0f})")
    for sig, words in (("far from VWAP, fade", "over 0.3 ADR above VWAP"), ("far from VWAP, follow", "over 0.3 ADR below VWAP")):
        for st in ("down", "up"): table(f"short {words}, {st}trend, to the close", find(sig, None, "close", "short", st))


if __name__ == "__main__":
    main()
