"""add paper runner lease columns

Revision ID: d4f1a9c73b20
Revises: c1a7f3d92e40
Create Date: 2026-12-07 18:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4f1a9c73b20"
down_revision: str | Sequence[str] | None = "c1a7f3d92e40"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "strategy_instances",
        sa.Column("paper_lease_owner", sa.String(length=128), nullable=True),
    )
    op.add_column(
        "strategy_instances",
        sa.Column("paper_lease_until", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("strategy_instances", "paper_lease_until")
    op.drop_column("strategy_instances", "paper_lease_owner")
