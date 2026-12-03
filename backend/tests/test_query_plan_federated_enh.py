"""P0 Federated Enhancements: ACL IN injection + same-DB JOIN."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.models.semantic import SemanticMapping
from app.models.structured import (
    StructuredDomain,
    StructuredDomainKind,
    StructuredRecord,
    StructuredSource,
    StructuredSourceType,
)
from app.schemas.semantic import (
    OpenExecutePlanIn,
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
from app.services.ontology_studio import query_federated as fed
from app.services.ontology_studio.query_plan import QueryPlanService
from app.services.ontology_studio.service import OntologyStudioService

ORG = "org-qplan-fed-enh"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="fed-enh",
        display_name="Fed Enh",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="Fed Enh")
    )


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


def test_tfe_unit_require_filters_resolved() -> None:
    with pytest.raises(ValidationAppError) as ei:
        fed.require_filters_resolved(
            filters={"factory_external_id": "FAC-01"},
            filter_columns={},
            table="mes_output",
        )
    assert ei.value.detail["code"] == "federated_filter_unresolved"

    with pytest.raises(ValidationAppError) as ei2:
        fed._filter_columns_for_table(
            table="mes_output",
            filters={"factory_external_id": "FAC-01"},
            column_index={"mes_output": {"actual_qty": "actual_qty"}},
            table_columns={"mes_output": {"actual_qty"}},
            acl_scope_values=None,
        )
    assert ei2.value.detail["code"] == "federated_filter_unresolved"


def test_tfe_unit_acl_in_clause() -> None:
    sql, params = fed.build_aggregate_query(
        dialect="mysql",
        table="mes_output",
        column="actual_qty",
        aggregation="sum",
        filters={"factory_external_id": "FAC-01"},
        filter_columns={"factory_external_id": "factory_external_id"},
        group_columns=[],
        time_column=None,
        time_from=None,
        time_to=None,
        max_rows=100,
        acl_scope_values={"factory_external_id": ["FAC-01", "FAC-02"]},
    )
    assert "IN (%s, %s)" in sql
    assert params == ["FAC-01", "FAC-01", "FAC-02"]


def test_tfe_unit_join_sql() -> None:
    sql, params = fed.build_join_ratio_query(
        dialect="mysql",
        left_table="mes_output",
        left_column="actual_qty",
        left_agg="sum",
        right_table="erp_mo_hdr",
        right_column="planned_qty",
        right_agg="sum",
        join_column="work_order_id",
        filters={"factory_external_id": "FAC-01"},
        left_filter_columns={"factory_external_id": "factory_external_id"},
        right_filter_columns={"factory_external_id": "factory_external_id"},
        group_columns=[],
        max_rows=100,
    )
    assert "INNER JOIN" in sql
    assert "`work_order_id`" in sql
    assert "AS numerator" in sql
    assert "AS denominator" in sql
    assert params == ["FAC-01", "FAC-01"]


def test_tfe_unit_pick_join_prefers_wo() -> None:
    assert (
        fed.pick_join_column(
            {"actual_qty", "work_order_id", "factory_external_id"},
            {"planned_qty", "work_order_id", "factory_external_id"},
        )
        == "work_order_id"
    )
    assert (
        fed.pick_join_column(
            {"actual_qty", "factory_external_id"},
            {"planned_qty", "factory_external_id"},
        )
        is None
    )


async def _seed_metric(
    studio: OntologyStudioService,
    session: AsyncSession,
    *,
    with_join_key: bool = False,
):
    ver = await studio.create_version(
        SemanticVersionCreate(name=f"fed-enh-{new_id()[:6]}")
    )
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

    mapping_ids: list[str] = []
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
    mapping_ids.append(m_actual.id)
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
    mapping_ids.append(m_planned.id)
    m_fac = await studio.add_mapping(
        factory_attr.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="mes_output",
            column_name="factory_external_id",
            column_data_type="varchar(64)",
        ),
    )
    mapping_ids.append(m_fac.id)
    m_fac_erp = await studio.add_mapping(
        factory_erp.id,
        SemanticMappingCreate(
            source_id=src.id,
            table_name="erp_mo_hdr",
            column_name="factory_external_id",
            column_data_type="varchar(64)",
        ),
    )
    mapping_ids.append(m_fac_erp.id)

    attr_ids = [actual.id, planned.id, factory_attr.id, factory_erp.id]
    if with_join_key:
        wo_out = await studio.add_attribute(
            output.id,
            SemanticAttributeCreate(
                name="work_order_id", label="工单", attr_kind="string"
            ),
        )
        wo_ord = await studio.add_attribute(
            order.id,
            SemanticAttributeCreate(
                name="work_order_id", label="工单", attr_kind="string"
            ),
        )
        attr_ids.extend([wo_out.id, wo_ord.id])
        m_wo_o = await studio.add_mapping(
            wo_out.id,
            SemanticMappingCreate(
                source_id=src.id,
                table_name="mes_output",
                column_name="work_order_id",
                column_data_type="varchar(64)",
            ),
        )
        m_wo_p = await studio.add_mapping(
            wo_ord.id,
            SemanticMappingCreate(
                source_id=src.id,
                table_name="erp_mo_hdr",
                column_name="work_order_id",
                column_data_type="varchar(64)",
            ),
        )
        mapping_ids.extend([m_wo_o.id, m_wo_p.id])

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
            attribute_ids=attr_ids,
            mapping_ids=mapping_ids,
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
    }


async def _seed_mirror_factories(
    session: AsyncSession,
    src: StructuredSource,
    factories: list[str],
) -> None:
    domain = StructuredDomain(
        org_id=ORG,
        code=f"mfg-{new_id()[:6]}",
        name="制造",
        kind=StructuredDomainKind.GENERIC.value,
        enabled=True,
    )
    session.add(domain)
    await session.flush()
    rows: list[StructuredRecord] = []
    for i, fac in enumerate(factories):
        rows.append(
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="event",
                external_id=f"OUT-{i}",
                title=f"out-{i}",
                status="active",
                attrs={
                    "actual_quantity": 10,
                    "factory_external_id": fac,
                },
            )
        )
        rows.append(
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="production_order",
                external_id=f"PO-{i}",
                title=f"po-{i}",
                status="active",
                attrs={
                    "planned_quantity": 10,
                    "factory_external_id": fac,
                },
            )
        )
    session.add_all(rows)
    await session.flush()


@pytest.mark.asyncio
async def test_tfe1_acl_in_injected(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_metric(studio, session)
    await _seed_mirror_factories(
        session, seeded["src"], ["FAC-01", "FAC-02"]
    )
    captured: list[tuple[str, list]] = []

    def runner(*, dialect, sql, params, source):
        captured.append((sql, list(params)))
        if "mes_output" in sql and "INNER JOIN" not in sql:
            return [{"metric_value": 100.0}]
        if "erp_mo_hdr" in sql and "INNER JOIN" not in sql:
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
    assert out.value == pytest.approx(0.8)
    assert any(
        w.get("code") == "federated_acl_injected" for w in (out.plan.warnings or [])
    )
    assert captured
    assert any("IN (%s)" in sql for sql, _ in captured)
    assert any("FAC-01" in params for _, params in captured)


@pytest.mark.asyncio
async def test_tfe2_acl_overflow_falls_back_mirror(
    session: AsyncSession, studio: OntologyStudioService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(fed, "ACL_IN_LIMIT", 2)
    import app.services.ontology_studio.query_plan as qp

    monkeypatch.setattr(qp, "ACL_IN_LIMIT", 2)

    seeded = await _seed_metric(studio, session)
    await _seed_mirror_factories(
        session, seeded["src"], ["FAC-A", "FAC-B", "FAC-C"]
    )
    called_source = {"n": 0}

    def runner(*, dialect, sql, params, source):
        called_source["n"] += 1
        return [{"metric_value": 1.0}]

    svc = QueryPlanService(session, org_id=ORG, user=studio.ctx.user)
    svc._federated_runner = runner
    out = await svc.execute(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-A"},
            execution_mode="federated",
        )
    )
    assert out.execution_backend == "mirror"
    assert called_source["n"] == 0
    assert any(
        w.get("code") == "federated_acl_fallback" for w in (out.plan.warnings or [])
    )
    assert any(
        "scope_key_overflow" in str(w.get("reason") or "")
        for w in (out.plan.warnings or [])
    )


@pytest.mark.asyncio
async def test_tfe3_join_ratio(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric(studio, session, with_join_key=True)
    captured: list[str] = []

    def runner(*, dialect, sql, params, source):
        captured.append(sql)
        assert "INNER JOIN" in sql
        assert "work_order_id" in sql
        return [{"numerator": 80.0, "denominator": 100.0}]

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
    assert captured
    assert any(
        w.get("code") == "federated_join" for w in (out.plan.warnings or [])
    )
