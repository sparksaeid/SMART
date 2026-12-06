"""Market data type validation and round-trip tests."""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from smart_marketdata import Candle, Quote, SymbolSpec, Timeframe

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def candle() -> Candle:
    return Candle(
        symbol="eurusd",
        timeframe=Timeframe.M15,
        open_time=NOW,
        open=Decimal("1.10000"),
        high=Decimal("1.10200"),
        low=Decimal("1.09900"),
        close=Decimal("1.10100"),
        tick_volume=120,
        spread=Decimal("0.00010"),
    )


def quote() -> Quote:
    return Quote(
        symbol="EURUSD",
        bid=Decimal("1.10000"),
        ask=Decimal("1.10012"),
        time=NOW,
    )


def spec() -> SymbolSpec:
    return SymbolSpec(
        symbol="EURUSD",
        digits=5,
        point=Decimal("0.00001"),
        contract_size=Decimal("100000"),
        min_lot=Decimal("0.01"),
        max_lot=Decimal("100"),
        lot_step=Decimal("0.01"),
        margin_rate=Decimal("0.01"),
        commission_per_lot=Decimal("7"),
        swap_long=Decimal("-0.5"),
        swap_short=Decimal("-0.2"),
    )


def test_candle_round_trip_preserves_values() -> None:
    original = candle()
    restored = Candle(**asdict(original))

    assert restored == original
    assert restored.symbol == "EURUSD"
    assert restored.close_time == NOW + timedelta(minutes=15)


def test_candle_rejects_invalid_ohlc_time_and_spread() -> None:
    with pytest.raises(ValueError, match="high"):
        Candle(**{**asdict(candle()), "high": Decimal("1.10000")})
    with pytest.raises(ValueError, match="timezone-aware"):
        Candle(**{**asdict(candle()), "open_time": NOW.replace(tzinfo=None)})
    with pytest.raises(ValueError, match="spread"):
        Candle(**{**asdict(candle()), "spread": Decimal("-0.1")})
    with pytest.raises(TypeError, match="float"):
        Candle(**{**asdict(candle()), "open": 1.1})


def test_quote_computes_spread_and_mid() -> None:
    original = quote()
    restored = Quote(**asdict(original))

    assert restored == original
    assert restored.spread == Decimal("0.00012")
    assert restored.mid == Decimal("1.10006")


def test_quote_rejects_crossed_or_unaware_values() -> None:
    with pytest.raises(ValueError, match="ask"):
        Quote(
            symbol="EURUSD",
            bid=Decimal("1.10000"),
            ask=Decimal("1.09999"),
            time=NOW,
        )
    with pytest.raises(ValueError, match="timezone-aware"):
        Quote(
            symbol="EURUSD", bid=Decimal("1.1"), ask=Decimal("1.1"), time=NOW.replace(tzinfo=None)
        )


def test_symbol_spec_round_trip_and_limits() -> None:
    original = spec()
    restored = SymbolSpec(**asdict(original))

    assert restored == original
    assert restored.commission_per_lot == Decimal("7")
    with pytest.raises(ValueError, match="max_lot"):
        SymbolSpec(**{**asdict(original), "max_lot": Decimal("0.001")})
    with pytest.raises(ValueError, match="margin_rate"):
        SymbolSpec(**{**asdict(original), "margin_rate": Decimal("1.5")})
    with pytest.raises(ValueError, match="commission_per_lot"):
        SymbolSpec(**{**asdict(original), "commission_per_lot": Decimal("-1")})


def test_symbol_spec_requires_iso_currency() -> None:
    with pytest.raises(ValueError, match="currency"):
        SymbolSpec(**{**asdict(spec()), "currency": "US"})


def test_timeframe_durations() -> None:
    assert Timeframe.M1.duration == timedelta(minutes=1)
    assert Timeframe.H4.duration == timedelta(hours=4)
    assert Timeframe.D1.duration == timedelta(days=1)
    assert Timeframe.W1.duration == timedelta(weeks=1)
