"""`--strategy wave-setups`: build and run a WaveStrategyRunner from the trade engine's arguments.

The runner trades the wave setup monitor's intraday signals, and its overnight setups with --overnight-holds; the
monitor keeps running on its own (separate process, state, CSV).
"""
import logging
import signal
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

from ..accounts import account_id
from .strategies import wave_prefix

logger = logging.getLogger(__name__)


def wave_setups(args):
    """{ticker: [SetupSpec]} from --wave-config, plus the short tickers when shorts are on, plus (--overnight-holds)
    the tickers with a hold still open in the state file, so a new month's config never strands one. Without
    --overnight-holds the overnight setups stay in (the strategy runs intraday_only) and are never traded."""
    from ..wave_setup_monitor import open_overnight_tickers
    from ..wave_strategy.specs import load_config

    setups = load_config(args.wave_config)
    overnight = sorted(t for t, specs in setups.items() if any(s.overnight for s in specs))
    if overnight and not args.overnight_holds:
        logger.info("Overnight setups are not traded without --overnight-holds: %s", ", ".join(overnight))
    held = open_overnight_tickers(args.wave_state_file) if args.overnight_holds else []
    for ticker in wave_short_tickers(args, setups) + held:
        setups.setdefault(ticker, [])
    return setups


def wave_short_setups(args):
    return [] if args.no_short_setups or args.short_gate == "off" else args.short_setups


def wave_short_tickers(args, config_setups):
    """--short-tickers, else the config's tickers (never a held ticker the config dropped); none without shorts."""
    if not wave_short_setups(args):
        return []
    return list(args.short_tickers or config_setups)


def build_wave_runner(args, execution_client, mock):
    from ..wave_setup_monitor import build_market_data_client
    from ..wave_strategy.trades import InlineExecutor
    from ..wave_strategy_runner import WaveStrategyRunner

    from ..wave_strategy.specs import load_config

    short_tickers = wave_short_tickers(args, load_config(args.wave_config))
    setups = wave_setups(args)
    short_setups = wave_short_setups(args)
    executor = InlineExecutor() if args.workers == 0 else ProcessPoolExecutor(max_workers=args.workers)
    return WaveStrategyRunner(
        setups, build_market_data_client(args), execution_client=execution_client, mock=mock,
        balance=args.wave_balance, slots=args.wave_slots, state_file=args.wave_state_file, executor=executor,
        close_decision_bar=datetime.strptime(args.close_decision_bar, "%H:%M").time(), short_setups=short_setups,
        short_gate=args.short_gate, short_tickers=short_tickers,
        drive_trail=args.drive_trail, drive_reentry=args.drive_reentry, trend_filters=args.trend_filters,
        drive_short_reentry=not args.no_drive_short_reentry, overnight_holds=args.overnight_holds,
        overnight_limit_attempts=args.overnight_limit_attempts, overnight_short_gate=args.overnight_short_gate,
        max_overfill=args.wave_max_overfill, drive_long_gate=args.drive_long_gate,
        drive_long_gate_sessions=args.drive_long_gate_sessions, drive_long_slots=args.drive_long_slots,
        qqq_sleeve_mode=args.qqq_sleeve, parallel_orders=not args.wave_serial_orders, file_prefix=wave_prefix(args),
        account=None if mock or args.broker_account is None else account_id(args.broker_account))


def run_wave_strategy(args, execution_client, mock):
    """Run one session. SIGTERM (daemon stop / restart) ends it like Ctrl-C: open positions stay in the state file
    for a same-session restart."""
    runner = build_wave_runner(args, execution_client, mock)

    def _stop(signum, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGTERM, _stop)
    try:
        runner.run()
    except KeyboardInterrupt:
        logger.info("Stopped")
    finally:
        signal.signal(signal.SIGTERM, previous)
