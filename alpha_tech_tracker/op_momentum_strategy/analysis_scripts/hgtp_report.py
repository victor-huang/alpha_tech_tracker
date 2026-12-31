"""How the high-growth ticker patterns engine is doing, from its own files (trades CSVs and decision logs in logs/).

  each rule against its backtest, the money the additions made apart, the whole book against its stop rule, fills against the
  prices the signals had. The thresholds are worked out from the frozen backtest ledger (backtest_result/hgtp_baseline).

  --enforce            when the stop rule has fired, write the pause file: the engine then sends no entries
  --reviewed "TEXT"    you have looked at it: removes the pause file; what was sold before no longer counts for the stop rule.
                       Also for a new start, such as from paper to live
  --notify             the short version by Telegram / SMS; also when nothing was traded
  --recompute DAY      that session once more from Alpaca's bars, and what the engine did otherwise
  --broker             the day's P&L against the fills at the broker (the config's account, accounts.json)
  --character          gap-fill rate, range and price of the book's tickers: what the rules live from

Rule results are in $ per $10k put in, as in the backtest, which charges 15 bps a round trip; live fills carry their own cost,
mock fills carry none.
usage: hgtp_report.py [--mock] [--day DAY] [--since DAY] [--config FILE] [--logs FOLDER] [the flags above]"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.config import load_config  # noqa: E402
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET, is_trading_day  # noqa: E402

OP = ROOT / "alpha_tech_tracker" / "op_momentum_strategy"
LOGS = ROOT / "logs"
LEDGERS = OP / "backtest_result" / "hgtp_baseline"
BASELINES = tuple(LEDGERS / f"live_signals{of}.csv" for of in ("_2026-12-31", "_2026-12-28", ""))  # the book as it is now, then the ones before
FOURTH_SLOT = LEDGERS / "fourth_slot_signals.csv"
UNIT = 10_000  # $ a trade, in the backtest and here
DRAWS = 20_000
JUDGE, JUDGE_LONG = 30, 60  # trades
OFTEN_NEGATIVE = 0.2  # a rule whose mean of 30 trades is below zero more often than that is judged on 60
STOP_DROP, STOP_TRADES = 0.25, 250  # of the capital below the peak; trades after which the book has to be above zero
SAME_BET = ({"QBTS:gap_trend_agree", "RGTI:gap_trend_agree"},)
FADE_NAMES, MIN_FILL_RATE, FILL_SESSIONS, BIG_GAP, MIN_ADR_PCT = ("BE", "CRWD", "ALAB"), 0.5, 180, 0.5, 5.0
ENTRIES, EXITS = {"BUY": 1, "SHORT": -1}, ("SELL", "COVER")
SPREAD_BPS = 15


# --- the engine's files -----------------------------------------------------------------------


def load_trades(folder, prefix, first=None, last=None):
    """(one row for each trade of the engine, by the day of its entry; what each exit booked, by its own day). `own` is the
    P&L of the entry's shares, `added` that of each addition: {name: $}. `unpriced`: shares sold by hand whose price nobody
    knows."""
    trades, current, booked = [], {}, []
    for day, path in _files(folder, prefix, "trades"):
        if last is not None and day > last:
            break
        with path.open(newline="") as handle:
            for row in csv.DictReader(handle):
                key, shares = (row["ticker"], row["setup"]), int(float(row["shares"] or 0))
                price, pnl = _number(row["price"]), _number(row["pnl"])
                if row["action"] in ENTRIES and not row["order"].startswith("add:"):
                    current[key] = dict(day=day, time=datetime.fromisoformat(row["time"]), key=":".join(key),
                                        ticker=row["ticker"], side=ENTRIES[row["action"]],
                                        shares=shares, entry=price, wanted=_number(row["signal_price"]), adds=[], exits=[],
                                        unpriced=0, pnl=0.0)
                    trades.append(current[key])
                elif row["action"] in ENTRIES and key in current:
                    current[key]["adds"].append((row["order"][4:], shares, price))
                elif row["action"] in EXITS and row["order"] != "FAILED":
                    entered = current[key]["day"] if key in current else None
                    booked.append(dict(day=day, time=datetime.fromisoformat(row["time"]), key=":".join(key), entered=entered,
                                       pnl=pnl or 0.0))
                    if key not in current:
                        continue
                    trade = current[key]
                    trade["exits"].append((shares, price, _number(row["signal_price"]), row["order"]))
                    trade["unpriced"] += shares if price is None or pnl is None else 0
                    trade["pnl"] += pnl or 0.0
    rows = [_finish(t) for t in trades]
    kept, booked = ([r for r in part if first is None or r["day"] >= first] for part in (rows, booked))
    return pd.DataFrame(kept, columns=["day", "time", "key", "ticker", "side", "shares", "entry", "wanted", "exit", "exit_wanted",
                                       "open_shares", "unpriced", "pnl", "own", "added", "per_unit"]), booked


def _finish(t):
    priced = [(n, p) for n, p, _, _ in t["exits"] if p is not None]
    sold = sum(n for n, _ in priced)
    out = sum(n * p for n, p in priced) / sold if sold else None
    added = defaultdict(float)
    for name, shares, price in t.pop("adds"):
        t["open_shares"] = t.get("open_shares", 0) + shares
        added[name] += 0.0 if out is None else t["side"] * (out - price) * shares
    exits = t.pop("exits")
    t["open_shares"] = t.get("open_shares", 0) + t["shares"] - sum(n for n, *_ in exits)
    t["exit"], t["exit_wanted"] = out, next((w for _, _, w, _ in exits if w is not None), None)
    t["added"] = dict(added)
    t["own"] = t["pnl"] - sum(added.values())
    t["per_unit"] = t["own"] / (t["shares"] * t["entry"]) * UNIT if t["shares"] and t["entry"] else 0.0
    return t


def load_decisions(folder, prefix, first=None, last=None):
    """The rows of the decision logs; of a rule or addition written twice on a day the last one."""
    frames = [pd.read_csv(path, dtype={"config": str, "commit": str}, keep_default_na=False, na_values=[""])
              for day, path in _files(folder, prefix, "decisions")
              if (first is None or day >= first) and (last is None or day <= last)]
    if not frames:
        return pd.DataFrame(columns=["session", "entry", "kind", "name", "ticker", "mode", "outcome", "price", "shares", "side"])
    rows = pd.concat(frames, ignore_index=True)
    return rows.drop_duplicates(["session", "kind", "name", "ticker"], keep="last").reset_index(drop=True)


def _files(folder, prefix, kind):
    out = []
    for path in Path(folder).glob(f"{prefix}_{kind}_*.csv"):
        try:
            out.append((date.fromisoformat(path.stem[len(f"{prefix}_{kind}_"):]), path))
        except ValueError:
            continue
    return sorted(out)


def _usd(amount, digits=0) -> str:
    return f"{'-' if round(amount, digits) < 0 else '+'}${abs(amount):,.{digits}f}"


def _number(text):
    return None if text in ("", None) else float(text)


# --- the rules against their backtest ------------------------------------------------------------


def thresholds(baseline):
    """{rule: what its backtest says}. baseline: the ledger's taken trades, in order. p5 is of the mean of so many trades
    drawn from the rule's own."""
    out = {}
    for key, usd in _by_rule(baseline).items():
        means = {n: np.random.default_rng(0).choice(usd, (DRAWS, n)).mean(1) for n in (JUDGE, JUDGE_LONG)}
        n = JUDGE_LONG if np.mean(means[JUDGE] < 0) > OFTEN_NEGATIVE else JUDGE
        out[key] = dict(trades=len(usd), mean=usd.mean(), sd=usd.std(ddof=1), win=np.mean(usd > 0),
                        drop=_drawdown(usd), judge=n, p5=np.percentile(means[n], 5))
    return out


