"""P0 Drift Worker: auto probe + invalid notify + dispatch targets."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.models.curation import Notification
from app.models.identity import User
from app.models.semantic import SemanticMapping
from app.models.structured import StructuredSource, StructuredSourceType
from app.schemas.semantic import (
    SchemaColumnSnapshot,
    SchemaDriftCheckIn,
    SchemaTableSnapshot,
    SemanticAttributeCreate,
    SemanticBatchStatusIn,
    SemanticEntityCreate,
    SemanticMappingCreate,
    SemanticVersionCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.curation.notifications import NotificationKind
from app.services.ontology_studio.schema_drift import (
    SchemaDriftService,
    list_probeable_drift_targets,
)
from app.services.ontology_studio.schema_probe import connector_probeable
from app.services.ontology_studio.service import OntologyStudioService

ORG = "org-drift-worker"


def _ctx(org_id: str, uid: str) -> RequestContext:
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="drift-worker-steward",
        display_name="Drift Worker Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user,
        AuditContext(org_id=org_id, actor_id=uid, actor_name="Drift Worker Steward"),
    )


@pytest.fixture
async def steward(session: AsyncSession) -> User:
    uid = new_id()
    row = User(
        id=uid,
        org_id=ORG,
        username=f"steward-{uid[:8]}",
        display_name="Drift Steward",
    )
    session.add(row)
    await session.flush()
    return row


@pytest.fixture
def studio(session: AsyncSession, steward: User) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(ORG, steward.id), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def _seed_published(
    studio: OntologyStudioService,
    session: AsyncSession,
    *,
    meta: dict | None = None,
) -> dict:
    src = StructuredSource(
        org_id=ORG,
        name=f"mes-worker-{new_id()[:8]}",
        type=StructuredSourceType.MES.value,
        enabled=True,
        meta=meta or {},
    )
    session.add(src)
    await session.flush()

    ver = await studio.create_version(SemanticVersionCreate(name=f"dw-{new_id()[:6]}"))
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
            name="actual_quantity",
            label="实际产量",
            attr_kind="number",
            unit="pcs",
        ),
    )
    mapping = await studio.add_mapping(
        actual.id,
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
            attribute_ids=[actual.id],
            mapping_ids=[mapping.id],
            status="approved",
        ),
    )
    published = await studio.publish(ver.id)
    m_row = await session.get(SemanticMapping, mapping.id)
    assert m_row is not None
    return {
        "source": src,
        "version": published,
        "actual": actual,
        "mapping": m_row,
        "entity": ent,
    }


@pytest.mark.asyncio
async def test_tw1_empty_tables_mock_probe_missing(
    session: AsyncSession, studio: OntologyStudioService, steward: User
) -> None:
    seeded = await _seed_published(
        studio,
        session,
        meta={
            "connector": "mysql",
            "mysql": {
                "host": "127.0.0.1",
                "database": "mes",
                "user": "u",
                "password": "p",
                "table": "production_output",
            },
        },
    )
    empty = [SchemaTableSnapshot(name="production_output", columns=[])]

    async def _fake_probe(source, table_names):
        assert source.id == seeded["source"].id
        assert "production_output" in table_names
        return empty

    with patch(
        "app.services.ontology_studio.schema_drift.probe_current_tables",
        new=AsyncMock(side_effect=_fake_probe),
    ):
        out = await SchemaDriftService(
            session, org_id=ORG, actor_id=steward.id
        ).check(SchemaDriftCheckIn(source_id=seeded["source"].id))

    assert out.status == "drift_detected"
    assert out.summary.missing_columns == 1
    await session.refresh(seeded["mapping"])
    assert seeded["mapping"].status == "invalid"


@pytest.mark.asyncio
async def test_tw2_no_connector_probe_unavailable(
    session: AsyncSession, studio: OntologyStudioService, steward: User
) -> None:
    seeded = await _seed_published(studio, session, meta={})
    assert connector_probeable({}) is False
    with pytest.raises(ValidationAppError) as ei:
        await SchemaDriftService(session, org_id=ORG, actor_id=steward.id).check(
            SchemaDriftCheckIn(source_id=seeded["source"].id)
        )
    detail = ei.value.detail if isinstance(ei.value.detail, dict) else {}
    assert detail.get("code") == "probe_unavailable"


@pytest.mark.asyncio
async def test_tw3_invalid_notify_and_dedupe(
    session: AsyncSession, studio: OntologyStudioService, steward: User
) -> None:
    seeded = await _seed_published(studio, session)
    svc = SchemaDriftService(session, org_id=ORG, actor_id=steward.id)
    body = SchemaDriftCheckIn(
        source_id=seeded["source"].id,
        current_tables=[
            SchemaTableSnapshot(
                name="production_output",
                columns=[
                    SchemaColumnSnapshot(name="other", data_type="int", nullable=True)
                ],
            )
        ],
    )
    out1 = await svc.check(body)
    assert out1.summary.affected_mappings >= 1
    notes = list(
        await session.scalars(
            select(Notification).where(
                Notification.org_id == ORG,
                Notification.user_id == steward.id,
                Notification.kind == NotificationKind.SCHEMA_DRIFT_INVALID,
            )
        )
    )
    assert len(notes) >= 1
    first_count = len(notes)

    # second check same day → dedupe
    out2 = await svc.check(body)
    assert out2.summary.affected_mappings >= 1
    notes2 = list(
        await session.scalars(
            select(Notification).where(
                Notification.org_id == ORG,
                Notification.user_id == steward.id,
                Notification.kind == NotificationKind.SCHEMA_DRIFT_INVALID,
            )
        )
    )
    assert len(notes2) == first_count


@pytest.mark.asyncio
async def test_tw4_dispatch_only_probeable(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    await _seed_published(studio, session, meta={})
    await _seed_published(
        studio,
        session,
        meta={
            "connector": "mysql",
            "mysql": {
                "host": "db",
                "database": "mes",
                "user": "u",
                "password": "secret",
                "table": "production_output",
            },
        },
    )
    targets = await list_probeable_drift_targets(session)
    # only the mysql-configured source for this org (other orgs may exist in shared DB)
    mine = [(o, s) for o, s in targets if o == ORG]
    assert len(mine) == 1
    src = await session.get(StructuredSource, mine[0][1])
    assert src is not None
    assert connector_probeable(dict(src.meta or {}))
