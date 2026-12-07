"""Persisted Risk Guard decisions and the risk-pause marker."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class RiskDecisionRecord(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "risk_decisions"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["instance_id"],
            ["strategy_instances.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("action IN ('accept', 'modify', 'reject')", name="action"),
        Index("ix_risk_decisions_instance_created", "instance_id", "created_at"),
    )

    instance_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(8), nullable=False)
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    risk_pct: Mapped[Decimal] = mapped_column(
        Numeric(18, 8),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    risk_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 8),
        default=Decimal("0"),
        server_default="0",
        nullable=False,
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
