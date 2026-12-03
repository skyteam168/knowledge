from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import provide
from app.schemas.common import Page
from app.schemas.curation import NotificationOut, NotificationReadIn, UnreadCountOut
from app.services.curation.notifications import NotificationService

router = APIRouter(prefix="/notifications", tags=["notifications"])

ServiceDep = Annotated[NotificationService, Depends(provide(NotificationService))]


def _parse_kinds(raw: str | None) -> list[str] | None:
    if not raw or not raw.strip():
        return None
    items = [p.strip() for p in raw.split(",") if p.strip()]
    return items or None


@router.get("", response_model=Page[NotificationOut])
async def list_notifications(
    service: ServiceDep,
    unread_only: bool = False,
    kind: Annotated[str | None, Query(description="Comma-separated kinds")] = None,
    resource_type: Annotated[str | None, Query(max_length=32)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[NotificationOut]:
    return await service.list_page(
        unread_only=unread_only,
        page=page,
        size=size,
        kinds=_parse_kinds(kind),
        resource_type=resource_type,
    )


@router.get("/unread-count", response_model=UnreadCountOut)
async def unread_count(service: ServiceDep) -> UnreadCountOut:
    total, by_kind = await service.unread_summary()
    return UnreadCountOut(unread=total, by_kind=by_kind)


@router.post("/read", response_model=UnreadCountOut)
async def mark_read(data: NotificationReadIn, service: ServiceDep) -> UnreadCountOut:
    await service.mark_read(data.ids)
    total, by_kind = await service.unread_summary()
    return UnreadCountOut(unread=total, by_kind=by_kind)
