"""QONT8.3: adopt AI candidates into the current draft only."""

from __future__ import annotations

import json
import re

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.core.storage import MemoryStorage
from app.models.base import new_id
from app.models.ontology_eng import OntologyEngRelationEdge
from app.models.semantic import (
    SemanticAttribute,
    SemanticEntity,
    SemanticItemStatus,
    SemanticModelStatus,
    SemanticModelVersion,
)
from app.models.terminology import TerminologyEntity
from app.schemas.ontology_eng import (
    OntologyEngAiTaskCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
    OntologyProjectVersionCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService

ORG = "org-ontology-qont83"

FIXTURE = """# 仓库管理

仓库存放零件。

## 术语

仓库（Warehouse，WH）是存储地点。

## 类型

零件属于库存项，数量必须大于 0。
""".encode()


class ReviewModel:
    model_name = "fake-ontology"

    async def complete(self, *, round_no: int, system: str, user: str) -> str:
        del system
        matched = re.findall(r"\[(e\d+) paragraph [^\]]*\] ([^\n]+)", user)
        chosen = next((item[0] for item in matched if "零件属于库存项" in item[1]), None)
        ref = chosen or (matched[-1][0] if matched else "e1")
        catalog = {
            1: [
                {
                    "kind": "term",
                    "name": "仓库",
                    "payload": {"english_name": "Warehouse", "business_abbr": "WH"},
                },
                {
                    "kind": "enum",
                    "name": "仓库状态",
                    "payload": {"items": [{"label": "在库", "key": "in_stock"}]},
                },
                {
                    "kind": "goal",
                    "name": "零件数量必须大于 0",
                    "payload": {"question": "零件数量必须大于 0"},
                },
            ],
            2: [
                {"kind": "type", "name": "库存项", "payload": {}},
                {"kind": "type", "name": "零件", "payload": {"parent_name": "库存项"}},
            ],
            3: [
                {
                    "kind": "attribute",
                    "name": "数量",
                    "payload": {"type_name": "零件", "code": "qty", "platform_type": "integer"},
                },
                {
                    "kind": "relation",
                    "name": "属于",
                    "payload": {"from_type_name": "零件", "to_type_name": "库存项"},
                },
            ],
            4: [
                {
                    "kind": "axiom",
                    "name": "零件是库存项",
                    "payload": {
                        "kind": "subtype",
                        "level": "warning",
                        "subject_type_name": "零件",
                        "parent_type_name": "库存项",
                    },
                },
                {
                    "kind": "data_rule",
                    "name": "数量必须大于 0",
                    "payload": {
                        "type_name": "零件",
                        "fail_message": "数量必须大于 0",
                        "conditions": [
                            {
                                "kind": "range",
                                "field_code": "qty",
                                "config": {"op": "gt", "value": 0, "value_type": "integer"},
                            }
                        ],
                    },
                },
            ],
        }
        candidates = [
            {**item, "evidence_refs": [ref, "e-missing"]} for item in catalog[round_no]
        ]
        return json.dumps(
            {
                "thinking": f"round {round_no}",
                "summary": f"round {round_no}",
                "candidates": candidates,
            },
            ensure_ascii=False,
        )


def _ctx() -> RequestContext:
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=ORG,
        username="steward",
        display_name="Steward",
        principals=Principals(ORG, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(user, AuditContext(org_id=ORG, actor_id=uid, actor_name="Steward"))


@pytest.fixture
def eng(session: AsyncSession) -> OntologyEngService:
    return OntologyEngService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60), storage=MemoryStorage()
    )


async def _published_studio(session: AsyncSession) -> str:
    version = SemanticModelVersion(
        org_id=ORG,
        name="studio-published",
        status=SemanticModelStatus.PUBLISHED.value,
        is_active=True,
    )
    session.add(version)
    await session.flush()
    entity = SemanticEntity(
        org_id=ORG,
        version_id=version.id,
        local_name="StudioKeep",
        label="StudioKeep",
        status=SemanticItemStatus.APPROVED.value,
    )
    session.add(entity)
    await session.flush()
    session.add(
        SemanticAttribute(
            org_id=ORG,
            version_id=version.id,
            entity_id=entity.id,
            name="col_keep",
            label="col_keep",
            status=SemanticItemStatus.APPROVED.value,
        )
    )
    await session.flush()
    return version.id


