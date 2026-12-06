"""Backtest runs, artifacts and idempotency records."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class BacktestRun(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "backtest_runs"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["strategy_instance_id"],
            ["strategy_instances.id"],
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'done', 'failed', 'canceled')",
            name="status",
        ),
        CheckConstraint("progress BETWEEN 0 AND 100", name="progress"),
        Index("ix_backtest_runs_user_created", "user_id", "created_at"),
        Index("ix_backtest_runs_status_created", "status", "created_at"),
    )

    strategy_instance_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    status: Mapped[str] = mapped_column(
        String(16),
        default="queued",
        server_default="queued",
        nullable=False,
    )
    request_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    cache_key: Mapped[str | None] = mapped_column(String(71))
    data_version: Mapped[str | None] = mapped_column(String(71))
    progress: Mapped[int] = mapped_column(default=0, server_default="0", nullable=False)
    simulated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class BacktestArtifact(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "backtest_artifacts"
    __table_args__ = (
        ForeignKeyConstraint(["run_id"], ["backtest_runs.id"], ondelete="CASCADE"),
        UniqueConstraint("run_id", "kind", name="uq_backtest_artifacts_run_kind"),
        CheckConstraint(
            "kind IN ('equity', 'trades', 'metrics', 'events')",
            name="kind",
        ),
        CheckConstraint("size_bytes >= 0", name="size_bytes"),
        Index("ix_backtest_artifacts_run_id", "run_id"),
    )

    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    content_hash: Mapped[str] = mapped_column(String(71), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class BacktestIdempotency(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "backtest_idempotency"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["run_id"], ["backtest_runs.id"], ondelete="CASCADE"),
        UniqueConstraint(
            "user_id",
            "idempotency_key",
            name="uq_backtest_idempotency_user_key",
        ),
        Index("ix_backtest_idempotency_user_id", "user_id"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
