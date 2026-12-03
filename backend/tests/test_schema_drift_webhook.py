"""E: schema_drift_invalid outbound webhook fan-out."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.models.base import new_id
from app.models.identity import User
from app.models.structured import StructuredSource, StructuredSourceType
from app.schemas.semantic import (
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
from app.services.ontology_studio import drift_webhook as dw
from app.services.ontology_studio.schema_drift import SchemaDriftService
from app.services.ontology_studio.service import OntologyStudioService

ORG = "org-drift-hook"


def _ctx(uid: str) -> RequestContext:
    user = CurrentUser(
        id=uid,
        org_id=ORG,
        username="hook-steward",
        display_name="Hook Steward",
        principals=Principals(ORG, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=ORG, actor_id=uid, actor_name="Hook Steward")
    )


@pytest.mark.asyncio
async def test_te_post_webhook_helper_ok() -> None:
    mock_resp = httpx.Response(200, json={"ok": True})
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None
    mock_client.post = AsyncMock(return_value=mock_resp)
    with patch.object(dw.httpx, "AsyncClient", return_value=mock_client):
        ok = await dw.post_schema_drift_webhook(
            url="https://hooks.example/drift",
            title="t",
            body="b",
            link="/admin/ontology",
            org_id=ORG,
            source_id="src1",
        )
    assert ok is True
    mock_client.post.assert_awaited_once()


@pytest.mark.asyncio
async def test_te_post_webhook_empty_url() -> None:
    assert (
        await dw.post_schema_drift_webhook(
            url="",
            title="t",
            body="b",
            link="/x",
            org_id=ORG,
            source_id="s",
        )
        is False
    )


@pytest.mark.asyncio
async def test_te_fanout_called_after_notify(session: AsyncSession) -> None:
    uid = new_id()
    session.add(
        User(
            id=uid,
            org_id=ORG,
            username=f"hook-{uid[:6]}",
            display_name="Hook Steward",
            email=f"{uid}@example.com",
            is_active=True,
        )
    )
    await session.flush()
    studio = OntologyStudioService(
        session, _ctx(uid), AuthzCache(MemoryCache(), ttl_seconds=60)
    )
    src = StructuredSource(
        org_id=ORG,
        name="mes-hook",
        type=StructuredSourceType.MANUAL.value,
        enabled=True,
        meta={},
    )
    session.add(src)
    await session.flush()
    ver = await studio.create_version(SemanticVersionCreate(name="hook-v1"))
    ver.created_by = uid
    await session.flush()
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(local_name="Out", label="Out", object_type="event"),
    )
    attr = await studio.add_attribute(
        ent.id,
        SemanticAttributeCreate(name="qty", label="qty", attr_kind="number"),
    )
    m = await studio.add_mapping(
        attr.id,
        SemanticMappingCreate(
            table_name="t1",
            column_name="qty",
            source_id=src.id,
            column_data_type="int",
        ),
    )
    await studio.batch_set_status(
        ver.id,
        SemanticBatchStatusIn(
            entity_ids=[ent.id],
            attribute_ids=[attr.id],
            mapping_ids=[m.id],
            status="approved",
        ),
    )
    await studio.publish(ver.id)

    svc = SchemaDriftService(session, org_id=ORG, actor_id=uid)
    fanout = AsyncMock()
    with patch.object(SchemaDriftService, "_fanout_webhook", fanout):
        out = await svc.check(
            SchemaDriftCheckIn(
                source_id=src.id,
                current_tables=[SchemaTableSnapshot(name="t1", columns=[])],
            )
        )
    assert out.status == "drift_detected"
    assert fanout.await_count >= 1


@pytest.mark.asyncio
async def test_te_fanout_skips_empty_settings() -> None:
    svc = SchemaDriftService(AsyncMock(), org_id=ORG, actor_id="u1")
    with (
        patch(
            "app.core.config.get_settings",
            return_value=type(
                "S",
                (),
                {
                    "schema_drift_webhook_url": "  ",
                    "schema_drift_webhook_timeout_seconds": 2.0,
                },
            )(),
        ),
        patch(
            "app.services.ontology_studio.drift_webhook.post_schema_drift_webhook",
            new_callable=AsyncMock,
        ) as mock_post,
    ):
        await svc._fanout_webhook(title="t", body="b", source_id="s")
    mock_post.assert_not_awaited()
