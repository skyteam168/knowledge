"""ontology eng relation endpoints + instance edges (QONT5)

Revision ID: 0048
Revises: 0047
Create Date: 2026-11-30 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0048"
down_revision: str | None = "0047"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ontology_eng_relations",
        sa.Column("from_type_id", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "ontology_eng_relations",
        sa.Column("to_type_id", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "ontology_eng_relations",
        sa.Column(
            "reversible",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "ontology_eng_relations",
        sa.Column("reverse_name", sa.String(length=128), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_ontology_eng_relations_from_type_id_ontology_eng_types"),
        "ontology_eng_relations",
        "ontology_eng_types",
        ["from_type_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        op.f("fk_ontology_eng_relations_to_type_id_ontology_eng_types"),
        "ontology_eng_relations",
        "ontology_eng_types",
        ["to_type_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_ontology_eng_relations_reverse",
        "ontology_eng_relations",
        ["org_id", "version_id", "reverse_name"],
    )

    op.create_table(
        "ontology_eng_relation_edges",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("relation_id", sa.String(length=32), nullable=False),
        sa.Column("from_type_id", sa.String(length=32), nullable=False),
        sa.Column("to_type_id", sa.String(length=32), nullable=False),
        sa.Column("from_ref", sa.String(length=128), nullable=False),
        sa.Column("to_ref", sa.String(length=128), nullable=False),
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
            ["relation_id"],
            ["ontology_eng_relations.id"],
            name=op.f(
                "fk_ontology_eng_relation_edges_relation_id_ontology_eng_relations"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["from_type_id"],
            ["ontology_eng_types.id"],
            name=op.f(
                "fk_ontology_eng_relation_edges_from_type_id_ontology_eng_types"
            ),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["to_type_id"],
            ["ontology_eng_types.id"],
            name=op.f(
                "fk_ontology_eng_relation_edges_to_type_id_ontology_eng_types"
            ),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ontology_eng_relation_edges")),
        sa.UniqueConstraint(
            "org_id",
            "relation_id",
            "from_ref",
            "to_ref",
            name="uq_ontology_eng_relation_edges",
        ),
    )
    op.create_index(
        "ix_ontology_eng_relation_edges_rel",
        "ontology_eng_relation_edges",
        ["org_id", "relation_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ontology_eng_relation_edges_rel",
        table_name="ontology_eng_relation_edges",
    )
    op.drop_table("ontology_eng_relation_edges")
    op.drop_index(
        "ix_ontology_eng_relations_reverse", table_name="ontology_eng_relations"
    )
    op.drop_constraint(
        op.f("fk_ontology_eng_relations_to_type_id_ontology_eng_types"),
        "ontology_eng_relations",
        type_="foreignkey",
    )
    op.drop_constraint(
        op.f("fk_ontology_eng_relations_from_type_id_ontology_eng_types"),
        "ontology_eng_relations",
        type_="foreignkey",
    )
    op.drop_column("ontology_eng_relations", "reverse_name")
    op.drop_column("ontology_eng_relations", "reversible")
    op.drop_column("ontology_eng_relations", "to_type_id")
    op.drop_column("ontology_eng_relations", "from_type_id")
