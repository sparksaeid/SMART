"""add simulated_at to backtest runs

Revision ID: d4b8e2a61f13
Revises: f3a7c1d90b24
Create Date: 2026-12-06 14:25:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4b8e2a61f13"
down_revision: str | Sequence[str] | None = "f3a7c1d90b24"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "backtest_runs",
        sa.Column("simulated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("backtest_runs", "simulated_at")
