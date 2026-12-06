"""create broker accounts, credentials and terminals

Revision ID: b7e2c4d91a20
Revises: d4b8e2a61f13
Create Date: 2026-12-07 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "b7e2c4d91a20"
down_revision: str | Sequence[str] | None = "d4b8e2a61f13"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "broker_accounts",
        sa.Column("broker", sa.String(length=16), server_default="aron", nullable=False),
        sa.Column("platform", sa.String(length=8), server_default="mt5", nullable=False),
        sa.Column("server", sa.String(length=128), nullable=False),
        sa.Column("login_masked", sa.String(length=64), nullable=False),
        sa.Column(
            "access_level",
            sa.String(length=8),
            server_default="investor",
            nullable=False,
        ),
        sa.Column("mode", sa.String(length=8), server_default="monitor", nullable=False),
        sa.Column("status", sa.String(length=9), server_default="pending", nullable=False),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.CheckConstraint("broker IN ('aron')", name="broker"),
        sa.CheckConstraint("platform IN ('mt5')", name="platform"),
        sa.CheckConstraint("access_level IN ('investor', 'trade')", name="access_level"),
        sa.CheckConstraint("mode IN ('monitor', 'paper', 'live')", name="mode"),
        sa.CheckConstraint(
            "status IN ('pending', 'connected', 'error', 'disabled')",
            name="status",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_broker_accounts_user_status",
        "broker_accounts",
        ["user_id", "status"],
    )

    op.create_table(
        "account_credentials",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=8), nullable=False),
        sa.Column(
            "envelope",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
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
        sa.CheckConstraint("kind IN ('login', 'password')", name="kind"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["broker_accounts.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_id", "kind", name="uq_account_credentials_kind"),
    )
    op.create_index(
        "ix_account_credentials_account_id",
        "account_credentials",
        ["account_id"],
    )

    op.create_table(
        "terminals",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("host_id", sa.String(length=64), server_default="local", nullable=False),
        sa.Column("prefix_path", sa.String(length=512), nullable=False),
        sa.Column("state", sa.String(length=9), server_default="stopped", nullable=False),
        sa.Column("process_id", sa.Integer(), nullable=True),
        sa.Column("container_id", sa.String(length=128), nullable=True),
        sa.Column("last_health_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stopped_at", sa.DateTime(timezone=True), nullable=True),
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
            "state IN ('stopped', 'starting', 'running', 'error')",
            name="state",
        ),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["broker_accounts.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("account_id", name="uq_terminals_account_id"),
    )
    op.create_index("ix_terminals_state", "terminals", ["state"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_terminals_state", table_name="terminals")
    op.drop_table("terminals")
    op.drop_index("ix_account_credentials_account_id", table_name="account_credentials")
    op.drop_table("account_credentials")
    op.drop_index("ix_broker_accounts_user_status", table_name="broker_accounts")
    op.drop_table("broker_accounts")
