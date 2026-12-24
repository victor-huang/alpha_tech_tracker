"""How a strategy's fixed capital is split over its slots."""


class EvenSlots:
    """The same money for every slot. Profits and losses don't change it."""

    def __init__(self, capital: float, slots: int, max_shares: int = None):
        """max_shares: no order has more than that, whatever the slot could buy (a test with real money)."""
        self.capital = capital
        self.slots = slots
        self.max_shares = max_shares

    @property
    def slot_money(self) -> float:
        return self.capital / self.slots

    def shares(self, price: float) -> int:
        """Whole shares, rounded down; 0 when one share costs more than the slot."""
        return self.capped(int(self.slot_money // price))

    def capped(self, shares: int) -> int:
        return shares if self.max_shares is None else min(shares, self.max_shares)
