"""create platform flags and notification delivery marker

Revision ID: c3d9e1f4a2b6
Revises: a1f4c7e29b83
Create Date: 2026-12-08 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3d9e1f4a2b6"
down_revision: str | Sequence[str] | None = "a1f4c7e29b83"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "platform_flags",
        sa.Column("id", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "live_trading_enabled",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "risk_max_risk_percent",
            sa.Numeric(precision=5, scale=2),
            server_default="2",
            nullable=False,
        ),
        sa.Column(
            "risk_max_total_open_percent",
            sa.Numeric(precision=5, scale=2),
            server_default="10",
            nullable=False,
        ),
        sa.Column(
            "risk_max_daily_loss_percent",
            sa.Numeric(precision=5, scale=2),
            server_default="10",
            nullable=False,
        ),
        sa.Column("backtest_max_concurrent", sa.Integer(), server_default="2", nullable=False),
        sa.Column("backtest_max_years", sa.Integer(), server_default="5", nullable=False),
        sa.Column("backtest_daily_quota", sa.Integer(), server_default="30", nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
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
        sa.CheckConstraint("id = 1", name="singleton"),
        sa.CheckConstraint("risk_max_risk_percent > 0", name="risk_max_risk_percent"),
        sa.CheckConstraint("risk_max_total_open_percent > 0", name="risk_max_total_open_percent"),
        sa.CheckConstraint("risk_max_daily_loss_percent > 0", name="risk_max_daily_loss_percent"),
        sa.CheckConstraint("backtest_max_concurrent BETWEEN 1 AND 20", name="concurrent"),
        sa.CheckConstraint("backtest_max_years BETWEEN 1 AND 10", name="max_years"),
        sa.CheckConstraint("backtest_daily_quota BETWEEN 0 AND 1000", name="daily_quota"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.add_column(
        "notifications",
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("notifications", "delivered_at")
    op.drop_table("platform_flags")
