"""track paper running time and live checklist acceptance

Revision ID: f6d3c9e52a41
Revises: e5c2b8d41f30
Create Date: 2026-12-07 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f6d3c9e52a41"
down_revision: str | Sequence[str] | None = "e5c2b8d41f30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "strategy_instances",
        sa.Column("paper_run_seconds", sa.Numeric(20, 3), server_default="0", nullable=False),
    )
    op.add_column(
        "strategy_instances",
        sa.Column("paper_run_since", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "strategy_instances",
        sa.Column("live_checklist_version", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "strategy_instances",
        sa.Column("live_checklist_accepted_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("strategy_instances", "live_checklist_accepted_at")
    op.drop_column("strategy_instances", "live_checklist_version")
    op.drop_column("strategy_instances", "paper_run_since")
    op.drop_column("strategy_instances", "paper_run_seconds")