def read_baseline(paths=BASELINES, fourth_slot=()):
    """The taken trades of each rule, from the first ledger that has the rule; of the fourth slot's rules from its own ledger."""
    out = []
    for path in ((FOURTH_SLOT,) if fourth_slot else ()) + tuple(paths):
        ledger = pd.read_csv(path, parse_dates=["day"])
        if path == FOURTH_SLOT:
            ledger = ledger[(ledger.ticker + ":" + ledger.rule).isin(fourth_slot)]
        known = {key for part in out for key in part.ticker + ":" + part.rule}
        out.append(ledger[ledger.taken & ~(ledger.ticker + ":" + ledger.rule).isin(known)])
    return pd.concat(out, ignore_index=True)


def _by_rule(ledger):
    return {f"{t}:{r}": g.pct.values * UNIT / 100 for (t, r), g in ledger.groupby(["ticker", "rule"], sort=False)}


def _drawdown(usd):
    """The largest fall from a peak, as a negative number."""
    curve = np.r_[0.0, np.cumsum(usd)]
    return float((curve - np.maximum.accumulate(curve)).min())


def judge_rule(usd, limits):
    """Why this rule should be paused, or None. usd: its live results per $10k, in order."""
    n = limits["judge"]
    if len(usd) >= n and np.mean(usd[-n:]) < limits["p5"]:
        return f"last {n} trades {_usd(np.mean(usd[-n:]))} a trade, below {_usd(limits['p5'])}"
    if _drawdown(usd) < 2 * limits["drop"]:
        return f"drawdown {_usd(_drawdown(usd))}, more than twice the backtest's {_usd(limits['drop'])}"
    return None


