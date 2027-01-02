"""Paper log of the shared fourth slot (SPCX, CRWD, FTNT, MPC, and from 12:30 the midday dip in ALAB, APP or BE, counted apart) and of the
rules only watched (ANT, FTNT after 10:30 and after a 200-day retake, and DELL, which belongs in the book's three slots).

It places no orders. Everything is worked out from Alpaca's SIP bars and quotes, so `log` can run any time after the close
and fills in every session it has missed. Rules and priority: sections 18, 20-23 and 27 of
research/findings/intra_day_stock_pattern_discovery_dec_2026.md.

  signal            today's signals and the slot's trade, from 09:35 ET on. Until 09:51 the full-market bars are not served, so
                    it uses IEX's own (a thin feed: prices can differ, `log` decides); so do the last bars before 12:30 until 12:46
  log               add the finished sessions that are not in the ledger yet
  fill DAY NAME ENTRY EXIT    (NAME: ticker or rule) note your own fill prices for a logged trade
  report            totals for the slot and for each rule

With --notify, `signal` sends the slot's trade by Telegram / SMS, and again only when a later run finds another one (the same for the
midday dip); `log` sends the results of today's.

P&L is on $10k a trade: `net` = bar closes less the study's cost; `quotes` = bought at the ask, sold at the bid
(a short the other way round).
usage: paper_log.py [--ledger CSV] [--start 2026-12-28] {signal,log} [--notify] | {fill,report}"""
import argparse
import json
import os
import sys
from collections import namedtuple
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.strategies.checks import short_sale_restricted  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import session_close  # noqa: E402

LEDGER = ROOT / "logs" / "paper_slot" / "ledger.csv"
FIRST_DAY = date(2026, 12, 28)
NY = "America/New_York"
DOLLARS = 10_000
WARM_UP_DAYS = 100  # calendar days before the first session: 60 sessions for the MA50 now and 10 sessions earlier
LONG_WARM_UP = {"FTNT": 420}  # the 200-day average, 40 sessions of retakes and the 20 closes before each: 261 sessions
SIP_DELAY = timedelta(minutes=16)  # the account's data plan serves full-market data 15 minutes late
SETTLED = timedelta(minutes=20)  # after the close, until the last bars and quotes are served
OPEN, FULL_CLOSE = time(9, 30), time(16, 0)
MIDDAY = time(12, 30)

# side: 1 buys, -1 shorts; dip: the midday dip uses the slot too, but its trades have their own total
Rule = namedtuple("Rule", "name ticker leave cost_bps in_slot find side dip", defaults=(1, False))
# facts of a day that are known at the open; None until there is enough history
Facts = namedtuple("Facts", "open prev_open prev_high prev_low prev_close close_before adr ma8 ma20 ma50 ma50_before closes")  # ma50_before: 10 sessions earlier; closes: all before today
COLUMNS = ["day", "rule", "ticker", "status", "why", "entry_time", "exit_time", "shares", "entry_bar", "exit_bar", "entry_quote",
           "exit_quote", "net", "quotes", "my_entry", "my_exit"]


# --- the rules: find(facts, bars) -> (start of the bar at whose close to enter, or None; the reason in words) ---
def red_day_gap_up(f, bars):
    hit = f.prev_close < f.prev_open and f.open > f.prev_close
    return OPEN if hit else None, f"yesterday {f.prev_open:.2f} -> {f.prev_close:.2f}, open {f.open:.2f}"


def gap_down_quarter_adr(f, bars):
    gap = (f.open - f.prev_close) / f.adr
    return OPEN if gap < -0.25 else None, f"gap {gap:+.2f} ADR (needs under -0.25)"


def gap_down_below_ma8(f, bars):
    hit = f.prev_close < f.ma8 and f.open < f.prev_close
    return OPEN if hit else None, f"yesterday's close {f.prev_close:.2f} vs MA8 {f.ma8:.2f}, open {f.open:.2f}"


