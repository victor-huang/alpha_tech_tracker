"""The book's config file: rules, capital, slots, exit. Anything unknown or misspelled is an error, not a default."""

import json
import math
import re
from dataclasses import dataclass, replace
from datetime import time
from pathlib import Path
from typing import Optional, Tuple

from ..strategies.additions import BACKUP, IDLE, INTO, JUST_OPENED, SOURCES, AdditionRule
from ..wave_strategy.session import BAR_MINUTES, MARKET_OPEN
from .rules import RULE_TYPES, SIDES, RuleSpec

STAGES = ("all", "up", "down")
MODES = ("live", "shadow", "off")
EXIT_MODES = ("timed", "moc")
SHORT_ACTIONS = ("skip",)
ALLOCATIONS = ("even",)
LAST_ENTRY = time(15, 40)
SHARES = {"range_share"}  # params that are a part of something, 1 at most
_TICKER = re.compile(r"[A-Z]+(\.[A-Z]+)?")
_BOOK_KEYS = {"account", "capital", "slots", "allocation", "exit", "restrictions", "reference_tickers", "rules",
              "backup_capital", "max_position", "additions", "max_shares", "fourth_slot"}
_RULE_KEYS = {"ticker", "rule", "entry", "side", "stage", "params", "stop_adr", "exit", "rank", "mode"}
_ADDITION_KEYS = {"name", "source", "when", "into", "mode"}
_WHEN_KEYS = {"trades", "no_more_entries", "latest"}
_SIZE_KEY = {IDLE: "share", BACKUP: "multiple"}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class BookConfig:
    account: str
    capital: float
    slots: int
    rules: Tuple[RuleSpec, ...]
    allocation: str = "even"
    exit_mode: str = "timed"
    short_action: str = "skip"
    reference_tickers: Tuple[str, ...] = ()
    backup_capital: float = 0.0  # money on top of the capital, for additions to open positions only
    max_position: float = 2.0  # one position with its additions, in slots
    additions: Tuple[AdditionRule, ...] = ()
    max_shares: Optional[int] = None  # the most one order may have, for a first test with real money
    fourth_slot: str = "off"  # live, shadow (its signals are only logged) or off (its tickers are not even read)
    fourth_slot_rules: Tuple[RuleSpec, ...] = ()  # in the order of their priority

    @property
    def book_rules(self) -> Tuple[RuleSpec, ...]:
        """The live and shadow rules of the book's own slots."""
        return tuple(r for r in self.rules if r.mode != "off")

    @property
    def fourth_rules(self) -> Tuple[RuleSpec, ...]:
        """The live and shadow rules of the fourth slot, with the slot's switch."""
        if self.fourth_slot == "off":
            return ()
        shown = tuple(r for r in self.fourth_slot_rules if r.mode != "off")
        return shown if self.fourth_slot == "live" else tuple(replace(r, mode="shadow") for r in shown)

    @property
    def active_rules(self) -> Tuple[RuleSpec, ...]:
        """Live and shadow rules, the fourth slot's too."""
        return self.book_rules + self.fourth_rules

    @property
    def total_slots(self) -> int:
        return self.slots + (self.fourth_slot == "live")

    @property
    def total_capital(self) -> float:
        """The fourth slot has as much money as each of the others, on top of the capital."""
        return self.capital / self.slots * self.total_slots

    @property
    def tickers(self) -> Tuple[str, ...]:
        return tuple(dict.fromkeys(r.ticker for r in self.active_rules))


def load_config(path, **changes) -> BookConfig:
    """changes: values of the command line that replace the file's; None leaves the file's."""
    try:
        raw = json.loads(Path(path).read_text(), object_pairs_hook=_no_key_twice)
        if isinstance(raw, dict):
            raw.update({key: value for key, value in changes.items() if value is not None})
        return parse_config(raw)
    except (ConfigError, json.JSONDecodeError) as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def parse_config(raw: dict) -> BookConfig:
    _known_keys("config", raw, _BOOK_KEYS, required={"account", "capital", "slots", "rules"})
    exit_, restrictions = raw.get("exit", {}), raw.get("restrictions", {})
    _known_keys("exit", exit_, {"mode"})
    _known_keys("restrictions", restrictions, {"short_action"})
    if not isinstance(raw["account"], str) or not raw["account"].strip():
        raise ConfigError(f"account has to be a name, not {raw['account']!r}")
    if not _is_number(raw["capital"]) or raw["capital"] <= 0:
        raise ConfigError(f"capital has to be a positive number, not {raw['capital']!r}")
    if type(raw["slots"]) is not int or raw["slots"] < 1:
        raise ConfigError(f"slots has to be a whole number from 1, not {raw['slots']!r}")
    most = raw.get("max_shares")
    if most is not None and (type(most) is not int or most < 1):
        raise ConfigError(f"max_shares has to be a whole number from 1, not {most!r}")
    config = BookConfig(
        account=raw["account"], capital=raw["capital"], slots=raw["slots"],
        allocation=_one_of("allocation", raw.get("allocation", "even"), ALLOCATIONS),
        exit_mode=_one_of("exit mode", exit_.get("mode", "timed"), EXIT_MODES),
        short_action=_one_of("short_action", restrictions.get("short_action", "skip"), SHORT_ACTIONS),
        reference_tickers=tuple(_ticker("reference_tickers", t) for t in _list("reference_tickers",
                                                                                raw.get("reference_tickers", []))),
        rules=tuple(_parse_rule(r) for r in _list("rules", raw["rules"])),
        backup_capital=raw.get("backup_capital", 0.0), max_position=raw.get("max_position", 2.0),
        additions=tuple(_parse_addition(a) for a in _list("additions", raw.get("additions", []))), max_shares=most,
        **_parse_fourth_slot(raw.get("fourth_slot")))
    _check_rules(config)
    _check_fourth_slot(config)
    _check_additions(config)
    return config


