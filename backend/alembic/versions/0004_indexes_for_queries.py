"""Indexes that match the app's queries (checked with EXPLAIN on MySQL).

- llm_assessments(as_of): the LLM cache reads the last 7 days (was a full scan).
- runs(status, id): the newest finished run (was a full scan); runs(as_of) had no query.
- recommendations(campaign_id, run_id) and budget_history(campaign_id, effective_date, id):
  campaign detail without a sort; each replaces the single-column campaign_id index.

New indexes are created before the old ones are dropped, so MySQL's foreign keys always have one.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_llm_assessments_as_of", "llm_assessments", ["as_of"])
    with op.batch_alter_table("runs") as batch:
        batch.create_index("ix_runs_status_id", ["status", "id"])
        batch.drop_index("ix_runs_as_of")
    with op.batch_alter_table("recommendations") as batch:
        batch.create_index("ix_recommendations_campaign_run", ["campaign_id", "run_id"])
        batch.drop_index("ix_recommendations_campaign_id")
    with op.batch_alter_table("budget_history") as batch:
        batch.create_index(
            "ix_budget_history_campaign_date", ["campaign_id", "effective_date", "id"]
        )
        batch.drop_index("ix_budget_history_campaign_id")


def downgrade() -> None:
    with op.batch_alter_table("budget_history") as batch:
        batch.create_index("ix_budget_history_campaign_id", ["campaign_id"])
        batch.drop_index("ix_budget_history_campaign_date")
    with op.batch_alter_table("recommendations") as batch:
        batch.create_index("ix_recommendations_campaign_id", ["campaign_id"])
        batch.drop_index("ix_recommendations_campaign_run")
    with op.batch_alter_table("runs") as batch:
        batch.create_index("ix_runs_as_of", ["as_of"])
        batch.drop_index("ix_runs_status_id")
    op.drop_index("ix_llm_assessments_as_of", "llm_assessments")
