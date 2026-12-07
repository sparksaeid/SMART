"""Broker symbol registry round-trips, overrides and errors."""

from __future__ import annotations

from pathlib import Path

import pytest
from smart_marketdata.symbols import (
    AmbiguousSymbol,
    SymbolError,
    SymbolNotFound,
    SymbolRegistry,
    UnknownBroker,
)


def registry() -> SymbolRegistry:
    return SymbolRegistry.from_yaml(Path("brokers.yaml"))


def test_canonical_to_broker_round_trip() -> None:
    symbols = registry()

    assert symbols.to_broker("icmarkets", "eurusd") == "EURUSD.a"
    assert symbols.to_canonical("icmarkets", "EURUSD.a") == "EURUSD"
    assert symbols.to_broker("aron", "eurusd") == "EURUSD."
    assert symbols.to_canonical("aron", "EURUSD.") == "EURUSD"
    assert symbols.to_broker("paper", "EURUSD") == "EURUSD"
    assert symbols.to_canonical("paper", "eurusd") == "EURUSD"
    assert symbols.broker_ids == ("aron", "icmarkets", "paper")


def test_symbol_overrides_take_precedence() -> None:
    symbols = registry()

    assert symbols.to_broker("icmarkets", "XAUUSD") == "GOLD.a"
    assert symbols.to_canonical("icmarkets", "gold.a") == "XAUUSD"
    assert symbols.to_broker("paper", "XAUUSD") == "XAUUSD"


def test_unknown_brokers_and_symbols_are_typed() -> None:
    symbols = registry()

    with pytest.raises(UnknownBroker):
        symbols.broker("missing")
    with pytest.raises(SymbolNotFound):
        symbols.to_broker("paper", "AUDCAD")
    with pytest.raises(SymbolNotFound):
        symbols.to_canonical("paper", "AUDCAD")


def test_ambiguous_broker_symbol_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "brokers.yaml"
    path.write_text(
        """version: 1
brokers:
  - id: test
    name: Test
    suffixes: [""]
    symbols: [EURUSD]
    overrides:
      XAUUSD: GOLD
      GOLD: GOLD
""",
        encoding="utf-8",
    )
    symbols = SymbolRegistry.from_yaml(path)

    with pytest.raises(AmbiguousSymbol):
        symbols.to_canonical("test", "GOLD")


def test_invalid_configuration_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text("brokers:\n  - id: test\n", encoding="utf-8")

    with pytest.raises(SymbolError, match="name"):
        SymbolRegistry.from_yaml(path)
