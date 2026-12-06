"""The drive long gate of the wave strategy engine (ticker-tuning doc, Finding 49, recommendation 43).

On a gate-on day each opening drive long takes `--drive-long-slots` slots instead of one. Gates:

  off     never
  always  every day
  picks   this month's picks (the config's tickers) summed their drive long % over the last N completed sessions
          above zero: the setup report's drive long (first green bar, stop at its low, held to the close) net of its
          5 bps cost, the trades the research gated on (signal_stats.drive_long_results)

Decided once before the open from the sessions before it.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from alpha_tech_tracker.op_momentum_strategy.analysis_scripts.wave_risk_reward import regular_hours
from alpha_tech_tracker.op_momentum_strategy.signal_stats import completed_sessions, drive_long_results
from alpha_tech_tracker.op_momentum_strategy.wave_strategy.session import ET, previous_trading_day, session_close

logger = logging.getLogger(__name__)

OFF, ALWAYS, PICKS = "off", "always", "picks"
DRIVE_LONG_GATES = (OFF, ALWAYS, PICKS)
DEFAULT_GATE_SESSIONS = 21
DEFAULT_DRIVE_LONG_SLOTS = 2
DRIVE_LONG_SIGNAL = "drive_long"
# the setup report's round-trip cost, which the research's net % carried
GATE_COST_BPS = 5.0
# calendar days of 5-min history for the picks gate: 21 sessions plus holidays and a margin
GATE_HISTORY_DAYS = 45


@dataclass
class GateDecision:
    session: str
    on: bool
    message: str

    def to_dict(self):
        return {"session": self.session, "on": self.on, "message": self.message}

    @classmethod
    def from_dict(cls, data):
        return cls(data["session"], bool(data["on"]), data["message"])


def history_days(sessions):
    return max(GATE_HISTORY_DAYS, sessions * 7 // 5 + 15)


def picks_gate(bars_by_ticker, before, sessions=DEFAULT_GATE_SESSIONS):
    """(on, total %, sessions used, tickers without bars): the picks' drive long % over the last `sessions`
    completed sessions before `before`."""
    loaded = {t: b for t, b in bars_by_ticker.items() if b is not None and not b.empty}
    missing = sorted(set(bars_by_ticker) - set(loaded))
    days = set(completed_sessions(loaded, before)[-sessions:])
    total = 0.0
    for ticker, bars in loaded.items():
        trades = drive_long_results(ticker, bars[bars.index.date < before], days)
        total += sum(r.pct - GATE_COST_BPS / 100 for r in trades)
    return bool(days) and total > 0, total, len(days), missing


def decide(mode, picks, session, history, sessions=DEFAULT_GATE_SESSIONS, slots=DEFAULT_DRIVE_LONG_SLOTS):
    """Today's GateDecision; `history(tickers, start, end)` loads 5-min bars ({ticker: frame})."""
    label = f"drive long {slots} slots"
    if mode == ALWAYS:
        return GateDecision(session.isoformat(), True, f"{label}: ON (gate always)")
    if mode != PICKS:
        return GateDecision(session.isoformat(), False, f"{label}: off")
    previous = previous_trading_day(session)
    end = ET.localize(datetime.combine(previous, session_close(previous)))
    try:
        frames = history(list(picks), end - timedelta(days=history_days(sessions)), end)
    except Exception:
        logger.exception("Drive long gate history failed")
        frames = {}
    bars = {t: regular_hours(frames[t]) if frames.get(t) is not None and not frames[t].empty else None
            for t in picks}
    on, total, used, missing = picks_gate(bars, session, sessions)
    if not used:
        return GateDecision(session.isoformat(), False,
                            f"{label}: OFF (no drive long history for {' '.join(picks)}; one slot today)")
    text = (f"{label}: {'ON' if on else 'OFF'} (picks {' '.join(t for t in picks if t not in missing)}, "
            f"{used} sessions {total:+.2f}%)")
    if missing:
        text += f"; no data: {' '.join(missing)}"
    return GateDecision(session.isoformat(), on, text)


def gate_from_state(state, session) -> Optional[GateDecision]:
    data = state.get("drive_gate")
    if not data or data.get("session") != session.isoformat():
        return None
    return GateDecision.from_dict(data)
