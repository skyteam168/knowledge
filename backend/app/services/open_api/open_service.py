"""What external agents can do: list granted knowledge bases, retrieve passages, ask questions.

Every call runs as the client's service user, so ACL pre-filtering, the PG re-check, traces
and audit logs behave as for a person; the client's granted knowledge bases are an extra
hard bound (SearchParams.allowed_kb_ids / AnswerService.allowed_kb_ids).
"""

import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError, NotFoundError
from app.core.storage import ObjectStorage
from app.llm import LLMGateway
from app.models import Conversation, KnowledgeBase
from app.repositories.chat_repo import ConversationRepository
from app.retrieval.pipeline import RetrievalPipeline
from app.schemas.chat import AskIn
from app.schemas.open_api import (
    OpenChatIn,
    OpenChatOut,
    OpenChunkOut,
    OpenEntityReadIn,
    OpenEntityReadOut,
    OpenGraphTraverseIn,
    OpenGraphTraverseOut,
    OpenKbOut,
    OpenRetrieveIn,
    OpenRetrieveOut,
)
from app.services.authz import AuthzCache
from app.services.chat.answer_images import resolve_page_image
from app.services.chat.answer_service import AnswerService, ChatEvent
from app.services.chat.conversation_service import DEFAULT_TITLE, RESOURCE_CONVERSATION
from app.services.chat.ko_source import PublishedKnowledgeObjects
from app.services.context import BaseService, RequestContext
from app.services.knowledge.access import KnowledgeAccess
from app.services.knowledge.document_effect import restricts_external_export
from app.services.knowledge.protection import (
    CONTROLLED_EXPORT_HINT,
    limit_export_text,
    protection_of,
)
from app.services.open_api.auth import ApiCaller
from app.services.open_api.entity_service import OpenEntityService
from app.services.search.search_service import SearchParams, SearchService
from app.services.security.pii import PiiMasker

RESOURCE_API_CLIENT = "api_client"
TITLE_CHARS = 30


class OpenChatFailedError(AppError):
    status_code = 502
    code = "CHAT_FAILED"
    message = "Answer generation failed"


@dataclass
class ChatOutcome:
    """Collected while streaming, for call logs and the non-streaming response."""

    conversation_id: str = ""
    message_id: str = ""
    answer: str = ""
    grounding: str | None = None
    citations: list[dict[str, Any]] = field(default_factory=list)
    steps: dict[str, dict[str, Any]] = field(default_factory=dict)
    trace_id: str | None = None
    error: dict[str, Any] | None = None
    tokens: list[str] = field(default_factory=list)

    def feed(self, event: ChatEvent) -> None:
        data = event.data
        if event.type == "meta":
            self.conversation_id = str(data.get("conversation_id") or "")
            self.message_id = str(data.get("message_id") or "")
            self.trace_id = data.get("trace_id")
        elif event.type == "step":
            self.steps[str(data["step"])] = dict(data)
        elif event.type == "token":
            self.tokens.append(str(data.get("text") or ""))
        elif event.type == "citations":
            self.citations = list(data.get("citations") or [])
        elif event.type == "done":
            self.answer = str(data.get("answer") or "".join(self.tokens))
            self.grounding = data.get("grounding")
            self.trace_id = data.get("trace_id") or self.trace_id
        elif event.type == "error":
            self.error = dict(data)

    @property
    def document_ids(self) -> list[str]:
        return list(dict.fromkeys(str(c.get("document_id")) for c in self.citations))


