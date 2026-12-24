"""Is the high-growth ticker patterns engine running, and do its bars come in? For cron, apart from the engine: an engine that
never started can't say so. It alerts when something is wrong and says nothing else.

  before the open (e.g. 09:20 ET)  the process is there, and it has prepared today's session
  after it (e.g. 09:41 and 10:15)  also: each ticker had a bar lately

usage: python -m alpha_tech_tracker.op_momentum_strategy.high_growth_patterns.heartbeat [--mock] [--logs FOLDER] [--no-notify]"""
import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

from ..cli.daemon import _LOG_DIR, _is_running, _read_pid
from ..wave_strategy.session import BAR_MINUTES, ET, MARKET_OPEN, _now_et, is_trading_day, session_close
from .config import load_config

LATE = timedelta(minutes=BAR_MINUTES + 2)  # after a bar has started, it has to be there
FIRST_CHECK = timedelta(minutes=BAR_MINUTES + 2)  # after the open


def problems(folder, prefix, now, config):
    """What is wrong, one text each; nothing on days and at times without a session."""
    folder, close = Path(folder), session_close(now.date())
    if not is_trading_day(now.date()) or now.time() >= close:
        return []
    pid = _read_pid(str(folder / f"{prefix}.pid"))
    if pid is None or not _is_running(pid):
        return ["the engine is not running"]
    try:
        state = json.loads((folder / f"{prefix}_state.json").read_text())
    except (OSError, ValueError):
        state = {}
    if state.get("session") != now.date().isoformat():
        return ["the engine is running but has not prepared today's session"]
    if now < ET.localize(datetime.combine(now.date(), MARKET_OPEN)) + FIRST_CHECK:
        return []
    # the start of the last bar that must have come by now
    due = now - LATE
    due = due.replace(minute=due.minute - due.minute % BAR_MINUTES, second=0, microsecond=0)
    seen = {t: datetime.fromisoformat(stamp) for t, stamp in state.get("bars_seen", {}).items()}
    late = [t for t in config.tickers + config.reference_tickers if t not in seen or seen[t] < due]
    if not late:
        return []
    everyone = len(late) == len(config.tickers + config.reference_tickers)
    return [f"no {due:%H:%M} bar of {'any ticker' if everyone else ', '.join(late)}" + ("" if everyone else " (halted, or the feed)")]


def main(argv=None, now=None):
    from ..config import _load_config, _notify
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mock", action="store_true", help="the engine with mock fills")
    parser.add_argument("--logs", default=_LOG_DIR)
    parser.add_argument("--config", help="default: LOGS/hgtp_engine_config.json")
    parser.add_argument("--no-notify", action="store_true", help="print only")
    args = parser.parse_args(argv)
    prefix = "hgtp_engine_mock" if args.mock else "hgtp_engine"
    try:
        config = load_config(args.config or Path(args.logs) / "hgtp_engine_config.json")
        found = problems(args.logs, prefix, now or _now_et(), config)
    except Exception as exc:  # a check that fails must not look like a healthy engine
        found = [f"the check itself failed ({type(exc).__name__}: {exc})"]
    for text in found:
        print(text)
    if found and not args.no_notify:
        _load_config()
        _notify(f"high-growth engine{' (mock)' if args.mock else ''}: " + "; ".join(found))
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
