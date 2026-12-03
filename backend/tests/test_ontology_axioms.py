"""QONT6: ontology eng axioms and enforcement levels."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.config import Settings
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngAxiomCreate,
    OntologyEngBusinessDatatypeCreate,
    OntologyEngRelationCreate,
    OntologyEngRelationEdgeCreate,
    OntologyEngTypeAttrCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.schemas.terminology import TerminologyEntityCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService
from app.services.terminology.service import TerminologyService

ORG = "org-ontology-qont6"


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


async def _pv(eng: OntologyEngService) -> tuple[str, str]:
    p = await eng.create_project(
        OntologyProjectCreate(
            name=f"ax-{new_id()[:8]}",
            namespace=f"https://example.com/onto/ax-{new_id()[:8]}#",
        )
    )
    return p.id, (await eng.list_versions(p.id))[0].id


async def _type(
    eng: OntologyEngService, terms: TerminologyService, project_id: str, version_id: str, name: str
):
    tid = (
        await terms.create_entity(
            TerminologyEntityCreate(canonical_name=name, entity_type="other")
        )
    ).id
    return await eng.create_type(
        project_id, version_id, OntologyEngTypeCreate(term_id=tid)
    )


async def test_five_axiom_kinds_require_subject(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _pv(eng)
    a = await _type(eng, terms, project_id, version_id, "A")
    b = await _type(eng, terms, project_id, version_id, "B")
    rel = await eng.create_relation(
        project_id,
        version_id,
        OntologyEngRelationCreate(
            name="r1", from_type_id=a.id, to_type_id=b.id, reversible=False
        ),
    )
    dt = await eng.create_business_datatype(
        project_id,
        OntologyEngBusinessDatatypeCreate(
            name="amt",
            kind="decimal",
            scope="project",
            config={"min": 0, "max": 10, "precision": 6, "scale": 2},
        ),
    )
    attr = await eng.create_type_attr(
        a.id,
        OntologyEngTypeAttrCreate(
            name="x",
            code="x",
            ref_kind="business",
            business_datatype_id=dt.id,
        ),
    )

    with pytest.raises(ValidationAppError):
        await eng.create_axiom(
            project_id,
            version_id,
            OntologyEngAxiomCreate(
                kind="subtype",
                level="error",
                subject_type_id="",
                config={"parent_type_id": b.id},
            ),
        )

    kinds = [
        ("subtype", {"parent_type_id": b.id}),
        ("equivalent", {"other_type_id": b.id}),
        ("disjoint", {"other_type_id": b.id}),
        ("domain_range", {"relation_id": rel.id}),
        ("attr_range", {"attr_id": attr.id}),
    ]
    for kind, config in kinds:
        row = await eng.create_axiom(
            project_id,
            version_id,
            OntologyEngAxiomCreate(
                kind=kind,
                level="hint",
                subject_type_id=a.id,
                config=config,
            ),
        )
        assert row.kind == kind
    listed = await eng.list_axioms(project_id, version_id)
    assert len(listed) == 5


async def test_error_equivalent_disjoint_and_warning_domain(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _pv(eng)
    a = await _type(eng, terms, project_id, version_id, "Org")
    b = await _type(eng, terms, project_id, version_id, "Site")
    c = await _type(eng, terms, project_id, version_id, "BuyerX")
    await eng.create_axiom(
        project_id,
        version_id,
        OntologyEngAxiomCreate(
            kind="equivalent",
            level="error",
            subject_type_id=a.id,
            config={"other_type_id": b.id},
        ),
    )
    with pytest.raises(ValidationAppError):
        await eng.create_axiom(
            project_id,
            version_id,
            OntologyEngAxiomCreate(
                kind="disjoint",
                level="error",
                subject_type_id=a.id,
                config={"other_type_id": b.id},
            ),
        )

    # Endpoints left open so QONT5 hard domain does not fire; axiom warning does.
    rel = await eng.create_relation(
        project_id,
        version_id,
        OntologyEngRelationCreate(name="owns", reversible=False),
    )
    await eng.create_axiom(
        project_id,
        version_id,
        OntologyEngAxiomCreate(
            kind="domain_range",
            level="warning",
            subject_type_id=a.id,
            config={"relation_id": rel.id, "range_type_id": b.id},
        ),
    )
    edge = await eng.create_relation_edge(
        rel.id,
        OntologyEngRelationEdgeCreate(
            from_type_id=c.id,
            to_type_id=b.id,
            from_ref="c1",
            to_ref="b1",
        ),
    )
    assert edge.warnings
    assert any("domain" in w.lower() for w in edge.warnings)
