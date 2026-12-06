"""Canonical <-> broker symbol registry loaded from brokers.yaml."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class SymbolError(ValueError):
    """Base error for symbol registry operations."""


class UnknownBroker(SymbolError):
    def __init__(self, broker_id: str) -> None:
        super().__init__(f"unknown broker: {broker_id}")
        self.broker_id = broker_id


class SymbolNotFound(SymbolError):
    def __init__(self, value: str) -> None:
        super().__init__(f"unknown symbol: {value}")
        self.value = value


class AmbiguousSymbol(SymbolError):
    def __init__(self, value: str, candidates: set[str]) -> None:
        super().__init__(f"ambiguous symbol {value}: {sorted(candidates)}")
        self.value = value
        self.candidates = candidates


@dataclass(frozen=True, slots=True)
class BrokerConfig:
    id: str
    name: str
    suffixes: tuple[str, ...]
    symbols: tuple[str, ...] = ()
    overrides: Mapping[str, str] = field(default_factory=dict)


class SymbolRegistry:
    def __init__(self, brokers: Mapping[str, BrokerConfig]) -> None:
        self._brokers = dict(brokers)

    @classmethod
    def from_yaml(cls, path: str | Path) -> SymbolRegistry:
        payload = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("brokers"), list):
            raise SymbolError("brokers.yaml must contain a brokers list")
        brokers: dict[str, BrokerConfig] = {}
        for item in payload["brokers"]:
            config = _broker_config(item)
            if config.id in brokers:
                raise SymbolError(f"duplicate broker id: {config.id}")
            brokers[config.id] = config
        return cls(brokers)

    @property
    def broker_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._brokers))

    def broker(self, broker_id: str) -> BrokerConfig:
        config = self._brokers.get(broker_id)
        if config is None:
            raise UnknownBroker(broker_id)
        return config

    def to_broker(self, broker_id: str, canonical: str) -> str:
        config = self.broker(broker_id)
        symbol = canonical.strip().upper()
        override = config.overrides.get(symbol)
        if override is not None:
            return override
        if symbol not in config.symbols:
            raise SymbolNotFound(symbol)
        return f"{symbol}{config.suffixes[0]}"

    def to_canonical(self, broker_id: str, broker_symbol: str) -> str:
        config = self.broker(broker_id)
        symbol = broker_symbol.strip().casefold()
        found: set[str] = set()
        for canonical, alias in config.overrides.items():
            if alias.casefold() == symbol:
                found.add(canonical.upper())
        for canonical in config.symbols:
            if any(f"{canonical}{suffix}".casefold() == symbol for suffix in config.suffixes):
                found.add(canonical)
        if not found:
            raise SymbolNotFound(broker_symbol)
        if len(found) > 1:
            raise AmbiguousSymbol(broker_symbol, found)
        return found.pop()


def _broker_config(item: Any) -> BrokerConfig:
    if not isinstance(item, dict):
        raise SymbolError("each broker must be an object")
    broker_id = _text(item.get("id"), "broker id").lower()
    name = _text(item.get("name"), "broker name")
    suffixes = _suffix_list(item.get("suffixes"))
    symbols = tuple(value.upper() for value in _text_list(item.get("symbols"), "symbols"))
    raw_overrides = item.get("overrides", {})
    if not isinstance(raw_overrides, dict):
        raise SymbolError("overrides must be an object")
    overrides = {
        _text(key, "override key").upper(): _text(value, "override alias")
        for key, value in raw_overrides.items()
    }
    if len(set(symbols)) != len(symbols):
        raise SymbolError(f"duplicate canonical symbol for broker {broker_id}")
    return BrokerConfig(
        id=broker_id,
        name=name,
        suffixes=suffixes,
        symbols=symbols,
        overrides=overrides,
    )


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SymbolError(f"{field} must be a non-empty string")
    return value.strip()


def _text_list(value: Any, field: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise SymbolError(f"{field} must be a non-empty list")
    return tuple(_text(item, field) for item in value)


def _suffix_list(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise SymbolError("suffixes must be a non-empty list")
    suffixes: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise SymbolError("suffixes must contain strings")
        suffixes.append(item.strip())
    return tuple(suffixes)
