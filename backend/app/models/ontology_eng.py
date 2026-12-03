"""Ontology engineering projects (QONT*): TBox drafts scoped by project + version.

Independent from Ontology Studio ``semantic_model_versions`` (one active published per org).
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, JsonType, TenantMixin, TimestampMixin


class OntologyGoalPriority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class OntologyGoalVerifyStatus(StrEnum):
    COVERED = "covered"
    PENDING = "pending"
    UNCOVERED = "uncovered"


class OntologyProject(IdMixin, TenantMixin, TimestampMixin, Base):
    """Named ontology project within an organization (multi-project OK)."""

    __tablename__ = "ontology_projects"
    __table_args__ = (
        UniqueConstraint("org_id", "name", name="uq_ontology_projects_org_name"),
        UniqueConstraint("org_id", "namespace", name="uq_ontology_projects_org_ns"),
        Index("ix_ontology_projects_org", "org_id"),
    )

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    namespace: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyProjectVersion(IdMixin, TenantMixin, TimestampMixin, Base):
    """Version chain under a project; at most one current version per project."""

    __tablename__ = "ontology_project_versions"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "project_id",
            "version_label",
            name="uq_ontology_project_versions_label",
        ),
        Index("ix_ontology_project_versions_project", "org_id", "project_id"),
        Index(
            "ix_ontology_project_versions_current",
            "org_id",
            "project_id",
            "is_current",
        ),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_label: Mapped[str] = mapped_column(String(64), nullable=False)
    base_version_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="SET NULL"),
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str | None] = mapped_column(String(512))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyAxiomKind(StrEnum):
    SUBTYPE = "subtype"
    EQUIVALENT = "equivalent"
    DISJOINT = "disjoint"
    DOMAIN_RANGE = "domain_range"
    ATTR_RANGE = "attr_range"


class OntologyAxiomLevel(StrEnum):
    HINT = "hint"
    WARNING = "warning"
    ERROR = "error"


class OntologyDataRuleConditionKind(StrEnum):
    REQUIRED = "required"
    ENUM = "enum"
    RANGE = "range"
    FORMAT = "format"


class OntologyDataRuleCombinator(StrEnum):
    OR = "or"
    AND = "and"


class OntologyAiTaskStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class OntologyAiTaskSourceKind(StrEnum):
    UPLOAD = "upload"
    DOCUMENT = "document"


class OntologyAiRoundStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMEOUT = "timeout"


class OntologyAiCandidateKind(StrEnum):
    GOAL = "goal"
    TERM = "term"
    ENUM = "enum"
    TYPE = "type"
    ATTRIBUTE = "attribute"
    RELATION = "relation"
    AXIOM = "axiom"
    DATA_RULE = "data_rule"


class OntologyDatatypeKind(StrEnum):
    TEXT = "text"
    INTEGER = "integer"
    DECIMAL = "decimal"
    BOOLEAN = "boolean"
    DATE = "date"
    ENUM = "enum"


class OntologyAttrRefKind(StrEnum):
    PLATFORM = "platform"
    BUSINESS = "business"


class OntologyPlatformType(StrEnum):
    STRING = "string"
    INTEGER = "integer"
    DECIMAL = "decimal"
    BOOLEAN = "boolean"
    DATE = "date"


class OntologyEngType(IdMixin, TenantMixin, TimestampMixin, Base):
    """Object type skeleton scoped by project version (QONT1.3 isolation; QONT4 expands)."""

    __tablename__ = "ontology_eng_types"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "version_id",
            "name",
            name="uq_ontology_eng_types_version_name",
        ),
        Index("ix_ontology_eng_types_version", "org_id", "project_id", "version_id"),
        Index("ix_ontology_eng_types_term", "org_id", "term_id"),
        Index("ix_ontology_eng_types_parent", "org_id", "version_id", "parent_id"),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    term_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("terminology_entities.id", ondelete="SET NULL"),
    )
    parent_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="SET NULL"),
    )
    color: Mapped[str | None] = mapped_column(String(32))
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngEnum(IdMixin, TenantMixin, TimestampMixin, Base):
    """First-class enum asset (project-scoped or org-global)."""

    __tablename__ = "ontology_eng_enums"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "project_id",
            "name",
            name="uq_ontology_eng_enums_scope_name",
        ),
        Index("ix_ontology_eng_enums_org", "org_id", "project_id"),
    )

    project_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngEnumItem(IdMixin, TenantMixin, TimestampMixin, Base):
    """Enum member: label/key unique within one enum."""

    __tablename__ = "ontology_eng_enum_items"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "enum_id",
            "key",
            name="uq_ontology_eng_enum_items_key",
        ),
        Index("ix_ontology_eng_enum_items_enum", "org_id", "enum_id"),
    )

    enum_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_enums.id", ondelete="CASCADE"),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    key: Mapped[str] = mapped_column(String(64), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(512))
    note: Mapped[str | None] = mapped_column(String(512))


class OntologyEngBusinessDatatype(IdMixin, TenantMixin, TimestampMixin, Base):
    """Reusable business datatype templates (text/int/decimal/bool/date/enum)."""

    __tablename__ = "ontology_eng_business_datatypes"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "project_id",
            "name",
            name="uq_ontology_eng_business_datatypes_name",
        ),
        Index("ix_ontology_eng_business_datatypes_org", "org_id", "project_id"),
        Index(
            "ix_ontology_eng_business_datatypes_enum",
            "org_id",
            "enum_id",
        ),
    )

    project_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    enum_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_enums.id", ondelete="RESTRICT"),
    )
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngTypeAttr(IdMixin, TenantMixin, TimestampMixin, Base):
    """Object type attribute: platform base type or business datatype (QONT3.4)."""

    __tablename__ = "ontology_eng_type_attrs"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "type_id",
            "code",
            name="uq_ontology_eng_type_attrs_code",
        ),
        Index("ix_ontology_eng_type_attrs_type", "org_id", "type_id"),
    )

    type_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    ref_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    platform_type: Mapped[str | None] = mapped_column(String(16))
    business_datatype_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_business_datatypes.id", ondelete="RESTRICT"),
    )
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngRelation(IdMixin, TenantMixin, TimestampMixin, Base):
    """TBox relation definition: endpoints, optional reverse name (QONT5)."""

    __tablename__ = "ontology_eng_relations"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "version_id",
            "name",
            name="uq_ontology_eng_relations_version_name",
        ),
        Index(
            "ix_ontology_eng_relations_version",
            "org_id",
            "project_id",
            "version_id",
        ),
        Index(
            "ix_ontology_eng_relations_reverse",
            "org_id",
            "version_id",
            "reverse_name",
        ),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    from_type_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="SET NULL"),
    )
    to_type_id: Mapped[str | None] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="SET NULL"),
    )
    reversible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reverse_name: Mapped[str | None] = mapped_column(String(128))
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngDataRule(IdMixin, TenantMixin, TimestampMixin, Base):
    """Instance data rule bound to an eng object type (QONT7; separate from action ontology_rules)."""

    __tablename__ = "ontology_eng_data_rules"
    __table_args__ = (
        Index(
            "ix_ontology_eng_data_rules_version",
            "org_id",
            "project_id",
            "version_id",
        ),
        Index("ix_ontology_eng_data_rules_type", "org_id", "type_id"),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    type_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    combinator: Mapped[str] = mapped_column(
        String(8), default=OntologyDataRuleCombinator.OR.value, nullable=False
    )
    level: Mapped[str] = mapped_column(
        String(16), default=OntologyAxiomLevel.ERROR.value, nullable=False
    )
    fail_message: Mapped[str] = mapped_column(String(512), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngDataRuleCondition(IdMixin, TenantMixin, TimestampMixin, Base):
    """Single violation predicate inside a data rule."""

    __tablename__ = "ontology_eng_data_rule_conditions"
    __table_args__ = (
        Index(
            "ix_ontology_eng_data_rule_conditions_rule",
            "org_id",
            "rule_id",
        ),
    )

    rule_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_data_rules.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    field_code: Mapped[str] = mapped_column(String(64), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class OntologyEngAxiom(IdMixin, TenantMixin, TimestampMixin, Base):
    """Model axiom under a project version (QONT6)."""

    __tablename__ = "ontology_eng_axioms"
    __table_args__ = (
        Index("ix_ontology_eng_axioms_version", "org_id", "project_id", "version_id"),
        Index("ix_ontology_eng_axioms_subject", "org_id", "subject_type_id"),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    subject_type_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="CASCADE"),
        nullable=False,
    )
    config: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngRelationEdge(IdMixin, TenantMixin, TimestampMixin, Base):
    """ABox instance edge under an eng relation definition (domain/range checked)."""

    __tablename__ = "ontology_eng_relation_edges"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "relation_id",
            "from_ref",
            "to_ref",
            name="uq_ontology_eng_relation_edges",
        ),
        Index("ix_ontology_eng_relation_edges_rel", "org_id", "relation_id"),
    )

    relation_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_relations.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_type_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_type_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    to_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngGoal(IdMixin, TenantMixin, TimestampMixin, Base):
    """Competency / modeling goal (CQ) under a project version (QONT2)."""

    __tablename__ = "ontology_eng_goals"
    __table_args__ = (
        Index("ix_ontology_eng_goals_version", "org_id", "project_id", "version_id"),
        Index(
            "ix_ontology_eng_goals_filters",
            "org_id",
            "version_id",
            "priority",
            "verify_status",
        ),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    question: Mapped[str] = mapped_column(String(256), nullable=False)
    question_source: Mapped[str | None] = mapped_column(String(256))
    business_scenario: Mapped[str | None] = mapped_column(String(256))
    priority: Mapped[str] = mapped_column(
        String(16), default=OntologyGoalPriority.MEDIUM.value, nullable=False
    )
    acceptance_criteria: Mapped[str | None] = mapped_column(String(256))
    verify_status: Mapped[str] = mapped_column(
        String(16),
        default=OntologyGoalVerifyStatus.PENDING.value,
        nullable=False,
    )
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngGoalTypeLink(IdMixin, TenantMixin, TimestampMixin, Base):
    """Goal ↔ object type association within a version."""

    __tablename__ = "ontology_eng_goal_type_links"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "goal_id",
            "type_id",
            name="uq_ontology_eng_goal_type_links",
        ),
        Index("ix_ontology_eng_goal_type_links_goal", "org_id", "goal_id"),
        Index("ix_ontology_eng_goal_type_links_type", "org_id", "type_id"),
    )

    goal_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_goals.id", ondelete="CASCADE"),
        nullable=False,
    )
    type_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_types.id", ondelete="CASCADE"),
        nullable=False,
    )


class OntologyEngGoalRelationLink(IdMixin, TenantMixin, TimestampMixin, Base):
    """Goal ↔ object relation association within a version."""

    __tablename__ = "ontology_eng_goal_relation_links"
    __table_args__ = (
        UniqueConstraint(
            "org_id",
            "goal_id",
            "relation_id",
            name="uq_ontology_eng_goal_relation_links",
        ),
        Index("ix_ontology_eng_goal_relation_links_goal", "org_id", "goal_id"),
        Index("ix_ontology_eng_goal_relation_links_rel", "org_id", "relation_id"),
    )

    goal_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_goals.id", ondelete="CASCADE"),
        nullable=False,
    )
    relation_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_relations.id", ondelete="CASCADE"),
        nullable=False,
    )


class OntologyEngGoalVerification(IdMixin, TenantMixin, TimestampMixin, Base):
    """Verification judgment history for a modeling goal (QONT2.3)."""

    __tablename__ = "ontology_eng_goal_verifications"
    __table_args__ = (
        Index("ix_ontology_eng_goal_verifications_goal", "org_id", "goal_id"),
    )

    goal_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_goals.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str | None] = mapped_column(String(512))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngQualityRun(IdMixin, TenantMixin, TimestampMixin, Base):
    """One quality-center run for a project version (QONT10.2). Written when a check starts."""

    __tablename__ = "ontology_eng_quality_runs"
    __table_args__ = (
        Index(
            "ix_ontology_eng_quality_runs_version",
            "org_id",
            "project_id",
            "version_id",
        ),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey(
            "ontology_project_versions.id",
            ondelete="CASCADE",
            name="fk_ontology_eng_quality_runs_version_id_project_versions",
        ),
        nullable=False,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pass_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    issue_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    severe_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    general_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    goal_coverage_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    issues: Mapped[list[Any]] = mapped_column(JsonType, default=list, nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngAiTask(IdMixin, TenantMixin, TimestampMixin, Base):
    """AI-assisted modeling task under a project version (QONT8)."""

    __tablename__ = "ontology_eng_ai_tasks"
    __table_args__ = (
        Index(
            "ix_ontology_eng_ai_tasks_version",
            "org_id",
            "project_id",
            "version_id",
        ),
    )

    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_project_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1024))
    status: Mapped[str] = mapped_column(
        String(16), default=OntologyAiTaskStatus.PENDING.value, nullable=False
    )
    fail_reason: Mapped[str | None] = mapped_column(String(1024))
    candidate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_kind: Mapped[str | None] = mapped_column(String(16))
    document_id: Mapped[str | None] = mapped_column(String(32))
    file_name: Mapped[str | None] = mapped_column(String(256))
    file_size: Mapped[int | None] = mapped_column(Integer)
    content_type: Mapped[str | None] = mapped_column(String(128))
    storage_key: Mapped[str | None] = mapped_column(String(512))
    created_by: Mapped[str | None] = mapped_column(String(32))


class OntologyEngAiEvidence(IdMixin, TenantMixin, TimestampMixin, Base):
    """Locator for one file, page, chapter, paragraph, or table (QONT8.2)."""

    __tablename__ = "ontology_eng_ai_evidence"
    __table_args__ = (
        UniqueConstraint(
            "org_id", "task_id", "ref", name="uq_ontology_eng_ai_evidence_ref"
        ),
        Index("ix_ontology_eng_ai_evidence_task", "org_id", "task_id"),
    )

    task_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_ai_tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    ref: Mapped[str] = mapped_column(String(16), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    page: Mapped[int | None] = mapped_column(Integer)
    chapter: Mapped[str | None] = mapped_column(String(512))
    paragraph_index: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(String(4000), nullable=False)


class OntologyEngAiRound(IdMixin, TenantMixin, TimestampMixin, Base):
    """One model round of an AI modeling task (QONT8.2)."""

    __tablename__ = "ontology_eng_ai_rounds"
    __table_args__ = (
        UniqueConstraint(
            "org_id", "task_id", "round_no", name="uq_ontology_eng_ai_rounds_no"
        ),
        Index("ix_ontology_eng_ai_rounds_task", "org_id", "task_id"),
    )

    task_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_ai_tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    round_no: Mapped[int] = mapped_column(Integer, nullable=False)
    round_key: Mapped[str] = mapped_column(String(32), nullable=False)
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    thinking: Mapped[str] = mapped_column(String(16000), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error: Mapped[str | None] = mapped_column(String(1024))


class OntologyEngAiCandidate(IdMixin, TenantMixin, TimestampMixin, Base):
    """Unadopted modeling candidate produced by one parse round (QONT8.2)."""

    __tablename__ = "ontology_eng_ai_candidates"
    __table_args__ = (
        Index("ix_ontology_eng_ai_candidates_task", "org_id", "task_id"),
    )

    task_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("ontology_eng_ai_tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    round_no: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonType, nullable=False)
    evidence_refs: Mapped[list[Any]] = mapped_column(JsonType, nullable=False)
    adopt_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending"
    )
    adopted_id: Mapped[str | None] = mapped_column(String(32))
