"""Typed broker gateway failures; adapters map vendor codes to these errors."""

from __future__ import annotations


class BrokerError(RuntimeError):
    """Base error for broker gateway failures."""


class AuthError(BrokerError):
    """The broker rejected the credentials or the account cannot log in."""


class Disconnected(BrokerError):
    """The terminal or broker connection is not available."""


class BrokerTimeout(BrokerError):
    """A gateway call exceeded its deadline."""


class UnknownSymbol(BrokerError):
    def __init__(self, symbol: str) -> None:
        super().__init__(f"unknown symbol: {symbol}")
        self.symbol = symbol


class PositionNotFound(BrokerError):
    def __init__(self, position_id: str) -> None:
        super().__init__(f"unknown position: {position_id}")
        self.position_id = position_id


class InvalidRequest(BrokerError):
    """The caller sent an invalid range, volume or price."""


class ReadOnlyViolation(BrokerError):
    """A trade call was attempted through a monitor-only gateway."""


class CapacityError(BrokerError):
    """No terminal slot is available for the account."""
