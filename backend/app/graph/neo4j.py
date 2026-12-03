"""Neo4j connection gate (QONT11.1) and idempotent projection writes (QONT11.2).

The driver is opened only when ``neo4j_enabled`` is true. Graph reads stay on
PostgreSQL. Document chunks, vectors, and action approvals are not written.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from app.core.config import Settings

GraphReadBackend = Literal["postgres"]


def graph_read_backend(settings: Settings) -> GraphReadBackend:
    """Modeling and traverse read PostgreSQL whether or not the Neo4j switch is on."""
    return "postgres"


@dataclass
class Neo4jHandle:
    uri: str
    database: str
    driver: Any

    def close(self) -> None:
        self.driver.close()


def open_neo4j(settings: Settings) -> Neo4jHandle | None:
    """Return a live driver, or None when the switch is off (no import, no socket)."""
    if not settings.neo4j_enabled:
        return None
    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
    )
    return Neo4jHandle(uri=settings.neo4j_uri, database=settings.neo4j_database, driver=driver)


def write_neo4j_projection(settings: Settings, payload: dict[str, Any]) -> None:
    from app.graph.project import ALLOWED_KINDS, REJECTED_KINDS

    kind = str(payload.get("kind") or "")
    if kind in REJECTED_KINDS or kind not in ALLOWED_KINDS:
        return
    handle = open_neo4j(settings)
    if handle is None:
        return
    cypher, params = _projection_cypher(payload)
    try:
        with handle.driver.session(database=handle.database) as session:
            session.run(cypher, params)
    finally:
        handle.close()


def _projection_cypher(payload: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    scope = {
        "org_id": payload.get("org_id"),
        "project_id": payload.get("project_id"),
        "version_id": payload.get("version_id"),
    }
    if payload.get("op") == "delete":
        if payload.get("kind") == "type":
            return (
                "MATCH (n:EngNode {id: $node_id}) DETACH DELETE n",
                {"node_id": payload.get("node_id")},
            )
        return (
            "MATCH ()-[r:ENG {id: $edge_id}]->() DELETE r",
            {"edge_id": payload.get("edge_id")},
        )
    if payload.get("kind") == "type":
        return (
            "MERGE (n:EngNode {id: $id}) "
            "SET n.org_id = $org_id, n.project_id = $project_id, "
            "n.version_id = $version_id, n.kind = 'type', n.name = $name",
            {"id": payload.get("node_id"), "name": payload.get("name") or "", **scope},
        )
    return (
        "MERGE (a:EngNode {id: $from_id}) "
        "SET a.org_id = $org_id, a.project_id = $project_id, a.version_id = $version_id "
        "MERGE (b:EngNode {id: $to_id}) "
        "SET b.org_id = $org_id, b.project_id = $project_id, b.version_id = $version_id "
        "MERGE (a)-[r:ENG {id: $edge_id}]->(b) "
        "SET r.kind = $kind, r.org_id = $org_id, r.project_id = $project_id, "
        "r.version_id = $version_id, r.name = $name",
        {
            "from_id": payload.get("from_id"),
            "to_id": payload.get("to_id"),
            "edge_id": payload.get("edge_id"),
            "kind": payload.get("kind"),
            "name": payload.get("name") or "",
            **scope,
        },
    )
