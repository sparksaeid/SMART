"""Circuit breaker recovery for a dropped MT5 terminal."""

from __future__ import annotations

import asyncio
from collections import namedtuple
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from smart_brokers.errors import AuthError, Disconnected
from smart_brokers.mt5 import (
    CircuitBreaker,
    Mt5Credentials,
    Mt5MonitorGateway,
)
from smart_marketdata.symbols import SymbolRegistry

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
Account = namedtuple(
    "Account",
    "login server currency balance equity margin margin_free leverage trade_allowed",
)


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


class FakeClient:
    def __init__(self) -> None:
        self.fail = False
        self.auth_fail = False
        self.account_calls = 0

    def initialize(self, **kwargs: Any) -> bool:
        return True

    def last_error(self) -> tuple[int, str]:
        return (0, "ok")

    def account_info(self) -> Account:
        self.account_calls += 1
        if self.fail:
            raise Disconnected("terminal dropped")
        if self.auth_fail:
            raise AuthError("login rejected")
        return Account(
            login=12345678,
            server="AronMarkets-Demo",
            currency="USD",
            balance=1000.0,
            equity=1000.0,
            margin=0.0,
            margin_free=1000.0,
            leverage=100,
            trade_allowed=False,
        )

    def positions_get(self) -> None:
        return None

    def history_deals_get(self, start: datetime, end: datetime) -> None:
        return None

    def copy_rates_range(self, symbol: str, timeframe: int, start: datetime, end: datetime) -> None:
        return None

    def symbol_info(self, symbol: str) -> None:
        return None

    def symbol_info_tick(self, symbol: str) -> None:
        return None

    def symbol_select(self, symbol: str, enable: bool) -> bool:
        return False

    def shutdown(self) -> None:
        return None


def gateway(client: FakeClient, breaker: CircuitBreaker) -> Mt5MonitorGateway:
    return Mt5MonitorGateway(
        client,
        Mt5Credentials(login=12345678, password="secret", server="AronMarkets-Demo"),
        symbols=SymbolRegistry({}),
        timeout=1,
        breaker=breaker,
    )


def test_dropped_terminal_opens_the_breaker_blocks_calls_and_recovers() -> None:
    clock = Clock()
    breaker = CircuitBreaker(
        failure_threshold=2,
        reset_timeout=timedelta(seconds=5),
        clock=clock,
    )
    client = FakeClient()
    adapter = gateway(client, breaker)
    asyncio.run(adapter.connect())

    client.fail = True
    for _ in range(2):
        with pytest.raises(Disconnected):
            asyncio.run(adapter.get_account())
    assert adapter.health.state.value == "open"
    assert adapter.health.failures == 2
    assert client.account_calls == 2

    with pytest.raises(Disconnected, match="circuit breaker is open"):
        asyncio.run(adapter.get_account())
    assert client.account_calls == 2

    clock.advance(5)
    client.fail = False
    account = asyncio.run(adapter.get_account())
    assert account.login == 12345678
    assert adapter.health.state.value == "closed"
    assert adapter.health.failures == 0
    assert adapter.health.opened_at is None


def test_auth_failure_does_not_open_the_breaker() -> None:
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout=timedelta(seconds=5))
    client = FakeClient()
    client.auth_fail = True
    adapter = gateway(client, breaker)
    asyncio.run(adapter.connect())

    with pytest.raises(AuthError):
        asyncio.run(adapter.get_account())
    assert adapter.health.state.value == "closed"
    assert adapter.health.failures == 0
