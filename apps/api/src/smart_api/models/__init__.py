"""SQLAlchemy models; importing this module registers every table for Alembic."""

from __future__ import annotations

from smart_core.db import Base

from smart_api.models.account import AccountCredential, BrokerAccount, Terminal
from smart_api.models.audit import AuditLog
from smart_api.models.backtest import BacktestArtifact, BacktestIdempotency, BacktestRun
from smart_api.models.consent import Consent
from smart_api.models.notification import Notification
from smart_api.models.paper import PaperEquityPoint, PaperEvent
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.user import User
from smart_api.models.user_settings import UserSettings

__all__ = [
    "AccountCredential",
    "AuditLog",
    "BacktestArtifact",
    "BacktestIdempotency",
    "BacktestRun",
    "Base",
    "BrokerAccount",
    "Consent",
    "Notification",
    "PaperEquityPoint",
    "PaperEvent",
    "Strategy",
    "StrategyInstance",
    "StrategyVersion",
    "Terminal",
    "User",
    "UserSettings",
]
