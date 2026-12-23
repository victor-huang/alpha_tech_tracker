"""Checks before an entry order."""

from typing import Optional

RESTRICTED = "short-sale restriction"
SPLIT = "possible split"
SHORT_SALE_DROP = 0.10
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
