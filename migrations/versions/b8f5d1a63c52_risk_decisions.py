"""add risk decisions and the risk-pause marker

Revision ID: b8f5d1a63c52
Revises: f6d3c9e52a41
Create Date: 2026-12-08 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b8f5d1a63c52"
down_revision: str | Sequence[str] | None = "f6d3c9e52a41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "strategy_instances",
        sa.Column("risk_paused_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "strategy_instances",
        sa.Column("risk_pause_reason", sa.String(length=32), nullable=True),
    )
    op.create_table(
        "risk_decisions",
        sa.Column("instance_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=8), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Numeric(18, 8), nullable=True),
        sa.Column("risk_pct", sa.Numeric(18, 8), server_default="0", nullable=False),
        sa.Column("risk_amount", sa.Numeric(18, 8), server_default="0", nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.CheckConstraint("action IN ('accept', 'modify', 'reject')", name="action"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["instance_id"],
            ["strategy_instances.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_risk_decisions_instance_created",
        "risk_decisions",
        ["instance_id", "created_at"],
    )
    op.create_index("ix_risk_decisions_user_id", "risk_decisions", ["user_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_risk_decisions_user_id", table_name="risk_decisions")
    op.drop_index("ix_risk_decisions_instance_created", table_name="risk_decisions")
    op.drop_table("risk_decisions")
    op.drop_column("strategy_instances", "risk_pause_reason")
    op.drop_column("strategy_instances", "risk_paused_at")
