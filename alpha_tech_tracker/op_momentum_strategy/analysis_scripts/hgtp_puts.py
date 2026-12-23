"""Research step R3 of the high-growth ticker patterns: do puts pay for the shorts a short-sale restriction forbids?

Trades: the restricted shorts the book would have taken if they were allowed (live settings, $30k capital, 3 slots), since
2024-02-05, where Alpaca's option history begins. Stock side: the ledger's own entry and exit.

The put (fixed before the first run, 2026-12-23; the plan's "Puts instead of restricted shorts"):
  expiry    the nearest Friday (or the Thursday before a holiday) at least 2 days out with puts traded by 10 minutes after the entry
  strike    delta nearest 0.7 among strikes with a print in the 10 minutes from the entry; delta 0.55-0.85, else no trade.
            The volatility behind it: the median of the puts' prints from the open to 5 minutes after the entry (the live
            engine would see quotes at the entry; Alpaca has no quote history, only trades)
  size      slot / (100 x price x delta) contracts, rounded, at least 1; none when one stands for more than 1.5 slots
  entry     the first print from the entry on, within 10 minutes
  exit      the rule's own exit on the stock: at a stop the first print within 10 minutes; at the close (sold at 15:55) the
            print nearest 15:55 from 15:45 to 15:59. Without one, two values: what the put is worth exercised at the stock's price then (too
            low: it leaves out the time value), and a model's price at the volatility of the entry (an estimate; the exits
            that do have a print are 0.99 of it on average)
  cost      prints count as the mid; half the spread is paid on each side. $0.05 a contract and side in fees

Passes (plan, R3): makes money at a 10% spread, also without its two best trades. If fewer than two thirds of the trades
that fit the slot have a print to enter on, the history is too thin to judge. The model's price was added after the first run, when half of the puts had
no print at the exit; the answer has to be the same with both values.

usage: hgtp_puts.py [--capital 30000] [--cache DIR] [--out CSV]   (needs ALPACA_API_KEY / ALPACA_SECRET_KEY the first time;
only reads market data)"""
import argparse
import os
import sys
from datetime import datetime, time, timedelta
from math import erf, exp, log, sqrt
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_crash_pause as book  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import RESTRICTED  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import previous_trading_day  # noqa: E402

FIRST_DAY = pd.Timestamp("2024-02-05")
ET = "America/New_York"
DELTA, DELTA_RANGE = 0.7, (0.55, 0.85)
ENTRY_WAIT, EXIT_WAIT = timedelta(minutes=10), timedelta(minutes=10)
SPREADS = (0, 2.5, 5, 7.5, 10, 12)
FEE = 0.05
RATE = 0.045


def _cdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def put_value(stock, strike, years, vol):
    """(price, delta as a positive number) of a put, Black-Scholes."""
    d1 = (log(stock / strike) + (RATE + vol ** 2 / 2) * years) / (vol * sqrt(years))
    d2 = d1 - vol * sqrt(years)
    return strike * exp(-RATE * years) * _cdf(-d2) - stock * _cdf(-d1), _cdf(-d1)


def implied_vol(price, stock, strike, years):
    """None when the price holds (almost) no time value."""
    low, high = 0.05, 8.0
    if not put_value(stock, strike, years, low)[0] + 0.005 < price < put_value(stock, strike, years, high)[0]:
        return None
    for _ in range(50):
        mid = (low + high) / 2
        low, high = (mid, high) if put_value(stock, strike, years, mid)[0] < price else (low, mid)
    return (low + high) / 2


def expiries(day):
    """The Fridays from 2 days on, six weeks ahead; the last trading day before when it is a holiday."""
    out = []
    for k in range(2, 45):
        friday = day + timedelta(days=k)
        if friday.weekday() == 4:
            last = previous_trading_day(friday + timedelta(days=1))
            out.append(last)
    return [e for e in out if (e - day).days >= 2]


def strikes(price):
    step = 0.5 if price < 60 else 1 if price < 150 else 2.5 if price < 300 else 5 if price < 1000 else 10
    return [round(k * step, 2) for k in range(int(price * 0.95 / step), int(price * 1.45 / step) + 1)]


def symbol(ticker, expiry, strike):
    return f"{ticker}{expiry:%y%m%d}P{int(round(strike * 1000)):08d}"


