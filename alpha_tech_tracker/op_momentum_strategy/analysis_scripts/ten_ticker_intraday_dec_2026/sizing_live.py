"""Adding to open trades by the number of trades in the day, under the planned live settings (doc section 22).

The book is hgtp_replay.run_book at the live settings: the config's ranks, restricted shorts skipped, no stop check after
15:45. Added money goes in at a 5-min close, pays the study's cost and leaves with the trade; it is not added to a short
that is under the short-sale restriction by then.
  idle      two-trade days: the unused $10k split over the open trades, at 10:00 when MRNA (the only later rule) is not in
            its MA-up stage, else at 10:30
  double    three-trade days: $10k more in each open trade when the third one fires
  double*   the same, but nothing added when the third trade comes at 10:30
  2nd x2    the day's second trade at $20k from its entry; "max" = a third signal is then skipped (never over $30k)
Whole shares: each slot and each addition rounded down to shares at the price of the day.
--lab-settings reruns the study's looser settings (the book of section 19.4).
Run from the repo root (selectors.py in op_momentum_strategy/ hides Python's own module there).
usage: sizing_live.py [--config FILE] [--end 2026-12-22] [--lab-settings] [--out DAYS.csv]"""
import argparse
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import hgtp_replay as h  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import short_sale_restricted  # noqa: E402

AT_1000, AT_1030 = 5, 11
SLOT, CAPITAL = 10_000, 30_000
VERSIONS = ("book", "idle", "double", "double*", "idle+double", "idle+double*", "2nd x2", "2nd x2 max", "all x2")


class Prices:
    """Each ticker's session bars by bar number, and what the short-sale check needs."""

    def __init__(self, tickers, end):
        lab = h._lab(end)
        self.bars, self.context = {}, {}
        for ticker in tickers:
            sessions = lab.load(ticker, full_only=False)
            self.bars[ticker] = {day: {h._bar_number(t): b for t, b in h._by_time(x).items()} for day, x in sessions.items()}
            self.context[ticker] = h.context_table(h.daily_bars(sessions))

    def addition(self, trade, bar, usd):
        """(P&L with fractions, P&L in whole shares) of usd added at this bar's close; None when it can't be added."""
        bars = self.bars[trade.ticker][trade.day]
        if trade.exit_bar <= bar or bar not in bars:
            return None
        if trade.side == -1 and self.restricted_shorts_skipped:
            row = self.context[trade.ticker].loc[trade.day]
            low = min(b["low"] for n, b in bars.items() if n <= bar)
            if short_sale_restricted(low, row.prior_close, row.prior_low, row.close_before_prior):
                return None
        price = bars[bar]["close"]
        pct = trade.side * (bars[trade.exit_bar]["close"] / price - 1) * 100 - max(0.15, 1 / bars[0]["open"] + 0.05)
        traded = price * trade.entry / bars[trade.entry_bar]["close"]  # undo later splits
        return usd * pct / 100, usd // traded * traded * pct / 100


def add(prices, trades, bar, usd_each=None, usd_split=None):
    """P&L of the additions at this bar, and how many trades got one."""
    able = [t for t in trades if prices.addition(t, bar, 1) is not None]
    if not able:
        return 0.0, 0.0, 0
    each = usd_each or usd_split / len(able)
    done = [prices.addition(t, bar, each) for t in able]
    return sum(d[0] for d in done), sum(d[1] for d in done), len(able)