def _parse_fourth_slot(raw) -> dict:
    if raw is None:
        return {}
    _known_keys("fourth_slot", raw, {"mode", "rules"}, required={"mode", "rules"})
    rules = _list("fourth_slot: rules", raw["rules"])
    if any(isinstance(r, dict) and "rank" in r for r in rules):
        raise ConfigError("fourth_slot: its rules have no rank, the first in the list goes first")
    return dict(fourth_slot=_one_of("fourth_slot: mode", raw["mode"], MODES),
                fourth_slot_rules=tuple(_parse_rule(r) for r in rules))


def _check_fourth_slot(config):
    if config.fourth_slot == "live" and not any(r.mode == "live" for r in config.fourth_rules):
        raise ConfigError("fourth_slot: it is live, but none of its rules is")
    for rule in config.fourth_rules:
        later = [r.key for r in config.book_rules if r.ticker == rule.ticker and r.entry > rule.entry]
        if later:  # one trade a ticker and day: it would keep the book from its own
            raise ConfigError(f"fourth_slot: {rule.key} enters before the book's {', '.join(later)}")


def _parse_rule(raw) -> RuleSpec:
    label = f"rule {raw.get('ticker')}:{raw.get('rule')}" if isinstance(raw, dict) else "rule"
    _known_keys(label, raw, _RULE_KEYS, required={"ticker", "rule", "entry"})
    kind = RULE_TYPES.get(raw["rule"]) if isinstance(raw["rule"], str) else None
    if kind is None:
        raise ConfigError(f"{label}: no such rule type (known: {', '.join(sorted(RULE_TYPES))})")
    params = raw.get("params", {})
    if not isinstance(params, dict) or set(params) != set(kind.params) or not all(
            _is_number(v) and v > 0 and (v <= 1 or name not in SHARES) for name, v in params.items()):
        raise ConfigError(f"{label}: needs the positive numbers {sorted(kind.params)} as params (a share: 1 at most), "
                          f"got {params}")
    stop = raw.get("stop_adr")
    if stop is not None and (not _is_number(stop) or stop <= 0):
        raise ConfigError(f"{label}: stop_adr has to be a positive number or null, not {stop!r}")
    if not _is_number(raw.get("rank", 0.0)):
        raise ConfigError(f"{label}: rank has to be a number, not {raw['rank']!r}")
    side = _one_of(f"{label}: side", raw.get("side", "both"), SIDES)
    if kind.long_only and side == "short":
        raise ConfigError(f"{label}: only ever buys, so side can't be short")
    if kind.short_only and side == "long":
        raise ConfigError(f"{label}: only ever shorts, so side can't be long")
    entry = _entry_time(label, raw["entry"])
    leave = None if raw.get("exit") is None else _entry_time(label, raw["exit"], "exit")
    if leave is not None and leave <= entry:
        raise ConfigError(f"{label}: exit has to come after the entry, not at {raw['exit']}")
    return RuleSpec(
        ticker=_ticker(label, raw["ticker"]), rule=raw["rule"], entry=entry, exit=leave,
        side=side,
        stage=_one_of(f"{label}: stage", raw.get("stage", "all"), STAGES),
        params=params, stop_adr=stop, rank=raw.get("rank", 0.0),
        mode=_one_of(f"{label}: mode", raw.get("mode", "live"), MODES))


