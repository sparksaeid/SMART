"""Strategy catalog and immutable published versions."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from smart_core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    event,
    inspect,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column, relationship


class Strategy(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "strategies"
    __table_args__ = (CheckConstraint("status IN ('active', 'archived')", name="status"),)

    key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", server_default="", nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        default="active",
        server_default="active",
        nullable=False,
    )

    versions: Mapped[list[StrategyVersion]] = relationship(
        back_populates="strategy",
        cascade="all, delete-orphan",
    )


class StrategyVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "strategy_versions"
    __table_args__ = (
        ForeignKeyConstraint(["strategy_id"], ["strategies.id"], ondelete="CASCADE"),
        UniqueConstraint("strategy_id", "version", name="uq_strategy_versions_strategy_version"),
        CheckConstraint("status IN ('draft', 'published')", name="status"),
        CheckConstraint(
            r"version ~ '^\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?$'",
            name="version",
        ),
        CheckConstraint("content_hash ~ '^sha256:[0-9a-f]{64}$'", name="content_hash"),
        CheckConstraint(
            "(status = 'published') = (published_at IS NOT NULL)",
            name="published_at",
        ),
        Index("ix_strategy_versions_strategy_status", "strategy_id", "status"),
    )

    strategy_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    changelog_en: Mapped[str] = mapped_column(Text, nullable=False)
    changelog_fa: Mapped[str] = mapped_column(Text, nullable=False)
    params_schema: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    defaults: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    min_engine_version: Mapped[str] = mapped_column(String(32), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(71), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        default="draft",
        server_default="draft",
        nullable=False,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    strategy: Mapped[Strategy] = relationship(back_populates="versions")


@event.listens_for(StrategyVersion, "before_update")
def _published_version_is_immutable(
    mapper: Mapper[StrategyVersion],
    connection: Connection,
    target: StrategyVersion,
) -> None:
    del mapper, connection
    status = inspect(target).attrs.status
    if "published" in status.history.deleted or (
        target.status == "published" and not status.history.has_changes()
    ):
        raise ValueError("published strategy versions are immutable")


@event.listens_for(StrategyVersion, "before_delete")
def _published_version_cannot_be_deleted(
    mapper: Mapper[StrategyVersion],
    connection: Connection,
    target: StrategyVersion,
) -> None:
    del mapper, connection
    if target.status == "published":
        raise ValueError("published strategy versions cannot be deleted")
