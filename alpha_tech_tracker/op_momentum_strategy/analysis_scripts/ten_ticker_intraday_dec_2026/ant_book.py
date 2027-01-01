"""ANT's default (buy 09:35, sell the close, every full session) added to the 12-rule book, with and without SPCX's default.
Book, cost, slots and sizings as in spcx_book.py.  ANT enters at 09:35, so it holds a slot before the 10:00 rules fire.
Variants: ANT in the 3 slots; bought at 10:30 only when a slot is still free (every rule has had its chance), or only on days with no
book trade; a 4th slot of its own.
Also what a slot used up every day costs the book over 2020-26, had ANT no edge.
Run from the repo root. usage: ant_book.py [--end 2026-12-23]"""
import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hgtp_replay as h  # noqa: E402
import sizing_live as sz  # noqa: E402
from spcx_book import daily, fall, refill, spcx_trades  # noqa: E402

LISTED, FIRST = pd.Timestamp("2026-11-19"), pd.Timestamp("2026-11-24")


def ant_trades(end, bar=0):
    rows = []
    for d, x in sorted(h._lab(end).load("ANT", full_only=False).items()):
        if pd.Timestamp(d) >= FIRST and len(x) == 78:
            c = x.Close.values
            rows.append(dict(day=pd.Timestamp(d), ticker="ANT", rule="buy_the_session", side=1, entry=c[bar], entry_bar=bar, exit_bar=77, score=2.8,
                             pct=(c[77] / c[bar] - 1) * 100 - max(.15, 1 / x.Open.values[0] + .05), taken=False, outcome=""))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 23)); end = ap.parse_args().end
    cfg = h.load_config(h.CONFIG); led = h.run_book(cfg, date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day)
    full = led[led.taken | led.outcome.str.contains("slot|full", case=False, na=False)].copy(); base = led[led.taken]
    if set(refill(full).index) != set(base.index):
        sys.exit("the refill does not match run_book")
    ant, late, sp = ant_trades(end), ant_trades(end, 11), spcx_trades(end); sp["score"] = 1.0
    prices = sz.Prices([*cfg.tickers, "SPCX", "ANT"], end); prices.restricted_shorts_skipped = True
    days = pd.DatetimeIndex(sorted(set(led.day) | set(sp.day) | set(ant.day))); rec = days >= FIRST; B = daily(base, prices, days)
    cnt = lambda t: t[t.day >= FIRST].groupby("day").size().reindex(days[rec]).fillna(0).astype(int).value_counts().sort_index().to_dict()
    print(f"ANT alone {ant.pct.sum() * 100:+,.0f} / {len(ant)}; bought at 10:30 {late.pct.sum() * 100:+,.0f}; {rec.sum()} sessions {FIRST.date()}..{end}; the book's trades a day {cnt(base)}")
    plus = lambda *x: refill(pd.concat([full, *x], ignore_index=True))
    free = late[late.day.map(base.groupby("day").size()).fillna(0).lt(3).values]
    books = {"book": base, "+ SPCX": plus(sp), "+ ANT": plus(ant), "+ ANT + SPCX": plus(ant, sp), "+ ANT at 10:30 if a slot is free": pd.concat([base, free], ignore_index=True)}
    had = lambda t: t.day.map(base.groupby("day").size()).fillna(0)
    books.update({"+ ANT at 10:30, 0 book trades": pd.concat([base, late[had(late).eq(0).values]], ignore_index=True), "+ ANT at 10:30, 0-1 book trades": pd.concat([base, late[had(late).le(1).values]], ignore_index=True)})
    print(f"\nsince Nov 24, change against the book in ()\n{'':36s}" + "".join(f"{k:>22s}" for k in B) + f"{'drawdown, plain':>17s}{'worst day':>11s}  trades a day")
    out = {}
    for nm, t in books.items():
        D = daily(t, prices, days); out[nm] = D
        print(f"{nm:36s}" + "".join(f"{f'{D[k][rec].sum():+,.0f} ({D[k][rec].sum() - B[k][rec].sum():+,.0f})':>22s}" for k in B) + f"{fall(D.plain[rec]):+17,.0f}{D.plain[rec].min():+11,.0f}  {cnt(t)}")
    own = ant.groupby("day").pct.sum().mul(100).reindex(days).fillna(0); four = B.plain + own
    print(f"{'+ ANT on a 4th slot (up to $40k)':36s}{f'{four[rec].sum():+,.0f} ({own.sum():+,.0f})':>22s}{'':66s}{fall(four[rec]):+17,.0f}{four[rec].min():+11,.0f}")
    t = books["+ ANT"]; key = set(zip(t.day, t.ticker, t.rule)); lost = base[[u not in key for u in zip(base.day, base.ticker, base.rule)]]
    print(f"ANT taken {(t.ticker == 'ANT').sum()} of {len(ant)}; pushed out {len(lost)} book trades ({lost.pct.sum() * 100:+,.0f}): " + ", ".join(f"{u.day:%m-%d} {u.ticker} {u.pct * 100:+.0f}" for u in lost.itertuples()))
    b, a = B.plain[own != 0], own[own != 0]; longs = base[base.day >= FIRST]
    print(f"correlation with the book on ANT's days {b.corr(a):+.2f}; book on them {b.sum():+,.0f}, on ANT's {(a < 0).sum()} losing days {b[a < 0].sum():+,.0f}; both down {((a < 0) & (b < 0)).sum()} days; book's longs / shorts {(longs.side > 0).sum()} / {(longs.side < 0).sum()}")
    print("\nANT by the book's trades that day (09:35 entry / 10:30 entry):")
    for n in range(4):
        x, y = ant[had(ant).eq(n).values], late[had(late).eq(n).values]
        print(f"  {n} trades: {len(x)} days {x.pct.sum() * 100:+,.0f} / {y.pct.sum() * 100:+,.0f}, up {(x.pct > 0).sum()} / {(y.pct > 0).sum()}  {', '.join(x.day.dt.strftime('%m-%d'))}")
    sess = pd.Series(pd.DatetimeIndex([pd.Timestamp(d) for d in prices.bars["MRNA"]])); sess = sess[(sess >= "2020-01-01") & (sess <= pd.Timestamp(end))]; n = sess.map(base.groupby("day").size()).fillna(0)
    print("sessions by the book's trades, per year:"); print(pd.crosstab(sess.dt.year, n.astype(int)).to_string())
    print("\nby day: book, ANT, with ANT"); print(pd.DataFrame({"book": B.plain, "ANT": own, "with ANT": out["+ ANT"].plain})[rec].round(0).astype(int).set_index(days[rec].strftime("%m-%d")).T.to_string())
    p3 = base.pct.sum() * 100; yr = lambda x, y: x[x.day >= y].pct.sum() * 100
    fill2 = refill(full, 2); p2 = fill2.pct.sum() * 100
    print(f"\na slot used up every day: the book on 2 slots {p2:+,.0f} against {p3:+,.0f} on 3, 2020-26 ({len(base) - len(fill2)} fewer trades); 2026 {yr(fill2, '2026-01-01'):+,.0f} against {yr(base, '2026-01-01'):+,.0f}")
    lost26 = yr(base, "2026-01-01") - yr(fill2, "2026-01-01"); s26 = sum(pd.Timestamp(d) >= pd.Timestamp("2026-01-01") for d in prices.bars["MRNA"])
    print(f"a year ahead if ANT has no edge: cost {-15 * 252:+,.0f}, trades pushed out {-lost26 / s26 * 252:+,.0f} at 2026's rate; ANT must make about ${(15 * 252 + lost26 / s26 * 252) / 252:,.0f} a trade before costs to pay for its slot (it made {own.sum() / len(ant) + 15:,.0f})")


if __name__ == "__main__":
    main()
