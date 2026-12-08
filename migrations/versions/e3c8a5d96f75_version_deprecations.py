"""create version deprecations

Revision ID: e3c8a5d96f75
Revises: d2b7f4c85e64
Create Date: 2026-12-08 13:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e3c8a5d96f75"
down_revision: str | Sequence[str] | None = "d2b7f4c85e64"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "version_deprecations",
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("message_en", sa.Text(), nullable=False),
        sa.Column("message_fa", sa.Text(), nullable=False),
        sa.Column("deprecated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("force_stopped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("force_stop_reason", sa.String(length=64), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["strategy_versions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("version_deprecations")
