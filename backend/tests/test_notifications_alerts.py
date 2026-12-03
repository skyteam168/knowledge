"""Alert center MVP: notification kind filter + by_kind unread counts."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import MemoryCache
from app.models.base import new_id
from app.models.identity import User
from app.services.authz import AuthzCache, CurrentUser
from app.services.authz.principals import Principals
from app.services.context import AuditContext, RequestContext
from app.services.curation.notifications import NotificationKind, NotificationService, notify

ORG = "org-notify-alerts"


def _ctx(uid: str) -> RequestContext:
    user = CurrentUser(
        id=uid,
        org_id=ORG,
        username="alert-user",
        display_name="Alert User",
        principals=Principals(ORG, uid),
        permissions=frozenset({"*"}),
    )
    return RequestContext(
        user, AuditContext(org_id=ORG, actor_id=uid, actor_name="Alert User")
    )


@pytest.fixture
async def user(session: AsyncSession) -> User:
    uid = new_id()
    row = User(
        id=uid,
        org_id=ORG,
        username=f"alert-{uid[:8]}",
        display_name="Alert User",
    )
    session.add(row)
    await session.flush()
    return row


@pytest.mark.asyncio
async def test_ta1_kind_filter(session: AsyncSession, user: User) -> None:
    await notify(
        session,
        ORG,
        [user.id],
        kind=NotificationKind.SCHEMA_DRIFT_INVALID,
        title="drift one",
        body="missing col",
        resource_type="structured_source",
        resource_id="src1",
        link="/admin/ontology",
        dedupe_key=f"drift-a-{user.id}",
    )
    await notify(
        session,
        ORG,
        [user.id],
        kind=NotificationKind.GAP_ASSIGNED,
        title="gap one",
        dedupe_key=f"gap-a-{user.id}",
    )
    svc = NotificationService(
        session, _ctx(user.id), AuthzCache(MemoryCache(), ttl_seconds=60)
    )
    page = await svc.list_page(
        unread_only=False,
        page=1,
        size=20,
        kinds=[NotificationKind.SCHEMA_DRIFT_INVALID],
    )
    assert page.total == 1
    assert page.items[0].kind == NotificationKind.SCHEMA_DRIFT_INVALID
    assert page.items[0].title == "drift one"


@pytest.mark.asyncio
async def test_ta2_by_kind_counts(session: AsyncSession, user: User) -> None:
    await notify(
        session,
        ORG,
        [user.id],
        kind=NotificationKind.SCHEMA_DRIFT_INVALID,
        title="drift",
        dedupe_key=f"drift-b-{user.id}",
    )
    await notify(
        session,
        ORG,
        [user.id],
        kind=NotificationKind.SCHEMA_DRIFT_INVALID,
        title="drift2",
        dedupe_key=f"drift-b2-{user.id}",
    )
    await notify(
        session,
        ORG,
        [user.id],
        kind=NotificationKind.KO_PUBLISHED,
        title="ko",
        dedupe_key=f"ko-b-{user.id}",
    )
    svc = NotificationService(
        session, _ctx(user.id), AuthzCache(MemoryCache(), ttl_seconds=60)
    )
    total, by_kind = await svc.unread_summary()
    assert total == 3
    assert by_kind.get(NotificationKind.SCHEMA_DRIFT_INVALID) == 2
    assert by_kind.get(NotificationKind.KO_PUBLISHED) == 1