# --- the whole book ----------------------------------------------------------------------------------


def book_days(trades, booked, after=None):
    """(P&L by the day of the exits, trades by the day of their entry); after: only what happened after that moment"""
    pnl, count = defaultdict(float), defaultdict(int)
    for t in trades.itertuples():
        if after is None or t.time > after:
            pnl[t.day] += 0.0
            count[t.day] += 1
    for row in booked:
        if after is None or row["time"] > after:
            pnl[row["day"]] += row["pnl"]
    days = sorted(pnl)
    return pd.Series([pnl[d] for d in days], index=days, dtype=float), pd.Series([count[d] for d in days], index=days, dtype=int)


def stop_rule(daily, counts, capital):
    """Why the book has to stop until the user has looked at it, or None. It has fired when that was so after any day."""
    total = peak = trades = 0.0
    for day in daily.index:
        total, trades = total + daily[day], trades + counts[day]
        peak = max(peak, total)
        if peak - total >= STOP_DROP * capital:
            return f"{day}: P&L {_usd(total)}, ${peak - total:,.0f} below its peak ({STOP_DROP:.0%} of ${capital:,.0f} is the limit)"
        if trades >= STOP_TRADES and total < 0:
            return f"{day}: P&L {_usd(total)} after {trades:.0f} trades"
    return None


class Review:
    """The pause file and when the user has looked at the book."""

    def __init__(self, folder, prefix):
        self.pause = Path(folder) / f"{prefix}_pause"
        self.path = Path(folder) / f"{prefix}_reviews.jsonl"

    def last(self):
        """The stop rule counts what was bought and sold after this moment; None: everything."""
        try:
            return datetime.fromisoformat(json.loads(self.path.read_text().splitlines()[-1])["at"])
        except (FileNotFoundError, IndexError):
            return None

    def done(self, at, note):
        with self.path.open("a") as handle:
            handle.write(json.dumps({"at": at.isoformat(timespec="seconds"), "note": note, "paused": self.reason()}) + "\n")
        if self.pause.exists():
            self.pause.unlink()

    def reason(self):
        return self.pause.read_text().strip() if self.pause.exists() else None

    def stop(self, why):
        """True when the pause is new. One that is there already keeps its text."""
        if self.pause.exists():
            return False
        self.pause.parent.mkdir(parents=True, exist_ok=True)
        self.pause.write_text(f"stop rule: {why}\n")
        return True


# --- the report ----------------------------------------------------------------------------------------


