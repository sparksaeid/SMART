"""Mt5MarketDataProvider reconnects after a terminal restart."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from smart_brokers.errors import Disconnected
from smart_brokers.mt5.marketdata import Mt5MarketDataProvider
from smart_marketdata.types import Timeframe

START = datetime(2026, 12, 10, 6, 0, tzinfo=UTC)
END = START + timedelta(minutes=15)


class FakeGateway:
    def __init__(self) -> None:
        self.connects = 0
        self.fail_next = True

    async def connect(self) -> None:
        self.connects += 1

    async def disconnect(self) -> None:
        return None

    async def get_candles(self, *_args: Any, **_kwargs: Any) -> list[Any]:
        if self.fail_next:
            self.fail_next = False
            raise Disconnected("terminal restarted")
        return []

    async def get_symbol_spec(self, *_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("not used")


def test_provider_reconnects_after_a_disconnect() -> None:
    gateway = FakeGateway()
    provider = Mt5MarketDataProvider(gateway)  # type: ignore[arg-type]

    async def scenario() -> None:
        with pytest.raises(Disconnected):
            await provider.get_candles("EURUSD", Timeframe.M15, START, END)
        assert await provider.get_candles("EURUSD", Timeframe.M15, START, END) == []

    asyncio.run(scenario())
    assert gateway.connects == 2
