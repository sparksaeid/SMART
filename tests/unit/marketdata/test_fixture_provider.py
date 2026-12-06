"""Fixture provider exactness and port behaviour."""

from __future__ import annotations

import ast
import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from smart_marketdata import (
    Candle,
    FixtureProvider,
    InvalidRange,
    Quote,
    SymbolSpec,
    Timeframe,
    UnknownSymbol,
)

START = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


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
    )


def candle(index: int) -> Candle:
    open_time = START + timedelta(minutes=15 * index)
    price = Decimal("1.10000") + Decimal(index) / 1000
    return Candle(
        symbol="EURUSD",
        timeframe=Timeframe.M15,
        open_time=open_time,
        open=price,
        high=price + Decimal("0.001"),
        low=price - Decimal("0.001"),
        close=price + Decimal("0.0005"),
        tick_volume=100 + index,
        spread=Decimal("0.0001"),
    )


def provider() -> FixtureProvider:
    return FixtureProvider(
        candles={("eurusd", Timeframe.M15): [candle(0), candle(1), candle(2)]},
        specs={"EURUSD": spec()},
        quotes={
            "EURUSD": Quote(
                symbol="EURUSD",
                bid=Decimal("1.10000"),
                ask=Decimal("1.10012"),
                time=START,
            )
        },
    )


def test_candles_are_exact_and_range_filtered() -> None:
    fixture = provider()
    first = asyncio.run(
        fixture.get_candles("eurusd", Timeframe.M15, START, START + timedelta(minutes=30))
    )
    second = asyncio.run(
        fixture.get_candles(
            "EURUSD",
            Timeframe.M15,
            START + timedelta(minutes=15),
            START + timedelta(minutes=45),
        )
    )

    assert first == [candle(0), candle(1)]
    assert second == [candle(1), candle(2)]
    assert (
        asyncio.run(
            fixture.get_candles("EURUSD", Timeframe.M15, START, START + timedelta(minutes=30))
        )
        == first
    )


def test_spec_and_quote_surface() -> None:
    fixture = provider()

    assert asyncio.run(fixture.get_symbol_spec("eurusd")) == spec()

    async def collect() -> list[Quote]:
        return [quote async for quote in fixture.stream_quotes(["EURUSD"])]

    quotes = asyncio.run(collect())
    assert len(quotes) == 1
    assert quotes[0].spread == Decimal("0.00012")


def test_unknown_symbols_and_invalid_ranges_are_typed() -> None:
    fixture = provider()

    with pytest.raises(UnknownSymbol):
        asyncio.run(fixture.get_symbol_spec("XAUUSD"))
    with pytest.raises(UnknownSymbol):
        asyncio.run(fixture.get_candles("XAUUSD", Timeframe.M15, START, START))
    with pytest.raises(InvalidRange, match="before start"):
        asyncio.run(
            fixture.get_candles("EURUSD", Timeframe.M15, START + timedelta(minutes=1), START)
        )
    with pytest.raises(InvalidRange, match="timezone-aware"):
        asyncio.run(fixture.get_candles("EURUSD", Timeframe.M15, START.replace(tzinfo=None), START))

    async def unknown_stream() -> None:
        async for _ in fixture.stream_quotes(["XAUUSD"]):
            pass

    with pytest.raises(UnknownSymbol):
        asyncio.run(unknown_stream())


def test_lower_timeframe_without_candles_returns_empty_for_a_known_symbol() -> None:
    fixture = provider()
    assert (
        asyncio.run(fixture.get_candles("EURUSD", Timeframe.H1, START, START + timedelta(hours=1)))
        == []
    )


def test_provider_sources_have_no_network_imports() -> None:
    banned = {"aiohttp", "httpx", "requests", "socket", "urllib", "websockets"}
    root = Path("packages/marketdata/src/smart_marketdata")
    for path in root.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots = {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module:
                roots = {node.module.split(".")[0]}
            else:
                continue
            assert not roots & banned, f"{path.name} imports {roots & banned}"
