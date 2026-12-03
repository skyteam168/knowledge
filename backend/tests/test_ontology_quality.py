"""QONT10.1–10.2: quality checks, run records, and export."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import NotFoundError
from app.core.storage import MemoryStorage
from app.models.base import new_id
from app.models.ontology_eng import OntologyEngQualityRun
from app.schemas.ontology_eng import (
    OntologyEngAxiomCreate,
    OntologyEngGoalCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService

ORG = "org-ontology-qont101"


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


async def test_equivalent_disjoint_is_severe_and_unlinked_goal_uncovered(
    eng: OntologyEngService,
) -> None:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"quality-{new_id()[:8]}",
            namespace=f"https://example.com/onto/quality-{new_id()[:8]}#",
        )
    )
    version_id = (await eng.list_versions(project.id))[0].id
    left = await eng.create_type(
        project.id, version_id, OntologyEngTypeCreate(name="零件")
    )
    right = await eng.create_type(
        project.id, version_id, OntologyEngTypeCreate(name="库存项")
    )
    equivalent = await eng.create_axiom(
        project.id,
        version_id,
        OntologyEngAxiomCreate(
            kind="equivalent",
            level="warning",
            subject_type_id=left.id,
            config={"other_type_id": right.id},
        ),
    )
    await eng.create_axiom(
        project.id,
        version_id,
        OntologyEngAxiomCreate(
            kind="disjoint",
            level="warning",
            subject_type_id=left.id,
            config={"other_type_id": right.id},
        ),
    )
    await eng.create_goal(
        project.id,
        version_id,
        OntologyEngGoalCreate(question="零件数量如何约束"),
    )

    assert eng.graph_backend == "postgres"
    report = await eng.run_quality_check(project.id, version_id)
    severe = [item for item in report.issues if item.severity == "severe"]
    assert len(severe) == 1
    assert severe[0].code == "equivalent_disjoint"
    assert severe[0].target_kind == "axiom"
    assert severe[0].target_id == equivalent.id
    assert report.severe_count == 1
    assert report.issue_count == report.severe_count + report.general_count
    goal = next(item for item in report.goals if item.question == "零件数量如何约束")
    assert goal.linked is False
    assert goal.coverage == "uncovered"
    assert report.goal_coverage_rate == 0
    assert report.pass_rate < 1

    stored = await eng.session.scalar(
        select(func.count())
        .select_from(OntologyEngQualityRun)
        .where(OntologyEngQualityRun.project_id == project.id)
    )
    assert stored == 1
    exported = await eng.export_quality_run(project.id, version_id, report.run_id)
    assert exported.started_at is not None
    assert exported.run_id == report.run_id
    assert any(item.target_id == equivalent.id for item in exported.issues)

    again = await eng.run_quality_check(project.id, version_id)
    assert again.run_id != report.run_id
    stored_again = await eng.session.scalar(
        select(func.count())
        .select_from(OntologyEngQualityRun)
        .where(OntologyEngQualityRun.project_id == project.id)
    )
    assert stored_again == 2
    with pytest.raises(NotFoundError):
        await eng.export_quality_run(project.id, version_id, "missing-run")
