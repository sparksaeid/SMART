"""create paper trading state, events and equity

Revision ID: c1a7f3d92e40
Revises: b7e2c4d91a20
Create Date: 2026-12-07 17:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c1a7f3d92e40"
down_revision: str | Sequence[str] | None = "b7e2c4d91a20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "strategy_instances",
        sa.Column("mode", sa.String(length=8), server_default="paper", nullable=False),
    )
    op.add_column(
        "strategy_instances",
        sa.Column(
            "paper_status",
            sa.String(length=9),
            server_default="stopped",
            nullable=False,
        ),
    )
    op.add_column(
        "strategy_instances",
        sa.Column(
            "virtual_balance",
            sa.Numeric(18, 8),
            server_default="10000",
            nullable=False,
        ),
    )
    op.add_column(
        "strategy_instances",
        sa.Column("paper_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "strategy_instances",
        sa.Column(
            "paper_state",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "mode",
        "strategy_instances",
        "mode IN ('paper', 'live')",
    )
    op.create_check_constraint(
        "paper_status",
        "strategy_instances",
        "paper_status IN ('running', 'paused', 'stopped')",
    )

    op.create_table(
        "paper_events",
        sa.Column("instance_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(length=24), nullable=False),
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
        sa.CheckConstraint(
            "type IN ('started', 'paused', 'stopped', 'decision', "
            "'position_opened', 'position_closed', 'error')",
            name="type",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["instance_id"],
            ["strategy_instances.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_paper_events_instance_created",
        "paper_events",
        ["instance_id", "created_at"],
    )

    op.create_table(
        "paper_equity_points",
        sa.Column("instance_id", sa.Uuid(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("balance", sa.Numeric(18, 8), nullable=False),
        sa.Column("equity", sa.Numeric(18, 8), nullable=False),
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
        sa.CheckConstraint("balance >= 0", name="balance"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["instance_id"],
            ["strategy_instances.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_paper_equity_instance_recorded",
        "paper_equity_points",
        ["instance_id", "recorded_at"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_paper_equity_instance_recorded",
        table_name="paper_equity_points",
    )
    op.drop_table("paper_equity_points")
    op.drop_index("ix_paper_events_instance_created", table_name="paper_events")
    op.drop_table("paper_events")
    op.drop_constraint("paper_status", "strategy_instances", type_="check")
    op.drop_constraint("mode", "strategy_instances", type_="check")
    op.drop_column("strategy_instances", "paper_state")
    op.drop_column("strategy_instances", "paper_started_at")
    op.drop_column("strategy_instances", "virtual_balance")
    op.drop_column("strategy_instances", "paper_status")
    op.drop_column("strategy_instances", "mode")
