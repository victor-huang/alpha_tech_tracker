"""SPCX's default (red day + gap up: buy 09:35, sell 12:00) added to the 12-rule book, at the planned live settings.
The book is hgtp_replay.run_book (config ranks, 3 slots, $10k a trade, not compounded).  SPCX's trades use the same cost and
bars after its 2026-06-12 listing only (the symbol was an ETF before).  The day's slots are then filled again: entry time first, then rank.
Also the two sizings of doc section 22 (idle slot, three-trade days doubled) and SPCX on a fourth slot of its own.
Run from the repo root. usage: spcx_book.py [--end 2026-12-23]"""
import argparse
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hgtp_replay as h  # noqa: E402
import sizing_live as sz  # noqa: E402

LISTED, FIRST = pd.Timestamp("2026-06-12"), pd.Timestamp("2026-06-23")


def spcx_trades(end):
    s = {pd.Timestamp(d): x for d, x in h._lab(end).load("SPCX", full_only=False).items() if pd.Timestamp(d) >= LISTED}
    rows, prev = [], None
    for i, d in enumerate(sorted(s)):
        x = s[d]; o, c = x.Open.values[0], x.Close.values
        if prev and i >= 6 and len(x) == 78 and prev[1] < prev[0] and o > prev[1]:
            rows.append(dict(day=d, ticker="SPCX", rule="red_day_gap_up", side=1, entry=c[0], entry_bar=0, exit_bar=29, score=1.0,
                             pct=(c[29] / c[0] - 1) * 100 - max(.15, 1 / o + .05), taken=False, outcome=""))
        prev = (o, c[-1])
    return pd.DataFrame(rows)


def refill(ledger, slots=3):
    """Give the slots again among signals the book could take (taken, or left out only because the slots were full)."""
    keep = []
    for _, x in ledger.sort_values(["day", "entry_bar", "score"], ascending=[True, True, False], kind="stable").groupby("day"):
        keep += list(x.index[:slots])
    return ledger.loc[keep]


def daily(taken, prices, days):
    out = {}
    mrna = prices.context["MRNA"].stage == 1
    for day, x in taken.groupby("day"):
        t = list(x.sort_values(["entry_bar", "score"], ascending=[True, False], kind="stable").itertuples()); base = x.pct.sum() * 100; idle = dbl = 0.0; bar = max(u.entry_bar for u in t)
        if len(t) == 2:
            idle = sz.add(prices, t, sz.AT_1030 if mrna.get(day, False) else sz.AT_1000, usd_split=sz.SLOT)[0]
        elif len(t) == 3:
            dbl = sz.add(prices, t, bar, usd_each=sz.SLOT)[0]
        out[day] = (base, base + idle, base + dbl, base + idle + dbl)
    return pd.DataFrame(out, index=["plain", "idle slot", "3-trade doubled", "both"]).T.reindex(days).fillna(0)


def fall(p):
    e = np.r_[0, p.cumsum()]; return (e - np.maximum.accumulate(e)).min()


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 23)); end = ap.parse_args().end
    cfg = h.load_config(h.CONFIG); led = h.run_book(cfg, date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day)
    print("what happened to the book's signals:", led[~led.taken].outcome.value_counts().to_dict())
    full = led[led.taken | led.outcome.str.contains("slot|full", case=False, na=False)].copy(); base = led[led.taken]
    same = set(refill(full).index) == set(base.index); print("refilling the slots without SPCX gives the same book:", same)
    if not same:
        sys.exit("the refill does not match run_book")
    sp = spcx_trades(end); prices = sz.Prices([*cfg.tickers, "SPCX"], end); prices.restricted_shorts_skipped = True
    days = pd.DatetimeIndex(sorted(set(led.day) | set(sp.day))); B = daily(base, prices, days); rec = days >= FIRST
    print(f"\nSPCX alone: {len(sp)} trades {sp.pct.sum() * 100:+,.0f}, {sp.pct.mean() * 100:+.0f} a trade; on days with this many book trades "
          f"{base.groupby('day').size().reindex(sp.day).fillna(0).astype(int).value_counts().sort_index().to_dict()}")
    print(f"\n{'':44s}{'all 2020-26':>12s}{'change':>9s}{'drawdown':>10s} |{'since Jun 23':>13s}{'change':>9s}{'drawdown':>10s}{'worst day':>10s}{'trades':>7s}")

    def row(nm, D, n, k):
        p, b = D[k], B[k]; print(f"{nm + ', ' + k:44s}{p.sum():+12,.0f}{p.sum() - b.sum():+9,.0f}{fall(p) / 300:9.1f}% |{p[rec].sum():+13,.0f}{p[rec].sum() - b[rec].sum():+9,.0f}{fall(p[rec]):+10,.0f}{p[rec].min():+10,.0f}{n:7d}")

    recent = lambda t: int((t.day >= FIRST).sum())
    for k in B:
        row("book", B, recent(base), k)
    for nm, rank in (("+ SPCX, rank 1.0 (its own average)", 1.0), ("+ SPCX, rank 0.5 (halved)", .5), ("+ SPCX, ranked last", -9), ("+ SPCX, ranked first", 9)):
        t = refill(pd.concat([full, sp.assign(score=rank)], ignore_index=True)); T = daily(t, prices, days); got = t[t.ticker == "SPCX"]
        for k in (B if rank in (1.0, .5) else ["plain"]):
            row(nm, T, recent(t), k)
        key = lambda z: set(zip(z.day, z.ticker, z.rule)); lost = base[[u not in key(t) for u in zip(base.day, base.ticker, base.rule)]]
        print(f"    SPCX taken {len(got)} of {len(sp)} ({got.pct.sum() * 100:+,.0f}); pushed out {len(lost)} book trades ({lost.pct.sum() * 100:+,.0f}): "
              + ", ".join(f"{u.day:%m-%d} {u.ticker} {u.pct * 100:+.0f}" for u in lost.itertuples()))
        if rank == 1.0:
            keep, keep_t = T, t
    own = sp.groupby("day").pct.sum().mul(100).reindex(days).fillna(0); four = B.add(own, axis=0); row("SPCX on a 4th slot (up to $40k)", four, recent(base) + len(sp), "plain")
    b, s = B.plain[rec], own[rec]; both = s != 0
    print(f"\ndaily correlation since Jun 23: all days {b.corr(s):+.2f}, on SPCX's {both.sum()} trade days {b[both].corr(s[both]):+.2f}; book on those days {b[both].sum():+,.0f}")
    m = pd.DataFrame({"book": B.plain, "with SPCX": keep.plain, "book, both sizings": B.both, "with SPCX, both sizings": keep.both})[rec].resample("M").sum().round(0)
    m.index = m.index.strftime("%b"); print("\n" + m.T.to_string())
    print("\ntrades a day since Jun 23: book " + str(base[base.day >= FIRST].groupby("day").size().value_counts().sort_index().to_dict()) + ", with SPCX " + str(keep_t[keep_t.day >= FIRST].groupby("day").size().value_counts().sort_index().to_dict()))
    half = own * .5 + 0; print(f"if SPCX made $0 a trade before costs from here, it would cost about ${15 * len(sp) / rec.sum() * 252:,.0f} a year; at half its past average {half[rec].sum() / rec.sum() * 252:+,.0f}, at its past average {own[rec].sum() / rec.sum() * 252:+,.0f}")


if __name__ == "__main__":
    main()
