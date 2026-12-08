"""Per-user admin limit overrides."""

from __future__ import annotations

from uuid import UUID

from smart_core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column


class UserLimit(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "user_limits"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        CheckConstraint("max_concurrent BETWEEN 1 AND 20", name="max_concurrent"),
        CheckConstraint("max_years BETWEEN 1 AND 10", name="max_years"),
        CheckConstraint("daily_quota BETWEEN 0 AND 1000", name="daily_quota"),
        CheckConstraint("overflow IN ('reject', 'queue')", name="overflow"),
        UniqueConstraint("user_id", name="uq_user_limits_user_id"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    max_concurrent: Mapped[int] = mapped_column(default=2, server_default="2", nullable=False)
    max_years: Mapped[int] = mapped_column(default=5, server_default="5", nullable=False)
    daily_quota: Mapped[int] = mapped_column(default=30, server_default="30", nullable=False)
    overflow: Mapped[str] = mapped_column(
        String(8), default="reject", server_default="reject", nullable=False
    )
