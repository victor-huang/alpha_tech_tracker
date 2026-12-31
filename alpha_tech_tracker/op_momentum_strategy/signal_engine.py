import logging
import threading
from datetime import date, datetime, timedelta
from typing import Optional

import pandas as pd
import pytz

from alpaca.data.enums import DataFeed

from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import (
    build_bearish_regime_dates,
)
from alpha_tech_tracker.trade_api.market_data_client import MarketDataClient

from .bar_recorder import BarRecorder
from .config import (
    BEARISH_MA200,
    MA_WARMUP_DAYS,
    OPENING_BARS,
    OPENING_START_TIME,
    REGIME_FILTER,
    REGIME_MA,
)
from .models import SignalEvent, _D, _FiveMinBar
from .replay import _now_et
from .wave_strategy.session import regular_bars

logger = logging.getLogger(__name__)

ET = pytz.timezone("America/New_York")


class LiveSignalEngine:
    """
    Watches live 5-min bars for a set of tickers.
    Fires SignalEvent callbacks after each window's opening range closes.

    Supports multiple intraday windows via the `windows` parameter. Each window is a dict:
        {"label": str, "opening_start": str, "opening_bars": int, "on_signal": callable}

    When `windows` is omitted, falls back to single-window mode using the legacy
    `opening_bars`, `opening_start_time`, and `on_signal` parameters.
    """

    def __init__(
        self,
        tickers: list,
        market_data_client: Optional[MarketDataClient] = None,
        opening_bars: int = OPENING_BARS,
        bearish_ma200: bool = BEARISH_MA200,
        on_signal=None,
        opening_start_time: str = OPENING_START_TIME,
        regime_filter: bool = REGIME_FILTER,
        regime_ma: int = REGIME_MA,
        windows: list = None,
        bar_recorder: BarRecorder = None,
        or_bar_lookback: int = 3,
        trailing_ma_switch_period: int = 8,
        ma_momentum_gate: bool = False,
        qqq_or_weight: float = 0.0,
        win_rate_signal_mode: bool = False,
        collection_bars: int = 3,
    ):
        self._tickers = tickers
        self._bearish_ma200 = bearish_ma200
        self._ma_momentum_gate = ma_momentum_gate
        self._regime_filter = regime_filter
        self._regime_ma = regime_ma
        self._bearish_regime_dates: set = set()
        self._market_data_client = market_data_client

        if windows:
            self._windows = [
                {
                    **w,
                    "_opening_start_t": datetime.strptime(
                        w["opening_start"], "%H:%M"
                    ).time(),
                }
                for w in windows
            ]
        else:
            self._windows = [
                {
                    "label": "W1",
                    "opening_start": opening_start_time,
                    "opening_bars": opening_bars,
                    "on_signal": on_signal,
                    "_opening_start_t": datetime.strptime(
                        opening_start_time, "%H:%M"
                    ).time(),
                }
            ]

        self._win_rate_signal_mode = win_rate_signal_mode
        self._collection_bars = collection_bars
        self._history: dict = {}
        self._opening_buf: dict = {
            w["label"]: {t: [] for t in tickers} for w in self._windows
        }
        self._signal_fired: dict = {
            w["label"]: {t: False for t in tickers} for w in self._windows
        }
        self._opening_catchup_done: dict = {w["label"]: False for w in self._windows}
        # Screener-mode state: tracks OR completion and per-bar collection window
        if win_rate_signal_mode:
            self._or_complete: dict = {
                w["label"]: {t: False for t in tickers} for w in self._windows
            }
            self._collection_buf: dict = {
                w["label"]: {t: [] for t in tickers} for w in self._windows
            }
        self._minute_buf: dict = {
            t: {"period_start": None, "bars": []} for t in tickers
        }
        self._or_bar_lookback = or_bar_lookback
        self._fast_ma_period = trailing_ma_switch_period
        self._fast_ma_col = f"MA{trailing_ma_switch_period}"
        self._session_date = _now_et().date()
        self._lock = threading.Lock()
        self._bar_recorder = bar_recorder
        self._last_bar_received_at: Optional[datetime] = None
        self._stream_started_at: Optional[datetime] = None
        # QQQ OR tracking: accumulate opening bars per window, compute pct when full.
        # All windows share a single QQQ OR — the M1 (or first) window's opening-range
        # return — used as a market-regime signal, matching op_momentum_selector_backtest
        # (which derives one qqq_or_by_date per day from the M1 window).
        self._qqq_or_state: dict = (
            {w["label"]: {"bars": [], "pct": None} for w in self._windows}
            if qqq_or_weight != 0.0 else {}
        )
        self._qqq_or_ref_label: Optional[str] = None
        if qqq_or_weight != 0.0 and self._windows:
            _ref_win = next(
                (w for w in self._windows if w["label"] == "M1"), self._windows[0]
            )
            self._qqq_or_ref_label = _ref_win["label"]

    def _append_bar(self, ticker: str, bar) -> pd.Series:
        new_row = pd.Series(
            {
                "Open": float(bar.open),
                "High": float(bar.high),
                "Low": float(bar.low),
                "Close": float(bar.close),
                "Volume": float(bar.volume),
            },
            name=bar.timestamp.astimezone(ET),
        )

        df = self._history.get(ticker, pd.DataFrame())
        self._history[ticker] = pd.concat([df, new_row.to_frame().T])
        df = self._history[ticker]
        df["MA20"] = df["Close"].rolling(20).mean()
        df["MA50"] = df["Close"].rolling(50).mean()
        df["MA200"] = df["Close"].rolling(200).mean()
        df[self._fast_ma_col] = df["Close"].rolling(self._fast_ma_period).mean()
        self._history[ticker] = df
        return df.iloc[-1]

    def _compute_collection_vol_20day_avg(
        self,
        ticker: str,
        or_start_time,
        or_bars: int,
        session_date: date,
        lookback: int = 20,
    ) -> Optional[float]:
        """Average volume across the collection-window time slots over the past 20 trading days."""
        df = self._history.get(ticker)
        if df is None or df.empty:
            return None
        or_start_dt = datetime.combine(date.today(), or_start_time)
        collection_start = (or_start_dt + timedelta(minutes=(or_bars - 1) * 5)).time()
        collection_end = (
            or_start_dt + timedelta(minutes=(or_bars - 1 + self._collection_bars - 1) * 5)
        ).time()
        prior_dates = sorted(
            {d for d in df.index.date if d < session_date}, reverse=True
        )[:lookback]
        if not prior_dates:
            return None
        daily_avgs = []
        for d in prior_dates:
            day = df[df.index.date == d]
            window = day[
                (day.index.time >= collection_start) & (day.index.time <= collection_end)
            ]
            if not window.empty:
                daily_avgs.append(float(window["Volume"].mean()))
        return sum(daily_avgs) / len(daily_avgs) if daily_avgs else None

    def _get_prev_close(self, ticker: str, session_date: date) -> Optional[float]:
        """Return the last bar close from the trading day before session_date."""
        df = self._history.get(ticker)
        if df is None or df.empty:
            return None
        prior = df[df.index.date < session_date]
        if prior.empty:
            return None
        return float(prior["Close"].iloc[-1])

    def _try_fire_win_rate_signal(
        self, ticker: str, latest: pd.Series, win: dict, cbuf: list
    ) -> bool:
        """
        Evaluate win-rate selector signal conditions on the current collection bar.

        Uses OR-range MA overlap + volume-ratio gate (mirroring compute_or_ma_signals):
          BULL: close > OR_mid AND collection_vol > vol_20day_avg AND any MA in OR range
          BEAR: close < OR_mid AND collection_vol < vol_20day_avg AND close < MA20
                AND close < MA200 AND any MA in OR range

        Returns True when a signal fires; the caller should set _signal_fired after.
        """
        label = win["label"]
        or_buf = self._opening_buf[label][ticker]
        or_high = float(max(b.high for b in or_buf))
        or_low = float(min(b.low for b in or_buf))
        or_range = or_high - or_low
        if or_range == 0:
            return False

        or_mid = (or_high + or_low) / 2.0
        close = float(latest["Close"])
        ma20 = latest["MA20"]
        ma50 = latest["MA50"]
        ma200 = latest["MA200"]

        if pd.isna(ma20):
            return False

        overlapping_mas = [
            name for name, val in [("MA20", ma20), ("MA50", ma50), ("MA200", ma200)]
            if not pd.isna(val) and or_low <= float(val) <= or_high
        ]
        if not overlapping_mas:
            logger.debug("%s [%s]: win-rate — no MA in OR range", ticker, label)
            return False

        or_start_time = win["_opening_start_t"]
        or_bars = win["opening_bars"]
        vol_20day_avg = self._compute_collection_vol_20day_avg(
            ticker, or_start_time, or_bars, self._session_date
        )
        if vol_20day_avg is None:
            logger.debug("%s [%s]: win-rate — no vol history", ticker, label)
            return False

        # Incremental mean: only bars seen so far (no lookahead)
        collection_vol = sum(b.volume for b in cbuf) / len(cbuf)

        bull = close > or_mid and collection_vol > vol_20day_avg
        ma20_f = float(ma20)
        ma200_f = float(ma200) if not pd.isna(ma200) else None
        bear = (
            close < or_mid
            and collection_vol < vol_20day_avg
            and close < ma20_f
            and (ma200_f is None or close < ma200_f)
        )

        if not bull and not bear:
            logger.debug(
                "%s [%s]: win-rate NEUTRAL close=%.2f or_mid=%.2f col_vol=%.0f avg=%.0f",
                ticker, label, close, or_mid, collection_vol, vol_20day_avg,
            )
            return False

        signal = "BULLISH" if bull else "BEARISH"

        if signal == "BULLISH" and self._session_date in self._bearish_regime_dates:
            logger.info(
                "%s [%s]: win-rate BULLISH suppressed by regime filter", ticker, label
            )
            return False

        # Effective OR range for stop calculation (or_bar_lookback adjustment)
        or_range_d = _D(str(or_range))
        effective_or_range = or_range_d
        if self._or_bar_lookback > 0:
            hist = self._history.get(ticker)
            if hist is not None and not hist.empty:
                day_bars = hist[hist.index.date == self._session_date]
                pre_opening = day_bars[
                    day_bars.index.time < win["_opening_start_t"]
                ].tail(self._or_bar_lookback)
                if not pre_opening.empty:
                    avg_recent = float(
                        (pre_opening["High"] - pre_opening["Low"]).mean()
                    )
                    if float(or_range_d) < avg_recent / 4:
                        effective_or_range = _D(str(avg_recent))

        close_d = _D(str(close))
        ma50_val = _D(str(ma50)) if not pd.isna(ma50) else close_d
        prev_close = self._get_prev_close(ticker, self._session_date)

        event = SignalEvent(
            ticker=ticker,
            signal=signal,
            entry_price=close_d,
            stock_price=close_d,
            or_high=_D(str(or_high)),
            or_low=_D(str(or_low)),
            or_range=effective_or_range,
            ma50_at_signal=ma50_val,
            overlapping_mas=overlapping_mas,
            collection_vol=collection_vol,
            vol_20day_avg=vol_20day_avg,
            prev_close=prev_close,
        )
        logger.info(
            "WIN-RATE SIGNAL [%s] %s %s close=%.2f or_mid=%.2f MAs=%s vol=%.0f avg=%.0f",
            label, ticker, signal, close, or_mid, overlapping_mas,
            collection_vol, vol_20day_avg,
        )
        on_signal = win.get("on_signal")
        if on_signal:
            on_signal(event)
        return True

    def _try_fire_signal(self, ticker: str, latest: pd.Series, win: dict):
        buf = self._opening_buf[win["label"]][ticker]
        or_high = _D(max(b.high for b in buf))
        or_low = _D(min(b.low for b in buf))
        or_range = or_high - or_low

        if or_range == 0:
            logger.info(
                "%s [%s]: OR range is zero (all bars synthetic, no real trades) — skipping signal",
                ticker, win["label"],
            )
            return
        # Apply or_bar_lookback adjustment: if the OR is unusually tight relative
        # to the N bars immediately before the window, expand effective_or_range to
        # match the backtest's stop/fallback price computation.
        effective_or_range = or_range
        if self._or_bar_lookback > 0:
            opening_start_t = win["_opening_start_t"]
            hist = self._history.get(ticker)
            if hist is not None and not hist.empty:
                today = _now_et().date()
                day_bars = hist[hist.index.date == today]
                pre_opening = day_bars[day_bars.index.time < opening_start_t].tail(
                    self._or_bar_lookback
                )
                if not pre_opening.empty:
                    avg_recent = float(
                        (pre_opening["High"] - pre_opening["Low"]).mean()
                    )
                    if float(or_range) < avg_recent / 4:
                        effective_or_range = _D(str(avg_recent))
        midpoint = (or_high + or_low) / _D("2")
        bottom_30 = or_low + _D("0.20") * or_range

        close = _D(latest["Close"])
        ma20 = latest["MA20"]
        ma50 = latest["MA50"]
        ma200 = latest["MA200"]

        if pd.isna(ma20) or pd.isna(ma200):
            logger.info("%s [%s]: MA not ready, skipping signal", ticker, win["label"])
            return

        ma20_d = _D(ma20)
        ma200_d = _D(ma200)

        bearish_ma_ok = close < ma20_d and (
            close < ma200_d if self._bearish_ma200 else True
        )

        if close > midpoint and close > ma20_d and close > ma200_d:
            signal = "BULLISH"
        elif close <= bottom_30 and bearish_ma_ok:
            signal = "BEARISH"
        else:
            logger.info(
                "%s [%s]: NEUTRAL — close=%s midpoint=%s or_low=%s bottom_30=%s",
                ticker,
                win["label"],
                close,
                midpoint,
                or_low,
                bottom_30,
            )
            return

        if (
            signal == "BULLISH"
            and _now_et().date() in self._bearish_regime_dates
        ):
            logger.info(
                "%s [%s]: BULLISH signal suppressed by regime filter (QQQ bearish)",
                ticker,
                win["label"],
            )
            return

        if self._ma_momentum_gate:
            if pd.isna(ma50):
                logger.info(
                    "%s [%s]: ma_momentum_gate: MA50 not ready, skipping signal",
                    ticker, win["label"],
                )
                return
            ma50_d = _D(ma50)
            if signal == "BULLISH":
                if not (or_high >= ma20_d and or_high >= ma50_d):
                    logger.info(
                        "%s [%s]: ma_momentum_gate: BULLISH suppressed — OR high %.4f below MA20 %.4f or MA50 %.4f",
                        ticker, win["label"], float(or_high), float(ma20_d), float(ma50_d),
                    )
                    return
            else:
                if not (or_low <= ma20_d and or_low <= ma50_d):
                    logger.info(
                        "%s [%s]: ma_momentum_gate: BEARISH suppressed — OR low %.4f above MA20 %.4f or MA50 %.4f",
                        ticker, win["label"], float(or_low), float(ma20_d), float(ma50_d),
                    )
                    return

        ma50_val = _D(ma50) if not pd.isna(ma50) else close

        event = SignalEvent(
            ticker=ticker,
            signal=signal,
            entry_price=close,
            stock_price=close,
            or_high=or_high,
            or_low=or_low,
            or_range=effective_or_range,
            ma50_at_signal=ma50_val,
        )
        logger.info(
            "SIGNAL [%s] %s %s close=%s or_high=%s or_low=%s",
            win["label"],
            ticker,
            signal,
            close,
            or_high,
            or_low,
        )
        on_signal = win.get("on_signal")
        if on_signal:
            on_signal(event)

    def _make_flat_bar(self, ticker: str, period_ts: datetime) -> Optional[_FiveMinBar]:
        """Return a zero-volume flat bar at *period_ts* using the ticker's last close.

        Returns None if no history is available to derive the close price.
        """
        hist = self._history.get(ticker)
        if hist is None or hist.empty:
            return None
        last_close = float(hist["Close"].iloc[-1])
        return _FiveMinBar(
            symbol=ticker,
            timestamp=period_ts,
            open=last_close,
            high=last_close,
            low=last_close,
            close=last_close,
            volume=0.0,
        )

    def _inject_into_opening_buf(
        self, ticker: str, label: str, win: dict, bar: _FiveMinBar
    ):
        """Add a bar to _opening_buf without re-appending it to _history.

        Used by the OR catchup when a bar already exists in _history (from a
        mid-session warmup) but was never routed through _on_bar, so _opening_buf
        never received it. Fires the signal if the buffer becomes complete.
        Must be called under self._lock.
        """
        buf = self._opening_buf[label][ticker]
        if len(buf) >= win["opening_bars"]:
            return
        if bar.timestamp in {b.timestamp for b in buf}:
            return
        buf.append(bar)
        logger.info(
            "Catchup [%s]: %s injected from history %s close=%.2f",
            label, ticker, bar.timestamp.strftime("%H:%M"), bar.close,
        )
        if len(buf) == win["opening_bars"]:
            hist = self._history.get(ticker)
            if self._win_rate_signal_mode:
                self._or_complete[label][ticker] = True
                cbuf = self._collection_buf[label][ticker]
                cbuf.append(bar)
                if hist is not None and not hist.empty:
                    fired = self._try_fire_win_rate_signal(ticker, hist.iloc[-1], win, cbuf)
                    if fired or len(cbuf) >= self._collection_bars:
                        self._signal_fired[label][ticker] = True
            else:
                self._signal_fired[label][ticker] = True
                if hist is not None and not hist.empty:
                    self._try_fire_signal(ticker, hist.iloc[-1], win)

    def _fill_or_gaps_with_flat_bars(
        self, ticker: str, label: str, or_bar_period_starts: list, win: dict
    ):
        """Fill OR slots that are missing from _opening_buf.

        For periods already in _history (e.g. from a mid-session warmup),
        injects the real bar from history instead of synthesizing a flat bar.
        For periods absent from both buffer and history, synthesizes a flat bar
        so the signal can still fire on sparse data.
        """
        if len(self._opening_buf[label].get(ticker, [])) >= win["opening_bars"]:
            return
        buf_timestamps = {b.timestamp for b in self._opening_buf[label][ticker]}
        for period_ts in or_bar_period_starts:
            if len(self._opening_buf[label][ticker]) >= win["opening_bars"]:
                break
            if period_ts in buf_timestamps:
                continue
            flat_bar = self._make_flat_bar(ticker, period_ts)
            if flat_bar is None:
                logger.warning(
                    "Catchup [%s]: %s has no history — cannot synthesize flat OR bar at %s",
                    label, ticker, period_ts.strftime("%H:%M"),
                )
                break
            with self._lock:
                existing = self._history.get(ticker, pd.DataFrame())
                if not existing.empty and period_ts in existing.index:
                    hist_row = existing.loc[period_ts]
                    from_history = _FiveMinBar(
                        symbol=ticker,
                        timestamp=period_ts,
                        open=float(hist_row["Open"]),
                        high=float(hist_row["High"]),
                        low=float(hist_row["Low"]),
                        close=float(hist_row["Close"]),
                        volume=float(hist_row["Volume"]),
                    )
                    self._inject_into_opening_buf(ticker, label, win, from_history)
                else:
                    logger.info(
                        "Catchup [%s]: %s flat bar %s close=%.2f (no trades)",
                        label, ticker, period_ts.strftime("%H:%M"), flat_bar.close,
                    )
                    self._process_five_min_bar(flat_bar)

    def _aggregate_bars(
        self, ticker: str, period_start: datetime, bars: list
    ) -> _FiveMinBar:
        return _FiveMinBar(
            symbol=ticker,
            timestamp=period_start,
            open=float(bars[0].open),
            high=max(float(b.high) for b in bars),
            low=min(float(b.low) for b in bars),
            close=float(bars[-1].close),
            volume=sum(float(b.volume) for b in bars),
        )

    def _accumulate_qqq_or(self, bar: _FiveMinBar):
        """Track QQQ's opening-range bars per window. Computes OR-return pct when full."""
        bar_time = bar.timestamp.astimezone(ET).time()
        for win in self._windows:
            state = self._qqq_or_state[win["label"]]
            if state["pct"] is not None:
                continue
            if bar_time < win["_opening_start_t"]:
                continue
            bars = state["bars"]
            if len(bars) < win["opening_bars"]:
                bars.append(bar)
            if len(bars) == win["opening_bars"]:
                first_open = float(bars[0].open)
                last_close = float(bars[-1].close)
                if first_open > 0:
                    state["pct"] = (last_close - first_open) / first_open * 100

    def get_qqq_or_pct(self, window_label: str = None) -> Optional[float]:
        """Return QQQ's opening-range return (%).

        All windows share the M1/first-window QQQ OR (a market-regime signal),
        matching the backtest's single qqq_or_by_date per day. The window_label
        argument is accepted for call-site symmetry but ignored.
        """
        if self._qqq_or_ref_label is None:
            return None
        return self._qqq_or_state.get(self._qqq_or_ref_label, {}).get("pct")

    def _process_five_min_bar(self, bar: _FiveMinBar):
        ticker = bar.symbol
        if ticker == "QQQ":
            if self._qqq_or_state:
                self._accumulate_qqq_or(bar)
            return
        latest = self._append_bar(ticker, bar)

        bar_time = bar.timestamp.astimezone(ET).time()

        for win in self._windows:
            label = win["label"]
            if self._signal_fired[label].get(ticker):
                continue
            if bar_time < win["_opening_start_t"]:
                continue

            if self._win_rate_signal_mode and self._or_complete[label].get(ticker):
                # Collection-window phase: scan up to collection_bars bars
                cbuf = self._collection_buf[label][ticker]
                if len(cbuf) < self._collection_bars:
                    cbuf.append(bar)
                    fired = self._try_fire_win_rate_signal(ticker, latest, win, cbuf)
                    if fired or len(cbuf) >= self._collection_bars:
                        self._signal_fired[label][ticker] = True
            else:
                buf = self._opening_buf[label][ticker]
                if len(buf) < win["opening_bars"]:
                    buf.append(bar)
                    logger.debug(
                        "%s [%s]: opening bar %d/%d",
                        ticker,
                        label,
                        len(buf),
                        win["opening_bars"],
                    )

                if len(buf) == win["opening_bars"]:
                    if self._win_rate_signal_mode:
                        # OR complete — last OR bar is also the first collection bar
                        self._or_complete[label][ticker] = True
                        cbuf = self._collection_buf[label][ticker]
                        cbuf.append(bar)
                        fired = self._try_fire_win_rate_signal(ticker, latest, win, cbuf)
                        if fired or len(cbuf) >= self._collection_bars:
                            self._signal_fired[label][ticker] = True
                    else:
                        self._signal_fired[label][ticker] = True
                        self._try_fire_signal(ticker, latest, win)

    def _catch_up_opening_bars_for_window(self, today, win: dict):
        label = win["label"]
        or_start = ET.localize(datetime.combine(today, win["_opening_start_t"]))
        or_end = or_start + timedelta(minutes=win["opening_bars"] * 5)
        logger.info(
            "Catching up [%s] opening bars for all tickers (%s–%s ET)",
            label,
            or_start.strftime("%H:%M"),
            or_end.strftime("%H:%M"),
        )

        # OR bar period-start timestamps in chronological order
        or_bar_period_starts = [
            or_start + timedelta(minutes=i * 5)
            for i in range(win["opening_bars"])
        ]
        # For the most recent 2 OR bars, prefer client-side aggregated data from
        # _minute_buf rather than querying Alpaca, which may return a partial
        # in-progress bar before the period has fully closed.
        recent_periods = set(or_bar_period_starts[-2:])

        # Track which (ticker, period) pairs were actually injected in pass 1 so
        # that pass 2 only skips those — not periods that _minute_buf couldn't
        # serve (e.g. when the engine started late and _minute_buf has moved on
        # to a later period, leaving an earlier recent period uncovered).
        client_covered: dict = {}  # ticker -> set of period_ts

        for ticker in self._tickers:
            if self._signal_fired[label].get(ticker):
                continue
            for period_ts in sorted(recent_periods):
                with self._lock:
                    existing = self._history.get(ticker, pd.DataFrame())
                    if not existing.empty and period_ts in existing.index:
                        client_covered.setdefault(ticker, set()).add(period_ts)
                        continue
                    mbuf = self._minute_buf.get(
                        ticker, {"period_start": None, "bars": []}
                    )
                    if mbuf["period_start"] == period_ts and mbuf["bars"]:
                        five_min = self._aggregate_bars(
                            ticker, period_ts, mbuf["bars"]
                        )
                        logger.info(
                            "Catchup [%s]: %s using client-side bar at %s (%d 1-min bars)",
                            label,
                            ticker,
                            period_ts.strftime("%H:%M"),
                            len(mbuf["bars"]),
                        )
                        self._process_five_min_bar(five_min)
                        client_covered.setdefault(ticker, set()).add(period_ts)

        # Check which tickers still need Alpaca for bars not covered client-side
        tickers_need_api = [
            t
            for t in self._tickers
            if not self._signal_fired[label].get(t)
            and len(self._opening_buf[label].get(t, [])) < win["opening_bars"]
        ]
        if not tickers_need_api:
            logger.info(
                "Catchup [%s]: all tickers served from client-side data", label
            )
            for ticker in self._tickers:
                logger.info(
                    "Catchup [%s]: %s has %d/%d opening bars",
                    label,
                    ticker,
                    len(self._opening_buf[label].get(ticker, [])),
                    win["opening_bars"],
                )
            return

        bars_dict = self._market_data_client.fetch_bars(tickers_need_api, or_start, or_end)

        for ticker in tickers_need_api:
            if self._signal_fired[label].get(ticker):
                continue
            tick_df = bars_dict.get(ticker)
            if tick_df is None or tick_df.empty:
                logger.warning("No catchup data for %s [%s] — synthesizing flat bars", ticker, label)
                self._fill_or_gaps_with_flat_bars(ticker, label, or_bar_period_starts, win)
                logger.info(
                    "Catchup [%s]: %s has %d/%d opening bars",
                    label, ticker,
                    len(self._opening_buf[label].get(ticker, [])),
                    win["opening_bars"],
                )
                continue

            for ts, row in tick_df.iterrows():
                # Skip only bars that were actually served from _minute_buf in
                # pass 1. If a recent period wasn't covered there (e.g. engine
                # started late and _minute_buf moved past it), Alpaca fills it.
                if ts in client_covered.get(ticker, set()):
                    continue
                synthetic = _FiveMinBar(
                    symbol=ticker,
                    timestamp=ts,
                    open=float(row["Open"]),
                    high=float(row["High"]),
                    low=float(row["Low"]),
                    close=float(row["Close"]),
                    volume=float(row["Volume"]),
                )
                with self._lock:
                    existing = self._history.get(ticker, pd.DataFrame())
                    if not existing.empty and ts in existing.index:
                        hist_row = existing.loc[ts]
                        from_history = _FiveMinBar(
                            symbol=ticker,
                            timestamp=ts,
                            open=float(hist_row["Open"]),
                            high=float(hist_row["High"]),
                            low=float(hist_row["Low"]),
                            close=float(hist_row["Close"]),
                            volume=float(hist_row["Volume"]),
                        )
                        self._inject_into_opening_buf(ticker, label, win, from_history)
                        continue
                    self._process_five_min_bar(synthetic)

            # If Alpaca had fewer bars than needed (sparse IEX data), fill the
            # remaining OR slots with flat bars so the signal can still fire.
            self._fill_or_gaps_with_flat_bars(ticker, label, or_bar_period_starts, win)

            logger.info(
                "Catchup [%s]: %s has %d/%d opening bars",
                label,
                ticker,
                len(self._opening_buf[label].get(ticker, [])),
                win["opening_bars"],
            )

    def _on_bar(self, bar):
        ticker = bar.symbol
        if ticker not in self._tickers:
            return

        ts = bar.timestamp.astimezone(ET)
        today = _now_et().date()

        with self._lock:
            if ts.date() != today:
                return

            actual_market_open = ET.localize(
                datetime.combine(today, datetime.strptime("09:30", "%H:%M").time())
            )
            if ts < actual_market_open:
                return

            for win in self._windows:
                label = win["label"]
                or_open = ET.localize(datetime.combine(today, win["_opening_start_t"]))
                or_close = or_open + timedelta(minutes=win["opening_bars"] * 5)
                if ts >= or_close and not self._opening_catchup_done[label]:
                    any_incomplete = any(
                        not self._signal_fired[label].get(t)
                        and len(self._opening_buf[label].get(t, []))
                        < win["opening_bars"]
                        for t in self._tickers
                    )
                    if any_incomplete:
                        self._opening_catchup_done[label] = True
                        logger.info(
                            "[%s] OR closed but buffers incomplete — starting historical catchup",
                            label,
                        )
                        threading.Thread(
                            target=self._catch_up_opening_bars_for_window,
                            args=(today, win),
                            daemon=True,
                        ).start()

            self._last_bar_received_at = _now_et()
            logger.debug(
                "1-min bar  %-6s  %s  O=%.2f H=%.2f L=%.2f C=%.2f  vol=%d",
                ticker,
                ts.strftime("%H:%M"),
                float(bar.open),
                float(bar.high),
                float(bar.low),
                float(bar.close),
                int(bar.volume),
            )
            if self._bar_recorder:
                self._bar_recorder.record_1min(ticker, bar, today)

            period_start = ts.replace(second=0, microsecond=0) - timedelta(
                minutes=ts.minute % 5
            )
            # Skip 1-min bars whose 5-min period is already fully covered by the
            # warmup history (e.g. barsback bars overlapping with the REST fetch).
            hist_df = self._history.get(ticker)
            if hist_df is not None and not hist_df.empty and period_start in hist_df.index:
                return

            mbuf = self._minute_buf.setdefault(
                ticker, {"period_start": None, "bars": []}
            )

            if mbuf["period_start"] is None:
                mbuf["period_start"] = period_start

            if period_start == mbuf["period_start"]:
                mbuf["bars"].append(bar)
            else:
                if mbuf["bars"]:
                    five_min_bar = self._aggregate_bars(
                        ticker, mbuf["period_start"], mbuf["bars"]
                    )
                    logger.info(
                        "5-min bar  %-6s  %s  O=%.2f H=%.2f L=%.2f C=%.2f  (%d 1-min bars)",
                        ticker,
                        mbuf["period_start"].strftime("%H:%M"),
                        five_min_bar.open,
                        five_min_bar.high,
                        five_min_bar.low,
                        five_min_bar.close,
                        len(mbuf["bars"]),
                    )
                    if self._bar_recorder:
                        self._bar_recorder.record_5min(ticker, five_min_bar, today)
                    self._process_five_min_bar(five_min_bar)

                # Synthesize a flat bar for each silent 5-min period between the
                # last known period and the newly arrived one.  This keeps the MA
                # series continuous and lets OR bars accumulate for quiet tickers.
                if mbuf["period_start"] is not None:
                    gap_ts = mbuf["period_start"] + timedelta(minutes=5)
                    while gap_ts < period_start:
                        flat_bar = self._make_flat_bar(ticker, gap_ts)
                        if flat_bar is not None:
                            logger.info(
                                "5-min gap  %-6s  %s  close=%.2f (no trades)",
                                ticker, gap_ts.strftime("%H:%M"), flat_bar.close,
                            )
                            if self._bar_recorder:
                                self._bar_recorder.record_5min(ticker, flat_bar, today)
                            self._process_five_min_bar(flat_bar)
                        gap_ts += timedelta(minutes=5)

                mbuf["period_start"] = period_start
                mbuf["bars"] = [bar]

    def get_latest_bar(self, ticker: str) -> Optional[pd.Series]:
        df = self._history.get(ticker)
        if df is None or df.empty:
            return None
        return df.iloc[-1]

    def _warmup_from_cache(self, replay_date, market_data_client=None):
        """Populate _history with bars up to (but not including) `replay_date`.

        When market_data_client is provided (e.g. TradeStationMarketDataClient),
        its fetch_bars() is used instead of the Alpaca cache.
        """
        start = replay_date - timedelta(days=90)
        end = replay_date - timedelta(days=1)
        logger.info(
            "Replay warmup: loading bars %s to %s for %d tickers",
            start,
            end,
            len(self._tickers),
        )
        if market_data_client is not None and hasattr(market_data_client, "fetch_bars"):
            start_dt = ET.localize(datetime.combine(start, datetime.min.time()).replace(hour=9, minute=30))
            end_dt = ET.localize(datetime.combine(end, datetime.min.time()).replace(hour=16, minute=0))
            bars_dict = market_data_client.fetch_bars(self._tickers, start_dt, end_dt)
        else:
            from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
            bars_dict = fetch_bars(self._tickers, start, end, source="alpaca", feed=DataFeed.SIP)
        # _stitch_cache may return a wider file (e.g. 2020–2026) that covers the
        # requested range.  Clip to strictly before replay_date so MA calculations
        # are not influenced by future bars.
        cutoff = pd.Timestamp(replay_date, tz="America/New_York")
        empty_cols = ["Open", "High", "Low", "Close", "Volume", "MA20", "MA50", "MA200", self._fast_ma_col]
        for ticker, df in bars_dict.items():
            if df.empty:
                self._history[ticker] = pd.DataFrame(columns=empty_cols)
                logger.warning("No warmup data for %s", ticker)
                continue
            df = regular_bars(df[df.index < cutoff]).copy()
            if df.empty:
                self._history[ticker] = pd.DataFrame(columns=empty_cols)
                logger.warning("No warmup data for %s after date clip", ticker)
                continue
            df["MA20"] = df["Close"].rolling(20).mean()
            df["MA50"] = df["Close"].rolling(50).mean()
            df["MA200"] = df["Close"].rolling(200).mean()
            df[self._fast_ma_col] = df["Close"].rolling(self._fast_ma_period).mean()
            self._history[ticker] = df
            logger.info(
                "Replay warmup %-6s — %d bars, last close=%.2f",
                ticker,
                len(df),
                df["Close"].iloc[-1],
            )

    def start_replay(self, replay_date, market_data_client=None):
        """Initialise for replay mode: warmup from cache + regime filter. No WebSocket."""
        self._session_date = replay_date
        self._warmup_from_cache(replay_date, market_data_client=market_data_client)
        if self._regime_filter:
            lookback_start = replay_date - timedelta(days=self._regime_ma * 3 + 10)
            self._bearish_regime_dates = build_bearish_regime_dates(
                lookback_start, replay_date, regime_ma=self._regime_ma
            )
            logger.info(
                "Replay regime filter ON (QQQ MA%d): %d bearish dates in lookback",
                self._regime_ma,
                len(self._bearish_regime_dates),
            )

    def start(self):
        logger.info("Warming up historical bars for %s", self._tickers)
        now_et = datetime.now(ET)
        market_open = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
        if now_et >= market_open:
            end_dt = now_et
        else:
            prev = now_et.date() - timedelta(days=1)
            while prev.weekday() >= 5:
                prev -= timedelta(days=1)
            end_dt = ET.localize(
                datetime.combine(prev, datetime.strptime("16:00", "%H:%M").time())
            )
        start_dt = end_dt - timedelta(days=MA_WARMUP_DAYS)

        bars_dict = self._market_data_client.warmup(self._tickers, start_dt, end_dt)
        for ticker in self._tickers:
            df = regular_bars(bars_dict.get(ticker, pd.DataFrame()))  # an early close is followed by after-hours bars
            if not df.empty:
                df = df.copy()
                df["MA20"] = df["Close"].rolling(20).mean()
                df["MA50"] = df["Close"].rolling(50).mean()
                df["MA200"] = df["Close"].rolling(200).mean()
                df[self._fast_ma_col] = df["Close"].rolling(self._fast_ma_period).mean()
                last_close = df["Close"].iloc[-1]
            else:
                df = pd.DataFrame(
                    columns=["Open", "High", "Low", "Close", "Volume", "MA20", "MA50", "MA200", self._fast_ma_col]
                )
                last_close = float("nan")
            self._history[ticker] = df
            logger.info("Warmed up %-6s — %d bars, last close=%.2f", ticker, len(df), last_close)

        if self._regime_filter:
            today = _now_et().date()
            lookback_start = today - timedelta(days=self._regime_ma * 3 + 10)
            self._bearish_regime_dates = build_bearish_regime_dates(
                lookback_start, today, regime_ma=self._regime_ma
            )
            logger.info(
                "Regime filter ON (QQQ MA%d): %d bearish dates in lookback",
                self._regime_ma,
                len(self._bearish_regime_dates),
            )

        # Mark any window whose OR already closed before the engine started.
        # Without this, the catchup thread would re-fire historical OR bars as
        # live signals after a late restart (e.g. restarting at 13:00 would
        # re-fire the 09:30 M1 signal). Replay is unaffected (uses start_replay).
        now_et = _now_et()
        today = now_et.date()
        for win in self._windows:
            or_open = ET.localize(datetime.combine(today, win["_opening_start_t"]))
            or_close = or_open + timedelta(minutes=win["opening_bars"] * 5)
            if now_et >= or_close:
                label = win["label"]
                self._opening_catchup_done[label] = True
                for ticker in self._tickers:
                    self._signal_fired[label][ticker] = True
                logger.info(
                    "[%s] OR closed at %s ET before engine start (%s ET) — skipping window",
                    label,
                    or_close.strftime("%H:%M"),
                    now_et.strftime("%H:%M"),
                )

        self._market_data_client.subscribe_bars(self._on_bar, *self._tickers)
        logger.info("Starting live data stream for %s", self._tickers)
        self._market_data_client.start()
        self._stream_started_at = _now_et()

    def reconnect(self):
        """Stop the current stream and start a fresh one without re-warmup.

        Called by the watchdog when no bars have been received for too long.
        The _history dict is preserved so signal state is not lost.
        """
        if not self._market_data_client:
            return
        logger.warning("WebSocket watchdog: reconnecting stream")
        self._market_data_client.reconnect()
        self._stream_started_at = _now_et()
        self._last_bar_received_at = None
        logger.info("Stream reconnected for %s", self._tickers)

    def stop(self):
        if self._market_data_client:
            self._market_data_client.stop()
