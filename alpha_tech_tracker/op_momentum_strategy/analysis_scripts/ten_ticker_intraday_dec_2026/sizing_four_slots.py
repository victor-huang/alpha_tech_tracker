"""Where does extra money go with four slots: the book's three plus the slot shared by SPCX, FTNT and MPC (fourth_slot.py)?
Today's plan (sizing_live.py): on days with two book trades the idle $10k is split over them once no other rule can fire (10:00, or 10:30 when
MRNA may still trade); on days with three, $10k more goes into each when the third one fires.  Here: what $10k added earns by situation, then
whole plans by P&L, drawdown, Sharpe and money used.  Added money pays the ticker's cost again and leaves with the trade; nothing is added
to a restricted short.  $10k a slot, not compounded.  Run from the repo root.  usage: sizing_four_slots.py [--end 2026-12-24]"""
import argparse
import sys
from collections import namedtuple
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_ticker_book import rule_trades  # noqa: E402  (sets the bar history first)
import hgtp_replay as h  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sizing_live as sz  # noqa: E402
from fourth_slot import share  # noqa: E402
from spcx_book import FIRST, fall, spcx_trades  # noqa: E402

COST = {"FTNT": .08, "MPC": .07}  # % a round trip; the others pay the study's cost
Day = namedtuple("Day", "day book slot late")  # book / slot: trades in order of entry; late: MRNA can still fire at 10:30


class Money:
    def __init__(self, prices):
        self.prices, self.memo = prices, {}

    def added(self, t, bar):
        """$ made by $10k added to a trade at this bar's close (its entry when it starts later); None when it can't be added."""
        bar = max(bar, t.entry_bar); key = (t.day, t.ticker, t.rule, bar)
        if key not in self.memo:
            x = self.prices.addition(t, bar, 10_000)
            study = max(.15, 1 / self.prices.bars[t.ticker][t.day][0]["open"] + .05)
            self.memo[key] = None if x is None else x[0] + 100 * (study - COST.get(t.ticker, study))
        return self.memo[key]

    def up(self, t, bar):
        return t.side * (self.prices.bars[t.ticker][t.day][bar]["close"] / self.prices.bars[t.ticker][t.day][t.entry_bar]["close"] - 1) > 0


def third(trades):
    return sorted(t.entry_bar for t in trades)[2]


def decide(d):
    return sz.AT_1030 if d.late else sz.AT_1000


# --- plans: day -> [(trade, bar, $)] added on top of $10k a trade ---
def split(m, trades, bar, usd):
    able = [t for t in trades if t.entry_bar <= bar and m.added(t, bar) is not None]
    return [(t, bar, usd / len(able)) for t in able]


def each(m, trades, bar, usd):
    return [(t, bar, usd) for t in trades if m.added(t, bar) is not None]


def today(m, d, idle=10_000, dbl=10_000, two=0):
    """Sizing by the book's own trades; the slot's trade stays at $10k.  two = extra backup $ a trade on two-trade days."""
    if len(d.book) == 2: return split(m, d.book, decide(d), idle + 2 * two)
    if len(d.book) == 3: return each(m, d.book, third(d.book), dbl)
    return []


def counted(m, d, idle, book_only=False, need_book=0):
    """Sizing by all trades, the slot's included: two = idle $ split, three or more = each doubled."""
    n = d.book + d.slot; to = d.book if book_only else n
    if len(d.book) < need_book: return []
    if len(n) == 2: return split(m, to, decide(d), idle)
    if len(n) >= 3: return each(m, to, third(n), 10_000)
    return []


def empty_slot(m, d, dbl=10_000):
    """Today's plan, and an empty fourth slot's $10k joins the additions."""
    free = 0 if d.slot else 10_000
    if len(d.book) == 2: return split(m, d.book, decide(d), 10_000 + free)
    if len(d.book) == 3: return each(m, d.book, third(d.book), dbl + free / 3)
    return []


def winners(m, d, base):
    """base's money for the day, put only into the trades that are ahead when it is added."""
    x = base(m, d)
    if not x: return []
    keep = [(t, b) for t, b, _ in x if b <= t.entry_bar or m.up(t, b)]
    return [(t, b, sum(u for *_, u in x) / len(keep)) for t, b in keep]


