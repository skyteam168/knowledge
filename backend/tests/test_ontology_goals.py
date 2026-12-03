"""QONT2: modeling goals, links, and verification history."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngGoalCreate,
    OntologyEngGoalVerificationCreate,
    OntologyEngRelationCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService

ORG = "org-ontology-goals"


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
    return OntologyEngService(session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60))


async def _project_version(eng: OntologyEngService) -> tuple[str, str]:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"goals-{new_id()[:8]}",
            namespace=f"https://example.com/onto/goals-{new_id()[:8]}#",
        )
    )
    versions = await eng.list_versions(project.id)
    return project.id, versions[0].id


async def test_goal_requires_question_and_filters(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, version_id = await _project_version(eng)
    with pytest.raises(ValidationAppError):
        await eng.create_goal(
            project_id,
            version_id,
            OntologyEngGoalCreate(question="   "),
        )

    await eng.create_goal(
        project_id,
        version_id,
        OntologyEngGoalCreate(
            question="供应商有哪些仓库？",
            priority="high",
            question_source="业务访谈",
            business_scenario="采购协同",
            acceptance_criteria="能列出仓库编码",
        ),
    )
    await eng.create_goal(
        project_id,
        version_id,
        OntologyEngGoalCreate(question="采购方如何下单？", priority="low"),
    )

    high = await eng.list_goals(
        project_id, version_id, page=1, size=10, priority="high"
    )
    assert high.total == 1
    assert high.items[0].question == "供应商有哪些仓库？"
    assert high.items[0].verify_status == "pending"

    page1 = await eng.list_goals(project_id, version_id, page=1, size=1)
    assert page1.total == 2
    assert len(page1.items) == 1
    page2 = await eng.list_goals(project_id, version_id, page=2, size=1)
    assert len(page2.items) == 1
    assert page1.items[0].id != page2.items[0].id


async def test_goal_links_survive_type_delete(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, version_id = await _project_version(eng)
    goal = await eng.create_goal(
        project_id,
        version_id,
        OntologyEngGoalCreate(question="组织与供应商关系？"),
    )
    typ = await eng.create_type(
        project_id, version_id, OntologyEngTypeCreate(name="供应商")
    )
    rel = await eng.create_relation(
        project_id, version_id, OntologyEngRelationCreate(name="提供")
    )
    detail = await eng.link_goal_types(goal.id, [typ.id])
    assert [t.name for t in detail.types] == ["供应商"]
    detail = await eng.link_goal_relations(goal.id, [rel.id])
    assert [r.name for r in detail.relations] == ["提供"]

    await eng.delete_type(typ.id)
    after = await eng.get_goal_detail(goal.id)
    assert after.question == "组织与供应商关系？"
    assert after.types == []
    assert [r.name for r in after.relations] == ["提供"]


async def test_verification_history_updates_status(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, version_id = await _project_version(eng)
    goal = await eng.create_goal(
        project_id,
        version_id,
        OntologyEngGoalCreate(question="仓库编码是否唯一？"),
    )
    d1 = await eng.add_verification(
        goal.id,
        OntologyEngGoalVerificationCreate(
            name="抽样检查",
            result="uncovered",
            note="尚无约束",
        ),
    )
    assert d1.verify_status == "uncovered"
    assert len(d1.verifications) == 1

    d2 = await eng.add_verification(
        goal.id,
        OntologyEngGoalVerificationCreate(
            name="补约束后复核",
            result="covered",
            note="已覆盖",
        ),
    )
    assert d2.verify_status == "covered"
    assert len(d2.verifications) == 2
    assert [v.result for v in d2.verifications] == ["uncovered", "covered"]
