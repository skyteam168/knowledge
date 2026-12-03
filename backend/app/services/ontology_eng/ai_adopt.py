"""Adopt AI modeling candidates into the current ontology draft (QONT8.3)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError, ValidationAppError
from app.models.ontology_eng import OntologyEngAiCandidate, OntologyEngAiTask
from app.models.terminology import (
    TerminologyAlias,
    TerminologyEntity,
    TerminologyEntityType,
    TerminologyLang,
    TerminologyStatus,
)
from app.schemas.ontology_eng import (
    OntologyEngAxiomCreate,
    OntologyEngDataRuleConditionIn,
    OntologyEngDataRuleCreate,
    OntologyEngEnumCreate,
    OntologyEngEnumItemCreate,
    OntologyEngGoalCreate,
    OntologyEngRelationCreate,
    OntologyEngTypeAttrCreate,
    OntologyEngTypeCreate,
)
from app.services.terminology.expander import normalize_alias

ADOPT_ORDER = {
    "term": 0,
    "enum": 1,
    "goal": 2,
    "type": 3,
    "attribute": 4,
    "relation": 5,
    "axiom": 6,
    "data_rule": 7,
}


def sort_key(row: OntologyEngAiCandidate) -> tuple[int, int, Any, str]:
    payload = dict(row.payload or {})
    needs_parent = 1 if str(payload.get("parent_name") or "").strip() else 0
    return (ADOPT_ORDER.get(row.kind, 99), needs_parent, row.created_at, row.id)


def _text(payload: dict[str, Any], key: str, fallback: str = "", limit: int = 256) -> str:
    raw = payload.get(key)
    value = fallback if raw is None or not str(raw).strip() else str(raw)
    return value.strip()[:limit]


def _optional(payload: dict[str, Any], key: str, limit: int = 1024) -> str | None:
    value = _text(payload, key, limit=limit)
    return value or None


async def apply_candidate(
    service: Any, task: OntologyEngAiTask, row: OntologyEngAiCandidate
) -> str:
    payload = dict(row.payload or {})
    name = _text(payload, "name", row.name, 256) or row.name.strip()
    kind = row.kind
    if kind == "goal":
        created = await service.create_goal(
            task.project_id,
            task.version_id,
            OntologyEngGoalCreate(
                question=_text(payload, "question", name, 256),
                question_source=_optional(payload, "question_source"),
                business_scenario=_optional(payload, "business_scenario"),
                priority=_text(payload, "priority", "medium", 16) or "medium",
                acceptance_criteria=_optional(payload, "acceptance_criteria", 256),
            ),
        )
        return created.id
    if kind == "term":
        return await _adopt_term(service, name, payload)
    if kind == "enum":
        return await _adopt_enum(service, task, name, payload)
    if kind == "type":
        return await _adopt_type(service, task, name, payload)
    if kind == "attribute":
        return await _adopt_attribute(service, task, name, payload)
    if kind == "relation":
        return await _adopt_relation(service, task, name, payload)
    if kind == "axiom":
        return await _adopt_axiom(service, task, name, payload)
    if kind == "data_rule":
        return await _adopt_data_rule(service, task, name, payload)
    raise ValidationAppError(f"unsupported candidate kind: {kind}")


async def _type_id(service: Any, task: OntologyEngAiTask, name: str) -> str:
    label = name.strip()
    if not label:
        raise ValidationAppError("type name is required")
    rows = await service.repo.list_types(service.org_id, task.project_id, task.version_id)
    match = next((item for item in rows if item.name == label), None)
    if match is None:
        raise ValidationAppError(f"type {label} is not in the current draft")
    return match.id


async def _optional_type_id(
    service: Any, task: OntologyEngAiTask, name: str | None
) -> str | None:
    label = str(name or "").strip()
    if not label:
        return None
    return await _type_id(service, task, label)


async def _term_id(service: Any, name: str) -> str | None:
    label = name.strip()
    if not label:
        return None
    found = await service.session.scalar(
        select(TerminologyEntity.id).where(
            TerminologyEntity.org_id == service.org_id,
            TerminologyEntity.canonical_name == label,
        )
    )
    return found


async def _adopt_term(service: Any, name: str, payload: dict[str, Any]) -> str:
    existing = await _term_id(service, name)
    if existing:
        return existing
    entity = TerminologyEntity(
        org_id=service.org_id,
        canonical_name=name,
        entity_type=TerminologyEntityType.OTHER.value,
        description=_optional(payload, "description", 4000),
        english_name=_optional(payload, "english_name"),
        business_abbr=_optional(payload, "business_abbr", 64),
        source=_optional(payload, "source"),
        status=TerminologyStatus.ACTIVE.value,
    )
    service.session.add(entity)
    await service.session.flush()
    norm = normalize_alias(name)
    if norm:
        service.session.add(
            TerminologyAlias(
                org_id=service.org_id,
                entity_id=entity.id,
                alias=name,
                alias_normalized=norm,
                lang=TerminologyLang.ANY.value,
            )
        )
        try:
            await service.session.flush()
        except IntegrityError as exc:
            raise ConflictError("Alias already exists in this organization") from exc
    await service.audit.record(
        service.audit_ctx,
        "terminology.create",
        "terminology_entity",
        entity.id,
        None,
        {"canonical_name": entity.canonical_name, "entity_type": entity.entity_type},
    )
    return entity.id


async def _adopt_enum(
    service: Any, task: OntologyEngAiTask, name: str, payload: dict[str, Any]
) -> str:
    created = await service.create_enum(
        task.project_id,
        OntologyEngEnumCreate(
            name=name[:128],
            scope="project",
            description=_optional(payload, "description"),
        ),
    )
    items = payload.get("items")
    if isinstance(items, list):
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "").strip()
            key = str(item.get("key") or label).strip()
            if not label or not key:
                continue
            await service.create_enum_item(
                created.id,
                OntologyEngEnumItemCreate(label=label[:128], key=key[:64], sort_order=index),
            )
    return created.id


async def _adopt_type(
    service: Any, task: OntologyEngAiTask, name: str, payload: dict[str, Any]
) -> str:
    parent_id = await _optional_type_id(service, task, str(payload.get("parent_name") or ""))
    term_name = str(payload.get("term_name") or name).strip()
    created = await service.create_type(
        task.project_id,
        task.version_id,
        OntologyEngTypeCreate(
            name=name[:128],
            parent_id=parent_id,
            term_id=await _term_id(service, term_name),
            description=_optional(payload, "description"),
        ),
    )
    return created.id


async def _adopt_attribute(
    service: Any, task: OntologyEngAiTask, name: str, payload: dict[str, Any]
) -> str:
    type_id = await _type_id(service, task, str(payload.get("type_name") or ""))
    code = _text(payload, "code", name, 64)
    created = await service.create_type_attr(
        type_id,
        OntologyEngTypeAttrCreate(
            name=name[:128],
            code=code,
            description=_optional(payload, "description"),
            ref_kind="platform",
            platform_type=_text(payload, "platform_type", "string", 16) or "string",
        ),
    )
    return created.id


async def _adopt_relation(
    service: Any, task: OntologyEngAiTask, name: str, payload: dict[str, Any]
) -> str:
    reversible = bool(payload.get("reversible"))
    created = await service.create_relation(
        task.project_id,
        task.version_id,
        OntologyEngRelationCreate(
            name=name[:128],
            from_type_id=await _optional_type_id(
                service, task, str(payload.get("from_type_name") or "")
            ),
            to_type_id=await _optional_type_id(
                service, task, str(payload.get("to_type_name") or "")
            ),
            reversible=reversible,
            reverse_name=_optional(payload, "reverse_name", 128),
            description=_optional(payload, "description"),
        ),
    )
    return created.id


async def _adopt_axiom(
    service: Any, task: OntologyEngAiTask, name: str, payload: dict[str, Any]
) -> str:
    subject_id = await _type_id(service, task, str(payload.get("subject_type_name") or ""))
    config = dict(payload.get("config") or {})
    parent_name = str(payload.get("parent_type_name") or "").strip()
    if parent_name and not config.get("parent_type_id"):
        config["parent_type_id"] = await _type_id(service, task, parent_name)
    other_name = str(payload.get("other_type_name") or "").strip()
    if other_name and not config.get("other_type_id"):
        config["other_type_id"] = await _type_id(service, task, other_name)
    relation_name = str(payload.get("relation_name") or "").strip()
    if relation_name and not config.get("relation_id"):
        rows = await service.repo.list_relations(
            service.org_id, task.project_id, task.version_id
        )
        match = next((item for item in rows if item.name == relation_name), None)
        if match is None:
            raise ValidationAppError(f"relation {relation_name} is not in the current draft")
        config["relation_id"] = match.id
    created = await service.create_axiom(
        task.project_id,
        task.version_id,
        OntologyEngAxiomCreate(
            kind=_text(payload, "kind", "subtype", 32) or "subtype",
            level=_text(payload, "level", "warning", 16) or "warning",
            subject_type_id=subject_id,
            config=config,
            description=_optional(payload, "description") or name[:1024],
        ),
    )
    return created.id


async def _adopt_data_rule(
    service: Any, task: OntologyEngAiTask, name: str, payload: dict[str, Any]
) -> str:
    type_id = await _type_id(service, task, str(payload.get("type_name") or ""))
    raw_conditions = payload.get("conditions")
    if not isinstance(raw_conditions, list) or not raw_conditions:
        raw_conditions = [{"kind": "required", "field_code": "name", "config": {}}]
    conditions: list[OntologyEngDataRuleConditionIn] = []
    for index, item in enumerate(raw_conditions):
        if not isinstance(item, dict):
            continue
        conditions.append(
            OntologyEngDataRuleConditionIn(
                kind=str(item.get("kind") or "required").strip() or "required",
                field_code=str(item.get("field_code") or "name").strip() or "name",
                config=dict(item.get("config") or {}),
                sort_order=int(item.get("sort_order") or index),
            )
        )
    created = await service.create_data_rule(
        task.project_id,
        task.version_id,
        OntologyEngDataRuleCreate(
            name=name[:128],
            type_id=type_id,
            combinator=_text(payload, "combinator", "or", 8) or "or",
            level=_text(payload, "level", "error", 16) or "error",
            fail_message=_text(payload, "fail_message", name, 512),
            description=_optional(payload, "description"),
            conditions=conditions,
        ),
    )
    return created.id
