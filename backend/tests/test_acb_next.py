"""A remap close-loop · C Studio try-run API · B Open/MCP plan-preview."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.models.base import new_id
from app.models.semantic import (
    SemanticItemStatus,
    SemanticMapping,
    SemanticModelStatus,
    SemanticModelVersion,
)
from app.models.structured import StructuredSource, StructuredSourceType
from app.schemas.semantic import (
    OpenExecutePlanIn,
    OpenPlanQueryIn,
    SchemaColumnSnapshot,
    SchemaDriftCheckIn,
    SchemaTableSnapshot,
    SemanticAcceptRemapBatchIn,
    SemanticAcceptRemapBatchItem,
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
from app.services.ontology_studio.schema_drift import SchemaDriftService
from app.services.ontology_studio.service import OntologyStudioService
from app.api.v1 import open_api as open_api_mod
from app.services.open_api import mcp as mcp_mod

ORG = "org-acb"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="acb",
        display_name="ACB",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="ACB")
    )


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def _seed_drift_pair(studio: OntologyStudioService, session: AsyncSession):
    src = StructuredSource(
        org_id=ORG,
        name=f"mes-{new_id()[:6]}",
        type=StructuredSourceType.MES.value,
        enabled=True,
        meta={},
    )
    session.add(src)
    await session.flush()
    ver = await studio.create_version(SemanticVersionCreate(name=f"acb-{new_id()[:6]}"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput", label="产出", object_type="event"
        ),
    )
    a1 = await studio.add_attribute(
        ent.id,
        SemanticAttributeCreate(
            name="actual_quantity", label="实际", attr_kind="number"
        ),
    )
    m1 = await studio.add_mapping(
        a1.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="production_output",
            column_name="actual_qty",
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[ent.id],
            attribute_ids=[a1.id],
            mapping_ids=[m1.id],
            status="approved",
        ),
    )
    published = await studio.publish(ver.id)
    await SchemaDriftService(session, org_id=ORG, actor_id="u1").check(
        SchemaDriftCheckIn(
            source_id=src.id,
            current_tables=[
                SchemaTableSnapshot(
                    name="production_output",
                    columns=[
                        SchemaColumnSnapshot(
                            name="actual_quantity", data_type="decimal(18,2)"
                        )
                    ],
                )
            ],
        )
    )
    return {"source": src, "version": published, "mapping": await session.get(SemanticMapping, m1.id)}


async def _seed_metric(studio: OntologyStudioService, session: AsyncSession):
    ver = await studio.create_version(SemanticVersionCreate(name=f"m-{new_id()[:6]}"))
    output = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput", label="产出", object_type="event"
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
    factory_erp = await studio.add_attribute(
        order.id,
        SemanticAttributeCreate(
            name="factory_external_id", label="工厂", attr_kind="string"
        ),
    )
    src = StructuredSource(
        org_id=ORG,
        name=f"mes-{new_id()[:6]}",
        type=StructuredSourceType.MES.value,
        enabled=True,
        meta={
            "connector": "mysql",
            "mysql": {
                "host": "127.0.0.1",
                "database": "mes",
                "user": "u",
                "password": "p",
                "table": "mes_output",
            },
        },
    )
    session.add(src)
    await session.flush()
    m_actual = await studio.add_mapping(
        actual.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="mes_output",
            column_name="actual_qty",
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    m_planned = await studio.add_mapping(
        planned.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="erp_mo_hdr",
            column_name="planned_qty",
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    m_fac = await studio.add_mapping(
        factory_attr.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="mes_output",
            column_name="factory_external_id",
            column_data_type="varchar(64)",
        ),
    )
    m_fac_erp = await studio.add_mapping(
        factory_erp.id,
        SemanticMappingCreate(
            source_id=src.id,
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
            attribute_ids=[actual.id, planned.id, factory_attr.id, factory_erp.id],
            mapping_ids=[m_actual.id, m_planned.id, m_fac.id, m_fac_erp.id],
            metric_ids=[metric.id],
            status="approved",
        ),
    )
    published = await studio.publish(ver.id)
    return {"version": published, "src": src, "metric": metric}


@pytest.mark.asyncio
async def test_ta_remap_approve_and_publish(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_drift_pair(studio, session)
    assert seeded["mapping"] is not None
    out = await studio.accept_remap_batch(
        SemanticAcceptRemapBatchIn(
            items=[
                SemanticAcceptRemapBatchItem(
                    mapping_id=seeded["mapping"].id,
                    column_name="actual_quantity",
                )
            ],
            approve_mappings=True,
            publish=True,
        )
    )
    assert out.published is True
    assert out.published_version_id == out.draft_version_id
    assert out.approved_mapping_ids
    draft_map = await session.get(SemanticMapping, out.applied[0].mapping_id)
    assert draft_map is not None
    assert draft_map.status == SemanticItemStatus.APPROVED.value
    assert draft_map.column_name == "actual_quantity"
    ver = await session.get(SemanticModelVersion, out.draft_version_id)
    assert ver is not None
    assert ver.status == SemanticModelStatus.PUBLISHED.value
    assert ver.is_active is True


@pytest.mark.asyncio
async def test_tc_admin_try_run_execute(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric(studio, session)

    def runner(*, dialect, sql, params, source):
        if "mes_output" in sql:
            return [{"metric_value": 80.0}]
        if "erp_mo_hdr" in sql:
            return [{"metric_value": 100.0}]
        return [{"metric_value": 0.0}]

    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    svc._federated_runner = runner
    out = await svc.execute(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="federated",
        )
    )
    assert out.execution_backend == "federated"
    assert out.value == pytest.approx(0.8)


def test_tb_open_mcp_plan_preview_registered() -> None:
    paths = {getattr(r, "path", None) for r in open_api_mod.router.routes}
    assert "/open/metrics/plan-preview" in paths
    assert "preview_plan_sql" in mcp_mod.TOOLS
    assert mcp_mod.TOOL_SCOPES["preview_plan_sql"].value == "entity"


@pytest.mark.asyncio
async def test_tb_preview_plan_sql_service(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric(studio, session)
    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    out = await svc.preview_sql(
        OpenPlanQueryIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="federated",
        )
    )
    assert out.eligible is True
    assert out.statements
