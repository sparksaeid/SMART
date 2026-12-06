"""create backtest runs, artifacts and idempotency

Revision ID: 7c02e8dadbc1
Revises: 0b3bcf856279
Create Date: 2026-12-06 12:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "7c02e8dadbc1"
down_revision: str | Sequence[str] | None = "0b3bcf856279"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "backtest_runs",
        sa.Column("strategy_instance_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column(
            "request_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("cache_key", sa.String(length=64), nullable=True),
        sa.Column("data_version", sa.String(length=71), nullable=True),
        sa.Column("progress", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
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
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'done', 'failed', 'canceled')",
            name=op.f("ck_backtest_runs_status"),
        ),
        sa.CheckConstraint(
            "progress BETWEEN 0 AND 100",
            name=op.f("ck_backtest_runs_progress"),
        ),
        sa.ForeignKeyConstraint(
            ["strategy_instance_id"],
            ["strategy_instances.id"],
            name=op.f("fk_backtest_runs_strategy_instance_id_strategy_instances"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_backtest_runs_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backtest_runs")),
    )
    op.create_index(
        "ix_backtest_runs_status_created",
        "backtest_runs",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_backtest_runs_user_created",
        "backtest_runs",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_backtest_runs_user_id",
        "backtest_runs",
        ["user_id"],
        unique=False,
    )
    op.create_table(
        "backtest_artifacts",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("path", sa.String(length=512), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("content_hash", sa.String(length=71), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('equity', 'trades', 'metrics', 'events')",
            name=op.f("ck_backtest_artifacts_kind"),
        ),
        sa.CheckConstraint(
            "size_bytes >= 0",
            name=op.f("ck_backtest_artifacts_size_bytes"),
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["backtest_runs.id"],
            name=op.f("fk_backtest_artifacts_run_id_backtest_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backtest_artifacts")),
        sa.UniqueConstraint(
            "run_id",
            "kind",
            name=op.f("uq_backtest_artifacts_run_kind"),
        ),
    )
    op.create_index(
        "ix_backtest_artifacts_run_id",
        "backtest_artifacts",
        ["run_id"],
        unique=False,
    )
    op.create_table(
        "backtest_idempotency",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["backtest_runs.id"],
            name=op.f("fk_backtest_idempotency_run_id_backtest_runs"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_backtest_idempotency_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_backtest_idempotency")),
        sa.UniqueConstraint(
            "user_id",
            "idempotency_key",
            name=op.f("uq_backtest_idempotency_user_key"),
        ),
    )
    op.create_index(
        "ix_backtest_idempotency_user_id",
        "backtest_idempotency",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP INDEX IF EXISTS ix_backtest_idempotency_user_id")
    op.drop_table("backtest_idempotency")
    op.execute("DROP INDEX IF EXISTS ix_backtest_artifacts_run_id")
    op.drop_table("backtest_artifacts")
    op.execute("DROP INDEX IF EXISTS ix_backtest_runs_user_id")
    op.execute("DROP INDEX IF EXISTS ix_backtest_runs_user_created")
    op.execute("DROP INDEX IF EXISTS ix_backtest_runs_status_created")
    op.drop_table("backtest_runs")
