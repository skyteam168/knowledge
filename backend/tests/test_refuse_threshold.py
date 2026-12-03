"""R2: refuse threshold summary helpers."""

from __future__ import annotations

from app.services.evaluation.refuse_threshold import summarize_scores


def test_tc_summarize_scores_bands() -> None:
    rows = [
        {"grounding": "no_evidence", "top_score": 0.1},
        {"grounding": "uncertain", "top_score": 0.35},
        {"grounding": "grounded", "top_score": 0.7},
        {"grounding": "grounded", "top_score": None},
    ]
    out = summarize_scores(rows, min_score=0.2, confident_score=0.5)
    assert out["traces"] == 4
    assert out["with_top_score"] == 3
    assert out["below_min"] == 1
    assert out["uncertain_band"] == 1
    assert out["confident"] == 1
    assert out["grounding_counts"]["no_evidence"] == 1
