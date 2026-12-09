"""User strategy instances pinned to a published version."""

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
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from smart_api.models.strategy import StrategyVersion


class StrategyInstance(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "strategy_instances"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["strategy_version_id"],
            ["strategy_versions.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('draft', 'active', 'archived')", name="status"),
        CheckConstraint("mode IN ('paper', 'live')", name="mode"),
        CheckConstraint(
            "paper_status IN ('running', 'paused', 'stopped')",
            name="paper_status",
        ),
        CheckConstraint("jsonb_array_length(symbols) > 0", name="symbols"),
        Index("ix_strategy_instances_user_created", "user_id", "created_at"),
    )

    strategy_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    symbols: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        default="draft",
        server_default="draft",
        nullable=False,
    )
    mode: Mapped[str] = mapped_column(
        String(8),
        default="paper",
        server_default="paper",
        nullable=False,
    )
    paper_status: Mapped[str] = mapped_column(
        String(9),
        default="stopped",
        server_default="stopped",
        nullable=False,
    )
    virtual_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 8),
        default=Decimal("10000"),
        server_default="10000",
        nullable=False,
    )
    paper_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paper_state: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    paper_lease_owner: Mapped[str | None] = mapped_column(String(128))
    paper_lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paper_run_seconds: Mapped[Decimal] = mapped_column(
        Numeric(20, 3),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    paper_run_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_profile: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    session_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    news_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    live_checklist_version: Mapped[str | None] = mapped_column(String(16))
    live_checklist_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    risk_pause_reason: Mapped[str | None] = mapped_column(String(32))

    strategy_version: Mapped[StrategyVersion] = relationship()
