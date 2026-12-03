"""QONT5: custom ontology eng relations + domain/range instance edges."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.config import Settings
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngGoalCreate,
    OntologyEngRelationCreate,
    OntologyEngRelationEdgeCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.schemas.terminology import TerminologyEntityCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService
from app.services.terminology.service import TerminologyService

ORG = "org-ontology-qont5"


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
def terms(
    session: AsyncSession, settings: Settings
) -> TerminologyService:
    return TerminologyService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60), settings
    )


async def _setup(
    eng: OntologyEngService, terms: TerminologyService
) -> tuple[str, str, str, str]:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"rel-{new_id()[:8]}",
            namespace=f"https://example.com/onto/rel-{new_id()[:8]}#",
        )
    )
    version_id = (await eng.list_versions(project.id))[0].id
    supplier_term = await terms.create_entity(
        TerminologyEntityCreate(canonical_name="供应商", entity_type="other")
    )
    warehouse_term = await terms.create_entity(
        TerminologyEntityCreate(canonical_name="仓库", entity_type="other")
    )
    supplier = await eng.create_type(
        project.id, version_id, OntologyEngTypeCreate(term_id=supplier_term.id)
    )
    warehouse = await eng.create_type(
        project.id, version_id, OntologyEngTypeCreate(term_id=warehouse_term.id)
    )
    return project.id, version_id, supplier.id, warehouse.id


async def test_reversible_requires_reverse_name_and_bidirectional_lookup(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id, supplier_id, warehouse_id = await _setup(eng, terms)
    with pytest.raises(ValidationAppError):
        await eng.create_relation(
            project_id,
            version_id,
            OntologyEngRelationCreate(
                name="提供",
                from_type_id=supplier_id,
                to_type_id=warehouse_id,
                reversible=True,
            ),
        )

    rel = await eng.create_relation(
        project_id,
        version_id,
        OntologyEngRelationCreate(
            name="提供",
            reverse_name="由供应商提供",
            from_type_id=supplier_id,
            to_type_id=warehouse_id,
            reversible=True,
            description="supplier provides warehouse",
        ),
    )
    assert rel.reversible is True
    assert rel.reverse_name == "由供应商提供"

    by_fwd = await eng.find_relations_by_name(project_id, version_id, "提供")
    by_rev = await eng.find_relations_by_name(project_id, version_id, "由供应商提供")
    assert len(by_fwd) == 1 and by_fwd[0].id == rel.id
    assert len(by_rev) == 1 and by_rev[0].id == rel.id

    goal = await eng.create_goal(
        project_id, version_id, OntologyEngGoalCreate(question="供应商提供哪些仓库？")
    )
    await eng.link_relation_goals(rel.id, [goal.id])
    detail = await eng.get_relation_detail(rel.id)
    assert [g.id for g in detail.goals] == [goal.id]


async def test_instance_edge_rejects_wrong_domain_type(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id, supplier_id, warehouse_id = await _setup(eng, terms)
    buyer_term = await terms.create_entity(
        TerminologyEntityCreate(canonical_name="采购方", entity_type="other")
    )
    buyer = await eng.create_type(
        project_id, version_id, OntologyEngTypeCreate(term_id=buyer_term.id)
    )
    rel = await eng.create_relation(
        project_id,
        version_id,
        OntologyEngRelationCreate(
            name="owns",
            from_type_id=supplier_id,
            to_type_id=warehouse_id,
            reversible=False,
        ),
    )
    assert rel.reverse_name is None

    ok = await eng.create_relation_edge(
        rel.id,
        OntologyEngRelationEdgeCreate(
            from_type_id=supplier_id,
            to_type_id=warehouse_id,
            from_ref="sup-1",
            to_ref="wh-1",
        ),
    )
    assert ok.relation_id == rel.id

    with pytest.raises(ValidationAppError):
        await eng.create_relation_edge(
            rel.id,
            OntologyEngRelationEdgeCreate(
                from_type_id=buyer.id,
                to_type_id=warehouse_id,
                from_ref="buyer-1",
                to_ref="wh-2",
            ),
        )
