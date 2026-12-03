"""Project ontology engineering TBox and instance edges into the derived graph (QONT11.2).

Document chunks, vectors, and action approvals are not graph content.
"""

from __future__ import annotations

from typing import Any

from app.core.config import Settings

ALLOWED_KINDS = frozenset({"type", "subtype", "relation", "edge"})
REJECTED_KINDS = frozenset({"chunk", "vector", "action"})


class MemoryGraph:
    """MERGE-style stand-in used when tests must not open Neo4j."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: dict[str, dict[str, Any]] = {}


def apply_projection(graph: MemoryGraph, payload: dict[str, Any]) -> None:
    kind = str(payload.get("kind") or "")
    if kind in REJECTED_KINDS or kind not in ALLOWED_KINDS:
        return
    if payload.get("op") == "delete":
        edge_id = str(payload.get("edge_id") or "")
        if edge_id:
            graph.edges.pop(edge_id, None)
        node_id = str(payload.get("node_id") or "")
        if node_id:
            graph.nodes.pop(node_id, None)
        return
    scope = {
        "org_id": payload.get("org_id"),
        "project_id": payload.get("project_id"),
        "version_id": payload.get("version_id"),
    }
    if kind == "type":
        node_id = str(payload["node_id"])
        graph.nodes[node_id] = {**scope, "kind": "type", "name": payload.get("name")}
        return
    edge_id = str(payload["edge_id"])
    graph.edges[edge_id] = {
        **scope,
        "kind": kind,
        "from_id": payload.get("from_id"),
        "to_id": payload.get("to_id"),
        "name": payload.get("name"),
    }
    for node_id in (payload.get("from_id"), payload.get("to_id")):
        if not node_id:
            continue
        key = str(node_id)
        current = graph.nodes.get(key, {})
        graph.nodes[key] = {**current, **scope, "kind": current.get("kind") or "node"}


def write_projection(
    settings: Settings, payload: dict[str, Any], graph: MemoryGraph | None = None
) -> None:
    """Apply one outbox payload. A disabled switch does not open a driver."""
    if graph is not None:
        apply_projection(graph, payload)
        return
    if not settings.neo4j_enabled:
        return
    from app.graph.neo4j import write_neo4j_projection

    write_neo4j_projection(settings, payload)
