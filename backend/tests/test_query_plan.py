"""P0 Query Plan A: plan/execute published metrics against PG mirror."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.base import new_id
from app.models.structured import (
    StructuredDomain,
    StructuredDomainKind,
    StructuredRecord,
    StructuredSource,
    StructuredSourceType,
)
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
from app.services.authz import (
    AclPermission,
    AclService,
    AuthzCache,
    PrincipalType,
    ResourceRef,
)
from app.services.authz.principals import Principals
from app.services.authz import CurrentUser
from app.services.context import AuditContext, RequestContext
from app.services.ontology_studio.service import OntologyStudioService
from app.services.open_api.auth import ApiCaller
from app.services.open_api.ontology_tools import OpenOntologyTools
from app.services.structured.access import RESOURCE_STRUCTURED
from tests.factories import make_group, make_user
from tests.test_acl_service import as_current

ORG = "org-qplan"


def _ctx(org_id: str = ORG, user_id: str | None = None) -> RequestContext:
    uid = user_id or new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="qplan-steward",
        display_name="QPlan Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="QPlan Steward")
    )


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


def _tools(session: AsyncSession, ctx: RequestContext) -> OpenOntologyTools:
    return OpenOntologyTools(
        session,
        ctx,
        AuthzCache(MemoryCache(), ttl_seconds=60),
        ApiCaller(
            client_id=new_id(),
            key_id=new_id(),
            org_id=ctx.user.org_id,
            name="qplan-agent",
            kb_ids=frozenset({new_id()}),
            scopes=frozenset({"entity"}),
            rate_limit_per_minute=60,
            daily_quota=0,
            user=ctx.user,
        ),
    )


async def _seed_metric_world(studio: OntologyStudioService, session: AsyncSession):
    ver = await studio.create_version(
        SemanticVersionCreate(name="qplan-mfg-v1", notes="query plan")
    )
    factory = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(local_name="Factory", label="工厂", object_type="factory"),
    )
    po = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOrder",
            label="生产订单",
            object_type="production_order",
        ),
    )
    output = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput",
            label="生产产出",
            object_type="event",
        ),
    )
    planned = await studio.add_attribute(
        po.id,
        SemanticAttributeCreate(
            name="planned_quantity", label="计划数量", attr_kind="number", unit="pcs"
        ),
    )
    actual = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="actual_quantity", label="实际产量", attr_kind="number", unit="pcs"
        ),
    )
    prod_date = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="production_date", label="生产日期", attr_kind="datetime"
        ),
    )
    m1 = await studio.add_mapping(
        planned.id,
        SemanticMappingCreate(
            table_name="erp_mo_hdr", column_name="planned_qty", source_of_truth=True
        ),
    )
    m2 = await studio.add_mapping(
        actual.id,
        SemanticMappingCreate(
            table_name="mes_output", column_name="actual_qty", source_of_truth=True
        ),
    )
    m3 = await studio.add_mapping(
        prod_date.id,
        SemanticMappingCreate(table_name="mes_output", column_name="prod_date"),
    )
    metric = await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="production_achievement_rate",
            name="生产达成率",
            aliases=["达成率"],
            aggregation="ratio",
            formula="SUM(actual_quantity) / SUM(planned_quantity)",
            numerator=SemanticMetricOperand(
                attribute_id=actual.id, aggregation="sum", alias="actual_quantity"
            ),
            denominator=SemanticMetricOperand(
                attribute_id=planned.id, aggregation="sum", alias="planned_quantity"
            ),
            unit="%",
            precision=4,
            time_dimension_attribute_id=prod_date.id,
            required_filters=["factory_external_id"],
            allowed_filters=["factory_external_id", "line_external_id"],
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=actual.id, role="numerator"
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=planned.id, role="denominator"
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=prod_date.id, role="time"
                ),
                SemanticMetricDependencyIn(
                    dep_kind="entity", ref_id=factory.id, role="group", alias="Factory"
                ),
            ],
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[factory.id, po.id, output.id],
            attribute_ids=[planned.id, actual.id, prod_date.id],
            mapping_ids=[m1.id, m2.id, m3.id],
            metric_ids=[metric.id],
            status="approved",
        ),
    )

    src = StructuredSource(
        org_id=ORG,
        name="mes-qplan",
        type=StructuredSourceType.MANUAL.value,
        enabled=True,
        meta={},
    )
    session.add(src)
    await session.flush()
    domain = StructuredDomain(
        org_id=ORG,
        code="mfg",
        name="制造",
        kind=StructuredDomainKind.GENERIC.value,
        enabled=True,
    )
    session.add(domain)
    await session.flush()

    # mirror facts: actual 80+20=100, planned 100+25=125 → 0.8
    session.add_all(
        [
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="event",
                external_id="OUT-1",
                title="output-1",
                status="active",
                attrs={
                    "actual_quantity": 80,
                    "factory_external_id": "FAC-VN-01",
                    "production_date": "2026-11-27T00:00:00+00:00",
                },
            ),
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="event",
                external_id="OUT-2",
                title="output-2",
                status="active",
                attrs={
                    "actual_quantity": 20,
                    "factory_external_id": "FAC-VN-01",
                    "production_date": "2026-11-27T00:00:00+00:00",
                },
            ),
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="production_order",
                external_id="PO-1",
                title="po-1",
                status="active",
                attrs={
                    "planned_quantity": 100,
                    "factory_external_id": "FAC-VN-01",
                },
            ),
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="production_order",
                external_id="PO-2",
                title="po-2",
                status="active",
                attrs={
                    "planned_quantity": 25,
                    "factory_external_id": "FAC-VN-01",
                },
            ),
            # other factory — filtered out
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="event",
                external_id="OUT-X",
                title="output-x",
                status="active",
                attrs={
                    "actual_quantity": 999,
                    "factory_external_id": "FAC-NB-01",
                },
            ),
            StructuredRecord(
                org_id=ORG,
                domain_id=domain.id,
                source_id=src.id,
                object_type="production_order",
                external_id="PO-X",
                title="po-x",
                status="active",
                attrs={
                    "planned_quantity": 999,
                    "factory_external_id": "FAC-NB-01",
                },
            ),
        ]
    )
    await session.flush()
    published = await studio.publish(ver.id)
    return {
        "version": published,
        "metric": metric,
        "source": src,
        "domain": domain,
    }


@pytest.mark.asyncio
async def test_tq1_plan_achievement_rate(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric_world(studio, session)
    tools = _tools(session, _ctx())
    plan = await tools.plan_query(
        OpenPlanQueryIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-VN-01"},
        )
    )
    assert plan.metric_code == "production_achievement_rate"
    assert plan.aggregation == "ratio"
    roles = {o.role for o in plan.operands}
    assert roles == {"numerator", "denominator"}
    assert all(o.mapping_id for o in plan.operands)
    assert all(o.table_name for o in plan.operands)
    assert plan.lineage.formula.startswith("SUM(actual_quantity)")


@pytest.mark.asyncio
async def test_tq2_execute_ratio(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric_world(studio, session)
    tools = _tools(session, _ctx())
    out = await tools.execute_plan(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-VN-01"},
        )
    )
    assert out.value == pytest.approx(100 / 125, rel=1e-4)
    assert out.unit == "%"
    assert out.lineage.metric_code == "production_achievement_rate"
    assert out.scanned_rows >= 4


@pytest.mark.asyncio
async def test_tq3_missing_required_filter(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric_world(studio, session)
    tools = _tools(session, _ctx())
    with pytest.raises(ValidationAppError) as ei:
        await tools.plan_query(OpenPlanQueryIn(code="production_achievement_rate"))
    assert "required" in str(ei.value).lower() or "filter" in str(ei.value).lower()


@pytest.mark.asyncio
async def test_tq4_unpublished_hidden(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    # create but do not publish
    ver = await studio.create_version(SemanticVersionCreate(name="draft-only"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(local_name="X", label="X", object_type="factory"),
    )
    attr = await studio.add_attribute(
        ent.id, SemanticAttributeCreate(name="qty", label="qty", attr_kind="number")
    )
    mp = await studio.add_mapping(
        attr.id, SemanticMappingCreate(table_name="t", column_name="q")
    )
    metric = await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="hidden_rate",
            name="隐藏",
            aggregation="sum",
            formula="SUM(qty)",
            numerator=SemanticMetricOperand(attribute_id=attr.id, aggregation="sum"),
            required_filters=[],
            allowed_filters=[],
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=attr.id, role="numerator"
                )
            ],
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[ent.id],
            attribute_ids=[attr.id],
            mapping_ids=[mp.id],
            metric_ids=[metric.id],
            status="approved",
        ),
    )
    tools = _tools(session, _ctx())
    with pytest.raises(NotFoundError):
        await tools.plan_query(OpenPlanQueryIn(code="hidden_rate"))


@pytest.mark.asyncio
async def test_tq5_acl_excludes_rows(
    session: AsyncSession, authz_cache: AuthzCache
) -> None:
    from app.models import Organization
    from sqlalchemy import select

    org = Organization(id=ORG, code="qplan", name="qplan")
    session.add(org)
    await session.flush()
    studio = OntologyStudioService(
        session, _ctx(ORG), AuthzCache(MemoryCache(), ttl_seconds=60)
    )
    await _seed_metric_world(studio, session)
    alice = await make_user(session, org)
    bob = await make_user(session, org)
    group = await make_group(session, org, alice)

    po2 = await session.scalar(
        select(StructuredRecord).where(
            StructuredRecord.org_id == ORG,
            StructuredRecord.external_id == "PO-2",
        )
    )
    assert po2 is not None
    acl = AclService(session)
    await acl.grant(
        org.id,
        ResourceRef(RESOURCE_STRUCTURED, po2.id),
        PrincipalType.GROUP,
        group.id,
        AclPermission.READ,
    )

    bob_u = await as_current(session, authz_cache, bob)
    ctx = RequestContext(
        bob_u,
        AuditContext(org_id=org.id, actor_id=bob.id, actor_name=bob.username),
    )
    tools = _tools(session, ctx)
    out = await tools.execute_plan(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-VN-01"},
        )
    )
    # bob cannot see PO-2 → planned = 100 only; actual still 100 → 1.0
    assert out.value == pytest.approx(1.0, rel=1e-4)


@pytest.mark.asyncio
async def test_tq6_truncated(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric_world(studio, session)
    tools = _tools(session, _ctx())
    out = await tools.execute_plan(
        OpenExecutePlanIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-VN-01"},
            max_rows=1,
        )
    )
    assert out.truncated is True


@pytest.mark.asyncio
async def test_tq7_list_mappings_published_only(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_metric_world(studio, session)
    tools = _tools(session, _ctx())
    listed = await tools.list_mappings(metric_code="production_achievement_rate")
    assert len(listed.items) >= 2
    names = {i.attribute_name for i in listed.items}
    assert "actual_quantity" in names
    assert "planned_quantity" in names


def test_tq8_mcp_tools_registered() -> None:
    from app.services.open_api.mcp import TOOLS, TOOL_SCOPES

    for name in ("plan_query", "execute_plan", "list_mappings"):
        assert name in TOOLS
        assert TOOL_SCOPES[name].value == "entity"
