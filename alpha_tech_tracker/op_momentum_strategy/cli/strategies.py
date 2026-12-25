"""What the command line needs to know of each engine besides the opening-range one (`or`, whose path is in
op_momentum_trade_engine.py)."""

import os
from dataclasses import dataclass
from datetime import date
from typing import Callable, FrozenSet, Optional

from .daemon import _LOG_DIR

OR_STRATEGY = "or"
WAVE_STRATEGY = "wave-setups"
HGTP_STRATEGY = "high-growth-ticker-patterns"
WAVE_PID_FILE = os.path.join(_LOG_DIR, "wave_strategy_engine.pid")
HGTP_CONFIG = os.path.join(_LOG_DIR, "hgtp_engine_config.json")


class StartRefused(Exception):
    """The message says why, without keys or numbers of accounts."""


@dataclass(frozen=True)
class EngineStrategy:
    pid_file: Callable  # of the parsed arguments
    log_file: Callable
    replay: str  # what replays it, instead of --replay-*
    stop_seconds: int = 10  # `stop` waits that long for it to finish what it is doing
    flags: Optional[FrozenSet[str]] = None  # the arguments it uses, any other is refused; None: ignores the others
    alerts: Optional[str] = None  # its name in the alert that it did not start; None: no alert


def _in_logs(name):
    return os.path.join(_LOG_DIR, name)


def hgtp_prefix(args) -> str:
    """Of all its files. Mock fills never get into the files of the engine that trades."""
    return "hgtp_engine_mock" if args.mock_trade_execution else "hgtp_engine"


def wave_prefix(args) -> str:
    """Of all its files. With --account they carry its name, so it runs beside the engine of another account; a mock run of
    the account has its own again, and never stops the engine that trades or touches its state."""
    if args.account is None:
        return "wave_strategy_engine"
    return f"wave_strategy_engine_{args.account}{'_mock' if args.mock_trade_execution else ''}"


STRATEGIES = {
    WAVE_STRATEGY: EngineStrategy(
        pid_file=lambda args: _in_logs(f"{wave_prefix(args)}.pid"),
        log_file=lambda args: _in_logs(f"{wave_prefix(args)}_{date.today()}.log"),
        replay="analysis_scripts/wave_monitor_replay.py run --engine"),
    HGTP_STRATEGY: EngineStrategy(
        pid_file=lambda args: _in_logs(f"{hgtp_prefix(args)}.pid"),
        log_file=lambda args: _in_logs(f"{hgtp_prefix(args)}_{date.today()}.log"),
        replay="analysis_scripts/hgtp_replay.py run", stop_seconds=240,  # its longest order, the exit at the close: 2.5 min
        flags=frozenset({"action", "strategy", "live", "mock_trade_execution", "account", "execution_broker",
                         "market_data_source", "feed", "no_notify", "pid_file", "log_file", "log_level", "hgtp_config",
                         "hgtp_capital", "hgtp_slots"}),
        alerts="high-growth engine"),
}