class OpenApiService(BaseService):
    def __init__(
        self,
        session: AsyncSession,
        ctx: RequestContext,
        authz_cache: AuthzCache,
        *,
        caller: ApiCaller,
        pipeline: RetrievalPipeline,
        gateway: LLMGateway,
        settings: Settings,
        storage: ObjectStorage | None = None,
    ) -> None:
        super().__init__(session, ctx, authz_cache)
        self.caller = caller
        self.pipeline = pipeline
        self.gateway = gateway
        self.settings = settings
        self.storage = storage

    # ---- knowledge bases ---------------------------------------------------------------

    async def knowledge_bases(self) -> list[OpenKbOut]:
        if not self.caller.kb_ids:
            return []
        stmt = (
            select(KnowledgeBase)
            .where(
                KnowledgeBase.org_id == self.org_id,
                KnowledgeBase.deleted_at.is_(None),
                KnowledgeBase.id.in_(sorted(self.caller.kb_ids)),
                KnowledgeAccess(self.session).readable_kb_clause(self.ctx.user),
            )
            .order_by(KnowledgeBase.name)
        )
        kbs = (await self.session.execute(stmt)).scalars()
        return [OpenKbOut(id=kb.id, name=kb.name, description=kb.description) for kb in kbs]

    # ---- retrieval ---------------------------------------------------------------------

    async def retrieve(self, data: OpenRetrieveIn, *, audit: bool = True) -> OpenRetrieveOut:
        started = time.perf_counter()
        kb_ids = self.caller.resolve_kbs(data.kb_ids)
        search = SearchService(
            self.session, self.ctx, self.authz_cache, pipeline=self.pipeline, settings=self.settings
        )
        run = await search.execute(
            SearchParams(
                q=data.query,
                kb_ids=tuple(kb_ids),
                top_k=min(data.top_k, self.settings.open_api_max_top_k),
                allowed_kb_ids=self.caller.kb_ids,
            )
        )
        limit = self.settings.open_api_content_max_chars
        controlled_limit = self.settings.controlled_export_max_chars
        mask: Callable[[str], str] = (
            PiiMasker(self.settings.pii_types).mask
            if self.settings.pii_mask_on_output
            else (lambda s: s)
        )
        results = [
            r
            for r in (run.outcome.results if run.outcome else [])
            if r.passage.document.kb_id in self.caller.kb_ids
        ]
        access = KnowledgeAccess(self.session)
        doc_ids = [r.passage.document.id for r in results if not r.passage.is_ko]
        readable = await access.readable_documents(self.ctx.user, doc_ids) if doc_ids else {}
        items: list[OpenChunkOut] = []
        for r in results:
            image_url, image_mime = (None, None)
            if not r.passage.is_ko:
                image_url, image_mime = await resolve_page_image(
                    self.session,
                    self.storage,
                    self.settings,
                    document_id=r.passage.document.id,
                    version=r.passage.document.version,
                    slide_number=r.passage.slide_number,
                    page_start=r.passage.page_start,
                    viewer_id=self.ctx.user.id,
                    absolute=True,
                )
            body = r.passage.content
            copy_protect = False
            if not r.passage.is_ko:
                pair = readable.get(r.passage.document.id)
                if pair is not None:
                    doc, kb = pair
                    perm = await access.document_permission(self.ctx.user, doc, kb)
                    protection = protection_of(kb, doc)
                    if protection.limits_export(perm.value if perm else None) or (
                        restricts_external_export(doc.classification)
                    ):
                        copy_protect = True
            if copy_protect:
                truncated = len(body.strip()) > controlled_limit
                body = limit_export_text(body, controlled_limit) or CONTROLLED_EXPORT_HINT
            else:
                truncated = len(body) > limit
                body = body[:limit]
            items.append(
                OpenChunkOut(
                    rank=r.rank,
                    chunk_id=r.passage.chunk_id,
                    document_id=r.passage.document.id,
                    title=r.passage.document.title,
                    kb_id=r.passage.document.kb_id,
                    kb_name=r.passage.document.kb_name,
                    heading_path=list(r.passage.heading_path),
                    content=mask(body),
                    score=r.rerank_score,
                    page_start=r.passage.page_start,
                    page_end=r.passage.page_end,
                    slide_number=r.passage.slide_number,
                    is_ko=r.passage.is_ko,
                    image_url=image_url,
                    image_mime_type=image_mime,
                    copy_protect=copy_protect,
                    content_truncated=truncated,
                )
            )
        if audit:
            await self.audit.record(
                self.audit_ctx,
                "openapi.retrieve",
                RESOURCE_API_CLIENT,
                self.caller.client_id,
                None,
                {
                    "query": data.query[: self.settings.open_api_log_query_chars],
                    "kb_ids": kb_ids,
                    "document_ids": list(dict.fromkeys(i.document_id for i in items)),
                    "retrieval_trace_id": run.trace.id,
                },
            )
        return OpenRetrieveOut(
            query=data.query,
            kb_ids=kb_ids,
            items=items,
            total=len(items),
            trace_id=run.trace.id,
            took_ms=round((time.perf_counter() - started) * 1000, 2),
        )

    # ---- question answering ------------------------------------------------------------

    async def prepare_chat(self, data: OpenChatIn) -> tuple[str, AskIn]:
        """Validates scope and conversation ownership before any streaming starts."""
        kb_ids = self.caller.resolve_kbs(data.kb_ids)
        repo = ConversationRepository(self.session)
        if data.conversation_id:
            conv = await repo.get_owned(self.org_id, self.ctx.user.id, data.conversation_id)
            if conv is None:
                raise NotFoundError("Conversation not found")
        else:
            conv = Conversation(
                org_id=self.org_id,
                user_id=self.ctx.user.id,
                title=data.question[:TITLE_CHARS] or DEFAULT_TITLE,
                kb_ids=kb_ids,
            )
            self.session.add(conv)
            await self.session.flush()
            await self.audit.record(
                self.audit_ctx,
                "openapi.conversation.create",
                RESOURCE_CONVERSATION,
                conv.id,
                None,
                {"client_id": self.caller.client_id, "kb_ids": kb_ids},
            )
        conversation_id = conv.id
        await self.session.commit()
        return conversation_id, AskIn(content=data.question, kb_ids=kb_ids)

    async def chat_events(
        self, conversation_id: str, ask: AskIn, outcome: ChatOutcome
    ) -> AsyncIterator[ChatEvent]:
        answer = AnswerService(
            self.session,
            self.ctx,
            self.authz_cache,
            pipeline=self.pipeline,
            gateway=self.gateway,
            settings=self.settings,
            ko_source=PublishedKnowledgeObjects(
                self.session, self.ctx.user, self.settings.chat_expand_ko_limit
            ),
            allowed_kb_ids=self.caller.kb_ids,
            storage=self.storage,
            absolute_links=True,
        )
        async for event in answer.stream(conversation_id, ask):
            outcome.feed(event)
            yield event

    async def chat(self, data: OpenChatIn) -> tuple[OpenChatOut, ChatOutcome]:
        conversation_id, ask = await self.prepare_chat(data)
        outcome = ChatOutcome()
        async for _ in self.chat_events(conversation_id, ask, outcome):
            pass
        if outcome.error is not None:
            raise OpenChatFailedError(
                str(outcome.error.get("message") or OpenChatFailedError.message),
                detail={"code": outcome.error.get("code"), "trace_id": outcome.trace_id},
            )
        return (
            OpenChatOut(
                conversation_id=outcome.conversation_id or conversation_id,
                message_id=outcome.message_id,
                answer=outcome.answer,
                grounding=outcome.grounding,
                citations=outcome.citations,
                steps=list(outcome.steps.values()),
                trace_id=outcome.trace_id,
            ),
            outcome,
        )

    # ---- entity / graph ----------------------------------------------------------------

    def _entities(self) -> OpenEntityService:
        return OpenEntityService(self.session, self.ctx, self.authz_cache, self.caller)

    async def entity_read(self, data: OpenEntityReadIn) -> OpenEntityReadOut:
        return await self._entities().entity_read(data)

    async def graph_traverse(self, data: OpenGraphTraverseIn) -> OpenGraphTraverseOut:
        return await self._entities().graph_traverse(data)

    def _ontology_tools(self) -> "OpenOntologyTools":
        from app.services.open_api.ontology_tools import OpenOntologyTools

        return OpenOntologyTools(self.session, self.ctx, self.authz_cache, self.caller)

    async def describe_ontology(self, *, scope: str = "summary", version: str = "published"):
        return await self._ontology_tools().describe_ontology(scope=scope, version=version)

    async def list_metrics(self):
        return await self._ontology_tools().list_metrics()

    async def search_metrics(self, *, query: str):
        return await self._ontology_tools().search_metrics(query=query)

    async def describe_metric(self, *, metric_id: str | None = None, code: str | None = None):
        return await self._ontology_tools().describe_metric(
            metric_id=metric_id, code=code
        )

    async def plan_query(self, data):
        return await self._ontology_tools().plan_query(data)

    async def execute_plan(self, data):
        return await self._ontology_tools().execute_plan(data)

    async def preview_plan_sql(self, data):
        return await self._ontology_tools().preview_plan_sql(data)

    async def list_mappings(self, *, metric_code: str | None = None, object_type: str | None = None):
        return await self._ontology_tools().list_mappings(
            metric_code=metric_code, object_type=object_type
        )

    async def list_sources(self):
        return await self._ontology_tools().list_sources()

    async def check_schema_drift(self, data):
        return await self._ontology_tools().check_schema_drift(data)

    async def get_object(self, data):
        return await self._ontology_tools().get_object(data)

    async def query_objects(self, data):
        return await self._ontology_tools().query_objects(data)

    async def aggregate_objects(self, data):
        return await self._ontology_tools().aggregate_objects(data)

    async def traverse(self, data):
        return await self._ontology_tools().traverse(data)

    def _action_runtime(self):
        from app.services.action.runtime import ActionRuntime

        return ActionRuntime(self.session, self.ctx)

    async def list_actions(self):
        from app.models import ApiScope
        from app.schemas.open_api import OpenActionListOut, OpenActionTypeOut

        self.caller.require_scope(ApiScope.ACTION)
        rows = await self._action_runtime().list_actions()
        return OpenActionListOut(
            items=[
                OpenActionTypeOut(
                    name=r.name,
                    description=r.description,
                    input_schema=dict(r.input_schema or {}),
                    preconditions=dict(r.preconditions or {}),
                    risk=r.risk,
                    systems=[str(s) for s in (r.systems or [])],
                )
                for r in rows
            ]
        )

    async def approve_action(self, data):
        from app.models import ApiScope
        from app.schemas.open_api import OpenActionApproveOut

        self.caller.require_scope(ApiScope.ACTION)
        row = await self._action_runtime().create_approval(
            data.action_type,
            dict(data.input or {}),
            acknowledge_risk=bool(data.acknowledge_risk),
        )
        return OpenActionApproveOut(
            approval_id=row.id,
            expires_at=row.expires_at,
            action_type=row.action_type,
        )

    async def invoke_action(self, data):
        from app.models import ApiScope
        from app.schemas.open_api import OpenActionInvokeOut

        self.caller.require_scope(ApiScope.ACTION)
        out = await self._action_runtime().execute(
            data.action_type,
            dict(data.input or {}),
            idempotency_key=data.idempotency_key,
            approval_id=data.approval_id,
            dry_run=bool(data.dry_run),
        )
        return OpenActionInvokeOut(
            status=out.status,
            action_type=out.action_type,
            execution_id=out.execution_id,
            result=out.result,
            error=out.error,
            approval_id=out.approval_id,
            rule_verdict=out.rule_verdict,
        )
