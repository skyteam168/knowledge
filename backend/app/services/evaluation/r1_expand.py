"""R1: build a small human spot-check JSONL (live Q&A / S6 / template)."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

_KINDS = ("param", "near_model", "multi_hop", "refuse")
_REFUSE_GROUNDING = frozenset({"no_evidence", "out_of_scope", "chitchat", "low_grounding"})


def _template_rows(count: int) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for i in range(count):
        kind = _KINDS[i % len(_KINDS)]
        rows.append(
            {
                "id": f"r1-spot-{i:03d}",
                "kind": kind,
                "query": f"[R1/{kind}] 抽检 {i}：真实提问占位，请替换为生产日志/缺口问题",
                "expect_refuse": kind == "refuse",
                "human_reviewed": False,
                "source": "template",
                "notes": "R1 scaffold; replace with real user questions",
            }
        )
    return rows


def _load_s6(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("query"):
            rows.append(row)
    return rows


def _norm_query(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _infer_kind(query: str, *, hint: str | None = None, index: int = 0) -> str:
    if hint in _KINDS:
        return hint
    q = query.lower()
    if any(k in q for k in ("拒答", "无关", "天气", "股价", "笑话")):
        return "refuse"
    if any(k in q for k in ("近型号", "近似", "类似型号", "换型")):
        return "near_model"
    if any(k in q for k in ("然后", "接着", "导致", "根因", "备件", "工单")):
        return "multi_hop"
    if any(k in q for k in ("参数", "设定", "转速", "张力", "温度")):
        return "param"
    return _KINDS[index % len(_KINDS)]


def dedupe_live_candidates(
    candidates: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep first occurrence per normalized query."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in candidates:
        query = str(row.get("query") or "").strip()
        if not query:
            continue
        key = _norm_query(query)
        if key in seen:
            continue
        seen.add(key)
        out.append({**row, "query": query})
    return out


def rows_from_live(
    candidates: Sequence[dict[str, Any]],
    *,
    count: int,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], str]:
    """Sample live candidates into R1 spot-check rows."""
    pool = dedupe_live_candidates(candidates)
    if not pool:
        return [], "empty"
    rng = random.Random(seed)
    if len(pool) <= count:
        chosen = list(pool)
    else:
        chosen = rng.sample(pool, count)
    rows: list[dict[str, Any]] = []
    for i, row in enumerate(chosen):
        kind = _infer_kind(
            str(row["query"]),
            hint=str(row.get("kind") or "") or None,
            index=i,
        )
        expect = bool(row.get("expect_refuse")) if "expect_refuse" in row else kind == "refuse"
        rows.append(
            {
                "id": f"r1-spot-{i:03d}",
                "kind": kind,
                "query": row["query"],
                "expect_refuse": expect,
                "human_reviewed": False,
                "source": str(row.get("source") or "live"),
                "live_id": row.get("source_id") or row.get("id"),
                "notes": str(
                    row.get("notes")
                    or "R1 spot-check from live Q&A; mark after human review"
                ),
            }
        )
    return rows, "live"


async def collect_live_candidates(
    session: AsyncSession,
    *,
    org_id: str,
    sources: Iterable[str] = ("feedback", "gap", "trace"),
    limit_per_source: int = 200,
) -> list[dict[str, Any]]:
    """Pull real questions from upvoted answers, gaps, and refuse-like traces."""
    from app.models.chat import (
        FeedbackRating,
        GapStatus,
        KnowledgeGap,
        Message,
        MessageFeedback,
        MessageRole,
        MessageStatus,
        QaTrace,
    )

    wanted = {s.strip().lower() for s in sources if s and s.strip()}
    out: list[dict[str, Any]] = []

    if "feedback" in wanted:
        upvoted = select(MessageFeedback.message_id).where(
            MessageFeedback.org_id == org_id,
            MessageFeedback.rating == FeedbackRating.UP.value,
        )
        stmt = (
            select(Message, QaTrace.query)
            .outerjoin(QaTrace, QaTrace.id == Message.trace_id)
            .where(
                Message.org_id == org_id,
                Message.role == MessageRole.ASSISTANT.value,
                Message.status == MessageStatus.DONE.value,
                Message.id.in_(upvoted),
            )
            .order_by(Message.created_at.desc())
            .limit(limit_per_source)
        )
        for message, query in (await session.execute(stmt)).all():
            q = (query or message.rewritten_query or "").strip()
            if not q:
                continue
            out.append(
                {
                    "source": "feedback",
                    "source_id": message.id,
                    "query": q,
                    "kind": "param",
                    "expect_refuse": False,
                    "notes": "from upvoted assistant answer",
                }
            )

    if "gap" in wanted:
        stmt = (
            select(KnowledgeGap)
            .where(
                KnowledgeGap.org_id == org_id,
                KnowledgeGap.status.in_(
                    [
                        GapStatus.OPEN.value,
                        GapStatus.IN_REVIEW.value,
                        GapStatus.RESOLVED.value,
                    ]
                ),
            )
            .order_by(KnowledgeGap.last_seen_at.desc(), KnowledgeGap.id)
            .limit(limit_per_source)
        )
        for gap in (await session.execute(stmt)).scalars().all():
            q = (gap.query or "").strip()
            if not q:
                continue
            refuse = gap.status != GapStatus.RESOLVED.value
            out.append(
                {
                    "source": "gap",
                    "source_id": gap.id,
                    "query": q,
                    "kind": "refuse" if refuse else "param",
                    "expect_refuse": refuse,
                    "notes": f"gap status={gap.status} type={gap.gap_type}",
                }
            )

    if "trace" in wanted:
        stmt = (
            select(QaTrace)
            .where(
                QaTrace.org_id == org_id,
                QaTrace.grounding.in_(sorted(_REFUSE_GROUNDING)),
            )
            .order_by(QaTrace.created_at.desc())
            .limit(limit_per_source)
        )
        for tr in (await session.execute(stmt)).scalars().all():
            q = (tr.query or "").strip()
            if not q:
                continue
            out.append(
                {
                    "source": "trace",
                    "source_id": tr.id,
                    "query": q,
                    "kind": "refuse",
                    "expect_refuse": True,
                    "notes": f"qa_trace grounding={tr.grounding}",
                }
            )

    return out


def _rows_from_s6(
    pool: Sequence[dict[str, Any]],
    *,
    count: int,
    seed: int,
    start_index: int = 0,
    exclude_queries: set[str] | None = None,
) -> list[dict[str, Any]]:
    exclude = exclude_queries or set()
    filtered = [
        row
        for row in pool
        if row.get("query") and _norm_query(str(row["query"])) not in exclude
    ]
    if not filtered:
        return []
    rng = random.Random(seed)
    need = min(count, len(filtered))
    chosen = list(filtered) if len(filtered) <= need else rng.sample(filtered, need)
    rows: list[dict[str, Any]] = []
    for i, row in enumerate(chosen):
        idx = start_index + i
        rows.append(
            {
                "id": f"r1-spot-{idx:03d}",
                "kind": row.get("kind") or _KINDS[idx % len(_KINDS)],
                "query": row.get("query"),
                "expect_refuse": bool(row.get("expect_refuse")),
                "human_reviewed": False,
                "source": "s6_sample",
                "s6_id": row.get("id"),
                "notes": "R1 spot-check sampled from S6; mark after human review",
            }
        )
    return rows


def expand_r1_spotcheck(
    *,
    out_path: Path,
    from_s6: Path | None = None,
    live_candidates: Sequence[dict[str, Any]] | None = None,
    count: int = 24,
    seed: int = 42,
) -> dict[str, Any]:
    """Write ≥20 spot-check rows. Prefer live; top up from S6 then template."""
    count = max(20, min(int(count), 100))
    live_pool_n = len(dedupe_live_candidates(live_candidates or []))
    rows: list[dict[str, Any]] = []
    parts: list[str] = []

    if live_candidates:
        live_rows, live_src = rows_from_live(live_candidates, count=count, seed=seed)
        if live_rows:
            rows.extend(live_rows)
            parts.append(live_src)

    if len(rows) < count:
        s6_pool = _load_s6(from_s6) if from_s6 is not None else []
        exclude = {_norm_query(str(r["query"])) for r in rows}
        pad = _rows_from_s6(
            s6_pool,
            count=count - len(rows),
            seed=seed + 1,
            start_index=len(rows),
            exclude_queries=exclude,
        )
        if pad:
            rows.extend(pad)
            parts.append("s6_sample")

    if len(rows) < count:
        pad_n = count - len(rows)
        tmpl = _template_rows(pad_n)
        for i, row in enumerate(tmpl):
            row["id"] = f"r1-spot-{len(rows) + i:03d}"
        rows.extend(tmpl)
        parts.append("template")

    source = "+".join(parts) if parts else "template"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {
        "wrote": len(rows),
        "out": str(out_path),
        "source": source,
        "live_pool": live_pool_n,
        "note": "R1 需 20～30 题人审抽检；可与 S6 合并记账",
    }
