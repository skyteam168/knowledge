"""F: mes-demo SQL source seed is probeable for federated Studio try-run."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.models.base import new_id
from app.schemas.semantic import OpenPlanQueryIn
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.ontology_studio.query_plan import QueryPlanService
from app.services.ontology_studio.seed_mes_demo import (
    mes_demo_connector_meta,
    seed_mes_demo,
)
from app.services.structured.connectors.base import parse_connector_config

ORG = "org-mes-demo"


@pytest.mark.asyncio
async def test_tf_mes_demo_connector_probeable() -> None:
    cfg = parse_connector_config(mes_demo_connector_meta(host="postgres", password="ekb"))
    assert cfg is not None
    assert cfg.connector == "postgres"
    assert cfg.postgres is not None
    assert cfg.postgres.database == "mes_demo"


@pytest.mark.asyncio
async def test_tf_seed_mes_demo_metric_federated_preferred(
    session: AsyncSession,
) -> None:
    uid = new_id()
    out = await seed_mes_demo(session, org_id=ORG, actor_id=uid)
    assert out["metric_code"] == "production_achievement_rate"
    assert out["connector"] == "postgres"

    user = CurrentUser(
        id=uid,
        org_id=ORG,
        username="demo",
        display_name="demo",
        principals=Principals(ORG, uid),
        permissions=frozenset({"*", "admin:retrieval"}),
    )
    ctx = RequestContext(
        user, AuditContext(org_id=ORG, actor_id=uid, actor_name="demo")
    )
    svc = QueryPlanService(session, org_id=ORG, user=user)
    plan = await svc.plan(
        OpenPlanQueryIn(
            code="production_achievement_rate",
            filters={"factory_external_id": "FAC-01"},
            execution_mode="auto",
        )
    )
    assert plan.preferred_backend == "federated"