def _parse_addition(raw) -> AdditionRule:
    label = f"addition {raw.get('name')}" if isinstance(raw, dict) else "addition"
    if not isinstance(raw, dict):
        raise ConfigError(f"{label} has to be an object with keys, not {raw!r}")
    source = _one_of(f"{label}: source", raw.get("source"), SOURCES)
    size = _SIZE_KEY[source]
    _known_keys(label, raw, _ADDITION_KEYS | {size}, required={"name", "source", "when", size})
    if not isinstance(raw["name"], str) or not raw["name"].strip():
        raise ConfigError(f"{label}: name has to be a text, not {raw['name']!r}")
    when = raw["when"]
    _known_keys(f"{label}: when", when, _WHEN_KEYS, required={"trades"})
    if type(when["trades"]) is not int or when["trades"] < 1:
        raise ConfigError(f"{label}: trades has to be a whole number from 1, not {when['trades']!r}")
    if type(when.get("no_more_entries", False)) is not bool:
        raise ConfigError(f"{label}: no_more_entries has to be true or false, not {when['no_more_entries']!r}")
    if not _is_number(raw[size]) or raw[size] <= 0 or (source == IDLE and raw[size] > 1):
        raise ConfigError(f"{label}: {size} has to be a positive number{', 1 at most' if source == IDLE else ''}, "
                          f"not {raw[size]!r}")
    return AdditionRule(
        name=raw["name"], source=source, trades=when["trades"], no_more_entries=when.get("no_more_entries", False),
        latest=_entry_time(f"{label}: latest", when["latest"]) if "latest" in when else None,
        into=_one_of(f"{label}: into", raw.get("into", "all_open"), INTO),
        mode=_one_of(f"{label}: mode", raw.get("mode", "live"), MODES), **{size: raw[size]})


def _check_additions(config):
    if not _is_number(config.backup_capital) or config.backup_capital < 0:
        raise ConfigError(f"backup_capital has to be a number from 0, not {config.backup_capital!r}")
    if not _is_number(config.max_position) or config.max_position < 1:
        raise ConfigError(f"max_position has to be a number from 1, in slots, not {config.max_position!r}")
    names = [a.name for a in config.additions]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise ConfigError(f"additions with the same name: {', '.join(twice)}")
    for a in config.additions:
        if a.trades > config.slots:
            raise ConfigError(f"addition {a.name}: there are never {a.trades} trades with {config.slots} slots")
        if a.source == IDLE and not a.no_more_entries:
            raise ConfigError(f"addition {a.name}: idle money needs no_more_entries, else a later trade wants it too")
        if a.no_more_entries and a.into == JUST_OPENED:
            raise ConfigError(f"addition {a.name}: just_opened with no_more_entries misses the trades opened before the "
                              f"last entry time")
        if a.source == IDLE and a.trades == config.slots:
            raise ConfigError(f"addition {a.name}: no slot is idle after {a.trades} trades")
        if a.source == BACKUP and a.mode != "off" and not config.backup_capital:
            raise ConfigError(f"addition {a.name}: needs backup_capital")
        if a.source == BACKUP and a.mode != "off" and 1 + a.multiple > config.max_position:
            raise ConfigError(f"addition {a.name}: makes a position {1 + a.multiple:g} slots, max_position is "
                              f"{config.max_position:g}")


def _check_rules(config):
    if not any(r.mode == "live" for r in config.rules):
        raise ConfigError("rules: none is live")
    rules = config.rules + config.fourth_slot_rules
    keys = [r.key for r in rules]
    twice = sorted({k for k in keys if keys.count(k) > 1})
    if twice:
        raise ConfigError(f"rules listed twice: {', '.join(twice)}")
    for rule in rules:
        reference = RULE_TYPES[rule.rule].reference
        if reference is not None and reference not in config.reference_tickers:
            raise ConfigError(f"rule {rule.key} reads {reference}, which is not in reference_tickers")
    both = sorted(set(config.reference_tickers) & {r.ticker for r in rules})
    if both:
        raise ConfigError(f"traded and only read at the same time: {', '.join(both)}")


def _entry_time(label, text, name="entry") -> time:
    try:
        entry = time.fromisoformat(text)
    except (TypeError, ValueError):
        raise ConfigError(f"{label}: {name} has to be a time like 09:35, not {text!r}")
    if entry.tzinfo is not None or not MARKET_OPEN < entry <= LAST_ENTRY or entry.minute % BAR_MINUTES \
            or entry.second or entry.microsecond:
        raise ConfigError(f"{label}: {name} has to be the end of a 5-min bar, 15:40 at the latest, not {text}")
    return entry


def _ticker(label, value) -> str:
    if not isinstance(value, str) or not _TICKER.fullmatch(value):
        raise ConfigError(f"{label}: a ticker is written in capitals, not {value!r}")
    return value


def _no_key_twice(pairs) -> dict:
    keys = [k for k, _ in pairs]
    twice = sorted({k for k in keys if keys.count(k) > 1})
    if twice:
        raise ConfigError(f"written twice in one object: {', '.join(twice)}")
    return dict(pairs)


def _list(label, value) -> list:
    if not isinstance(value, list):
        raise ConfigError(f"{label} has to be a list, not {value!r}")
    return value


def _known_keys(label, raw, known, required=()):
    if not isinstance(raw, dict):
        raise ConfigError(f"{label} has to be an object with keys, not {raw!r}")
    unknown, missing = sorted(set(raw) - set(known)), sorted(set(required) - set(raw))
    if unknown or missing:
        raise ConfigError(f"{label}: " + "; ".join(
            f"{name} {', '.join(keys)}" for name, keys in (("unknown", unknown), ("missing", missing)) if keys))


def _one_of(label, value, allowed):
    if not isinstance(value, str) or value not in allowed:
        raise ConfigError(f"{label} has to be one of {', '.join(allowed)}, not {value!r}")
    return value


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
