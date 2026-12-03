"""Optional outbound webhook for schema_drift_invalid (WeCom/DingTalk gateway URL)."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


async def post_schema_drift_webhook(
    *,
    url: str,
    title: str,
    body: str,
    link: str,
    org_id: str,
    source_id: str,
    timeout_seconds: float = 5.0,
) -> bool:
    """POST a compact JSON payload. Returns True on HTTP 2xx. Never raises."""
    target = (url or "").strip()
    if not target:
        return False
    payload: dict[str, Any] = {
        "kind": "schema_drift_invalid",
        "title": title,
        "body": body,
        "link": link,
        "org_id": org_id,
        "source_id": source_id,
        # Common bot gateway shapes (ignored by generic receivers)
        "msgtype": "text",
        "text": {"content": f"{title}\n{body}\n{link}"},
    }
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.post(target, json=payload)
        if 200 <= resp.status_code < 300:
            return True
        logger.warning(
            "schema_drift_webhook_non_2xx",
            extra={"status": resp.status_code, "url": target[:120]},
        )
        return False
    except Exception as exc:  # noqa: BLE001 — outbound must not break drift
        logger.warning(
            "schema_drift_webhook_failed",
            extra={"error": str(exc), "url": target[:120]},
        )
        return False