def gap_down_first_bar_up(f, bars):
    gap, first = (f.open - f.prev_close) / f.adr, bars.close[OPEN]
    return OPEN if gap < -0.5 and first > f.open else None, f"gap {gap:+.2f} ADR (needs under -0.50), first bar {f.open:.2f} -> {first:.2f}"


def gap_first_bar_up(f, bars):
    gap, first = (f.open - f.prev_close) / f.adr, bars.close[OPEN]
    hit = abs(gap) > 0.25 and first > f.open
    return OPEN if hit else None, f"gap {gap:+.2f} ADR (needs over 0.25 either way), first bar {f.open:.2f} -> {first:.2f}"


def strong_close_then_down(f, bars):
    """The short at 10:00. The book has one trade a ticker and day, so none after DELL's 09:35 buy."""
    share = (f.prev_close - f.prev_low) / max(f.prev_high - f.prev_low, 1e-9)
    text = f"yesterday closed at {share:.0%} of its range (needs over 70%)"
    if gap_first_bar_up(f, bars)[0]:
        return None, "bought at 09:35 already"
    at = time(9, 55)
    if at not in bars.index:
        return None, text + ", no bar ending 10:00"
    text += f", open {f.open:.2f} -> {bars.close[at]:.2f}"
    if not (share > 0.7 and bars.close[at] < f.open):
        return None, text
    if short_sale_restricted(bars.low[bars.index <= at].min(), f.prev_close, f.prev_low, f.close_before):
        return None, text + "; short-sale restriction"
    return at, text


def every_day(f, bars):
    return OPEN, "every session"


def dip_below_ma20(f, bars):
    text = f"yesterday's close {f.prev_close:.2f} vs MA20 {f.ma20:.2f}"
    if f.prev_close >= f.ma20:
        return None, text
    high = bars.high.cummax()
    window = np.array([time(10, 30) <= t <= time(14, 25) for t in bars.index])  # bars that close from 10:35 to 14:30
    hits = bars.index[window & ((high - bars.close) >= 0.3 * f.adr).values]
    if len(hits):
        return hits[0], text
    if not window.any():
        return None, text + ", 10:35 not reached"
    return None, text + f", no 0.3 ADR dip from 10:35 to {min(bar_end(bars.index[-1]), time(14, 30)):%H:%M}"


def sessions_since_retake(closes):
    """1 when yesterday closed back above the 200-day average after 5+ of the 20 closes before it were below; None without one in 40 sessions."""
    if len(closes) < 261:
        raise TypeError("not enough history")
    c = pd.Series(closes)
    average = c.rolling(200).mean()
    above = c > average
    retake = above & ~above.shift(fill_value=False) & ((c < average).rolling(20).sum().shift() >= 5)
    hits = np.flatnonzero(retake.values[-40:])
    return 40 - int(hits[-1]) if len(hits) else None


def retake_first_bar_up(first, last):
    """Sessions `first` to `last` after the retake, yesterday's close above the 20, 50 and 200-day averages, no gap down for the default rule."""
    def find(f, bars):
        since = sessions_since_retake(f.closes)
        if since is None:
            return None, "no 200-day retake in the last 40 sessions"
        text = f"session {since} after the 200-day retake"
        ma200 = float(np.mean(f.closes[-200:]))
        if not f.prev_close > max(f.ma20, f.ma50, ma200):
            return None, f"{text}, yesterday's close {f.prev_close:.2f} not above MA20 {f.ma20:.2f}, MA50 {f.ma50:.2f} and MA200 {ma200:.2f}"
        if not first <= since <= last:
            return None, text
        if gap_down_quarter_adr(f, bars)[0]:
            return None, text + ", the gap down rule has the day"
        bar = bars.close[OPEN]
        return OPEN if bar > f.open else None, f"{text}, first bar {f.open:.2f} -> {bar:.2f}"
    return find


