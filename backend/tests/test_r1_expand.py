"""R1: spot-check expand (template / S6 / live)."""

from __future__ import annotations

import json
from pathlib import Path

from app.services.evaluation.r1_expand import (
    dedupe_live_candidates,
    expand_r1_spotcheck,
    rows_from_live,
)
from app.services.evaluation.s6_scaffold import generate_s6_review_jsonl


def test_td_r1_expand_from_template(tmp_path: Path) -> None:
    out = tmp_path / "r1.jsonl"
    result = expand_r1_spotcheck(out_path=out, from_s6=None, count=24)
    assert result["wrote"] == 24
    assert result["source"] == "template"
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 24
    assert all(r["human_reviewed"] is False for r in rows)


def test_td_r1_expand_samples_s6(tmp_path: Path) -> None:
    s6 = tmp_path / "review.jsonl"
    generate_s6_review_jsonl(s6, count=40)
    out = tmp_path / "r1.jsonl"
    result = expand_r1_spotcheck(out_path=out, from_s6=s6, count=20, seed=7)
    assert result["wrote"] == 20
    assert result["source"] == "s6_sample"
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert len({r["s6_id"] for r in rows}) == 20


def test_tb_r1_live_dedupe_and_top_up_s6(tmp_path: Path) -> None:
    live = [
        {"source": "feedback", "source_id": "m1", "query": "断纱怎么处理？"},
        {"source": "gap", "source_id": "g1", "query": "断纱怎么处理？"},  # dup
        {
            "source": "trace",
            "source_id": "t1",
            "query": "今天北京天气？",
            "kind": "refuse",
            "expect_refuse": True,
        },
        {"source": "feedback", "source_id": "m2", "query": "近型号 X-12 参数如何设定？"},
    ]
    deduped = dedupe_live_candidates(live)
    assert len(deduped) == 3

    s6 = tmp_path / "review.jsonl"
    generate_s6_review_jsonl(s6, count=40)
    out = tmp_path / "r1.jsonl"
    result = expand_r1_spotcheck(
        out_path=out,
        from_s6=s6,
        live_candidates=live,
        count=20,
        seed=1,
    )
    assert result["source"] == "live+s6_sample"
    assert result["wrote"] == 20
    assert result["live_pool"] == 3
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    live_n = sum(1 for r in rows if r.get("live_id"))
    assert live_n == 3
    assert any(r["expect_refuse"] for r in rows if r.get("live_id"))
    assert any("近型号" in r["query"] for r in rows)


def test_tb_r1_live_sample_count() -> None:
    live = [
        {"source": "gap", "source_id": f"g{i}", "query": f"真实问题 {i} 备件如何更换？"}
        for i in range(40)
    ]
    rows, source = rows_from_live(live, count=24, seed=3)
    assert source == "live"
    assert len(rows) == 24
    assert len({r["query"] for r in rows}) == 24
