"""ontology eng type tree fields (QONT4)

Revision ID: 0047
Revises: 0046
Create Date: 2026-11-30 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0047"
down_revision: str | None = "0046"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ontology_eng_types",
        sa.Column("parent_id", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "ontology_eng_types",
        sa.Column("color", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "ontology_eng_types",
        sa.Column(
            "display_order",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_foreign_key(
        op.f("fk_ontology_eng_types_parent_id_ontology_eng_types"),
        "ontology_eng_types",
        "ontology_eng_types",
        ["parent_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_ontology_eng_types_parent",
        "ontology_eng_types",
        ["org_id", "version_id", "parent_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_ontology_eng_types_parent", table_name="ontology_eng_types")
    op.drop_constraint(
        op.f("fk_ontology_eng_types_parent_id_ontology_eng_types"),
        "ontology_eng_types",
        type_="foreignkey",
    )
    op.drop_column("ontology_eng_types", "display_order")
    op.drop_column("ontology_eng_types", "color")
    op.drop_column("ontology_eng_types", "parent_id")
