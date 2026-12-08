"""create user limits

Revision ID: a1f4c7e29b83
Revises: e3c8a5d96f75
Create Date: 2026-12-08 14:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1f4c7e29b83"
down_revision: str | Sequence[str] | None = "e3c8a5d96f75"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "user_limits",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("max_concurrent", sa.Integer(), server_default="2", nullable=False),
        sa.Column("max_years", sa.Integer(), server_default="5", nullable=False),
        sa.Column("daily_quota", sa.Integer(), server_default="30", nullable=False),
        sa.Column("overflow", sa.String(length=8), server_default="reject", nullable=False),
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
        sa.CheckConstraint("daily_quota BETWEEN 0 AND 1000", name="daily_quota"),
        sa.CheckConstraint("max_concurrent BETWEEN 1 AND 20", name="max_concurrent"),
        sa.CheckConstraint("max_years BETWEEN 1 AND 10", name="max_years"),
        sa.CheckConstraint("overflow IN ('reject', 'queue')", name="overflow"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_user_limits_user_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("user_limits")
