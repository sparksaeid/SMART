"""instance config

Revision ID: 1fd8bd563c3c
Revises: c3d9e1f4a2b6
Create Date: 2026-12-09 06:57:45.930072

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "1fd8bd563c3c"
down_revision: str | Sequence[str] | None = "c3d9e1f4a2b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for column in ("risk_profile", "session_config", "news_config"):
        op.add_column(
            "strategy_instances",
            sa.Column(
                column,
                postgresql.JSONB(astext_type=sa.Text()),
                server_default=sa.text("'{}'::jsonb"),
                nullable=False,
            ),
        )


def downgrade() -> None:
    for column in ("news_config", "session_config", "risk_profile"):
        op.drop_column("strategy_instances", column)