def midday_dip(f, bars):
    """Uptrend, and over 0.3 ADR under the day's VWAP at 12:30."""
    text = f"yesterday's close {f.prev_close:.2f}, MA20 {f.ma20:.2f}, MA50 {f.ma50:.2f} (10 sessions ago {f.ma50_before:.2f})"
    if not f.prev_close > f.ma50 or not f.ma20 > f.ma50 or not f.ma50 > f.ma50_before:
        return None, "no uptrend: " + text
    at = time(12, 25)
    if at not in bars.index:
        return None, "uptrend, no bar ending 12:30"
    x = bars[bars.index <= at]
    vwap = ((x.high + x.low + x.close) / 3 * x.volume).sum() / x.volume.sum()
    far = (x.close[at] - vwap) / f.adr
    return at if far < -0.3 else None, f"uptrend, {x.close[at]:.2f} is {far:+.2f} ADR from the VWAP {vwap:.2f} (needs under -0.30)"


RULES = [  # the slot's rules come first, in its order of priority
    Rule("SPCX red day + gap up", "SPCX", time(12, 0), 15, True, red_day_gap_up),
    Rule("CRWD gap down + first bar up", "CRWD", FULL_CLOSE, 15, True, gap_down_first_bar_up),
    Rule("FTNT gap down", "FTNT", FULL_CLOSE, 8, True, gap_down_quarter_adr),
    Rule("MPC gap down below MA8", "MPC", time(14, 0), 7, True, gap_down_below_ma8),
    *(Rule(f"{t} midday dip", t, FULL_CLOSE, 10, True, midday_dip, dip=True) for t in ("ALAB", "APP", "BE")),
    Rule("DELL gap + first bar up", "DELL", time(14, 0), 7, False, gap_first_bar_up),
    Rule("DELL short after strong close", "DELL", FULL_CLOSE, 7, False, strong_close_then_down, -1),
    Rule("ANT every session", "ANT", FULL_CLOSE, 15, False, every_day),
    Rule("FTNT after 10:30", "FTNT", FULL_CLOSE, 5, False, dip_below_ma20),
    *(Rule(f"FTNT retook MA200, {a}-{b}", "FTNT", FULL_CLOSE, 8, False, retake_first_bar_up(a, b)) for a, b in ((1, 20), (21, 40))),
]
SIDE = {r.name: r.side for r in RULES}
DIPS = [r.name for r in RULES if r.dip]


def bar_end(t):
    return (datetime.combine(date.min, t) + timedelta(minutes=5)).time()


def facts_of(sessions, day):
    """The day's open and what the sessions before it say. sessions: {date: bars indexed by start time}."""
    past = [sessions[d] for d in sorted(sessions) if d < day]
    if not past:
        return None
    closes = [b.close.iloc[-1] for b in past]
    ranges = [b.high.max() - b.low.min() for b in past]
    mean = lambda values, n: float(np.mean(values[-n:])) if len(values) >= n else None
    last = past[-1]
    return Facts(sessions[day].open.iloc[0], last.open.iloc[0], last.high.max(), last.low.min(), closes[-1], closes[-2] if len(closes) > 1 else None,
                 mean(ranges, 20), mean(closes, 8), mean(closes, 20), mean(closes, 50), mean(closes[:-10], 50), closes)


