"""Accepted, versioned risk disclosures."""

from __future__ import annotations

from datetime import datetime

from smart_core.db import Base, TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column


class Consent(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    __tablename__ = "consents"
    __table_args__ = (
        ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        UniqueConstraint(
            "user_id",
            "kind",
            "version",
            name="uq_consents_user_kind_version",
        ),
        CheckConstraint("kind = 'risk_disclosure'", name="kind"),
        CheckConstraint("language IN ('fa', 'en')", name="language"),
    )

    kind: Mapped[str] = mapped_column(
        String(32),
        default="risk_disclosure",
        server_default="risk_disclosure",
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(16), nullable=False)
    text_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(2), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
