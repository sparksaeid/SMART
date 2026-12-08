"""SQLAlchemy models; importing this module registers every table for Alembic."""

from __future__ import annotations

from smart_core.db import Base

from smart_api.models.account import AccountCredential, BrokerAccount, Terminal
from smart_api.models.audit import AuditLog
from smart_api.models.backtest import BacktestArtifact, BacktestIdempotency, BacktestRun
from smart_api.models.consent import Consent
from smart_api.models.instance_version import InstanceVersionHistory
from smart_api.models.news import NewsEventRecord, NewsSyncState
from smart_api.models.notification import Notification
from smart_api.models.paper import EquityPoint, PaperEvent
from smart_api.models.platform_flags import PlatformFlags
from smart_api.models.risk import RiskDecisionRecord
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.models.strategy_instance import StrategyInstance
from smart_api.models.trade import Trade
from smart_api.models.user import User
from smart_api.models.user_limit import UserLimit
from smart_api.models.user_settings import UserSettings
from smart_api.models.version_deprecation import VersionDeprecation

__all__ = [
    "AccountCredential",
    "AuditLog",
    "BacktestArtifact",
    "BacktestIdempotency",
    "BacktestRun",
    "Base",
    "BrokerAccount",
    "Consent",
    "EquityPoint",
    "InstanceVersionHistory",
    "NewsEventRecord",
    "NewsSyncState",
    "Notification",
    "PaperEvent",
    "PlatformFlags",
    "RiskDecisionRecord",
    "Strategy",
    "StrategyInstance",
    "StrategyVersion",
    "Terminal",
    "Trade",
    "User",
    "UserLimit",
    "UserSettings",
    "VersionDeprecation",
]