async def test_adopt_writes_draft_and_leaves_published(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    published_id = await _published_studio(session)
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"adopt-{new_id()[:8]}",
            namespace=f"https://example.com/onto/adopt-{new_id()[:8]}#",
        )
    )
    draft = (await eng.list_versions(project.id))[0]
    frozen = await eng.create_version(
        project.id,
        OntologyProjectVersionCreate(version_label="v1.1", base_version_id=draft.id),
    )
    await eng.create_type(
        project.id, frozen.id, OntologyEngTypeCreate(name="KeepFrozen")
    )

    eng.parse_model = ReviewModel()
    task = await eng.create_ai_task(
        project.id, draft.id, OntologyEngAiTaskCreate(name="review")
    )
    await eng.attach_ai_task_upload(task.id, file_name="warehouse.md", content=FIXTURE)
    parsed = await eng.start_ai_task_parse(task.id)
    assert parsed.status == "succeeded"
    pipeline = await eng.get_ai_pipeline(task.id)
    by_name = {item.name: item for item in pipeline.candidates}
    assert set(by_name) >= {
        "仓库",
        "仓库状态",
        "零件数量必须大于 0",
        "零件",
        "库存项",
        "数量",
        "属于",
        "零件是库存项",
        "数量必须大于 0",
    }

    part = by_name["零件"]
    sources = await eng.list_ai_candidate_sources(task.id, part.id)
    assert any(
        item.kind == "paragraph" and "零件属于库存项" in item.text for item in sources
    )
    with pytest.raises(ValidationAppError, match="库存项"):
        await eng.adopt_ai_candidates(task.id, [part.id])
    assert await eng.list_types(project.id, draft.id) == []

    parent = by_name["库存项"]
    adopted = await eng.adopt_ai_candidates(task.id, [parent.id])
    assert adopted[0].adopt_status == "adopted"
    assert {item.name for item in await eng.list_types(project.id, draft.id)} == {"库存项"}
    assert [item.name for item in await eng.list_types(project.id, frozen.id)] == ["KeepFrozen"]

    again = await eng.adopt_ai_candidates(task.id, [parent.id])
    assert again[0].adopt_status == "adopted"
    assert {item.name for item in await eng.list_types(project.id, draft.id)} == {"库存项"}

    rest = [item.id for item in pipeline.candidates if item.id != parent.id]
    batch = await eng.adopt_ai_candidates(task.id, rest)
    assert {item.adopt_status for item in batch} == {"adopted"}

    draft_types = {item.name for item in await eng.list_types(project.id, draft.id)}
    assert draft_types == {"零件", "库存项"}
    assert [item.name for item in await eng.list_types(project.id, frozen.id)] == ["KeepFrozen"]
    detail = await eng.get_type_detail(
        next(item.id for item in await eng.list_types(project.id, draft.id) if item.name == "零件")
    )
    assert detail.parent_id is not None
    assert {item.code for item in detail.attrs} == {"qty"}
    assert {item.name for item in await eng.list_relations(project.id, draft.id)} == {"属于"}
    assert {item.name for item in await eng.list_enums(project.id)} == {"仓库状态"}
    goals = await eng.list_goals(project.id, draft.id)
    assert [item.question for item in goals.items] == ["零件数量必须大于 0"]
    axioms = await eng.list_axioms(project.id, draft.id)
    assert [(item.kind, item.level) for item in axioms] == [("subtype", "warning")]
    rules = await eng.list_data_rules(project.id, draft.id)
    assert [item.name for item in rules] == ["数量必须大于 0"]
    terms = (
        await session.scalars(
            select(TerminologyEntity.canonical_name).where(TerminologyEntity.org_id == ORG)
        )
    ).all()
    assert "仓库" in terms

    frozen_task = await eng.create_ai_task(
        project.id, frozen.id, OntologyEngAiTaskCreate(name="frozen-review")
    )
    await eng.attach_ai_task_upload(frozen_task.id, file_name="warehouse.md", content=FIXTURE)
    eng.parse_model = ReviewModel()
    await eng.start_ai_task_parse(frozen_task.id)
    frozen_pipeline = await eng.get_ai_pipeline(frozen_task.id)
    with pytest.raises(ValidationAppError, match="current draft"):
        await eng.adopt_ai_candidates(frozen_task.id, [frozen_pipeline.candidates[0].id])
    assert [item.name for item in await eng.list_types(project.id, frozen.id)] == ["KeepFrozen"]

    published_names = (
        await session.scalars(
            select(SemanticEntity.local_name).where(SemanticEntity.version_id == published_id)
        )
    ).all()
    assert published_names == ["StudioKeep"]
    attr_count = await session.scalar(
        select(func.count()).select_from(SemanticAttribute).where(SemanticAttribute.org_id == ORG)
    )
    assert attr_count == 1
    edge_count = await session.scalar(
        select(func.count()).select_from(OntologyEngRelationEdge).where(
            OntologyEngRelationEdge.org_id == ORG
        )
    )
    assert edge_count == 0
