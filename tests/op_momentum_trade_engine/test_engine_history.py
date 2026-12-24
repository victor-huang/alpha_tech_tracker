"""strategies/history.py: months of split-adjusted bars before today, today's from the live feed. No request is sent."""
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

from alpha_tech_tracker.op_momentum_strategy.strategies import history
from alpha_tech_tracker.op_momentum_strategy.strategies.history import AlpacaBars, HistoryClient
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET
from alpha_tech_tracker.trade_api.tradestation.market_data_client import WARMUP_FAILED

TODAY = date(2026, 12, 22)
START = ET.localize(datetime(2026, 9, 1, 16))


def _at(day, clock):
    return ET.localize(datetime.combine(date.fromisoformat(day), datetime.strptime(clock, "%H:%M").time()))


def _bars(*stamps, price=10.0):
    return pd.DataFrame({c: price for c in history.COLUMNS}, index=pd.DatetimeIndex(stamps).tz_convert(ET))


OLD = _bars(_at("2026-12-18", "15:55"), _at("2026-12-21", "09:30"), _at("2026-12-21", "15:55"))
WHOLE = _bars(*[_at("2026-12-21", "09:30") + timedelta(minutes=5 * i) for i in range(78)])


class Source:
    def __init__(self, **frames):
        self.frames, self.asked, self.fails = frames, [], 0

    def _answer(self, tickers, answer):
        self.asked.append(tuple(tickers))
        if self.fails:
            self.fails -= 1
            raise ConnectionError("no")
        return answer

    def five_minutes(self, tickers, start, end):
        return self._answer(tickers, {t: self.frames[t] for t in tickers if t in self.frames})

    def closes(self, tickers, day):
        return self._answer(tickers, {t: 10.0 for t in tickers})


@pytest.fixture
def client(tmp_path, mocker):
    def make(source, now="09:00", live=None):
        feed = mocker.Mock(**{"warmup.return_value": live or {}})
        return HistoryClient(feed, source, tmp_path / "bars", now=lambda: _at("2026-12-22", now), sleep=lambda s: None)
    return make


def test_before_the_open_the_live_feed_is_not_asked(client):
    c = client(Source(AA=OLD))
    got = c.warmup(["AA"], START, _at("2026-12-21", "16:00"))
    pd.testing.assert_frame_equal(got["AA"], OLD)
    c.live.warmup.assert_not_called()


def test_today_s_bars_come_from_the_live_feed(client):
    today = _bars(_at("2026-12-21", "15:55"), _at("2026-12-22", "09:30"), price=11.0)
    c = client(Source(AA=OLD, BB=OLD), "09:40", {"AA": today, "BB": today[:0]})
    got = c.warmup(["AA", "BB"], START, _at("2026-12-22", "09:40"))
    assert list(got["AA"].Close) == [10.0, 10.0, 10.0, 11.0] and len(got["BB"]) == 3
    assert c.live.warmup.call_args[0][1:] == (_at("2026-12-22", "00:00"), _at("2026-12-22", "09:40"))


def test_the_live_feed_s_refusal_of_recent_data_reaches_the_bar_feed(client):
    c = client(Source(AA=OLD), "09:40")
    c.live.warmup.side_effect = ValueError("subscription does not permit querying recent SIP data")
    with pytest.raises(ValueError, match="recent"):
        c.warmup(["AA"], START, _at("2026-12-22", "09:40"))


@pytest.mark.parametrize("got,keeps", [(WHOLE, True), (WHOLE[8:], False), (WHOLE[7:], True), (WHOLE[:-1], False),
                                       (OLD, False), (OLD[:0], False)])
def test_only_a_whole_last_session_is_kept(client, got, keeps):
    client(Source(AA=got)).warmup(["AA"], START, _at("2026-12-21", "16:00"))
    source = Source(AA=got)
    client(source).warmup(["AA"], START, _at("2026-12-21", "16:00"))
    assert (not source.asked) == keeps


def test_a_restart_on_the_same_day_asks_for_nothing_again(client):
    client(Source(AA=WHOLE)).warmup(["AA"], START, _at("2026-12-21", "16:00"))
    again = Source(BB=OLD)
    got = client(again).warmup(["AA", "BB"], START + timedelta(hours=1), _at("2026-12-21", "16:00"))
    assert again.asked == [("BB",)]
    pd.testing.assert_frame_equal(got["AA"], WHOLE, check_freq=False, check_names=False)


def test_but_the_next_day_does(client, tmp_path):
    client(Source(AA=WHOLE)).warmup(["AA"], START, _at("2026-12-21", "16:00"))
    source = Source(AA=OLD)
    c = client(source)
    c.now = lambda: _at("2026-12-23", "09:00")
    c.warmup(["AA"], START, _at("2026-12-22", "16:00"))
    assert source.asked == [("AA",)]


@pytest.mark.parametrize("start,text", [(START - timedelta(days=1), None), (START, "broken"), (START, "")])
def test_nor_when_it_does_not_go_back_far_enough_or_is_broken(client, tmp_path, start, text):
    client(Source(AA=WHOLE)).warmup(["AA"], START, _at("2026-12-21", "16:00"))
    if text is not None:
        (tmp_path / "bars" / "AA.csv").write_text(text)
    source = Source(AA=OLD)
    assert len(client(source).warmup(["AA"], start, _at("2026-12-21", "16:00"))["AA"]) == 3 and source.asked