def day_rows(day, sessions, quote):
    """One row per rule for a session. sessions: {ticker: {date: bars}}; quote(ticker, day, time) -> (bid, ask)."""
    rows, holder, until = [], None, OPEN  # until: when the holder's trade ends
    for rule in RULES:
        row = dict.fromkeys(COLUMNS)
        row.update(day=day.isoformat(), rule=rule.name, ticker=rule.ticker)
        rows.append(row)
        if session_close(day) != FULL_CLOSE:
            row.update(status="half-day", why="half-days are not traded")
            continue
        own = sessions[rule.ticker]
        bars = own.get(day)
        if bars is None or bars.index[0] != OPEN:
            row.update(status="NO DATA", why="no 09:30 bar")
            continue
        facts = facts_of(own, day)
        try:
            start, row["why"] = rule.find(facts, bars)
        except (TypeError, AttributeError):  # an average that does not exist yet
            row.update(status="NO DATA", why="not enough history")
            continue
        if start is None:
            row["status"] = "no signal"
            continue
        if not rule.in_slot:
            row["status"] = "watched"
        elif bar_end(start) < until:
            row.update(status="lost the slot", why=f"{row['why']}; {holder} has it")
        else:
            row["status"], holder, until = "TRADE", rule.ticker, rule.leave
        entry = bars.close[start]
        held = bars[[bar_end(t) <= rule.leave for t in bars.index]] if rule.leave != FULL_CLOSE else bars
        ends = held.index[-1]
        row.update(entry_time=bar_end(start).strftime("%H:%M"), exit_time=rule.leave.strftime("%H:%M"), entry_bar=round(entry, 4))
        row["shares"] = int(DOLLARS // entry)
        if rule.leave != bar_end(ends):
            row.update(status="NO DATA", why=f"{row['why']}; no bar ending {rule.leave:%H:%M}")
            continue  # the slot stays used: at 09:35 nobody knew that the exit would be missing
        leave = held.close.iloc[-1]
        near, far = (1, 0) if rule.side > 0 else (0, 1)  # of (bid, ask): a buy pays the ask and is sold at the bid
        enter, out = quote(rule.ticker, day, bar_end(start))[near], quote(rule.ticker, day, rule.leave)[far]
        row.update(exit_bar=round(leave, 4), entry_quote=enter, exit_quote=out,
                   net=round(rule.side * DOLLARS * (leave / entry - 1) - DOLLARS * rule.cost_bps / 1e4, 2))
        if enter and out:
            row["quotes"] = round(rule.side * DOLLARS * (out / enter - 1), 2)
    return rows


# --- market data ---
class Market:
    def __init__(self):
        from alpaca.data.historical import StockHistoricalDataClient
        self.client = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])

    def sessions(self, start, end, feed="sip", tickers=None):
        """{ticker: {date: 5-min bars of the session by start time}}, split-adjusted; finished bars only. tickers: all the rules' by default."""
        from alpaca.data.enums import Adjustment, DataFeed
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
        tickers = tickers or sorted({r.ticker for r in RULES})
        frame = self.client.get_stock_bars(StockBarsRequest(
            symbol_or_symbols=tickers, timeframe=TimeFrame(5, TimeFrameUnit.Minute), feed=DataFeed(feed),
            adjustment=Adjustment.SPLIT, start=pd.Timestamp(start, tz=NY).to_pydatetime(), end=end.to_pydatetime())).df
        out = {t: {} for t in tickers}
        if not len(frame):
            return out
        for ticker, bars in frame.groupby(level=0):
            bars = bars.droplevel(0)
            bars.index = bars.index.tz_convert(NY)
            for day, x in bars.groupby(bars.index.date):
                if ticker == "SPCX" and day < date(2026, 6, 12):  # the symbol was an ETF before
                    continue
                x = x[["open", "high", "low", "close", "volume"]].copy()
                x.index = x.index.time
                ended = [pd.Timestamp(datetime.combine(day, bar_end(t)), tz=NY) <= end for t in x.index]
                x = x[(x.index >= OPEN) & (x.index < session_close(day)) & ended]
                if len(x):
                    out[ticker][day] = x
        return out

    def quote(self, ticker, day, at):
        """(bid, ask) in force at a time of the day; at the close, the last one before it."""
        from alpaca.data.enums import DataFeed
        from alpaca.data.requests import StockQuotesRequest
        t = pd.Timestamp(datetime.combine(day, at), tz=NY)
        begin, end = (t - pd.Timedelta(seconds=5), t) if at == FULL_CLOSE else (t, t + pd.Timedelta(seconds=20))
        limit = None if at == FULL_CLOSE else 1000  # the last quote is wanted at the close, so all of them; else the first
        found = self.client.get_stock_quotes(StockQuotesRequest(symbol_or_symbols=ticker, feed=DataFeed.SIP, limit=limit,
                                                                start=begin.to_pydatetime(), end=end.to_pydatetime())).df
        if not len(found):
            return None, None
        found = found[(found.bid_price > 0) & (found.ask_price > found.bid_price)]
        if not len(found):
            return None, None
        q = found.iloc[-1 if at == FULL_CLOSE else 0]
        return float(q.bid_price), float(q.ask_price)


