"""Business datatype definition and value validation (QONT3.2 / QONT3.4)."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.exceptions import ValidationAppError
from app.models.ontology_eng import OntologyDatatypeKind

_DATE_TOKEN_RE = re.compile(r"%[A-Za-z]")
_ALLOWED_DATE_TOKENS = {
    "%Y",
    "%y",
    "%m",
    "%d",
    "%H",
    "%M",
    "%S",
    "%b",
    "%B",
    "%a",
    "%A",
}
_KINDS = {k.value for k in OntologyDatatypeKind}


def normalize_datatype_config(kind: str, config: dict[str, Any] | None) -> dict[str, Any]:
    """Validate template definition; return normalized config dict."""
    if kind not in _KINDS:
        raise ValidationAppError(f"unsupported datatype kind: {kind}")
    raw = dict(config or {})

    if kind == OntologyDatatypeKind.TEXT.value:
        max_length = raw.get("max_length")
        if not isinstance(max_length, int) or max_length <= 0:
            raise ValidationAppError("text max_length must be a positive integer")
        out: dict[str, Any] = {"max_length": max_length}
        fmt = raw.get("format")
        if fmt is not None:
            if not isinstance(fmt, str) or not fmt.strip():
                raise ValidationAppError("text format must be a non-empty string")
            out["format"] = fmt.strip()
        return out

    if kind == OntologyDatatypeKind.INTEGER.value:
        out = {}
        if raw.get("unit") is not None:
            out["unit"] = str(raw["unit"]).strip() or None
            if out["unit"] is None:
                out.pop("unit")
        for key in ("min", "max"):
            if key in raw and raw[key] is not None:
                try:
                    out[key] = int(raw[key])
                except (TypeError, ValueError) as exc:
                    raise ValidationAppError(f"integer {key} must be an integer") from exc
        if "min" in out and "max" in out and out["min"] > out["max"]:
            raise ValidationAppError("integer min cannot exceed max")
        return out

    if kind == OntologyDatatypeKind.DECIMAL.value:
        try:
            precision = int(raw["precision"])
            scale = int(raw["scale"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationAppError(
                "decimal requires integer precision and scale"
            ) from exc
        if precision <= 0:
            raise ValidationAppError("decimal precision must be positive")
        if scale < 0 or scale > precision:
            raise ValidationAppError(
                "decimal scale must be between 0 and precision inclusive"
            )
        out = {"precision": precision, "scale": scale}
        if raw.get("unit") is not None:
            unit = str(raw["unit"]).strip()
            if unit:
                out["unit"] = unit
        for key in ("min", "max"):
            if key in raw and raw[key] is not None:
                try:
                    out[key] = float(raw[key])
                except (TypeError, ValueError) as exc:
                    raise ValidationAppError(f"decimal {key} must be a number") from exc
        if "min" in out and "max" in out and out["min"] > out["max"]:
            raise ValidationAppError("decimal min cannot exceed max")
        return out

    if kind == OntologyDatatypeKind.BOOLEAN.value:
        true_label = str(raw.get("true_label") or "true").strip() or "true"
        false_label = str(raw.get("false_label") or "false").strip() or "false"
        return {"true_label": true_label, "false_label": false_label}

    if kind == OntologyDatatypeKind.DATE.value:
        display_format = str(raw.get("display_format") or "").strip()
        if not display_format:
            raise ValidationAppError("date display_format is required")
        tokens = _DATE_TOKEN_RE.findall(display_format)
        if not tokens or any(tok not in _ALLOWED_DATE_TOKENS for tok in tokens):
            raise ValidationAppError("date display_format must be a valid strftime pattern")
        out = {"display_format": display_format}
        for key in ("min_date", "max_date"):
            if key in raw and raw[key] is not None:
                out[key] = _parse_date_str(str(raw[key]), key)
        if "min_date" in out and "max_date" in out and out["min_date"] > out["max_date"]:
            raise ValidationAppError("date min_date cannot exceed max_date")
        return out

    # enum
    enum_id = raw.get("enum_id")
    if not isinstance(enum_id, str) or not enum_id.strip():
        raise ValidationAppError("enum datatype requires enum_id")
    return {"enum_id": enum_id.strip()}


def validate_value_against_config(
    kind: str,
    config: dict[str, Any],
    value: Any,
    *,
    enabled_enum_keys: set[str] | None = None,
) -> None:
    """Reject values that violate a business datatype definition."""
    if kind == OntologyDatatypeKind.TEXT.value:
        text = "" if value is None else str(value)
        if len(text) > int(config["max_length"]):
            raise ValidationAppError("value exceeds text max_length")
        pattern = config.get("format")
        if pattern and not re.fullmatch(pattern, text):
            raise ValidationAppError("value does not match text format")
        return

    if kind == OntologyDatatypeKind.INTEGER.value:
        try:
            num = int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationAppError("value must be an integer") from exc
        if "min" in config and num < int(config["min"]):
            raise ValidationAppError("value below integer min")
        if "max" in config and num > int(config["max"]):
            raise ValidationAppError("value above integer max")
        return

    if kind == OntologyDatatypeKind.DECIMAL.value:
        try:
            dec = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationAppError("value must be a decimal number") from exc
        scale = int(config["scale"])
        precision = int(config["precision"])
        if dec.as_tuple().exponent < -scale:
            raise ValidationAppError("value exceeds decimal scale")
        digits = len(dec.as_tuple().digits)
        if digits > precision:
            raise ValidationAppError("value exceeds decimal precision")
        if "min" in config and dec < Decimal(str(config["min"])):
            raise ValidationAppError("value below decimal min")
        if "max" in config and dec > Decimal(str(config["max"])):
            raise ValidationAppError("value above decimal max")
        return

    if kind == OntologyDatatypeKind.BOOLEAN.value:
        if isinstance(value, bool):
            return
        text = str(value).strip().lower()
        allowed = {
            config.get("true_label", "true").lower(),
            config.get("false_label", "false").lower(),
            "true",
            "false",
            "1",
            "0",
        }
        if text not in allowed:
            raise ValidationAppError("value is not a valid boolean")
        return

    if kind == OntologyDatatypeKind.DATE.value:
        parsed = _coerce_date(value)
        if "min_date" in config and parsed.isoformat() < str(config["min_date"]):
            raise ValidationAppError("value before min_date")
        if "max_date" in config and parsed.isoformat() > str(config["max_date"]):
            raise ValidationAppError("value after max_date")
        return

    if kind == OntologyDatatypeKind.ENUM.value:
        key = str(value).strip()
        allowed = enabled_enum_keys or set()
        if key not in allowed:
            raise ValidationAppError("value is not an enabled enum key")
        return

    raise ValidationAppError(f"unsupported datatype kind: {kind}")


def _parse_date_str(raw: str, field: str) -> str:
    try:
        return date.fromisoformat(raw.strip()).isoformat()
    except ValueError as exc:
        raise ValidationAppError(f"{field} must be ISO date YYYY-MM-DD") from exc


def _coerce_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise ValidationAppError("value must be an ISO date YYYY-MM-DD") from exc
