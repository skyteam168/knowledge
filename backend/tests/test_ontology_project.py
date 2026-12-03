"""QONT1: ontology engineering projects, version chain, and type isolation."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ConflictError, ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngTypeCreate,
    OntologyProjectCreate,
    OntologyProjectVersionCreate,
    OntologyProjectVersionUpdate,
)
from app.schemas.semantic import SemanticEntityCreate, SemanticVersionCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService
from app.services.ontology_studio.service import OntologyStudioService

ORG = "org-ontology-eng"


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


@pytest.fixture
def studio(session: AsyncSession) -> OntologyStudioService:
    return OntologyStudioService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def test_project_crud_and_initial_version(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project = await eng.create_project(
        OntologyProjectCreate(
            name="供应链采购与仓储协同",
            namespace="https://example.com/onto/supply-chain#",
            description="采购仓储",
        )
    )
    assert project.current_version_label == "v1"
    assert project.current_version_id is not None

    listed = await eng.list_projects()
    assert len(listed) == 1
    assert listed[0].id == project.id

    with pytest.raises(ConflictError):
        await eng.create_project(
            OntologyProjectCreate(
                name="供应链采购与仓储协同",
                namespace="https://example.com/onto/other#",
            )
        )

    with pytest.raises(ValidationAppError):
        await eng.create_project(
            OntologyProjectCreate(name="坏命名空间", namespace="not-a-uri")
        )


async def test_studio_publish_unaffected_by_projects(
    session: AsyncSession, eng: OntologyEngService, studio: OntologyStudioService
) -> None:
    """Old Studio: one org one active published — projects must not change that."""
    await eng.create_project(
        OntologyProjectCreate(
            name="工程项目 A",
            namespace="https://example.com/onto/a#",
        )
    )
    ver = await studio.create_version(SemanticVersionCreate(name="studio-v1"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(
            local_name="Warehouse",
            label="仓库",
            object_type="inventory",
        ),
    )
    await studio.set_entity_status(ent.id, "approved")
    published = await studio.publish(ver.id)
    assert published.is_active is True
    assert published.status == "published"

    active = await studio.get_active_published()
    assert active is not None
    assert active.id == published.id


async def test_version_chain_and_disabled_cannot_activate(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project = await eng.create_project(
        OntologyProjectCreate(
            name="版本链项目",
            namespace="https://example.com/onto/chain#",
        )
    )
    versions = await eng.list_versions(project.id)
    assert len(versions) == 1
    v1 = versions[0]
    assert v1.version_label == "v1"
    assert v1.is_current is True

    v11 = await eng.create_version(
        project.id,
        OntologyProjectVersionCreate(
            version_label="v1.1",
            base_version_id=v1.id,
            description="增量",
            make_current=True,
        ),
    )
    assert v11.base_version_id == v1.id
    assert v11.is_current is True

    refreshed = await eng.list_versions(project.id)
    assert sum(1 for v in refreshed if v.is_current) == 1
    assert next(v for v in refreshed if v.version_label == "v1").is_current is False

    v2 = await eng.create_version(
        project.id,
        OntologyProjectVersionCreate(
            version_label="v2",
            base_version_id=v11.id,
        ),
    )
    assert v2.base_version_id == v11.id
    assert v2.is_current is False

    disabled = await eng.update_version(
        v2.id, OntologyProjectVersionUpdate(enabled=False)
    )
    assert disabled.enabled is False
    with pytest.raises(ValidationAppError):
        await eng.activate_version(v2.id)

    await eng.update_version(v2.id, OntologyProjectVersionUpdate(enabled=True))
    activated = await eng.activate_version(v2.id)
    assert activated.is_current is True

    # Cannot disable current
    with pytest.raises(ValidationAppError):
        await eng.update_version(v2.id, OntologyProjectVersionUpdate(enabled=False))


async def test_type_isolation_across_projects(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    p1 = await eng.create_project(
        OntologyProjectCreate(
            name="项目一",
            namespace="https://example.com/onto/p1#",
        )
    )
    p2 = await eng.create_project(
        OntologyProjectCreate(
            name="项目二",
            namespace="https://example.com/onto/p2#",
        )
    )
    v1 = (await eng.list_versions(p1.id))[0]
    v2 = (await eng.list_versions(p2.id))[0]

    await eng.create_type(
        p1.id, v1.id, OntologyEngTypeCreate(name="供应商", description="p1")
    )
    await eng.create_type(
        p2.id, v2.id, OntologyEngTypeCreate(name="采购方", description="p2")
    )

    types_p1 = await eng.list_types(p1.id, v1.id)
    types_p2 = await eng.list_types(p2.id, v2.id)
    assert [t.name for t in types_p1] == ["供应商"]
    assert [t.name for t in types_p2] == ["采购方"]
    assert types_p1[0].id != types_p2[0].id


async def test_activate_version_does_not_touch_studio_published(
    session: AsyncSession, eng: OntologyEngService, studio: OntologyStudioService
) -> None:
    project = await eng.create_project(
        OntologyProjectCreate(
            name="切换不影响 Studio",
            namespace="https://example.com/onto/switch#",
        )
    )
    ver = await studio.create_version(SemanticVersionCreate(name="keep"))
    ent = await studio.add_entity(
        ver.id,
        SemanticEntityCreate(local_name="X", label="X", object_type="line"),
    )
    await studio.set_entity_status(ent.id, "approved")
    published = await studio.publish(ver.id)

    v1 = (await eng.list_versions(project.id))[0]
    v11 = await eng.create_version(
        project.id,
        OntologyProjectVersionCreate(version_label="v1.1", base_version_id=v1.id),
    )
    await eng.activate_version(v11.id)

    active = await studio.get_active_published()
    assert active is not None
    assert active.id == published.id
    assert active.is_active is True
