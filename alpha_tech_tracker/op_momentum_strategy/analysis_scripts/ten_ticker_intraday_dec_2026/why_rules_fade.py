"""One ticker's best rules of a year, taken apart: how often right, average win and loss, how much came from the best days, each quarter before and after, and how good the best rule of the
pool looks when the stock's direction after the entry is a coin flip each day (1,000 draws; every rule of a day is flipped together, so the rules stay as alike as they are).
7 bps, $10k a trade.  Run from the repo root.  usage: why_rules_fade.py [TICKER] [YEAR]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
TICKER, YEAR = (sys.argv[1:] + ["APP", "2025"][len(sys.argv) - 1:])[:2]
YEAR = int(YEAR)
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rules_to_2024 import fill_gaps  # noqa: E402

COST, FEWEST, DRAWS = .07, 10, 1000


def parts(x):
    s = np.sort(x)[::-1]; return dict(n=len(x), per=x.mean() * 100, right=(x > 0).mean() * 100, win=x[x > 0].mean() * 100 if (x > 0).any() else 0, loss=x[x <= 0].mean() * 100 if (x <= 0).any() else 0, total=x.sum() * 100, best3=s[:3].sum() * 100)


def main():
    pd.set_option("display.width", 220, "display.max_columns", 40); fill_gaps(TICKER); S = Search(TICKER, COST * 100); yr = np.asarray(S.days.year); w = (yr == YEAR).astype(np.float32); n, v, t = S.stats(w); ok = n >= FEWEST; five = S.shortlist(n, v, t, FEWEST, ok, 5); q = pd.PeriodIndex(S.days, freq="Q")
    for i in five:
        on = S.on[:, i] > 0; x = S.x[:, i]; print("\n===", "/".join(map(str, S.keys[i])), f"t {t[i]:.1f}"); print(pd.DataFrame({y: parts(x[on & (yr == y)]) for y in sorted(set(yr)) if (on & (yr == y)).any()}).T.round(0).to_string())
        print("by quarter $", {str(k): int(round(x[on & (q == k)].sum() * 100)) for k in sorted(set(q)) if k.year >= YEAR - 1}); b = np.flatnonzero(on & (yr == YEAR)); b = b[np.argsort(-x[b])][:4]; print("best days", {str(S.days[j].date()): round(x[j], 1) for j in b})
    o = S.x[:, S.at[("long", 0, "09:35", "close", "long", "all")]] + COST; print("\nstock, 09:35 to close %: sum, days up, average size", {int(y): (round(o[yr == y].sum()), round((o[yr == y] > 0).mean() * 100), round(np.abs(o[yr == y]).mean(), 2)) for y in sorted(set(yr))})
    # coin flips
    m = yr == YEAR; on, g = S.on[m][:, ok], (S.x[m] + COST * S.on[m])[:, ok]; N = on.sum(0); rng = np.random.default_rng(12); e = rng.choice([-1., 1.], (DRAWS, m.sum())).astype(np.float32); T = e @ g - COST * N; Q = (g ** 2).sum(0) - 2 * COST * (e @ g) + COST ** 2 * N; tt = T / np.sqrt(np.maximum(N * Q - T ** 2, 1e-9) / (N - 1)); per = T / N * 100
    b = tt.argmax(1); top = np.sort(tt, 1); print(f"\ncoin flips over {ok.sum()} rules: best rule's t {np.median(top[:, -1]):.1f} (5-95% {np.percentile(top[:, -1], 5):.1f} to {np.percentile(top[:, -1], 95):.1f}), its $ a trade {np.median(per[np.arange(DRAWS), b]):.0f}; real best t {t[ok].max():.1f}, reached by luck in {(top[:, -1] >= t[ok].max()).mean():.0%} of draws; rules with t above 2: real {(t[ok] > 2).sum()}, luck {np.median((tt > 2).sum(1)):.0f} (95% {np.percentile((tt > 2).sum(1), 95):.0f})")
    n6, v6, _ = S.stats((yr == YEAR + 1).astype(np.float32)); k = ok & (t > 2) & (n6 > 0); print(f"rules with t above 2 in {YEAR}: {k.sum()}, $ a trade {v[k].sum() / n[k].sum() * 100:.0f}, next year {v6[k].sum() / n6[k].sum() * 100:.0f}, up {np.mean(v6[k] > 0):.0%}")


if __name__ == "__main__":
    main()