def rules_table(trades, limits):
    lines = [f"{'rule':28s} {'trades':>6s} {'$/trade':>8s} {'backtest':>8s} {'win':>4s} {'(bt)':>5s} {'last N':>7s} {'p5':>6s} "
             f"{'drawdown':>8s} {'limit':>8s}"]
    flags = []
    for key in sorted(set(limits) | set(trades.key), key=lambda k: -limits.get(k, {}).get("mean", 0)):
        usd, known = trades[trades.key == key].per_unit.values, limits.get(key)
        if known is None:
            lines.append(f"{key:28s} {len(usd):6d} {np.mean(usd):+8,.0f}   not in the backtest")
            continue
        n = known["judge"]
        recent = f"{np.mean(usd[-n:]):+7,.0f}" if len(usd) >= n else f"{len(usd):4d}/{n}"
        mean, win = (f"{np.mean(usd):+8,.0f}", f"{np.mean(usd > 0):4.0%}") if len(usd) else (" " * 8, " " * 4)
        lines.append(f"{key:28s} {len(usd):6d} {mean} {known['mean']:+8,.0f} {win} {known['win']:5.0%} {recent:>7s} "
                     f"{known['p5']:+6,.0f} {_drawdown(usd):8,.0f} {2 * known['drop']:8,.0f}")
        why = judge_rule(usd, known)
        if why:
            flags.append(f"PAUSE {key}? {why} (mode: off in the config is yours to set)")
    return lines, flags


def additions_lines(trades, decisions):
    """The live additions from the trades CSVs; the shadow ones at the exit their position had."""
    lines, total, count = [], defaultdict(float), defaultdict(int)
    for added in trades.added:
        for name, usd in added.items():
            total[name], count[name] = total[name] + usd, count[name] + 1
    lines += [f"  {name:20s} live    {count[name]:4d} additions  {_usd(total[name])}" for name in sorted(total)]
    shadow = decisions[(decisions.kind == "addition") & (decisions["mode"] == "shadow")]
    exits = {(str(t.day), t.ticker): t.exit for t in trades.itertuples() if t.exit is not None and not np.isnan(t.exit)}
    for name, rows in shadow.groupby("name"):
        known = [r for r in rows.itertuples() if (r.session, r.ticker) in exits]
        usd = sum(r.side * (exits[r.session, r.ticker] - r.price) * r.shares for r in known)
        lines.append(f"  {name:20s} shadow  {len(known):4d} additions  {_usd(usd)}  before costs")
    return lines


def same_bet_lines(trades):
    out = []
    for pair in SAME_BET:
        rows = trades[trades.key.isin(pair)]
        both = [g for _, g in rows.groupby(["day", "side"]) if len(g) == len(pair)]
        if both:
            out.append(f"  {' + '.join(sorted(pair))}: the same way on {len(both)} days, one bet each: "
                       f"{_usd(sum(g.pnl.sum() for g in both))}")
    return out


def fill_lines(trades):
    """In bps, positive = worse than the signal's price."""
    rows = trades[trades.entry.notna() & trades.wanted.notna()]
    if rows.empty:
        return []
    entry = rows.side * (rows.entry.astype(float) / rows.wanted.astype(float) - 1) * 1e4
    done = rows[rows.exit.notna() & rows.exit_wanted.notna()]
    out = -done.side * (done.exit.astype(float) / done.exit_wanted.astype(float) - 1) * 1e4
    lines = [f"  entry {entry.mean():+.1f} bps against the decision bar's close (median {entry.median():+.1f}), exit {out.mean():+.1f} "
             f"against the price the exit was given at; the backtest charges {SPREAD_BPS} for both"]
    worst = entry.groupby(rows.key).agg(["mean", "size"]).sort_values("mean", ascending=False)
    lines += [f"  {key:28s} entry {r['mean']:+6.1f} bps over {r['size']:.0f} trades" for key, r in worst.iterrows() if r["mean"] > SPREAD_BPS]
    return lines


def day_lines(day, trades, booked, decisions, fourth=()):
    """What happened on one day: every trade, what was left of earlier ones, and the signals that became none. fourth: the
    fourth slot's rules."""
    lines = []
    for t in trades[trades.day == day].itertuples():
        extra = "".join(f", {name} {_usd(usd)}" for name, usd in t.added.items())
        left = f", {t.open_shares} shares STILL OPEN" if t.open_shares else ""
        left += f", {t.unpriced} sold by hand at an unknown price" if t.unpriced else ""
        end = "" if t.exit is None or np.isnan(t.exit) else f" -> {t.exit:.2f}"
        lines.append(f"  {'long ' if t.side == 1 else 'short'} {t.key} x{t.shares} {t.entry:.2f}{end}  {_usd(t.own)}{extra}{left}{' (fourth slot)' if t.key in fourth else ''}")
    lines += [f"  closed {row['key']} of {row['entered'] or 'an unknown day'}  {_usd(row['pnl'])}" for row in booked
              if row["day"] == day and row["entered"] != day]
    today = decisions[(decisions.session == day.isoformat()) & (decisions.kind == "rule")]
    traded = set(trades[trades.day == day].key)
    for r in today.itertuples():
        if r.outcome == "taken" and r.name not in traded:
            lines.append(f"  not   {r.name} {r.entry}: its order failed or never filled")
        if r.outcome != "taken" and r.outcome != "no signal" and r.outcome != "other stage":
            lines.append(f"  not   {r.name} {r.entry}: {r.outcome}")
    return lines


