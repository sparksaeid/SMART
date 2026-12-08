"""Version deprecation metadata and force-stop state."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from smart_core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import DateTime, ForeignKeyConstraint, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column


class VersionDeprecation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "version_deprecations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["version_id"],
            ["strategy_versions.id"],
            ondelete="CASCADE",
        ),
    )

    version_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), unique=True, nullable=False)
    message_en: Mapped[str] = mapped_column(Text, nullable=False)
    message_fa: Mapped[str] = mapped_column(Text, nullable=False)
    deprecated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    force_stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    force_stop_reason: Mapped[str | None] = mapped_column(String(64))
