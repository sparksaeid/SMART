"""Singleton platform feature flags and hard limits."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from smart_core.db import Base
from sqlalchemy import CheckConstraint, Integer, Numeric, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column


class PlatformFlags(Base):
    __tablename__ = "platform_flags"
    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint("risk_max_risk_percent > 0", name="risk_max_risk_percent"),
        CheckConstraint("risk_max_total_open_percent > 0", name="risk_max_total_open_percent"),
        CheckConstraint("risk_max_daily_loss_percent > 0", name="risk_max_daily_loss_percent"),
        CheckConstraint("backtest_max_concurrent BETWEEN 1 AND 20", name="concurrent"),
        CheckConstraint("backtest_max_years BETWEEN 1 AND 10", name="max_years"),
        CheckConstraint("backtest_daily_quota BETWEEN 0 AND 1000", name="daily_quota"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1, server_default=text("1"))
    live_trading_enabled: Mapped[bool] = mapped_column(
        default=False, server_default=text("false"), nullable=False
    )
    risk_max_risk_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("2"), server_default="2", nullable=False
    )
    risk_max_total_open_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10"), server_default="10", nullable=False
    )
    risk_max_daily_loss_percent: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("10"), server_default="10", nullable=False
    )
    backtest_max_concurrent: Mapped[int] = mapped_column(
        Integer, default=2, server_default="2", nullable=False
    )
    backtest_max_years: Mapped[int] = mapped_column(
        Integer, default=5, server_default="5", nullable=False
    )
    backtest_daily_quota: Mapped[int] = mapped_column(
        Integer, default=30, server_default="30", nullable=False
    )
    updated_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
