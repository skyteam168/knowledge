"""G / C: S6 corpus scaffold + human-review tooling."""

from __future__ import annotations

import json
from pathlib import Path

from app.services.evaluation.s6_scaffold import (
    enrich_s6_reviews_from_queries,
    export_s6_review_batch,
    generate_s6_docs,
    generate_s6_review_jsonl,
    import_s6_reviews,
    kind_breakdown,
    mark_s6_reviewed,
    s6_status,
    write_gate2_minutes_template,
)


def test_tg_s6_scaffold_counts(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    review = tmp_path / "review.jsonl"
    assert generate_s6_docs(docs, count=12) == 12
    assert generate_s6_review_jsonl(review, count=8) == 8
    st = s6_status(docs_dir=docs, review_path=review)
    assert st["docs"] == 12
    assert st["review_items"] == 8
    assert st["docs_ok"] is False
    assert st["gate2_full_s6"] is False


def test_tg_s6_scaffold_meets_targets(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    review = tmp_path / "review.jsonl"
    generate_s6_docs(docs, count=5000)
    generate_s6_review_jsonl(review, count=300)
    st = s6_status(docs_dir=docs, review_path=review)
    assert st["docs_ok"] is True
    assert st["review_ok"] is True
    # synthetic rows are not human-reviewed
    assert st["gate2_full_s6"] is False


def test_tc_import_and_mark_reviewed_enables_gate2(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    review = tmp_path / "review.jsonl"
    generate_s6_docs(docs, count=5000)
    generate_s6_review_jsonl(review, count=300)

    incoming = tmp_path / "human.jsonl"
    incoming.write_text(
        json.dumps(
            {
                "id": "s6-rev-0000",
                "kind": "param",
                "query": "真人审题替换",
                "expect_refuse": False,
                "human_reviewed": False,
                "notes": "imported",
            },
            ensure_ascii=False,
        )
        + "\n"
        + json.dumps(
            {
                "id": "human-extra-1",
                "kind": "refuse",
                "query": "越界问题应拒答",
                "expect_refuse": True,
                "human_reviewed": False,
                "notes": "new",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    stats = import_s6_reviews(review, incoming)
    assert stats["merged"] == 1
    assert stats["imported"] == 1
    assert stats["total"] == 301

    mark = mark_s6_reviewed(review, mark_all=True, notes="sign-off test")
    assert mark["updated"] == 301
    st = s6_status(docs_dir=docs, review_path=review)
    assert st["human_reviewed"] == 301
    assert st["gate2_full_s6"] is True


def test_tc_mark_by_ids_only(tmp_path: Path) -> None:
    review = tmp_path / "review.jsonl"
    generate_s6_review_jsonl(review, count=5)
    mark = mark_s6_reviewed(
        review, ids=["s6-rev-0001", "s6-rev-0003"], notes="partial"
    )
    assert mark["matched"] == 2
    assert mark["updated"] == 2
    rows = [
        json.loads(line)
        for line in review.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    flagged = {r["id"] for r in rows if r.get("human_reviewed") is True}
    assert flagged == {"s6-rev-0001", "s6-rev-0003"}


def test_tc_minutes_template_written_once(tmp_path: Path) -> None:
    path = tmp_path / "gate2-s6-minutes.md"
    first = write_gate2_minutes_template(path)
    assert first.exists()
    body = first.read_text(encoding="utf-8")
    assert "human_reviewed≥300" in body
    first.write_text("custom\n", encoding="utf-8")
    write_gate2_minutes_template(path)
    assert path.read_text(encoding="utf-8") == "custom\n"


def test_ta_export_pending_markdown(tmp_path: Path) -> None:
    review = tmp_path / "review.jsonl"
    generate_s6_review_jsonl(review, count=8)
    mark_s6_reviewed(review, ids=["s6-rev-0000"], notes="done")
    out = tmp_path / "batch.md"
    stats = export_s6_review_batch(review, out, only_pending=True, limit=3, fmt="md")
    assert stats["exported"] == 3
    text = out.read_text(encoding="utf-8")
    assert "s6-rev-0000" not in text
    assert "s6-rev-0001" in text
    kinds = kind_breakdown(review)
    assert kinds["param"]["human_reviewed"] >= 1


def test_tg_grounded_scaffold_not_placeholder(tmp_path: Path) -> None:
    review = tmp_path / "review.jsonl"
    generate_s6_review_jsonl(review, count=4)
    rows = [
        json.loads(line)
        for line in review.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert all("合成审题" not in str(r.get("query")) for r in rows)
    assert all(r.get("human_reviewed") is False for r in rows)


def test_tc_enrich_from_live_never_marks_reviewed(tmp_path: Path) -> None:
    review = tmp_path / "review.jsonl"
    generate_s6_review_jsonl(review, count=4)
    mark_s6_reviewed(review, ids=["s6-rev-0000"], notes="already done")
    stats = enrich_s6_reviews_from_queries(
        review,
        [
            {
                "query": "live Q for param slot",
                "kind": "param",
                "expect_refuse": False,
                "source": "feedback",
            },
            {
                "query": "live refuse Q",
                "kind": "refuse",
                "expect_refuse": True,
                "source": "trace",
            },
        ],
        only_pending=True,
    )
    assert stats["updated"] >= 1
    rows = {
        json.loads(line)["id"]: json.loads(line)
        for line in review.read_text(encoding="utf-8").splitlines()
        if line.strip()
    }
    assert rows["s6-rev-0000"]["human_reviewed"] is True
    assert rows["s6-rev-0000"]["query"] != "live Q for param slot"
    pending = [r for r in rows.values() if r["id"] != "s6-rev-0000"]
    assert any(r.get("source") == "feedback" or r.get("source") == "trace" for r in pending)
    assert all(r.get("human_reviewed") is False for r in pending)
