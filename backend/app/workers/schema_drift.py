"""Periodic schema drift checks against SQL connectors (probe → SchemaDriftService)."""

from __future__ import annotations

import logging

import dramatiq
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.db import create_engine, create_session_factory
from app.core.exceptions import ValidationAppError
from app.schemas.semantic import SchemaDriftCheckIn
from app.services.ontology_studio.schema_drift import (
    SchemaDriftService,
    list_probeable_drift_targets,
)
from app.workers import broker as _broker  # noqa: F401

logger = logging.getLogger(__name__)
settings = get_settings()

DRIFT_QUEUE = "structured"
SCHEDULER_ACTOR = "schema-drift"

_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = create_session_factory(create_engine(settings))
    return _session_factory


@dramatiq.actor(queue_name=DRIFT_QUEUE, max_retries=0, time_limit=15 * 60 * 1000)
async def check_schema_drift_source(org_id: str, source_id: str) -> None:
    factory = get_session_factory()
    async with factory() as session:
        try:
            out = await SchemaDriftService(
                session, org_id=org_id, actor_id=None
            ).check(SchemaDriftCheckIn(source_id=source_id))
            await session.commit()
            logger.info(
                "schema_drift_check_finished",
                extra={
                    "org_id": org_id,
                    "source_id": source_id,
                    "status": out.status,
                    "affected": out.summary.affected_mappings,
                    "missing": out.summary.missing_columns,
                },
            )
        except ValidationAppError as exc:
            await session.rollback()
            detail = exc.detail if isinstance(exc.detail, dict) else {}
            if detail.get("code") == "probe_unavailable":
                logger.warning(
                    "schema_drift_probe_unavailable",
                    extra={"org_id": org_id, "source_id": source_id, "detail": detail},
                )
                return
            logger.exception(
                "schema_drift_check_failed",
                extra={"org_id": org_id, "source_id": source_id},
            )
            raise
        except Exception:
            await session.rollback()
            logger.exception(
                "schema_drift_check_failed",
                extra={"org_id": org_id, "source_id": source_id},
            )
            raise


@dramatiq.actor(queue_name=DRIFT_QUEUE, max_retries=0, time_limit=5 * 60 * 1000)
async def dispatch_schema_drift_checks() -> None:
    factory = get_session_factory()
    targets: list[tuple[str, str]] = []
    async with factory() as session:
        targets = await list_probeable_drift_targets(session)
    for org_id, source_id in targets:
        check_schema_drift_source.send(org_id, source_id)
        logger.info(
            "schema_drift_dispatched",
            extra={"org_id": org_id, "source_id": source_id, "actor": SCHEDULER_ACTOR},
        )
