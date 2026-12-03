"""Schema drift detection + mapping impact (P0)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.identity import User
from app.models.semantic import (
    SemanticAttribute,
    SemanticEntity,
    SemanticItemStatus,
    SemanticMapping,
    SemanticMetric,
    SemanticMetricDependency,
    SemanticModelStatus,
    SemanticModelVersion,
    SemanticSchemaSnapshot,
)
from app.models.structured import StructuredSource
from app.schemas.semantic import (
    SchemaColumnSnapshot,
    SchemaDriftAffectedMapping,
    SchemaDriftChange,
    SchemaDriftCheckIn,
    SchemaDriftCheckOut,
    SchemaDriftRemapSuggestion,
    SchemaDriftSummary,
    SchemaTableSnapshot,
)
from app.services.curation.notifications import NotificationKind, notify
from app.services.ontology_studio.remap_suggest import suggest_remap_for_missing
from app.services.ontology_studio.schema_probe import connector_probeable, probe_current_tables

_APPROVED = SemanticItemStatus.APPROVED.value
_STALE = SemanticItemStatus.STALE.value
_INVALID = SemanticItemStatus.INVALID.value
_ACTIVE_MAP = {_APPROVED, _STALE, _INVALID}

_STRING = "string"
_INTEGER = "integer"
_NUMBER = "number"
_BOOLEAN = "boolean"
_DATETIME = "datetime"
_OTHER = "other"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_type(raw: str | None) -> tuple[str, int | None]:
    """Return (family, length) for compatibility checks."""
    if not raw:
        return _OTHER, None
    text = str(raw).strip().lower()
    length = None
    m = re.search(r"\((\d+)\)", text)
    if m:
        length = int(m.group(1))
    # Strip length/precision so multi-word PG types normalize correctly
    # (e.g. "character varying(64)" must not become family "other").
    bare = re.sub(r"\([^)]*\)", "", text).strip()
    bare = re.sub(r"\s+", " ", bare)
    if bare in {
        "char",
        "character",
        "varchar",
        "character varying",
        "nvarchar",
        "nchar",
        "national char",
        "national character",
        "national character varying",
        "text",
        "tinytext",
        "mediumtext",
        "longtext",
        "clob",
        "string",
        "bpchar",
        "name",
    }:
        return _STRING, length
    if bare in {
        "int",
        "integer",
        "bigint",
        "smallint",
        "tinyint",
        "mediumint",
        "int2",
        "int4",
        "int8",
        "serial",
        "bigserial",
    }:
        return _INTEGER, length
    if bare in {
        "decimal",
        "numeric",
        "float",
        "double",
        "double precision",
        "real",
        "number",
        "money",
        "float4",
        "float8",
    }:
        return _NUMBER, length
    if bare in {"bool", "boolean", "bit"}:
        return _BOOLEAN, None
    if bare in {
        "date",
        "datetime",
        "timestamp",
        "timestamptz",
        "timestamp without time zone",
        "timestamp with time zone",
        "time",
        "timetz",
        "time without time zone",
        "time with time zone",
        "datetime2",
    }:
        return _DATETIME, None
    # Fallback: first token (legacy single-word dialects)
    base = re.split(r"[\s(]", text, maxsplit=1)[0]
    if base in {"char", "varchar", "nvarchar", "nchar", "text", "string", "clob"}:
        return _STRING, length
    if base in {"int", "integer", "bigint", "smallint", "tinyint", "mediumint"}:
        return _INTEGER, length
    if base in {"decimal", "numeric", "float", "double", "real", "number", "money"}:
        return _NUMBER, length
    if base in {"bool", "boolean", "bit"}:
        return _BOOLEAN, None
    if base in {"date", "datetime", "timestamp", "time", "timestamptz", "datetime2"}:
        return _DATETIME, None
    return _OTHER, length


def type_change_severity(
    previous: str | None, current: str | None
) -> tuple[str, str]:
    """Return (severity, reason). severity: invalid | stale | info."""
    if not previous or not current:
        return "stale", "type present on one side only; treat as warning"
    pf, pl = normalize_type(previous)
    cf, cl = normalize_type(current)
    if pf != cf:
        return (
            "invalid",
            f"incompatible type family {pf} → {cf}",
        )
    if previous.strip().lower() == current.strip().lower():
        return "info", "unchanged"
    # Dialect aliases with identical length (varchar ↔ character varying)
    if pf == _STRING and pl is not None and cl is not None and pl == cl:
        return "info", f"equivalent string type {previous} → {current}"
    if pf == _STRING and pl is not None and cl is not None and cl > pl:
        return "stale", f"compatible string widen {previous} → {current}"
    if pf == _STRING and pl is not None and cl is not None and cl < pl:
        return "invalid", f"string narrowed {previous} → {current}"
    # PG/MySQL probes often omit numeric precision (numeric(18,2) → numeric).
    # Note: length parser only sees the first \(digits\) group, so "(18,2)" yields
    # no length — detect by presence of parentheses instead.
    prev_prec = "(" in previous
    curr_prec = "(" in current
    if pf == _NUMBER and prev_prec and not curr_prec:
        return "info", f"numeric precision omitted by probe {previous} → {current}"
    if pf == _NUMBER and (not prev_prec) and curr_prec:
        return "stale", f"numeric precision appeared {previous} → {current}"
    # same family, unclear length — warn
    return "stale", f"same family type change {previous} → {current}"


def _col_map(columns: list[SchemaColumnSnapshot]) -> dict[str, SchemaColumnSnapshot]:
    out: dict[str, SchemaColumnSnapshot] = {}
    for c in columns:
        name = c.name.strip()
        if name and name not in out:
            out[name] = c
    return out


async def list_sources_for_org(
    session: AsyncSession, *, org_id: str
) -> list[dict[str, Any]]:
    rows = list(
        await session.scalars(
            select(StructuredSource)
            .where(StructuredSource.org_id == org_id)
            .order_by(StructuredSource.name)
        )
    )
    return [
        {
            "id": s.id,
            "name": s.name,
            "type": s.type,
            "enabled": bool(s.enabled),
            "probeable": connector_probeable(dict(s.meta or {})),
        }
        for s in rows
    ]


async def list_probeable_drift_targets(
    session: AsyncSession,
) -> list[tuple[str, str]]:
    """Return (org_id, source_id) pairs with active published mappings + SQL connector."""
    versions = list(
        await session.scalars(
            select(SemanticModelVersion).where(
                SemanticModelVersion.status == SemanticModelStatus.PUBLISHED.value,
                SemanticModelVersion.is_active.is_(True),
            )
        )
    )
    if not versions:
        return []
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for ver in versions:
        maps = list(
            await session.scalars(
                select(SemanticMapping).where(
                    SemanticMapping.org_id == ver.org_id,
                    SemanticMapping.version_id == ver.id,
                    SemanticMapping.status.in_(tuple(_ACTIVE_MAP)),
                )
            )
        )
        source_ids = {m.source_id for m in maps if m.source_id}
        if not source_ids:
            continue
        sources = list(
            await session.scalars(
                select(StructuredSource).where(
                    StructuredSource.org_id == ver.org_id,
                    StructuredSource.id.in_(tuple(source_ids)),
                    StructuredSource.enabled.is_(True),
                )
            )
        )
        for src in sources:
            if not connector_probeable(dict(src.meta or {})):
                continue
            key = (ver.org_id, src.id)
            if key in seen:
                continue
            seen.add(key)
            out.append(key)
    return out


async def _resolve_notify_user_ids(
    session: AsyncSession,
    *,
    org_id: str,
    candidates: list[str | None],
) -> list[str]:
    ids = [c.strip() for c in candidates if c and str(c).strip()]
    if not ids:
        return []
    rows = list(
        await session.scalars(
            select(User.id).where(User.org_id == org_id, User.id.in_(tuple(dict.fromkeys(ids))))
        )
    )
    return [str(r) for r in rows]


class SchemaDriftService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        org_id: str,
        actor_id: str | None = None,
    ) -> None:
        self.session = session
        self.org_id = org_id
        self.actor_id = actor_id

    async def _active_published(self) -> SemanticModelVersion:
        row = await self.session.scalar(
            select(SemanticModelVersion).where(
                SemanticModelVersion.org_id == self.org_id,
                SemanticModelVersion.status == SemanticModelStatus.PUBLISHED.value,
                SemanticModelVersion.is_active.is_(True),
            )
        )
        if row is None:
            raise NotFoundError("Published semantic model version not found")
        return row

    async def check(self, data: SchemaDriftCheckIn) -> SchemaDriftCheckOut:
        source = await self.session.scalar(
            select(StructuredSource).where(
                StructuredSource.org_id == self.org_id,
                StructuredSource.id == data.source_id,
            )
        )
        if source is None:
            raise NotFoundError("Structured source not found")

        version = await self._active_published()
        maps = list(
            await self.session.scalars(
                select(SemanticMapping).where(
                    SemanticMapping.org_id == self.org_id,
                    SemanticMapping.version_id == version.id,
                    SemanticMapping.source_id == data.source_id,
                    SemanticMapping.status.in_(tuple(_ACTIVE_MAP)),
                )
            )
        )
        if data.table_name:
            tfilter = data.table_name.strip()
            maps = [m for m in maps if m.table_name == tfilter]

        # current schema by table: injected → live probe → latest stored snapshot
        current_tables = list(data.current_tables or [])
        schema_source = "injected" if current_tables else "probe"
        if not current_tables:
            map_tables = sorted({m.table_name for m in maps})
            if data.table_name:
                map_tables = [data.table_name.strip()]
            try:
                current_tables = await probe_current_tables(source, map_tables)
            except ValidationAppError as exc:
                snapshot_tables = await self._latest_snapshot_tables(
                    source_id=data.source_id, table_names=map_tables
                )
                if not snapshot_tables:
                    raise ValidationAppError(
                        "Schema probe unavailable",
                        detail={
                            "code": "probe_unavailable",
                            "hint": (
                                "Pass current_tables, configure a SQL connector, "
                                "or run a drift check that stores a schema snapshot first"
                            ),
                            "error": str(exc),
                        },
                    ) from exc
                current_tables = snapshot_tables
                schema_source = "snapshot"

        current_by_table: dict[str, dict[str, SchemaColumnSnapshot]] = {}
        for table in current_tables:
            current_by_table[table.name.strip()] = _col_map(list(table.columns))

        tables = sorted({m.table_name for m in maps} | set(current_by_table.keys()))
        if data.table_name:
            tables = [data.table_name.strip()]

        changes: list[SchemaDriftChange] = []
        # mapping_id -> (new_status, reason)
        impact: dict[str, tuple[str, str]] = {}

        for table in tables:
            table_maps = [m for m in maps if m.table_name == table]
            current = current_by_table.get(table, {})
            expected_cols = {m.column_name: m for m in table_maps}

            # missing + type_changed from mapping side
            for col_name, sample_map in expected_cols.items():
                affected_ids = [m.id for m in table_maps if m.column_name == col_name]
                cur = current.get(col_name)
                if cur is None:
                    changes.append(
                        SchemaDriftChange(
                            change_type="missing_column",
                            source_id=data.source_id,
                            source_name=source.name,
                            table_name=table,
                            column_name=col_name,
                            previous_type=sample_map.column_data_type,
                            current_type=None,
                            severity="invalid",
                            affected_mapping_ids=affected_ids,
                            reason=f"source column {col_name} is missing",
                        )
                    )
                    for mid in affected_ids:
                        impact[mid] = (
                            _INVALID,
                            f"mapping invalid because source column {col_name} is missing",
                        )
                    continue

                prev_type = sample_map.column_data_type
                cur_type = cur.data_type
                if prev_type and cur_type and prev_type.strip().lower() != cur_type.strip().lower():
                    severity, reason = type_change_severity(prev_type, cur_type)
                    if severity == "info":
                        continue
                    changes.append(
                        SchemaDriftChange(
                            change_type="type_changed",
                            source_id=data.source_id,
                            source_name=source.name,
                            table_name=table,
                            column_name=col_name,
                            previous_type=prev_type,
                            current_type=cur_type,
                            severity=severity,
                            affected_mapping_ids=affected_ids,
                            reason=reason,
                        )
                    )
                    for mid in affected_ids:
                        # invalid wins over stale
                        if impact.get(mid, ("", ""))[0] == _INVALID:
                            continue
                        if severity == "invalid":
                            impact[mid] = (_INVALID, reason)
                        else:
                            impact[mid] = (_STALE, reason)

            # new columns
            for col_name, cur in current.items():
                if col_name in expected_cols:
                    continue
                changes.append(
                    SchemaDriftChange(
                        change_type="new_column",
                        source_id=data.source_id,
                        source_name=source.name,
                        table_name=table,
                        column_name=col_name,
                        previous_type=None,
                        current_type=cur.data_type,
                        severity="info",
                        affected_mapping_ids=[],
                        reason="new column does not affect existing mappings",
                    )
                )

            # persist snapshot
            max_ver = await self.session.scalar(
                select(func.max(SemanticSchemaSnapshot.snapshot_version)).where(
                    SemanticSchemaSnapshot.org_id == self.org_id,
                    SemanticSchemaSnapshot.source_id == data.source_id,
                    SemanticSchemaSnapshot.table_name == table,
                )
            )
            snap = SemanticSchemaSnapshot(
                org_id=self.org_id,
                source_id=data.source_id,
                table_name=table,
                columns=[
                    {
                        "name": c.name,
                        "data_type": c.data_type,
                        "nullable": c.nullable,
                    }
                    for c in current.values()
                ],
                captured_at=_utcnow(),
                snapshot_version=int(max_ver or 0) + 1,
                created_by=self.actor_id,
            )
            self.session.add(snap)

        # apply impact to mappings (status only; never rewrite column)
        affected_out: list[SchemaDriftAffectedMapping] = []
        map_by_id = {m.id: m for m in maps}
        attrs = {
            a.id: a
            for a in await self.session.scalars(
                select(SemanticAttribute).where(
                    SemanticAttribute.org_id == self.org_id,
                    SemanticAttribute.version_id == version.id,
                )
            )
        }
        # metrics depending on attrs
        metrics = list(
            await self.session.scalars(
                select(SemanticMetric).where(
                    SemanticMetric.org_id == self.org_id,
                    SemanticMetric.version_id == version.id,
                    SemanticMetric.status == _APPROVED,
                )
            )
        )
        deps = list(
            await self.session.scalars(
                select(SemanticMetricDependency).where(
                    SemanticMetricDependency.org_id == self.org_id,
                    SemanticMetricDependency.version_id == version.id,
                    SemanticMetricDependency.dep_kind == "attribute",
                )
            )
        )
        metric_by_attr: dict[str, list[str]] = {}
        for d in deps:
            m = next((x for x in metrics if x.id == d.metric_id), None)
            if m:
                metric_by_attr.setdefault(d.ref_id, []).append(m.code)

        for mid, (new_status, reason) in impact.items():
            row = map_by_id.get(mid)
            if row is None:
                continue
            prev = row.status
            row.status = new_status
            row.drift_reason = reason[:512]
            attr = attrs.get(row.attribute_id)
            affected_out.append(
                SchemaDriftAffectedMapping(
                    mapping_id=row.id,
                    attribute_id=row.attribute_id,
                    attribute_name=attr.name if attr else None,
                    table_name=row.table_name,
                    column_name=row.column_name,
                    previous_status=prev,
                    status=new_status,
                    reason=reason,
                    metric_codes=sorted(set(metric_by_attr.get(row.attribute_id, []))),
                )
            )

        # Heal invalid/stale → approved when column is present again and compatible.
        healed_out: list[SchemaDriftAffectedMapping] = []
        for m in maps:
            if m.id in impact:
                continue
            if m.status == _APPROVED:
                m.drift_reason = None
                continue
            if m.status not in {_INVALID, _STALE}:
                continue
            cur = current_by_table.get(m.table_name, {}).get(m.column_name)
            if cur is None:
                continue
            if m.column_data_type and cur.data_type:
                severity, reason = type_change_severity(
                    m.column_data_type, cur.data_type
                )
                if severity == "invalid":
                    continue
                if severity == "stale":
                    prev = m.status
                    m.status = _STALE
                    m.drift_reason = reason[:512]
                    if prev != _STALE:
                        attr = attrs.get(m.attribute_id)
                        affected_out.append(
                            SchemaDriftAffectedMapping(
                                mapping_id=m.id,
                                attribute_id=m.attribute_id,
                                attribute_name=attr.name if attr else None,
                                table_name=m.table_name,
                                column_name=m.column_name,
                                previous_status=prev,
                                status=_STALE,
                                reason=reason,
                                metric_codes=sorted(
                                    set(metric_by_attr.get(m.attribute_id, []))
                                ),
                            )
                        )
                    continue
            prev = m.status
            m.status = _APPROVED
            m.drift_reason = None
            attr = attrs.get(m.attribute_id)
            healed_out.append(
                SchemaDriftAffectedMapping(
                    mapping_id=m.id,
                    attribute_id=m.attribute_id,
                    attribute_name=attr.name if attr else None,
                    table_name=m.table_name,
                    column_name=m.column_name,
                    previous_status=prev,
                    status=_APPROVED,
                    reason="source column present again; mapping restored to approved",
                    metric_codes=sorted(set(metric_by_attr.get(m.attribute_id, []))),
                )
            )

        await self.session.flush()

        summary = SchemaDriftSummary(
            missing_columns=sum(1 for c in changes if c.change_type == "missing_column"),
            type_changed=sum(1 for c in changes if c.change_type == "type_changed"),
            new_columns=sum(1 for c in changes if c.change_type == "new_column"),
            affected_mappings=len(affected_out),
            healed_mappings=len(healed_out),
        )
        status = "clean"
        if any(c.change_type != "new_column" for c in changes) or affected_out:
            status = "drift_detected"
        elif any(c.change_type == "new_column" for c in changes):
            status = "drift_detected"

        await self._notify_invalid(
            version=version,
            source=source,
            affected=affected_out,
        )

        remap_suggestions = self._build_remap_suggestions(
            changes=changes,
            maps=maps,
            attrs=attrs,
            current_by_table=current_by_table,
        )

        return SchemaDriftCheckOut(
            status=status,
            source_id=data.source_id,
            source_name=source.name,
            version_id=version.id,
            summary=summary,
            changes=changes,
            affected_mappings=affected_out,
            healed_mappings=healed_out,
            remap_suggestions=remap_suggestions,
            schema_source=schema_source,
        )

    async def _latest_snapshot_tables(
        self, *, source_id: str, table_names: list[str]
    ) -> list[SchemaTableSnapshot]:
        """Load newest SemanticSchemaSnapshot per table when live probe is unavailable."""
        out: list[SchemaTableSnapshot] = []
        for table in table_names:
            row = await self.session.scalar(
                select(SemanticSchemaSnapshot)
                .where(
                    SemanticSchemaSnapshot.org_id == self.org_id,
                    SemanticSchemaSnapshot.source_id == source_id,
                    SemanticSchemaSnapshot.table_name == table,
                )
                .order_by(
                    SemanticSchemaSnapshot.snapshot_version.desc(),
                    SemanticSchemaSnapshot.captured_at.desc(),
                )
                .limit(1)
            )
            if row is None:
                continue
            cols: list[SchemaColumnSnapshot] = []
            for raw in list(row.columns or []):
                if not isinstance(raw, dict):
                    continue
                name = str(raw.get("name") or "").strip()
                if not name:
                    continue
                cols.append(
                    SchemaColumnSnapshot(
                        name=name,
                        data_type=(
                            str(raw["data_type"])
                            if raw.get("data_type") is not None
                            else None
                        ),
                        nullable=(
                            bool(raw["nullable"])
                            if raw.get("nullable") is not None
                            else None
                        ),
                    )
                )
            out.append(SchemaTableSnapshot(name=table, columns=cols))
        return out

    def _build_remap_suggestions(
        self,
        *,
        changes: list[SchemaDriftChange],
        maps: list[SemanticMapping],
        attrs: dict[str, SemanticAttribute],
        current_by_table: dict[str, dict[str, SchemaColumnSnapshot]],
    ) -> list[SchemaDriftRemapSuggestion]:
        out: list[SchemaDriftRemapSuggestion] = []
        mapped_by_table: dict[str, set[str]] = {}
        for m in maps:
            mapped_by_table.setdefault(m.table_name, set()).add(m.column_name)
        map_by_id = {m.id: m for m in maps}
        for ch in changes:
            if ch.change_type != "missing_column":
                continue
            current_cols = list(current_by_table.get(ch.table_name, {}).values())
            if not current_cols:
                continue
            for mid in ch.affected_mapping_ids:
                row = map_by_id.get(mid)
                if row is None:
                    continue
                attr = attrs.get(row.attribute_id)
                sug = suggest_remap_for_missing(
                    mapping_id=row.id,
                    attribute_id=row.attribute_id,
                    attribute_name=attr.name if attr else None,
                    table_name=row.table_name,
                    old_column=row.column_name,
                    old_type=row.column_data_type,
                    candidate_columns=current_cols,
                    mapped_columns=mapped_by_table.get(row.table_name, set())
                    - {row.column_name},
                )
                if sug is not None:
                    out.append(sug)
        return out

    async def _notify_invalid(
        self,
        *,
        version: SemanticModelVersion,
        source: StructuredSource,
        affected: list[SchemaDriftAffectedMapping],
    ) -> int:
        """In-app notify on invalid + type-stale mappings; dedupe per mapping/day."""
        targets = [
            a for a in affected if a.status in {_INVALID, _STALE}
        ]
        if not targets:
            return 0

        attr_ids = {a.attribute_id for a in targets}
        attrs = {
            a.id: a
            for a in await self.session.scalars(
                select(SemanticAttribute).where(
                    SemanticAttribute.org_id == self.org_id,
                    SemanticAttribute.id.in_(tuple(attr_ids)),
                )
            )
        }
        entity_ids = {a.entity_id for a in attrs.values() if a.entity_id}
        entities: dict[str, SemanticEntity] = {}
        if entity_ids:
            entities = {
                e.id: e
                for e in await self.session.scalars(
                    select(SemanticEntity).where(
                        SemanticEntity.org_id == self.org_id,
                        SemanticEntity.id.in_(tuple(entity_ids)),
                    )
                )
            }

        day = _utcnow().strftime("%Y-%m-%d")
        created = 0
        for item in targets:
            attr = attrs.get(item.attribute_id)
            ent = entities.get(attr.entity_id) if attr else None
            candidates: list[str | None] = [version.created_by, self.actor_id]
            if ent is not None:
                candidates.append(ent.created_by)
                candidates.extend(str(o) for o in (ent.owners or []) if o)
            if attr is not None:
                candidates.append(attr.created_by)
            user_ids = await _resolve_notify_user_ids(
                self.session, org_id=self.org_id, candidates=candidates
            )
            if not user_ids:
                continue
            is_invalid = item.status == _INVALID
            kind = (
                NotificationKind.SCHEMA_DRIFT_INVALID
                if is_invalid
                else NotificationKind.SCHEMA_DRIFT_STALE
            )
            status_label = "已失效" if is_invalid else "已陈旧"
            title = (
                f"Schema 漂移：{item.table_name}.{item.column_name} {status_label}"
            )
            body = (
                item.reason
                or (
                    "发布映射在漂移检测后被标记为失效"
                    if is_invalid
                    else "发布映射在漂移检测后被标记为陈旧（仍可执行，带 warning）"
                )
            )
            dedupe_prefix = (
                "schema_drift_invalid" if is_invalid else "schema_drift_stale"
            )
            n = await notify(
                self.session,
                self.org_id,
                user_ids,
                kind=kind,
                title=title,
                body=body,
                resource_type="structured_source",
                resource_id=source.id,
                link="/admin/ontology",
                dedupe_key=(
                    f"{dedupe_prefix}:{self.org_id}:{source.id}:"
                    f"{item.mapping_id}:{day}"
                ),
            )
            created += n
            if n > 0 and is_invalid:
                await self._fanout_webhook(
                    title=title, body=body, source_id=source.id
                )
        return created

    async def _fanout_webhook(
        self, *, title: str, body: str, source_id: str
    ) -> None:
        from app.core.config import get_settings
        from app.services.ontology_studio.drift_webhook import post_schema_drift_webhook

        settings = get_settings()
        url = (settings.schema_drift_webhook_url or "").strip()
        if not url:
            return
        await post_schema_drift_webhook(
            url=url,
            title=title,
            body=body,
            link="/admin/ontology",
            org_id=self.org_id,
            source_id=source_id,
            timeout_seconds=float(settings.schema_drift_webhook_timeout_seconds),
        )
