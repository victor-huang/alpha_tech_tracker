"""DELL's two rules (dell_book.py: gap + short) in the 12-rule book in place of one or two of its tickers; the 3 slots are filled again.
"only out" drops the ticker without adding DELL.  Run from the repo root.  usage: dell_swap.py [--rules gap short] [--cost 7] [--end 2026-12-24]"""
import argparse
import itertools
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dell_book import dell_trades, refillable  # noqa: E402  (sets the bar history first)
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from spcx_book import FIRST, fall, refill  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--rules", nargs="+", default=["gap", "short"]); ap.add_argument("--cost", type=float, default=7)
    ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); a = ap.parse_args()
    led = h.run_book(h.load_config(h.CONFIG), date(2020, 1, 1), a.end); led["day"] = pd.to_datetime(led.day); base = led[led.taken]
    full = refillable(led, a.end); assert set(refill(full).index) == set(base.index), "the refill does not match run_book"
    dell = dell_trades(a.end, a.cost); dell = dell[dell.rule.isin(a.rules)].sort_values(["day", "entry_bar"]).groupby("day").head(1)
    s = h._lab(a.end).load("QQQ", full_only=False); days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(s)) if d >= pd.Timestamp("2020-01-01")])
    day = lambda t: t.groupby("day").pct.sum().mul(100).reindex(days).fillna(0)
    per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST}; cut = lambda t, k: t[t.day.isin(days[per[k]])]
    book = lambda out, add: day(refill(pd.concat([full[~full.ticker.isin(out)], dell] if add else [full[~full.ticker.isin(out)]], ignore_index=True)))
    B, P = day(base), book([], True); tick = sorted(base.ticker.unique())
    row = lambda nm, D: print(f"{nm:26s}" + " | ".join(f"{k} {D[m].sum():+8,.0f} ({D[m].sum() - B[m].sum():+7,.0f}) dd {fall(D[m]):+7,.0f} sharpe {D[m].mean() / D[m].std() * 252 ** .5:.2f}" for k, m in per.items()))
    print(f"rules {a.rules}\nwhat each ticker made in the book, $/trades ($ a trade)")
    for t in tick: x = base[base.ticker == t]; print(f"  {t:5s} first {x.day.min().date()}  " + " | ".join(f"{k} {cut(x, k).pct.sum() * 100:+7,.0f}/{len(cut(x, k)):<3d} ({cut(x, k).pct.mean() * 100 if len(cut(x, k)) else 0:+4.0f})" for k in per))
    print("\nchange against the book"); row("book", B); row("+ DELL, nobody out", P); R = {}
    for t in tick: row(f"{t} only out", book([t], False)); R[t] = book([t], True); row(f"{t} out, DELL in", R[t])
    W = {c: book(c, True) for c in itertools.combinations(tick, 2)}; print("\nbest two out, by 2026, then by 2020-25")
    for k in ("2026", "2020-25"):
        for c in sorted(W, key=lambda c: -W[c][per[k]].sum())[:3]: row(" + ".join(c) + " out", W[c])
    print("\nswap minus just adding DELL, by year"); rng = np.random.default_rng(5)
    for t in tick:
        d = R[t] - P; w = d.values[rng.integers(0, len(d), (2000, len(d)))].sum(1); print(f"  {t:5s} {d.groupby(d.index.year).sum().round(0).astype(int).to_dict()}, resampled 5-95% {np.percentile(w, 5):+,.0f} to {np.percentile(w, 95):+,.0f}")
    print("\nif picked on the first half of 2026, then the second half: "); h1, h2 = (days >= "2026") & (days < "2026-07"), days >= "2026-07"
    for t in sorted(tick, key=lambda t: -R[t][h1].sum()): print(f"  {t:5s} out, DELL in: H1 {R[t][h1].sum() - B[h1].sum():+7,.0f}, H2 {R[t][h2].sum() - B[h2].sum():+7,.0f}")
    print(f"  nobody out:       H1 {P[h1].sum() - B[h1].sum():+7,.0f}, H2 {P[h2].sum() - B[h2].sum():+7,.0f}")


if __name__ == "__main__":
    main()
