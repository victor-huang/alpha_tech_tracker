"""How a strategy's fixed capital is split over its slots."""


class EvenSlots:
    """The same money for every slot. Profits and losses don't change it."""

    def __init__(self, capital: float, slots: int):
        self.capital = capital
        self.slots = slots

    @property
    def slot_money(self) -> float:
        return self.capital / self.slots

    def shares(self, price: float) -> int:
        """Whole shares, rounded down; 0 when one share costs more than the slot."""
        return int(self.slot_money // price)