class Bars:
    """Minute bars of a day from Alpaca, kept on disk."""

    def __init__(self, cache):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)

    def _get(self, name, fetch):
        path = self.cache / f"{name}.pkl"
        if not path.exists():
            frame = fetch()
            part = path.with_suffix(".tmp")
            frame.to_pickle(part)
            part.replace(path)
        return pd.read_pickle(path)

    @staticmethod
    def _window(day):
        return dict(start=pd.Timestamp(datetime.combine(day, time(9, 30)), tz=ET).to_pydatetime(),
                    end=pd.Timestamp(datetime.combine(day, time(16, 0)), tz=ET).to_pydatetime())

    @staticmethod
    def _frame(data):
        rows = [(s, pd.Timestamp(b.timestamp).tz_convert(ET).tz_localize(None), b.open, b.close, b.volume)
                for s, bars in data.items() for b in bars]
        return pd.DataFrame(rows, columns=["symbol", "time", "open", "close", "volume"])

    def options(self, ticker, day, expiry, price):
        def fetch():
            from alpaca.data.historical import OptionHistoricalDataClient
            from alpaca.data.requests import OptionBarsRequest
            from alpaca.data.timeframe import TimeFrame
            client = OptionHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
            names = [symbol(ticker, expiry, k) for k in strikes(price)]
            data = {}
            for i in range(0, len(names), 100):
                data.update(client.get_option_bars(OptionBarsRequest(
                    symbol_or_symbols=names[i:i + 100], timeframe=TimeFrame.Minute, **self._window(day))).data)
            return self._frame(data)
        return self._get(f"{ticker}_{day}_{expiry}", fetch)

    def stock(self, ticker, day):
        def fetch():
            from alpaca.data.enums import DataFeed
            from alpaca.data.historical import StockHistoricalDataClient
            from alpaca.data.requests import StockBarsRequest
            from alpaca.data.timeframe import TimeFrame
            client = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
            return self._frame(client.get_stock_bars(StockBarsRequest(
                symbol_or_symbols=ticker, timeframe=TimeFrame.Minute, feed=DataFeed.SIP, **self._window(day))).data)
        return self._get(f"{ticker}_{day}_stock", fetch)


def restricted_shorts():
    """The restricted shorts the book would take, had they been allowed, with the stock's raw entry and exit."""
    candidates = book.load_book()
    was = {id(c): c.refused for c in candidates}
    for c in candidates:
        if c.refused == RESTRICTED:
            c.refused = None
    qqq, _ = book.load_qqq()
    days, rows = {}, []
    for c in candidates:
        days.setdefault(c.day, []).append(c)
    for day, today in days.items():
        for c, usd, k, reason in book.simulate_day(today, book.book_chooser(), qqq[day]):
            if was[id(c)] == RESTRICTED and day >= FIRST_DAY:
                rows.append(dict(day=day.date(), ticker=c.ticker, rule=c.signal.spec.rule, entry_bar=c.bar, exit_bar=k,
                                 reason=reason, stock_usd=usd, adjusted=c.price))
    return pd.DataFrame(rows)


def _years(when, expiry):
    return (datetime.combine(expiry, time(16, 0)) - when).total_seconds() / 86400 / 365


def _bar_end(day, k):
    return datetime.combine(day, time(9, 30)) + timedelta(minutes=5 * (k + 1))


def _at(frame, when):
    """The last close of a minute that had ended by then."""
    done = frame[frame.time + timedelta(minutes=1) <= when]
    return float(done.close.iloc[-1]) if len(done) else np.nan


def choose(options, stock, expiry, entry):
    """(strike, delta, volatility) of the put, or None."""
    vols = []
    for r in options[options.time <= entry + timedelta(minutes=5)].itertuples():
        price = _at(stock, r.time + timedelta(minutes=1))
        vol = implied_vol(r.close, price, r.strike, _years(r.time, expiry)) if price == price else None
        if vol is not None:
            vols.append(vol)
    if not vols:
        return None
    vol, price = float(np.median(vols)), _at(stock, entry)
    soon = options[(options.time >= entry) & (options.time < entry + ENTRY_WAIT)]
    found = [(k, put_value(price, k, _years(entry, expiry), vol)[1]) for k in sorted(soon.strike.unique())]
    found = [(k, d) for k, d in found if DELTA_RANGE[0] <= d <= DELTA_RANGE[1]]
    return min(found, key=lambda x: abs(x[1] - DELTA)) + (vol,) if found else None


