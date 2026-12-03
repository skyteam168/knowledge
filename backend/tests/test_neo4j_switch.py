"""QONT11.1: with the Neo4j switch off, nothing connects and reads stay on PostgreSQL."""

from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import cast

import httpx

from app.core.config import Settings
from app.core.resources import AppResources
from app.graph.neo4j import graph_read_backend, open_neo4j
from app.services.health_service import build_dependency_checks


def test_switch_off_does_not_open_a_driver() -> None:
    sys.modules.pop("neo4j", None)
    settings = Settings(
        neo4j_enabled=False,
        neo4j_uri="bolt://127.0.0.1:1",
        neo4j_database="ekb",
    )
    assert settings.neo4j_database == "ekb"
    assert graph_read_backend(settings) == "postgres"
    assert open_neo4j(settings) is None
    assert "neo4j" not in sys.modules


def test_readiness_skips_neo4j_when_switch_is_off() -> None:
    settings = Settings(neo4j_enabled=False, neo4j_uri="bolt://127.0.0.1:1")
    res = cast(
        AppResources,
        SimpleNamespace(
            http=httpx.AsyncClient(
                transport=httpx.MockTransport(lambda request: httpx.Response(200))
            )
        ),
    )
    names = [item.name for item in build_dependency_checks(settings, res)]
    assert "neo4j" not in names
