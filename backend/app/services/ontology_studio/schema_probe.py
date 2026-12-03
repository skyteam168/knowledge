"""Live schema probe for Drift Worker / auto current_tables."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any

from app.core.exceptions import ValidationAppError
from app.models.structured import StructuredSource
from app.schemas.semantic import SchemaColumnSnapshot, SchemaTableSnapshot
from app.services.structured.connectors.base import (
    StructuredConnectorConfig,
    parse_connector_config,
)

logger = logging.getLogger(__name__)

PROBEABLE = frozenset({"mysql", "postgres", "mssql", "mongo", "csv"})


def connector_probeable(meta: dict[str, Any] | None) -> bool:
    """True when source meta has a connector that can list columns/fields."""
    try:
        cfg = parse_connector_config(dict(meta or {}))
    except ValidationAppError:
        return False
    return cfg is not None and cfg.connector in PROBEABLE


def _cols_from_probe(raw_columns: list[dict[str, Any]]) -> list[SchemaColumnSnapshot]:
    out: list[SchemaColumnSnapshot] = []
    for c in raw_columns:
        name = str(c.get("name") or "").strip()
        if not name:
            continue
        typ = c.get("type")
        nullable = c.get("nullable")
        if isinstance(nullable, str):
            nullable = nullable.upper() in {"YES", "Y", "TRUE", "1"}
        elif nullable is not None:
            nullable = bool(nullable)
        out.append(
            SchemaColumnSnapshot(
                name=name,
                data_type=str(typ) if typ is not None else None,
                nullable=nullable,
            )
        )
    return out


async def _probe_one_table(
    cfg: StructuredConnectorConfig, table_name: str
) -> SchemaTableSnapshot:
    """Probe a single table; missing table → empty columns (all mappings missing)."""
    table = table_name.strip()
    try:
        if cfg.connector == "mysql" and cfg.mysql is not None:
            from app.services.structured.connectors.mysql import (
                probe_mysql_table,
                resolve_mysql_password,
            )

            mysql = cfg.mysql
            password = resolve_mysql_password(
                password=mysql.password, password_env=mysql.password_env
            )
            try:
                raw = await asyncio.to_thread(
                    probe_mysql_table,
                    host=mysql.host,
                    port=mysql.port,
                    user=mysql.user,
                    password=password,
                    database=mysql.database,
                    table=table,
                    charset=mysql.charset or "utf8mb4",
                    sample_limit=1,
                )
            except ValidationAppError as exc:
                if "Table not found" in str(exc):
                    return SchemaTableSnapshot(name=table, columns=[])
                raise
            return SchemaTableSnapshot(
                name=table, columns=_cols_from_probe(list(raw.get("columns") or []))
            )

        if cfg.connector == "postgres" and cfg.postgres is not None:
            from app.services.structured.connectors.postgres import (
                probe_postgres_table,
                resolve_postgres_password,
            )

            pg = cfg.postgres
            password = resolve_postgres_password(
                password=pg.password, password_env=pg.password_env
            )
            try:
                raw = await probe_postgres_table(
                    host=pg.host,
                    port=pg.port,
                    user=pg.user,
                    password=password,
                    database=pg.database,
                    table=table,
                    schema=pg.schema or "public",
                    sample_limit=1,
                )
            except ValidationAppError as exc:
                if "Table not found" in str(exc):
                    return SchemaTableSnapshot(name=table, columns=[])
                raise
            return SchemaTableSnapshot(
                name=table, columns=_cols_from_probe(list(raw.get("columns") or []))
            )

        if cfg.connector == "mssql" and cfg.mssql is not None:
            from app.services.structured.connectors.mssql import (
                probe_mssql_table,
                resolve_mssql_password,
            )

            ms = cfg.mssql
            password = resolve_mssql_password(
                password=ms.password, password_env=ms.password_env
            )
            try:
                raw = await asyncio.to_thread(
                    probe_mssql_table,
                    host=ms.host,
                    port=ms.port,
                    user=ms.user,
                    password=password,
                    database=ms.database,
                    table=table,
                    schema=ms.schema or "dbo",
                    sample_limit=1,
                )
            except ValidationAppError as exc:
                if "Table not found" in str(exc):
                    return SchemaTableSnapshot(name=table, columns=[])
                raise
            return SchemaTableSnapshot(
                name=table, columns=_cols_from_probe(list(raw.get("columns") or []))
            )

        if cfg.connector == "mongo" and cfg.mongo is not None:
            from app.services.structured.connectors.mongo import (
                probe_mongo_collection,
                resolve_mongo_password,
            )

            mongo = cfg.mongo
            # Mapping "table" name is treated as collection (fallback to config default).
            collection = table or mongo.collection
            password = resolve_mongo_password(
                password=mongo.password, password_env=mongo.password_env
            )
            try:
                raw = await asyncio.to_thread(
                    probe_mongo_collection,
                    host=mongo.host,
                    port=mongo.port,
                    user=mongo.user or "",
                    password=password,
                    database=mongo.database,
                    collection=collection,
                    auth_source=mongo.auth_source or "admin",
                    sample_limit=1,
                    connect_timeout=float(mongo.connect_timeout_seconds or 10),
                )
            except ValidationAppError as exc:
                if "Collection not found" in str(exc):
                    return SchemaTableSnapshot(name=collection, columns=[])
                raise
            return SchemaTableSnapshot(
                name=collection,
                columns=_cols_from_probe(list(raw.get("columns") or [])),
            )

        if cfg.connector == "csv" and cfg.csv is not None:
            from app.services.structured.connectors.csv import probe_csv_headers

            csv_cfg = cfg.csv
            path_by_kind = {
                "devices": csv_cfg.devices,
                "work_orders": csv_cfg.work_orders,
                "spare_parts": csv_cfg.spare_parts,
            }
            # Accept kind name or bare filename match.
            path = path_by_kind.get(table)
            if path is None:
                for candidate in path_by_kind.values():
                    if candidate and Path(candidate).name == table:
                        path = candidate
                        break
            if not path:
                return SchemaTableSnapshot(name=table, columns=[])
            try:
                raw = await asyncio.to_thread(probe_csv_headers, path)
            except ValidationAppError as exc:
                if "CSV file not found" in str(exc):
                    return SchemaTableSnapshot(name=table, columns=[])
                raise
            return SchemaTableSnapshot(
                name=table, columns=_cols_from_probe(list(raw.get("columns") or []))
            )
    except ValidationAppError:
        raise
    except Exception as exc:
        raise ValidationAppError(
            "Schema probe failed",
            detail={"connector": cfg.connector, "table": table, "error": str(exc)},
        ) from exc

    raise ValidationAppError(
        "Schema probe unavailable for connector",
        detail={"connector": cfg.connector, "code": "probe_unavailable"},
    )


async def probe_current_tables(
    source: StructuredSource, table_names: list[str]
) -> list[SchemaTableSnapshot]:
    """Build current_tables snapshots for the given mapping table names."""
    try:
        cfg = parse_connector_config(dict(source.meta or {}))
    except ValidationAppError as exc:
        raise ValidationAppError(
            "Schema probe unavailable",
            detail={"code": "probe_unavailable", "error": str(exc)},
        ) from exc
    if cfg is None or cfg.connector not in PROBEABLE:
        raise ValidationAppError(
            "Schema probe unavailable",
            detail={
                "code": "probe_unavailable",
                "hint": "Pass current_tables or configure mysql/postgres/mssql/mongo/csv connector",
                "connector": None if cfg is None else cfg.connector,
            },
        )

    tables = sorted({t.strip() for t in table_names if t and t.strip()})
    if not tables:
        return []
    out: list[SchemaTableSnapshot] = []
    for name in tables:
        out.append(await _probe_one_table(cfg, name))
    return out
