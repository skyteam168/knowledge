"""A Open REST plan/execute · B remap batch · C ontology query metrics · D SQL preview."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import metrics as metrics_mod
from app.core.cache import MemoryCache
from app.models.base import new_id
from app.models.semantic import SemanticMapping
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

ORG = "org-abcd"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="abcd",
        display_name="ABCD",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="ABCD")
    )


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def _seed_metric(studio: OntologyStudioService, session: AsyncSession):
    ver = await studio.create_version(SemanticVersionCreate(name=f"abcd-{new_id()[:6]}"))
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
    return {
        "version": published,
        "src": src,
        "metric": metric,
        "m_actual": await session.get(SemanticMapping, m_actual.id),
        "m_planned": await session.get(SemanticMapping, m_planned.id),
    }


def test_ta1_open_rest_routes_registered() -> None:
    paths = {getattr(r, "path", None) for r in open_api_mod.router.routes}
    assert "/open/metrics/plan-query" in paths
    assert "/open/metrics/execute-plan" in paths


@pytest.mark.asyncio
async def test_tb1_remap_batch_single_draft(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    # two attrs/mappings with similar rename candidates
    src = StructuredSource(
        org_id=ORG,
        name=f"mes-b-{new_id()[:6]}",
        type=StructuredSourceType.MES.value,
        enabled=True,
        meta={},
    )
    session.add(src)
    await session.flush()
    ver = await studio.create_version(SemanticVersionCreate(name=f"rb-{new_id()[:6]}"))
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
    a2 = await studio.add_attribute(
        ent.id,
        SemanticAttributeCreate(
            name="scrap_quantity", label="报废", attr_kind="number"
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
    m2 = await studio.add_mapping(
        a2.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="production_output",
            column_name="scrap_qty",
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[ent.id],
            attribute_ids=[a1.id, a2.id],
            mapping_ids=[m1.id, m2.id],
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
                        ),
                        SchemaColumnSnapshot(
                            name="scrap_quantity", data_type="decimal(18,2)"
                        ),
                    ],
                )
            ],
        )
    )
    out = await studio.accept_remap_batch(
        SemanticAcceptRemapBatchIn(
            items=[
                SemanticAcceptRemapBatchItem(
                    mapping_id=m1.id, column_name="actual_quantity"
                ),
                SemanticAcceptRemapBatchItem(
                    mapping_id=m2.id, column_name="scrap_quantity"
                ),
            ]
        )
    )
    assert out.draft_version_id != published.id
    assert len(out.applied) == 2
    assert {a.old_column for a in out.applied} == {"actual_qty", "scrap_qty"}
    assert {a.new_column for a in out.applied} == {
        "actual_quantity",
        "scrap_quantity",
    }
    assert len({a.draft_version_id for a in out.applied}) == 1


@pytest.mark.asyncio
async def test_tc1_ontology_query_metrics(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric(studio, session)
    before = metrics_mod.ONTOLOGY_QUERY.labels("federated", "ok")._value.get()  # type: ignore[attr-defined]

    def runner(*, dialect, sql, params, source):
        if "mes_output" in sql:
            return [{"metric_value": 100.0}]
        if "erp_mo_hdr" in sql:
            return [{"metric_value": 125.0}]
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
    after = metrics_mod.ONTOLOGY_QUERY.labels("federated", "ok")._value.get()  # type: ignore[attr-defined]
    assert after == before + 1


@pytest.mark.asyncio
async def test_td1_sql_preview(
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
    assert out.dialect == "mysql"
    assert out.statements
    assert all("SELECT" in s.sql for s in out.statements)
    assert any(s.kind == "aggregate" for s in out.statements)
