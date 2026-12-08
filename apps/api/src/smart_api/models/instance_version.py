"""Append-only history of strategy version pins for each instance."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    Index,
    String,
    Uuid,
    event,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column


class InstanceVersionHistory(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "instance_version_history"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(
            ["instance_id"],
            ["strategy_instances.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["from_version_id"],
            ["strategy_versions.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["to_version_id"],
            ["strategy_versions.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("action IN ('created', 'upgrade', 'rollback')", name="action"),
        Index("ix_instance_version_history_instance_created", "instance_id", "created_at"),
    )

    instance_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_version_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))
    to_version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    from_params: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    to_params: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True))


@event.listens_for(InstanceVersionHistory, "before_update")
def _history_is_append_only(
    mapper: Mapper[InstanceVersionHistory],
    connection: Connection,
    target: InstanceVersionHistory,
) -> None:
    del mapper, connection, target
    raise ValueError("instance version history is append-only")


@event.listens_for(InstanceVersionHistory, "before_delete")
def _history_cannot_be_deleted(
    mapper: Mapper[InstanceVersionHistory],
    connection: Connection,
    target: InstanceVersionHistory,
) -> None:
    del mapper, connection, target
    raise ValueError("instance version history cannot be deleted")
