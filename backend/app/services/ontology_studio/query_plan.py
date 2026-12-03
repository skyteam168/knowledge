"""Controlled Query Plan: plan + execute published Metrics (mirror + federated MVP)."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationAppError
from app.core.metrics import (
    ONTOLOGY_QUERY,
    ONTOLOGY_QUERY_LATENCY,
    ONTOLOGY_QUERY_ROWS,
)
from app.models.semantic import (
    SemanticAttribute,
    SemanticEntity,
    SemanticItemStatus,
    SemanticMapping,
    SemanticMetric,
    SemanticMetricDependency,
    SemanticMetricTimeGrain,
)  # SemanticItemStatus used for approved/stale/invalid mapping gate
from app.models.structured import StructuredRecord, StructuredSource
from app.schemas.semantic import (
    OpenExecutePlanIn,
    OpenExecutePlanOut,
    OpenListMappingsOut,
    OpenMappingListItem,
    OpenPlanOperand,
    OpenPlanQueryIn,
    OpenPlanQueryOut,
    OpenPlanSqlPreviewOut,
    OpenPlanSqlStatement,
    OpenQueryPlanGroupRow,
    OpenQueryPlanLineage,
)
from app.services.authz import CurrentUser
from app.services.ontology_studio.query_federated import (
    ACL_IN_LIMIT,
    FederatedAclFallback,
    compile_federated_statements,
    execute_federated,
    execute_federated_multi,
    federated_eligible,
    has_scope_filter,
    is_multi_source_plan,
    scope_filter_keys,
)
from app.services.structured.connectors.base import parse_connector_config
from app.services.structured.access import StructuredAccess

_EXEC_MODES = frozenset({"auto", "mirror", "federated"})

_APPROVED = SemanticItemStatus.APPROVED.value
_GRAINS = {g.value for g in SemanticMetricTimeGrain}
_DEFAULT_MAX_ROWS = 5000
_DEFAULT_TIMEOUT_MS = 10_000

_GROUP_ATTR_CANDIDATES: dict[str, tuple[str, ...]] = {
    "factory": ("factory_external_id", "factory_id", "Factory"),
    "workshop": ("workshop_external_id", "workshop_id", "area_external_id", "Workshop"),
    "productionline": (
        "line_external_id",
        "production_line_external_id",
        "ProductionLine",
    ),
    "product": ("product_sku", "product_external_id", "sku", "Product"),
}


def _norm_group_key(alias: str | None, local_name: str | None) -> str:
    return (alias or local_name or "").strip().lower().replace("_", "").replace(" ", "")


def _attr_keys(
    *,
    attr_name: str,
    column_name: str | None,
    alias: str | None,
) -> list[str]:
    keys: list[str] = []
    for k in (attr_name, alias, column_name, f"col_{column_name}" if column_name else None):
        if k and k not in keys:
            keys.append(k)
    return keys


def _to_float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _extract_attr(attrs: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in attrs and attrs[key] is not None:
            return attrs[key]
    return None


def _group_value(
    row: StructuredRecord,
    *,
    alias: str | None,
    local_name: str | None,
    object_type: str | None,
) -> str | None:
    attrs = dict(row.attrs or {})
    key = _norm_group_key(alias, local_name)
    for candidate in _GROUP_ATTR_CANDIDATES.get(key, ()):
        val = attrs.get(candidate)
        if val is not None and str(val).strip():
            return str(val).strip()
    # parent denorm
    if object_type and row.parent_object_type == object_type and row.parent_external_id:
        return row.parent_external_id
    if local_name and row.parent_object_type == local_name.lower() and row.parent_external_id:
        return row.parent_external_id
    # last resort: exact attr by local_name / alias
    for k in (alias, local_name, f"{(local_name or '').lower()}_external_id"):
        if not k:
            continue
        val = attrs.get(k)
        if val is not None and str(val).strip():
            return str(val).strip()
    return None


def _parse_dt(raw: Any) -> datetime | None:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw
    text = str(raw).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _aggregate(values: list[float], how: str) -> float | None:
    if not values:
        return None
    how_n = (how or "sum").lower()
    if how_n == "sum":
        return float(sum(values))
    if how_n == "avg":
        return float(sum(values) / len(values))
    if how_n == "count":
        return float(len(values))
    if how_n == "min":
        return float(min(values))
    if how_n == "max":
        return float(max(values))
    raise ValidationAppError(f"Unsupported aggregation: {how}")


async def list_mappings(
    session: AsyncSession,
    *,
    org_id: str,
    version_id: str,
    metric_code: str | None = None,
    object_type: str | None = None,
) -> OpenListMappingsOut:
    attrs = {
        a.id: a
        for a in await session.scalars(
            select(SemanticAttribute).where(
                SemanticAttribute.org_id == org_id,
                SemanticAttribute.version_id == version_id,
            )
        )
    }
    entities = {
        e.id: e
        for e in await session.scalars(
            select(SemanticEntity).where(
                SemanticEntity.org_id == org_id,
                SemanticEntity.version_id == version_id,
            )
        )
    }
    mappings = list(
        await session.scalars(
            select(SemanticMapping).where(
                SemanticMapping.org_id == org_id,
                SemanticMapping.version_id == version_id,
                SemanticMapping.status.in_(
                    (
                        _APPROVED,
                        SemanticItemStatus.STALE.value,
                        SemanticItemStatus.INVALID.value,
                    )
                ),
            )
        )
    )
    attr_filter: set[str] | None = None
    if metric_code:
        metric = await session.scalar(
            select(SemanticMetric).where(
                SemanticMetric.org_id == org_id,
                SemanticMetric.version_id == version_id,
                SemanticMetric.code == metric_code.strip().lower(),
                SemanticMetric.status == _APPROVED,
            )
        )
        if metric is None:
            return OpenListMappingsOut(items=[], version_id=version_id)
        deps = list(
            await session.scalars(
                select(SemanticMetricDependency).where(
                    SemanticMetricDependency.org_id == org_id,
                    SemanticMetricDependency.metric_id == metric.id,
                    SemanticMetricDependency.dep_kind == "attribute",
                )
            )
        )
        attr_filter = {d.ref_id for d in deps}
        if isinstance(metric.numerator, dict) and metric.numerator.get("attribute_id"):
            attr_filter.add(str(metric.numerator["attribute_id"]))
        if isinstance(metric.denominator, dict) and metric.denominator.get("attribute_id"):
            attr_filter.add(str(metric.denominator["attribute_id"]))
        if metric.time_dimension_attribute_id:
            attr_filter.add(metric.time_dimension_attribute_id)

    sources = {
        s.id: s
        for s in await session.scalars(
            select(StructuredSource).where(StructuredSource.org_id == org_id)
        )
    }

    items: list[OpenMappingListItem] = []
    for m in mappings:
        attr = attrs.get(m.attribute_id)
        if attr is None:
            continue
        if attr_filter is not None and attr.id not in attr_filter:
            continue
        ent = entities.get(attr.entity_id)
        ot = (ent.object_type if ent else None) or None
        if object_type and (ot or "").lower() != object_type.strip().lower():
            continue
        src = sources.get(m.source_id) if m.source_id else None
        items.append(
            OpenMappingListItem(
                mapping_id=m.id,
                attribute_id=attr.id,
                attribute_name=attr.name,
                attribute_label=attr.label,
                entity_id=attr.entity_id,
                entity_local_name=ent.local_name if ent else None,
                object_type=ot,
                source_id=m.source_id,
                source_name=src.name if src else None,
                table_name=m.table_name,
                column_name=m.column_name,
                source_of_truth=bool(m.source_of_truth),
            )
        )
    items.sort(key=lambda x: (x.object_type or "", x.attribute_name, x.table_name))
    return OpenListMappingsOut(items=items, version_id=version_id)


class QueryPlanService:
    """Build and execute controlled metric plans against the structured mirror."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        org_id: str,
        user: CurrentUser,
        access: StructuredAccess | None = None,
        max_rows: int = _DEFAULT_MAX_ROWS,
        timeout_ms: int = _DEFAULT_TIMEOUT_MS,
    ) -> None:
        self.session = session
        self.org_id = org_id
        self.user = user
        self.access = access or StructuredAccess(session)
        self.max_rows = max(1, min(int(max_rows), 20_000))
        self.timeout_ms = max(100, int(timeout_ms))
        self._federated_runner = None  # tests may inject

    async def _active_version(self):
        from app.models.semantic import SemanticModelStatus, SemanticModelVersion

        return await self.session.scalar(
            select(SemanticModelVersion).where(
                SemanticModelVersion.org_id == self.org_id,
                SemanticModelVersion.status == SemanticModelStatus.PUBLISHED.value,
                SemanticModelVersion.is_active.is_(True),
            )
        )

    async def _get_metric(
        self, version_id: str, *, metric_id: str | None, code: str | None
    ) -> SemanticMetric:
        rows = list(
            await self.session.scalars(
                select(SemanticMetric).where(
                    SemanticMetric.org_id == self.org_id,
                    SemanticMetric.version_id == version_id,
                    SemanticMetric.status == _APPROVED,
                )
            )
        )
        row = None
        if metric_id:
            row = next((m for m in rows if m.id == metric_id), None)
        elif code:
            code_n = code.strip().lower()
            row = next((m for m in rows if m.code == code_n), None)
        else:
            raise ValidationAppError("metric_id or code is required")
        if row is None:
            raise NotFoundError("Published metric not found")
        return row

    async def plan(self, data: OpenPlanQueryIn) -> OpenPlanQueryOut:
        version = await self._active_version()
        if version is None:
            raise NotFoundError("Published semantic model version not found")
        metric = await self._get_metric(
            version.id, metric_id=data.metric_id, code=data.code
        )

        grain = (data.time_grain or metric.default_time_grain or "day").strip().lower()
        supported = {
            str(g).strip().lower() for g in (metric.supported_time_grains or [])
        } or {metric.default_time_grain}
        if grain not in _GRAINS or grain not in supported:
            raise ValidationAppError(
                "Unsupported time_grain for metric",
                detail={"time_grain": grain, "supported": sorted(supported)},
            )

        filters = dict(data.filters or {})
        for req in metric.required_filters or []:
            key = str(req).strip()
            if not key:
                continue
            if key not in filters or filters[key] in (None, ""):
                raise ValidationAppError(
                    "Missing required filter",
                    detail={"filter": key, "metric_code": metric.code},
                )
        # drop filters not allowed (if allow-list present)
        allowed = [str(x).strip() for x in (metric.allowed_filters or []) if str(x).strip()]
        if allowed:
            bad = [k for k in filters if k not in allowed]
            if bad:
                raise ValidationAppError(
                    "Filter not allowed for metric",
                    detail={"filters": bad, "allowed": allowed},
                )

        group_aliases = [
            str(g).strip() for g in (data.group_by or []) if str(g).strip()
        ]
        deps = list(
            await self.session.scalars(
                select(SemanticMetricDependency).where(
                    SemanticMetricDependency.org_id == self.org_id,
                    SemanticMetricDependency.metric_id == metric.id,
                )
            )
        )
        group_deps = [d for d in deps if d.role == "group"]
        if group_aliases:
            known = {
                (d.alias or "").strip()
                for d in group_deps
                if d.alias
            }
            # also allow entity local_name resolution later
            for g in group_aliases:
                if g not in known and not any(
                    _norm_group_key(g, None) == _norm_group_key(d.alias, None)
                    for d in group_deps
                ):
                    # soft: still allow if matches group dep alias case-insensitively
                    if not any(
                        (d.alias or "").lower() == g.lower() for d in group_deps
                    ):
                        raise ValidationAppError(
                            "group_by dimension not declared on metric",
                            detail={"group_by": g, "allowed": sorted(known)},
                        )

        attrs = {
            a.id: a
            for a in await self.session.scalars(
                select(SemanticAttribute).where(
                    SemanticAttribute.org_id == self.org_id,
                    SemanticAttribute.version_id == version.id,
                )
            )
        }
        entities = {
            e.id: e
            for e in await self.session.scalars(
                select(SemanticEntity).where(
                    SemanticEntity.org_id == self.org_id,
                    SemanticEntity.version_id == version.id,
                )
            )
        }
        _STALE = SemanticItemStatus.STALE.value
        _INVALID = SemanticItemStatus.INVALID.value
        mappings = list(
            await self.session.scalars(
                select(SemanticMapping).where(
                    SemanticMapping.org_id == self.org_id,
                    SemanticMapping.version_id == version.id,
                    SemanticMapping.status.in_(
                        (_APPROVED, _STALE, _INVALID)
                    ),
                )
            )
        )
        maps_by_attr: dict[str, list[SemanticMapping]] = {}
        for m in mappings:
            maps_by_attr.setdefault(m.attribute_id, []).append(m)
        sources = {
            s.id: s
            for s in await self.session.scalars(
                select(StructuredSource).where(StructuredSource.org_id == self.org_id)
            )
        }
        plan_warnings: list[dict[str, Any]] = []

        # Required/used filters must resolve via approved|stale mappings.
        # Invalid-only mappings used to drop WHERE silently in federated SQL.
        for fkey in filters:
            related: list[SemanticMapping] = []
            related_attr_name: str | None = None
            for attr in attrs.values():
                if attr.name != fkey:
                    continue
                for m in maps_by_attr.get(attr.id) or []:
                    related.append(m)
                    related_attr_name = attr.name
            if not related:
                for attr in attrs.values():
                    for m in maps_by_attr.get(attr.id) or []:
                        if m.column_name == fkey:
                            related.append(m)
                            related_attr_name = attr.name
            if not related:
                continue
            usable = [m for m in related if m.status in (_APPROVED, _STALE)]
            invalids = [m for m in related if m.status == _INVALID]
            if usable:
                for m in usable:
                    if m.status == _STALE:
                        plan_warnings.append(
                            {
                                "code": "mapping_stale",
                                "mapping_id": m.id,
                                "attribute": related_attr_name or fkey,
                                "role": "filter",
                                "reason": m.drift_reason or "filter mapping marked stale",
                            }
                        )
                continue
            if invalids:
                bad = invalids[0]
                raise ValidationAppError(
                    "plan_query blocked: mapping_invalid",
                    detail={
                        "code": "mapping_invalid",
                        "attribute": related_attr_name or fkey,
                        "mapping_id": bad.id,
                        "table": bad.table_name,
                        "column": bad.column_name,
                        "role": "filter",
                        "reason": bad.drift_reason
                        or (
                            f"filter {fkey} mapping invalid because source column "
                            f"{bad.column_name} is missing or incompatible"
                        ),
                        "blocked": True,
                    },
                )

        def build_operand(
            *,
            role: str,
            attribute_id: str,
            aggregation: str,
            alias: str | None,
        ) -> OpenPlanOperand:
            attr = attrs.get(attribute_id)
            if attr is None:
                raise ValidationAppError(
                    "Metric operand attribute missing",
                    detail={"role": role, "attribute_id": attribute_id},
                )
            ent = entities.get(attr.entity_id)
            if ent is None:
                raise ValidationAppError(
                    "Metric operand entity missing",
                    detail={"role": role, "attribute_id": attribute_id},
                )
            object_type = (ent.object_type or ent.local_name or "").strip().lower()
            if not object_type:
                raise ValidationAppError(
                    "Operand entity missing object_type",
                    detail={"entity": ent.local_name, "role": role},
                )
            candidates = maps_by_attr.get(attr.id) or []
            usable = [m for m in candidates if m.status in (_APPROVED, _STALE)]
            invalids = [m for m in candidates if m.status == _INVALID]
            if not usable:
                if invalids:
                    bad = invalids[0]
                    raise ValidationAppError(
                        "plan_query blocked: mapping_invalid",
                        detail={
                            "code": "mapping_invalid",
                            "attribute": attr.name,
                            "mapping_id": bad.id,
                            "table": bad.table_name,
                            "column": bad.column_name,
                            "reason": bad.drift_reason
                            or (
                                f"{attr.name} mapping invalid because source column "
                                f"{bad.column_name} is missing or incompatible"
                            ),
                            "blocked": True,
                        },
                    )
                raise ValidationAppError(
                    "Operand attribute missing approved mapping",
                    detail={"attribute": attr.name, "role": role},
                )
            mapping = next((m for m in usable if m.source_of_truth), usable[0])
            if mapping.status == _STALE:
                plan_warnings.append(
                    {
                        "code": "mapping_stale",
                        "mapping_id": mapping.id,
                        "attribute": attr.name,
                        "reason": mapping.drift_reason or "mapping marked stale",
                    }
                )
            src = sources.get(mapping.source_id) if mapping.source_id else None
            keys = _attr_keys(
                attr_name=attr.name, column_name=mapping.column_name, alias=alias
            )
            return OpenPlanOperand(
                role=role,
                attribute_id=attr.id,
                attribute_name=attr.name,
                aggregation=aggregation,
                object_type=object_type,
                entity_local_name=ent.local_name,
                attr_keys=keys,
                source_id=mapping.source_id,
                source_name=src.name if src else None,
                table_name=mapping.table_name,
                column_name=mapping.column_name,
                mapping_id=mapping.id,
            )

        operands: list[OpenPlanOperand] = []
        if metric.aggregation == "ratio":
            num = metric.numerator if isinstance(metric.numerator, dict) else None
            den = metric.denominator if isinstance(metric.denominator, dict) else None
            if not num or not den:
                raise ValidationAppError("ratio metric missing numerator/denominator")
            operands.append(
                build_operand(
                    role="numerator",
                    attribute_id=str(num["attribute_id"]),
                    aggregation=str(num.get("aggregation") or "sum"),
                    alias=num.get("alias"),
                )
            )
            operands.append(
                build_operand(
                    role="denominator",
                    attribute_id=str(den["attribute_id"]),
                    aggregation=str(den.get("aggregation") or "sum"),
                    alias=den.get("alias"),
                )
            )
        else:
            # single-operand metrics: use numerator if present else first attribute dep
            num = metric.numerator if isinstance(metric.numerator, dict) else None
            if num and num.get("attribute_id"):
                operands.append(
                    build_operand(
                        role="value",
                        attribute_id=str(num["attribute_id"]),
                        aggregation=str(
                            num.get("aggregation") or metric.aggregation or "sum"
                        ),
                        alias=num.get("alias"),
                    )
                )
            else:
                attr_dep = next(
                    (d for d in deps if d.dep_kind == "attribute" and d.role != "time"),
                    None,
                )
                if attr_dep is None:
                    raise ValidationAppError("Metric has no executable attribute operand")
                operands.append(
                    build_operand(
                        role="value",
                        attribute_id=attr_dep.ref_id,
                        aggregation=metric.aggregation or "sum",
                        alias=attr_dep.alias,
                    )
                )

        time_keys: list[str] = []
        if metric.time_dimension_attribute_id:
            t_attr = attrs.get(metric.time_dimension_attribute_id)
            t_maps = maps_by_attr.get(metric.time_dimension_attribute_id) or []
            col = t_maps[0].column_name if t_maps else None
            if t_attr is not None:
                time_keys = _attr_keys(
                    attr_name=t_attr.name, column_name=col, alias="production_date"
                )

        groupable = []
        for d in group_deps:
            ent = entities.get(d.ref_id) if d.dep_kind == "entity" else None
            groupable.append(
                {
                    "alias": d.alias,
                    "entity_id": d.ref_id if d.dep_kind == "entity" else None,
                    "local_name": ent.local_name if ent else None,
                    "object_type": ent.object_type if ent else None,
                }
            )

        lineage = OpenQueryPlanLineage(
            metric_id=metric.id,
            metric_code=metric.code,
            metric_name=metric.name,
            formula=metric.formula,
            aggregation=metric.aggregation,
            version_id=version.id,
            version_name=version.name,
            published_at=version.published_at.isoformat() if version.published_at else None,
            unit=metric.unit,
            precision=metric.precision,
        )
        mode = (data.execution_mode or "auto").strip().lower()
        if mode not in _EXEC_MODES:
            raise ValidationAppError(
                "Invalid execution_mode",
                detail={"execution_mode": mode, "allowed": sorted(_EXEC_MODES)},
            )
        preferred = "mirror"
        src0 = None
        if operands and operands[0].source_id:
            src0 = sources.get(operands[0].source_id)
        draft_plan = OpenPlanQueryOut(
            metric_code=metric.code,
            formula=metric.formula,
            aggregation=metric.aggregation,
            time_grain=grain,
            filters=filters,
            group_by=group_aliases,
            groupable_by=groupable,
            operands=operands,
            warnings=[],
            max_rows=self.max_rows,
            timeout_ms=self.timeout_ms,
            lineage=lineage,
        )
        ok, _reason = federated_eligible(draft_plan, src0, sources=sources)
        if ok:
            preferred = "federated"
        return OpenPlanQueryOut(
            metric_code=metric.code,
            formula=metric.formula,
            aggregation=metric.aggregation,
            time_grain=grain,
            time_from=data.time_from,
            time_to=data.time_to,
            time_attr_keys=time_keys,
            filters=filters,
            group_by=group_aliases,
            groupable_by=groupable,
            operands=operands,
            warnings=plan_warnings,
            max_rows=self.max_rows,
            timeout_ms=self.timeout_ms,
            lineage=lineage,
            execution_mode=mode,
            preferred_backend=preferred,
        )

    async def _execute_mirror(self, plan: OpenPlanQueryOut) -> OpenExecutePlanOut:
        started = time.monotonic()
        # Scan each operand object_type once
        scanned = 0
        truncated = False
        # values keyed by (group_tuple) -> role -> list[float]
        bucket: dict[tuple[str, ...], dict[str, list[float]]] = {}

        group_meta = {
            (g.get("alias") or g.get("local_name") or ""): g for g in plan.groupable_by
        }

        for op in plan.operands:
            q = (
                select(StructuredRecord)
                .where(
                    StructuredRecord.org_id == self.org_id,
                    StructuredRecord.object_type == op.object_type,
                )
                .limit(self.max_rows + 1)
            )
            if op.source_id:
                q = q.where(StructuredRecord.source_id == op.source_id)
            rows = list(await self.session.scalars(q))
            if len(rows) > self.max_rows:
                truncated = True
                rows = rows[: self.max_rows]
            ids = [r.id for r in rows]
            visible_ids = set(await self.access.filter_readable(self.user, ids))
            rows = [r for r in rows if r.id in visible_ids]
            scanned += len(rows)

            for row in rows:
                attrs = dict(row.attrs or {})
                # metric filters against attrs
                skip = False
                for fk, fv in (plan.filters or {}).items():
                    if str(attrs.get(fk) or "") != str(fv):
                        skip = True
                        break
                if skip:
                    continue
                # time window
                if plan.time_from or plan.time_to:
                    raw_t = _extract_attr(attrs, plan.time_attr_keys) if plan.time_attr_keys else None
                    dt = _parse_dt(raw_t) or row.occurred_at
                    if plan.time_from and (dt is None or dt < plan.time_from):
                        continue
                    if plan.time_to and (dt is None or dt > plan.time_to):
                        continue

                gvals: list[str] = []
                for gname in plan.group_by:
                    meta = group_meta.get(gname) or next(
                        (
                            group_meta[k]
                            for k in group_meta
                            if k.lower() == gname.lower()
                        ),
                        {},
                    )
                    gv = _group_value(
                        row,
                        alias=meta.get("alias") or gname,
                        local_name=meta.get("local_name"),
                        object_type=meta.get("object_type"),
                    )
                    gvals.append(gv or "")
                key = tuple(gvals)
                raw = _extract_attr(attrs, op.attr_keys)
                num = _to_float(raw)
                if num is None and op.aggregation != "count":
                    continue
                bucket.setdefault(key, {}).setdefault(op.role, []).append(
                    1.0 if op.aggregation == "count" and num is None else (num or 0.0)
                )

            elapsed_ms = int((time.monotonic() - started) * 1000)
            if elapsed_ms > self.timeout_ms:
                truncated = True
                break

        groups_out: list[OpenQueryPlanGroupRow] = []
        overall_num: list[float] = []
        overall_den: list[float] = []
        overall_val: list[float] = []

        for key, roles in sorted(bucket.items(), key=lambda x: x[0]):
            detail: dict[str, float | None] = {}
            for op in plan.operands:
                vals = roles.get(op.role) or []
                agg = _aggregate(vals, op.aggregation)
                detail[op.role] = agg
                if op.role == "numerator" and agg is not None:
                    overall_num.extend(vals)
                elif op.role == "denominator" and agg is not None:
                    overall_den.extend(vals)
                elif op.role == "value" and agg is not None:
                    overall_val.extend(vals)

            if plan.aggregation == "ratio":
                n = detail.get("numerator")
                d = detail.get("denominator")
                value = None if n is None or d is None or d == 0 else float(n) / float(d)
            else:
                value = detail.get("value")

            if plan.lineage.precision is not None and value is not None:
                value = round(value, plan.lineage.precision)

            if plan.group_by:
                groups_out.append(
                    OpenQueryPlanGroupRow(
                        group={g: key[i] for i, g in enumerate(plan.group_by)},
                        value=value,
                        detail=detail,
                    )
                )

        if plan.aggregation == "ratio":
            n = _aggregate(overall_num, "sum")
            d = _aggregate(overall_den, "sum")
            value = None if n is None or d is None or d == 0 else float(n) / float(d)
        else:
            # use first operand aggregation
            how = plan.operands[0].aggregation if plan.operands else "sum"
            value = _aggregate(overall_val, how)

        if plan.lineage.precision is not None and value is not None:
            value = round(value, plan.lineage.precision)

        elapsed_ms = int((time.monotonic() - started) * 1000)
        return OpenExecutePlanOut(
            metric_code=plan.metric_code,
            value=value,
            unit=plan.lineage.unit,
            groups=groups_out,
            scanned_rows=scanned,
            truncated=truncated,
            elapsed_ms=elapsed_ms,
            filters=plan.filters,
            group_by=plan.group_by,
            time_grain=plan.time_grain,
            lineage=plan.lineage,
            plan=plan,
            execution_backend="mirror",
        )

    async def _resolve_federated_acl_scope(
        self, plan: OpenPlanQueryOut
    ) -> dict[str, list[Any]] | None:
        """Build scope-key IN lists from ACL-readable mirror rows.

        Returns None when no scope keys apply (no injection).
        Raises FederatedAclFallback when keys cannot be resolved or exceed limit.
        """
        keys = set(scope_filter_keys(plan.filters))
        if not keys:
            return None

        collected: dict[str, set[Any]] = {k: set() for k in keys}
        saw_readable = False
        key_seen_in_attrs = {k: False for k in keys}

        for op in plan.operands:
            q = (
                select(StructuredRecord)
                .where(
                    StructuredRecord.org_id == self.org_id,
                    StructuredRecord.object_type == op.object_type,
                )
                .limit(self.max_rows)
            )
            if op.source_id:
                q = q.where(StructuredRecord.source_id == op.source_id)
            rows = list(await self.session.scalars(q))
            ids = [r.id for r in rows]
            visible_ids = set(await self.access.filter_readable(self.user, ids))
            rows = [r for r in rows if r.id in visible_ids]
            if rows:
                saw_readable = True
            for row in rows:
                attrs = dict(row.attrs or {})
                for k in keys:
                    if k in attrs and attrs[k] is not None and attrs[k] != "":
                        key_seen_in_attrs[k] = True
                        collected[k].add(attrs[k])

        if not saw_readable:
            # no mirror rows → nothing to derive ACL from; skip injection
            return None

        for k in keys:
            if not key_seen_in_attrs[k]:
                raise FederatedAclFallback(f"scope_key_unresolved:{k}")
            # overflow on ACL universe size (before equality intersect)
            if len(collected[k]) > ACL_IN_LIMIT:
                raise FederatedAclFallback(
                    f"scope_key_overflow:{k}:{len(collected[k])}"
                )

        # intersect with explicit equality filters when present
        result: dict[str, list[Any]] = {}
        for k in keys:
            vals = collected[k]
            if plan.filters and k in plan.filters:
                want = plan.filters[k]
                if want not in vals and str(want) not in {str(v) for v in vals}:
                    result[k] = []
                else:
                    result[k] = [want]
            else:
                result[k] = sorted(vals, key=lambda x: str(x))
        return result

    async def _column_index_for_source(
        self, plan: OpenPlanQueryOut, source_id: str
    ) -> tuple[
        StructuredSource,
        dict[str, dict[str, str]],
        dict[str, set[str]],
        dict[str, str | None],
        dict[str, dict[str, str]],
    ]:
        source = await self.session.scalar(
            select(StructuredSource).where(
                StructuredSource.org_id == self.org_id,
                StructuredSource.id == source_id,
            )
        )
        if source is None:
            raise ValidationAppError(
                "Federated source not found",
                detail={"source_id": source_id, "code": "federated_unavailable"},
            )
        version_id = plan.lineage.version_id
        attrs = {
            a.id: a
            for a in await self.session.scalars(
                select(SemanticAttribute).where(
                    SemanticAttribute.org_id == self.org_id,
                    SemanticAttribute.version_id == version_id,
                )
            )
        }
        maps = list(
            await self.session.scalars(
                select(SemanticMapping).where(
                    SemanticMapping.org_id == self.org_id,
                    SemanticMapping.version_id == version_id,
                    SemanticMapping.source_id == source_id,
                    SemanticMapping.status.in_(
                        (_APPROVED, SemanticItemStatus.STALE.value)
                    ),
                )
            )
        )
        column_index: dict[str, dict[str, str]] = {}
        table_columns: dict[str, set[str]] = {}
        for m in maps:
            table_columns.setdefault(m.table_name, set()).add(m.column_name)
            idx = column_index.setdefault(m.table_name, {})
            idx[m.column_name] = m.column_name
            attr = attrs.get(m.attribute_id)
            if attr is not None:
                idx[attr.name] = m.column_name

        time_columns: dict[str, str | None] = {}
        if plan.time_attr_keys:
            for table, idx in column_index.items():
                time_columns[table] = None
                for key in plan.time_attr_keys:
                    if key in idx:
                        time_columns[table] = idx[key]
                        break

        group_physical: dict[str, dict[str, str]] = {}
        for table, idx in column_index.items():
            gmap: dict[str, str] = {}
            for gname in plan.group_by:
                candidates = [
                    gname,
                    gname.lower(),
                    f"{gname.lower()}_external_id",
                    f"{gname.lower()}_id",
                    "factory_external_id" if "factory" in gname.lower() else "",
                ]
                for c in candidates:
                    if c and c in idx:
                        gmap[gname] = idx[c]
                        break
            group_physical[table] = gmap

        return source, column_index, table_columns, time_columns, group_physical

    async def _column_index_for_federated(
        self, plan: OpenPlanQueryOut
    ) -> tuple[
        StructuredSource,
        dict[str, dict[str, str]],
        dict[str, set[str]],
        dict[str, str | None],
        dict[str, dict[str, str]],
    ]:
        source_id = plan.operands[0].source_id
        assert source_id
        return await self._column_index_for_source(plan, source_id)

    async def _load_sources_for_plan(
        self, plan: OpenPlanQueryOut
    ) -> dict[str, StructuredSource]:
        ids = {str(op.source_id) for op in plan.operands if op.source_id}
        if not ids:
            return {}
        rows = list(
            await self.session.scalars(
                select(StructuredSource).where(
                    StructuredSource.org_id == self.org_id,
                    StructuredSource.id.in_(tuple(ids)),
                )
            )
        )
        return {str(s.id): s for s in rows}

    async def preview_sql(self, data: OpenPlanQueryIn) -> OpenPlanSqlPreviewOut:
        """Compile federated whitelist SQL without executing (read-only preview)."""
        plan = await self.plan(data)
        sources = await self._load_sources_for_plan(plan)
        source = None
        if plan.operands and plan.operands[0].source_id:
            source = sources.get(str(plan.operands[0].source_id))
        eligible, reason = federated_eligible(plan, source, sources=sources)
        if not eligible:
            return OpenPlanSqlPreviewOut(
                metric_code=plan.metric_code,
                preferred_backend=plan.preferred_backend,
                eligible=False,
                reason=reason,
                warnings=list(plan.warnings or []),
                plan=plan,
            )
        try:
            acl_scope = await self._resolve_federated_acl_scope(plan)
        except FederatedAclFallback as exc:
            return OpenPlanSqlPreviewOut(
                metric_code=plan.metric_code,
                preferred_backend=plan.preferred_backend,
                eligible=False,
                reason=f"federated_acl_fallback:{exc.reason}",
                warnings=list(plan.warnings or [])
                + [{"code": "federated_acl_fallback", "reason": exc.reason}],
                plan=plan,
            )

        if is_multi_source_plan(plan):
            raw: list[dict] = []
            dialects: list[str] = []
            warn = list(plan.warnings or [])
            warn.append(
                {
                    "code": "federated_multi_source",
                    "source_ids": sorted(sources.keys()),
                }
            )
            for op in plan.operands:
                sid = str(op.source_id)
                src = sources[sid]
                cfg = parse_connector_config(dict(src.meta or {}))
                assert cfg is not None and cfg.connector
                dialects.append(cfg.connector)
                (
                    _s,
                    column_index,
                    table_columns,
                    time_columns,
                    group_physical,
                ) = await self._column_index_for_source(plan, sid)
                single = plan.model_copy(update={"operands": [op]})
                parts = compile_federated_statements(
                    dialect=cfg.connector,
                    plan=single,
                    column_index=column_index,
                    table_columns=table_columns,
                    time_columns_by_table=time_columns,
                    group_physical=group_physical,
                    acl_scope_values=acl_scope,
                )
                for p in parts:
                    p["source_id"] = sid
                raw.extend(parts)
            dialect = dialects[0] if len(set(dialects)) == 1 else "multi"
            return OpenPlanSqlPreviewOut(
                metric_code=plan.metric_code,
                dialect=dialect,
                preferred_backend=plan.preferred_backend,
                eligible=True,
                statements=[OpenPlanSqlStatement.model_validate(s) for s in raw],
                warnings=warn,
                plan=plan,
            )

        assert source is not None
        cfg = parse_connector_config(dict(source.meta or {}))
        dialect = cfg.connector if cfg is not None else None
        (
            _src,
            column_index,
            table_columns,
            time_columns,
            group_physical,
        ) = await self._column_index_for_federated(plan)
        assert dialect is not None
        raw = compile_federated_statements(
            dialect=dialect,
            plan=plan,
            column_index=column_index,
            table_columns=table_columns,
            time_columns_by_table=time_columns,
            group_physical=group_physical,
            acl_scope_values=acl_scope,
        )
        return OpenPlanSqlPreviewOut(
            metric_code=plan.metric_code,
            dialect=dialect,
            preferred_backend=plan.preferred_backend,
            eligible=True,
            statements=[OpenPlanSqlStatement.model_validate(s) for s in raw],
            warnings=list(plan.warnings or []),
            plan=plan,
        )

    async def execute(self, data: OpenExecutePlanIn) -> OpenExecutePlanOut:
        started = time.perf_counter()
        backend = "mirror"
        outcome = "error"
        try:
            out = await self._execute_inner(data)
            backend = out.execution_backend or "mirror"
            outcome = "ok"
            ONTOLOGY_QUERY_ROWS.labels(backend).observe(float(out.scanned_rows or 0))
            return out
        finally:
            ONTOLOGY_QUERY.labels(backend, outcome).inc()
            ONTOLOGY_QUERY_LATENCY.labels(backend).observe(
                time.perf_counter() - started
            )

    async def _execute_inner(self, data: OpenExecutePlanIn) -> OpenExecutePlanOut:
        if data.max_rows is not None:
            self.max_rows = max(1, min(int(data.max_rows), 20_000))
        plan = await self.plan(
            OpenPlanQueryIn(
                metric_id=data.metric_id,
                code=data.code,
                filters=data.filters,
                group_by=data.group_by,
                time_grain=data.time_grain,
                time_from=data.time_from,
                time_to=data.time_to,
                execution_mode=data.execution_mode,
            )
        )
        mode = (data.execution_mode or plan.execution_mode or "auto").strip().lower()
        sources = await self._load_sources_for_plan(plan)
        source = None
        if plan.operands and plan.operands[0].source_id:
            source = sources.get(str(plan.operands[0].source_id))
        eligible, reason = federated_eligible(plan, source, sources=sources)
        use_federated = False
        warnings = list(plan.warnings or [])

        if mode == "mirror":
            use_federated = False
        elif mode == "federated":
            if not eligible:
                raise ValidationAppError(
                    "Federated execution not available for this plan",
                    detail={"code": "federated_unavailable", "reason": reason},
                )
            if not has_scope_filter(plan.filters, None):
                warnings.append(
                    {
                        "code": "federated_acl_bypass",
                        "reason": "no factory/org scope filter; row ACL not applied on source",
                    }
                )
            use_federated = True
        else:  # auto
            if eligible and has_scope_filter(plan.filters, None):
                use_federated = True
            elif eligible:
                warnings.append(
                    {
                        "code": "federated_skipped_acl",
                        "reason": "missing factory/org scope filter; using mirror",
                    }
                )
                use_federated = False
            else:
                use_federated = False

        plan = plan.model_copy(update={"warnings": warnings})

        if use_federated:
            try:
                acl_scope = await self._resolve_federated_acl_scope(plan)
            except FederatedAclFallback as exc:
                warnings.append(
                    {
                        "code": "federated_acl_fallback",
                        "reason": exc.reason,
                    }
                )
                plan = plan.model_copy(update={"warnings": warnings})
                return await self._execute_mirror(plan)

            if is_multi_source_plan(plan):
                column_index_by_source: dict = {}
                table_columns_by_source: dict = {}
                time_columns_by_source: dict = {}
                group_physical_by_source: dict = {}
                for sid in sources:
                    (
                        _s,
                        column_index_by_source[sid],
                        table_columns_by_source[sid],
                        time_columns_by_source[sid],
                        group_physical_by_source[sid],
                    ) = await self._column_index_for_source(plan, sid)
                return await execute_federated_multi(
                    plan=plan,
                    sources_by_id=sources,
                    column_index_by_source=column_index_by_source,
                    table_columns_by_source=table_columns_by_source,
                    time_columns_by_source=time_columns_by_source,
                    group_physical_by_source=group_physical_by_source,
                    runner=self._federated_runner,
                    acl_scope_values=acl_scope,
                )

            (
                src,
                column_index,
                table_columns,
                time_columns,
                group_physical,
            ) = await self._column_index_for_federated(plan)
            return await execute_federated(
                plan=plan,
                source=src,
                column_index=column_index,
                table_columns=table_columns,
                time_columns_by_table=time_columns,
                group_physical=group_physical,
                runner=self._federated_runner,
                acl_scope_values=acl_scope,
            )
        return await self._execute_mirror(plan)
