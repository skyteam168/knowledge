"""Read-only quality report for one ontology project version (QONT10.1)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select

from app.models.ontology_eng import OntologyAxiomKind, OntologyAxiomLevel
from app.models.structured import StructuredRecord
from app.schemas.ontology_eng import (
    OntologyEngQualityGoalOut,
    OntologyEngQualityIssueOut,
    OntologyEngQualityReportOut,
)

SAMPLE_LIMIT = 20
SEVERE = "severe"
GENERAL = "general"


async def build_quality_report(
    service: Any, project_id: str, version_id: str
) -> OntologyEngQualityReportOut:
    await service._require_version(project_id, version_id)
    types = await service.repo.list_types(service.org_id, project_id, version_id)
    relations = await service.repo.list_relations(service.org_id, project_id, version_id)
    axioms = await service.repo.list_axioms(service.org_id, project_id, version_id)
    goals = await _all_goals(service, project_id, version_id)
    issues: list[OntologyEngQualityIssueOut] = []
    issues.extend(_equivalent_disjoint(axioms))
    issues.extend(_subtype_cycles(types, axioms))
    issues.extend(await _domain_range(service, relations, axioms))
    goal_rows = await _goal_rows(service, goals)
    for row in goal_rows:
        if row.coverage == "uncovered" and not row.linked:
            issues.append(
                OntologyEngQualityIssueOut(
                    code="goal_uncovered",
                    severity=GENERAL,
                    target_kind="goal",
                    target_id=row.goal_id,
                    message=f"Goal is not linked to a type or relation: {row.question}",
                )
            )
    samples = await _sample_records(service, types)
    for record, type_id in samples:
        result = await service.evaluate_data_rules(type_id, dict(record.attrs or {}))
        for hit in result.hits:
            issues.append(
                OntologyEngQualityIssueOut(
                    code="data_rule",
                    severity=hit.severity,
                    target_kind="data_rule",
                    target_id=hit.rule_id,
                    message=hit.message,
                )
            )
    severe = sum(1 for item in issues if item.severity == SEVERE)
    general = sum(1 for item in issues if item.severity == GENERAL)
    covered = sum(1 for row in goal_rows if row.coverage == "covered")
    total_units = len(axioms) + len(goal_rows) + len(samples)
    pass_rate = (
        1.0
        if total_units == 0
        else max(0.0, total_units - len(issues)) / total_units
    )
    coverage_rate = (covered / len(goal_rows)) if goal_rows else 1.0
    return OntologyEngQualityReportOut(
        pass_rate=pass_rate,
        issue_count=len(issues),
        severe_count=severe,
        general_count=general,
        goal_coverage_rate=coverage_rate,
        issues=issues,
        goals=goal_rows,
    )


async def _all_goals(service: Any, project_id: str, version_id: str) -> list[Any]:
    rows: list[Any] = []
    page = 1
    while True:
        batch = await service.list_goals(project_id, version_id, page=page, size=100)
        rows.extend(batch.items)
        if len(rows) >= batch.total:
            return rows
        page += 1


def _pair(subject_id: str, config: dict) -> frozenset[str] | None:
    other = str((config or {}).get("other_type_id") or "").strip()
    subject = subject_id.strip()
    if not subject or not other or subject == other:
        return None
    return frozenset({subject, other})


def _equivalent_disjoint(axioms: list[Any]) -> list[OntologyEngQualityIssueOut]:
    equivalent: dict[frozenset[str], Any] = {}
    disjoint: dict[frozenset[str], Any] = {}
    for axiom in axioms:
        pair = _pair(axiom.subject_type_id, dict(axiom.config or {}))
        if pair is None:
            continue
        if axiom.kind == OntologyAxiomKind.EQUIVALENT.value:
            equivalent[pair] = axiom
        elif axiom.kind == OntologyAxiomKind.DISJOINT.value:
            disjoint[pair] = axiom
    issues: list[OntologyEngQualityIssueOut] = []
    for pair in equivalent.keys() & disjoint.keys():
        axiom = equivalent[pair]
        issues.append(
            OntologyEngQualityIssueOut(
                code="equivalent_disjoint",
                severity=SEVERE,
                target_kind="axiom",
                target_id=axiom.id,
                message="Types cannot be both equivalent and disjoint",
            )
        )
    return issues


def _parent_edges(types: list[Any], axioms: list[Any]) -> dict[str, list[str]]:
    edges: dict[str, list[str]] = defaultdict(list)
    for typ in types:
        if typ.parent_id:
            edges[typ.id].append(typ.parent_id)
    for axiom in axioms:
        if axiom.kind != OntologyAxiomKind.SUBTYPE.value:
            continue
        parent_id = str((axiom.config or {}).get("parent_type_id") or "").strip()
        if parent_id:
            edges[axiom.subject_type_id].append(parent_id)
    return edges


def _subtype_cycles(types: list[Any], axioms: list[Any]) -> list[OntologyEngQualityIssueOut]:
    edges = _parent_edges(types, axioms)
    reported: set[str] = set()
    issues: list[OntologyEngQualityIssueOut] = []
    for start in list(edges):
        cycle = _cycle_from(start, edges)
        if not cycle:
            continue
        key = min(cycle)
        if key in reported:
            continue
        reported.add(key)
        issues.append(
            OntologyEngQualityIssueOut(
                code="subtype_cycle",
                severity=SEVERE,
                target_kind="type",
                target_id=key,
                message="Subtype parents form a cycle",
            )
        )
    return issues


def _cycle_from(start: str, edges: dict[str, list[str]]) -> list[str] | None:
    seen: set[str] = set()
    stack = [(start, [start])]
    while stack:
        node, path = stack.pop()
        for nxt in edges.get(node, []):
            if nxt in path:
                return path[path.index(nxt) :]
            if nxt in seen:
                continue
            seen.add(nxt)
            stack.append((nxt, [*path, nxt]))
    return None


async def _domain_range(
    service: Any, relations: list[Any], axioms: list[Any]
) -> list[OntologyEngQualityIssueOut]:
    by_id = {row.id: row for row in relations}
    issues: list[OntologyEngQualityIssueOut] = []
    for axiom in axioms:
        if axiom.kind != OntologyAxiomKind.DOMAIN_RANGE.value:
            continue
        config = dict(axiom.config or {})
        relation = by_id.get(str(config.get("relation_id") or ""))
        if relation is None:
            continue
        range_id = str(config.get("range_type_id") or "").strip()
        mismatch = False
        if relation.from_type_id and relation.from_type_id != axiom.subject_type_id:
            mismatch = True
        if relation.to_type_id and range_id and relation.to_type_id != range_id:
            mismatch = True
        if not mismatch:
            edges = await service.repo.list_relation_edges(service.org_id, relation.id)
            mismatch = any(
                edge.from_type_id != axiom.subject_type_id
                or (range_id and edge.to_type_id != range_id)
                for edge in edges
            )
        if not mismatch:
            continue
        severity = SEVERE if axiom.level == OntologyAxiomLevel.ERROR.value else GENERAL
        issues.append(
            OntologyEngQualityIssueOut(
                code="domain_range",
                severity=severity,
                target_kind="axiom",
                target_id=axiom.id,
                message="Relation endpoints do not match the domain/range axiom",
            )
        )
    return issues


async def _goal_rows(service: Any, goals: list[Any]) -> list[OntologyEngQualityGoalOut]:
    rows: list[OntologyEngQualityGoalOut] = []
    for goal in goals:
        types = await service.repo.list_goal_type_links(service.org_id, goal.id)
        relations = await service.repo.list_goal_relation_links(service.org_id, goal.id)
        linked = bool(types or relations)
        coverage = goal.verify_status if linked else "uncovered"
        rows.append(
            OntologyEngQualityGoalOut(
                goal_id=goal.id,
                question=goal.question,
                linked=linked,
                coverage=coverage,
            )
        )
    return rows


async def _sample_records(service: Any, types: list[Any]) -> list[tuple[Any, str]]:
    names = {row.name: row.id for row in types}
    if not names:
        return []
    records = list(
        (
            await service.session.scalars(
                select(StructuredRecord)
                .where(
                    StructuredRecord.org_id == service.org_id,
                    StructuredRecord.object_type.in_(list(names)),
                )
                .limit(SAMPLE_LIMIT)
            )
        ).all()
    )
    sampled = [
        (record, names[record.object_type])
        for record in records
        if record.object_type in names
    ]
    return sampled
