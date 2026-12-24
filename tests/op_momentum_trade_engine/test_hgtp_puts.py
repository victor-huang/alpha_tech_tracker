"""The puts study (analysis_scripts/hgtp_puts.py), without downloads."""

from datetime import date, datetime
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts import hgtp_puts as study

DAY = date(2026, 2, 5)  # a Thursday: the next day's expiry is too close
EXPIRY = date(2026, 2, 13)


def _minute(clock):
    return datetime.combine(DAY, datetime.strptime(clock, "%H:%M").time())


def _value(clock, strike):
    t = _minute(clock)
    return study.put_value(100.0 if t < _minute("15:00") else 90.0, strike, study._years(t, EXPIRY), 1.0)[0]


class _Bars:
    """The stock stays at 100 and falls to 90 at 15:00; puts trade at a volatility of 1 at the given minutes."""

    def __init__(self, prints):
        self.prints = prints

    def stock(self, ticker, day):
        times = pd.date_range(_minute("09:30"), _minute("15:59"), freq="min")
        return pd.DataFrame({"time": times, "close": [100.0 if t < _minute("15:00") else 90.0 for t in times]})

    def options(self, ticker, day, expiry, price):
        rows = []
        for clock, strike in self.prints:
            t = _minute(clock)
            value = _value(clock, strike)
            rows.append((study.symbol(ticker, expiry, strike), t, value, value, 1))
        return pd.DataFrame(rows, columns=["symbol", "time", "open", "close", "volume"])


def _trade(prints, **more):
    row = dict(ticker="BE", day=DAY, entry_bar=5, exit_bar=77, reason="close")
    return study.trade_put(SimpleNamespace(**dict(row, **more)), _Bars(prints), 10_000)


def test_put_value_and_volatility():
    years, z = 8 / 365, np.linspace(-8, 8, 200_001)
    ends = 100 * np.exp((study.RATE - 0.5) * years + np.sqrt(years) * z)
    expected = np.trapz(np.maximum(107 - ends, 0) * np.exp(-z ** 2 / 2), z) / np.sqrt(2 * np.pi)
    price, delta = study.put_value(100, 107, years, 1.0)
    assert price == pytest.approx(expected * np.exp(-study.RATE * years), abs=1e-4)
    assert delta == pytest.approx((study.put_value(99.99, 107, years, 1.0)[0] - price) / 0.01, abs=1e-3)
    assert study.implied_vol(price, 100, 107, years) == pytest.approx(1.0, abs=1e-6)
    assert study.implied_vol(6.8, 100, 107, years) is None


def test_expiries():
    assert study.expiries(DAY)[:2] == [date(2026, 2, 13), date(2026, 2, 20)]
    assert study.expiries(date(2026, 3, 30))[0] == date(2026, 4, 2)  # Good Friday
    assert study.expiries(date(2026, 2, 4))[0] == date(2026, 2, 6)


def test_a_put_bought_at_the_entry_and_sold_near_the_close():
    t = _trade([("09:50", 107), ("10:03", 107), ("10:04", 101), ("15:20", 107), ("15:52", 107)])
    assert (t["status"], t["strike"], t["contracts"]) == ("traded", 107, 2)
    assert t["premium"] == pytest.approx(_value("10:03", 107))
    assert t["sold_low"] == t["sold_model"] == pytest.approx(_value("15:52", 107))
    flat = study.put_usd(pd.Series(dict(contracts=2, premium=10.0, sold_low=12.0)), 10, "low")
    assert flat == pytest.approx(2 * (1200 * 0.95 - 1000 * 1.05 - 0.10))


def test_without_a_print_at_the_exit_there_are_two_values():
    t = _trade([("10:03", 107)])
    assert t["sold_low"] == 17 and t["sold_model"] == pytest.approx(_value("15:55", 107)) and t["sold_model"] > 17.5


def test_a_stop_sells_at_the_first_print_after_it():
    t = _trade([("10:03", 107), ("12:01", 107), ("15:55", 107)], reason="stop", exit_bar=29)  # 12:00
    assert t["sold_print"] == pytest.approx(_value("12:01", 107))


@pytest.mark.parametrize("prints", [[("09:59", 107)], [("10:10", 107)], [("10:03", 200)]])
def test_no_put_without_a_print_in_the_ten_minutes_after_the_entry(prints):
    assert _trade(prints)["status"] == "no print at the entry"


def test_what_a_trade_may_see_does_not_include_the_exit():
    a, b = _trade([("10:03", 107)]), _trade([("10:03", 107), ("15:55", 107), ("15:56", 109)])
    assert (a["strike"], a["vol"], a["contracts"]) == (b["strike"], b["vol"], b["contracts"])
