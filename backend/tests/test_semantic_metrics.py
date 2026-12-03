"""P0 Metric Semantic Layer: definition, publish gates, MCP published-only."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.base import new_id
from app.schemas.semantic import (
    SemanticAttributeCreate,
    SemanticEntityCreate,
    SemanticMappingCreate,
    SemanticMetricCreate,
    SemanticMetricDependencyIn,
    SemanticMetricOperand,
    SemanticMetricUpdate,
    SemanticVersionCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_studio.service import OntologyStudioService
from app.services.open_api.auth import ApiCaller
from app.services.open_api.ontology_tools import OpenOntologyTools


ORG = "org-metric"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="metric-steward",
        display_name="Metric Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="Metric Steward")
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
            name="metric-agent",
            kb_ids=frozenset({new_id()}),
            scopes=frozenset({"entity"}),
            rate_limit_per_minute=60,
            daily_quota=0,
            user=ctx.user,
        ),
    )


async def _seed_achievement_graph(
    studio: OntologyStudioService,
    *,
    with_mappings: bool = True,
    include_workshop: bool = True,
):
    """Manufacturing example: ProductionAchievementRate deps."""
    ver = await studio.create_version(
        SemanticVersionCreate(name="mfg-metric-v1", notes="achievement rate")
    )
    factory = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="Factory", label="工厂", object_type="factory"
        ),
    )
    workshop = None
    if include_workshop:
        workshop = await studio.add_entity(
            ver.id,
            SemanticEntityCreate(
                local_name="Workshop", label="车间", object_type="area"
            ),
        )
    line = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionLine", label="生产线", object_type="line"
        ),
    )
    product = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="Product", label="产品", object_type="material"
        ),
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
            name="planned_quantity",
            label="计划数量",
            attr_kind="number",
            unit="pcs",
        ),
    )
    actual = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="actual_quantity",
            label="实际产量",
            attr_kind="number",
            unit="pcs",
        ),
    )
    prod_date = await studio.add_attribute(
        output.id,
        SemanticAttributeCreate(
            name="production_date",
            label="生产日期",
            attr_kind="datetime",
        ),
    )

    mappings = []
    if with_mappings:
        m1 = await studio.add_mapping(
            planned.id,
            SemanticMappingCreate(
                table_name="erp_mo_hdr",
                column_name="planned_qty",
                source_of_truth=True,
            ),
        )
        m2 = await studio.add_mapping(
            actual.id,
            SemanticMappingCreate(
                table_name="mes_output",
                column_name="actual_qty",
                source_of_truth=True,
            ),
        )
        m3 = await studio.add_mapping(
            prod_date.id,
            SemanticMappingCreate(
                table_name="mes_output",
                column_name="prod_date",
            ),
        )
        mappings = [m1, m2, m3]

    groupable = [
        SemanticMetricDependencyIn(
            dep_kind="entity", ref_id=factory.id, role="group", alias="Factory"
        ),
        SemanticMetricDependencyIn(
            dep_kind="entity", ref_id=line.id, role="group", alias="ProductionLine"
        ),
        SemanticMetricDependencyIn(
            dep_kind="entity", ref_id=product.id, role="group", alias="Product"
        ),
    ]
    if workshop is not None:
        groupable.insert(
            1,
            SemanticMetricDependencyIn(
                dep_kind="entity",
                ref_id=workshop.id,
                role="group",
                alias="Workshop",
            ),
        )

    metric = await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="production_achievement_rate",
            name="生产达成率",
            description="实际产量 / 计划数量",
            aliases=["达成率", "ProductionAchievementRate"],
            language="zh",
            owners=["ops-planning"],
            aggregation="ratio",
            formula="SUM(actual_quantity) / SUM(planned_quantity)",
            numerator=SemanticMetricOperand(
                attribute_id=actual.id, aggregation="sum", alias="actual_quantity"
            ),
            denominator=SemanticMetricOperand(
                attribute_id=planned.id, aggregation="sum", alias="planned_quantity"
            ),
            unit="%",
            precision=2,
            time_dimension_attribute_id=prod_date.id,
            default_time_grain="day",
            supported_time_grains=["day", "week", "month", "quarter", "year"],
            default_filters=[],
            required_filters=["factory_external_id"],
            allowed_filters=["factory_external_id", "line_external_id", "product_sku"],
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=actual.id,
                    role="numerator",
                    alias="actual_quantity",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=planned.id,
                    role="denominator",
                    alias="planned_quantity",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=prod_date.id,
                    role="time",
                    alias="production_date",
                ),
                *groupable,
            ],
        ),
    )
    return {
        "version": ver,
        "metric": metric,
        "entities": {
            "factory": factory,
            "workshop": workshop,
            "line": line,
            "product": product,
            "po": po,
            "output": output,
        },
        "attrs": {"planned": planned, "actual": actual, "prod_date": prod_date},
        "mappings": mappings,
    }


async def _approve_graph(studio: OntologyStudioService, seeded: dict) -> None:
    ver_id = seeded["version"].id
    entity_ids = [e.id for e in seeded["entities"].values() if e is not None]
    attr_ids = [a.id for a in seeded["attrs"].values()]
    mapping_ids = [m.id for m in seeded["mappings"]]
    from app.schemas.semantic import SemanticBatchStatusIn

    await studio.batch_set_status(
        ver_id,
        SemanticBatchStatusIn(
            entity_ids=entity_ids,
            attribute_ids=attr_ids,
            mapping_ids=mapping_ids,
            metric_ids=[seeded["metric"].id],
            status="approved",
        ),
    )


@pytest.mark.asyncio
async def test_1_create_production_achievement_rate(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio)
    m = seeded["metric"]
    assert m.code == "production_achievement_rate"
    assert m.name == "生产达成率"
    assert m.formula == "SUM(actual_quantity) / SUM(planned_quantity)"
    assert m.aggregation == "ratio"
    assert m.numerator is not None and m.numerator.aggregation == "sum"
    assert m.denominator is not None and m.denominator.aggregation == "sum"
    assert m.unit == "%"
    roles = {d.role for d in m.dependencies}
    assert {"numerator", "denominator", "time", "group"} <= roles
    assert any(d.alias == "Factory" for d in m.dependencies if d.role == "group")


@pytest.mark.asyncio
async def test_2_metric_groupable_dimensions(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio)
    await _approve_graph(studio, seeded)
    await studio.publish(seeded["version"].id)

    tools = _tools(session, _ctx())
    described = await tools.describe_metric(code="production_achievement_rate")
    aliases = [g.get("alias") or g.get("local_name") for g in described.groupable_by]
    assert "Factory" in aliases
    assert "Workshop" in aliases
    assert "ProductionLine" in aliases
    assert described.formula == "SUM(actual_quantity) / SUM(planned_quantity)"


@pytest.mark.asyncio
async def test_3_unpublished_metric_hidden_from_mcp(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio)
    await _approve_graph(studio, seeded)
    # not published
    tools = _tools(session, _ctx())
    listed = await tools.list_metrics()
    assert listed.items == []
    searched = await tools.search_metrics(query="生产达成率")
    assert searched.items == []
    with pytest.raises(NotFoundError):
        await tools.describe_metric(code="production_achievement_rate")


@pytest.mark.asyncio
async def test_4_published_metric_visible_on_mcp(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio)
    await _approve_graph(studio, seeded)
    published = await studio.publish(seeded["version"].id)

    tools = _tools(session, _ctx())
    listed = await tools.list_metrics()
    assert any(i.code == "production_achievement_rate" for i in listed.items)

    found = await tools.search_metrics(query="达成率")
    assert any(i.code == "production_achievement_rate" for i in found.items)

    detail = await tools.describe_metric(code="production_achievement_rate")
    assert detail.version_id == published.id
    assert detail.status == "published"
    assert detail.formula.startswith("SUM(actual_quantity)")
    assert len(detail.dependencies) >= 3
    assert any(d.dep_kind == "attribute" for d in detail.dependencies)
    # mappings / sources surfaced via attribute deps
    assert any(
        (d.mappings or []) for d in detail.dependencies if d.dep_kind == "attribute"
    )


@pytest.mark.asyncio
async def test_5_publish_fails_when_metric_refs_missing_attribute(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    ver = await studio.create_version(SemanticVersionCreate(name="bad-attr"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(local_name="X", label="X", object_type="factory"),
    )
    await studio.set_entity_status(ent.id, "approved")
    await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="broken_rate",
            name="坏指标",
            aggregation="ratio",
            formula="SUM(a)/SUM(b)",
            numerator=SemanticMetricOperand(
                attribute_id="ffffffffffffffffffffffffffffffff",
                aggregation="sum",
            ),
            denominator=SemanticMetricOperand(
                attribute_id="eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
                aggregation="sum",
            ),
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id="ffffffffffffffffffffffffffffffff",
                    role="numerator",
                ),
            ],
        ),
    )
    # approve metric so publish attempts validation
    detail = await studio.get_version(ver.id)
    metric_id = detail.metrics[0].id
    await studio.set_metric_status(metric_id, "approved")
    with pytest.raises(ValidationAppError) as ei:
        await studio.publish(ver.id)
    assert "attribute" in str(ei.value).lower() or "metric" in str(ei.value).lower()


@pytest.mark.asyncio
async def test_6_publish_fails_when_mapping_missing(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio, with_mappings=False)
    await _approve_graph(studio, seeded)
    with pytest.raises(ValidationAppError) as ei:
        await studio.publish(seeded["version"].id)
    msg = str(ei.value).lower()
    assert "mapping" in msg or "invalid" in msg


@pytest.mark.asyncio
async def test_7_rollback_restores_previous_metric_for_agent(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded_v1 = await _seed_achievement_graph(studio)
    await _approve_graph(studio, seeded_v1)
    v1 = await studio.publish(seeded_v1["version"].id)

    # v2: rename metric display name
    seeded_v2 = await _seed_achievement_graph(studio)
    await studio.update_metric(
        seeded_v2["metric"].id,
        SemanticMetricUpdate(name="生产达成率-V2"),
    )
    await _approve_graph(studio, seeded_v2)
    v2 = await studio.publish(seeded_v2["version"].id)

    tools = _tools(session, _ctx())
    cur = await tools.describe_metric(code="production_achievement_rate")
    assert cur.name == "生产达成率-V2"
    assert cur.version_id == v2.id

    await studio.rollback_publish(v1.id)
    rolled = await tools.describe_metric(code="production_achievement_rate")
    assert rolled.name == "生产达成率"
    assert rolled.version_id == v1.id


def test_mcp_metric_tools_registered() -> None:
    from app.services.open_api.mcp import TOOLS, TOOL_SCOPES

    for name in ("list_metrics", "describe_metric", "search_metrics"):
        assert name in TOOLS
        assert TOOL_SCOPES[name].value == "entity"


@pytest.mark.asyncio
async def test_9_cross_org_isolation(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio)
    await _approve_graph(studio, seeded)
    await studio.publish(seeded["version"].id)

    other_tools = _tools(session, _ctx("org-other"))
    listed = await other_tools.list_metrics()
    assert listed.items == []
    with pytest.raises(NotFoundError):
        await other_tools.describe_metric(code="production_achievement_rate")


@pytest.mark.asyncio
async def test_10_archived_metric_hidden_from_mcp(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_achievement_graph(studio)
    await _approve_graph(studio, seeded)
    await studio.set_metric_status(seeded["metric"].id, "archived")
    await studio.publish(seeded["version"].id)

    tools = _tools(session, _ctx())
    listed = await tools.list_metrics()
    assert not any(i.code == "production_achievement_rate" for i in listed.items)
    with pytest.raises(NotFoundError):
        await tools.describe_metric(code="production_achievement_rate")


@pytest.mark.asyncio
async def test_11_dep_kinds_source_relationship_compute_attr(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    from app.models.structured import StructuredSource, StructuredSourceType

    seeded = await _seed_achievement_graph(studio)
    src = StructuredSource(
        org_id=ORG,
        name="mes-metric-src",
        type=StructuredSourceType.MANUAL.value,
    )
    session.add(src)
    await session.flush()

    from app.schemas.semantic import SemanticAttributeUpdate

    await studio.update_attribute(
        seeded["attrs"]["planned"].id,
        SemanticAttributeUpdate(
            compute_expr="planned_quantity * 1",
            compute_inputs=["planned_quantity"],
        ),
    )

    # unknown relationship must fail publish
    await studio.update_metric(
        seeded["metric"].id,
        SemanticMetricUpdate(
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=seeded["attrs"]["actual"].id,
                    role="numerator",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=seeded["attrs"]["planned"].id,
                    role="denominator",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="relationship",
                    ref_id="not_a_real_rel",
                    role="filter",
                ),
            ]
        ),
    )
    await _approve_graph(studio, seeded)
    with pytest.raises(ValidationAppError) as ei:
        await studio.publish(seeded["version"].id)
    assert "relationship" in str(ei.value).lower()

    # fix deps and publish
    await studio.update_metric(
        seeded["metric"].id,
        SemanticMetricUpdate(
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=seeded["attrs"]["actual"].id,
                    role="numerator",
                    alias="actual_quantity",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=seeded["attrs"]["planned"].id,
                    role="denominator",
                    alias="planned_quantity",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="attribute",
                    ref_id=seeded["attrs"]["prod_date"].id,
                    role="time",
                    alias="production_date",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="source", ref_id=src.id, role="mapping", alias="mes"
                ),
                SemanticMetricDependencyIn(
                    dep_kind="relationship",
                    ref_id="located_in",
                    role="filter",
                ),
                SemanticMetricDependencyIn(
                    dep_kind="compute_attr",
                    ref_id=seeded["attrs"]["planned"].id,
                    role="expression_input",
                ),
            ]
        ),
    )
    await studio.publish(seeded["version"].id)
    tools = _tools(session, _ctx())
    detail = await tools.describe_metric(code="production_achievement_rate")
    kinds = {d.dep_kind for d in detail.dependencies}
    assert {"attribute", "source", "relationship", "compute_attr"} <= kinds
