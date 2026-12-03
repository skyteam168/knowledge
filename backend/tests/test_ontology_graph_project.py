"""QONT11.2: ontology graph projection is idempotent and follows PostgreSQL deletes."""

from __future__ import annotations

import sys

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.config import Settings
from app.core.storage import MemoryStorage
from app.graph.project import MemoryGraph, apply_projection, write_projection
from app.models.base import new_id
from app.models.knowledge import OutboxEvent
from app.schemas.ontology_eng import (
    OntologyEngRelationCreate,
    OntologyEngRelationEdgeCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.indexing.handlers import IndexEventHandlers
from app.services.indexing.outbox import EventEnvelope
from app.services.ontology_eng.service import OntologyEngService
from app.services.outbox_service import ONTOLOGY_GRAPH

ORG = "org-ontology-qont112"


def _ctx() -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=ORG,
        username="steward",
        display_name="Steward",
        principals=Principals(ORG, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(user, AuditContext(org_id=ORG, actor_id=uid, actor_name="Steward"))


@pytest.fixture
def eng(session: AsyncSession) -> OntologyEngService:
    return OntologyEngService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60), storage=MemoryStorage()
    )


async def test_duplicate_delivery_keeps_one_edge_and_delete_removes_it(
    eng: OntologyEngService,
) -> None:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"graph-{new_id()[:8]}",
            namespace=f"https://example.com/onto/graph-{new_id()[:8]}#",
        )
    )
    version_id = (await eng.list_versions(project.id))[0].id
    parent = await eng.create_type(
        project.id, version_id, OntologyEngTypeCreate(name="设备")
    )
    child = await eng.create_type(
        project.id,
        version_id,
        OntologyEngTypeCreate(name="交换机", parent_id=parent.id),
    )
    relation = await eng.create_relation(
        project.id,
        version_id,
        OntologyEngRelationCreate(
            name="连接", from_type_id=child.id, to_type_id=parent.id
        ),
    )
    edge = await eng.create_relation_edge(
        relation.id,
        OntologyEngRelationEdgeCreate(
            from_type_id=child.id,
            to_type_id=parent.id,
            from_ref="sw-1",
            to_ref="rack-1",
        ),
    )

    events = list(
        (
            await eng.session.scalars(
                select(OutboxEvent).where(
                    OutboxEvent.org_id == ORG,
                    OutboxEvent.event_type == ONTOLOGY_GRAPH,
                )
            )
        ).all()
    )
    kinds = {str(event.payload["kind"]) for event in events}
    assert {"type", "subtype", "relation", "edge"} <= kinds
    assert "chunk" not in kinds and "vector" not in kinds and "action" not in kinds

    graph = MemoryGraph()
    upserts = [event.payload for event in events if event.payload.get("op") == "upsert"]
    for payload in upserts:
        apply_projection(graph, payload)
        apply_projection(graph, payload)
    assert len(graph.edges) == len({str(item["edge_id"]) for item in upserts if "edge_id" in item})
    assert edge.id in graph.edges
    stored = graph.edges[edge.id]
    assert stored["org_id"] == ORG
    assert stored["project_id"] == project.id
    assert stored["version_id"] == version_id
    assert graph.nodes[child.id]["org_id"] == ORG
    assert graph.nodes[child.id]["project_id"] == project.id
    assert graph.nodes[child.id]["version_id"] == version_id
    assert f"subtype:{child.id}:{parent.id}" in graph.edges
    assert f"relation:{relation.id}" in graph.edges

    before = len(graph.edges)
    for kind in ("chunk", "vector", "action"):
        apply_projection(
            graph,
            {
                "op": "upsert",
                "kind": kind,
                "org_id": ORG,
                "project_id": project.id,
                "version_id": version_id,
                "edge_id": f"forbidden-{kind}",
                "node_id": f"forbidden-{kind}",
            },
        )
    assert len(graph.edges) == before
    assert "forbidden-chunk" not in graph.nodes

    await eng.delete_relation_edge(edge.id)
    remaining = await eng.repo.list_relation_edges(ORG, relation.id)
    assert remaining == []
    deleted = (
        await eng.session.scalars(
            select(OutboxEvent)
            .where(
                OutboxEvent.org_id == ORG,
                OutboxEvent.aggregate_id == edge.id,
                OutboxEvent.event_type == ONTOLOGY_GRAPH,
            )
            .order_by(OutboxEvent.created_at.asc())
        )
    ).all()
    assert deleted[-1].payload["op"] == "delete"
    apply_projection(graph, deleted[-1].payload)
    assert edge.id not in graph.edges


async def test_disabled_switch_does_not_open_neo4j(monkeypatch: pytest.MonkeyPatch) -> None:
    graph = MemoryGraph()
    payload = {
        "op": "upsert",
        "kind": "edge",
        "org_id": ORG,
        "project_id": "p",
        "version_id": "v",
        "edge_id": "e1",
        "from_id": "a",
        "to_id": "b",
    }
    settings = Settings(neo4j_enabled=False, neo4j_uri="bolt://127.0.0.1:1")
    write_projection(settings, payload)
    assert graph.edges == {}
    write_projection(settings, payload, graph)
    assert list(graph.edges) == ["e1"]

    sys.modules.pop("neo4j", None)
    monkeypatch.setattr(
        "app.core.config.get_settings",
        lambda: Settings(neo4j_enabled=False, neo4j_uri="bolt://127.0.0.1:1"),
    )
    handlers = IndexEventHandlers(None, None, None)  # type: ignore[arg-type]
    assert handlers.mapping()[ONTOLOGY_GRAPH].__func__ is IndexEventHandlers.on_ontology_graph
    await handlers.on_ontology_graph(
        EventEnvelope(
            id="evt",
            org_id=ORG,
            aggregate_type="ontology_eng",
            aggregate_id="e1",
            event_type=ONTOLOGY_GRAPH,
            payload=payload,
            retry_count=0,
        )
    )
    assert "neo4j" not in sys.modules
