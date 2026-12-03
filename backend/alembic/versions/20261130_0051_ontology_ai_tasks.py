"""ontology eng AI modeling tasks (QONT8.1)

Revision ID: 0051
Revises: 0050
Create Date: 2026-11-30 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0051"
down_revision: str | None = "0050"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ontology_eng_ai_tasks",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=1024), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("fail_reason", sa.String(length=1024), nullable=True),
        sa.Column("candidate_count", sa.Integer(), nullable=False),
        sa.Column("source_kind", sa.String(length=16), nullable=True),
        sa.Column("document_id", sa.String(length=32), nullable=True),
        sa.Column("file_name", sa.String(length=256), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("storage_key", sa.String(length=512), nullable=True),
        sa.Column("created_by", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["ontology_projects.id"],
            name=op.f("fk_ontology_eng_ai_tasks_project_id_ontology_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["ontology_project_versions.id"],
            name=op.f(
                "fk_ontology_eng_ai_tasks_version_id_ontology_project_versions"
            ),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_ai_tasks")),
    )
    op.create_index(
        "ix_ontology_eng_ai_tasks_version",
        "ontology_eng_ai_tasks",
        ["org_id", "project_id", "version_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ontology_eng_ai_tasks_version", table_name="ontology_eng_ai_tasks"
    )
    op.drop_table("ontology_eng_ai_tasks")
