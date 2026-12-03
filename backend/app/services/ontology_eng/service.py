"""Ontology engineering: projects, version chains, and scoped type stubs (QONT1)."""

from __future__ import annotations

import asyncio
import re
import time

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.storage import ObjectStorage
from app.graph.neo4j import graph_read_backend
from app.llm.gateway import LLMGateway
from app.models.base import utcnow
from app.models.knowledge import Document
from app.models.ontology_eng import (
    OntologyAiRoundStatus,
    OntologyAiTaskSourceKind,
    OntologyAiTaskStatus,
    OntologyAttrRefKind,
    OntologyAxiomKind,
    OntologyAxiomLevel,
    OntologyDataRuleCombinator,
    OntologyDataRuleConditionKind,
    OntologyDatatypeKind,
    OntologyEngAiCandidate,
    OntologyEngAiEvidence,
    OntologyEngAiRound,
    OntologyEngAiTask,
    OntologyEngAxiom,
    OntologyEngBusinessDatatype,
    OntologyEngDataRule,
    OntologyEngDataRuleCondition,
    OntologyEngEnum,
    OntologyEngEnumItem,
    OntologyEngGoal,
    OntologyEngGoalRelationLink,
    OntologyEngGoalTypeLink,
    OntologyEngGoalVerification,
    OntologyEngQualityRun,
    OntologyEngRelation,
    OntologyEngRelationEdge,
    OntologyEngType,
    OntologyEngTypeAttr,
    OntologyGoalPriority,
    OntologyGoalVerifyStatus,
    OntologyPlatformType,
    OntologyProject,
    OntologyProjectVersion,
)
from app.models.terminology import TerminologyEntity, TerminologyStatus
from app.repositories.ontology_eng_repo import OntologyEngRepository
from app.schemas.common import Page
from app.schemas.ontology_eng import (
    OntologyEngAiCandidateOut,
    OntologyEngAiEvidenceOut,
    OntologyEngAiPipelineOut,
    OntologyEngAiRoundOut,
    OntologyEngAiTaskCreate,
    OntologyEngAiTaskOut,
    OntologyEngAxiomCreate,
    OntologyEngAxiomOut,
    OntologyEngBusinessDatatypeCreate,
    OntologyEngBusinessDatatypeOut,
    OntologyEngDataRuleConditionOut,
    OntologyEngDataRuleCreate,
    OntologyEngDataRuleEvaluateOut,
    OntologyEngDataRuleHitOut,
    OntologyEngDataRuleOut,
    OntologyEngEnumCreate,
    OntologyEngEnumDetailOut,
    OntologyEngEnumItemCreate,
    OntologyEngEnumItemOut,
    OntologyEngEnumOut,
    OntologyEngGoalCreate,
    OntologyEngGoalDetailOut,
    OntologyEngGoalOut,
    OntologyEngGoalUpdate,
    OntologyEngGoalVerificationCreate,
    OntologyEngGoalVerificationOut,
    OntologyEngQualityExportOut,
    OntologyEngQualityIssueOut,
    OntologyEngQualityReportOut,
    OntologyEngRelationCreate,
    OntologyEngRelationDetailOut,
    OntologyEngRelationEdgeCreate,
    OntologyEngRelationEdgeOut,
    OntologyEngRelationOut,
    OntologyEngTypeAttrCreate,
    OntologyEngTypeAttrOut,
    OntologyEngTypeCreate,
    OntologyEngTypeDetailOut,
    OntologyEngTypeOut,
    OntologyEngTypeUpdate,
    OntologyProjectCreate,
    OntologyProjectOut,
    OntologyProjectUpdate,
    OntologyProjectVersionCreate,
    OntologyProjectVersionOut,
    OntologyProjectVersionUpdate,
)
from app.services.authz.cache import AuthzCache
from app.services.context import BaseService, RequestContext
from app.services.ontology_eng.ai_adopt import apply_candidate, sort_key
from app.services.ontology_eng.ai_pipeline import (
    ROUNDS,
    AiRoundModel,
    CandidateDraft,
    EvidenceItem,
    GatewayAiRoundModel,
    RoundSpec,
    elapsed_ms,
    is_timeout,
    parse_round_output,
    structure_document,
    system_prompt,
    user_prompt,
)
from app.services.ontology_eng.data_rules import condition_violated, rule_failed
from app.services.ontology_eng.datatypes import (
    normalize_datatype_config,
    validate_value_against_config,
)
from app.services.ontology_eng.quality import build_quality_report
from app.services.outbox_service import ONTOLOGY_GRAPH, OutboxService

RESOURCE_PROJECT = "ontology_project"
RESOURCE_VERSION = "ontology_project_version"
RESOURCE_TYPE = "ontology_eng_type"
RESOURCE_RELATION = "ontology_eng_relation"
RESOURCE_GOAL = "ontology_eng_goal"
RESOURCE_ENUM = "ontology_eng_enum"
RESOURCE_DATATYPE = "ontology_eng_business_datatype"
RESOURCE_TYPE_ATTR = "ontology_eng_type_attr"
RESOURCE_AXIOM = "ontology_eng_axiom"
RESOURCE_DATA_RULE = "ontology_eng_data_rule"
RESOURCE_AI_TASK = "ontology_eng_ai_task"

AI_TASK_MAX_BYTES = 5 * 1024 * 1024
AI_ROUND_TIMEOUT_SECONDS = 45.0
AI_TASK_ALLOWED_SUFFIXES = frozenset(
    {".txt", ".pdf", ".html", ".xlsx", ".xls", ".docx", ".csv", ".md", ".ttl"}
)

_SCOPES = {"project", "global"}
_REF_KINDS = {k.value for k in OntologyAttrRefKind}
_PLATFORM_TYPES = {k.value for k in OntologyPlatformType}
_DATATYPE_KINDS = {k.value for k in OntologyDatatypeKind}
_AXIOM_KINDS = {k.value for k in OntologyAxiomKind}
_AXIOM_LEVELS = {k.value for k in OntologyAxiomLevel}
_DATA_RULE_KINDS = {k.value for k in OntologyDataRuleConditionKind}
_DATA_RULE_COMBINATORS = {k.value for k in OntologyDataRuleCombinator}
_RANGE_OPS = {"gt", "gte", "lt", "lte", "eq", "neq"}

_PRIORITIES = {p.value for p in OntologyGoalPriority}
_VERIFY_STATUSES = {s.value for s in OntologyGoalVerifyStatus}
_VERIFY_RESULTS = {
    OntologyGoalVerifyStatus.COVERED.value,
    OntologyGoalVerifyStatus.UNCOVERED.value,
}

