"""Runs can be queued: the API creates the row, the worker runs it.

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = sa.Enum("running", "done", "failed", name="run_status")
NEW = sa.Enum("queued", "running", "done", "failed", name="run_status")


def upgrade() -> None:
    with op.batch_alter_table("runs") as batch:
        batch.alter_column("status", type_=NEW, existing_type=OLD, existing_nullable=False)


def downgrade() -> None:
    op.execute("UPDATE runs SET status = 'failed' WHERE status = 'queued'")
    with op.batch_alter_table("runs") as batch:
        batch.alter_column("status", type_=OLD, existing_type=NEW, existing_nullable=False)
