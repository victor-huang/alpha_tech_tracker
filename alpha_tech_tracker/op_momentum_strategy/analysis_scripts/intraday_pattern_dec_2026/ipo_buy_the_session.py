"""ANT's lead, "buy 09:35, sell the close, every day", stress tested, and the same trade on other listings:
sessions 4-25 after the listing against the next 20 and 40 sessions.  Half-days are cut at their close and not traded.
$10k a trade, 15 bps round trip, not compounded.   usage: ipo_buy_the_session.py"""
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close

COST = 15.0
IPOS = {"ANT": "2026-11-19", "SPCX": "2026-06-12", "CRCL": "2025-06-05", "CRWV": "2025-03-28", "FIG": "2025-07-31", "BLSH": "2025-08-13", "KLAR": "2025-09-10", "GEMI": "2025-09-12", "STUB": "2025-09-17",
        "CHYM": "2025-06-12", "ETOR": "2025-05-14", "TEM": "2024-06-14", "RBRK": "2024-04-25", "RDDT": "2024-03-21", "ALAB": "2024-03-20", "ARM": "2023-09-14", "CART": "2023-09-19", "KVYO": "2023-09-20", "CAVA": "2023-06-15"}


def load(t, start):
    end = min(start + timedelta(days=105), date(2026, 12, 24))
    x = fetch_bars([t], start, end, source="alpaca", feed=DataFeed.SIP)[t]; x = x[(x.index.time >= time(9, 30)) & (x.index.time < time(16, 0))]
    return [(d, y[y.index.time < session_close(d)]) for d, y in x.groupby(x.index.date) if d >= start]


def main():
    s = load("ANT", date(2026, 11, 19)); full = [(d, y) for d, y in s if len(y) == 78]; F3 = [(d, y) for d, y in full if d >= s[3][0]]  # the first day opened late, so it is never full
    r = lambda b, x, rows=F3: np.array([(y.Close.iloc[x] / y.Close.iloc[b] - 1) * 1e4 for _, y in rows])
    f = lambda z, c=COST: f"{(z - c).sum():+7.0f} / {len(z)}  {(z - c).mean():+5.0f} a trade, won {np.mean(z > c):.0%}, t {(z - c).mean() / z.std(ddof=1) * len(z) ** .5:+.1f}"
    print("ANT, buy 09:35, sell the close"); a = r(0, 77)
    print("  sessions 4 on                 ", f(a)); print("  with sessions 2 and 3 too     ", f(r(0, 77, full)))
    print("  without Dec 18                ", f(np.array([v for v, (d, _) in zip(a, F3) if d != date(2026, 12, 18)]))); print("  without the best 3            ", f(np.sort(a)[:-3])); print("  40 bps cost                   ", f(a, 40.0))
    for nm, b in (("09:45", 2), ("10:00", 5), ("10:30", 11), ("11:00", 17), ("12:00", 29), ("14:00", 53)):
        print(f"  buy {nm}                     ", f(r(b, 77)))
    for nm, x in (("10:30", 11), ("12:00", 29), ("14:00", 53), ("15:00", 65)):
        print(f"  sell {nm}                    ", f(r(0, x)))
    adr = pd.Series([y.High.max() - y.Low.min() for _, y in s]).rolling(20, min_periods=3).mean().shift(1).values; adr = {d: v for (d, _), v in zip(s, adr)}
    for k in (.2, .3, .5):
        z = []
        for d, y in F3:
            c = y.Close.values; hit = np.nonzero(c[1:] < c[0] - k * adr[d])[0]; z.append((c[hit[0] + 1 if len(hit) else -1] / c[0] - 1) * 1e4)
        print(f"  stop {k} ADR (5-min close)     ", f(np.array(z)))
    print("  worst day %+.0f, worst within a day %+.0f" % ((a - COST).min(), min((y.Low.iloc[1:].min() / y.Close.iloc[0] - 1) * 1e4 for _, y in F3)))
    o, c = [y.Open.iloc[0] for _, y in s], [y.Close.iloc[-1] for _, y in s]
    print(f"  buy and hold on the same span (Nov 24 09:35 -> Dec 23 close) {(F3[-1][1].Close.iloc[-1] / F3[0][1].Close.iloc[0] - 1) * 1e4:+.0f} on $10k; overnight moves summed {sum(o[i] / c[i - 1] - 1 for i in range(4, len(s) - 1)) * 1e4:+.0f}")
    print("\nother listings, buy 09:35, sell the close: $ (trades): sessions 4-25 | 26-45 | 26-65     buy and hold sessions 4-25"); R = []
    with ThreadPoolExecutor(4) as pool:
        data = dict(zip(IPOS, pool.map(lambda k: load(k, date.fromisoformat(IPOS[k])), IPOS)))
    for t in IPOS:
        x = data[t]; w = lambda i, j: np.array([(y.Close.iloc[-1] / y.Close.iloc[0] - 1) * 1e4 - COST for _, y in x[i:j] if len(y) == 78])
        a, b, c3 = w(3, 25), w(25, 45), w(25, 65); hold = (x[min(24, len(x) - 1)][1].Close.iloc[-1] / x[3][1].Close.iloc[0] - 1) * 1e4; R.append((t, a.sum(), b.sum(), c3.sum()))
        print(f"  {t:5s} first bar {x[0][0]}  {a.sum():+7.0f} ({len(a)}) | {b.sum():+7.0f} ({len(b)}) | {c3.sum():+7.0f} ({len(c3)})    {hold:+7.0f}")
    R = pd.DataFrame(R, columns=["t", "a", "b", "c"]); O = R[R.t != "ANT"]; up = O[O.a > 1500]
    print(f"  {len(O)} others: first month average {O.a.mean():+.0f}, {(O.a > 0).sum()} positive, {(O.a >= R.a[0]).sum()} as good as ANT; next 20 sessions {O.b.mean():+.0f}, {(O.b > 0).sum()} positive; rank correlation {O.a.rank().corr(O.b.rank()):+.2f} (next 40: {O.a.rank().corr(O.c.rank()):+.2f})")
    print(f"  the {len(up)} with a first month above +$1,500 ({' '.join(up.t)}): next 20 sessions {up.b.mean():+.0f} on average, {(up.b > 0).sum()} positive; next 40 {up.c.mean():+.0f}, {(up.c > 0).sum()} positive")


if __name__ == "__main__":
    main()
