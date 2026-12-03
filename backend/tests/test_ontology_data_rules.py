"""QONT7: ontology eng data rules (separate from action ontology_rules)."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.config import Settings
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_eng import (
    OntologyEngDataRuleConditionIn,
    OntologyEngDataRuleCreate,
    OntologyEngTypeCreate,
    OntologyProjectCreate,
)
from app.schemas.terminology import TerminologyEntityCreate
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_eng.service import OntologyEngService
from app.services.terminology.service import TerminologyService

ORG = "org-ontology-qont7"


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


async def _type(
    eng: OntologyEngService, terms: TerminologyService, name: str
) -> tuple[str, str, str]:
    project = await eng.create_project(
        OntologyProjectCreate(
            name=f"dr-{new_id()[:8]}",
            namespace=f"https://example.com/onto/dr-{new_id()[:8]}#",
        )
    )
    version_id = (await eng.list_versions(project.id))[0].id
    term = await terms.create_entity(
        TerminologyEntityCreate(canonical_name=name, entity_type="other")
    )
    typ = await eng.create_type(
        project.id, version_id, OntologyEngTypeCreate(term_id=term.id)
    )
    return project.id, version_id, typ.id


async def test_required_or_and_combinators(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id, type_id = await _type(eng, terms, "仓库")

    await eng.create_data_rule(
        project_id,
        version_id,
        OntologyEngDataRuleCreate(
            name="仓库标识",
            type_id=type_id,
            combinator="or",
            level="error",
            fail_message="仓库名称或编码不能为空",
            conditions=[
                OntologyEngDataRuleConditionIn(
                    kind="required", field_code="warehouse_name"
                ),
                OntologyEngDataRuleConditionIn(
                    kind="required", field_code="warehouse_code"
                ),
            ],
        ),
    )
    # OR: empty name alone fails
    with pytest.raises(ValidationAppError) as exc_or:
        await eng.evaluate_data_rules(
            type_id, {"warehouse_name": "", "warehouse_code": "W1"}, raise_on_error=True
        )
    assert "仓库名称或编码不能为空" in str(exc_or.value)

    await eng.evaluate_data_rules(
        type_id, {"warehouse_name": "A", "warehouse_code": "W1"}, raise_on_error=True
    )

    await eng.create_data_rule(
        project_id,
        version_id,
        OntologyEngDataRuleCreate(
            name="经办与库位",
            type_id=type_id,
            combinator="and",
            level="error",
            fail_message="经办人员与库位不能同时为空",
            conditions=[
                OntologyEngDataRuleConditionIn(kind="required", field_code="operator"),
                OntologyEngDataRuleConditionIn(kind="required", field_code="bin"),
            ],
        ),
    )
    # AND: only one empty is OK
    await eng.evaluate_data_rules(
        type_id,
        {
            "warehouse_name": "A",
            "warehouse_code": "W1",
            "operator": "",
            "bin": "B1",
        },
        raise_on_error=True,
    )
    with pytest.raises(ValidationAppError):
        await eng.evaluate_data_rules(
            type_id,
            {
                "warehouse_name": "A",
                "warehouse_code": "W1",
                "operator": "",
                "bin": "",
            },
            raise_on_error=True,
        )


async def test_range_error_and_format_warning(
    session: AsyncSession, eng: OntologyEngService, terms: TerminologyService
) -> None:
    project_id, version_id, type_id = await _type(eng, terms, "入库单")

    await eng.create_data_rule(
        project_id,
        version_id,
        OntologyEngDataRuleCreate(
            name="入库数量",
            type_id=type_id,
            combinator="or",
            level="error",
            fail_message="入库数量必须大于 0",
            conditions=[
                OntologyEngDataRuleConditionIn(
                    kind="range",
                    field_code="qty",
                    config={"op": "lte", "value": 0, "value_type": "integer"},
                ),
            ],
        ),
    )
    with pytest.raises(ValidationAppError):
        await eng.evaluate_data_rules(type_id, {"qty": 0}, raise_on_error=True)
    await eng.evaluate_data_rules(type_id, {"qty": 1}, raise_on_error=True)

    await eng.create_data_rule(
        project_id,
        version_id,
        OntologyEngDataRuleCreate(
            name="入库日期格式",
            type_id=type_id,
            combinator="or",
            level="warning",
            fail_message="日期格式应为 YYYY-MM-DD",
            conditions=[
                OntologyEngDataRuleConditionIn(
                    kind="format",
                    field_code="inbound_date",
                    config={"pattern": "%Y-%m-%d"},
                ),
            ],
        ),
    )
    result = await eng.evaluate_data_rules(
        type_id, {"qty": 2, "inbound_date": "2026/11/30"}, raise_on_error=True
    )
    assert result.ok is True
    assert any("日期格式" in w for w in result.warnings)
