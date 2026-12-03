"""QONT3: terminology fields, business datatypes, enums, attribute refs."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.config import Settings
from app.core.exceptions import ConflictError, ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngBusinessDatatypeCreate,
    OntologyEngEnumCreate,
    OntologyEngEnumItemCreate,
    OntologyEngTypeAttrCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.schemas.terminology import TerminologyEntityCreate, TerminologyEntityUpdate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService
from app.services.terminology.service import TerminologyService

ORG = "org-ontology-qont3"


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
            name=f"sem-{new_id()[:8]}",
            namespace=f"https://example.com/onto/sem-{new_id()[:8]}#",
        )
    )
    versions = await eng.list_versions(project.id)
    return project.id, versions[0].id


async def test_terminology_extra_fields_and_disabled_term_blocked(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _project_version(eng)
    active = await terms.create_entity(
        TerminologyEntityCreate(
            canonical_name="供应商",
            entity_type="other",
            english_name="Supplier",
            business_abbr="SUP",
            source="采购主数据",
        )
    )
    assert active.english_name == "Supplier"
    assert active.business_abbr == "SUP"
    assert active.source == "采购主数据"

    disabled = await terms.create_entity(
        TerminologyEntityCreate(canonical_name="废弃类型", status="disabled")
    )

    created = await eng.create_type(
        project_id,
        version_id,
        OntologyEngTypeCreate(term_id=active.id, description="from term"),
    )
    assert created.name == "供应商"
    assert created.term_id == active.id

    with pytest.raises(ValidationAppError):
        await eng.create_type(
            project_id,
            version_id,
            OntologyEngTypeCreate(term_id=disabled.id),
        )

    await terms.update_entity(
        active.id, TerminologyEntityUpdate(status="disabled")
    )
    still = await eng.list_types(project_id, version_id)
    assert any(t.id == created.id and t.term_id == active.id for t in still)

    with pytest.raises(ValidationAppError):
        await eng.create_type(
            project_id,
            version_id,
            OntologyEngTypeCreate(term_id=active.id),
        )


async def test_business_datatype_definition_rejects_illegal(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, _version_id = await _project_version(eng)

    with pytest.raises(ValidationAppError):
        await eng.create_business_datatype(
            project_id,
            OntologyEngBusinessDatatypeCreate(
                name="坏小数",
                kind="decimal",
                scope="project",
                config={"precision": 4, "scale": 6, "min": 0, "max": 100},
            ),
        )

    with pytest.raises(ValidationAppError):
        await eng.create_business_datatype(
            project_id,
            OntologyEngBusinessDatatypeCreate(
                name="坏文本",
                kind="text",
                scope="project",
                config={"max_length": 0},
            ),
        )

    with pytest.raises(ValidationAppError):
        await eng.create_business_datatype(
            project_id,
            OntologyEngBusinessDatatypeCreate(
                name="坏日期",
                kind="date",
                scope="project",
                config={"display_format": "not-a-strftime"},
            ),
        )

    ok = await eng.create_business_datatype(
        project_id,
        OntologyEngBusinessDatatypeCreate(
            name="订单金额",
            kind="decimal",
            scope="project",
            config={
                "unit": "CNY",
                "min": 0,
                "max": 1000000,
                "precision": 12,
                "scale": 2,
            },
        ),
    )
    assert ok.kind == "decimal"
    assert ok.config["scale"] == 2


async def test_enum_unique_key_and_referenced_delete_blocked(
    session: AsyncSession, eng: OntologyEngService
) -> None:
    project_id, _version_id = await _project_version(eng)
    enum_row = await eng.create_enum(
        project_id,
        OntologyEngEnumCreate(name="订单状态", scope="project", description="status"),
    )
    await eng.create_enum_item(
        enum_row.id,
        OntologyEngEnumItemCreate(
            label="已下单",
            key="placed",
            sort_order=1,
            enabled=True,
        ),
    )
    with pytest.raises(ConflictError):
        await eng.create_enum_item(
            enum_row.id,
            OntologyEngEnumItemCreate(label="重复键", key="placed", sort_order=2),
        )

    await eng.create_enum_item(
        enum_row.id,
        OntologyEngEnumItemCreate(
            label="已取消",
            key="cancelled",
            sort_order=2,
            enabled=False,
        ),
    )
    enabled = await eng.list_enum_items(enum_row.id, enabled_only=True)
    assert [i.key for i in enabled] == ["placed"]

    await eng.create_business_datatype(
        project_id,
        OntologyEngBusinessDatatypeCreate(
            name="订单状态类型",
            kind="enum",
            scope="project",
            config={"enum_id": enum_row.id},
        ),
    )
    with pytest.raises(ConflictError):
        await eng.delete_enum(enum_row.id)

    detail = await eng.get_enum(enum_row.id)
    assert any(d.name == "订单状态类型" for d in detail.referencing_datatypes)


async def test_attr_business_datatype_rejects_out_of_range(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id = await _project_version(eng)
    term = await terms.create_entity(
        TerminologyEntityCreate(canonical_name="订单", entity_type="other")
    )
    type_row = await eng.create_type(
        project_id, version_id, OntologyEngTypeCreate(term_id=term.id)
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
                "max": 1000,
                "precision": 10,
                "scale": 2,
            },
        ),
    )
    attr = await eng.create_type_attr(
        type_row.id,
        OntologyEngTypeAttrCreate(
            name="金额",
            code="amount",
            ref_kind="business",
            business_datatype_id=amount.id,
        ),
    )
    await eng.validate_type_attr_value(attr.id, "99.50")
    with pytest.raises(ValidationAppError):
        await eng.validate_type_attr_value(attr.id, "1000.01")
