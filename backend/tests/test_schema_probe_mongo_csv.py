"""E: schema probe supports mongo + csv connectors."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from app.core.exceptions import ValidationAppError
from app.models.structured import StructuredSource
from app.services.ontology_studio.schema_probe import (
    connector_probeable,
    probe_current_tables,
)
from app.services.structured.connectors.csv import probe_csv_headers


def _source(*, name: str, meta: dict) -> StructuredSource:
    return StructuredSource(id=f"src-{name}", org_id="org", name=name, type="mes", meta=meta)


def test_te_connector_probeable_mongo_csv() -> None:
    assert connector_probeable(
        {
            "connector": "mongo",
            "mongo": {
                "host": "localhost",
                "database": "mes",
                "collection": "devices",
                "password_env": "MES_MONGO_PASSWORD",
            },
        }
    )
    assert connector_probeable(
        {
            "connector": "csv",
            "csv": {"devices": "/tmp/devices.csv"},
        }
    )


def test_te_probe_csv_headers(tmp_path: Path) -> None:
    path = tmp_path / "devices.csv"
    path.write_text("external_id,name,status\nD1,Loom,running\n", encoding="utf-8")
    raw = probe_csv_headers(path)
    names = [c["name"] for c in raw["columns"]]  # type: ignore[index]
    assert names == ["external_id", "name", "status"]
    assert raw["row_count"] == 1


@pytest.mark.asyncio
async def test_te_probe_current_tables_csv(tmp_path: Path) -> None:
    path = tmp_path / "devices.csv"
    path.write_text("external_id,name\nx,y\n", encoding="utf-8")
    source = _source(
        name="csv-src",
        meta={"connector": "csv", "csv": {"devices": str(path)}},
    )
    tables = await probe_current_tables(source, ["devices"])
    assert len(tables) == 1
    assert tables[0].name == "devices"
    assert {c.name for c in tables[0].columns} == {"external_id", "name"}


@pytest.mark.asyncio
async def test_te_probe_current_tables_mongo_missing_collection() -> None:
    source = _source(
        name="mongo-src",
        meta={
            "connector": "mongo",
            "mongo": {
                "host": "localhost",
                "database": "mes",
                "collection": "devices",
                "password": "",
                "password_env": "MES_MONGO_PASSWORD",
            },
        },
    )

    def _boom(**kwargs: object) -> dict[str, object]:
        raise ValidationAppError(
            "Collection not found",
            detail={"collection": kwargs.get("collection")},
        )

    with (
        patch(
            "app.services.structured.connectors.mongo.resolve_mongo_password",
            return_value="",
        ),
        patch(
            "app.services.structured.connectors.mongo.probe_mongo_collection",
            side_effect=_boom,
        ),
    ):
        tables = await probe_current_tables(source, ["devices"])
    assert tables[0].columns == []


@pytest.mark.asyncio
async def test_te_probe_current_tables_mongo_fields() -> None:
    source = _source(
        name="mongo-src2",
        meta={
            "connector": "mongo",
            "mongo": {
                "host": "localhost",
                "database": "mes",
                "collection": "devices",
                "password": "x",
                "password_env": "MES_MONGO_PASSWORD",
            },
        },
    )

    with (
        patch(
            "app.services.structured.connectors.mongo.resolve_mongo_password",
            return_value="x",
        ),
        patch(
            "app.services.structured.connectors.mongo.probe_mongo_collection",
            return_value={
                "columns": [
                    {"name": "_id", "type": "objectId", "nullable": "NO"},
                    {"name": "external_id", "type": "string", "nullable": "NO"},
                ]
            },
        ),
    ):
        tables = await probe_current_tables(source, ["devices"])
    assert {c.name for c in tables[0].columns} == {"_id", "external_id"}
