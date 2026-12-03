"""Seed a postgres StructuredSource + published Metric for Studio federated demo."""

from __future__ import annotations

import os
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.structured import StructuredSource, StructuredSourceType
from app.schemas.semantic import (
    SemanticAttributeCreate,
    SemanticBatchStatusIn,
    SemanticEntityCreate,
    SemanticMappingCreate,
    SemanticMetricCreate,
    SemanticMetricDependencyIn,
    SemanticMetricOperand,
    SemanticVersionCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_studio.service import OntologyStudioService
from app.core.cache import MemoryCache


def mes_demo_connector_meta(
    *,
    host: str | None = None,
    port: int | None = None,
    database: str | None = None,
    user: str | None = None,
    password: str | None = None,
    password_env: str = "MES_DEMO_PG_PASSWORD",
) -> dict[str, Any]:
    return {
        "connector": "postgres",
        "postgres": {
            "host": host or os.getenv("MES_DEMO_PG_HOST", "postgres"),
            "port": int(port or os.getenv("MES_DEMO_PG_PORT", "5432")),
            "database": database or os.getenv("MES_DEMO_PG_DATABASE", "mes_demo"),
            "user": user or os.getenv("MES_DEMO_PG_USER", "ekb"),
            "password_env": password_env,
            "password": password or os.getenv("MES_DEMO_PG_PASSWORD", "ekb"),
            "schema": "public",
            "table": "mes_output",
        },
    }


async def seed_mes_demo(
    session: AsyncSession,
    *,
    org_id: str,
    actor_id: str,
    actor_name: str = "mes-demo-seed",
    source_name: str = "mes-demo-postgres",
) -> dict[str, Any]:
    """Idempotent-ish: creates source + published production_achievement_rate if missing."""
    from sqlalchemy import select

    existing = await session.scalar(
        select(StructuredSource).where(
            StructuredSource.org_id == org_id,
            StructuredSource.name == source_name,
        )
    )
    if existing is None:
        existing = StructuredSource(
            org_id=org_id,
            name=source_name,
            type=StructuredSourceType.MES.value,
            enabled=True,
            meta=mes_demo_connector_meta(),
        )
        session.add(existing)
        await session.flush()
    else:
        existing.meta = mes_demo_connector_meta()
        existing.enabled = True
        await session.flush()

    user = CurrentUser(
        id=actor_id,
        org_id=org_id,
        username=actor_name,
        display_name=actor_name,
        principals=Principals(org_id, actor_id),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    ctx = RequestContext(
        user, AuditContext(org_id=org_id, actor_id=actor_id, actor_name=actor_name)
    )
    studio = OntologyStudioService(
        session, ctx, AuthzCache(MemoryCache(), ttl_seconds=60)
    )

    ver = await studio.create_version(
        SemanticVersionCreate(name="mes-demo-metric-v1", notes="SQL demo seed")
    )
    output = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput", label="生产产出", object_type="event"
        ),
    )
    order = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOrder", label="生产工单", object_type="object"
        ),
    )
    actual = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="actual_quantity", label="实际产量", attr_kind="number", unit="pcs"
        ),
    )
    planned = await studio.add_attribute(
        order.id,
        SemanticAttributeCreate(
            name="planned_quantity", label="计划产量", attr_kind="number", unit="pcs"
        ),
    )
    factory = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="factory_external_id", label="工厂", attr_kind="string"
        ),
    )
    factory_erp = await studio.add_attribute(
        order.id,
        SemanticAttributeCreate(
            name="factory_external_id_erp", label="工厂", attr_kind="string"
        ),
    )
    m_actual = await studio.add_mapping(
        actual.id,
        SemanticMappingCreate(
            source_id=existing.id,
            table_name="mes_output",
            column_name="actual_qty",
            # Align with Postgres information_schema probe label ("numeric").
            column_data_type="numeric",
            source_of_truth=True,
        ),
    )
    m_planned = await studio.add_mapping(
        planned.id,
        SemanticMappingCreate(
            source_id=existing.id,
            table_name="erp_mo_hdr",
            column_name="planned_qty",
            column_data_type="numeric",
            source_of_truth=True,
        ),
    )
    m_fac = await studio.add_mapping(
        factory.id,
        SemanticMappingCreate(
            source_id=existing.id,
            table_name="mes_output",
            column_name="factory_external_id",
            column_data_type="character varying(64)",
        ),
    )
    m_fac_erp = await studio.add_mapping(
        factory_erp.id,
        SemanticMappingCreate(
            source_id=existing.id,
            table_name="erp_mo_hdr",
            column_name="factory_external_id",
            column_data_type="character varying(64)",
        ),
    )
    metric = await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="production_achievement_rate",
            name="生产达成率",
            aggregation="ratio",
            formula="SUM(actual)/SUM(planned)",
            numerator=SemanticMetricOperand(
                attribute_id=actual.id, aggregation="sum"
            ),
            denominator=SemanticMetricOperand(
                attribute_id=planned.id, aggregation="sum"
            ),
            unit="%",
            precision=4,
            required_filters=["factory_external_id"],
            allowed_filters=["factory_external_id"],
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=actual.id, role="numerator"
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=planned.id, role="denominator"
                ),
            ],
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[output.id, order.id],
            attribute_ids=[actual.id, planned.id, factory.id, factory_erp.id],
            mapping_ids=[m_actual.id, m_planned.id, m_fac.id, m_fac_erp.id],
            metric_ids=[metric.id],
            status="approved",
        ),
    )
    published = await studio.publish(ver.id)
    return {
        "source_id": existing.id,
        "version_id": published.id,
        "metric_code": metric.code,
        "connector": "postgres",
        "database": "mes_demo",
    }
