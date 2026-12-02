"""Store numbers as exact decimals: 3 places, 6 for LLM cost.

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NUMBER = sa.Numeric(12, 3)
COST = sa.Numeric(12, 6)
COLUMNS = {
    "campaigns": {"launch_budget": NUMBER},
    "budget_history": {"budget": NUMBER},
    "hard_rules": {"threshold": NUMBER, "min_spend": NUMBER},
    "presets": {
        c: NUMBER
        for c in ("margin", "max_up", "max_down", "p_up", "p_down", "p_pause", "half_life")
    }
    | {"min_spend": NUMBER},
    "strategy_settings": {"target_roas": NUMBER},
    "runs": {"llm_cost": COST},
    "recommendations": {
        c: NUMBER for c in ("budget", "new_budget", "roas", "q10", "q90", "p_above_target")
    },
    "llm_assessments": {"cost": COST},
}


def upgrade() -> None:
    for table, columns in COLUMNS.items():
        with op.batch_alter_table(table) as batch:  # batch mode: SQLite can't alter types
            for name, type_ in columns.items():
                batch.alter_column(
                    name, type_=type_, existing_type=sa.Double(), existing_nullable=False
                )


def downgrade() -> None:
    for table, columns in COLUMNS.items():
        with op.batch_alter_table(table) as batch:
            for name, type_ in columns.items():
                batch.alter_column(
                    name, type_=sa.Double(), existing_type=type_, existing_nullable=False
                )