def missing_rules(day, config, decisions):
    """Rules without a row on a day the engine should have decided them."""
    rows = decisions[(decisions.session == day.isoformat()) & (decisions.kind == "rule")]
    return [r.key for r in config.active_rules if r.key not in set(rows.name)]


# --- once more, and at the broker -----------------------------------------------------------------------


def recompute(config, day, trades, decisions, bars=None):
    """What the engine did otherwise than the same strategy on Alpaca's bars, one text each."""
    from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.hgtp_replay import HISTORY_DAYS, run_day
    from alpha_tech_tracker.op_momentum_strategy.strategies.history import AlpacaBars
    start = ET.localize(datetime.combine(day - timedelta(days=HISTORY_DAYS + 5), time(0)))
    end = ET.localize(datetime.combine(day, time(16, 0)))
    tickers = config.tickers + config.reference_tickers
    frames = (bars or AlpacaBars()).five_minutes(tickers, start, end)
    lacking = [t for t in tickers if t not in frames]
    if lacking:
        return [f"no bars at Alpaca for {', '.join(lacking)}: not compared"]
    _, signals, positions, _ = run_day(config, day, frames)
    return differences(day, signals, positions, trades, decisions)


def differences(day, signals, positions, trades, decisions):
    log = decisions[(decisions.session == day.isoformat()) & (decisions.kind == "rule")].set_index("name")
    mine = {t.key: t for t in trades[trades.day == day].itertuples()}
    theirs = {":".join(key.split("|")[:2]): p for key, p in positions.items()}
    out = []
    for key in sorted(set(signals) | set(mine) | {n for n, r in log.iterrows() if r.outcome == "taken"}):
        want = signals[key].outcome if key in signals else "no signal"
        got = log.outcome[key] if key in log.index else "nothing in the decision log"
        close = "" if key not in log.index or pd.isna(log.distance[key]) else f" (distance to the cutoff {log.distance[key]:+.3f})"
        if want != got:
            out.append(f"{key}: engine {got}{close}, recomputed {want}")
        elif want == "taken" and key not in mine:
            out.append(f"{key}: the entry never filled")
        if key in mine and key in theirs and mine[key].entry and mine[key].exit and theirs[key].simulated_exit_mid is not None:
            t, p = mine[key], theirs[key]
            entry = t.side * (t.entry / float(signals[key].signal.entry_price) - 1) * 1e4
            leave = -t.side * (t.exit / float(p.simulated_exit_mid) - 1) * 1e4
            if max(abs(entry), abs(leave)) >= 0.05:
                out.append(f"{key}: entry {entry:+.1f} bps, exit {leave:+.1f} bps worse than recomputed")
    return out


def broker_line(config, day, pnl):
    from alpha_tech_tracker.op_momentum_strategy.accounts import load_account
    from alpha_tech_tracker.op_momentum_strategy.fetch_broker_pnl import _ALPACA_PAPER_URL, _ALPACA_URL, fetch_alpaca_daily_pnl
    account = load_account(config.account)
    found = fetch_alpaca_daily_pnl({"alpaca": {"api_key": account.api_key, "secret_key": account.secret_key,
                                               "base_url": _ALPACA_URL if account.live else _ALPACA_PAPER_URL}}, day, day)
    at = found.get(day.isoformat(), {"pnl": 0.0, "fees": 0.0, "flat": True})
    before_fees = at["pnl"] - at["fees"]
    verdict = "the same" if abs(before_fees - pnl) < 0.5 else "DIFFERENT"
    return (f"broker {_usd(before_fees, 2)}, engine {_usd(pnl, 2)}: {verdict}; fees {_usd(at['fees'], 2)}"
            + ("" if at["flat"] else "; the broker did not end the day FLAT"))


