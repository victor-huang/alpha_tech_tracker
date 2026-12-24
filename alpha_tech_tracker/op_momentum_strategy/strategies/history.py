"""The bars of an engine that needs months of history: the sessions before today from Alpaca (all exchanges, split-adjusted as
of today, kept on the disk for the day), today's bars and the stream from the live market data client."""

import logging
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

from alpha_tech_tracker.op_momentum_strategy.strategies.daily_context import last_sessions
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET, _now_et
from alpha_tech_tracker.trade_api.market_data_client import MarketDataClient
from alpha_tech_tracker.trade_api.tradestation.market_data_client import WARMUP_FAILED

logger = logging.getLogger(__name__)

TRIES, WAIT_SECONDS = 5, 10
REQUEST_SECONDS = 60
COLUMNS = ["Open", "High", "Low", "Close", "Volume"]
CACHE = Path(__file__).resolve().parents[3] / "market_data" / "cache" / "engine_history"


class AlpacaBars:
    """Split-adjusted bars from Alpaca's data API, with the data keys every engine here uses."""

    def __init__(self, api_key=None, secret_key=None):
        self._client = StockHistoricalDataClient(api_key or os.environ.get("ALPACA_API_KEY"),
                                                 secret_key or os.environ.get("ALPACA_SECRET_KEY"))
        self._client._session.request = _with_timeout(self._client._session.request)

    def five_minutes(self, tickers, start: datetime, end: datetime) -> dict:
        """{ticker: regular-hours bars by start time in New York}, without the tickers that have none."""
        bars = self._bars(tickers, start, end, TimeFrame(5, TimeFrameUnit.Minute))
        return {t: frame.between_time("09:30", "15:55") for t, frame in bars.items()}

    def closes(self, tickers, day: date) -> dict:
        """{ticker: official close of that session}, without the tickers that have none."""
        start = ET.localize(datetime.combine(day, datetime.min.time()))
        bars = self._bars(tickers, start, start + timedelta(hours=23), TimeFrame(1, TimeFrameUnit.Day))
        return {t: float(frame["Close"].iloc[-1]) for t, frame in bars.items() if frame.index[-1].date() == day}

    def _bars(self, tickers, start, end, timeframe):
        frame = self._client.get_stock_bars(StockBarsRequest(
            symbol_or_symbols=list(tickers), timeframe=timeframe, start=start, end=end, feed=DataFeed.SIP,
            adjustment=Adjustment.SPLIT)).df
        if frame.empty:
            return {}
        frame = frame.rename(columns=str.capitalize)[COLUMNS]
        return {t: bars.droplevel(0).tz_convert(ET) for t, bars in frame.groupby(level=0)}


def _with_timeout(request):
    """The SDK sends its requests without one; a connection that hangs would hang the start."""
    def timed(*args, **kwargs):
        kwargs.setdefault("timeout", REQUEST_SECONDS)
        return request(*args, **kwargs)
    return timed


class HistoryClient(MarketDataClient):
    def __init__(self, live, bars=None, cache=CACHE, now=_now_et, sleep=time.sleep):
        self.live = live
        self.source = bars or AlpacaBars()
        self.cache = Path(cache)
        self.now = now
        self.sleep = sleep

    def warmup(self, tickers, start_dt, end_dt):
        today = ET.localize(datetime.combine(self.now().date(), datetime.min.time()))
        frames = self._before_today(tickers, start_dt, today)
        if end_dt <= today:
            return frames
        live = self.live.warmup(tickers, today, end_dt)
        for ticker in tickers:
            more = live.get(ticker)
            if more is None or more.empty:
                failed = more is not None and more.attrs.get(WARMUP_FAILED)
            else:
                failed = False
                more = more[more.index >= today]
                before = frames[ticker]
                flags = dict(before.attrs)
                frames[ticker] = more[COLUMNS] if before.empty else pd.concat([before, more[COLUMNS]])
                frames[ticker].attrs.update(flags)
            if failed:
                frames[ticker].attrs[WARMUP_FAILED] = True
        return frames

    def official_closes(self, tickers, day):
        return self._ask(lambda: self.source.closes(tickers, day), f"the closes of {day}")

    def fetch_bars(self, tickers, start_dt, end_dt):
        return self.live.fetch_bars(tickers, start_dt, end_dt)

    def subscribe_bars(self, callback, *tickers):
        self.live.subscribe_bars(callback, *tickers)

    def start(self):
        self.live.start()

    def reconnect(self):
        self.live.reconnect()

    def stop(self):
        self.live.stop()

    # --- the sessions before today ----------------------------------------------------

    def _before_today(self, tickers, start, today):
        frames = {t: self._cached(t, start, today) for t in tickers}
        missing = [t for t, frame in frames.items() if frame is None]
        if not missing:
            return frames
        try:
            fetched = self._ask(lambda: self.source.five_minutes(missing, start, today), "the history")
        except Exception:
            logger.exception("no history for %s", ", ".join(missing))
            for ticker in missing:
                frames[ticker] = _empty()
                frames[ticker].attrs[WARMUP_FAILED] = True
            return frames
        last = last_sessions(today.date(), 1)[0]
        for ticker in missing:
            frame = fetched.get(ticker, _empty())
            frames[ticker] = frame[frame.index < today]
            if len(frame) and frames[ticker].index[-1].date() == last:  # else it is asked for again
                self._keep(ticker, start, today, frames[ticker])
        return frames

    def _ask(self, request, what):
        for left in reversed(range(TRIES)):
            try:
                return request()
            except Exception as exc:
                if not left:
                    raise
                logger.warning("could not load %s (%s: %s); again in %d s", what, type(exc).__name__, exc, WAIT_SECONDS)
                self.sleep(WAIT_SECONDS)

    def _cached(self, ticker, start, today):
        """Today's file, when it goes back far enough; its first line says for which day it was written and from when on."""
        path = self.cache / f"{ticker}.csv"
        try:
            with open(path) as handle:
                day, since = handle.readline().split()
                if day != today.date().isoformat() or date.fromisoformat(since) > start.date():
                    return None
                frame = pd.read_csv(handle, index_col=0)
            frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(ET)
            return frame[COLUMNS][frame.index >= start]
        except FileNotFoundError:
            return None
        except Exception:
            logger.warning("unreadable history file %s", path, exc_info=True)
            return None

    def _keep(self, ticker, start, today, frame):
        try:
            self.cache.mkdir(parents=True, exist_ok=True)
            temp = self.cache / f"{ticker}.{os.getpid()}.tmp"
            with open(temp, "w") as handle:
                handle.write(f"{today.date()} {start.date()}\n")
                frame[COLUMNS].to_csv(handle)
            temp.replace(self.cache / f"{ticker}.csv")
        except OSError:
            logger.warning("could not keep the history of %s", ticker, exc_info=True)


def _empty():
    return pd.DataFrame(columns=COLUMNS, index=pd.DatetimeIndex([], tz=ET), dtype=float)
