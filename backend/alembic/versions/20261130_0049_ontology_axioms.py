"""ontology eng axioms (QONT6)

Revision ID: 0049
Revises: 0048
Create Date: 2026-11-30 13:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0049"
down_revision: str | None = "0048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ontology_eng_axioms",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("subject_type_id", sa.String(length=32), nullable=False),
        sa.Column("config", JsonType, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("description", sa.String(length=1024), nullable=True),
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
            name=op.f("fk_ontology_eng_axioms_project_id_ontology_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["ontology_project_versions.id"],
            name=op.f("fk_ontology_eng_axioms_version_id_ontology_project_versions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["subject_type_id"],
            ["ontology_eng_types.id"],
            name=op.f("fk_ontology_eng_axioms_subject_type_id_ontology_eng_types"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_axioms")),
    )
    op.create_index(
        "ix_ontology_eng_axioms_version",
        "ontology_eng_axioms",
        ["org_id", "project_id", "version_id"],
    )
    op.create_index(
        "ix_ontology_eng_axioms_subject",
        "ontology_eng_axioms",
        ["org_id", "subject_type_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ontology_eng_axioms_subject", table_name="ontology_eng_axioms")
    op.drop_index("ix_ontology_eng_axioms_version", table_name="ontology_eng_axioms")
    op.drop_table("ontology_eng_axioms")