def character_lines(config, day, bars=None):
    from alpha_tech_tracker.op_momentum_strategy.strategies.history import AlpacaBars
    start = ET.localize(datetime.combine(day - timedelta(days=330), time(0)))
    frames = (bars or AlpacaBars()).days(config.tickers, start, ET.localize(datetime.combine(day, time(23))))
    lines = []
    for ticker in config.tickers:
        frame = frames.get(ticker)
        if frame is None or len(frame) < 21:
            lines.append(f"  {ticker:6s} no daily bars")
            continue
        adr = (frame.High - frame.Low).rolling(20).mean()
        gap = (frame.Open - frame.Close.shift(1)) / adr.shift(1)
        big = (gap.abs() > BIG_GAP)[-FILL_SESSIONS:]
        filled = (np.sign(frame.Close - frame.Open) == -np.sign(gap))[-FILL_SESSIONS:][big]
        price, spread = frame.Close.iloc[-1], adr.iloc[-1] / frame.Close.iloc[-1] * 100
        warn = [f"price ${price:.2f} below $10"] if price < 10 else []
        warn += [f"range below {MIN_ADR_PCT:.0f}%"] if spread < MIN_ADR_PCT else []
        warn += ["its gaps no longer fill"] if ticker in FADE_NAMES and len(filled) >= 15 and filled.mean() < MIN_FILL_RATE else []
        lines.append(f"  {ticker:6s} ${price:9.2f}  range {spread:4.1f}%  big gaps closed against {filled.mean():4.0%} of {len(filled):3d}"
                     + (f"  <- {', '.join(warn)}" if warn else ""))
    return lines