# --- commands ---
def with_history(market, first, end):
    """The full market's sessions from `first` on and the ones before it that the rules look back on."""
    sessions = market.sessions(first - timedelta(days=WARM_UP_DAYS), end)
    for ticker, days in LONG_WARM_UP.items():
        sessions.update(market.sessions(first - timedelta(days=days), end, tickers=[ticker]))
    return sessions


def read(path):
    return pd.read_csv(path, dtype={"day": str}) if path.exists() else pd.DataFrame(columns=COLUMNS)


def write(path, ledger):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".tmp")
    ledger.to_csv(part, index=False)
    part.replace(path)


def finished(days, now):
    """The sessions whose close is far enough back."""
    return [d for d in days if pd.Timestamp(datetime.combine(d, session_close(d)), tz=NY) + SETTLED <= now]


def log(path, first, now, market):
    ledger = read(path)
    done = set(ledger.day)
    incomplete = set(ledger.day[(ledger.status == "NO DATA") | (ledger.net.notna() & ledger.quotes.isna())])  # tried again
    sessions = with_history(market, first, now - SIP_DELAY)
    days = sorted({d for own in sessions.values() for d in own if d >= first})
    new = [d for d in finished(days, now) if d.isoformat() not in done or d.isoformat() in incomplete]
    for day in new:
        old = ledger[ledger.day == day.isoformat()].set_index("rule")
        rows = pd.DataFrame(day_rows(day, sessions, market.quote), columns=COLUMNS)
        for name in ("my_entry", "my_exit"):  # keep what was noted by hand
            rows[name] = rows.rule.map(old[name]) if len(old) else rows[name]
        ledger = pd.concat([ledger[ledger.day != day.isoformat()], rows], ignore_index=True)
    if new:
        write(path, ledger.sort_values("day", kind="stable"))
    print(f"{len(new)} session(s) added to {path}")
    return ledger[ledger.day.isin([d.isoformat() for d in new])]


def show(rows):
    for day, x in rows.groupby("day"):
        print(f"\n{day}")
        for r in x.itertuples():
            money = "" if pd.isna(r.net) else f"  {r.shares:.0f} sh {r.entry_bar:.2f} -> {r.exit_bar:.2f}  net {r.net:+.0f}"
            money += "" if pd.isna(r.quotes) else f", at quotes {r.quotes:+.0f}"
            print(f"  {r.status:14s}{r.rule:24s}{money}  ({r.why})")


