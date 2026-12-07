"""Shared closed-trade record for paper, live and synced executions."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class Trade(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "trades"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["instance_id"], ["strategy_instances.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["account_id"], ["broker_accounts.id"], ondelete="SET NULL"),
        CheckConstraint("source IN ('backtest', 'paper', 'live', 'synced')", name="source"),
        CheckConstraint("side IN ('buy', 'sell')", name="side"),
        CheckConstraint("volume > 0", name="volume"),
        UniqueConstraint("instance_id", "ticket", name="instance_ticket"),
        Index("ix_trades_instance_close", "instance_id", "close_time"),
        Index("ix_trades_user_source_open", "user_id", "source", "open_time"),
    )

    instance_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    account_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    source: Mapped[str] = mapped_column(String(8), nullable=False)
    ticket: Mapped[str | None] = mapped_column(String(64))
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    side: Mapped[str] = mapped_column(String(4), nullable=False)
    volume: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    open_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    open_price: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    take_profit: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    close_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    commission: Mapped[Decimal] = mapped_column(
        Numeric(18, 8),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    swap: Mapped[Decimal] = mapped_column(
        Numeric(18, 8),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    profit: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    tags: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
