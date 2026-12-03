"""semantic_metrics + semantic_metric_dependencies (P0 Metric Semantic Layer)

Revision ID: 0042
Revises: 0041
Create Date: 2026-11-28 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0042"
down_revision: str | None = "0041"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JsonType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "semantic_metrics",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.String(length=1024), nullable=True),
        sa.Column("aliases", JsonType, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="zh"),
        sa.Column("owners", JsonType, nullable=False, server_default=sa.text("'[]'")),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.Column("aggregation", sa.String(length=32), nullable=False),
        sa.Column("formula", sa.String(length=512), nullable=False),
        sa.Column("numerator", JsonType, nullable=True),
        sa.Column("denominator", JsonType, nullable=True),
        sa.Column("expression", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(length=32), nullable=True),
        sa.Column("precision", sa.Integer(), nullable=True),
        sa.Column("time_dimension_attribute_id", sa.String(length=32), nullable=True),
        sa.Column(
            "default_time_grain", sa.String(length=16), nullable=False, server_default="day"
        ),
        sa.Column(
            "supported_time_grains",
            JsonType,
            nullable=False,
            server_default=sa.text("'[\"day\"]'"),
        ),
        sa.Column(
            "default_filters", JsonType, nullable=False, server_default=sa.text("'[]'")
        ),
        sa.Column(
            "required_filters", JsonType, nullable=False, server_default=sa.text("'[]'")
        ),
        sa.Column(
            "allowed_filters", JsonType, nullable=False, server_default=sa.text("'[]'")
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
            ["version_id"], ["semantic_model_versions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "org_id", "version_id", "code", name="uq_semantic_metrics_version_code"
        ),
    )
    op.create_index(
        "ix_semantic_metrics_version", "semantic_metrics", ["org_id", "version_id"]
    )
    op.create_index(
        "ix_semantic_metrics_status",
        "semantic_metrics",
        ["org_id", "version_id", "status"],
    )

    op.create_table(
        "semantic_metric_dependencies",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("org_id", sa.String(length=32), nullable=False),
        sa.Column("version_id", sa.String(length=32), nullable=False),
        sa.Column("metric_id", sa.String(length=32), nullable=False),
        sa.Column("dep_kind", sa.String(length=32), nullable=False),
        sa.Column("ref_id", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("alias", sa.String(length=64), nullable=True),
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
            ["metric_id"], ["semantic_metrics.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["version_id"], ["semantic_model_versions.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_semantic_metric_deps_metric",
        "semantic_metric_dependencies",
        ["org_id", "metric_id"],
    )
    op.create_index(
        "ix_semantic_metric_deps_version",
        "semantic_metric_dependencies",
        ["org_id", "version_id"],
    )
    op.create_index(
        "ix_semantic_metric_deps_ref",
        "semantic_metric_dependencies",
        ["org_id", "dep_kind", "ref_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_semantic_metric_deps_ref", table_name="semantic_metric_dependencies")
    op.drop_index(
        "ix_semantic_metric_deps_version", table_name="semantic_metric_dependencies"
    )
    op.drop_index(
        "ix_semantic_metric_deps_metric", table_name="semantic_metric_dependencies"
    )
    op.drop_table("semantic_metric_dependencies")
    op.drop_index("ix_semantic_metrics_status", table_name="semantic_metrics")
    op.drop_index("ix_semantic_metrics_version", table_name="semantic_metrics")
    op.drop_table("semantic_metrics")
