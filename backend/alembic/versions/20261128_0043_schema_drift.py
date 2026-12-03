"""schema snapshots + mapping column_data_type / drift_reason

Revision ID: 0043
Revises: 0042
Create Date: 2026-11-28 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0043"
down_revision: str | None = "0042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.add_column(
        "semantic_mappings",
        sa.Column("column_data_type", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "semantic_mappings",
        sa.Column("drift_reason", sa.String(length=512), nullable=True),
    )
    op.create_table(
        "semantic_schema_snapshots",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.String(length=32), nullable=False),
        sa.Column("table_name", sa.String(length=128), nullable=False),
        sa.Column("columns", JsonType, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("snapshot_version", sa.Integer(), nullable=False, server_default="1"),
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
    )
    op.create_index(
        "ix_semantic_schema_snap_src",
        "semantic_schema_snapshots",
        ["org_id", "source_id", "table_name"],
    )
    op.create_index(
        "ix_semantic_schema_snap_ver",
        "semantic_schema_snapshots",
        ["org_id", "snapshot_version"],
    )


def downgrade() -> None:
    op.drop_index("ix_semantic_schema_snap_ver", table_name="semantic_schema_snapshots")
    op.drop_index("ix_semantic_schema_snap_src", table_name="semantic_schema_snapshots")
    op.drop_table("semantic_schema_snapshots")
    op.drop_column("semantic_mappings", "drift_reason")
    op.drop_column("semantic_mappings", "column_data_type")
