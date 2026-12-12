"""Broker gateway ports, typed errors and adapters."""

from smart_brokers.errors import (
    AuthError,
    BrokerError,
    BrokerTimeout,
    CapacityError,
    Disconnected,
    InvalidRequest,
    PositionNotFound,
    ReadOnlyViolation,
    UnknownSymbol,
)
from smart_brokers.gateway import MonitorGateway, TradeGateway, require_trade_access
from smart_brokers.simulated import SimulatedGateway, SimulatedTradeGateway
from smart_brokers.types import (
    AccessLevel,
    BrokerAccountInfo,
    BrokerDeal,
    BrokerPosition,
    BrokerSide,
    DealEntry,
    DealSource,
    OrderReceipt,
    OrderRequest,
)

__all__ = [
    "AccessLevel",
    "AuthError",
    "BrokerAccountInfo",
    "BrokerDeal",
    "BrokerError",
    "BrokerPosition",
    "BrokerSide",
    "BrokerTimeout",
    "CapacityError",
    "DealEntry",
    "DealSource",
    "Disconnected",
    "InvalidRequest",
    "MonitorGateway",
    "OrderReceipt",
    "OrderRequest",
    "PositionNotFound",
    "ReadOnlyViolation",
    "SimulatedGateway",
    "SimulatedTradeGateway",
    "TradeGateway",
    "UnknownSymbol",
    "require_trade_access",
]

__version__ = "1.0.1"