def table(pnl):
    equity, months = pnl.cumsum(), pnl.resample("M").sum()
    return pd.DataFrame({
        "total": pnl.sum(), "change": pnl.sum() - pnl.book.sum(),
        "drawdown %": (equity - equity.cummax()).min() / CAPITAL * 100, "worst day": pnl.min(),
        "sharpe": pnl.mean() / pnl.std() * 252 ** 0.5, "months up": (months > 0).sum()}).round(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(h.CONFIG))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 12, 22))
    parser.add_argument("--lab-settings", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()
    config = h.load_config(args.config)
    book = h.run_book(config, date(2020, 1, 1), args.end, args.lab_settings)
    book = book[book.taken]
    prices = Prices(config.tickers, args.end)
    prices.restricted_shorts_skipped = not args.lab_settings
    mrna_up = prices.context["MRNA"].stage == 1

    exact, whole, events = {}, {}, []
    for day, x in book.groupby("day"):
        trades = list(x.sort_values(["entry_bar", "score"], ascending=[True, False], kind="stable").itertuples())
        base = x.pct.sum() * SLOT / 100
        base_whole = sum(SLOT // t.entry * t.entry * t.pct / 100 for t in trades)
        idle = double = (0.0, 0.0, 0)
        bar = max(t.entry_bar for t in trades)
        if len(trades) == 2:
            bar = AT_1030 if mrna_up[day] else AT_1000
            idle = add(prices, trades, bar, usd_split=SLOT)
        elif len(trades) == 3:
            double = add(prices, trades, bar, usd_each=SLOT)
        early = double if bar < AT_1030 else (0.0, 0.0, 0)
        usd = [(t.pct * SLOT / 100, SLOT // t.entry * t.entry * t.pct / 100) for t in trades]
        for out, b, k in ((exact, base, 0), (whole, base_whole, 1)):
            second = usd[1][k] if len(trades) > 1 else 0.0
            third = usd[2][k] if len(trades) > 2 else 0.0
            out[day] = dict(zip(VERSIONS, (b, b + idle[k], b + double[k], b + early[k], b + idle[k] + double[k],
                                           b + idle[k] + early[k], b + second, b + second - third, 2 * b)))
        events.append(dict(day=day, trades=len(trades), bar=bar, base=base, extra=idle[0] + double[0],
                           added_to=idle[2] + double[2]))
    exact, whole, events = pd.DataFrame(exact).T, pd.DataFrame(whole).T, pd.DataFrame(events)
    by_year = events.day.dt.year

    print(f"{len(book)} trades, {len(events)} days, to {args.end}")
    print(book.assign(n=book.groupby("day").pct.transform("size")).groupby("n").pct.agg(
        trades="size", win=lambda s: (s > 0).mean() * 100,
        usd_a_trade=lambda s: s.mean() * 100, total=lambda s: s.sum() * 100).round(1).to_string())
    alone = book[book.groupby("day").pct.transform("size") == 1]
    by_rule = alone.groupby(["ticker", "rule"]).pct.agg(["size", "mean"]) * [1, 100]
    print("\none-trade days by rule\n" + by_rule.round(0).to_string())
    print("\n$10k a slot\n" + table(exact).to_string())
    print("\nwhole shares\n" + table(whole).to_string())
    print("\nby year\n" + exact.groupby(exact.index.year).sum().round(0).to_string())
    print("\n2026 by month\n" + exact[exact.index.year == 2026].resample("M").sum().round(0).to_string())
    for n, name in ((2, "idle"), (3, "double")):
        e = events[events.trades == n]
        print(f"\n{name}: {len(e)} days, {(e.added_to == 0).sum()} with nothing added, {e.extra.mean():+.0f} a day (std err "
              f"{e.extra.std() / len(e) ** 0.5:.0f}), {(e.extra > 0).mean():.0%} up, best {e.extra.max():+.0f}, worst "
              f"{e.extra.min():+.0f}, best 10 days {e.extra.nlargest(10).sum():+,.0f}, additions {e.added_to.sum()} of {n * len(e)}")
        print(e.groupby("bar").extra.agg(["size", "mean", "sum"]).round(0).to_string())
        print(e.groupby(by_year).extra.agg(["size", "sum"]).round(0).to_string())
        print((e.base + e.extra).groupby(e.day).sum().nsmallest(3).round(0).to_string())
    if args.out:
        exact.round(2).to_csv(args.out, index_label="day")


if __name__ == "__main__":
    main()
