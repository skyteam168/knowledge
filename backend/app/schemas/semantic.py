"""Ontology Studio (OS1) request/response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class SemanticVersionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    notes: str | None = Field(default=None, max_length=512)


class SemanticVersionOut(BaseModel):
    id: str
    name: str
    status: str
    is_active: bool
    notes: str | None
    published_at: datetime | None
    published_by: str | None
    created_by: str | None
    created_at: datetime
    updated_at: datetime


class SemanticEntityCreate(BaseModel):
    local_name: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    object_type: str | None = Field(default=None, max_length=64)
    owners: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("local_name", "object_type")
    @classmethod
    def _norm(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()


class SemanticEntityOut(BaseModel):
    id: str
    version_id: str
    local_name: str
    label: str
    description: str | None
    object_type: str | None
    owners: list[str] = Field(default_factory=list)
    status: str
    created_at: datetime
    updated_at: datetime


class SemanticAttributeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    attr_kind: str = Field(default="string", max_length=32)
    unit: str | None = Field(default=None, max_length=32)
    enum_map: dict[str, Any] = Field(default_factory=dict)
    labels: dict[str, str] = Field(default_factory=dict)
    compute_expr: str | None = Field(default=None, max_length=256)
    compute_inputs: list[str] = Field(default_factory=list, max_length=32)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return value.strip()

    @field_validator("unit")
    @classmethod
    def _unit(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None


class SemanticAttributeUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    attr_kind: str | None = Field(default=None, max_length=32)
    unit: str | None = Field(default=None, max_length=32)
    enum_map: dict[str, Any] | None = None
    labels: dict[str, str] | None = None
    compute_expr: str | None = Field(default=None, max_length=256)
    compute_inputs: list[str] | None = Field(default=None, max_length=32)

    @field_validator("unit")
    @classmethod
    def _unit(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None


class SemanticAttributeOut(BaseModel):
    id: str
    version_id: str
    entity_id: str
    name: str
    label: str
    description: str | None
    attr_kind: str
    unit: str | None = None
    enum_map: dict[str, Any] = Field(default_factory=dict)
    labels: dict[str, str] = Field(default_factory=dict)
    compute_expr: str | None = None
    compute_inputs: list[str] = Field(default_factory=list)
    status: str
    created_at: datetime
    updated_at: datetime


class SemanticEvidenceCreate(BaseModel):
    target_kind: str = Field(pattern="^(entity|attribute)$")
    target_id: str = Field(min_length=1, max_length=32)
    evidence_kind: str = Field(pattern="^(ko|document|chunk)$")
    evidence_id: str = Field(min_length=1, max_length=64)
    note: str | None = Field(default=None, max_length=512)

    @field_validator("evidence_id")
    @classmethod
    def _eid(cls, value: str) -> str:
        return value.strip()


class SemanticEvidenceOut(BaseModel):
    id: str
    version_id: str
    target_kind: str
    target_id: str
    evidence_kind: str
    evidence_id: str
    note: str | None
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class SemanticMappingCreate(BaseModel):
    table_name: str = Field(min_length=1, max_length=128)
    column_name: str = Field(min_length=1, max_length=128)
    source_id: str | None = Field(default=None, max_length=32)
    column_data_type: str | None = Field(default=None, max_length=64)
    source_of_truth: bool = False
    freshness_sla_seconds: int | None = Field(default=None, ge=1)


class SemanticMappingOut(BaseModel):
    id: str
    version_id: str
    attribute_id: str
    source_id: str | None
    table_name: str
    column_name: str
    column_data_type: str | None = None
    source_of_truth: bool = False
    freshness_sla_seconds: int | None = None
    status: str
    drift_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class SemanticItemStatusUpdate(BaseModel):
    status: str = Field(pattern="^(draft|approved|rejected|archived|stale|invalid)$")


class SemanticMetricOperand(BaseModel):
    attribute_id: str = Field(min_length=1, max_length=32)
    aggregation: str = Field(default="sum", max_length=16)
    alias: str | None = Field(default=None, max_length=64)

    @field_validator("attribute_id", "aggregation")
    @classmethod
    def _strip_req(cls, value: str) -> str:
        return value.strip()

    @field_validator("alias")
    @classmethod
    def _alias(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None


class SemanticMetricDependencyIn(BaseModel):
    dep_kind: str = Field(
        pattern="^(entity|attribute|relationship|mapping|source|compute_attr)$"
    )
    ref_id: str = Field(min_length=1, max_length=64)
    role: str = Field(
        pattern="^(numerator|denominator|time|group|filter|expression_input|mapping)$"
    )
    alias: str | None = Field(default=None, max_length=64)

    @field_validator("ref_id", "role", "dep_kind")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("alias")
    @classmethod
    def _alias(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None


class SemanticMetricDependencyOut(BaseModel):
    id: str
    metric_id: str
    version_id: str
    dep_kind: str
    ref_id: str
    role: str
    alias: str | None = None
    # Agent enrichments (optional)
    local_name: str | None = None
    label: str | None = None
    mappings: list[dict[str, Any]] = Field(default_factory=list)


class SemanticMetricCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    aliases: list[str] = Field(default_factory=list, max_length=32)
    language: str = Field(default="zh", max_length=16)
    owners: list[str] = Field(default_factory=list, max_length=20)
    aggregation: str = Field(
        pattern="^(ratio|sum|avg|count|min|max|expression)$",
        default="ratio",
    )
    formula: str = Field(min_length=1, max_length=512)
    numerator: SemanticMetricOperand | None = None
    denominator: SemanticMetricOperand | None = None
    expression: str | None = Field(default=None, max_length=1024)
    unit: str | None = Field(default=None, max_length=32)
    precision: int | None = Field(default=None, ge=0, le=8)
    time_dimension_attribute_id: str | None = Field(default=None, max_length=32)
    default_time_grain: str = Field(
        default="day", pattern="^(day|week|month|quarter|year)$"
    )
    supported_time_grains: list[str] = Field(
        default_factory=lambda: ["day", "week", "month", "quarter", "year"]
    )
    default_filters: list[Any] = Field(default_factory=list)
    required_filters: list[str] = Field(default_factory=list)
    allowed_filters: list[str] = Field(default_factory=list)
    dependencies: list[SemanticMetricDependencyIn] = Field(default_factory=list)

    @field_validator("code")
    @classmethod
    def _code(cls, value: str) -> str:
        return value.strip().lower().replace(" ", "_")

    @field_validator("name", "formula")
    @classmethod
    def _trim(cls, value: str) -> str:
        return value.strip()

    @field_validator("supported_time_grains")
    @classmethod
    def _grains(cls, value: list[str]) -> list[str]:
        allowed = {"day", "week", "month", "quarter", "year"}
        out: list[str] = []
        for item in value:
            g = str(item).strip().lower()
            if g not in allowed:
                raise ValueError(f"unsupported time grain: {item}")
            if g not in out:
                out.append(g)
        return out or ["day"]


class SemanticMetricUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    aliases: list[str] | None = Field(default=None, max_length=32)
    language: str | None = Field(default=None, max_length=16)
    owners: list[str] | None = Field(default=None, max_length=20)
    aggregation: str | None = Field(
        default=None, pattern="^(ratio|sum|avg|count|min|max|expression)$"
    )
    formula: str | None = Field(default=None, min_length=1, max_length=512)
    numerator: SemanticMetricOperand | None = None
    denominator: SemanticMetricOperand | None = None
    expression: str | None = Field(default=None, max_length=1024)
    unit: str | None = Field(default=None, max_length=32)
    precision: int | None = Field(default=None, ge=0, le=8)
    time_dimension_attribute_id: str | None = Field(default=None, max_length=32)
    default_time_grain: str | None = Field(
        default=None, pattern="^(day|week|month|quarter|year)$"
    )
    supported_time_grains: list[str] | None = None
    default_filters: list[Any] | None = None
    required_filters: list[str] | None = None
    allowed_filters: list[str] | None = None
    dependencies: list[SemanticMetricDependencyIn] | None = None


class SemanticMetricOut(BaseModel):
    id: str
    version_id: str
    code: str
    name: str
    description: str | None
    aliases: list[str] = Field(default_factory=list)
    language: str
    owners: list[str] = Field(default_factory=list)
    status: str
    aggregation: str
    formula: str
    numerator: SemanticMetricOperand | None = None
    denominator: SemanticMetricOperand | None = None
    expression: str | None = None
    unit: str | None = None
    precision: int | None = None
    time_dimension_attribute_id: str | None = None
    default_time_grain: str
    supported_time_grains: list[str] = Field(default_factory=list)
    default_filters: list[Any] = Field(default_factory=list)
    required_filters: list[str] = Field(default_factory=list)
    allowed_filters: list[str] = Field(default_factory=list)
    dependencies: list[SemanticMetricDependencyOut] = Field(default_factory=list)
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class SemanticVersionDetailOut(SemanticVersionOut):
    entities: list[SemanticEntityOut] = Field(default_factory=list)
    attributes: list[SemanticAttributeOut] = Field(default_factory=list)
    mappings: list[SemanticMappingOut] = Field(default_factory=list)
    evidences: list[SemanticEvidenceOut] = Field(default_factory=list)
    metrics: list[SemanticMetricOut] = Field(default_factory=list)


class OpenOntologyDescribeIn(BaseModel):
    """Query params / body for scoped ontology describe."""

    scope: str = Field(
        default="summary",
        description="summary|classes|relations|attributes|equipment|all",
    )
    version: str = Field(
        default="published",
        description="published|platform|<version_id>",
    )

    @field_validator("scope", "version")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip().lower()


class SchemaColumnIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    data_type: str | None = Field(default=None, max_length=64)
    comment: str | None = Field(default=None, max_length=512)


class SchemaTableIn(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    columns: list[SchemaColumnIn] = Field(min_length=1)
    comment: str | None = Field(default=None, max_length=512)


class SchemaImportIn(BaseModel):
    """OS2: import physical tables/columns into a draft semantic version."""

    version_id: str | None = Field(
        default=None,
        max_length=32,
        description="Existing draft version; omit to create a new draft",
    )
    version_name: str | None = Field(
        default=None,
        max_length=128,
        description="Name when creating a new draft version",
    )
    source_id: str | None = Field(default=None, max_length=32)
    tables: list[SchemaTableIn] = Field(min_length=1)
    auto_approve: bool = False


class SchemaImportStats(BaseModel):
    version_id: str
    entities_created: int
    entities_unchanged: int
    attributes_created: int
    attributes_unchanged: int
    mappings_created: int
    mappings_unchanged: int


class SchemaImportOut(BaseModel):
    version: SemanticVersionOut
    stats: SchemaImportStats


class SemanticSuggestOut(BaseModel):
    version_id: str
    entities_updated: int
    attributes_updated: int
    suggestions: list[dict[str, Any]] = Field(default_factory=list)


class SemanticBatchStatusIn(BaseModel):
    entity_ids: list[str] = Field(default_factory=list)
    attribute_ids: list[str] = Field(default_factory=list)
    mapping_ids: list[str] = Field(default_factory=list)
    metric_ids: list[str] = Field(default_factory=list)
    status: str = Field(pattern="^(draft|approved|rejected|archived)$")


class SemanticBatchStatusOut(BaseModel):
    entities_updated: int
    attributes_updated: int
    mappings_updated: int
    metrics_updated: int = 0


class OpenMetricListItem(BaseModel):
    id: str
    code: str
    name: str
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)
    unit: str | None = None
    aggregation: str
    version_id: str
    version_name: str | None = None


class OpenMetricListOut(BaseModel):
    items: list[OpenMetricListItem] = Field(default_factory=list)
    version_id: str | None = None
    version_name: str | None = None


class OpenMetricDescribeOut(BaseModel):
    id: str
    code: str
    name: str
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)
    language: str
    owners: list[str] = Field(default_factory=list)
    status: str
    aggregation: str
    formula: str
    numerator: SemanticMetricOperand | None = None
    denominator: SemanticMetricOperand | None = None
    expression: str | None = None
    unit: str | None = None
    precision: int | None = None
    time_dimension_attribute_id: str | None = None
    default_time_grain: str
    supported_time_grains: list[str] = Field(default_factory=list)
    default_filters: list[Any] = Field(default_factory=list)
    required_filters: list[str] = Field(default_factory=list)
    allowed_filters: list[str] = Field(default_factory=list)
    dependencies: list[SemanticMetricDependencyOut] = Field(default_factory=list)
    groupable_by: list[dict[str, Any]] = Field(default_factory=list)
    version_id: str
    version_name: str | None = None
    published_at: str | None = None


class OpenPlanQueryIn(BaseModel):
    metric_id: str | None = Field(default=None, max_length=32)
    code: str | None = Field(default=None, max_length=64)
    filters: dict[str, Any] = Field(default_factory=dict)
    group_by: list[str] = Field(default_factory=list, max_length=8)
    time_grain: str | None = Field(default=None, max_length=16)
    time_from: datetime | None = None
    time_to: datetime | None = None
    execution_mode: str | None = Field(
        default="auto",
        max_length=16,
        description="auto | mirror | federated",
    )


class OpenPlanOperand(BaseModel):
    role: str
    attribute_id: str
    attribute_name: str
    aggregation: str
    object_type: str
    entity_local_name: str | None = None
    attr_keys: list[str] = Field(default_factory=list)
    source_id: str | None = None
    source_name: str | None = None
    table_name: str | None = None
    column_name: str | None = None
    mapping_id: str | None = None


class OpenQueryPlanLineage(BaseModel):
    metric_id: str
    metric_code: str
    metric_name: str
    formula: str
    aggregation: str
    version_id: str
    version_name: str | None = None
    published_at: str | None = None
    unit: str | None = None
    precision: int | None = None


class OpenPlanQueryOut(BaseModel):
    metric_code: str
    formula: str
    aggregation: str
    time_grain: str
    time_from: datetime | None = None
    time_to: datetime | None = None
    time_attr_keys: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    group_by: list[str] = Field(default_factory=list)
    groupable_by: list[dict[str, Any]] = Field(default_factory=list)
    operands: list[OpenPlanOperand] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    max_rows: int
    timeout_ms: int
    lineage: OpenQueryPlanLineage
    execution_mode: str = "auto"
    preferred_backend: str | None = None


class SchemaColumnSnapshot(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    data_type: str | None = Field(default=None, max_length=64)
    nullable: bool | None = None


class SchemaTableSnapshot(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    columns: list[SchemaColumnSnapshot] = Field(default_factory=list)


class SchemaDriftCheckIn(BaseModel):
    source_id: str = Field(min_length=1, max_length=32)
    table_name: str | None = Field(default=None, max_length=128)
    current_tables: list[SchemaTableSnapshot] = Field(default_factory=list)


class SchemaDriftSummary(BaseModel):
    missing_columns: int = 0
    type_changed: int = 0
    new_columns: int = 0
    affected_mappings: int = 0
    healed_mappings: int = 0


class SchemaDriftChange(BaseModel):
    change_type: str
    source_id: str
    source_name: str | None = None
    table_name: str
    column_name: str
    previous_type: str | None = None
    current_type: str | None = None
    severity: str
    affected_mapping_ids: list[str] = Field(default_factory=list)
    reason: str | None = None


class SchemaDriftAffectedMapping(BaseModel):
    mapping_id: str
    attribute_id: str
    attribute_name: str | None = None
    table_name: str
    column_name: str
    previous_status: str
    status: str
    reason: str
    metric_codes: list[str] = Field(default_factory=list)


class SchemaDriftRemapCandidate(BaseModel):
    column_name: str
    data_type: str | None = None
    score: float
    reason: str


class SchemaDriftRemapSuggestion(BaseModel):
    mapping_id: str
    attribute_id: str
    attribute_name: str | None = None
    table_name: str
    old_column: str
    candidates: list[SchemaDriftRemapCandidate] = Field(default_factory=list)


class SchemaDriftCheckOut(BaseModel):
    status: str
    source_id: str
    source_name: str | None = None
    version_id: str | None = None
    summary: SchemaDriftSummary
    changes: list[SchemaDriftChange] = Field(default_factory=list)
    affected_mappings: list[SchemaDriftAffectedMapping] = Field(default_factory=list)
    healed_mappings: list[SchemaDriftAffectedMapping] = Field(default_factory=list)
    remap_suggestions: list[SchemaDriftRemapSuggestion] = Field(default_factory=list)
    schema_source: str | None = Field(
        default=None,
        description="injected | probe | snapshot — where current_tables came from",
    )


class SemanticAcceptRemapIn(BaseModel):
    column_name: str = Field(min_length=1, max_length=128)
    column_data_type: str | None = Field(default=None, max_length=64)


class SemanticAcceptRemapOut(BaseModel):
    draft_version_id: str
    mapping_id: str
    attribute_id: str
    table_name: str
    old_column: str
    new_column: str
    status: str


class SemanticAcceptRemapBatchItem(BaseModel):
    mapping_id: str = Field(min_length=1, max_length=32)
    column_name: str = Field(min_length=1, max_length=128)
    column_data_type: str | None = Field(default=None, max_length=64)


class SemanticAcceptRemapBatchIn(BaseModel):
    items: list[SemanticAcceptRemapBatchItem] = Field(min_length=1, max_length=50)
    approve_mappings: bool = True
    publish: bool = False


class SemanticAcceptRemapBatchSkipped(BaseModel):
    mapping_id: str
    reason: str


class SemanticAcceptRemapBatchOut(BaseModel):
    draft_version_id: str
    applied: list[SemanticAcceptRemapOut] = Field(default_factory=list)
    skipped: list[SemanticAcceptRemapBatchSkipped] = Field(default_factory=list)
    approved_mapping_ids: list[str] = Field(default_factory=list)
    published: bool = False
    published_version_id: str | None = None


class OpenPlanSqlStatement(BaseModel):
    kind: str  # aggregate | join
    role: str | None = None
    table_name: str | None = None
    sql: str
    params: list[Any] = Field(default_factory=list)
    source_id: str | None = None


class OpenPlanSqlPreviewOut(BaseModel):
    metric_code: str
    dialect: str | None = None
    preferred_backend: str | None = None
    eligible: bool = False
    reason: str | None = None
    statements: list[OpenPlanSqlStatement] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    plan: OpenPlanQueryOut | None = None


class OpenExecutePlanIn(BaseModel):
    metric_id: str | None = Field(default=None, max_length=32)
    code: str | None = Field(default=None, max_length=64)
    filters: dict[str, Any] = Field(default_factory=dict)
    group_by: list[str] = Field(default_factory=list, max_length=8)
    time_grain: str | None = Field(default=None, max_length=16)
    time_from: datetime | None = None
    time_to: datetime | None = None
    max_rows: int | None = Field(default=None, ge=1, le=20_000)
    execution_mode: str | None = Field(
        default="auto",
        max_length=16,
        description="auto | mirror | federated",
    )


class OpenQueryPlanGroupRow(BaseModel):
    group: dict[str, str] = Field(default_factory=dict)
    value: float | None = None
    detail: dict[str, float | None] = Field(default_factory=dict)


class OpenExecutePlanOut(BaseModel):
    metric_code: str
    value: float | None = None
    unit: str | None = None
    groups: list[OpenQueryPlanGroupRow] = Field(default_factory=list)
    scanned_rows: int = 0
    truncated: bool = False
    elapsed_ms: int = 0
    filters: dict[str, Any] = Field(default_factory=dict)
    group_by: list[str] = Field(default_factory=list)
    time_grain: str
    lineage: OpenQueryPlanLineage
    plan: OpenPlanQueryOut
    execution_backend: str = "mirror"


class OpenListMappingsIn(BaseModel):
    metric_code: str | None = Field(default=None, max_length=64)
    object_type: str | None = Field(default=None, max_length=64)


class OpenMappingListItem(BaseModel):
    mapping_id: str
    attribute_id: str
    attribute_name: str
    attribute_label: str
    entity_id: str
    entity_local_name: str | None = None
    object_type: str | None = None
    source_id: str | None = None
    source_name: str | None = None
    table_name: str
    column_name: str
    source_of_truth: bool = False


class OpenListMappingsOut(BaseModel):
    items: list[OpenMappingListItem] = Field(default_factory=list)
    version_id: str | None = None