PLANS = {  # name: (uses the slot, plan)
    "A  book only, no additions": (0, None),
    "B  book only, today's plan (idle + double)": (0, today),
    "C  4 slots, no additions": (1, None),
    "D  4 slots, today's plan on the book's trades": (1, today),
    "E  yours: all trades count; 2 = +$20k split, 3+ = x2": (1, lambda m, d: counted(m, d, 20_000)),
    "E1 yours with +$10k split on 2": (1, lambda m, d: counted(m, d, 10_000)),
    "E2 yours, added to the book's trades only": (1, lambda m, d: counted(m, d, 20_000, book_only=True)),
    "E3 yours, only with 2+ book trades": (1, lambda m, d: counted(m, d, 20_000, need_book=2)),
    "F  D + the empty 4th slot's $10k joins in": (1, empty_slot),
    "G  D + backup on 2-trade days too (x2.5)": (1, lambda m, d: today(m, d, 10_000, 10_000, 10_000)),
    "H  D, 2-trade days doubled (x2)": (1, lambda m, d: today(m, d, 20_000, 10_000)),
    "I  D, 3-trade days tripled (x3)": (1, lambda m, d: today(m, d, 10_000, 20_000)),
    "J  D, only into trades that are ahead": (1, lambda m, d: winners(m, d, today)),
    "K  F, only into trades that are ahead": (1, lambda m, d: winners(m, d, empty_slot)),
    "L  every trade x2": (1, lambda m, d: [(t, t.entry_bar, 10_000) for t in d.book + d.slot])}


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 24)); end = ap.parse_args().end
    cfg = h.load_config(h.CONFIG); led = h.run_book(cfg, date(2020, 1, 1), end); led["day"] = pd.to_datetime(led.day); book = led[led.taken]
    slot = share({"SPCX": spcx_trades(end), "FTNT": rule_trades("FTNT-biggap", end, 8), "MPC": rule_trades("MPC", end, 7)}, ["SPCX", "FTNT", "MPC"])
    prices = sz.Prices([*cfg.tickers, "SPCX", "FTNT", "MPC"], end); prices.restricted_shorts_skipped = True; m = Money(prices); stage = prices.context["MRNA"].stage == 1
    rows = lambda x: {d: list(g.sort_values(["entry_bar", "score"], ascending=[True, False], kind="stable").itertuples()) for d, g in x.groupby("day")}
    b, s = rows(book), rows(slot); days = pd.DatetimeIndex([d for d in map(pd.Timestamp, sorted(h._lab(end).load("QQQ", full_only=False))) if d >= pd.Timestamp("2020-01-01")])
    D = [Day(d, b.get(d, []), s.get(d, []), bool(stage.get(d, False))) for d in days]
    per = {"2020-25": days < "2026", "2026": days >= "2026", "since Jun 23": days >= FIRST}

    print("1. what $10k added earns, by the book's trades that day and whether the slot has one: $ per $10k added (additions, t by day)")
    E = []
    for d in D:
        n = d.book + d.slot
        if len(n) < 2: continue
        bar = third(d.book) if len(d.book) == 3 else decide(d)
        for t in n:
            a = m.added(t, bar)
            if a is not None: E.append(dict(day=d.day, n=len(d.book), slot="slot trade too" if d.slot else "slot empty", to="slot's trade" if t in d.slot else "book trade", bar=bar, ahead=bool(m.up(t, max(bar, t.entry_bar))) if bar > t.entry_bar else None, usd=a))
    E = pd.DataFrame(E); E["per"] = np.where(E.day < "2026", "2020-25", "2026")
    def cell(x):
        g = x.groupby("day").usd.mean(); return f"{x.usd.mean():+5.0f} ({len(x)}, {g.mean() / g.std() * len(g) ** .5 if len(g) > 2 else 0:+.1f})"
    for keys in (["n", "slot", "to"], ["n", "to", "ahead"], ["n", "to", "bar"]):
        for k, x in E[E[keys].notna().all(1)].groupby(keys): print("  " + f"{'book trades ' + ', '.join(map(str, k)):58s}" + " | ".join(f"{p} {cell(y)}" for p, y in x.groupby("per")))
        print()
    print("book + slot trades a day:", {p: pd.Series([(len(d.book), len(d.slot)) for d, w in zip(D, per[p]) if w]).value_counts().sort_index().to_dict() for p in ("2020-25", "2026")})

    print("\n2. whole plans"); base = {}
    for name, (use, plan) in PLANS.items():
        pnl, used, add, addusd = [], [], [], []
        for d in D:
            flat = d.book + (d.slot if use else []); x = plan(m, d) if plan else []
            a = sum(m.added(t, bar) * usd / 10_000 for t, bar, usd in x); pnl.append(sum(t.pct for t in flat) * 100 + a); used.append(len(flat) * 10_000 + sum(u for *_, u in x)); add.append(a); addusd.append(sum(u for *_, u in x))
        p, u, a, au = pd.Series(pnl, days), np.array(used), np.array(add), np.array(addusd); base[name] = p
        print(f"{name:54s} peak ${u.max() / 1000:.0f}k | " + " | ".join(f"{k} {p[w].sum():+8,.0f} dd {fall(p[w]):+7,.0f} worst {p[w].min():+6,.0f} sharpe {p[w].mean() / p[w].std() * 252 ** .5:.2f} avg ${u[w].mean() / 1000:4.1f}k" + (f" added {a[w].sum():+7,.0f} = {a[w].sum() / au[w].sum() * 1e4:+4.0f} per $10k" if au[w].sum() else "") for k, w in per.items()))
    print("\nby year"); print(pd.DataFrame(base).resample("Y").sum().round(0).astype(int).set_axis(range(2020, 2027)).T.to_string())
    pd.DataFrame(base).round(2).to_csv("logs/stock_pattern_20261212/sizing_four_slots_days.csv")


if __name__ == "__main__":
    main()
