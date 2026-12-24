"""The decision log: a CSV a day with one row for each rule at its entry time, also when it didn't fire, and one for each
addition to a position. After a crash in the middle of an entry time its rows can come twice: the last one counts."""

import csv
import hashlib
import logging
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from ..strategies.daily_context import last_sessions

logger = logging.getLogger(__name__)

COLUMNS = ["session", "entry", "kind", "name", "ticker", "mode", "outcome", "side", "price", "stop", "score", "distance",
           "stage", "prior_close", "adr", "ma20", "open", "gap_adr", "move_adr", "prior_move_adr", "prior_range_share",
           "reference_move_pct", "money", "shares", "earnings", "config", "commit", "written_at"]
UNKNOWN = "unknown"


def config_id(config) -> str:
    """Changes with anything in the config."""
    return hashlib.sha256(repr(config).encode()).hexdigest()[:8]


def commit_id() -> str:
    """Of the code that runs; + when tracked files were changed since."""
    try:
        def git(*args):
            return subprocess.run(["git", *args], cwd=str(Path(__file__).parent), timeout=10, check=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode().strip()
        return git("rev-parse", "--short", "HEAD") + ("+" if git("status", "--porcelain", "-uno") else "")
    except Exception:
        return UNKNOWN


class EarningsTags:
    """"yes" on a session that reacts to an earnings release, "" on another. Asked for in the background: the calendar is a
    web page, and until it has answered the tag is "unknown"."""

    def __init__(self, tickers, session, load=None):
        self.tags = {}
        self._thread = threading.Thread(target=self._read, args=(tuple(tickers), session, load), daemon=True)
        self._thread.start()

    def _read(self, tickers, session, load):
        try:
            from ..analysis_scripts.earnings_calendar import load_releases, reaction_sessions
            sessions = sorted(last_sessions(session, 5) + [session])
            for ticker in tickers:
                releases = (load or load_releases)(ticker)
                if releases:  # none at all: the calendar is not available
                    self.tags[ticker] = "yes" if session in reaction_sessions(releases, sessions) else ""
        except Exception as exc:
            logger.warning("no earnings tags: %s: %s", type(exc).__name__, exc)

    def __call__(self, ticker) -> str:
        return self.tags.get(ticker, UNKNOWN)


class DecisionLog:
    def __init__(self, folder, prefix, config, now, earnings=None):
        self.folder, self.prefix, self.now = Path(folder), prefix, now
        self.config, self.commit = config_id(config), commit_id()
        self.earnings = earnings or EarningsTags(config.tickers, now().date())

    def path(self, session) -> Path:
        return self.folder / f"{self.prefix}_decisions_{session}.csv"

    def __call__(self, row: dict):
        now: datetime = self.now()
        path = self.path(now.date())
        path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not path.exists()
        values = {**row, "session": now.date().isoformat(), "earnings": self.earnings(row["ticker"]), "config": self.config,
                  "commit": self.commit, "written_at": now.strftime("%H:%M:%S")}
        with path.open("a", newline="") as handle:
            writer = csv.DictWriter(handle, COLUMNS)
            if is_new:
                writer.writeheader()
            writer.writerow({name: f"{value:.6g}" if isinstance(value, float) else value for name, value in values.items()})
