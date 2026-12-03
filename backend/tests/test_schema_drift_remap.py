"""P0 Drift Remap suggestions + accept onto draft only."""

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
    SchemaColumnSnapshot,
    SchemaDriftCheckIn,
    SchemaTableSnapshot,
    SemanticAcceptRemapIn,
    SemanticAttributeCreate,
    SemanticBatchStatusIn,
    SemanticEntityCreate,
    SemanticMappingCreate,
    SemanticVersionCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_studio.schema_drift import SchemaDriftService
from app.services.ontology_studio.service import OntologyStudioService

ORG = "org-drift-remap"


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="remap-steward",
        display_name="Remap Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="Remap Steward")
    )


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def _seed(studio: OntologyStudioService, session: AsyncSession):
    src = StructuredSource(
        org_id=ORG,
        name=f"mes-remap-{new_id()[:6]}",
        type=StructuredSourceType.MES.value,
        enabled=True,
        meta={},
    )
    session.add(src)
    await session.flush()
    ver = await studio.create_version(SemanticVersionCreate(name=f"rm-{new_id()[:6]}"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="ProductionOutput", label="产出", object_type="event"
        ),
    )
    actual = await studio.add_attribute(
        ent.id,
        SemanticAttributeCreate(
            name="actual_quantity", label="实际", attr_kind="number", unit="pcs"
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
    v_row = await session.get(SemanticModelVersion, published.id)
    assert m_row is not None and v_row is not None
    return {"source": src, "version": v_row, "mapping": m_row, "actual": actual}


@pytest.mark.asyncio
async def test_tr1_missing_suggests_similar_column(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed(studio, session)
    out = await SchemaDriftService(session, org_id=ORG, actor_id="u1").check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
            current_tables=[
                SchemaTableSnapshot(
                    name="production_output",
                    columns=[
                        SchemaColumnSnapshot(
                            name="actual_quantity", data_type="decimal(18,2)"
                        ),
                        SchemaColumnSnapshot(name="other_col", data_type="int"),
                    ],
                )
            ],
        )
    )
    assert out.summary.missing_columns >= 1
    assert out.remap_suggestions
    sug = out.remap_suggestions[0]
    assert sug.old_column == "actual_qty"
    assert sug.candidates
    assert sug.candidates[0].column_name == "actual_quantity"


@pytest.mark.asyncio
async def test_tr2_accept_remap_only_draft(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed(studio, session)
    # mark published mapping invalid via drift
    await SchemaDriftService(session, org_id=ORG, actor_id="u1").check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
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
    await session.refresh(seeded["mapping"])
    assert seeded["mapping"].status == SemanticItemStatus.INVALID.value

    out = await studio.accept_remap(
        seeded["mapping"].id,
        SemanticAcceptRemapIn(
            column_name="actual_quantity", column_data_type="decimal(18,2)"
        ),
    )
    assert out.old_column == "actual_qty"
    assert out.new_column == "actual_quantity"
    assert out.draft_version_id != seeded["version"].id

    draft_map = await session.get(SemanticMapping, out.mapping_id)
    assert draft_map is not None
    assert draft_map.column_name == "actual_quantity"
    assert draft_map.status == SemanticItemStatus.DRAFT.value

    await session.refresh(seeded["mapping"])
    assert seeded["mapping"].column_name == "actual_qty"
    assert seeded["mapping"].status == SemanticItemStatus.INVALID.value


@pytest.mark.asyncio
async def test_tr3_published_stays_invalid_until_republish(
    session: AsyncSession, studio: OntologyStudioService
) -> None:
    seeded = await _seed(studio, session)
    await SchemaDriftService(session, org_id=ORG, actor_id="u1").check(
        SchemaDriftCheckIn(
            source_id=seeded["source"].id,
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
    await studio.accept_remap(
        seeded["mapping"].id,
        SemanticAcceptRemapIn(column_name="actual_quantity"),
    )
    await session.refresh(seeded["version"])
    assert seeded["version"].status == SemanticModelStatus.PUBLISHED.value
    assert seeded["version"].is_active is True
    await session.refresh(seeded["mapping"])
    assert seeded["mapping"].status == SemanticItemStatus.INVALID.value
