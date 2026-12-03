"""ontology eng AI parse pipeline (QONT8.2)

Revision ID: 0052
Revises: 0051
Create Date: 2026-11-30 16:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0052"
down_revision: str | None = "0051"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ontology_eng_ai_evidence",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("task_id", sa.String(length=32), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("ref", sa.String(length=16), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("file_name", sa.String(length=256), nullable=False),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("chapter", sa.String(length=512), nullable=True),
        sa.Column("paragraph_index", sa.Integer(), nullable=True),
        sa.Column("text", sa.String(length=4000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["ontology_eng_ai_tasks.id"],
            name=op.f("fk_ontology_eng_ai_evidence_task_id_ontology_eng_ai_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_ai_evidence")),
        sa.UniqueConstraint(
            "org_id",
            "task_id",
            "ref",
            name="uq_ontology_eng_ai_evidence_ref",
        ),
    )
    op.create_index(
        "ix_ontology_eng_ai_evidence_task",
        "ontology_eng_ai_evidence",
        ["org_id", "task_id"],
        unique=False,
    )
    op.create_table(
        "ontology_eng_ai_rounds",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("task_id", sa.String(length=32), nullable=False),
        sa.Column("round_no", sa.Integer(), nullable=False),
        sa.Column("round_key", sa.String(length=32), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("summary", sa.String(length=1024), nullable=False),
        sa.Column("thinking", sa.String(length=16000), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error", sa.String(length=1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["ontology_eng_ai_tasks.id"],
            name=op.f("fk_ontology_eng_ai_rounds_task_id_ontology_eng_ai_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_ai_rounds")),
        sa.UniqueConstraint(
            "org_id",
            "task_id",
            "round_no",
            name="uq_ontology_eng_ai_rounds_no",
        ),
    )
    op.create_index(
        "ix_ontology_eng_ai_rounds_task",
        "ontology_eng_ai_rounds",
        ["org_id", "task_id"],
        unique=False,
    )
    op.create_table(
        "ontology_eng_ai_candidates",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("task_id", sa.String(length=32), nullable=False),
        sa.Column("round_no", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("payload", JsonType, nullable=False),
        sa.Column("evidence_refs", JsonType, nullable=False),
        sa.Column("adopt_status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"],
            ["ontology_eng_ai_tasks.id"],
            name=op.f("fk_ontology_eng_ai_candidates_task_id_ontology_eng_ai_tasks"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_ai_candidates")),
    )
    op.create_index(
        "ix_ontology_eng_ai_candidates_task",
        "ontology_eng_ai_candidates",
        ["org_id", "task_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ontology_eng_ai_candidates_task", table_name="ontology_eng_ai_candidates"
    )
    op.drop_table("ontology_eng_ai_candidates")
    op.drop_index("ix_ontology_eng_ai_rounds_task", table_name="ontology_eng_ai_rounds")
    op.drop_table("ontology_eng_ai_rounds")
    op.drop_index(
        "ix_ontology_eng_ai_evidence_task", table_name="ontology_eng_ai_evidence"
    )
    op.drop_table("ontology_eng_ai_evidence")
