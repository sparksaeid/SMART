"""widen backtest cache key to fit the sha256 prefix

Revision ID: f3a7c1d90b24
Revises: 7c02e8dadbc1
Create Date: 2026-12-06 14:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3a7c1d90b24"
down_revision: str | Sequence[str] | None = "7c02e8dadbc1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "backtest_runs",
        "cache_key",
        existing_type=sa.String(length=64),
        type_=sa.String(length=71),
        existing_nullable=True,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        "backtest_runs",
        "cache_key",
        existing_type=sa.String(length=71),
        type_=sa.String(length=64),
        existing_nullable=True,
    )
