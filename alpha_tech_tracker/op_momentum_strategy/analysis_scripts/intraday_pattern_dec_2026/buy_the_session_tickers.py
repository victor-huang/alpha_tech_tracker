"""ANT's rule on many tickers, unchanged: buy the 09:35 close, sell the close, every day; and only when QQQ is above its open at 09:35.
Also: after a hot streak like ANT's (this trade's last 20 sessions), do the next sessions pay?
$10k a trade, net of 15 bps, sessions with a prior close under $10 skipped, half-days not traded.
usage: buy_the_session_tickers.py run OUT.pkl TICKER ...  |  buy_the_session_tickers.py report IN.pkl ..."""
import sys
from datetime import date, time

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close
import sndk_patterns as sp

COST, LISTED = 15.0, {"SPCX": date(2026, 6, 12), "ANT": date(2026, 11, 19)}


def sessions(t):
    x = fetch_bars([t], date(2024, 11, 1), date(2026, 12, 24), source="alpaca", feed=DataFeed.SIP)[t]
    x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
    return {d: y[y.index.time < session_close(d)] for d, y in x.groupby(x.index.date) if d >= LISTED.get(t, date(2000, 1, 1))}


def trades(t, qup):
    out, prev, rng = [], None, []
    splits = [(date.fromisoformat(d), r) for d, r in sp.SPLITS.get(t, [])]
    for d, y in sessions(t).items():
        if not len(y):
            continue
        k = np.prod([r for s, r in splits if d < s]); c = y.Close.values
        if len(rng) >= 3 and len(y) == 78 and prev[0] >= 10 and d in qup:
            out.append(dict(t=t, day=d, pnl=(c[-1] / c[0] - 1) * 1e4 - COST, q=qup[d], adr=np.mean(rng[-20:]) / prev[1] * 100))
        prev = (c[-1], c[-1] / k); rng.append((y.High.max() - y.Low.min()) / k)
    return out


def run(out, tickers):
    qup = {d: y.Close.iloc[0] > y.Open.iloc[0] for d, y in sessions("QQQ").items() if len(y) == 78}; rows = []
    for t in tickers:
        try:
            rows += trades(t, qup)
        except Exception as e:
            print(t, "failed:", repr(e)[:150], flush=True)
    pd.DataFrame(rows).to_pickle(out)


def report(files):
    F = pd.concat([pd.read_pickle(f) for f in files]).drop_duplicates(["t", "day"]).sort_values(["t", "day"]).reset_index(drop=True)
    tv = lambda v: v.mean() / v.std(ddof=1) * len(v) ** .5
    F["p25"] = [d.year <= 2025 for d in F.day]
    F["last20"] = F.groupby("t").pnl.transform(lambda s: s.rolling(20).sum().shift(1))
    F["won20"] = F.pnl.gt(0).astype(float).groupby(F.t).transform(lambda s: s.rolling(20).mean().shift(1))
    rows = [dict(t=t, adr=a.adr.mean(), n=len(a), usd=a.pnl.sum(), per=a.pnl.mean(), win=a.pnl.gt(0).mean() * 100, tstat=tv(a.pnl), y25=a[a.p25].pnl.sum(), y26=a[~a.p25].pnl.sum(), last20=a.pnl.tail(20).sum(),
                 qn=a.q.sum(), qusd=a[a.q].pnl.sum(), qper=a[a.q].pnl.mean(), qt=tv(a[a.q].pnl), q25=a[a.q & a.p25].pnl.sum(), q26=a[a.q & ~a.p25].pnl.sum()) for t, a in F.groupby("t")]
    Z = pd.DataFrame(rows).sort_values("per", ascending=False); pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 40)
    print("every day: trades, $, $ a trade, won, t, 2024-25 $, 2026 $, latest 20 trades; q... = only when QQQ is up at 09:35")
    print(Z.round(dict(adr=1, usd=0, per=0, win=0, tstat=1, y25=0, y26=0, last20=0, qusd=0, qper=0, qt=1, q25=0, q26=0)).to_string(index=False))
    O, Zo = F[F.t != "ANT"], Z[Z.t != "ANT"]; rk = lambda a, b: a.rank().corr(b.rank())
    print(f"\n{len(Zo)} other tickers.  every day: {(Zo.usd > 0).sum()} positive, {((Zo.y25 > 0) & (Zo.y26 > 0)).sum()} in both periods, {(Zo.tstat > 2).sum()} with t > 2;  "
          f"QQQ up: {(Zo.qusd > 0).sum()}, {((Zo.q25 > 0) & (Zo.q26 > 0)).sum()}, {(Zo.qt > 2).sum()};  rank correlation 2024-25 -> 2026 {rk(Zo[Zo.y25 != 0].y25, Zo[Zo.y25 != 0].y26):+.2f}")

    def pool(nm, d):
        by = d.groupby("day").pnl.agg(["sum", "size"]); m = d.pnl.mean(); se = np.sqrt(((by["sum"] - m * by["size"]) ** 2).sum()) / len(d)
        print(f"  {nm:50s} {d.pnl.sum():+9.0f}/{len(d):<6d}{m:+5.0f}/tr win {np.mean(d.pnl > 0):.0%} t {m / se:+.1f}  2024-25 {d[d.p25].pnl.mean():+5.0f}  2026 {d[~d.p25].pnl.mean():+5.0f}  ({d.t.nunique()} tickers, {len(by)} days)")

    pool("every day", O); pool("QQQ up at 09:35", O[O.q]); pool("QQQ down at 09:35", O[~O.q])
    recent = O[O.day >= date(2026, 11, 24)]; pool("every day since Nov 24 (ANT's days)", recent); pool("QQQ up since Nov 24", recent[recent.q])
    for lo, hi in ((0, 4), (4, 6), (6, 8), (8, 99)):
        pool(f"daily range {lo}-{hi}%", O[(O.adr >= lo) & (O.adr < hi)])
    print("the next session, by what this trade made over its last 20 sessions:")
    for nm, lo, hi in (("below -2,000", -1e9, -2000), ("-2,000 to 0", -2000, 0), ("0 to +2,000", 0, 2000), ("+2,000 to +4,000", 2000, 4000), ("above +4,000", 4000, 1e9)):
        pool("  " + nm, O[(O.last20 >= lo) & (O.last20 < hi)])
    pool("  above +4,000 with 70%+ won (like ANT)", O[(O.last20 > 4000) & (O.won20 >= .7)]); pool("  above +2,000 with 70%+ won", O[(O.last20 > 2000) & (O.won20 >= .7)])


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3:])
    else:
        report(sys.argv[2:])
