"""Semantic metric CRUD + publish-time dependency validation (P0)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.semantic import (
    SemanticAttribute,
    SemanticEntity,
    SemanticItemStatus,
    SemanticMapping,
    SemanticMetric,
    SemanticMetricDependency,
    SemanticMetricTimeGrain,
)
from app.models.structured import ObjectRelationType, StructuredSource
from app.schemas.semantic import (
    OpenMetricDescribeOut,
    OpenMetricListItem,
    SemanticMetricCreate,
    SemanticMetricDependencyOut,
    SemanticMetricOperand,
    SemanticMetricOut,
    SemanticMetricUpdate,
)

_APPROVED = SemanticItemStatus.APPROVED.value
_GRAINS = {g.value for g in SemanticMetricTimeGrain}


def _operand_dict(op: SemanticMetricOperand | None) -> dict[str, Any] | None:
    if op is None:
        return None
    return op.model_dump(mode="json")


def _operand_out(raw: dict[str, Any] | None) -> SemanticMetricOperand | None:
    if not raw:
        return None
    return SemanticMetricOperand.model_validate(raw)


def metric_out(
    row: SemanticMetric, deps: list[SemanticMetricDependency]
) -> SemanticMetricOut:
    return SemanticMetricOut(
        id=row.id,
        version_id=row.version_id,
        code=row.code,
        name=row.name,
        description=row.description,
        aliases=list(row.aliases or []),
        language=row.language,
        owners=list(row.owners or []),
        status=row.status,
        aggregation=row.aggregation,
        formula=row.formula,
        numerator=_operand_out(row.numerator if isinstance(row.numerator, dict) else None),
        denominator=_operand_out(
            row.denominator if isinstance(row.denominator, dict) else None
        ),
        expression=row.expression,
        unit=row.unit,
        precision=row.precision,
        time_dimension_attribute_id=row.time_dimension_attribute_id,
        default_time_grain=row.default_time_grain,
        supported_time_grains=list(row.supported_time_grains or []),
        default_filters=list(row.default_filters or []),
        required_filters=list(row.required_filters or []),
        allowed_filters=list(row.allowed_filters or []),
        dependencies=[
            SemanticMetricDependencyOut(
                id=d.id,
                metric_id=d.metric_id,
                version_id=d.version_id,
                dep_kind=d.dep_kind,
                ref_id=d.ref_id,
                role=d.role,
                alias=d.alias,
            )
            for d in deps
        ],
        created_by=row.created_by,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def list_metrics_for_version(
    session: AsyncSession, org_id: str, version_id: str
) -> list[SemanticMetric]:
    rows = await session.scalars(
        select(SemanticMetric)
        .where(
            SemanticMetric.org_id == org_id,
            SemanticMetric.version_id == version_id,
        )
        .order_by(SemanticMetric.code)
    )
    return list(rows)


async def list_deps_for_version(
    session: AsyncSession, org_id: str, version_id: str
) -> list[SemanticMetricDependency]:
    rows = await session.scalars(
        select(SemanticMetricDependency).where(
            SemanticMetricDependency.org_id == org_id,
            SemanticMetricDependency.version_id == version_id,
        )
    )
    return list(rows)


async def deps_for_metric(
    session: AsyncSession, org_id: str, metric_id: str
) -> list[SemanticMetricDependency]:
    rows = await session.scalars(
        select(SemanticMetricDependency)
        .where(
            SemanticMetricDependency.org_id == org_id,
            SemanticMetricDependency.metric_id == metric_id,
        )
        .order_by(SemanticMetricDependency.role, SemanticMetricDependency.alias)
    )
    return list(rows)


def _auto_deps_from_metric(data: SemanticMetricCreate) -> list[tuple[str, str, str, str | None]]:
    """Return (dep_kind, ref_id, role, alias) tuples inferred from operands."""
    out: list[tuple[str, str, str, str | None]] = []
    seen: set[tuple[str, str, str]] = set()

    def add(kind: str, ref: str, role: str, alias: str | None) -> None:
        key = (kind, ref, role)
        if key in seen:
            return
        seen.add(key)
        out.append((kind, ref, role, alias))

    for dep in data.dependencies:
        add(dep.dep_kind, dep.ref_id, dep.role, dep.alias)
    if data.numerator:
        add(
            "attribute",
            data.numerator.attribute_id,
            "numerator",
            data.numerator.alias,
        )
    if data.denominator:
        add(
            "attribute",
            data.denominator.attribute_id,
            "denominator",
            data.denominator.alias,
        )
    if data.time_dimension_attribute_id:
        add("attribute", data.time_dimension_attribute_id, "time", "production_date")
    return out


async def create_metric(
    session: AsyncSession,
    *,
    org_id: str,
    version_id: str,
    data: SemanticMetricCreate,
    created_by: str | None,
) -> SemanticMetricOut:
    existing = await session.scalar(
        select(SemanticMetric).where(
            SemanticMetric.org_id == org_id,
            SemanticMetric.version_id == version_id,
            SemanticMetric.code == data.code,
        )
    )
    if existing is not None:
        raise ConflictError(message=f"Metric code already exists: {data.code}")

    if data.aggregation == "ratio" and (data.numerator is None or data.denominator is None):
        raise ValidationAppError(
            "ratio metrics require numerator and denominator operands",
            detail={"code": data.code},
        )

    grain = data.default_time_grain
    if grain not in _GRAINS:
        raise ValidationAppError(f"unsupported default_time_grain: {grain}")

    row = SemanticMetric(
        org_id=org_id,
        version_id=version_id,
        code=data.code,
        name=data.name,
        description=(data.description or "").strip() or None,
        aliases=list(data.aliases or []),
        language=(data.language or "zh").strip() or "zh",
        owners=list(data.owners or []),
        status=SemanticItemStatus.DRAFT.value,
        aggregation=data.aggregation,
        formula=data.formula,
        numerator=_operand_dict(data.numerator),
        denominator=_operand_dict(data.denominator),
        expression=(data.expression or "").strip() or None,
        unit=(data.unit or "").strip() or None,
        precision=data.precision,
        time_dimension_attribute_id=data.time_dimension_attribute_id,
        default_time_grain=grain,
        supported_time_grains=list(data.supported_time_grains or [grain]),
        default_filters=list(data.default_filters or []),
        required_filters=list(data.required_filters or []),
        allowed_filters=list(data.allowed_filters or []),
        created_by=created_by,
    )
    session.add(row)
    await session.flush()

    dep_rows: list[SemanticMetricDependency] = []
    for kind, ref, role, alias in _auto_deps_from_metric(data):
        dep = SemanticMetricDependency(
            org_id=org_id,
            version_id=version_id,
            metric_id=row.id,
            dep_kind=kind,
            ref_id=ref,
            role=role,
            alias=alias,
        )
        session.add(dep)
        dep_rows.append(dep)
    await session.flush()
    return metric_out(row, dep_rows)


async def update_metric(
    session: AsyncSession,
    *,
    org_id: str,
    metric_id: str,
    data: SemanticMetricUpdate,
) -> SemanticMetricOut:
    row = await session.scalar(
        select(SemanticMetric).where(
            SemanticMetric.org_id == org_id, SemanticMetric.id == metric_id
        )
    )
    if row is None:
        raise NotFoundError("Semantic metric not found")

    if data.name is not None:
        row.name = data.name.strip()
    if data.description is not None:
        row.description = data.description.strip() or None
    if data.aliases is not None:
        row.aliases = list(data.aliases)
    if data.language is not None:
        row.language = data.language.strip() or "zh"
    if data.owners is not None:
        row.owners = list(data.owners)
    if data.aggregation is not None:
        row.aggregation = data.aggregation
    if data.formula is not None:
        row.formula = data.formula.strip()
    if data.numerator is not None:
        row.numerator = _operand_dict(data.numerator)
    if data.denominator is not None:
        row.denominator = _operand_dict(data.denominator)
    if data.expression is not None:
        row.expression = data.expression.strip() or None
    if data.unit is not None:
        row.unit = data.unit.strip() or None
    if data.precision is not None:
        row.precision = data.precision
    if data.time_dimension_attribute_id is not None:
        row.time_dimension_attribute_id = data.time_dimension_attribute_id or None
    if data.default_time_grain is not None:
        row.default_time_grain = data.default_time_grain
    if data.supported_time_grains is not None:
        row.supported_time_grains = list(data.supported_time_grains)
    if data.default_filters is not None:
        row.default_filters = list(data.default_filters)
    if data.required_filters is not None:
        row.required_filters = list(data.required_filters)
    if data.allowed_filters is not None:
        row.allowed_filters = list(data.allowed_filters)

    if data.dependencies is not None:
        await session.execute(
            delete(SemanticMetricDependency).where(
                SemanticMetricDependency.org_id == org_id,
                SemanticMetricDependency.metric_id == metric_id,
            )
        )
        for dep in data.dependencies:
            session.add(
                SemanticMetricDependency(
                    org_id=org_id,
                    version_id=row.version_id,
                    metric_id=row.id,
                    dep_kind=dep.dep_kind,
                    ref_id=dep.ref_id,
                    role=dep.role,
                    alias=dep.alias,
                )
            )
    await session.flush()
    deps = await deps_for_metric(session, org_id, row.id)
    return metric_out(row, deps)


async def set_metric_status(
    session: AsyncSession, *, org_id: str, metric_id: str, status: str
) -> SemanticMetricOut:
    row = await session.scalar(
        select(SemanticMetric).where(
            SemanticMetric.org_id == org_id, SemanticMetric.id == metric_id
        )
    )
    if row is None:
        raise NotFoundError("Semantic metric not found")
    row.status = status
    await session.flush()
    deps = await deps_for_metric(session, org_id, row.id)
    return metric_out(row, deps)


async def validate_metrics_for_publish(
    session: AsyncSession, *, org_id: str, version_id: str
) -> None:
    """Fail publish when approved metrics reference missing attrs or lack mappings."""
    metrics = [
        m
        for m in await list_metrics_for_version(session, org_id, version_id)
        if m.status == _APPROVED
    ]
    if not metrics:
        return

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
            )
        )
    )
    approved_maps_by_attr: dict[str, list[SemanticMapping]] = {}
    for m in mappings:
        if m.status == _APPROVED:
            approved_maps_by_attr.setdefault(m.attribute_id, []).append(m)

    for metric in metrics:
        deps = await deps_for_metric(session, org_id, metric.id)
        attr_refs: set[str] = set()
        for dep in deps:
            if dep.dep_kind == "attribute":
                attr_refs.add(dep.ref_id)
                attr = attrs.get(dep.ref_id)
                if attr is None:
                    raise ValidationAppError(
                        "Metric references missing attribute",
                        detail={
                            "metric_code": metric.code,
                            "attribute_id": dep.ref_id,
                            "role": dep.role,
                        },
                    )
                if attr.status != _APPROVED:
                    raise ValidationAppError(
                        "Metric references unapproved attribute",
                        detail={
                            "metric_code": metric.code,
                            "attribute_id": dep.ref_id,
                            "attribute_status": attr.status,
                        },
                    )
                if not approved_maps_by_attr.get(dep.ref_id):
                    raise ValidationAppError(
                        "Metric attribute missing approved mapping",
                        detail={
                            "metric_code": metric.code,
                            "attribute_id": dep.ref_id,
                            "hint": "Approve at least one mapping or mark metric invalid",
                        },
                    )
            elif dep.dep_kind == "entity":
                ent = entities.get(dep.ref_id)
                if ent is None:
                    raise ValidationAppError(
                        "Metric references missing entity",
                        detail={"metric_code": metric.code, "entity_id": dep.ref_id},
                    )
                if ent.status != _APPROVED:
                    raise ValidationAppError(
                        "Metric references unapproved entity",
                        detail={
                            "metric_code": metric.code,
                            "entity_id": dep.ref_id,
                            "entity_status": ent.status,
                        },
                    )
            elif dep.dep_kind == "mapping":
                mapping = next((m for m in mappings if m.id == dep.ref_id), None)
                if mapping is None:
                    raise ValidationAppError(
                        "Metric references missing mapping",
                        detail={"metric_code": metric.code, "mapping_id": dep.ref_id},
                    )
                if mapping.status != _APPROVED:
                    raise ValidationAppError(
                        "Metric references unapproved mapping",
                        detail={
                            "metric_code": metric.code,
                            "mapping_id": dep.ref_id,
                            "mapping_status": mapping.status,
                        },
                    )
            elif dep.dep_kind == "source":
                src = await session.scalar(
                    select(StructuredSource).where(
                        StructuredSource.org_id == org_id,
                        StructuredSource.id == dep.ref_id,
                    )
                )
                if src is None:
                    raise ValidationAppError(
                        "Metric references missing source",
                        detail={"metric_code": metric.code, "source_id": dep.ref_id},
                    )
            elif dep.dep_kind == "relationship":
                rel = str(dep.ref_id or "").strip().lower()
                known = {t.value for t in ObjectRelationType}
                if rel not in known:
                    raise ValidationAppError(
                        "Metric references unknown relationship",
                        detail={
                            "metric_code": metric.code,
                            "relationship": dep.ref_id,
                            "hint": f"Use ObjectRelationType: {sorted(known)}",
                        },
                    )
            elif dep.dep_kind == "compute_attr":
                attr = attrs.get(dep.ref_id)
                if attr is None:
                    raise ValidationAppError(
                        "Metric references missing compute attribute",
                        detail={"metric_code": metric.code, "attribute_id": dep.ref_id},
                    )
                if not (attr.compute_expr or "").strip():
                    raise ValidationAppError(
                        "Metric compute_attr dependency has empty compute_expr",
                        detail={
                            "metric_code": metric.code,
                            "attribute_id": dep.ref_id,
                        },
                    )
                if attr.status != _APPROVED:
                    raise ValidationAppError(
                        "Metric references unapproved compute attribute",
                        detail={
                            "metric_code": metric.code,
                            "attribute_id": dep.ref_id,
                            "attribute_status": attr.status,
                        },
                    )

        # Operand attributes must also resolve
        for op_name, raw in (
            ("numerator", metric.numerator),
            ("denominator", metric.denominator),
        ):
            if not isinstance(raw, dict):
                continue
            aid = str(raw.get("attribute_id") or "")
            if not aid:
                continue
            if aid not in attrs:
                raise ValidationAppError(
                    "Metric references missing attribute",
                    detail={"metric_code": metric.code, "attribute_id": aid, "role": op_name},
                )
            if attrs[aid].status != _APPROVED:
                raise ValidationAppError(
                    "Metric references unapproved attribute",
                    detail={"metric_code": metric.code, "attribute_id": aid, "role": op_name},
                )
            if not approved_maps_by_attr.get(aid):
                raise ValidationAppError(
                    "Metric attribute missing approved mapping",
                    detail={"metric_code": metric.code, "attribute_id": aid, "role": op_name},
                )
            attr_refs.add(aid)

        if metric.time_dimension_attribute_id:
            tid = metric.time_dimension_attribute_id
            if tid not in attrs or attrs[tid].status != _APPROVED:
                raise ValidationAppError(
                    "Metric time dimension attribute missing or unapproved",
                    detail={"metric_code": metric.code, "attribute_id": tid},
                )


async def enrich_deps_for_agent(
    session: AsyncSession,
    *,
    org_id: str,
    version_id: str,
    deps: list[SemanticMetricDependency],
) -> list[SemanticMetricDependencyOut]:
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
                SemanticMapping.status == _APPROVED,
            )
        )
    )
    maps_by_attr: dict[str, list[SemanticMapping]] = {}
    for m in mappings:
        maps_by_attr.setdefault(m.attribute_id, []).append(m)

    out: list[SemanticMetricDependencyOut] = []
    for d in deps:
        local_name = None
        label = None
        map_payload: list[dict[str, Any]] = []
        if d.dep_kind == "attribute":
            a = attrs.get(d.ref_id)
            if a is not None:
                local_name = a.name
                label = a.label
                map_payload = [
                    {
                        "mapping_id": m.id,
                        "source_id": m.source_id,
                        "table": m.table_name,
                        "column": m.column_name,
                        "source_of_truth": m.source_of_truth,
                    }
                    for m in maps_by_attr.get(a.id, [])
                ]
        elif d.dep_kind == "entity":
            e = entities.get(d.ref_id)
            if e is not None:
                local_name = e.local_name
                label = e.label
        out.append(
            SemanticMetricDependencyOut(
                id=d.id,
                metric_id=d.metric_id,
                version_id=d.version_id,
                dep_kind=d.dep_kind,
                ref_id=d.ref_id,
                role=d.role,
                alias=d.alias,
                local_name=local_name,
                label=label,
                mappings=map_payload,
            )
        )
    return out


def to_list_item(
    row: SemanticMetric, *, version_name: str | None
) -> OpenMetricListItem:
    return OpenMetricListItem(
        id=row.id,
        code=row.code,
        name=row.name,
        description=row.description,
        aliases=list(row.aliases or []),
        unit=row.unit,
        aggregation=row.aggregation,
        version_id=row.version_id,
        version_name=version_name,
    )


async def build_describe_out(
    session: AsyncSession,
    *,
    org_id: str,
    row: SemanticMetric,
    version_name: str | None,
    published_at: str | None,
    agent_status: str = "published",
) -> OpenMetricDescribeOut:
    deps = await deps_for_metric(session, org_id, row.id)
    enriched = await enrich_deps_for_agent(
        session, org_id=org_id, version_id=row.version_id, deps=deps
    )
    groupable = [
        {
            "entity_id": d.ref_id,
            "alias": d.alias,
            "local_name": d.local_name,
            "label": d.label,
            "role": d.role,
        }
        for d in enriched
        if d.role == "group"
    ]
    return OpenMetricDescribeOut(
        id=row.id,
        code=row.code,
        name=row.name,
        description=row.description,
        aliases=list(row.aliases or []),
        language=row.language,
        owners=list(row.owners or []),
        status=agent_status,
        aggregation=row.aggregation,
        formula=row.formula,
        numerator=_operand_out(row.numerator if isinstance(row.numerator, dict) else None),
        denominator=_operand_out(
            row.denominator if isinstance(row.denominator, dict) else None
        ),
        expression=row.expression,
        unit=row.unit,
        precision=row.precision,
        time_dimension_attribute_id=row.time_dimension_attribute_id,
        default_time_grain=row.default_time_grain,
        supported_time_grains=list(row.supported_time_grains or []),
        default_filters=list(row.default_filters or []),
        required_filters=list(row.required_filters or []),
        allowed_filters=list(row.allowed_filters or []),
        dependencies=enriched,
        groupable_by=groupable,
        version_id=row.version_id,
        version_name=version_name,
        published_at=published_at,
    )
