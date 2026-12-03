"""QONT8.2: four-round parse pipeline with a replaceable fake model."""

from __future__ import annotations

import asyncio
import json
import re

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.storage import MemoryStorage
from app.models.base import new_id
from app.schemas.ontology_eng import OntologyEngAiTaskCreate, OntologyProjectCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService

ORG = "org-ontology-qont82"

FIXTURE = """# 仓库管理

仓库存放零件。

## 术语

仓库（Warehouse，WH）是存储地点。

| 状态 | 含义 |
| --- | --- |
| 在库 | 可用 |

## 类型

零件属于库存项，数量必须大于 0。
""".encode()


class FixtureModel:
    def __init__(self, *, stall_round: int | None = None, stall_seconds: float = 0) -> None:
        self.model_name = "fake-ontology"
        self.stall_round = stall_round
        self.stall_seconds = stall_seconds
        self.calls: list[int] = []

    async def complete(self, *, round_no: int, system: str, user: str) -> str:
        del system
        self.calls.append(round_no)
        if self.stall_round == round_no:
            await asyncio.sleep(self.stall_seconds)
        paragraphs = re.findall(r"\[(e\d+) paragraph ", user)
        refs = re.findall(r"\[(e\d+) ", user)
        ref = paragraphs[0] if paragraphs else (refs[0] if refs else "e1")
        kinds = {
            1: ("goal", "term", "enum"),
            2: ("type",),
            3: ("attribute", "relation"),
            4: ("axiom", "data_rule"),
        }[round_no]
        candidates = [
            {
                "kind": kind,
                "name": f"{kind}-from-doc",
                "payload": {"name": f"{kind}-from-doc"},
                "evidence_refs": [ref, "e-missing"],
            }
            for kind in kinds
        ]
        return json.dumps(
            {
                "thinking": f"round {round_no} read {ref}",
                "summary": f"round {round_no} extracted {len(candidates)}",
                "candidates": candidates,
            },
            ensure_ascii=False,
        )


class FailOnRound(FixtureModel):
    async def complete(self, *, round_no: int, system: str, user: str) -> str:
        if round_no == 2:
            raise RuntimeError("boom")
        return await super().complete(round_no=round_no, system=system, user=user)


def _ctx(org_id: str = ORG) -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=org_id,
        username="steward",
        display_name="Steward",
        principals=Principals(org_id, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=org_id, actor_id=uid, actor_name="Steward")
    )


@pytest.fixture
def eng(session: AsyncSession) -> OntologyEngService:
    return OntologyEngService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60), storage=MemoryStorage()
    )


async def _task(eng: OntologyEngService) -> str:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"pipe-{new_id()[:8]}",
            namespace=f"https://example.com/onto/pipe-{new_id()[:8]}#",
        )
    )
    version_id = (await eng.list_versions(project.id))[0].id
    task = await eng.create_ai_task(
        project.id,
        version_id,
        OntologyEngAiTaskCreate(name="parse", description="fixture"),
    )
    await eng.attach_ai_task_upload(task.id, file_name="warehouse.md", content=FIXTURE)
    return task.id


async def test_four_rounds_keep_candidates_out_of_published(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    del session
    model = FixtureModel()
    eng.parse_model = model
    task_id = await _task(eng)
    project_id = (await eng.list_projects())[0].id
    version_id = (await eng.list_versions(project_id))[0].id

    parsed = await eng.start_ai_task_parse(task_id)
    assert parsed.status == "succeeded"
    assert parsed.fail_reason is None
    assert parsed.candidate_count == 8
    assert model.calls == [1, 2, 3, 4]

    pipeline = await eng.get_ai_pipeline(task_id)
    assert [item.round_no for item in pipeline.rounds] == [1, 2, 3, 4]
    assert {item.status for item in pipeline.rounds} == {"succeeded"}
    assert {item.model_name for item in pipeline.rounds} == {"fake-ontology"}
    assert all(item.duration_ms >= 0 and item.summary and item.thinking for item in pipeline.rounds)
    kinds = {item.kind for item in pipeline.evidence}
    assert {"file", "page", "chapter", "paragraph", "table"} <= kinds
    evidence_refs = {item.ref for item in pipeline.evidence}
    paragraph_refs = {item.ref for item in pipeline.evidence if item.kind == "paragraph"}
    assert {item.kind for item in pipeline.candidates} == {
        "goal",
        "term",
        "enum",
        "type",
        "attribute",
        "relation",
        "axiom",
        "data_rule",
    }
    assert all(item.adopt_status == "pending" for item in pipeline.candidates)
    for candidate in pipeline.candidates:
        assert set(candidate.evidence_refs) <= evidence_refs
        assert set(candidate.evidence_refs) & paragraph_refs
        assert "e-missing" not in candidate.evidence_refs

    assert await eng.list_types(project_id, version_id) == []
    assert await eng.list_relations(project_id, version_id) == []
    assert await eng.list_axioms(project_id, version_id) == []
    assert await eng.list_data_rules(project_id, version_id) == []
    assert await eng.list_enums(project_id) == []
    assert (await eng.list_goals(project_id, version_id)).total == 0

    again = await eng.start_ai_task_parse(task_id)
    assert again.candidate_count == 8
    rerun = await eng.get_ai_pipeline(task_id)
    assert len(rerun.rounds) == 4
    assert len(rerun.candidates) == 8


async def test_timeout_keeps_earlier_rounds(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    del session
    model = FixtureModel(stall_round=3, stall_seconds=1)
    eng.parse_model = model
    eng.ai_round_timeout_seconds = 0.05
    task_id = await _task(eng)

    parsed = await eng.start_ai_task_parse(task_id)
    assert parsed.status == "failed"
    assert parsed.fail_reason is not None
    assert "timed out" in parsed.fail_reason
    assert parsed.candidate_count == 4
    assert model.calls == [1, 2, 3]

    pipeline = await eng.get_ai_pipeline(task_id)
    assert [item.round_no for item in pipeline.rounds] == [1, 2, 3]
    assert [item.status for item in pipeline.rounds] == ["succeeded", "succeeded", "timeout"]
    assert {item.kind for item in pipeline.candidates} == {"goal", "term", "enum", "type"}
    assert pipeline.rounds[0].thinking
    assert pipeline.rounds[2].error is not None


async def test_mid_round_error_keeps_prior_candidates(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    del session
    eng.parse_model = FailOnRound()
    task_id = await _task(eng)

    parsed = await eng.start_ai_task_parse(task_id)
    assert parsed.status == "failed"
    assert parsed.candidate_count == 3
    pipeline = await eng.get_ai_pipeline(task_id)
    assert [item.round_no for item in pipeline.rounds] == [1, 2]
    assert pipeline.rounds[0].status == "succeeded"
    assert pipeline.rounds[1].status == "failed"
    assert {item.kind for item in pipeline.candidates} == {"goal", "term", "enum"}
