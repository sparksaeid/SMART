"""User identity and tenant root."""

from __future__ import annotations

from datetime import datetime

from smart_core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import BigInteger, CheckConstraint, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("language IN ('fa', 'en')", name="language"),
        CheckConstraint("theme IN ('auto', 'dark', 'light')", name="theme"),
        CheckConstraint("role IN ('user', 'admin')", name="role"),
        CheckConstraint("status IN ('active', 'suspended', 'deleted')", name="status"),
    )

    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(
        String(2), default="en", server_default="en", nullable=False
    )
    timezone: Mapped[str] = mapped_column(
        String(64), default="UTC", server_default="UTC", nullable=False
    )
    theme: Mapped[str] = mapped_column(
        String(5), default="auto", server_default="auto", nullable=False
    )
    role: Mapped[str] = mapped_column(
        String(8), default="user", server_default="user", nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(9), default="active", server_default="active", nullable=False
    )
    plan: Mapped[str] = mapped_column(
        String(32), default="free", server_default="free", nullable=False
    )
    risk_ack_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
