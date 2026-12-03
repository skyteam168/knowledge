"""R2: summarize live QaTrace grounding / top_score vs configured refuse gates."""

from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import QaTrace


def _percentile(sorted_vals: list[float], p: float) -> float | None:
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    idx = min(len(sorted_vals) - 1, max(0, int(round((len(sorted_vals) - 1) * p))))
    return sorted_vals[idx]


def summarize_scores(
    rows: list[dict[str, Any]],
    *,
    min_score: float,
    confident_score: float,
) -> dict[str, Any]:
    """Offline summary from {grounding, top_score} dicts."""
    by_g = Counter(str(r.get("grounding") or "unknown") for r in rows)
    scores = sorted(
        float(r["top_score"])
        for r in rows
        if isinstance(r.get("top_score"), (int, float))
    )
    below_min = sum(1 for s in scores if s < min_score)
    band = sum(1 for s in scores if min_score <= s < confident_score)
    above = sum(1 for s in scores if s >= confident_score)
    return {
        "traces": len(rows),
        "with_top_score": len(scores),
        "grounding_counts": dict(by_g),
        "score_p50": _percentile(scores, 0.5),
        "score_p90": _percentile(scores, 0.9),
        "below_min": below_min,
        "uncertain_band": band,
        "confident": above,
        "thresholds": {
            "chat_evidence_min_score": min_score,
            "chat_evidence_confident_score": confident_score,
        },
        "suggestion": (
            "若拒答偏多且 p50 贴近 min：可小幅下调 min（步长 0.02）并复跑金标；"
            "若幻觉偏多：上调 min 或提高 confident。变更须 ADR + 评测对照。"
        ),
    }


async def collect_trace_score_rows(
    session: AsyncSession,
    *,
    org_id: str,
    limit: int = 2000,
) -> list[dict[str, Any]]:
    stmt = (
        select(QaTrace)
        .where(QaTrace.org_id == org_id)
        .order_by(QaTrace.created_at.desc())
        .limit(limit)
    )
    out: list[dict[str, Any]] = []
    for tr in (await session.execute(stmt)).scalars().all():
        top = None
        steps = tr.steps if isinstance(tr.steps, dict) else {}
        # answer_service stores top_score in step payloads / timings variously
        for key in ("evidence", "validate", "retrieve", "answer"):
            block = steps.get(key)
            if isinstance(block, dict) and isinstance(block.get("top_score"), (int, float)):
                top = float(block["top_score"])
                break
        if top is None and isinstance(tr.timings, dict):
            maybe = tr.timings.get("top_score")
            if isinstance(maybe, (int, float)):
                top = float(maybe)
        out.append({"grounding": tr.grounding, "top_score": top, "id": tr.id})
    return out
