"""QONT4: object type tree, attributes, and goal linkage."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.config import Settings
from app.core.exceptions import ConflictError, ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngBusinessDatatypeCreate,
    OntologyEngGoalCreate,
    OntologyEngTypeAttrCreate,
    OntologyEngTypeCreate,
    OntologyEngTypeUpdate,
    OntologyProjectCreate,
)
from app.schemas.terminology import TerminologyEntityCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService
from app.services.terminology.service import TerminologyService

ORG = "org-ontology-qont4"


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
def ctx() -> RequestContext:
    return _ctx()


@pytest.fixture
def eng(session: AsyncSession, ctx: RequestContext) -> OntologyEngService:
    return OntologyEngService(session, ctx, AuthzCache(MemoryCache(), ttl_seconds=60))


@pytest.fixture
def terms(
    session: AsyncSession, ctx: RequestContext, settings: Settings
) -> TerminologyService:
    return TerminologyService(
        session, ctx, AuthzCache(MemoryCache(), ttl_seconds=60), settings
    )


async def _project_version(eng: OntologyEngService) -> tuple[str, str]:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"tree-{new_id()[:8]}",
            namespace=f"https://example.com/onto/tree-{new_id()[:8]}#",
        )
    )
    versions = await eng.list_versions(project.id)
    return project.id, versions[0].id


async def _term(terms: TerminologyService, name: str) -> str:
    row = await terms.create_entity(
        TerminologyEntityCreate(canonical_name=name, entity_type="other")
    )
    return row.id


async def test_type_tree_org_supplier_buyer_and_cycle_blocked(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _project_version(eng)
    org_tid = await _term(terms, "组织")
    supplier_tid = await _term(terms, "供应商")
    buyer_tid = await _term(terms, "采购方")

    org = await eng.create_type(
        project_id,
        version_id,
        OntologyEngTypeCreate(
            term_id=org_tid,
            color="#336699",
            display_order=1,
            description="root",
        ),
    )
    supplier = await eng.create_type(
        project_id,
        version_id,
        OntologyEngTypeCreate(
            term_id=supplier_tid,
            parent_id=org.id,
            color="#22aa55",
            display_order=2,
        ),
    )
    buyer = await eng.create_type(
        project_id,
        version_id,
        OntologyEngTypeCreate(
            term_id=buyer_tid,
            parent_id=org.id,
            display_order=3,
        ),
    )
    assert supplier.parent_id == org.id
    assert buyer.parent_id == org.id

    tree = await eng.list_types(project_id, version_id)
    assert [t.name for t in tree] == ["组织", "供应商", "采购方"]

    with pytest.raises(ValidationAppError):
        await eng.update_type(
            org.id, OntologyEngTypeUpdate(parent_id=supplier.id)
        )


async def test_type_attr_code_unique_and_value_check(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _project_version(eng)
    term_id = await _term(terms, "订单")
    typ = await eng.create_type(
        project_id, version_id, OntologyEngTypeCreate(term_id=term_id)
    )
    amount = await eng.create_business_datatype(
        project_id,
        OntologyEngBusinessDatatypeCreate(
            name="订单金额",
            kind="decimal",
            scope="project",
            config={
                "unit": "CNY",
                "min": 0,
                "max": 100,
                "precision": 8,
                "scale": 2,
            },
        ),
    )
    await eng.create_type_attr(
        typ.id,
        OntologyEngTypeAttrCreate(
            name="金额",
            code="amount",
            ref_kind="business",
            business_datatype_id=amount.id,
        ),
    )
    with pytest.raises(ConflictError):
        await eng.create_type_attr(
            typ.id,
            OntologyEngTypeAttrCreate(
                name="金额2",
                code="amount",
                ref_kind="platform",
                platform_type="string",
            ),
        )
    attrs = await eng.list_type_attrs(typ.id)
    with pytest.raises(ValidationAppError):
        await eng.validate_type_attr_value(attrs[0].id, "100.01")


async def test_type_goal_link_bidirectional(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _project_version(eng)
    term_id = await _term(terms, "仓库")
    typ = await eng.create_type(
        project_id,
        version_id,
        OntologyEngTypeCreate(term_id=term_id),
    )
    goal = await eng.create_goal(
        project_id,
        version_id,
        OntologyEngGoalCreate(question="仓库有哪些库存？"),
    )
    await eng.link_type_goals(typ.id, [goal.id])
    detail = await eng.get_type_detail(typ.id)
    assert [g.id for g in detail.goals] == [goal.id]
    goal_detail = await eng.get_goal_detail(goal.id)
    assert any(t.id == typ.id for t in goal_detail.types)