def signal(now, market):
    """Prints the day's signals; returns the slot's trade, the midday dip (None without one) and the feed they were seen on."""
    day = now.date()
    if now.time() < time(9, 35):
        sys.exit("run it from 09:35 ET on: the entry is the close of the first 5-min bar")
    sessions, feed = with_history(market, day, now - SIP_DELAY), "full market"
    if not all(day in own for own in sessions.values()):
        feed = "IEX only, preliminary"
        for ticker, own in market.sessions(day, now, feed="iex").items():
            own = own.get(day)
            if own is not None:
                sessions[ticker][day] = own
    elif MIDDAY <= now.time() < (datetime.combine(day, MIDDAY) + SIP_DELAY).time():
        feed = "full market, the last bars IEX"
        for ticker, own in market.sessions(day, now, feed="iex").items():
            if day in own:
                full = sessions[ticker][day]
                sessions[ticker][day] = pd.concat([full, own[day][own[day].index > full.index[-1]]])
    if not any(day in own for own in sessions.values()):
        sys.exit(f"no bars for {day}: not a session, or the feed is late")
    holder, until, trades = None, OPEN, {}
    print(f"{day} {now:%H:%M} ET, prices: {feed}")
    for rule in RULES:
        bars = sessions[rule.ticker].get(day)
        if session_close(day) != FULL_CLOSE or bars is None or bars.index[0] != OPEN:
            print(f"  {rule.name:24s} not traded: half-day or no 09:30 bar")
            continue
        try:
            start, why = rule.find(facts_of(sessions[rule.ticker], day), bars)
        except (TypeError, AttributeError):
            start, why = None, "not enough history"
        action = "-"
        if start is not None:
            price = bars.close[start]
            words = ("BUY", "sell") if rule.side > 0 else ("SHORT", "cover")
            action = f"{words[0]} {int(DOLLARS // price)} {rule.ticker} at about {price:.2f} ({bar_end(start):%H:%M}), {words[1]} {rule.leave:%H:%M}"
            if rule.in_slot and bar_end(start) < until:
                action = f"signal, but {holder} has the slot"
            elif rule.in_slot:
                holder, until = rule.ticker, rule.leave
                trades[rule.dip] = dict(ticker=rule.ticker, text=f"{action} | {rule.name}")
                action = "SLOT: " + action
            else:
                action = "watch only: " + action
        print(f"  {rule.name:24s} {action}  ({why}; bars to {bar_end(bars.index[-1]):%H:%M})")
    if holder is None:
        print("  the slot has no trade today")
    return trades.get(False), trades.get(True), feed


# --- alerts ---
def send(message):
    from alpha_tech_tracker.op_momentum_strategy.config import _load_config, _notify
    _load_config()
    _notify(f"[fourth slot, paper] {message}")


def alerted(path, day):
    """What was sent for a day: ticker, the slot's trade; dip, the midday dip; result, True once its result went out."""
    seen = json.loads(path.read_text()) if path.exists() else {}
    return seen if seen.get("day") == day.isoformat() else dict(day=day.isoformat(), ticker=None)


def note_alert(path, seen):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(seen))


def alert_signal(path, day, trade, feed, key="ticker"):
    """Once per trade: a run that finds the trade already sent says nothing, one that finds another or none corrects it."""
    seen = alerted(path, day)
    before = seen.get(key)
    ticker = trade and trade["ticker"]
    if ticker == before:
        return
    text = trade["text"] if trade else f"no {'midday dip' if key == 'dip' else 'trade'} today after all"
    if before:
        text = f"CORRECTION, not {before}: {text}"
    note_alert(path, dict(seen, **{key: ticker}))  # before sending: rather one alert lost than one a run
    send(f"{text} ({feed})")


def alert_result(path, ledger, day):
    """Once a day, also when the day was logged before without an alert or is logged again."""
    seen = alerted(path, day)
    if seen.get("result"):
        return
    trades = ledger[(ledger.status == "TRADE") & ledger.net.notna()]
    for r in trades[trades.day == day.isoformat()].itertuples():
        same = trades[trades.rule.isin(DIPS) == (r.rule in DIPS)]
        note_alert(path, dict(seen, result=True))
        send(f"{r.ticker} {r.shares:.0f} sh {r.entry_bar:.2f} -> {r.exit_bar:.2f}: {r.net:+.0f} after costs | "
             f"{'midday dip ' if r.rule in DIPS else ''}total {same.net.sum():+.0f} in {len(same)} trades")


def fill(path, day, name, entry, leave):
    ledger = read(path)
    of_day = ledger[(ledger.day == day) & ledger.net.notna()]
    rows = of_day.index[of_day.ticker.str.upper().eq(name.upper()) | of_day.rule.str.upper().eq(name.upper())]
    if not len(rows):
        sys.exit(f"no logged trade of {name} on {day}: run `log` first, or check the name. Logged: {', '.join(of_day.rule) or 'none'}")
    if len(rows) > 1:
        sys.exit("which one? give the rule's name in quotes: " + ", ".join(f'"{r}"' for r in ledger.rule[rows]))
    ledger.loc[rows[0], ["my_entry", "my_exit"]] = [entry, leave]
    write(path, ledger)
    r = ledger.loc[rows[0]]
    side = SIDE[r.rule]
    print(f"{r.rule}: yours {side * DOLLARS * (leave / entry - 1):+.0f}, bars {side * DOLLARS * (r.exit_bar / r.entry_bar - 1):+.0f} before costs")


