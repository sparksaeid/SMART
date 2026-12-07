"""Global economic calendar events and sync health."""

from __future__ import annotations

from datetime import datetime

from smart_core.db import Base, TimestampMixin, UUIDPrimaryKeyMixin
from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column


class NewsEventRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "news_events"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_news_events_event_id"),
        CheckConstraint("impact IN ('low', 'medium', 'high')", name="impact"),
        Index("ix_news_events_time_currency", "time_utc", "currency"),
    )

    event_id: Mapped[str] = mapped_column(String(32), nullable=False)
    time_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    impact: Mapped[str] = mapped_column(String(8), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    forecast: Mapped[str | None] = mapped_column(String(64))
    previous: Mapped[str | None] = mapped_column(String(64))
    actual: Mapped[str | None] = mapped_column(String(64))
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    source: Mapped[str] = mapped_column(
        String(32), default="forex_factory", server_default="forex_factory", nullable=False
    )
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class NewsSyncState(Base):
    __tablename__ = "news_sync_state"
    __table_args__ = (
        CheckConstraint("id = 1", name="singleton"),
        CheckConstraint(
            "status IN ('healthy', 'stale', 'degraded')",
            name="status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(
        String(16), default="degraded", server_default=text("'degraded'"), nullable=False
    )
