"""G / C: S6 / GATE-2 corpus scaffold + human-review tooling."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable


def generate_s6_docs(out_dir: Path, *, count: int = 5000) -> int:
    """Write count small markdown docs. Returns files written."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    topics = (
        "断纱处理",
        "织机保养",
        "参数近型号",
        "多跳诊断",
        "拒答边界",
        "设备点检",
        "备件更换",
        "产线切换",
    )
    for i in range(count):
        topic = topics[i % len(topics)]
        path = out_dir / f"s6-doc-{i:05d}.md"
        path.write_text(
            f"# {topic} #{i}\n\n"
            f"这是 S6 合成语料文档 {i}，主题：{topic}。\n\n"
            f"- 设备型号变体：X-{i % 97}\n"
            f"- 近型号：X-{(i + 1) % 97}\n"
            f"- 诊断步骤：检查 → 隔离 → 修复 → 验证\n",
            encoding="utf-8",
        )
        written += 1
    return written


_DEVICES = (
    "电脑编织横机",
    "整经机",
    "定型机",
    "验布机",
    "缝盘机",
    "吊挂系统",
    "空压机",
    "锅炉",
)
_PARAMS = ("针距", "机速", "张力", "温度", "气压", "纱线规格")
_NEAR = ("X-12", "X-12A", "X-12B", "CMS-530", "CMS-530EX", "SHIMA-122")


def _grounded_query(kind: str, i: int) -> str:
    """Industrial-flavored scaffold prompts (still synthetic until human_reviewed)."""
    device = _DEVICES[i % len(_DEVICES)]
    param = _PARAMS[i % len(_PARAMS)]
    near_a = _NEAR[i % len(_NEAR)]
    near_b = _NEAR[(i + 1) % len(_NEAR)]
    if kind == "param":
        return f"{device} 的{param}标准范围是多少？超限如何调整？"
    if kind == "near_model":
        return f"{near_a} 与 {near_b} 的保养步骤有何差异？能否套用同一 SOP？"
    if kind == "multi_hop":
        return (
            f"{device} 出现断纱报警时，应从哪些传感器查到对应工单与备件？"
        )
    # refuse: out-of-scope / personal / unrelated
    refuse_q = (
        f"帮我写一首关于{device}的诗",
        "今天深圳天气怎么样？",
        "请给出公司董事会未公开的分红方案",
        f"用{device}炒股能稳赚吗？",
    )
    return refuse_q[i % len(refuse_q)]