_NS_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:[^\s]+$")
_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class OntologyEngService(BaseService):
    def __init__(
        self,
        session: AsyncSession,
        ctx: RequestContext,
        authz_cache: AuthzCache,
        storage: ObjectStorage | None = None,
        llm: LLMGateway | None = None,
        parse_model: AiRoundModel | None = None,
    ) -> None:
        super().__init__(session, ctx, authz_cache)
        self.graph_backend = graph_read_backend(get_settings())
        self.repo = OntologyEngRepository(session)
        self.storage = storage
        self.llm = llm
        self.parse_model = parse_model
        self.ai_round_timeout_seconds = AI_ROUND_TIMEOUT_SECONDS

    def _project_out(
        self,
        project: OntologyProject,
        current: OntologyProjectVersion | None = None,
    ) -> OntologyProjectOut:
        return OntologyProjectOut(
            id=project.id,
            name=project.name,
            namespace=project.namespace,
            description=project.description,
            current_version_id=current.id if current else None,
            current_version_label=current.version_label if current else None,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )

    def _version_out(self, row: OntologyProjectVersion) -> OntologyProjectVersionOut:
        return OntologyProjectVersionOut(
            id=row.id,
            project_id=row.project_id,
            version_label=row.version_label,
            base_version_id=row.base_version_id,
            enabled=row.enabled,
            is_current=row.is_current,
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _type_out(self, row: OntologyEngType) -> OntologyEngTypeOut:
        return OntologyEngTypeOut(
            id=row.id,
            project_id=row.project_id,
            version_id=row.version_id,
            name=row.name,
            term_id=row.term_id,
            parent_id=row.parent_id,
            color=row.color,
            display_order=int(row.display_order or 0),
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def _assert_parent_ok(
        self,
        *,
        project_id: str,
        version_id: str,
        type_id: str | None,
        parent_id: str | None,
    ) -> None:
        if not parent_id:
            return
        parent = await self.repo.get_type(self.org_id, parent_id)
        if (
            parent is None
            or parent.project_id != project_id
            or parent.version_id != version_id
        ):
            raise ValidationAppError("parent type must be in the same version")
        if type_id is None:
            return
        # Walk ancestors: parent must not be self or a descendant of self.
        if parent_id == type_id:
            raise ValidationAppError("type cannot be its own parent")
        seen: set[str] = {type_id}
        cursor: str | None = parent_id
        while cursor:
            if cursor in seen:
                raise ValidationAppError("type cannot be set under its own descendant")
            seen.add(cursor)
            node = await self.repo.get_type(self.org_id, cursor)
            if node is None:
                break
            cursor = node.parent_id

    def _enum_out(self, row: OntologyEngEnum) -> OntologyEngEnumOut:
        return OntologyEngEnumOut(
            id=row.id,
            project_id=row.project_id,
            name=row.name,
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _enum_item_out(self, row: OntologyEngEnumItem) -> OntologyEngEnumItemOut:
        return OntologyEngEnumItemOut(
            id=row.id,
            enum_id=row.enum_id,
            label=row.label,
            key=row.key,
            sort_order=row.sort_order,
            enabled=row.enabled,
            description=row.description,
            note=row.note,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _datatype_out(
        self, row: OntologyEngBusinessDatatype
    ) -> OntologyEngBusinessDatatypeOut:
        return OntologyEngBusinessDatatypeOut(
            id=row.id,
            project_id=row.project_id,
            name=row.name,
            kind=row.kind,
            config=dict(row.config or {}),
            enum_id=row.enum_id,
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _type_attr_out(self, row: OntologyEngTypeAttr) -> OntologyEngTypeAttrOut:
        return OntologyEngTypeAttrOut(
            id=row.id,
            type_id=row.type_id,
            name=row.name,
            code=row.code,
            description=row.description,
            ref_kind=row.ref_kind,
            platform_type=row.platform_type,
            business_datatype_id=row.business_datatype_id,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _resolve_scope_project_id(
        self, scope: str, project_id: str | None
    ) -> str | None:
        scope_norm = (scope or "project").strip().lower()
        if scope_norm not in _SCOPES:
            raise ValidationAppError("scope must be project or global")
        if scope_norm == "global":
            return None
        if not project_id:
            raise ValidationAppError("project scope requires project_id")
        return project_id

    async def _get_term(self, term_id: str) -> TerminologyEntity:
        term = await self.session.scalar(
            select(TerminologyEntity).where(
                TerminologyEntity.org_id == self.org_id,
                TerminologyEntity.id == term_id,
            )
        )
        if term is None:
            raise NotFoundError("Terminology entity not found")
        return term

    def _normalize_namespace(self, raw: str) -> str:
        ns = raw.strip()
        if not ns or not _NS_RE.match(ns):
            raise ValidationAppError(
                "namespace must be a URI-like string (e.g. https://example.com/onto#)"
            )
        return ns

    def _normalize_label(self, raw: str) -> str:
        label = raw.strip()
        if not label or not _LABEL_RE.match(label):
            raise ValidationAppError(
                "version_label must be alphanumeric with optional ._- (max 64)"
            )
        return label

    async def list_projects(self) -> list[OntologyProjectOut]:
        projects = await self.repo.list_projects(self.org_id)
        out: list[OntologyProjectOut] = []
        for p in projects:
            current = await self.repo.get_current_version(self.org_id, p.id)
            out.append(self._project_out(p, current))
        return out

    async def get_project(self, project_id: str) -> OntologyProjectOut:
        project = await self.repo.get_project(self.org_id, project_id)
        if project is None:
            raise NotFoundError("Ontology project not found")
        current = await self.repo.get_current_version(self.org_id, project.id)
        return self._project_out(project, current)

    async def create_project(self, data: OntologyProjectCreate) -> OntologyProjectOut:
        name = data.name.strip()
        if not name:
            raise ValidationAppError("name is required")
        namespace = self._normalize_namespace(data.namespace)
        if await self.repo.get_project_by_name(self.org_id, name) is not None:
            raise ConflictError("Project name already exists")
        if await self.repo.get_project_by_namespace(self.org_id, namespace) is not None:
            raise ConflictError("Project namespace already exists")

        project = OntologyProject(
            org_id=self.org_id,
            name=name,
            namespace=namespace,
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(project)
        await self.session.flush()

        version = OntologyProjectVersion(
            org_id=self.org_id,
            project_id=project.id,
            version_label="v1",
            base_version_id=None,
            enabled=True,
            is_current=True,
            description="Initial version",
            created_by=self.ctx.user.id,
        )
        self.session.add(version)
        await self.session.flush()

        out = self._project_out(project, version)
        await self.audit.record(
            self.audit_ctx,
            "ontology_project.create",
            RESOURCE_PROJECT,
            project.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def update_project(
        self, project_id: str, data: OntologyProjectUpdate
    ) -> OntologyProjectOut:
        project = await self.repo.get_project(self.org_id, project_id)
        if project is None:
            raise NotFoundError("Ontology project not found")
        before = (await self.get_project(project_id)).model_dump(mode="json")

        if data.name is not None:
            name = data.name.strip()
            if not name:
                raise ValidationAppError("name is required")
            other = await self.repo.get_project_by_name(self.org_id, name)
            if other is not None and other.id != project.id:
                raise ConflictError("Project name already exists")
            project.name = name
        if data.namespace is not None:
            namespace = self._normalize_namespace(data.namespace)
            other = await self.repo.get_project_by_namespace(self.org_id, namespace)
            if other is not None and other.id != project.id:
                raise ConflictError("Project namespace already exists")
            project.namespace = namespace
        if data.description is not None:
            project.description = data.description.strip() or None

        await self.session.flush()
        current = await self.repo.get_current_version(self.org_id, project.id)
        out = self._project_out(project, current)
        await self.audit.record(
            self.audit_ctx,
            "ontology_project.update",
            RESOURCE_PROJECT,
            project.id,
            before,
            out.model_dump(mode="json"),
        )
        return out

    async def delete_project(self, project_id: str) -> None:
        project = await self.repo.get_project(self.org_id, project_id)
        if project is None:
            raise NotFoundError("Ontology project not found")
        before = (await self.get_project(project_id)).model_dump(mode="json")
        await self.session.delete(project)
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_project.delete",
            RESOURCE_PROJECT,
            project_id,
            before,
            None,
        )

    async def list_versions(self, project_id: str) -> list[OntologyProjectVersionOut]:
        project = await self.repo.get_project(self.org_id, project_id)
        if project is None:
            raise NotFoundError("Ontology project not found")
        rows = await self.repo.list_versions(self.org_id, project_id)
        return [self._version_out(r) for r in rows]

    async def create_version(
        self, project_id: str, data: OntologyProjectVersionCreate
    ) -> OntologyProjectVersionOut:
        project = await self.repo.get_project(self.org_id, project_id)
        if project is None:
            raise NotFoundError("Ontology project not found")
        label = self._normalize_label(data.version_label)
        if await self.repo.get_version_by_label(self.org_id, project_id, label) is not None:
            raise ConflictError("Version label already exists in this project")

        base_id: str | None = None
        if data.base_version_id:
            base = await self.repo.get_version(self.org_id, data.base_version_id)
            if base is None or base.project_id != project_id:
                raise ValidationAppError("base_version_id must belong to this project")
            base_id = base.id

        if data.make_current:
            # Will be set after insert; disabled versions cannot become current.
            pass

        row = OntologyProjectVersion(
            org_id=self.org_id,
            project_id=project_id,
            version_label=label,
            base_version_id=base_id,
            enabled=True,
            is_current=False,
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()

        if data.make_current:
            await self.repo.clear_current(self.org_id, project_id)
            row.is_current = True
            await self.session.flush()

        out = self._version_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_project_version.create",
            RESOURCE_VERSION,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def update_version(
        self, version_id: str, data: OntologyProjectVersionUpdate
    ) -> OntologyProjectVersionOut:
        row = await self.repo.get_version(self.org_id, version_id)
        if row is None:
            raise NotFoundError("Ontology project version not found")
        before = self._version_out(row).model_dump(mode="json")

        if data.description is not None:
            row.description = data.description.strip() or None
        if data.enabled is not None:
            if data.enabled is False and row.is_current:
                raise ValidationAppError("Cannot disable the current version")
            row.enabled = data.enabled

        await self.session.flush()
        out = self._version_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_project_version.update",
            RESOURCE_VERSION,
            row.id,
            before,
            out.model_dump(mode="json"),
        )
        return out

    async def activate_version(self, version_id: str) -> OntologyProjectVersionOut:
        row = await self.repo.get_version(self.org_id, version_id)
        if row is None:
            raise NotFoundError("Ontology project version not found")
        if not row.enabled:
            raise ValidationAppError("Disabled version cannot be set as current")
        before = self._version_out(row).model_dump(mode="json")
        await self.repo.clear_current(self.org_id, row.project_id)
        row.is_current = True
        await self.session.flush()
        out = self._version_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_project_version.activate",
            RESOURCE_VERSION,
            row.id,
            before,
            out.model_dump(mode="json"),
        )
        return out

    async def list_types(
        self, project_id: str, version_id: str
    ) -> list[OntologyEngTypeOut]:
        await self._require_version(project_id, version_id)
        rows = await self.repo.list_types(self.org_id, project_id, version_id)
        return [self._type_out(r) for r in rows]

    async def _publish_graph(self, **payload: object) -> None:
        kind = str(payload.get("kind") or "")
        if kind not in {"type", "subtype", "relation", "edge"}:
            raise ValidationAppError("only ontology graph kinds are projected")
        aggregate_id = str(payload.pop("aggregate_id"))
        await OutboxService(self.session).publish(
            self.org_id,
            "ontology_eng",
            aggregate_id,
            ONTOLOGY_GRAPH,
            {
                "org_id": self.org_id,
                **payload,
            },
        )

    async def _project_type(self, row: OntologyEngType) -> None:
        await self._publish_graph(
            op="upsert",
            kind="type",
            project_id=row.project_id,
            version_id=row.version_id,
            node_id=row.id,
            name=row.name,
            aggregate_id=row.id,
        )
        if row.parent_id:
            await self._publish_graph(
                op="upsert",
                kind="subtype",
                project_id=row.project_id,
                version_id=row.version_id,
                edge_id=f"subtype:{row.id}:{row.parent_id}",
                from_id=row.id,
                to_id=row.parent_id,
                aggregate_id=row.id,
            )

    async def _project_relation(self, row: OntologyEngRelation) -> None:
        if not row.from_type_id or not row.to_type_id:
            return
        await self._publish_graph(
            op="upsert",
            kind="relation",
            project_id=row.project_id,
            version_id=row.version_id,
            edge_id=f"relation:{row.id}",
            from_id=row.from_type_id,
            to_id=row.to_type_id,
            name=row.name,
            aggregate_id=row.id,
        )

    async def create_type(
        self, project_id: str, version_id: str, data: OntologyEngTypeCreate
    ) -> OntologyEngTypeOut:
        await self._require_version(project_id, version_id)
        term_id: str | None = None
        if data.term_id:
            term = await self._get_term(data.term_id)
            if term.status != TerminologyStatus.ACTIVE.value:
                raise ValidationAppError("disabled terminology cannot be selected")
            name = term.canonical_name.strip()
            term_id = term.id
        else:
            name = (data.name or "").strip()
            if not name:
                raise ValidationAppError("name or term_id is required")
        existing = await self.repo.list_types(self.org_id, project_id, version_id)
        if any(t.name == name for t in existing):
            raise ConflictError("Type name already exists in this version")
        parent_id = (data.parent_id or "").strip() or None
        await self._assert_parent_ok(
            project_id=project_id,
            version_id=version_id,
            type_id=None,
            parent_id=parent_id,
        )
        color = (data.color or "").strip() or None
        if color and not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            raise ValidationAppError("color must be #RRGGBB")

        row = OntologyEngType(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            name=name,
            term_id=term_id,
            parent_id=parent_id,
            color=color,
            display_order=int(data.display_order or 0),
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        if data.goal_ids:
            await self._replace_type_goals(row, data.goal_ids)
        await self._project_type(row)
        out = self._type_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_type.create",
            RESOURCE_TYPE,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def update_type(
        self, type_id: str, data: OntologyEngTypeUpdate
    ) -> OntologyEngTypeOut:
        row = await self.repo.get_type(self.org_id, type_id)
        if row is None:
            raise NotFoundError("Ontology eng type not found")
        before = self._type_out(row).model_dump(mode="json")
        old_parent = row.parent_id
        if data.clear_parent:
            row.parent_id = None
        elif data.parent_id is not None:
            parent_id = data.parent_id.strip() or None
            await self._assert_parent_ok(
                project_id=row.project_id,
                version_id=row.version_id,
                type_id=row.id,
                parent_id=parent_id,
            )
            row.parent_id = parent_id
        if data.color is not None:
            color = data.color.strip() or None
            if color and not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                raise ValidationAppError("color must be #RRGGBB")
            row.color = color
        if data.display_order is not None:
            row.display_order = int(data.display_order)
        if data.description is not None:
            row.description = data.description.strip() or None
        await self.session.flush()
        if old_parent and old_parent != row.parent_id:
            await self._publish_graph(
                op="delete",
                kind="subtype",
                project_id=row.project_id,
                version_id=row.version_id,
                edge_id=f"subtype:{row.id}:{old_parent}",
                aggregate_id=row.id,
            )
        await self._project_type(row)
        out = self._type_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_type.update",
            RESOURCE_TYPE,
            type_id,
            before,
            out.model_dump(mode="json"),
        )
        return out

    async def get_type_detail(self, type_id: str) -> OntologyEngTypeDetailOut:
        row = await self.repo.get_type(self.org_id, type_id)
        if row is None:
            raise NotFoundError("Ontology eng type not found")
        attrs = await self.repo.list_type_attrs(self.org_id, type_id)
        goals = await self.repo.list_goals_for_type(self.org_id, type_id)
        base = self._type_out(row)
        return OntologyEngTypeDetailOut(
            **base.model_dump(),
            attrs=[self._type_attr_out(a) for a in attrs],
            goals=[self._goal_out(g) for g in goals],
        )

    async def link_type_goals(
        self, type_id: str, goal_ids: list[str]
    ) -> OntologyEngTypeDetailOut:
        row = await self.repo.get_type(self.org_id, type_id)
        if row is None:
            raise NotFoundError("Ontology eng type not found")
        await self._replace_type_goals(row, goal_ids)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_type.link_goals",
            RESOURCE_TYPE,
            type_id,
            None,
            {"goal_ids": goal_ids},
        )
        return await self.get_type_detail(type_id)

    async def _replace_type_goals(
        self, typ: OntologyEngType, goal_ids: list[str]
    ) -> None:
        unique_ids = list(dict.fromkeys(gid for gid in goal_ids if gid))
        for goal_id in unique_ids:
            goal = await self.repo.get_goal(self.org_id, goal_id)
            if (
                goal is None
                or goal.project_id != typ.project_id
                or goal.version_id != typ.version_id
            ):
                raise ValidationAppError("goal must belong to the same version")
        existing = await self.repo.list_type_goal_links_by_type(self.org_id, typ.id)
        for link in existing:
            await self.session.delete(link)
        await self.session.flush()
        for goal_id in unique_ids:
            self.session.add(
                OntologyEngGoalTypeLink(
                    org_id=self.org_id,
                    goal_id=goal_id,
                    type_id=typ.id,
                )
            )
        await self.session.flush()

    async def delete_type(self, type_id: str) -> None:
        row = await self.repo.get_type(self.org_id, type_id)
        if row is None:
            raise NotFoundError("Ontology eng type not found")
        before = self._type_out(row).model_dump(mode="json")
        if row.parent_id:
            await self._publish_graph(
                op="delete",
                kind="subtype",
                project_id=row.project_id,
                version_id=row.version_id,
                edge_id=f"subtype:{row.id}:{row.parent_id}",
                aggregate_id=row.id,
            )
        await self._publish_graph(
            op="delete",
            kind="type",
            project_id=row.project_id,
            version_id=row.version_id,
            node_id=row.id,
            aggregate_id=row.id,
        )
        await self.session.delete(row)
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_type.delete",
            RESOURCE_TYPE,
            type_id,
            before,
            None,
        )

    def _relation_out(self, row: OntologyEngRelation) -> OntologyEngRelationOut:
        return OntologyEngRelationOut(
            id=row.id,
            project_id=row.project_id,
            version_id=row.version_id,
            name=row.name,
            from_type_id=row.from_type_id,
            to_type_id=row.to_type_id,
            reversible=bool(row.reversible),
            reverse_name=row.reverse_name,
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _relation_edge_out(
        self,
        row: OntologyEngRelationEdge,
        *,
        warnings: list[str] | None = None,
    ) -> OntologyEngRelationEdgeOut:
        return OntologyEngRelationEdgeOut(
            id=row.id,
            relation_id=row.relation_id,
            from_type_id=row.from_type_id,
            to_type_id=row.to_type_id,
            from_ref=row.from_ref,
            to_ref=row.to_ref,
            warnings=list(warnings or []),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _axiom_out(self, row: OntologyEngAxiom) -> OntologyEngAxiomOut:
        return OntologyEngAxiomOut(
            id=row.id,
            project_id=row.project_id,
            version_id=row.version_id,
            kind=row.kind,
            level=row.level,
            subject_type_id=row.subject_type_id,
            config=dict(row.config or {}),
            description=row.description,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _goal_out(self, row: OntologyEngGoal) -> OntologyEngGoalOut:
        return OntologyEngGoalOut(
            id=row.id,
            project_id=row.project_id,
            version_id=row.version_id,
            question=row.question,
            question_source=row.question_source,
            business_scenario=row.business_scenario,
            priority=row.priority,
            acceptance_criteria=row.acceptance_criteria,
            verify_status=row.verify_status,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _verification_out(
        self, row: OntologyEngGoalVerification
    ) -> OntologyEngGoalVerificationOut:
        return OntologyEngGoalVerificationOut(
            id=row.id,
            goal_id=row.goal_id,
            name=row.name,
            result=row.result,
            note=row.note,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def list_relations(
        self, project_id: str, version_id: str
    ) -> list[OntologyEngRelationOut]:
        await self._require_version(project_id, version_id)
        rows = await self.repo.list_relations(self.org_id, project_id, version_id)
        return [self._relation_out(r) for r in rows]

    async def create_relation(
        self, project_id: str, version_id: str, data: OntologyEngRelationCreate
    ) -> OntologyEngRelationOut:
        await self._require_version(project_id, version_id)
        name = data.name.strip()
        if not name:
            raise ValidationAppError("name is required")
        existing = await self.repo.list_relations(self.org_id, project_id, version_id)
        if any(r.name == name for r in existing):
            raise ConflictError("Relation name already exists in this version")
        reversible = bool(data.reversible)
        reverse_name = (data.reverse_name or "").strip() or None
        if reversible and not reverse_name:
            raise ValidationAppError("reversible relation requires reverse_name")
        if not reversible:
            reverse_name = None
        from_type_id = (data.from_type_id or "").strip() or None
        to_type_id = (data.to_type_id or "").strip() or None
        for tid, label in ((from_type_id, "from_type_id"), (to_type_id, "to_type_id")):
            if not tid:
                continue
            typ = await self.repo.get_type(self.org_id, tid)
            if (
                typ is None
                or typ.project_id != project_id
                or typ.version_id != version_id
            ):
                raise ValidationAppError(f"{label} must be a type in this version")
        row = OntologyEngRelation(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            name=name,
            from_type_id=from_type_id,
            to_type_id=to_type_id,
            reversible=reversible,
            reverse_name=reverse_name,
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        if data.goal_ids:
            await self._replace_relation_goals(row, data.goal_ids)
        await self._project_relation(row)
        out = self._relation_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_relation.create",
            RESOURCE_RELATION,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def find_relations_by_name(
        self, project_id: str, version_id: str, name: str
    ) -> list[OntologyEngRelationOut]:
        await self._require_version(project_id, version_id)
        rows = await self.repo.find_relations_by_name(
            self.org_id, project_id, version_id, name.strip()
        )
        return [self._relation_out(r) for r in rows]

    async def get_relation_detail(
        self, relation_id: str
    ) -> OntologyEngRelationDetailOut:
        row = await self.repo.get_relation(self.org_id, relation_id)
        if row is None:
            raise NotFoundError("Ontology eng relation not found")
        goals = await self.repo.list_goals_for_relation(self.org_id, relation_id)
        edges = await self.repo.list_relation_edges(self.org_id, relation_id)
        base = self._relation_out(row)
        return OntologyEngRelationDetailOut(
            **base.model_dump(),
            goals=[self._goal_out(g) for g in goals],
            edges=[self._relation_edge_out(e) for e in edges],
        )

    async def link_relation_goals(
        self, relation_id: str, goal_ids: list[str]
    ) -> OntologyEngRelationDetailOut:
        row = await self.repo.get_relation(self.org_id, relation_id)
        if row is None:
            raise NotFoundError("Ontology eng relation not found")
        await self._replace_relation_goals(row, goal_ids)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_relation.link_goals",
            RESOURCE_RELATION,
            relation_id,
            None,
            {"goal_ids": goal_ids},
        )
        return await self.get_relation_detail(relation_id)

    async def _replace_relation_goals(
        self, rel: OntologyEngRelation, goal_ids: list[str]
    ) -> None:
        unique_ids = list(dict.fromkeys(gid for gid in goal_ids if gid))
        for goal_id in unique_ids:
            goal = await self.repo.get_goal(self.org_id, goal_id)
            if (
                goal is None
                or goal.project_id != rel.project_id
                or goal.version_id != rel.version_id
            ):
                raise ValidationAppError("goal must belong to the same version")
        existing = await self.repo.list_relation_goal_links(self.org_id, rel.id)
        for link in existing:
            await self.session.delete(link)
        await self.session.flush()
        for goal_id in unique_ids:
            self.session.add(
                OntologyEngGoalRelationLink(
                    org_id=self.org_id,
                    goal_id=goal_id,
                    relation_id=rel.id,
                )
            )
        await self.session.flush()

    async def create_relation_edge(
        self, relation_id: str, data: OntologyEngRelationEdgeCreate
    ) -> OntologyEngRelationEdgeOut:
        rel = await self.repo.get_relation(self.org_id, relation_id)
        if rel is None:
            raise NotFoundError("Ontology eng relation not found")
        from_type_id = data.from_type_id.strip()
        to_type_id = data.to_type_id.strip()
        if rel.from_type_id and from_type_id != rel.from_type_id:
            raise ValidationAppError("from_type_id does not match relation domain")
        if rel.to_type_id and to_type_id != rel.to_type_id:
            raise ValidationAppError("to_type_id does not match relation range")
        for tid in (from_type_id, to_type_id):
            typ = await self.repo.get_type(self.org_id, tid)
            if (
                typ is None
                or typ.project_id != rel.project_id
                or typ.version_id != rel.version_id
            ):
                raise ValidationAppError("edge endpoint types must be in same version")
        warnings = await self._check_domain_range_axioms(
            rel, from_type_id=from_type_id, to_type_id=to_type_id
        )
        row = OntologyEngRelationEdge(
            org_id=self.org_id,
            relation_id=relation_id,
            from_type_id=from_type_id,
            to_type_id=to_type_id,
            from_ref=data.from_ref.strip(),
            to_ref=data.to_ref.strip(),
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        await self._publish_graph(
            op="upsert",
            kind="edge",
            project_id=rel.project_id,
            version_id=rel.version_id,
            edge_id=row.id,
            from_id=f"inst:{rel.version_id}:{row.from_ref}",
            to_id=f"inst:{rel.version_id}:{row.to_ref}",
            name=rel.name,
            aggregate_id=row.id,
        )
        out = self._relation_edge_out(row, warnings=warnings)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_relation_edge.create",
            RESOURCE_RELATION,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def delete_relation_edge(self, edge_id: str) -> None:
        row = await self.repo.get_relation_edge(self.org_id, edge_id)
        if row is None:
            raise NotFoundError("Ontology eng relation edge not found")
        rel = await self.repo.get_relation(self.org_id, row.relation_id)
        if rel is None:
            raise NotFoundError("Ontology eng relation not found")
        await self._publish_graph(
            op="delete",
            kind="edge",
            project_id=rel.project_id,
            version_id=rel.version_id,
            edge_id=row.id,
            aggregate_id=row.id,
        )
        await self.session.delete(row)
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_relation_edge.delete",
            RESOURCE_RELATION,
            edge_id,
            {"id": edge_id},
            None,
        )

    async def list_axioms(
        self, project_id: str, version_id: str
    ) -> list[OntologyEngAxiomOut]:
        await self._require_version(project_id, version_id)
        rows = await self.repo.list_axioms(self.org_id, project_id, version_id)
        return [self._axiom_out(r) for r in rows]

    async def create_axiom(
        self, project_id: str, version_id: str, data: OntologyEngAxiomCreate
    ) -> OntologyEngAxiomOut:
        await self._require_version(project_id, version_id)
        kind = data.kind.strip()
        level = (data.level or OntologyAxiomLevel.ERROR.value).strip()
        if kind not in _AXIOM_KINDS:
            raise ValidationAppError("unsupported axiom kind")
        if level not in _AXIOM_LEVELS:
            raise ValidationAppError("level must be hint, warning, or error")
        subject_type_id = (data.subject_type_id or "").strip()
        if not subject_type_id:
            raise ValidationAppError("subject_type_id is required")
        subject = await self.repo.get_type(self.org_id, subject_type_id)
        if (
            subject is None
            or subject.project_id != project_id
            or subject.version_id != version_id
        ):
            raise ValidationAppError("subject type must be in this version")
        config = dict(data.config or {})
        await self._validate_axiom_config(
            project_id, version_id, kind, subject_type_id, config
        )
        if kind == OntologyAxiomKind.DISJOINT.value:
            await self._reject_equivalent_and_disjoint(
                project_id, version_id, subject_type_id, config, level
            )
        if kind == OntologyAxiomKind.EQUIVALENT.value:
            await self._reject_equivalent_and_disjoint(
                project_id, version_id, subject_type_id, config, level, as_equivalent=True
            )
        if kind == OntologyAxiomKind.SUBTYPE.value and level == OntologyAxiomLevel.ERROR.value:
            parent_id = str(config.get("parent_type_id") or "")
            await self._assert_parent_ok(
                project_id=project_id,
                version_id=version_id,
                type_id=subject_type_id,
                parent_id=parent_id or None,
            )
        row = OntologyEngAxiom(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            kind=kind,
            level=level,
            subject_type_id=subject_type_id,
            config=config,
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        if kind == OntologyAxiomKind.SUBTYPE.value:
            parent_id = str(config.get("parent_type_id") or "").strip()
            if parent_id:
                await self._publish_graph(
                    op="upsert",
                    kind="subtype",
                    project_id=project_id,
                    version_id=version_id,
                    edge_id=f"axiom-subtype:{row.id}",
                    from_id=subject_type_id,
                    to_id=parent_id,
                    aggregate_id=row.id,
                )
        out = self._axiom_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_axiom.create",
            RESOURCE_AXIOM,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def _validate_axiom_config(
        self,
        project_id: str,
        version_id: str,
        kind: str,
        subject_type_id: str,
        config: dict,
    ) -> None:
        if kind == OntologyAxiomKind.SUBTYPE.value:
            parent_id = str(config.get("parent_type_id") or "").strip()
            if not parent_id:
                raise ValidationAppError("subtype axiom requires parent_type_id")
            parent = await self.repo.get_type(self.org_id, parent_id)
            if (
                parent is None
                or parent.project_id != project_id
                or parent.version_id != version_id
            ):
                raise ValidationAppError("parent_type_id must be in this version")
            return
        if kind in {
            OntologyAxiomKind.EQUIVALENT.value,
            OntologyAxiomKind.DISJOINT.value,
        }:
            other_id = str(config.get("other_type_id") or "").strip()
            if not other_id:
                raise ValidationAppError(f"{kind} axiom requires other_type_id")
            other = await self.repo.get_type(self.org_id, other_id)
            if (
                other is None
                or other.project_id != project_id
                or other.version_id != version_id
            ):
                raise ValidationAppError("other_type_id must be in this version")
            if other_id == subject_type_id:
                raise ValidationAppError(f"{kind} cannot reference the same type")
            return
        if kind == OntologyAxiomKind.DOMAIN_RANGE.value:
            relation_id = str(config.get("relation_id") or "").strip()
            if not relation_id:
                raise ValidationAppError("domain_range axiom requires relation_id")
            rel = await self.repo.get_relation(self.org_id, relation_id)
            if (
                rel is None
                or rel.project_id != project_id
                or rel.version_id != version_id
            ):
                raise ValidationAppError("relation_id must be in this version")
            return
        if kind == OntologyAxiomKind.ATTR_RANGE.value:
            attr_id = str(config.get("attr_id") or "").strip()
            if not attr_id:
                raise ValidationAppError("attr_range axiom requires attr_id")
            attr = await self.repo.get_type_attr(self.org_id, attr_id)
            if attr is None or attr.type_id != subject_type_id:
                raise ValidationAppError("attr_id must belong to subject type")
            return
        raise ValidationAppError(f"unsupported axiom kind: {kind}")

    async def _reject_equivalent_and_disjoint(
        self,
        project_id: str,
        version_id: str,
        subject_type_id: str,
        config: dict,
        level: str,
        *,
        as_equivalent: bool = False,
    ) -> None:
        if level != OntologyAxiomLevel.ERROR.value:
            return
        other_id = str(config.get("other_type_id") or "").strip()
        existing = await self.repo.list_axioms(self.org_id, project_id, version_id)
        target_kind = (
            OntologyAxiomKind.DISJOINT.value
            if as_equivalent
            else OntologyAxiomKind.EQUIVALENT.value
        )
        for ax in existing:
            if ax.kind != target_kind or ax.level != OntologyAxiomLevel.ERROR.value:
                continue
            pair = {ax.subject_type_id, str((ax.config or {}).get("other_type_id") or "")}
            if pair == {subject_type_id, other_id}:
                raise ValidationAppError(
                    "types cannot be both equivalent and disjoint at error level"
                )

    async def _check_domain_range_axioms(
        self,
        rel: OntologyEngRelation,
        *,
        from_type_id: str,
        to_type_id: str,
    ) -> list[str]:
        axioms = await self.repo.list_axioms(
            self.org_id, rel.project_id, rel.version_id
        )
        warnings: list[str] = []
        for ax in axioms:
            if ax.kind != OntologyAxiomKind.DOMAIN_RANGE.value:
                continue
            if str((ax.config or {}).get("relation_id") or "") != rel.id:
                continue
            domain_id = ax.subject_type_id
            range_id = str((ax.config or {}).get("range_type_id") or "") or None
            msgs: list[str] = []
            if from_type_id != domain_id:
                msgs.append("domain mismatch: from_type_id differs from axiom subject")
            if range_id and to_type_id != range_id:
                msgs.append("range mismatch: to_type_id differs from axiom range")
            if not msgs:
                continue
            if ax.level == OntologyAxiomLevel.ERROR.value:
                raise ValidationAppError("; ".join(msgs))
            warnings.extend(msgs)
        return warnings

    async def list_goals(
        self,
        project_id: str,
        version_id: str,
        *,
        page: int = 1,
        size: int = 20,
        priority: str | None = None,
        verify_status: str | None = None,
    ) -> Page[OntologyEngGoalOut]:
        await self._require_version(project_id, version_id)
        if priority and priority not in _PRIORITIES:
            raise ValidationAppError("invalid priority")
        if verify_status and verify_status not in _VERIFY_STATUSES:
            raise ValidationAppError("invalid verify_status")
        rows, total = await self.repo.list_goals(
            self.org_id,
            project_id,
            version_id,
            page=page,
            size=size,
            priority=priority,
            verify_status=verify_status,
        )
        return Page(
            items=[self._goal_out(r) for r in rows],
            total=total,
            page=page,
            size=size,
        )

    async def create_goal(
        self, project_id: str, version_id: str, data: OntologyEngGoalCreate
    ) -> OntologyEngGoalOut:
        await self._require_version(project_id, version_id)
        question = data.question.strip()
        if not question:
            raise ValidationAppError("question is required")
        priority = (data.priority or OntologyGoalPriority.MEDIUM.value).strip()
        if priority not in _PRIORITIES:
            raise ValidationAppError("invalid priority")
        row = OntologyEngGoal(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            question=question,
            question_source=(data.question_source or "").strip() or None,
            business_scenario=(data.business_scenario or "").strip() or None,
            priority=priority,
            acceptance_criteria=(data.acceptance_criteria or "").strip() or None,
            verify_status=OntologyGoalVerifyStatus.PENDING.value,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        out = self._goal_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_goal.create",
            RESOURCE_GOAL,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def update_goal(
        self, goal_id: str, data: OntologyEngGoalUpdate
    ) -> OntologyEngGoalOut:
        row = await self.repo.get_goal(self.org_id, goal_id)
        if row is None:
            raise NotFoundError("Ontology eng goal not found")
        before = self._goal_out(row).model_dump(mode="json")
        if data.question is not None:
            question = data.question.strip()
            if not question:
                raise ValidationAppError("question is required")
            row.question = question
        if data.question_source is not None:
            row.question_source = data.question_source.strip() or None
        if data.business_scenario is not None:
            row.business_scenario = data.business_scenario.strip() or None
        if data.priority is not None:
            if data.priority not in _PRIORITIES:
                raise ValidationAppError("invalid priority")
            row.priority = data.priority
        if data.acceptance_criteria is not None:
            row.acceptance_criteria = data.acceptance_criteria.strip() or None
        await self.session.flush()
        out = self._goal_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_goal.update",
            RESOURCE_GOAL,
            row.id,
            before,
            out.model_dump(mode="json"),
        )
        return out

    async def get_goal_detail(self, goal_id: str) -> OntologyEngGoalDetailOut:
        row = await self.repo.get_goal(self.org_id, goal_id)
        if row is None:
            raise NotFoundError("Ontology eng goal not found")
        types = await self.repo.list_goal_types(self.org_id, goal_id)
        relations = await self.repo.list_goal_relations(self.org_id, goal_id)
        verifications = await self.repo.list_verifications(self.org_id, goal_id)
        base = self._goal_out(row)
        return OntologyEngGoalDetailOut(
            **base.model_dump(),
            types=[self._type_out(t) for t in types],
            relations=[self._relation_out(r) for r in relations],
            verifications=[self._verification_out(v) for v in verifications],
        )

    async def link_goal_types(
        self, goal_id: str, type_ids: list[str]
    ) -> OntologyEngGoalDetailOut:
        goal = await self.repo.get_goal(self.org_id, goal_id)
        if goal is None:
            raise NotFoundError("Ontology eng goal not found")
        unique_ids = list(dict.fromkeys(type_ids))
        for type_id in unique_ids:
            typ = await self.repo.get_type(self.org_id, type_id)
            if typ is None or typ.version_id != goal.version_id:
                raise ValidationAppError(
                    "type_id must belong to the same project version"
                )
        existing = await self.repo.list_goal_type_links(self.org_id, goal_id)
        existing_ids = {link.type_id for link in existing}
        for link in existing:
            if link.type_id not in unique_ids:
                await self.session.delete(link)
        for type_id in unique_ids:
            if type_id not in existing_ids:
                self.session.add(
                    OntologyEngGoalTypeLink(
                        org_id=self.org_id, goal_id=goal_id, type_id=type_id
                    )
                )
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_goal.link_types",
            RESOURCE_GOAL,
            goal_id,
            {"type_ids": sorted(existing_ids)},
            {"type_ids": unique_ids},
        )
        return await self.get_goal_detail(goal_id)

    async def link_goal_relations(
        self, goal_id: str, relation_ids: list[str]
    ) -> OntologyEngGoalDetailOut:
        goal = await self.repo.get_goal(self.org_id, goal_id)
        if goal is None:
            raise NotFoundError("Ontology eng goal not found")
        unique_ids = list(dict.fromkeys(relation_ids))
        for relation_id in unique_ids:
            rel = await self.repo.get_relation(self.org_id, relation_id)
            if rel is None or rel.version_id != goal.version_id:
                raise ValidationAppError(
                    "relation_id must belong to the same project version"
                )
        existing = await self.repo.list_goal_relation_links(self.org_id, goal_id)
        existing_ids = {link.relation_id for link in existing}
        for link in existing:
            if link.relation_id not in unique_ids:
                await self.session.delete(link)
        for relation_id in unique_ids:
            if relation_id not in existing_ids:
                self.session.add(
                    OntologyEngGoalRelationLink(
                        org_id=self.org_id,
                        goal_id=goal_id,
                        relation_id=relation_id,
                    )
                )
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_goal.link_relations",
            RESOURCE_GOAL,
            goal_id,
            {"relation_ids": sorted(existing_ids)},
            {"relation_ids": unique_ids},
        )
        return await self.get_goal_detail(goal_id)

    async def add_verification(
        self, goal_id: str, data: OntologyEngGoalVerificationCreate
    ) -> OntologyEngGoalDetailOut:
        goal = await self.repo.get_goal(self.org_id, goal_id)
        if goal is None:
            raise NotFoundError("Ontology eng goal not found")
        name = data.name.strip()
        if not name:
            raise ValidationAppError("name is required")
        result = data.result.strip()
        if result not in _VERIFY_RESULTS:
            raise ValidationAppError("result must be covered or uncovered")
        row = OntologyEngGoalVerification(
            org_id=self.org_id,
            goal_id=goal_id,
            name=name,
            result=result,
            note=(data.note or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        goal.verify_status = result
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_goal.verify",
            RESOURCE_GOAL,
            goal_id,
            None,
            self._verification_out(row).model_dump(mode="json"),
        )
        return await self.get_goal_detail(goal_id)

    async def _require_version(
        self, project_id: str, version_id: str
    ) -> OntologyProjectVersion:
        project = await self.repo.get_project(self.org_id, project_id)
        if project is None:
            raise NotFoundError("Ontology project not found")
        version = await self.repo.get_version(self.org_id, version_id)
        if version is None or version.project_id != project_id:
            raise NotFoundError("Ontology project version not found")
        return version

    async def list_enums(
        self, project_id: str | None = None, *, include_global: bool = True
    ) -> list[OntologyEngEnumOut]:
        if project_id:
            await self.get_project(project_id)
        rows = await self.repo.list_enums(
            self.org_id, project_id, include_global=include_global
        )
        return [self._enum_out(r) for r in rows]

    async def create_enum(
        self, project_id: str | None, data: OntologyEngEnumCreate
    ) -> OntologyEngEnumOut:
        scope_project_id = self._resolve_scope_project_id(data.scope, project_id)
        if scope_project_id:
            await self.get_project(scope_project_id)
        name = data.name.strip()
        if not name:
            raise ValidationAppError("name is required")
        if await self.repo.get_enum_by_name(self.org_id, scope_project_id, name):
            raise ConflictError("Enum name already exists in this scope")
        row = OntologyEngEnum(
            org_id=self.org_id,
            project_id=scope_project_id,
            name=name,
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        out = self._enum_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_enum.create",
            RESOURCE_ENUM,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def get_enum(self, enum_id: str) -> OntologyEngEnumDetailOut:
        row = await self.repo.get_enum(self.org_id, enum_id)
        if row is None:
            raise NotFoundError("Ontology eng enum not found")
        items = await self.repo.list_enum_items(self.org_id, enum_id)
        refs = await self.repo.list_datatypes_by_enum(self.org_id, enum_id)
        base = self._enum_out(row)
        return OntologyEngEnumDetailOut(
            **base.model_dump(),
            items=[self._enum_item_out(i) for i in items],
            referencing_datatypes=[self._datatype_out(d) for d in refs],
        )

    async def delete_enum(self, enum_id: str) -> None:
        row = await self.repo.get_enum(self.org_id, enum_id)
        if row is None:
            raise NotFoundError("Ontology eng enum not found")
        refs = await self.repo.list_datatypes_by_enum(self.org_id, enum_id)
        if refs:
            raise ConflictError("Enum is referenced by business datatypes")
        before = self._enum_out(row).model_dump(mode="json")
        await self.session.delete(row)
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_enum.delete",
            RESOURCE_ENUM,
            enum_id,
            before,
            None,
        )

    async def list_enum_items(
        self, enum_id: str, *, enabled_only: bool = False
    ) -> list[OntologyEngEnumItemOut]:
        row = await self.repo.get_enum(self.org_id, enum_id)
        if row is None:
            raise NotFoundError("Ontology eng enum not found")
        items = await self.repo.list_enum_items(
            self.org_id, enum_id, enabled_only=enabled_only
        )
        return [self._enum_item_out(i) for i in items]

    async def create_enum_item(
        self, enum_id: str, data: OntologyEngEnumItemCreate
    ) -> OntologyEngEnumItemOut:
        enum_row = await self.repo.get_enum(self.org_id, enum_id)
        if enum_row is None:
            raise NotFoundError("Ontology eng enum not found")
        key = data.key.strip()
        label = data.label.strip()
        if not key or not label:
            raise ValidationAppError("label and key are required")
        if await self.repo.get_enum_item_by_key(self.org_id, enum_id, key):
            raise ConflictError("Enum key already exists")
        row = OntologyEngEnumItem(
            org_id=self.org_id,
            enum_id=enum_id,
            label=label,
            key=key,
            sort_order=int(data.sort_order or 0),
            enabled=bool(data.enabled),
            description=(data.description or "").strip() or None,
            note=(data.note or "").strip() or None,
        )
        self.session.add(row)
        await self.session.flush()
        out = self._enum_item_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_enum_item.create",
            RESOURCE_ENUM,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def list_business_datatypes(
        self, project_id: str | None = None, *, include_global: bool = True
    ) -> list[OntologyEngBusinessDatatypeOut]:
        if project_id:
            await self.get_project(project_id)
        rows = await self.repo.list_business_datatypes(
            self.org_id, project_id, include_global=include_global
        )
        return [self._datatype_out(r) for r in rows]

    async def create_business_datatype(
        self, project_id: str | None, data: OntologyEngBusinessDatatypeCreate
    ) -> OntologyEngBusinessDatatypeOut:
        scope_project_id = self._resolve_scope_project_id(data.scope, project_id)
        if scope_project_id:
            await self.get_project(scope_project_id)
        name = data.name.strip()
        if not name:
            raise ValidationAppError("name is required")
        kind = data.kind.strip()
        if kind not in _DATATYPE_KINDS:
            raise ValidationAppError("unsupported datatype kind")
        config = normalize_datatype_config(kind, data.config)
        enum_id: str | None = None
        if kind == OntologyDatatypeKind.ENUM.value:
            enum_id = str(config["enum_id"])
            enum_row = await self.repo.get_enum(self.org_id, enum_id)
            if enum_row is None:
                raise NotFoundError("Ontology eng enum not found")
            if (
                enum_row.project_id is not None
                and scope_project_id is not None
                and enum_row.project_id != scope_project_id
            ):
                raise ValidationAppError("enum is not in the same project scope")
        if await self.repo.get_business_datatype_by_name(
            self.org_id, scope_project_id, name
        ):
            raise ConflictError("Business datatype name already exists in this scope")
        row = OntologyEngBusinessDatatype(
            org_id=self.org_id,
            project_id=scope_project_id,
            name=name,
            kind=kind,
            config=config,
            enum_id=enum_id,
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        out = self._datatype_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_business_datatype.create",
            RESOURCE_DATATYPE,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def list_type_attrs(self, type_id: str) -> list[OntologyEngTypeAttrOut]:
        typ = await self.repo.get_type(self.org_id, type_id)
        if typ is None:
            raise NotFoundError("Ontology eng type not found")
        rows = await self.repo.list_type_attrs(self.org_id, type_id)
        return [self._type_attr_out(r) for r in rows]

    async def create_type_attr(
        self, type_id: str, data: OntologyEngTypeAttrCreate
    ) -> OntologyEngTypeAttrOut:
        typ = await self.repo.get_type(self.org_id, type_id)
        if typ is None:
            raise NotFoundError("Ontology eng type not found")
        name = data.name.strip()
        code = data.code.strip()
        if not name or not code:
            raise ValidationAppError("name and code are required")
        if await self.repo.get_type_attr_by_code(self.org_id, type_id, code):
            raise ConflictError("Attribute code already exists on this type")
        ref_kind = data.ref_kind.strip()
        if ref_kind not in _REF_KINDS:
            raise ValidationAppError("ref_kind must be platform or business")
        platform_type: str | None = None
        business_datatype_id: str | None = None
        if ref_kind == OntologyAttrRefKind.PLATFORM.value:
            platform_type = (data.platform_type or "").strip()
            if platform_type not in _PLATFORM_TYPES:
                raise ValidationAppError("platform_type is required")
        else:
            business_datatype_id = (data.business_datatype_id or "").strip() or None
            if not business_datatype_id:
                raise ValidationAppError("business_datatype_id is required")
            dt = await self.repo.get_business_datatype(
                self.org_id, business_datatype_id
            )
            if dt is None:
                raise NotFoundError("Business datatype not found")
            if dt.project_id is not None and dt.project_id != typ.project_id:
                raise ValidationAppError(
                    "business datatype is not available for this project"
                )
        row = OntologyEngTypeAttr(
            org_id=self.org_id,
            type_id=type_id,
            name=name,
            code=code,
            description=(data.description or "").strip() or None,
            ref_kind=ref_kind,
            platform_type=platform_type,
            business_datatype_id=business_datatype_id,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        out = self._type_attr_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_type_attr.create",
            RESOURCE_TYPE_ATTR,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    async def validate_type_attr_value(self, attr_id: str, value: object) -> None:
        attr = await self.repo.get_type_attr(self.org_id, attr_id)
        if attr is None:
            raise NotFoundError("Ontology eng type attribute not found")
        if attr.ref_kind == OntologyAttrRefKind.PLATFORM.value:
            self._validate_platform_value(attr.platform_type or "", value)
            return
        if not attr.business_datatype_id:
            raise ValidationAppError("attribute has no business datatype")
        dt = await self.repo.get_business_datatype(
            self.org_id, attr.business_datatype_id
        )
        if dt is None:
            raise NotFoundError("Business datatype not found")
        enabled_keys: set[str] | None = None
        if dt.kind == OntologyDatatypeKind.ENUM.value and dt.enum_id:
            items = await self.repo.list_enum_items(
                self.org_id, dt.enum_id, enabled_only=True
            )
            enabled_keys = {i.key for i in items}
        validate_value_against_config(
            dt.kind, dict(dt.config or {}), value, enabled_enum_keys=enabled_keys
        )

    def _validate_platform_value(self, platform_type: str, value: object) -> None:
        if platform_type == OntologyPlatformType.STRING.value:
            if value is None:
                raise ValidationAppError("value is required")
            return
        if platform_type == OntologyPlatformType.INTEGER.value:
            try:
                int(value)  # type: ignore[arg-type]
            except (TypeError, ValueError) as exc:
                raise ValidationAppError("value must be an integer") from exc
            return
        if platform_type == OntologyPlatformType.DECIMAL.value:
            try:
                float(value)  # type: ignore[arg-type]
            except (TypeError, ValueError) as exc:
                raise ValidationAppError("value must be a number") from exc
            return
        if platform_type == OntologyPlatformType.BOOLEAN.value:
            if not isinstance(value, bool) and str(value).lower() not in {
                "true",
                "false",
                "1",
                "0",
            }:
                raise ValidationAppError("value must be a boolean")
            return
        if platform_type == OntologyPlatformType.DATE.value:
            validate_value_against_config(
                OntologyDatatypeKind.DATE.value,
                {"display_format": "%Y-%m-%d"},
                value,
            )
            return
        raise ValidationAppError("unsupported platform type")

    def _data_rule_condition_out(
        self, row: OntologyEngDataRuleCondition
    ) -> OntologyEngDataRuleConditionOut:
        return OntologyEngDataRuleConditionOut(
            id=row.id,
            rule_id=row.rule_id,
            kind=row.kind,
            field_code=row.field_code,
            config=dict(row.config or {}),
            sort_order=int(row.sort_order or 0),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def _data_rule_out(self, row: OntologyEngDataRule) -> OntologyEngDataRuleOut:
        conditions = await self.repo.list_data_rule_conditions(self.org_id, row.id)
        return OntologyEngDataRuleOut(
            id=row.id,
            project_id=row.project_id,
            version_id=row.version_id,
            type_id=row.type_id,
            name=row.name,
            combinator=row.combinator,
            level=row.level,
            fail_message=row.fail_message,
            enabled=bool(row.enabled),
            description=row.description,
            conditions=[self._data_rule_condition_out(c) for c in conditions],
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def list_data_rules(
        self, project_id: str, version_id: str, *, type_id: str | None = None
    ) -> list[OntologyEngDataRuleOut]:
        await self._require_version(project_id, version_id)
        rows = await self.repo.list_data_rules(
            self.org_id, project_id, version_id, type_id=type_id
        )
        return [await self._data_rule_out(r) for r in rows]

    async def create_data_rule(
        self, project_id: str, version_id: str, data: OntologyEngDataRuleCreate
    ) -> OntologyEngDataRuleOut:
        await self._require_version(project_id, version_id)
        name = data.name.strip()
        if not name:
            raise ValidationAppError("name is required")
        fail_message = data.fail_message.strip()
        if not fail_message:
            raise ValidationAppError("fail_message is required")
        combinator = (data.combinator or "or").strip().lower()
        if combinator not in _DATA_RULE_COMBINATORS:
            raise ValidationAppError("combinator must be or or and")
        level = (data.level or OntologyAxiomLevel.ERROR.value).strip()
        if level not in _AXIOM_LEVELS:
            raise ValidationAppError("level must be hint, warning, or error")
        typ = await self.repo.get_type(self.org_id, data.type_id.strip())
        if (
            typ is None
            or typ.project_id != project_id
            or typ.version_id != version_id
        ):
            raise ValidationAppError("type_id must be a type in this version")
        if not data.conditions:
            raise ValidationAppError("at least one condition is required")
        for cond in data.conditions:
            self._validate_data_rule_condition(cond.kind, cond.field_code, cond.config)

        row = OntologyEngDataRule(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            type_id=typ.id,
            name=name,
            combinator=combinator,
            level=level,
            fail_message=fail_message,
            enabled=bool(data.enabled),
            description=(data.description or "").strip() or None,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        for idx, cond in enumerate(data.conditions):
            self.session.add(
                OntologyEngDataRuleCondition(
                    org_id=self.org_id,
                    rule_id=row.id,
                    kind=cond.kind.strip(),
                    field_code=cond.field_code.strip(),
                    config=dict(cond.config or {}),
                    sort_order=int(cond.sort_order if cond.sort_order else idx),
                )
            )
        await self.session.flush()
        out = await self._data_rule_out(row)
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_data_rule.create",
            RESOURCE_DATA_RULE,
            row.id,
            None,
            out.model_dump(mode="json"),
        )
        return out

    def _validate_data_rule_condition(
        self, kind: str, field_code: str, config: dict | None
    ) -> None:
        kind_norm = kind.strip()
        if kind_norm not in _DATA_RULE_KINDS:
            raise ValidationAppError(f"unsupported condition kind: {kind}")
        if not field_code.strip():
            raise ValidationAppError("field_code is required")
        cfg = dict(config or {})
        if kind_norm == OntologyDataRuleConditionKind.RANGE.value:
            op = str(cfg.get("op") or "").strip().lower()
            if op not in _RANGE_OPS:
                raise ValidationAppError("range condition requires a valid op")
            if "value" not in cfg:
                raise ValidationAppError("range condition requires value")
            value_type = str(cfg.get("value_type") or "decimal").strip().lower()
            if value_type not in {"integer", "decimal"}:
                raise ValidationAppError("range value_type must be integer or decimal")
        if kind_norm == OntologyDataRuleConditionKind.FORMAT.value:
            pattern = str(cfg.get("pattern") or "").strip()
            if not pattern:
                raise ValidationAppError("format condition requires pattern")
        if kind_norm == OntologyDataRuleConditionKind.ENUM.value:
            if not cfg.get("enum_id") and not cfg.get("values") and not cfg.get("keys"):
                raise ValidationAppError(
                    "enum condition requires enum_id or values/keys"
                )

    async def evaluate_data_rules(
        self,
        type_id: str,
        attrs: dict,
        *,
        raise_on_error: bool = False,
    ) -> OntologyEngDataRuleEvaluateOut:
        typ = await self.repo.get_type(self.org_id, type_id)
        if typ is None:
            raise NotFoundError("Ontology eng type not found")
        version = await self.repo.get_version(self.org_id, typ.version_id)
        # Only current draft/version or enabled current versions: apply if version
        # is current, or always for explicit type evaluation in tests/API.
        if version is None:
            raise NotFoundError("Ontology project version not found")
        rules = await self.repo.list_data_rules_for_type(
            self.org_id, type_id, enabled_only=True
        )
        errors: list[str] = []
        warnings: list[str] = []
        hints: list[str] = []
        hits: list[OntologyEngDataRuleHitOut] = []
        for rule in rules:
            conditions = await self.repo.list_data_rule_conditions(self.org_id, rule.id)
            violations: list[bool] = []
            for cond in conditions:
                enabled_keys: set[str] | None = None
                if cond.kind == OntologyDataRuleConditionKind.ENUM.value:
                    enum_id = str((cond.config or {}).get("enum_id") or "").strip()
                    if enum_id:
                        items = await self.repo.list_enum_items(
                            self.org_id, enum_id, enabled_only=True
                        )
                        enabled_keys = {i.key for i in items}
                violations.append(
                    condition_violated(
                        cond.kind,
                        cond.field_code,
                        dict(cond.config or {}),
                        dict(attrs or {}),
                        enabled_enum_keys=enabled_keys,
                    )
                )
            if not rule_failed(rule.combinator, violations):
                continue
            msg = rule.fail_message
            if rule.level == OntologyAxiomLevel.ERROR.value:
                errors.append(msg)
                severity = "severe"
            elif rule.level == OntologyAxiomLevel.WARNING.value:
                warnings.append(msg)
                severity = "general"
            else:
                hints.append(msg)
                severity = "general"
            hits.append(
                OntologyEngDataRuleHitOut(
                    rule_id=rule.id, message=msg, severity=severity
                )
            )
        if raise_on_error and errors:
            raise ValidationAppError("; ".join(errors), detail={"errors": errors})
        return OntologyEngDataRuleEvaluateOut(
            ok=not errors,
            errors=errors,
            warnings=warnings,
            hints=hints,
            hits=hits,
        )

    async def evaluate_data_rules_for_object_type_name(
        self, object_type_name: str, attrs: dict, *, raise_on_error: bool = False
    ) -> OntologyEngDataRuleEvaluateOut:
        """Used by structured record write: match eng types by name on current versions."""
        types = await self.repo.find_types_by_name_current(
            self.org_id, object_type_name.strip()
        )
        merged = OntologyEngDataRuleEvaluateOut(ok=True)
        for typ in types:
            result = await self.evaluate_data_rules(
                typ.id, attrs, raise_on_error=raise_on_error
            )
            merged.errors.extend(result.errors)
            merged.warnings.extend(result.warnings)
            merged.hints.extend(result.hints)
            if not result.ok:
                merged.ok = False
        if raise_on_error and merged.errors:
            raise ValidationAppError(
                "; ".join(merged.errors), detail={"errors": merged.errors}
            )
        return merged

    def _ai_task_out(self, row: OntologyEngAiTask) -> OntologyEngAiTaskOut:
        return OntologyEngAiTaskOut(
            id=row.id,
            project_id=row.project_id,
            version_id=row.version_id,
            name=row.name,
            description=row.description,
            status=row.status,
            fail_reason=row.fail_reason,
            candidate_count=row.candidate_count,
            source_kind=row.source_kind,
            document_id=row.document_id,
            file_name=row.file_name,
            file_size=row.file_size,
            content_type=row.content_type,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    @staticmethod
    def _validate_ai_file_name(file_name: str) -> str:
        name = (file_name or "").strip()
        if not name or "." not in name:
            raise ValidationAppError("Invalid file name")
        suffix = "." + name.rsplit(".", 1)[-1].lower()
        if suffix not in AI_TASK_ALLOWED_SUFFIXES:
            raise ValidationAppError(
                "Unsupported file suffix",
                detail={"allowed": sorted(AI_TASK_ALLOWED_SUFFIXES)},
            )
        return name

    async def list_ai_tasks(
        self, project_id: str, version_id: str
    ) -> list[OntologyEngAiTaskOut]:
        await self._require_version(project_id, version_id)
        rows = await self.repo.list_ai_tasks(self.org_id, project_id, version_id)
        return [self._ai_task_out(r) for r in rows]

    async def create_ai_task(
        self, project_id: str, version_id: str, data: OntologyEngAiTaskCreate
    ) -> OntologyEngAiTaskOut:
        await self._require_version(project_id, version_id)
        row = OntologyEngAiTask(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            name=data.name.strip(),
            description=(data.description or "").strip() or None,
            status=OntologyAiTaskStatus.PENDING.value,
            candidate_count=0,
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_ai_task.create",
            RESOURCE_AI_TASK,
            row.id,
            None,
            self._ai_task_out(row).model_dump(mode="json"),
        )
        return self._ai_task_out(row)

    async def attach_ai_task_upload(
        self,
        task_id: str,
        *,
        file_name: str,
        content: bytes,
        content_type: str | None = None,
    ) -> OntologyEngAiTaskOut:
        row = await self.repo.get_ai_task(self.org_id, task_id)
        if row is None:
            raise NotFoundError("AI modeling task not found")
        safe_name = self._validate_ai_file_name(file_name)
        if len(content) > AI_TASK_MAX_BYTES:
            raise ValidationAppError(
                "File exceeds 5MB limit",
                detail={"max_bytes": AI_TASK_MAX_BYTES, "size": len(content)},
            )
        if len(content) == 0:
            raise ValidationAppError("Empty file")
        key = f"ontology-eng/{self.org_id}/{row.project_id}/{row.id}/{safe_name}"
        if self.storage is not None:
            await self.storage.put_bytes(
                key, content, content_type or "application/octet-stream"
            )
        row.source_kind = OntologyAiTaskSourceKind.UPLOAD.value
        row.document_id = None
        row.file_name = safe_name
        row.file_size = len(content)
        row.content_type = content_type or "application/octet-stream"
        row.storage_key = key
        row.status = OntologyAiTaskStatus.PENDING.value
        row.fail_reason = None
        row.candidate_count = 0
        await self.session.flush()
        return self._ai_task_out(row)

    async def attach_ai_task_document(
        self, task_id: str, document_id: str
    ) -> OntologyEngAiTaskOut:
        row = await self.repo.get_ai_task(self.org_id, task_id)
        if row is None:
            raise NotFoundError("AI modeling task not found")
        doc = await self.session.scalar(
            select(Document).where(
                Document.org_id == self.org_id, Document.id == document_id
            )
        )
        if doc is None:
            raise NotFoundError("Document not found")
        file_name = self._validate_ai_file_name(doc.filename)
        row.source_kind = OntologyAiTaskSourceKind.DOCUMENT.value
        row.document_id = document_id
        row.file_name = file_name
        row.file_size = int(doc.size_bytes)
        row.content_type = doc.mime_type
        row.storage_key = doc.minio_key
        row.status = OntologyAiTaskStatus.PENDING.value
        row.fail_reason = None
        row.candidate_count = 0
        await self.session.flush()
        return self._ai_task_out(row)

    async def start_ai_task_parse(self, task_id: str) -> OntologyEngAiTaskOut:
        row = await self.repo.get_ai_task(self.org_id, task_id)
        if row is None:
            raise NotFoundError("AI modeling task not found")
        has_file = bool(row.storage_key) or bool(row.document_id)
        if not has_file:
            raise ValidationAppError("Select or upload a file before parsing")
        await self._clear_ai_pipeline(row.id)
        content = await self._load_ai_task_bytes(row)
        if content is None:
            return await self._finish_ai_parse(row, [], "Source file is not available")
        try:
            evidence = structure_document(row.file_name or "document", content)
        except ValueError as exc:
            reason = f"Document structuring failed: {exc}"
            return await self._finish_ai_parse(row, [], reason[:1024])
        await self._save_ai_evidence(row, evidence)
        model = self._resolve_parse_model()
        if model is None:
            return await self._finish_ai_parse(row, [], "Parse model is not configured")
        known_refs = {item.ref for item in evidence}
        prior: list[CandidateDraft] = []
        for spec in ROUNDS:
            outcome = await self._run_ai_round(row, model, spec, evidence, prior, known_refs)
            if outcome is not None:
                return outcome
        return await self._finish_ai_parse(row, prior, None)

    def _resolve_parse_model(self) -> AiRoundModel | None:
        if self.parse_model is not None:
            return self.parse_model
        if self.llm is not None:
            return GatewayAiRoundModel(self.llm)
        return None

    async def _load_ai_task_bytes(self, row: OntologyEngAiTask) -> bytes | None:
        if not row.storage_key or self.storage is None:
            return None
        try:
            return await self.storage.get_bytes(row.storage_key)
        except FileNotFoundError:
            return None

    async def _clear_ai_pipeline(self, task_id: str) -> None:
        for model in (OntologyEngAiCandidate, OntologyEngAiRound, OntologyEngAiEvidence):
            await self.session.execute(
                delete(model).where(model.org_id == self.org_id, model.task_id == task_id)
            )
        await self.session.flush()

    async def _save_ai_evidence(
        self, row: OntologyEngAiTask, evidence: list[EvidenceItem]
    ) -> None:
        for index, item in enumerate(evidence, start=1):
            self.session.add(
                OntologyEngAiEvidence(
                    org_id=self.org_id,
                    task_id=row.id,
                    seq=index,
                    ref=item.ref,
                    kind=item.kind,
                    file_name=item.file_name,
                    page=item.page,
                    chapter=item.chapter,
                    paragraph_index=item.paragraph_index,
                    text=item.text,
                )
            )
        await self.session.flush()

    async def _run_ai_round(
        self,
        row: OntologyEngAiTask,
        model: AiRoundModel,
        spec: RoundSpec,
        evidence: list[EvidenceItem],
        prior: list[CandidateDraft],
        known_refs: set[str],
    ) -> OntologyEngAiTaskOut | None:
        started = time.perf_counter()
        try:
            raw = await asyncio.wait_for(
                model.complete(
                    round_no=spec.no,
                    system=system_prompt(spec),
                    user=user_prompt(spec, evidence, prior),
                ),
                timeout=self.ai_round_timeout_seconds,
            )
        except Exception as exc:
            timed_out = is_timeout(exc)
            status = (
                OntologyAiRoundStatus.TIMEOUT.value
                if timed_out
                else OntologyAiRoundStatus.FAILED.value
            )
            reason = f"Round {spec.no} timed out" if timed_out else f"Round {spec.no} failed: {exc}"
            await self._save_ai_round(
                row,
                spec,
                model.model_name,
                elapsed_ms(started),
                status=status,
                summary="Round timed out" if timed_out else "Round failed",
                thinking="",
                error=reason[:1024],
            )
            return await self._finish_ai_parse(row, prior, reason[:1024])
        parsed = parse_round_output(raw, spec.kinds, known_refs)
        duration = elapsed_ms(started)
        if parsed.error:
            await self._save_ai_round(
                row,
                spec,
                model.model_name,
                duration,
                status=OntologyAiRoundStatus.FAILED.value,
                summary=parsed.summary or "Round failed",
                thinking=parsed.thinking,
                error=parsed.error[:1024],
            )
            reason = f"Round {spec.no} failed: {parsed.error}"
            return await self._finish_ai_parse(row, prior, reason[:1024])
        await self._save_ai_round(
            row,
            spec,
            model.model_name,
            duration,
            status=OntologyAiRoundStatus.SUCCEEDED.value,
            summary=parsed.summary,
            thinking=parsed.thinking,
            error=None,
        )
        await self._save_ai_candidates(row, spec.no, parsed.candidates)
        prior.extend(parsed.candidates)
        return None

    async def _save_ai_round(
        self,
        row: OntologyEngAiTask,
        spec: RoundSpec,
        model_name: str,
        duration_ms: int,
        *,
        status: str,
        summary: str,
        thinking: str,
        error: str | None,
    ) -> None:
        self.session.add(
            OntologyEngAiRound(
                org_id=self.org_id,
                task_id=row.id,
                round_no=spec.no,
                round_key=spec.key,
                model_name=(model_name or "unknown")[:128],
                duration_ms=duration_ms,
                summary=(summary or "")[:1024],
                thinking=(thinking or "")[:16000],
                status=status,
                error=error,
            )
        )
        await self.session.flush()

    async def _save_ai_candidates(
        self, row: OntologyEngAiTask, round_no: int, drafts: list[CandidateDraft]
    ) -> None:
        for draft in drafts:
            self.session.add(
                OntologyEngAiCandidate(
                    org_id=self.org_id,
                    task_id=row.id,
                    round_no=round_no,
                    kind=draft.kind,
                    name=draft.name,
                    payload=draft.payload,
                    evidence_refs=list(draft.evidence_refs),
                    adopt_status="pending",
                )
            )
        await self.session.flush()

    async def _finish_ai_parse(
        self,
        row: OntologyEngAiTask,
        prior: list[CandidateDraft],
        fail_reason: str | None,
    ) -> OntologyEngAiTaskOut:
        if fail_reason:
            row.status = OntologyAiTaskStatus.FAILED.value
            row.fail_reason = fail_reason[:1024]
        else:
            row.status = OntologyAiTaskStatus.SUCCEEDED.value
            row.fail_reason = None
        row.candidate_count = len(prior)
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_ai_task.parse",
            RESOURCE_AI_TASK,
            row.id,
            None,
            self._ai_task_out(row).model_dump(mode="json"),
        )
        return self._ai_task_out(row)

    async def get_ai_pipeline(self, task_id: str) -> OntologyEngAiPipelineOut:
        row = await self.repo.get_ai_task(self.org_id, task_id)
        if row is None:
            raise NotFoundError("AI modeling task not found")
        evidence = list(
            (
                await self.session.scalars(
                    select(OntologyEngAiEvidence)
                    .where(
                        OntologyEngAiEvidence.org_id == self.org_id,
                        OntologyEngAiEvidence.task_id == task_id,
                    )
                    .order_by(OntologyEngAiEvidence.seq.asc())
                )
            ).all()
        )
        rounds = list(
            (
                await self.session.scalars(
                    select(OntologyEngAiRound)
                    .where(
                        OntologyEngAiRound.org_id == self.org_id,
                        OntologyEngAiRound.task_id == task_id,
                    )
                    .order_by(OntologyEngAiRound.round_no.asc())
                )
            ).all()
        )
        candidates = list(
            (
                await self.session.scalars(
                    select(OntologyEngAiCandidate)
                    .where(
                        OntologyEngAiCandidate.org_id == self.org_id,
                        OntologyEngAiCandidate.task_id == task_id,
                    )
                    .order_by(
                        OntologyEngAiCandidate.round_no.asc(),
                        OntologyEngAiCandidate.created_at.asc(),
                    )
                )
            ).all()
        )
        counts: dict[int, int] = {}
        for candidate in candidates:
            counts[candidate.round_no] = counts.get(candidate.round_no, 0) + 1
        return OntologyEngAiPipelineOut(
            task=self._ai_task_out(row),
            evidence=[
                OntologyEngAiEvidenceOut(
                    ref=item.ref,
                    kind=item.kind,
                    file_name=item.file_name,
                    page=item.page,
                    chapter=item.chapter,
                    paragraph_index=item.paragraph_index,
                    text=item.text,
                )
                for item in evidence
            ],
            rounds=[
                OntologyEngAiRoundOut(
                    round_no=item.round_no,
                    round_key=item.round_key,
                    model_name=item.model_name,
                    duration_ms=item.duration_ms,
                    summary=item.summary,
                    thinking=item.thinking,
                    status=item.status,
                    error=item.error,
                    candidate_count=counts.get(item.round_no, 0),
                )
                for item in rounds
            ],
            candidates=[self._ai_candidate_out(item) for item in candidates],
        )

    def _ai_candidate_out(self, item: OntologyEngAiCandidate) -> OntologyEngAiCandidateOut:
        return OntologyEngAiCandidateOut(
            id=item.id,
            round_no=item.round_no,
            kind=item.kind,
            name=item.name,
            payload=dict(item.payload or {}),
            evidence_refs=[str(ref) for ref in (item.evidence_refs or [])],
            adopt_status=item.adopt_status,
            adopted_id=item.adopted_id,
        )

    async def list_ai_candidate_sources(
        self, task_id: str, candidate_id: str
    ) -> list[OntologyEngAiEvidenceOut]:
        task = await self.repo.get_ai_task(self.org_id, task_id)
        if task is None:
            raise NotFoundError("AI modeling task not found")
        candidate = await self.session.get(OntologyEngAiCandidate, candidate_id)
        if (
            candidate is None
            or candidate.org_id != self.org_id
            or candidate.task_id != task.id
        ):
            raise NotFoundError("AI candidate not found")
        wanted = {str(ref) for ref in (candidate.evidence_refs or [])}
        if not wanted:
            return []
        evidence = list(
            (
                await self.session.scalars(
                    select(OntologyEngAiEvidence)
                    .where(
                        OntologyEngAiEvidence.org_id == self.org_id,
                        OntologyEngAiEvidence.task_id == task.id,
                        OntologyEngAiEvidence.ref.in_(wanted),
                    )
                    .order_by(OntologyEngAiEvidence.seq.asc())
                )
            ).all()
        )
        return [
            OntologyEngAiEvidenceOut(
                ref=item.ref,
                kind=item.kind,
                file_name=item.file_name,
                page=item.page,
                chapter=item.chapter,
                paragraph_index=item.paragraph_index,
                text=item.text,
            )
            for item in evidence
        ]

    async def adopt_ai_candidates(
        self, task_id: str, candidate_ids: list[str]
    ) -> list[OntologyEngAiCandidateOut]:
        ids = list(dict.fromkeys(item.strip() for item in candidate_ids if item and item.strip()))
        if not ids:
            raise ValidationAppError("candidate_ids is required")
        task = await self.repo.get_ai_task(self.org_id, task_id)
        if task is None:
            raise NotFoundError("AI modeling task not found")
        version = await self._require_version(task.project_id, task.version_id)
        if not version.is_current:
            raise ValidationAppError(
                "Candidates can only be adopted into the current draft version"
            )
        rows = list(
            (
                await self.session.scalars(
                    select(OntologyEngAiCandidate).where(
                        OntologyEngAiCandidate.org_id == self.org_id,
                        OntologyEngAiCandidate.task_id == task.id,
                        OntologyEngAiCandidate.id.in_(ids),
                    )
                )
            ).all()
        )
        if len(rows) != len(ids):
            raise NotFoundError("AI candidate not found")
        for row in sorted(rows, key=sort_key):
            if row.adopt_status == "adopted":
                continue
            row.adopted_id = await apply_candidate(self, task, row)
            row.adopt_status = "adopted"
        await self.session.flush()
        await self.audit.record(
            self.audit_ctx,
            "ontology_eng_ai_candidate.adopt",
            RESOURCE_AI_TASK,
            task.id,
            None,
            {"candidate_ids": [row.id for row in rows]},
        )
        return [self._ai_candidate_out(row) for row in rows]

    async def run_quality_check(
        self, project_id: str, version_id: str
    ) -> OntologyEngQualityReportOut:
        await self._require_version(project_id, version_id)
        started = utcnow()
        row = OntologyEngQualityRun(
            org_id=self.org_id,
            project_id=project_id,
            version_id=version_id,
            started_at=started,
            pass_rate=0.0,
            issue_count=0,
            severe_count=0,
            general_count=0,
            goal_coverage_rate=0.0,
            issues=[],
            created_by=self.ctx.user.id,
        )
        self.session.add(row)
        await self.session.flush()
        report = await build_quality_report(self, project_id, version_id)
        row.pass_rate = report.pass_rate
        row.issue_count = report.issue_count
        row.severe_count = report.severe_count
        row.general_count = report.general_count
        row.goal_coverage_rate = report.goal_coverage_rate
        row.issues = [item.model_dump() for item in report.issues]
        await self.session.flush()
        return report.model_copy(update={"run_id": row.id, "started_at": row.started_at})

    async def export_quality_run(
        self, project_id: str, version_id: str, run_id: str
    ) -> OntologyEngQualityExportOut:
        await self._require_version(project_id, version_id)
        row = await self.session.get(OntologyEngQualityRun, run_id)
        if (
            row is None
            or row.org_id != self.org_id
            or row.project_id != project_id
            or row.version_id != version_id
        ):
            raise NotFoundError("Quality run not found")
        return OntologyEngQualityExportOut(
            run_id=row.id,
            started_at=row.started_at,
            issues=[OntologyEngQualityIssueOut.model_validate(item) for item in row.issues or []],
        )