def report(path):
    ledger = read(path)
    if not len(ledger):
        sys.exit(f"{path} is empty: run `log` first")
    print(f"{ledger.day.nunique()} sessions, {ledger.day.min()} to {ledger.day.max()}; $ on $10k a trade")
    dip, trade = ledger.rule.isin(DIPS), ledger.status == "TRADE"
    groups = [("THE SLOT, without the midday dip", ledger[trade & ~dip]), ("THE MIDDAY DIP, last in the slot", ledger[trade & dip])]
    groups += [(r.name + ("" if r.in_slot else " (watched)"), ledger[(ledger.rule == r.name) & ledger.net.notna()]) for r in RULES]
    print(f"{'':36s}{'trades':>7s}{'won':>6s}{'net':>9s}{'a trade':>9s}{'at quotes':>11s}{'a trade':>9s}{'worst':>8s}")
    for name, x in groups:
        if not len(x):
            print(f"{name:36s}{0:7d}")
            continue
        print(f"{name:36s}{len(x):7d}{(x.net > 0).mean():6.0%}{x.net.sum():+9.0f}{x.net.mean():+9.0f}{x.quotes.sum():+11.0f}"
              f"{x.quotes.mean():+9.0f}{x.net.min():+8.0f}")
    mine = ledger[ledger.my_entry.notna() & ledger.my_exit.notna() & ledger.net.notna()]
    if len(mine):
        dollars = mine.rule.map(SIDE) * DOLLARS
        own, bars = dollars * (mine.my_exit / mine.my_entry - 1), dollars * (mine.exit_bar / mine.entry_bar - 1)
        print(f"your fills: {len(mine)} trades {own.sum():+.0f}, {(bars - own).mean() / DOLLARS * 1e4:+.1f} bps a trade behind the bar closes")
    lost, late = (ledger[(ledger.status == "lost the slot") & k] for k in (~dip, dip))
    print(f"signals that lost the slot: {len(lost)} ({lost.net.sum():+.0f}), midday dips {len(late)} ({late.net.sum():+.0f}); rows without data: {(ledger.status == 'NO DATA').sum()}; "
          f"trades without quotes: {(ledger.net.notna() & ledger.quotes.isna()).sum()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ledger", type=Path, default=LEDGER)
    parser.add_argument("--start", type=date.fromisoformat, default=FIRST_DAY, help="first session of the log")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("signal", "log"):
        commands.add_parser(name).add_argument("--notify", action="store_true")
    commands.add_parser("report")
    noted = commands.add_parser("fill")
    noted.add_argument("day")
    noted.add_argument("name", help="ticker, or the rule's name when a ticker has two trades that day")
    noted.add_argument("entry", type=float)
    noted.add_argument("exit", type=float)
    args = parser.parse_args()
    now = pd.Timestamp.now(tz=NY)
    alerts = args.ledger.with_name("alerted.json")
    if args.command == "signal":
        trade, dip, feed = signal(now, Market())
        if args.notify:
            alert_signal(alerts, now.date(), trade, feed)
            alert_signal(alerts, now.date(), dip, feed, key="dip")
    elif args.command == "log":
        added = log(args.ledger, args.start, now, Market())
        show(added)
        if args.notify:
            alert_result(alerts, read(args.ledger), now.date())
    elif args.command == "fill":
        fill(args.ledger, args.day, args.name, args.entry, args.exit)
    else:
        report(args.ledger)


if __name__ == "__main__":
    main()
