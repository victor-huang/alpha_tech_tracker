"""Does it matter in which month the rules are picked?  At every month end from Dec 2020 to Jun 2026, the best five different rules of each ticker (t-stat) and its top 20%, on the 12 months
before (10+ trades) or the 6 months before (6+), and what they made in the next 12 months (as far as Dec 24, 2026).  The 20 best Nasdaq-100 members of 2024, 7 bps, $10k a trade;
ranges = 5-95% of 2,000 resamples of the months.  Run from the repo root.  usage: pick_month.py"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.argv = sys.argv[:1]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from rule_hindsight import Search  # noqa: E402
from rules_to_2024 import TICKERS, fill_gaps  # noqa: E402

PICKS = pd.period_range("2020-12", "2026-06", freq="M")


def study(ticker):
    fill_gaps(ticker); S = Search(ticker, 7); mon = pd.PeriodIndex(S.days, freq="M"); rows = []
    for p in PICKS:
        for back, fewest in ((12, 10), (6, 6)):
            w = (mon > p - back) & (mon <= p)
            if w.sum() < back * 15: continue
            n, v, t = S.stats(w.astype(np.float32)); ok = n >= fewest; five = S.shortlist(n, v, t, fewest, ok, 5); top = ok & (t >= np.quantile(t[ok], .8))
            for nm, i in (("best five", five), ("top 20%", np.flatnonzero(top)), ("all rules", np.flatnonzero(ok))):
                rows.append(dict(ticker=ticker, pick=p, back=back, set=nm, ahead=0, n=n[i].sum(), v=v[i].sum() * 100))
                for a in range(1, 13):
                    m = mon == p + a
                    if m.any(): rows.append(dict(ticker=ticker, pick=p, back=back, set=nm, ahead=a, n=S.on[m][:, i].sum(), v=S.x[m][:, i].sum() * 100))
    return rows


def main():
    pd.set_option("display.width", 220, "display.max_rows", 200); rng = np.random.default_rng(9)
    with ProcessPoolExecutor(5) as p: X = pd.DataFrame([r for q in p.map(study, TICKERS) for r in q])
    X["month"] = X.pick.dt.month; X["year"] = X.pick.dt.year; per = lambda g: g.v.sum() / max(g.n.sum(), 1); late = X[X.ahead > 0]
    print("=== picked at the end of June or December: $ a trade, before and in the next 12 months")
    for back in (12, 6):
        for nm in ("best five", "top 20%", "all rules"):
            for m in (6, 12):
                g = X[(X.back == back) & (X.set == nm) & (X.month == m)]; l = g[g.ahead > 0]; z = l.groupby(["pick", "ahead"])[["v", "n"]].sum().values; i = rng.integers(0, len(z), (2000, len(z))); u = z[i].sum(1); u = u[:, 0] / u[:, 1]
                print(f"{back:2d} months back  {nm:10s} {'June' if m == 6 else 'Dec '}  before {per(g[g.ahead == 0]):+6.1f}  after {per(l):+5.1f} ({np.percentile(u, 5):+.0f} to {np.percentile(u, 95):+.0f})  months 1-3 {per(l[l.ahead <= 3]):+5.1f}  4-6 {per(l[l.ahead.between(4, 6)]):+5.1f}  7-12 {per(l[l.ahead > 6]):+5.1f} | by year", {int(y): round(per(k), 1) for y, k in l.groupby("year")})
    print("\n=== best five, by the month of the pick: $ a trade in the next 12 months"); k = late[late.set == "best five"]; print(k.groupby(["month", "back"])[["v", "n"]].sum().assign(per=lambda d: d.v / d.n).per.unstack().round(1).T.to_string())
    print("\nall month ends:", {(b, s): round(per(g), 1) for (b, s), g in late.groupby(["back", "set"])}); print("June picks by ticker, 12 months back:", {t: round(per(g), 1) for t, g in k[(k.month == 6) & (k.back == 12)].groupby("ticker")}); print("trades per year of June best five", k[(k.month == 6) & (k.back == 12)].groupby("year").n.sum().to_dict())


if __name__ == "__main__":
    main()
