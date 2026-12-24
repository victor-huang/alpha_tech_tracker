"""Checks before an entry order: what our own bars tell (the strategy asks), and what the runner asks for any strategy."""

import logging
from pathlib import Path
from typing import Optional

from alpha_tech_tracker.op_momentum_strategy.strategies.broker_side import within

logger = logging.getLogger(__name__)

RESTRICTED = "short-sale restriction"
SPLIT = "possible split"
PAUSED = "paused"
SHORT_SALE_DROP = 0.10
FLAGS_SECONDS = 3  # an entry doesn't wait longer for the broker's flags; those read before the open count then
MAX_OPEN_GAP = 0.45  # the largest real gap the high-growth book traded was 36.5%; a missed 2-for-1 split looks like -50%


def short_sale_restricted(low_today: float, prior_close: float, prior_low: float, close_before_prior: float) -> bool:
    """The short-sale restriction (SEC Rule 201): the stock has traded 10% or more below the last close, today or in the
    session before. Exactly 10% counts, whatever the rounding of the floats. Unknown prices (NaN) don't count."""
    keep = (1 - SHORT_SALE_DROP) * (1 + 1e-9)
    return bool(low_today <= keep * prior_close or prior_low <= keep * close_before_prior)


def split_suspected(open_today: float, prior_close: float) -> bool:
    """The open is so far from the prior close that a split missing from the price history is more likely than a move.
    Unknown prices (NaN) count as suspect."""
    return not abs(open_today / prior_close - 1) <= MAX_OPEN_GAP


def entry_refusal(side: int, ctx, open_today: float, low_today: float) -> Optional[str]:
    """Why the entry is not sent, as far as our own bars tell, or None. ctx: the ticker's DayContext; low_today: the lowest
    price so far today."""
    if split_suspected(open_today, ctx.prior_close):
        return SPLIT
    if side < 0 and short_sale_restricted(low_today, ctx.prior_close, ctx.prior_low, ctx.close_before_prior):
        return RESTRICTED
    return None


class BrokerChecks:
    """The pause file and the broker's flags of each stock. An unknown flag is no reason to skip a trade."""

    def __init__(self, client=None, pause_file=None, blocked=None):
        """blocked: why this engine sends no entries at all; it still closes what is open."""
        self.client = client
        self.blocked = blocked
        self.pause_file = None if pause_file is None else Path(pause_file)
        self.flags = {}

    def read_flags(self, tickers):
        """Before the open, for when the broker doesn't answer at the entry."""
        for ticker in tickers:
            self._read(ticker)

    def refusal(self, ticker: str, side: int) -> Optional[str]:
        """Why no money goes into this stock now, or None."""
        paused = self.blocked or self._paused()
        if paused is not None or self.client is None:
            return paused
        self._read(ticker)
        flags = self.flags.get(ticker, {})
        if flags.get("tradable") is False:
            return "not tradable at the broker"
        if side < 0 and flags.get("shortable") is False:
            return "not shortable at the broker"
        if side < 0 and flags.get("easy_to_borrow") is False:
            return "not easy to borrow"
        return None

    def _paused(self):
        if self.pause_file is None or not self.pause_file.exists():
            return None
        try:
            why = " ".join(self.pause_file.read_text().split())
        except (OSError, ValueError):
            why = ""
        return f"{PAUSED}: {why}" if why else PAUSED

    def _read(self, ticker):
        try:
            self.flags[ticker] = dict(within(FLAGS_SECONDS, lambda: self.client.asset_flags(ticker)))
        except Exception as exc:
            logger.warning("could not read the broker's flags of %s: %s: %s", ticker, type(exc).__name__, exc)