def _asked(failed, alerts, ask, *args):
    """ask(*args), or None and an alert: without the web the rest of the report still goes out."""
    try:
        return ask(*args)
    except Exception as exc:  # without its text: it could have a key in it
        alerts.append(f"{failed} ({type(exc).__name__})")
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mock", action="store_true", help="the files of the engine with mock fills")
    parser.add_argument("--day", type=date.fromisoformat, default=datetime.now(ET).date())
    parser.add_argument("--since", type=date.fromisoformat, help="trades from this day on (default: all)")
    parser.add_argument("--config", help="default: LOGS/hgtp_engine_config.json")
    parser.add_argument("--logs", default=str(LOGS))
    parser.add_argument("--enforce", action="store_true")
    parser.add_argument("--reviewed", metavar="TEXT")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--recompute", type=date.fromisoformat, metavar="DAY")
    parser.add_argument("--broker", action="store_true")
    parser.add_argument("--character", action="store_true")
    args = parser.parse_args(argv)
    if args.broker and args.mock:
        parser.error("mock fills are at no broker")
    prefix = "hgtp_engine_mock" if args.mock else "hgtp_engine"
    config = load_config(args.config or Path(args.logs) / "hgtp_engine_config.json")
    review = Review(args.logs, prefix)
    if args.reviewed is not None:
        if not args.reviewed.strip():
            parser.error("--reviewed needs a few words on what you decided")
        now = datetime.now(ET)
        at = now if args.day >= now.date() else ET.localize(datetime.combine(args.day, time(23, 59)))
        review.done(at, args.reviewed.strip())
        print(f"Noted. The engine may send entries again; the stop rule counts from {at:%Y-%m-%d %H:%M} on.")
        return 0
    from alpha_tech_tracker.op_momentum_strategy.config import _load_config, _notify
    if args.notify or args.recompute or args.character:
        _load_config()

    trades, booked = load_trades(args.logs, prefix, args.since, args.day)
    decisions = load_decisions(args.logs, prefix, args.since, args.day)
    daily, counts = book_days(trades, booked)
    print(f"High-growth ticker patterns, {'mock fills' if args.mock else 'account ' + config.account}, to {args.day}\n")

    # the stop rule sees every trade since the last review, whatever --since says
    since = review.last()
    fired = stop_rule(*book_days(*load_trades(args.logs, prefix, last=args.day), after=since), config.capital)
    is_new = bool(fired) and args.enforce and review.stop(fired)

    alerts = [f"STOP RULE {fired}"] if fired else []
    if review.reason() is not None:
        alerts.append(f"PAUSED, no entries: {review.reason() or 'no reason given'}")
    unpriced = int(trades.unpriced.sum()) if len(trades) else 0
    if unpriced:
        alerts.append(f"{unpriced} shares were sold at a price the engine doesn't know: the P&L is not complete")
    still_open = trades[(trades.open_shares != 0)] if len(trades) else trades
    if len(still_open):
        alerts.append("still open: " + ", ".join(f"{t.key} x{t.open_shares} of {t.day}" for t in still_open.itertuples()))
    fourth = {r.key for r in config.fourth_slot_rules}
    limits = thresholds(read_baseline(fourth_slot=fourth))
    table, flags = rules_table(trades[~trades.key.isin(fourth)], {k: v for k, v in limits.items() if k not in fourth})
    fourth_table, more = rules_table(trades[trades.key.isin(fourth)], {k: v for k, v in limits.items() if k in fourth})
    alerts += flags + more

    today = day_lines(args.day, trades, booked, decisions, fourth)
    todays = float(daily.get(args.day, 0.0))
    print(f"{args.day}: {_usd(todays)} in {int(counts.get(args.day, 0))} trades")
    print("\n".join(today or ["  no trades, no signals"]))
    now = datetime.now(ET)
    decided = args.day < now.date() or now.time() > time(max(r.entry for r in config.active_rules).hour + 1)
    lacking = missing_rules(args.day, config, decisions) if is_trading_day(args.day) and decided else []
    if lacking:
        alerts.append(f"no decision was written for {len(lacking)} of {len(config.active_rules)} rules: {', '.join(lacking)}")
    total = float(daily.sum())
    print()
    for name, capital, part in (("Book", config.capital, False), (f"Fourth slot ({config.fourth_slot})", config.capital / config.slots, True)):
        if part and not fourth:
            continue
        usd, count = book_days(trades[trades.key.isin(fourth) == part], [row for row in booked if (row["key"] in fourth) == part])
        print(f"{name}: {_usd(usd.sum())} in {int(count.sum())} trades on {int((count > 0).sum())} days, deepest fall "
              f"{_usd(_drawdown(usd.values))}, capital ${capital:,.0f}")
    print(f"Stop rule{'' if since is None else f' (since {since:%Y-%m-%d %H:%M})'}: {fired or 'not fired'}")
    print(f"\nRules, $ per ${UNIT:,} put in:")
    print("\n".join(table))
    if fourth:
        print("\nThe fourth slot's rules:")
        print("\n".join(fourth_table))
    for title, lines in (("Additions", additions_lines(trades, decisions)), ("Same bet", same_bet_lines(trades)),
                         ("Fills", fill_lines(trades))):
        if lines:
            print(f"\n{title}:")
            print("\n".join(lines))
    if args.character:
        lines = _asked("no daily bars", alerts, character_lines, config, args.day)
        if lines is not None:
            print("\nTickers:")
            print("\n".join(lines))
    if args.recompute and is_trading_day(args.recompute):
        found = _asked("the day could not be recomputed", alerts, recompute, config, args.recompute, trades, decisions)
        if found is not None:
            print(f"\n{args.recompute} recomputed on Alpaca's bars:")
            print("\n".join("  " + line for line in found or ["the same"]))
    if args.broker:
        line = _asked("no answer from the broker", alerts, broker_line, config, args.day, todays)
        if line is not None:
            print(f"\n{line}")
            if "DIFFERENT" in line or "FLAT" in line:
                alerts.append(line)
    if alerts:
        print("\n!! " + "\n!! ".join(alerts))
    if args.notify or is_new:
        name = "high-growth engine (mock)" if args.mock else "high-growth engine"
        _notify("\n".join([f"{name} {args.day}: {_usd(todays)}, total {_usd(total)} in {int(counts.sum())} trades"]
                          + [line.strip() for line in today] + [f"!! {a}" for a in alerts]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
