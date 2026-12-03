"""terminology fields + ontology eng enums / datatypes / attrs (QONT3)

Revision ID: 0046
Revises: 0045
Create Date: 2026-11-30 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0046"
down_revision: str | None = "0045"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.add_column(
        "terminology_entities",
        sa.Column("english_name", sa.String(length=256), nullable=True),
    )
    op.add_column(
        "terminology_entities",
        sa.Column("business_abbr", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "terminology_entities",
        sa.Column("source", sa.String(length=256), nullable=True),
    )

    op.add_column(
        "ontology_eng_types",
        sa.Column("term_id", sa.String(length=32), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_ontology_eng_types_term_id_terminology_entities"),
        "ontology_eng_types",
        "terminology_entities",
        ["term_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_ontology_eng_types_term",
        "ontology_eng_types",
        ["org_id", "term_id"],
    )

    op.create_table(
        "ontology_eng_enums",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=True),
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
            ["project_id"],
            ["ontology_projects.id"],
            name=op.f("fk_ontology_eng_enums_project_id_ontology_projects"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_enums")),
        sa.UniqueConstraint(
            "org_id",
            "project_id",
            "name",
            name="uq_ontology_eng_enums_scope_name",
        ),
    )
    op.create_index(
        "ix_ontology_eng_enums_org",
        "ontology_eng_enums",
        ["org_id", "project_id"],
    )

    op.create_table(
        "ontology_eng_enum_items",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("enum_id", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("description", sa.String(length=512), nullable=True),
        sa.Column("note", sa.String(length=512), nullable=True),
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
            ["enum_id"],
            ["ontology_eng_enums.id"],
            name=op.f("fk_ontology_eng_enum_items_enum_id_ontology_eng_enums"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_enum_items")),
        sa.UniqueConstraint(
            "org_id",
            "enum_id",
            "key",
            name="uq_ontology_eng_enum_items_key",
        ),
    )
    op.create_index(
        "ix_ontology_eng_enum_items_enum",
        "ontology_eng_enum_items",
        ["org_id", "enum_id"],
    )

    op.create_table(
        "ontology_eng_business_datatypes",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=32), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("config", JsonType, nullable=False, server_default=sa.text("'{}'")),
        sa.Column("enum_id", sa.String(length=32), nullable=True),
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
            name=op.f(
                "fk_ontology_eng_business_datatypes_project_id_ontology_projects"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["enum_id"],
            ["ontology_eng_enums.id"],
            name=op.f(
                "fk_ontology_eng_business_datatypes_enum_id_ontology_eng_enums"
            ),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "id", name=op.f("pk_ontology_eng_business_datatypes")
        ),
        sa.UniqueConstraint(
            "org_id",
            "project_id",
            "name",
            name="uq_ontology_eng_business_datatypes_name",
        ),
    )
    op.create_index(
        "ix_ontology_eng_business_datatypes_org",
        "ontology_eng_business_datatypes",
        ["org_id", "project_id"],
    )
    op.create_index(
        "ix_ontology_eng_business_datatypes_enum",
        "ontology_eng_business_datatypes",
        ["org_id", "enum_id"],
    )

    op.create_table(
        "ontology_eng_type_attrs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("type_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.String(length=1024), nullable=True),
        sa.Column("ref_kind", sa.String(length=16), nullable=False),
        sa.Column("platform_type", sa.String(length=16), nullable=True),
        sa.Column("business_datatype_id", sa.String(length=32), nullable=True),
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
            ["type_id"],
            ["ontology_eng_types.id"],
            name=op.f("fk_ontology_eng_type_attrs_type_id_ontology_eng_types"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["business_datatype_id"],
            ["ontology_eng_business_datatypes.id"],
            name=op.f(
                "fk_ontology_eng_type_attrs_business_datatype_id_ontology_eng_business_datatypes"
            ),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_type_attrs")),
        sa.UniqueConstraint(
            "org_id",
            "type_id",
            "code",
            name="uq_ontology_eng_type_attrs_code",
        ),
    )
    op.create_index(
        "ix_ontology_eng_type_attrs_type",
        "ontology_eng_type_attrs",
        ["org_id", "type_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ontology_eng_type_attrs_type", table_name="ontology_eng_type_attrs")
    op.drop_table("ontology_eng_type_attrs")
    op.drop_index(
        "ix_ontology_eng_business_datatypes_enum",
        table_name="ontology_eng_business_datatypes",
    )
    op.drop_index(
        "ix_ontology_eng_business_datatypes_org",
        table_name="ontology_eng_business_datatypes",
    )
    op.drop_table("ontology_eng_business_datatypes")
    op.drop_index(
        "ix_ontology_eng_enum_items_enum", table_name="ontology_eng_enum_items"
    )
    op.drop_table("ontology_eng_enum_items")
    op.drop_index("ix_ontology_eng_enums_org", table_name="ontology_eng_enums")
    op.drop_table("ontology_eng_enums")
    op.drop_index("ix_ontology_eng_types_term", table_name="ontology_eng_types")
    op.drop_constraint(
        op.f("fk_ontology_eng_types_term_id_terminology_entities"),
        "ontology_eng_types",
        type_="foreignkey",
    )
    op.drop_column("ontology_eng_types", "term_id")
    op.drop_column("terminology_entities", "source")
    op.drop_column("terminology_entities", "business_abbr")
    op.drop_column("terminology_entities", "english_name")
