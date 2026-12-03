"""ontology eng data rules (QONT7)

Revision ID: 0050
Revises: 0049
Create Date: 2026-11-30 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0050"
down_revision: str | None = "0049"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "ontology_eng_data_rules",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("type_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("combinator", sa.String(length=8), nullable=False, server_default="or"),
        sa.Column("level", sa.String(length=16), nullable=False, server_default="error"),
        sa.Column("fail_message", sa.String(length=512), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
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
            name=op.f("fk_ontology_eng_data_rules_project_id_ontology_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["version_id"],
            ["ontology_project_versions.id"],
            name=op.f(
                "fk_ontology_eng_data_rules_version_id_ontology_project_versions"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["type_id"],
            ["ontology_eng_types.id"],
            name=op.f("fk_ontology_eng_data_rules_type_id_ontology_eng_types"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_data_rules")),
    )
    op.create_index(
        "ix_ontology_eng_data_rules_version",
        "ontology_eng_data_rules",
        ["org_id", "project_id", "version_id"],
    )
    op.create_index(
        "ix_ontology_eng_data_rules_type",
        "ontology_eng_data_rules",
        ["org_id", "type_id"],
    )

    op.create_table(
        "ontology_eng_data_rule_conditions",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("rule_id", sa.String(length=32), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("field_code", sa.String(length=64), nullable=False),
        sa.Column("config", JsonType, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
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
            ["rule_id"],
            ["ontology_eng_data_rules.id"],
            name=op.f(
                "fk_ontology_eng_data_rule_conditions_rule_id_ontology_eng_data_rules"
            ),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_ontology_eng_data_rule_conditions")
        ),
    )
    op.create_index(
        "ix_ontology_eng_data_rule_conditions_rule",
        "ontology_eng_data_rule_conditions",
        ["org_id", "rule_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ontology_eng_data_rule_conditions_rule",
        table_name="ontology_eng_data_rule_conditions",
    )
    op.drop_table("ontology_eng_data_rule_conditions")
    op.drop_index(
        "ix_ontology_eng_data_rules_type", table_name="ontology_eng_data_rules"
    )
    op.drop_index(
        "ix_ontology_eng_data_rules_version", table_name="ontology_eng_data_rules"
    )
    op.drop_table("ontology_eng_data_rules")
