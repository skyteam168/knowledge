"""Deterministic remap candidates for missing/invalid mappings (no LLM)."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from app.schemas.semantic import (
    SchemaColumnSnapshot,
    SchemaDriftRemapCandidate,
    SchemaDriftRemapSuggestion,
)

_TOP_K = 3


def _norm_name(raw: str) -> str:
    text = (raw or "").strip().lower().replace("-", "_")
    text = re.sub(r"[^a-z0-9_]+", "", text)
    return text.replace("_", "")


def name_similarity(a: str, b: str) -> float:
    na, nb = _norm_name(a), _norm_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        return 0.85
    return float(SequenceMatcher(None, na, nb).ratio())


def type_compatible(prev: str | None, cur: str | None) -> bool:
    if not prev or not cur:
        return True
    from app.services.ontology_studio.schema_drift import normalize_type

    pf, _ = normalize_type(prev)
    cf, _ = normalize_type(cur)
    if pf == "other" or cf == "other":
        return True
    if pf == cf:
        return True
    # number families loosely compatible
    if {pf, cf} <= {"integer", "number"}:
        return True
    return False


def suggest_remap_for_missing(
    *,
    mapping_id: str,
    attribute_id: str,
    attribute_name: str | None,
    table_name: str,
    old_column: str,
    old_type: str | None,
    candidate_columns: list[SchemaColumnSnapshot],
    mapped_columns: set[str],
    top_k: int = _TOP_K,
) -> SchemaDriftRemapSuggestion | None:
    """Score unmapped columns on the same table against the missing column/attr name."""
    scored: list[SchemaDriftRemapCandidate] = []
    for col in candidate_columns:
        name = (col.name or "").strip()
        if not name or name == old_column:
            continue
        if name in mapped_columns:
            continue
        if not type_compatible(old_type, col.data_type):
            continue
        sim_col = name_similarity(old_column, name)
        sim_attr = name_similarity(attribute_name or "", name) if attribute_name else 0.0
        score = max(sim_col, sim_attr * 0.95)
        if score < 0.45:
            continue
        reason_parts = []
        if sim_col >= sim_attr:
            reason_parts.append(f"name≈{old_column}")
        elif attribute_name:
            reason_parts.append(f"name≈{attribute_name}")
        if old_type and col.data_type:
            reason_parts.append(f"type {old_type}→{col.data_type}")
        scored.append(
            SchemaDriftRemapCandidate(
                column_name=name,
                data_type=col.data_type,
                score=round(score, 4),
                reason="; ".join(reason_parts) or "similar column",
            )
        )
    scored.sort(key=lambda c: (-c.score, c.column_name))
    top = scored[: max(1, top_k)]
    if not top:
        return None
    return SchemaDriftRemapSuggestion(
        mapping_id=mapping_id,
        attribute_id=attribute_id,
        attribute_name=attribute_name,
        table_name=table_name,
        old_column=old_column,
        candidates=top,
    )
