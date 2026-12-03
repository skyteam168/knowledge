"""ontology eng quality run records (QONT10.2)

Revision ID: 0054
Revises: 0053
Create Date: 2026-12-01 12:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")

revision: str = "0054"
down_revision: str | None = "0053"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ontology_eng_quality_runs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pass_rate", sa.Float(), nullable=False),
        sa.Column("issue_count", sa.Integer(), nullable=False),
        sa.Column("severe_count", sa.Integer(), nullable=False),
        sa.Column("general_count", sa.Integer(), nullable=False),
        sa.Column("goal_coverage_rate", sa.Float(), nullable=False),
        sa.Column("issues", JsonType, nullable=False),
        sa.Column("created_by", sa.String(length=32), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["ontology_projects.id"],
            name=op.f("fk_ontology_eng_quality_runs_project_id_ontology_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["ontology_project_versions.id"],
            name=op.f("fk_ontology_eng_quality_runs_version_id_project_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_quality_runs")),
    )
    op.create_index(
        "ix_ontology_eng_quality_runs_org_id",
        "ontology_eng_quality_runs",
        ["org_id"],
    )
    op.create_index(
        "ix_ontology_eng_quality_runs_version",
        "ontology_eng_quality_runs",
        ["org_id", "project_id", "version_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ontology_eng_quality_runs_version",
        table_name="ontology_eng_quality_runs",
    )
    op.drop_index(
        "ix_ontology_eng_quality_runs_org_id",
        table_name="ontology_eng_quality_runs",
    )
    op.drop_table("ontology_eng_quality_runs")
