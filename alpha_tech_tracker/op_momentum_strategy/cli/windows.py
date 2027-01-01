"""Window-config and account-mode resolution for the trade engine CLI.

Extracted verbatim from op_momentum_trade_engine.py.
"""
from .. import config
from ..models import WindowConfig


def _parse_windows(args) -> list:
    """Parse --window and --morning-split into a list of WindowConfig objects."""
    if not args.window:
        return None

    raw_windows = [
        {"label": w[0], "opening_start": w[1], "opening_bars": int(w[2])}
        for w in args.window
    ]
    n_windows = len(raw_windows)

    if args.morning_split:
        raw_split = args.morning_split
        total_pct = sum(raw_split)
        if total_pct > 100.0 + 1e-6:
            raise SystemExit(
                f"--morning-split values sum to {total_pct:.1f}%% which exceeds 100%%."
            )
        if len(raw_split) > n_windows:
            raise SystemExit(
                f"--morning-split has {len(raw_split)} values but only {n_windows} window(s) defined."
            )
        fractions = [v / 100.0 for v in raw_split]
        n_first = len(fractions)
    else:
        fractions = [1.0]
        n_first = 1

    windows = []
    for i, w in enumerate(raw_windows):
        if i < n_first:
            windows.append(
                WindowConfig(
                    label=w["label"],
                    opening_start=w["opening_start"],
                    opening_bars=w["opening_bars"],
                    capital_fraction=fractions[i],
                    is_sequential=False,
                )
            )
        else:
            windows.append(
                WindowConfig(
                    label=w["label"],
                    opening_start=w["opening_start"],
                    opening_bars=w["opening_bars"],
                    capital_fraction=1.0,
                    is_sequential=True,
                )
            )
    return windows


def _resolve_is_paper(args) -> bool:
    """Return True unless --live is set. --live is the sole control for paper vs live account."""
    return not getattr(args, "live", False)


def _places_orders(args) -> bool:
    """False with --mock-trade-execution and for a replay. Only `run` replays: `start` ignores the replay flags."""
    if args.mock_trade_execution:
        return False
    is_replay = bool(args.replay_date) or bool(args.replay_start and args.replay_end)
    return not (is_replay and args.action == "run")


def missing_live_flag_error(args):
    """Why this start must be refused: it would trade a live account without --live. None when it may start.

    Alpaca goes to the paper account without --live. TradeStation and ETrade take the account from config.json, so
    there the flag alone does not keep an engine off a live account. Call _load_config() first.
    """
    if args.account is not None:  # its section says paper or live, and accounts.check_flags compares that with --live
        return None
    if not _resolve_is_paper(args) or not _places_orders(args):
        return None
    broker = args.execution_broker or config.EXECUTION_BROKER
    # the TradeStation client uses the live API for every environment it doesn't know
    is_live_account = {
        "tradestation": config.TRADESTATION_ENVIRONMENT != "sim",
        "etrade": not config.ETRADE_SANDBOX,
    }.get(broker, False)
    if not is_live_account:
        return None
    return (
        f"Refusing to start: {broker} is set to a live account in config.json and --live is missing. "
        "Add --live to trade real money, --mock-trade-execution to simulate fills, or "
        "--execution-broker alpaca for the Alpaca paper account."
    )


def missing_account_error(args):
    """Why this start must be refused: it would trade a live TradeStation login without saying which of its accounts.
    The client would take the first active one, which can be a futures or a cash account. Call _load_config() first."""
    if args.account is not None or not _places_orders(args):  # accounts.json has the number, checked at the broker
        return None
    if (args.execution_broker or config.EXECUTION_BROKER) != "tradestation":
        return None
    if config.TRADESTATION_ENVIRONMENT == "sim" or config.TRADESTATION_ACCOUNT_KEY:
        return None
    return (
        "Refusing to start: tradestation.account_key is not set in config.json, so the account to trade is not known. "
        "check_tradestation_account.py lists the accounts of this login."
    )
