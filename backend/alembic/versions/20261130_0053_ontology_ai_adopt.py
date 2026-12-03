"""ontology eng AI candidate adoption target (QONT8.3)

Revision ID: 0053
Revises: 0052
Create Date: 2026-11-30 16:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0053"
down_revision: str | None = "0052"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ontology_eng_ai_candidates",
        sa.Column("adopted_id", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("ontology_eng_ai_candidates", "adopted_id")