def trade_put(row, bars, slot):
    """What the put did, or why there was none."""
    day, entry, stopped = row.day, _bar_end(row.day, row.entry_bar), row.reason == "stop"
    stock = bars.stock(row.ticker, day)
    price = _at(stock, entry)
    if price != price:
        return dict(status="no stock bars")
    if 100 * price * DELTA > 1.5 * slot:
        return dict(status="too large for a slot", price=price)
    for expiry in expiries(day):
        options = bars.options(row.ticker, day, expiry, price)
        if (options.time < entry + ENTRY_WAIT).any():
            break
    else:
        return dict(status="no print at the entry", price=price)
    options = options.assign(strike=options.symbol.str[-8:].astype(int) / 1000)
    chosen = choose(options, stock, expiry, entry)
    if chosen is None:
        return dict(status="no print at the entry", price=price, expiry=expiry, prints=len(options))
    strike, delta, vol = chosen
    contracts = max(1, int(np.rint(slot / (100 * price * delta))))
    if 100 * price * delta > 1.5 * slot:
        return dict(status="too large for a slot", price=price)
    own = options[options.strike == strike]
    first = own[own.time >= entry].iloc[0]
    if stopped:
        out = _bar_end(day, row.exit_bar)
        later = own[(own.time >= out) & (own.time < out + EXIT_WAIT)]
        last = later.iloc[0].open if len(later) else None
    else:
        out = datetime.combine(day, time(15, 55))
        near = own[(own.time >= datetime.combine(day, time(15, 45))) & (own.time < datetime.combine(day, time(15, 59)))]
        last = near.loc[(near.time - out).abs().idxmin()].close if len(near) else None
    exit_stock = _at(stock, out)
    intrinsic = max(strike - exit_stock, 0.0)
    return dict(status="traded", price=price, expiry=expiry, strike=strike, delta=delta, vol=vol, contracts=contracts,
                premium=first.open, exit_stock=exit_stock, sold_print=last,
                sold_low=intrinsic if last is None else last,
                sold_model=max(intrinsic, put_value(exit_stock, strike, _years(out, expiry), vol)[0]) if last is None else last,
                exposure=contracts * 100 * price * delta)


def put_usd(t, spread, bound):
    half = spread / 200
    return t.contracts * (100 * (t[f"sold_{bound}"] * (1 - half) - t.premium * (1 + half)) - 2 * FEE)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--capital", type=float, default=30_000)
    parser.add_argument("--cache", default=str(ROOT / "logs" / "hgtp_puts"))
    parser.add_argument("--out")
    args = parser.parse_args()
    slot, bars = args.capital / book.SLOTS, Bars(args.cache)
    shorts = restricted_shorts()
    print(f"{len(shorts)} restricted shorts since {FIRST_DAY.date()}, as shorts ${shorts.stock_usd.sum():+,.0f}; "
          f"by ticker {shorts.ticker.value_counts().to_dict()}")
    all_ = pd.concat([shorts, pd.DataFrame([trade_put(r, bars, slot) for r in shorts.itertuples()])], axis=1)
    print(all_.groupby("status").stock_usd.agg(["size", "sum"]).round(0).to_string())
    t = all_[all_.status == "traded"].copy()
    fit = (all_.status != "too large for a slot").sum()
    print(f"\n{len(t)} of {fit} that fit have a put ({len(t) / fit:.0%}); {t.sold_print.notna().sum()} with a print at the exit; "
          f"median delta {t.delta.median():.2f}, "
          f"premium ${(t.premium * 100 * t.contracts).median():,.0f}, exposure {(t.exposure / slot).median():.2f} slots")
    for bound, s in [(b, s) for b in ("low", "model") for s in SPREADS]:
        usd = t.apply(put_usd, axis=1, spread=s, bound=bound)
        t[f"usd_{bound}_{s}"] = usd
        print(f"exits at {bound:5}, spread {s:4}%: puts ${usd.sum():+8,.0f}, a trade ${usd.mean():+6,.0f}, won {(usd > 0).mean():.0%}, "
              f"without the two best ${usd.sum() - usd.nlargest(2).sum():+8,.0f}, worst ${usd.min():+,.0f}")
    print(f"the same trades as shorts ${t.stock_usd.sum():+,.0f}")
    print(t.assign(year=[d.year for d in t.day]).groupby("year")[["stock_usd", "usd_low_10", "usd_model_10"]].agg(["size", "sum"])
          .round(0).to_string())
    if args.out:
        t.combine_first(all_).to_csv(args.out, index=False)


if __name__ == "__main__":
    main()