def test_a_request_that_fails_is_sent_again(client):
    source = Source(AA=OLD)
    source.fails = 4
    assert len(client(source).warmup(["AA"], START, _at("2026-12-21", "16:00"))["AA"]) == 3


def test_an_error_s_text_is_not_logged(client, caplog, mocker):
    source = Source()
    mocker.patch.object(source, "five_minutes", side_effect=ValueError("the key"))
    client(source).warmup(["AA"], START, _at("2026-12-21", "16:00"))
    assert "ValueError" in caplog.text and "the key" not in caplog.text


def test_without_any_history_the_ticker_is_marked_also_with_bars_of_today(client):
    source, today = Source(AA=OLD), _bars(_at("2026-12-22", "09:30"))
    source.fails = 5
    got = client(source, "09:40", {"AA": today}).warmup(["AA"], START, _at("2026-12-22", "09:40"))["AA"]
    assert got.attrs[WARMUP_FAILED] and len(got) == 1


def test_a_failed_live_history_is_marked(client):
    failed = OLD[:0].copy()
    failed.attrs[WARMUP_FAILED] = True
    got = client(Source(AA=OLD), "09:40", {"AA": failed}).warmup(["AA"], START, _at("2026-12-22", "09:40"))["AA"]
    assert got.attrs[WARMUP_FAILED] and len(got) == 3


def test_the_rest_is_the_live_feed_s(client):
    c = client(Source())
    assert c.fetch_bars(["AA"], 1, 2) is c.live.fetch_bars.return_value
    c.subscribe_bars(len, "AA", "BB")
    c.live.subscribe_bars.assert_called_once_with(len, "AA", "BB")
    for name in ("start", "reconnect", "stop"):
        getattr(c, name)()
        getattr(c.live, name).assert_called_once_with()


class TestAlpaca:
    @pytest.fixture
    def sent(self, mocker):
        sdk = mocker.patch.object(history, "StockHistoricalDataClient").return_value
        stamps = pd.DatetimeIndex(["2026-12-21 14:25", "2026-12-21 14:30", "2026-12-21 20:55", "2026-12-21 21:00"], tz="UTC")
        frame = pd.DataFrame({c.lower(): 5.0 for c in history.COLUMNS + ["Vwap"]}, index=stamps)
        sdk.get_stock_bars.return_value.df = pd.concat({"AA": frame}, names=["symbol", "timestamp"])
        return sdk.get_stock_bars

    def test_split_adjusted_bars_of_all_exchanges_in_the_session(self, sent):
        got = AlpacaBars("k", "s").five_minutes(["AA", "BB"], START, _at("2026-12-22", "00:00"))
        assert list(got) == ["AA"] and [f"{t:%H:%M}" for t in got["AA"].index] == ["09:30", "15:55"]
        request = sent.call_args[0][0]
        assert (request.adjustment.value, request.feed.value) == ("split", "sip")

    def test_small_requests_one_ticker_each(self, sent):
        """All at once takes more memory than the server has."""
        end = _at("2026-12-22", "00:00")
        got = AlpacaBars("k", "s").five_minutes(["AA", "BB"], end - timedelta(days=80), end)
        asked = [(r.symbol_or_symbols, r.start, r.end) for r in (call[0][0] for call in sent.call_args_list)]
        assert [a[0] for a in asked] == [["AA"]] * 3 + [["BB"]] * 3
        assert asked[0][2] == asked[1][1] and asked[1][2] == asked[2][1] and max(b - a for _, a, b in asked) == timedelta(days=35)
        assert len(got["AA"]) == 2  # a bar two requests gave counts once

    def test_the_closes_of_that_day_only(self, sent):
        assert AlpacaBars("k", "s").closes(["AA", "BB"], date(2026, 12, 21)) == {"AA": 5.0}
        assert AlpacaBars("k", "s").closes(["AA"], date(2026, 12, 18)) == {}

    def test_no_bars_at_all(self, sent):
        sent.return_value.df = pd.DataFrame()
        assert AlpacaBars("k", "s").five_minutes(["AA"], START, _at("2026-12-22", "00:00")) == {}

    @pytest.mark.parametrize("key", ["", "  ", "a b", None])
    def test_a_key_that_is_none(self, key, monkeypatch):
        monkeypatch.delenv("ALPACA_API_KEY", raising=False)
        with pytest.raises(ValueError, match="missing or have a space") as raised:
            AlpacaBars(key, "s")
        assert "a b" not in str(raised.value)

    def test_a_line_break_at_the_end_of_a_key_is_dropped(self, mocker):
        sdk = mocker.patch.object(history, "StockHistoricalDataClient")
        AlpacaBars("k\n", " s ")
        assert sdk.call_args[0] == ("k", "s")

    def test_requests_have_a_time_limit(self):
        bars, seen = AlpacaBars("k", "s"), {}
        inner = history._with_timeout(lambda *a, **k: seen.update(k))
        inner("GET", "url")
        assert seen["timeout"] == history.REQUEST_SECONDS and bars._client._session.request.__name__ == "timed"
