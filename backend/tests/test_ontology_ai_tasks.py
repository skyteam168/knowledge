"""QONT8.1: AI modeling tasks — file gate and upload validation."""

from __future__ import annotations

import json

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.core.storage import MemoryStorage
from app.models.base import new_id
from app.schemas.ontology_eng import OntologyEngAiTaskCreate, OntologyProjectCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import (
    AI_TASK_MAX_BYTES,
    OntologyEngService,
)

ORG = "org-ontology-qont8"


class _EmptyParseModel:
    model_name = "fake-empty"

    async def complete(self, *, round_no: int, system: str, user: str) -> str:
        del system, user
        return json.dumps(
            {"thinking": "skip", "summary": f"round {round_no} empty", "candidates": []}
        )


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


async def _project(eng: OntologyEngService) -> tuple[str, str]:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"ai-{new_id()[:8]}",
            namespace=f"https://example.com/onto/ai-{new_id()[:8]}#",
        )
    )
    version_id = (await eng.list_versions(project.id))[0].id
    return project.id, version_id


async def test_parse_without_file_rejected(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, version_id = await _project(eng)
    task = await eng.create_ai_task(
        project_id, version_id, OntologyEngAiTaskCreate(name="no-file")
    )
    with pytest.raises(ValidationAppError, match="file"):
        await eng.start_ai_task_parse(task.id)


async def test_upload_rejects_bad_suffix_and_oversize(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, version_id = await _project(eng)
    task = await eng.create_ai_task(
        project_id, version_id, OntologyEngAiTaskCreate(name="bad-file")
    )
    with pytest.raises(ValidationAppError, match="suffix"):
        await eng.attach_ai_task_upload(
            task.id, file_name="malware.exe", content=b"x"
        )
    with pytest.raises(ValidationAppError, match="5MB"):
        await eng.attach_ai_task_upload(
            task.id,
            file_name="big.txt",
            content=b"a" * (AI_TASK_MAX_BYTES + 1),
        )


async def test_upload_and_parse_ok(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, version_id = await _project(eng)
    task = await eng.create_ai_task(
        project_id,
        version_id,
        OntologyEngAiTaskCreate(name="ok", description="fixture"),
    )
    attached = await eng.attach_ai_task_upload(
        task.id, file_name="supply.md", content=b"# warehouse\n"
    )
    assert attached.file_name == "supply.md"
    assert attached.source_kind == "upload"
    eng.parse_model = _EmptyParseModel()
    parsed = await eng.start_ai_task_parse(task.id)
    assert parsed.status == "succeeded"
    assert parsed.candidate_count == 0
