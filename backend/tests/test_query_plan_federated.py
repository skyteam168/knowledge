"""P0 Federated Query Plan: single-source SQL MVP."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.models.semantic import SemanticItemStatus, SemanticMapping
from app.models.structured import StructuredSource, StructuredSourceType
from app.schemas.semantic import (
    OpenExecutePlanIn,
    OpenPlanQueryIn,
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
from app.services.ontology_studio.query_plan import QueryPlanService
from app.services.ontology_studio.service import OntologyStudioService

ORG = "org-qplan-fed"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="fed-steward",
        display_name="Fed Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="Fed Steward")
    )


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def _seed_same_source(
    studio: OntologyStudioService,
    session: AsyncSession,
    *,
    dual_source: bool = False,
    with_connector: bool = True,
):
    ver = await studio.create_version(
        SemanticVersionCreate(name=f"fed-{new_id()[:6]}")
    )
    output = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput",
            label="产出",
            object_type="event",
        ),
    )
    order = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOrder",
            label="订单",
            object_type="production_order",
        ),
    )
    actual = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="actual_quantity", label="实际", attr_kind="number", unit="pcs"
        ),
    )
    planned = await studio.add_attribute(
        order.id,
        SemanticAttributeCreate(
            name="planned_quantity", label="计划", attr_kind="number", unit="pcs"
        ),
    )
    factory_attr = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="factory_external_id", label="工厂", attr_kind="string"
        ),
    )

    meta = (
        {
            "connector": "mysql",
            "mysql": {
                "host": "127.0.0.1",
                "database": "mes",
                "user": "u",
                "password": "p",
                "table": "mes_output",
            },
        }
        if with_connector
        else {}
    )
    src_a = StructuredSource(
        org_id=ORG,
        name=f"mes-a-{new_id()[:6]}",
        type=StructuredSourceType.MES.value,
        enabled=True,
        meta=meta,
    )
    session.add(src_a)
    await session.flush()
    src_b = src_a
    if dual_source:
        src_b = StructuredSource(
            org_id=ORG,
            name=f"mes-b-{new_id()[:6]}",
            type=StructuredSourceType.MES.value,
            enabled=True,
            meta=meta,
        )
        session.add(src_b)
        await session.flush()

    m_actual = await studio.add_mapping(
        actual.id,
        SemanticMappingCreate(
            source_id=src_a.id,
            table_name="mes_output",
            column_name="actual_qty",
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    m_planned = await studio.add_mapping(
        planned.id,
        SemanticMappingCreate(
            source_id=src_b.id,
            table_name="erp_mo_hdr",
            column_name="planned_qty",
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    m_factory = await studio.add_mapping(
        factory_attr.id,
        SemanticMappingCreate(
            source_id=src_a.id,
            table_name="mes_output",
            column_name="factory_external_id",
            column_data_type="varchar(64)",
        ),
    )
    # also map factory onto erp table for filter pushdown
    factory_on_erp = await studio.add_attribute(
        order.id,
        SemanticAttributeCreate(
            name="factory_external_id_erp", label="工厂", attr_kind="string"
        ),
    )
    m_factory_erp = await studio.add_mapping(
        factory_on_erp.id,
        SemanticMappingCreate(
            source_id=src_b.id,
            table_name="erp_mo_hdr",
            column_name="factory_external_id",
            column_data_type="varchar(64)",
        ),
    )

    metric = await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="production_achievement_rate",
            name="达成率",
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
            attribute_ids=[
                actual.id,
                planned.id,
                factory_attr.id,
                factory_on_erp.id,
            ],
            mapping_ids=[
                m_actual.id,
                m_planned.id,
                m_factory.id,
                m_factory_erp.id,
            ],
            metric_ids=[metric.id],
            status="approved",
        ),
    )
    published = await studio.publish(ver.id)
    return {
        "version": published,
        "src_a": src_a,
        "src_b": src_b,
        "metric": metric,
        "m_actual": await session.get(SemanticMapping, m_actual.id),
        "m_planned": await session.get(SemanticMapping, m_planned.id),
    }


def _mock_runner(*, dialect, sql, params, source):
    assert dialect == "mysql"
    if "mes_output" in sql:
        return [{"metric_value": 100.0}]
    if "erp_mo_hdr" in sql:
        return [{"metric_value": 125.0}]
    return [{"metric_value": 0.0}]


@pytest.mark.asyncio
async def test_tf1_federated_ratio(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_same_source(studio, session)
    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    svc._federated_runner = _mock_runner
    out = await svc.execute(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="federated",
        )
    )
    assert out.execution_backend == "federated"
    assert out.value == pytest.approx(0.8)
    assert out.plan.preferred_backend == "federated"


@pytest.mark.asyncio
async def test_tf2_multi_source_federated_app_merge(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    """Dual SQL sources: per-source AGG + app-layer ratio (no cross-DB JOIN)."""
    await _seed_same_source(studio, session, dual_source=True)
    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    svc._federated_runner = _mock_runner
    out = await svc.execute(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="federated",
        )
    )
    assert out.execution_backend == "federated"
    assert out.value == pytest.approx(0.8)
    codes = {str(w.get("code")) for w in (out.plan.warnings or [])}
    assert "federated_multi_source" in codes


@pytest.mark.asyncio
async def test_tf2b_multi_source_rejects_non_sql(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_same_source(studio, session, dual_source=True)
    seeded["src_b"].meta = {}  # drop connector → not_sql_connector
    await session.flush()
    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    svc._federated_runner = _mock_runner
    with pytest.raises(ValidationAppError) as ei:
        await svc.execute(
            OpenExecutePlanIn(
                code="production_achievement_rate",
                filters={"factory_external_id": "FAC-01"},
                execution_mode="federated",
            )
        )
    detail = ei.value.detail if isinstance(ei.value.detail, dict) else {}
    assert detail.get("code") == "federated_unavailable"
    assert detail.get("reason") == "not_sql_connector"


@pytest.mark.asyncio
async def test_tf3_invalid_still_blocks(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_same_source(studio, session)
    assert seeded["m_actual"] is not None
    seeded["m_actual"].status = SemanticItemStatus.INVALID.value
    seeded["m_actual"].drift_reason = "column missing"
    await session.flush()
    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    svc._federated_runner = _mock_runner
    with pytest.raises(ValidationAppError) as ei:
        await svc.execute(
            OpenExecutePlanIn(
                code="production_achievement_rate",
                filters={"factory_external_id": "FAC-01"},
                execution_mode="federated",
            )
        )
    assert "mapping_invalid" in str(ei.value).lower() or (
        isinstance(ei.value.detail, dict)
        and ei.value.detail.get("code") == "mapping_invalid"
    )


@pytest.mark.asyncio
async def test_tf4_auto_no_connector_uses_mirror(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_same_source(studio, session, with_connector=False)
    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    plan = await svc.plan(
        OpenPlanQueryIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="auto",
        )
    )
    assert plan.preferred_backend == "mirror"
    out = await svc.execute(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="auto",
        )
    )
    assert out.execution_backend == "mirror"
