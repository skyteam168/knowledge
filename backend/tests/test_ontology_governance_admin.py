"""Rules + ActionType admin CRUD."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.core.exceptions import ValidationAppError
from app.models.base import new_id
from app.schemas.ontology_governance import (
    ActionTypeCreate,
    ActionTypeUpdate,
    OntologyRuleCreate,
    OntologyRuleUpdate,
)
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_studio.governance import OntologyGovernanceService


def _ctx(org_id: str | None = None) -> RequestContext:
    oid = org_id or f"org-gov-{new_id()[:8]}"
    uid = new_id()
    user = CurrentUser(
        id=uid,
        org_id=oid,
        username="steward",
        display_name="Steward",
        principals=Principals(oid, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    return RequestContext(
        user, AuditContext(org_id=oid, actor_id=uid, actor_name="Steward")
    )


@pytest.fixture
def gov(session: AsyncSession) -> OntologyGovernanceService:
    return OntologyGovernanceService(
        session, _ctx(), AuthzCache(MemoryCache(), ttl_seconds=60)
    )


async def test_rules_priority_and_action_disable(
    gov: OntologyGovernanceService,
) -> None:
    r1 = await gov.create_rule(
        OntologyRuleCreate(
            name="deny-running-to-offline",
            priority=10,
            condition={"action": "device.set_status"},
            verdict="deny",
        )
    )
    r2 = await gov.create_rule(
        OntologyRuleCreate(
            name="allow-default",
            priority=100,
            condition={},
            verdict="allow",
        )
    )
    rules = await gov.list_rules()
    ids = [r.id for r in rules]
    assert ids.index(r1.id) < ids.index(r2.id)

    await gov.patch_rule(r1.id, OntologyRuleUpdate(enabled=False))
    patched = next(r for r in await gov.list_rules() if r.id == r1.id)
    assert patched.enabled is False

    all_types = await gov.list_action_types()
    at = next(a for a in all_types if a.name == "device.set_status")
    assert at.enabled is True
    await gov.patch_action_type(at.id, ActionTypeUpdate(enabled=False))
    enabled = await gov.list_action_types(enabled_only=True)
    assert all(a.name != "device.set_status" for a in enabled)
    all_types = await gov.list_action_types()
    assert any(a.name == "device.set_status" and not a.enabled for a in all_types)


async def test_create_action_type_rejects_unknown_handler(
    gov: OntologyGovernanceService,
) -> None:
    with pytest.raises(ValidationAppError) as exc:
        await gov.create_action_type(
            ActionTypeCreate(
                name="custom.fake_action",
                risk="low",
                systems=[],
                input_schema={},
            )
        )
    detail = getattr(exc.value, "detail", None) or {}
    assert detail.get("code") == "unknown_action_handler"
