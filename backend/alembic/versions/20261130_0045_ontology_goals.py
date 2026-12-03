"""ontology eng goals / relations / links / verifications (QONT2)

Revision ID: 0045
Revises: 0044
Create Date: 2026-11-30 09:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0045"
down_revision: str | None = "0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ontology_eng_relations",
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
            name="uq_ontology_eng_relations_version_name",
        ),
    )
    op.create_index(
        "ix_ontology_eng_relations_version",
        "ontology_eng_relations",
        ["org_id", "project_id", "version_id"],
    )

    op.create_table(
        "ontology_eng_goals",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("question", sa.String(length=256), nullable=False),
        sa.Column("question_source", sa.String(length=256), nullable=True),
        sa.Column("business_scenario", sa.String(length=256), nullable=True),
        sa.Column(
            "priority",
            sa.String(length=16),
            nullable=False,
            server_default="medium",
        ),
        sa.Column("acceptance_criteria", sa.String(length=256), nullable=True),
        sa.Column(
            "verify_status",
            sa.String(length=16),
            nullable=False,
            server_default="pending",
        ),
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
    )
    op.create_index(
        "ix_ontology_eng_goals_version",
        "ontology_eng_goals",
        ["org_id", "project_id", "version_id"],
    )
    op.create_index(
        "ix_ontology_eng_goals_filters",
        "ontology_eng_goals",
        ["org_id", "version_id", "priority", "verify_status"],
    )

    op.create_table(
        "ontology_eng_goal_type_links",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("goal_id", sa.String(length=32), nullable=False),
        sa.Column("type_id", sa.String(length=32), nullable=False),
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
            ["goal_id"], ["ontology_eng_goals.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["type_id"], ["ontology_eng_types.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "org_id", "goal_id", "type_id", name="uq_ontology_eng_goal_type_links"
        ),
    )
    op.create_index(
        "ix_ontology_eng_goal_type_links_goal",
        "ontology_eng_goal_type_links",
        ["org_id", "goal_id"],
    )
    op.create_index(
        "ix_ontology_eng_goal_type_links_type",
        "ontology_eng_goal_type_links",
        ["org_id", "type_id"],
    )

    op.create_table(
        "ontology_eng_goal_relation_links",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("goal_id", sa.String(length=32), nullable=False),
        sa.Column("relation_id", sa.String(length=32), nullable=False),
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
            ["goal_id"], ["ontology_eng_goals.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["relation_id"], ["ontology_eng_relations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "org_id",
            "goal_id",
            "relation_id",
            name="uq_ontology_eng_goal_relation_links",
        ),
    )
    op.create_index(
        "ix_ontology_eng_goal_relation_links_goal",
        "ontology_eng_goal_relation_links",
        ["org_id", "goal_id"],
    )
    op.create_index(
        "ix_ontology_eng_goal_relation_links_rel",
        "ontology_eng_goal_relation_links",
        ["org_id", "relation_id"],
    )

    op.create_table(
        "ontology_eng_goal_verifications",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("goal_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("result", sa.String(length=16), nullable=False),
        sa.Column("note", sa.String(length=512), nullable=True),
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
            ["goal_id"], ["ontology_eng_goals.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ontology_eng_goal_verifications_goal",
        "ontology_eng_goal_verifications",
        ["org_id", "goal_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ontology_eng_goal_verifications_goal",
        table_name="ontology_eng_goal_verifications",
    )
    op.drop_table("ontology_eng_goal_verifications")
    op.drop_index(
        "ix_ontology_eng_goal_relation_links_rel",
        table_name="ontology_eng_goal_relation_links",
    )
    op.drop_index(
        "ix_ontology_eng_goal_relation_links_goal",
        table_name="ontology_eng_goal_relation_links",
    )
    op.drop_table("ontology_eng_goal_relation_links")
    op.drop_index(
        "ix_ontology_eng_goal_type_links_type",
        table_name="ontology_eng_goal_type_links",
    )
    op.drop_index(
        "ix_ontology_eng_goal_type_links_goal",
        table_name="ontology_eng_goal_type_links",
    )
    op.drop_table("ontology_eng_goal_type_links")
    op.drop_index("ix_ontology_eng_goals_filters", table_name="ontology_eng_goals")
    op.drop_index("ix_ontology_eng_goals_version", table_name="ontology_eng_goals")
    op.drop_table("ontology_eng_goals")
    op.drop_index(
        "ix_ontology_eng_relations_version", table_name="ontology_eng_relations"
    )
    op.drop_table("ontology_eng_relations")
