"""The score that decides which signal goes first when more fire than slots are left."""

import numpy as np

MIN_RECORD = 5  # signals before a rolling score counts


class FixedRanks:
    """The scores in the config (live)."""

    def score(self, spec) -> float:
        return spec.rank

    def record(self, spec, pct):
        pass


class RollingRanks:
    """The mean % a trade over the rule's earlier signals, as in the study's backtest."""

    def __init__(self):
        self._record = {}

    def score(self, spec) -> float:
        past = self._record.get(spec.key, [])
        return float(np.mean(past)) if len(past) >= MIN_RECORD else 0.0

    def record(self, spec, pct):
        self._record.setdefault(spec.key, []).append(pct)
