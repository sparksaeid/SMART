"""share trades and equity points across paper and live

Revision ID: e5c2b8d41f30
Revises: d4f1a9c73b20
Create Date: 2026-12-07 19:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e5c2b8d41f30"
down_revision: str | Sequence[str] | None = "d4f1a9c73b20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.rename_table("paper_equity_points", "equity_points")
    op.execute(
        "ALTER INDEX ix_paper_equity_instance_recorded RENAME TO ix_equity_instance_recorded"
    )
    op.add_column(
        "equity_points",
        sa.Column("source", sa.String(length=8), server_default="paper", nullable=False),
    )
    op.create_check_constraint("source", "equity_points", "source IN ('paper', 'live')")
    op.create_unique_constraint(
        "instance_recorded",
        "equity_points",
        ["instance_id", "recorded_at", "source"],
    )

    op.create_table(
        "trades",
        sa.Column("instance_id", sa.Uuid(), nullable=True),
        sa.Column("account_id", sa.Uuid(), nullable=True),
        sa.Column("source", sa.String(length=8), nullable=False),
        sa.Column("ticket", sa.String(length=64), nullable=True),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("side", sa.String(length=4), nullable=False),
        sa.Column("volume", sa.Numeric(18, 8), nullable=False),
        sa.Column("open_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open_price", sa.Numeric(18, 8), nullable=False),
        sa.Column("stop_loss", sa.Numeric(18, 8), nullable=True),
        sa.Column("take_profit", sa.Numeric(18, 8), nullable=True),
        sa.Column("close_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_price", sa.Numeric(18, 8), nullable=True),
        sa.Column("commission", sa.Numeric(18, 8), server_default="0", nullable=False),
        sa.Column("swap", sa.Numeric(18, 8), server_default="0", nullable=False),
        sa.Column("profit", sa.Numeric(18, 8), nullable=True),
        sa.Column(
            "tags",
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
            "source IN ('backtest', 'paper', 'live', 'synced')",
            name="source",
        ),
        sa.CheckConstraint("side IN ('buy', 'sell')", name="side"),
        sa.CheckConstraint("volume > 0", name="volume"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["instance_id"],
            ["strategy_instances.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["account_id"], ["broker_accounts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_id", "ticket", name="instance_ticket"),
    )
    op.create_index("ix_trades_instance_close", "trades", ["instance_id", "close_time"])
    op.create_index("ix_trades_user_source_open", "trades", ["user_id", "source", "open_time"])
    op.create_index("ix_trades_user_id", "trades", ["user_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_trades_user_id", table_name="trades")
    op.drop_index("ix_trades_user_source_open", table_name="trades")
    op.drop_index("ix_trades_instance_close", table_name="trades")
    op.drop_table("trades")
    op.drop_constraint("instance_recorded", "equity_points", type_="unique")
    op.drop_constraint("source", "equity_points", type_="check")
    op.drop_column("equity_points", "source")
    op.execute(
        "ALTER INDEX ix_equity_instance_recorded RENAME TO ix_paper_equity_instance_recorded"
    )
    op.rename_table("equity_points", "paper_equity_points")
