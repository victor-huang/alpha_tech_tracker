"""Checks before an entry order."""

SHORT_SALE_DROP = 0.10


def short_sale_restricted(low_today: float, prior_close: float, prior_low: float, close_before_prior: float) -> bool:
    """The short-sale restriction (SEC Rule 201): the stock has traded 10% or more below the last close, today or in the
    session before. Unknown prices (NaN) don't count."""
    keep = 1 - SHORT_SALE_DROP
    return bool(low_today <= keep * prior_close or prior_low <= keep * close_before_prior)
