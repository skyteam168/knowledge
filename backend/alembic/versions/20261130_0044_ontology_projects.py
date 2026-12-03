"""ontology projects / versions / eng types (QONT1)

Revision ID: 0044
Revises: 0043
Create Date: 2026-11-30 08:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0044"
down_revision: str | None = "0043"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ontology_projects",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("namespace", sa.String(length=256), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("org_id", "name", name="uq_ontology_projects_org_name"),
        sa.UniqueConstraint("org_id", "namespace", name="uq_ontology_projects_org_ns"),
    )
    op.create_index("ix_ontology_projects_org", "ontology_projects", ["org_id"])

    op.create_table(
        "ontology_project_versions",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_label", sa.String(length=64), nullable=False),
        sa.Column("base_version_id", sa.String(length=32), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("description", sa.String(length=512), nullable=True),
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
            ["project_id"], ["ontology_projects.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["base_version_id"],
            ["ontology_project_versions.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "org_id",
            "project_id",
            "version_label",
            name="uq_ontology_project_versions_label",
        ),
    )
    op.create_index(
        "ix_ontology_project_versions_project",
        "ontology_project_versions",
        ["org_id", "project_id"],
    )
    op.create_index(
        "ix_ontology_project_versions_current",
        "ontology_project_versions",
        ["org_id", "project_id", "is_current"],
    )

    op.create_table(
        "ontology_eng_types",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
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
            ["project_id"], ["ontology_projects.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["version_id"], ["ontology_project_versions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "org_id",
            "version_id",
            "name",
            name="uq_ontology_eng_types_version_name",
        ),
    )
    op.create_index(
        "ix_ontology_eng_types_version",
        "ontology_eng_types",
        ["org_id", "project_id", "version_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ontology_eng_types_version", table_name="ontology_eng_types")
    op.drop_table("ontology_eng_types")
    op.drop_index(
        "ix_ontology_project_versions_current", table_name="ontology_project_versions"
    )
    op.drop_index(
        "ix_ontology_project_versions_project", table_name="ontology_project_versions"
    )
    op.drop_table("ontology_project_versions")
    op.drop_index("ix_ontology_projects_org", table_name="ontology_projects")
    op.drop_table("ontology_projects")
