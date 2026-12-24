"""The book's config file: rules, capital, slots, exit. Anything unknown or misspelled is an error, not a default."""

import json
import math
import re
from dataclasses import dataclass
from datetime import time
from pathlib import Path
from typing import Tuple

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
_BOOK_KEYS = {"account", "capital", "slots", "allocation", "exit", "restrictions", "reference_tickers", "rules"}
_RULE_KEYS = {"ticker", "rule", "entry", "side", "stage", "params", "stop_adr", "rank", "mode"}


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

    @property
    def active_rules(self) -> Tuple[RuleSpec, ...]:
        """Live and shadow rules."""
        return tuple(r for r in self.rules if r.mode != "off")

    @property
    def tickers(self) -> Tuple[str, ...]:
        return tuple(dict.fromkeys(r.ticker for r in self.active_rules))


def load_config(path) -> BookConfig:
    try:
        return parse_config(json.loads(Path(path).read_text(), object_pairs_hook=_no_key_twice))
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
    config = BookConfig(
        account=raw["account"], capital=raw["capital"], slots=raw["slots"],
        allocation=_one_of("allocation", raw.get("allocation", "even"), ALLOCATIONS),
        exit_mode=_one_of("exit mode", exit_.get("mode", "timed"), EXIT_MODES),
        short_action=_one_of("short_action", restrictions.get("short_action", "skip"), SHORT_ACTIONS),
        reference_tickers=tuple(_ticker("reference_tickers", t) for t in _list("reference_tickers",
                                                                                raw.get("reference_tickers", []))),
        rules=tuple(_parse_rule(r) for r in _list("rules", raw["rules"])))
    _check_rules(config)
    return config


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
    return RuleSpec(
        ticker=_ticker(label, raw["ticker"]), rule=raw["rule"], entry=_entry_time(label, raw["entry"]),
        side=side,
        stage=_one_of(f"{label}: stage", raw.get("stage", "all"), STAGES),
        params=params, stop_adr=stop, rank=raw.get("rank", 0.0),
        mode=_one_of(f"{label}: mode", raw.get("mode", "live"), MODES))


def _check_rules(config):
    if not any(r.mode == "live" for r in config.rules):
        raise ConfigError("rules: none is live")
    keys = [r.key for r in config.rules]
    twice = sorted({k for k in keys if keys.count(k) > 1})
    if twice:
        raise ConfigError(f"rules listed twice: {', '.join(twice)}")
    for rule in config.rules:
        reference = RULE_TYPES[rule.rule].reference
        if reference is not None and reference not in config.reference_tickers:
            raise ConfigError(f"rule {rule.key} reads {reference}, which is not in reference_tickers")
    both = sorted(set(config.reference_tickers) & {r.ticker for r in config.rules})
    if both:
        raise ConfigError(f"traded and only read at the same time: {', '.join(both)}")


def _entry_time(label, text) -> time:
    try:
        entry = time.fromisoformat(text)
    except (TypeError, ValueError):
        raise ConfigError(f"{label}: entry has to be a time like 09:35, not {text!r}")
    if entry.tzinfo is not None or not MARKET_OPEN < entry <= LAST_ENTRY or entry.minute % BAR_MINUTES \
            or entry.second or entry.microsecond:
        raise ConfigError(f"{label}: entry has to be the end of a 5-min bar, 15:40 at the latest, not {text}")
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
