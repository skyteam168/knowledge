"""Evaluate ontology eng data-rule violation predicates (QONT7)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.models.ontology_eng import (
    OntologyDataRuleCombinator,
    OntologyDataRuleConditionKind,
)

_RANGE_OPS = {"gt", "gte", "lt", "lte", "eq", "neq"}


def is_empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    if isinstance(value, (list, dict)) and len(value) == 0:
        return True
    return False


def condition_violated(
    kind: str,
    field_code: str,
    config: dict[str, Any] | None,
    attrs: dict[str, Any],
    *,
    enabled_enum_keys: set[str] | None = None,
) -> bool:
    """Return True when this condition is a violation against attrs."""
    value = attrs.get(field_code)
    cfg = dict(config or {})

    if kind == OntologyDataRuleConditionKind.REQUIRED.value:
        return is_empty(value)

    if kind == OntologyDataRuleConditionKind.ENUM.value:
        if is_empty(value):
            return True
        allowed = enabled_enum_keys
        if allowed is None:
            raw = cfg.get("values") or cfg.get("keys") or []
            allowed = {str(v) for v in raw}
        return str(value).strip() not in allowed

    if kind == OntologyDataRuleConditionKind.RANGE.value:
        op = str(cfg.get("op") or "").strip().lower()
        if op not in _RANGE_OPS:
            return False
        if is_empty(value):
            return False
        value_type = str(cfg.get("value_type") or "decimal").strip().lower()
        try:
            if value_type == "integer":
                left = int(value)
                right = int(cfg["value"])
            else:
                left = Decimal(str(value))
                right = Decimal(str(cfg["value"]))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            return True
        if op == "gt":
            return left > right
        if op == "gte":
            return left >= right
        if op == "lt":
            return left < right
        if op == "lte":
            return left <= right
        if op == "eq":
            return left == right
        return left != right

    if kind == OntologyDataRuleConditionKind.FORMAT.value:
        if is_empty(value):
            return False
        pattern = str(cfg.get("pattern") or "%Y-%m-%d").strip()
        text = str(value).strip()
        try:
            datetime.strptime(text, pattern)
            return False
        except ValueError:
            return True

    return False


def rule_failed(combinator: str, violations: list[bool]) -> bool:
    if not violations:
        return False
    if combinator == OntologyDataRuleCombinator.AND.value:
        return all(violations)
    return any(violations)