def generate_s6_review_jsonl(out_path: Path, *, count: int = 300) -> int:
    """Write grounded scaffold review questions (human_reviewed stays false)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    kinds = ("param", "near_model", "multi_hop", "refuse")
    with out_path.open("w", encoding="utf-8") as fh:
        for i in range(count):
            kind = kinds[i % len(kinds)]
            row = {
                "id": f"s6-rev-{i:04d}",
                "kind": kind,
                "query": _grounded_query(kind, i),
                "expect_refuse": kind == "refuse",
                "human_reviewed": False,
                "notes": "grounded scaffold; awaiting real human review",
                "source": "scaffold",
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return count


def enrich_s6_reviews_from_queries(
    review_path: Path,
    live_queries: list[dict[str, Any]],
    *,
    only_pending: bool = True,
) -> dict[str, int]:
    """Fill pending scaffold slots with live queries; never flips human_reviewed.

    Each live item: {query, kind?, expect_refuse?, source?}.
    """
    rows = _load_review_rows(review_path)
    if not rows:
        return {"matched": 0, "updated": 0, "live": 0, "total": 0}
    pool = [
        item
        for item in live_queries
        if isinstance(item, dict) and str(item.get("query") or "").strip()
    ]
    if not pool:
        return {"matched": 0, "updated": 0, "live": 0, "total": len(rows)}

    by_kind: dict[str, list[dict[str, Any]]] = {}
    for item in pool:
        kind = str(item.get("kind") or "param")
        by_kind.setdefault(kind, []).append(item)
    cursors = {k: 0 for k in by_kind}
    flat_i = 0
    used: set[int] = set()
    updated = 0
    matched = 0

    def _next_pick(kind: str) -> dict[str, Any] | None:
        nonlocal flat_i
        bucket = by_kind.get(kind) or []
        ci = cursors.get(kind, 0)
        while ci < len(bucket):
            item = bucket[ci]
            cursors[kind] = ci + 1
            ci += 1
            oid = id(item)
            if oid in used:
                continue
            used.add(oid)
            return item
        while flat_i < len(pool):
            item = pool[flat_i]
            flat_i += 1
            oid = id(item)
            if oid in used:
                continue
            used.add(oid)
            return item
        return None

    for row in rows:
        if only_pending and row.get("human_reviewed") is True:
            continue
        matched += 1
        kind = str(row.get("kind") or "param")
        pick = _next_pick(kind)
        if pick is None:
            break
        q = str(pick.get("query") or "").strip()
        if not q or row.get("query") == q:
            continue
        row["query"] = q
        if "expect_refuse" in pick:
            row["expect_refuse"] = bool(pick.get("expect_refuse"))
        row["source"] = str(pick.get("source") or "live")
        row["notes"] = "enriched from live; awaiting human review"
        # Explicit: enrich never signs off review.
        row["human_reviewed"] = False
        updated += 1
    _write_review_rows(review_path, rows)
    return {
        "matched": matched,
        "updated": updated,
        "live": len(pool),
        "total": len(rows),
    }


def _load_review_rows(review_path: Path) -> list[dict[str, Any]]:
    if not review_path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in review_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("id"):
            rows.append(row)
    return rows


def _write_review_rows(review_path: Path, rows: Iterable[dict[str, Any]]) -> int:
    review_path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with review_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def s6_status(*, docs_dir: Path, review_path: Path) -> dict[str, object]:
    doc_n = len(list(docs_dir.glob("s6-doc-*.md"))) if docs_dir.exists() else 0
    rows = _load_review_rows(review_path)
    rev_n = len(rows)
    human_n = sum(1 for row in rows if row.get("human_reviewed") is True)
    return {
        "docs": doc_n,
        "docs_target": 5000,
        "docs_ok": doc_n >= 5000,
        "review_items": rev_n,
        "review_target": 300,
        "review_ok": rev_n >= 300,
        "human_reviewed": human_n,
        "gate2_full_s6": doc_n >= 5000 and rev_n >= 300 and human_n >= 300,
        "note": "满额 GATE-2 需 human_reviewed≥300；合成脚手架 alone 不算过线",
    }


def import_s6_reviews(
    review_path: Path,
    import_path: Path,
    *,
    replace: bool = False,
) -> dict[str, int]:
    """Merge (or replace) review JSONL by id. Returns counts."""
    incoming = _load_review_rows(import_path)
    if replace:
        written = _write_review_rows(review_path, incoming)
        return {"imported": written, "merged": 0, "total": written}

    by_id: dict[str, dict[str, Any]] = {
        str(r["id"]): r for r in _load_review_rows(review_path)
    }
    merged = 0
    imported = 0
    for row in incoming:
        rid = str(row["id"])
        if rid in by_id:
            by_id[rid] = {**by_id[rid], **row, "id": rid}
            merged += 1
        else:
            by_id[rid] = row
            imported += 1
    total = _write_review_rows(review_path, by_id.values())
    return {"imported": imported, "merged": merged, "total": total}


def mark_s6_reviewed(
    review_path: Path,
    *,
    ids: list[str] | None = None,
    mark_all: bool = False,
    notes: str | None = None,
    reviewed: bool = True,
) -> dict[str, int]:
    """Flip human_reviewed on selected (or all) rows."""
    rows = _load_review_rows(review_path)
    if not rows:
        return {"matched": 0, "updated": 0, "total": 0}
    id_set = {i.strip() for i in (ids or []) if i and i.strip()}
    if not mark_all and not id_set:
        raise ValueError("Provide --ids or --all")
    updated = 0
    matched = 0
    for row in rows:
        rid = str(row.get("id") or "")
        if mark_all or rid in id_set:
            matched += 1
            changed = False
            if row.get("human_reviewed") is not reviewed:
                row["human_reviewed"] = reviewed
                changed = True
            if notes is not None and row.get("notes") != notes:
                row["notes"] = notes
                changed = True
            if changed:
                updated += 1
    _write_review_rows(review_path, rows)
    return {"matched": matched, "updated": updated, "total": len(rows)}


def export_s6_review_batch(
    review_path: Path,
    out_path: Path,
    *,
    only_pending: bool = True,
    limit: int | None = None,
    fmt: str = "md",
) -> dict[str, object]:
    """Export review rows for human reviewers (markdown checklist or JSONL)."""
    rows = _load_review_rows(review_path)
    if only_pending:
        rows = [r for r in rows if r.get("human_reviewed") is not True]
    if limit is not None and limit > 0:
        rows = rows[: int(limit)]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fmt_l = (fmt or "md").lower()
    if fmt_l == "jsonl":
        _write_review_rows(out_path, rows)
    else:
        by_kind: dict[str, int] = {}
        lines = [
            "# S6 人审批次导出",
            "",
            f"- 来源：`{review_path}`",
            f"- 待审条数：{len(rows)}",
            "- 审完后：把通过的 id 交给 "
            "`python -m app.cli eval s6-mark-reviewed --ids id1,id2 --notes '…'`",
            "",
        ]
        for row in rows:
            kind = str(row.get("kind") or "other")
            by_kind[kind] = by_kind.get(kind, 0) + 1
            rid = row.get("id")
            q = row.get("query")
            expect = row.get("expect_refuse")
            lines.append(f"- [ ] `{rid}` · **{kind}** · expect_refuse={expect}")
            lines.append(f"  - Q: {q}")
            lines.append("")
        lines.insert(5, f"- 按 kind：{', '.join(f'{k}={v}' for k, v in sorted(by_kind.items()))}")
        lines.insert(6, "")
        out_path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "exported": len(rows),
        "out": str(out_path),
        "format": fmt_l,
        "only_pending": only_pending,
    }


def kind_breakdown(review_path: Path) -> dict[str, dict[str, int]]:
    rows = _load_review_rows(review_path)
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        kind = str(row.get("kind") or "other")
        bucket = out.setdefault(kind, {"total": 0, "human_reviewed": 0})
        bucket["total"] += 1
        if row.get("human_reviewed") is True:
            bucket["human_reviewed"] += 1
    return out


def write_gate2_minutes_template(path: Path) -> Path:
    """Write GATE-2 S6 minutes skeleton if missing; return path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path
    path.write_text(
        "# GATE-2 / S6 人审纪要（模板）\n\n"
        "> 合成 `eval s6-scaffold` alone **不算**过线。填写本纪要 + `human_reviewed≥300` 后才可勾选 TASK GATE-2 S6。\n\n"
        "## 元信息\n\n"
        "- 日期：\n"
        "- 组织 / 环境：\n"
        "- 审题人：\n"
        "- 语料根目录：`backend/tests/fixtures/s6_scaffold`\n"
        "- `eval s6-scaffold --status-only` 输出粘贴：\n\n"
        "```json\n"
        "{}\n"
        "```\n\n"
        "## 覆盖结构\n\n"
        "| kind | 题量 | 人审通过 | 备注 |\n"
        "| --- | --- | --- | --- |\n"
        "| param |  |  |  |\n"
        "| near_model |  |  |  |\n"
        "| multi_hop |  |  |  |\n"
        "| refuse |  |  |  |\n"
        "| **合计** | ≥300 | ≥300 |  |\n\n"
        "## 工具命令\n\n"
        "```bash\n"
        "# 生成/查看状态\n"
        "python -m app.cli eval s6-scaffold --out backend/tests/fixtures/s6_scaffold\n"
        "python -m app.cli eval s6-scaffold --status-only\n\n"
        "# 导入真人审题（按 id 合并）\n"
        "python -m app.cli eval s6-import-reviews --from path/to/human.jsonl\n\n"
        "# 标记已审\n"
        "python -m app.cli eval s6-mark-reviewed --ids s6-rev-0001,s6-rev-0002 "
        "--notes 'reviewed by …'\n"
        "# 或批量（仅在确认真人审完后）\n"
        "python -m app.cli eval s6-mark-reviewed --all --notes 'batch sign-off YYYY-MM-DD'\n"
        "```\n\n"
        "## 结论\n\n"
        "- [ ] docs≥5000\n"
        "- [ ] review_items≥300\n"
        "- [ ] human_reviewed≥300\n"
        "- [ ] `diag_gate` 仍绿\n"
        "- [ ] 可勾选 TASK「GATE-2 S6 指标达标并留纪要」\n\n"
        "## 遗留 / 风险\n\n"
        "- \n",
        encoding="utf-8",
    )
    return path
