"""Auto-apply per campaign manager, switched in the UI (was one AUTO_APPLY setting for all).

Existing managers keep what the deployment used: the AUTO_APPLY setting at upgrade time.

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from campopt.config import Settings

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "strategy_settings",
        sa.Column("auto_apply", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    if not Settings().auto_apply:
        op.execute(sa.text("UPDATE strategy_settings SET auto_apply = false"))


def downgrade() -> None:
    op.drop_column("strategy_settings", "auto_apply")
