"""create news events and sync health

Revision ID: c9a6e2b74d63
Revises: b8f5d1a63c52
Create Date: 2026-12-08 11:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9a6e2b74d63"
down_revision: str | Sequence[str] | None = "b8f5d1a63c52"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "news_events",
        sa.Column("event_id", sa.String(length=32), nullable=False),
        sa.Column("time_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("impact", sa.String(length=8), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("forecast", sa.String(length=64), nullable=True),
        sa.Column("previous", sa.String(length=64), nullable=True),
        sa.Column("actual", sa.String(length=64), nullable=True),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("source", sa.String(length=32), server_default="forex_factory", nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("impact IN ('low', 'medium', 'high')", name="impact"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", name="uq_news_events_event_id"),
    )
    op.create_index("ix_news_events_time_currency", "news_events", ["time_utc", "currency"])

    op.create_table(
        "news_sync_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=512), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="degraded", nullable=False),
        sa.CheckConstraint("id = 1", name="singleton"),
        sa.CheckConstraint("status IN ('healthy', 'stale', 'degraded')", name="status"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("news_sync_state")
    op.drop_index("ix_news_events_time_currency", table_name="news_events")
    op.drop_table("news_events")
