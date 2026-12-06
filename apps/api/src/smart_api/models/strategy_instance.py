"""User strategy instances pinned to a published version."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, Index, String, Uuid, text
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

    strategy_version: Mapped[StrategyVersion] = relationship()
