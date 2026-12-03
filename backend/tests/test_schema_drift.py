"""P0 Schema Drift Detection + Mapping invalidation + plan_query block."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from sqlalchemy import select

from app.models.semantic import SemanticMapping
from app.models.structured import StructuredSource, StructuredSourceType
from app.schemas.semantic import (
    OpenPlanQueryIn,
    SchemaColumnSnapshot,
    SchemaDriftCheckIn,
    SchemaTableSnapshot,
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
from app.services.ontology_studio.schema_drift import SchemaDriftService, type_change_severity
from app.services.ontology_studio.service import OntologyStudioService
from app.services.open_api.auth import ApiCaller
from app.services.open_api.ontology_tools import OpenOntologyTools

ORG = "org-drift"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="drift-steward",
        display_name="Drift Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="Drift Steward")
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
            name="drift-agent",
            kb_ids=frozenset({new_id()}),
            scopes=frozenset({"entity"}),
            rate_limit_per_minute=60,
            daily_quota=0,
            user=ctx.user,
        ),
    )


async def _seed_published(
    studio: OntologyStudioService, session: AsyncSession, *, dual_mapping: bool = False
):
    src = StructuredSource(
        org_id=ORG,
        name="mes-drift",
        type=StructuredSourceType.MANUAL.value,
        enabled=True,
        meta={},
    )
    session.add(src)
    await session.flush()

    ver = await studio.create_version(SemanticVersionCreate(name="drift-v1"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput",
            label="生产产出",
            object_type="event",
        ),
    )
    actual = await studio.add_attribute(
        ent.id,
        SemanticAttributeCreate(
            name="actual_quantity", label="实际产量", attr_kind="number"
        ),
    )
    m1 = await studio.add_mapping(
        actual.id,
        SemanticMappingCreate(
            table_name="production_output",
            column_name="actual_qty",
            source_id=src.id,
            column_data_type="decimal(18,2)",
            source_of_truth=True,
        ),
    )
    mappings = [m1]
    if dual_mapping:
        m2 = await studio.add_mapping(
            actual.id,
            SemanticMappingCreate(
                table_name="production_output",
                column_name="actual_qty",
                source_id=src.id,
                column_data_type="decimal(18,2)",
                source_of_truth=False,
            ),
        )
        # unique constraint is attr+table+column — dual mapping same col won't work
        # use second attribute instead for multi-mapping same column test
        _ = m2
    work = await studio.add_attribute(
        ent.id,
        SemanticAttributeCreate(name="work_order_id", label="工单", attr_kind="string"),
    )
    m_wo = await studio.add_mapping(
        work.id,
        SemanticMappingCreate(
            table_name="production_output",
            column_name="work_order_id",
            source_id=src.id,
            column_data_type="varchar(50)",
        ),
    )
    mappings.append(m_wo)

    metric = await studio.add_metric(
        ver.id,
        SemanticMetricCreate(
            code="production_achievement_rate",
            name="生产达成率",
            aggregation="sum",
            formula="SUM(actual_quantity)",
            numerator=SemanticMetricOperand(
                attribute_id=actual.id, aggregation="sum"
            ),
            required_filters=[],
            allowed_filters=[],
            dependencies=[
                SemanticMetricDependencyIn(
                    dep_kind="attribute", ref_id=actual.id, role="numerator"
                )
            ],
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[ent.id],
            attribute_ids=[actual.id, work.id],
            mapping_ids=[m.id for m in mappings],
            metric_ids=[metric.id],
            status="approved",
        ),
    )
    published = await studio.publish(ver.id)
    m_actual = await session.get(SemanticMapping, m1.id)
    m_wo_row = await session.get(SemanticMapping, m_wo.id)
    assert m_actual is not None and m_wo_row is not None
    return {
        "source": src,
        "version": published,
        "actual": actual,
        "work": work,
        "mappings": mappings,
        "metric": metric,
        "m_actual": m_actual,
        "m_wo": m_wo_row,
    }


def _full_schema(*, actual_type: str = "decimal(18,2)", wo_type: str = "varchar(50)", extra=None):
    cols = [
        SchemaColumnSnapshot(name="actual_qty", data_type=actual_type, nullable=False),
        SchemaColumnSnapshot(name="work_order_id", data_type=wo_type, nullable=True),
    ]
    if extra:
        cols.extend(extra)
    return [
        SchemaTableSnapshot(name="production_output", columns=cols),
    ]


@pytest.mark.asyncio
async def test_td1_no_drift(session: AsyncSession, studio: OntologyStudioService) -> None:
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=_full_schema(),
        )
    )
    assert out.status == "clean"
    assert out.summary.affected_mappings == 0
    assert seeded["m_actual"].status == "approved"


@pytest.mark.asyncio
async def test_td2_missing_column(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=[
                SchemaTableSnapshot(
                    name="production_output",
                    columns=[
                        SchemaColumnSnapshot(
                            name="work_order_id", data_type="varchar(50)"
                        )
                    ],
                )
            ],
        )
    )
    assert out.status == "drift_detected"
    assert out.summary.missing_columns >= 1
    assert any(c.change_type == "missing_column" for c in out.changes)
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "invalid"
    assert "missing" in (seeded["m_actual"].drift_reason or "").lower()


@pytest.mark.asyncio
async def test_td2b_heal_invalid_when_column_returns(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    """Invalid mapping restores to approved when the source column is present again."""
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=[
                SchemaTableSnapshot(
                    name="production_output",
                    columns=[
                        SchemaColumnSnapshot(
                            name="work_order_id", data_type="varchar(50)"
                        )
                    ],
                )
            ],
        )
    )
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "invalid"

    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=_full_schema(),
        )
    )
    assert out.status == "clean"
    assert out.summary.healed_mappings == 1
    assert len(out.healed_mappings) == 1
    assert out.healed_mappings[0].status == "approved"
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "approved"
    assert seeded["m_actual"].drift_reason is None


@pytest.mark.asyncio
async def test_td2c_snapshot_fallback_heals_without_connector(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    """Fixture sources without SQL connector can heal from the latest stored snapshot."""
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=[
                SchemaTableSnapshot(
                    name="production_output",
                    columns=[
                        SchemaColumnSnapshot(
                            name="work_order_id", data_type="varchar(50)"
                        )
                    ],
                )
            ],
        )
    )
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "invalid"
    # Store a "column returned" snapshot, then check with no current_tables / no connector.
    await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=_full_schema(),
        )
    )
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "approved"
    # Force invalid again without rewriting the latest full snapshot path:
    seeded["m_actual"].status = "invalid"
    seeded["m_actual"].drift_reason = "forced for snapshot fallback"
    await session.flush()

    out = await svc.check(SchemaDriftCheckIn(source_id=seeded["source"].id))
    assert out.schema_source == "snapshot"
    assert out.summary.healed_mappings == 1
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "approved"


@pytest.mark.asyncio
async def test_td3_incompatible_type(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=_full_schema(actual_type="varchar(64)"),
        )
    )
    assert any(c.change_type == "type_changed" for c in out.changes)
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "invalid"


def test_normalize_pg_character_varying_not_other() -> None:
    from app.services.ontology_studio.schema_drift import normalize_type

    assert normalize_type("character varying(64)")[0] == "string"
    assert normalize_type("character varying")[0] == "string"
    assert normalize_type("varchar(64)")[0] == "string"
    sev, reason = type_change_severity("varchar(64)", "character varying(64)")
    assert sev == "info", reason
    sev2, reason2 = type_change_severity("varchar(64)", "character varying")
    assert sev2 == "stale", reason2
    assert type_change_severity("numeric(18,2)", "numeric")[0] == "info"
    assert type_change_severity("decimal(10,4)", "decimal")[0] == "info"
    assert type_change_severity("numeric", "numeric(18,2)")[0] == "stale"
    assert type_change_severity("timestamp", "timestamp without time zone")[0] == "stale"


@pytest.mark.asyncio
async def test_td4_compatible_varchar_widen(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_published(studio, session)
    sev, _ = type_change_severity("varchar(50)", "varchar(100)")
    assert sev == "stale"
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=_full_schema(wo_type="varchar(100)"),
        )
    )
    assert any(
        c.change_type == "type_changed" and c.severity == "stale" for c in out.changes
    )
    await session.refresh(seeded["m_wo"])
    assert seeded["m_wo"].status == "stale"
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "approved"


@pytest.mark.asyncio
async def test_td5_new_column(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id="u1")
    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=_full_schema(
                extra=[
                    SchemaColumnSnapshot(
                        name="urgent_flag", data_type="tinyint", nullable=True
                    )
                ]
            ),
        )
    )
    assert any(c.change_type == "new_column" for c in out.changes)
    assert out.summary.affected_mappings == 0
    await session.refresh(seeded["m_actual"])
    assert seeded["m_actual"].status == "approved"


@pytest.mark.asyncio
async def test_td6_multiple_mappings_same_column(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    """Two attributes mapped to same physical column both become invalid."""
    src = StructuredSource(
        org_id=ORG, name="mes-multi", type=StructuredSourceType.MANUAL.value, enabled=True
    )
    session.add(src)
    await session.flush()
    ver = await studio.create_version(SemanticVersionCreate(name="multi-map"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(local_name="Out", label="Out", object_type="event"),
    )
    a1 = await studio.add_attribute(
        ent.id, SemanticAttributeCreate(name="qty_a", label="A", attr_kind="number")
    )
    a2 = await studio.add_attribute(
        ent.id, SemanticAttributeCreate(name="qty_b", label="B", attr_kind="number")
    )
    # same table/column but different attributes — unique is per attribute
    m1 = await studio.add_mapping(
        a1.id,
        SemanticMappingCreate(
            table_name="t1",
            column_name="shared_qty",
            source_id=src.id,
            column_data_type="int",
        ),
    )
    m2 = await studio.add_mapping(
        a2.id,
        SemanticMappingCreate(
            table_name="t1",
            column_name="shared_qty",
            source_id=src.id,
            column_data_type="int",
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
    await studio.publish(ver.id)
    svc = SchemaDriftService(session, org_id=ORG)
    out = await svc.check(
        SchemaDriftCheckIn(
            source_id=src.id,
            current_tables=[SchemaTableSnapshot(name="t1", columns=[])],
        )
    )
    assert out.summary.affected_mappings == 2
    ids = {a.mapping_id for a in out.affected_mappings}
    assert m1.id in ids and m2.id in ids


@pytest.mark.asyncio
async def test_td7_plan_query_blocked(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG)
    await svc.check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=[
                SchemaTableSnapshot(
                    name="production_output",
                    columns=[
                        SchemaColumnSnapshot(
                            name="work_order_id", data_type="varchar(50)"
                        )
                    ],
                )
            ],
        )
    )
    tools = _tools(session, _ctx())
    with pytest.raises(ValidationAppError) as ei:
        await tools.plan_query(OpenPlanQueryIn(code="production_achievement_rate"))
    msg = str(ei.value).lower()
    detail = getattr(ei.value, "detail", None) or {}
    assert "mapping_invalid" in msg or detail.get("code") == "mapping_invalid"
    assert detail.get("blocked") is True or "blocked" in msg


@pytest.mark.asyncio
async def test_td8_mcp_tools_registered() -> None:
    from app.services.open_api.mcp import TOOLS, TOOL_SCOPES

    for name in ("check_schema_drift", "list_sources"):
        assert name in TOOLS
        assert TOOL_SCOPES[name].value == "entity"
