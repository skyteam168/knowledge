"""Pydantic schemas for ontology engineering projects (QONT1)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OntologyProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    namespace: str = Field(min_length=1, max_length=256)
    description: str | None = Field(default=None, max_length=1024)


class OntologyProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    namespace: str | None = Field(default=None, min_length=1, max_length=256)
    description: str | None = Field(default=None, max_length=1024)


class OntologyProjectOut(BaseModel):
    id: str
    name: str
    namespace: str
    description: str | None
    current_version_id: str | None = None
    current_version_label: str | None = None
    created_at: datetime
    updated_at: datetime


class OntologyProjectVersionCreate(BaseModel):
    version_label: str = Field(min_length=1, max_length=64)
    base_version_id: str | None = None
    description: str | None = Field(default=None, max_length=512)
    make_current: bool = False


class OntologyProjectVersionUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=512)
    enabled: bool | None = None


class OntologyProjectVersionOut(BaseModel):
    id: str
    project_id: str
    version_label: str
    base_version_id: str | None
    enabled: bool
    is_current: bool
    description: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngTypeCreate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    term_id: str | None = Field(default=None, max_length=32)
    parent_id: str | None = Field(default=None, max_length=32)
    color: str | None = Field(default=None, max_length=32)
    display_order: int = 0
    description: str | None = Field(default=None, max_length=1024)
    goal_ids: list[str] = Field(default_factory=list)


class OntologyEngTypeUpdate(BaseModel):
    parent_id: str | None = Field(default=None, max_length=32)
    color: str | None = Field(default=None, max_length=32)
    display_order: int | None = None
    description: str | None = Field(default=None, max_length=1024)
    clear_parent: bool = False


class OntologyEngTypeOut(BaseModel):
    id: str
    project_id: str
    version_id: str
    name: str
    term_id: str | None = None
    parent_id: str | None = None
    color: str | None = None
    display_order: int = 0
    description: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngTypeLinkGoalsIn(BaseModel):
    goal_ids: list[str] = Field(default_factory=list)


class OntologyEngEnumCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    scope: str = Field(default="project", max_length=16)
    description: str | None = Field(default=None, max_length=1024)


class OntologyEngEnumOut(BaseModel):
    id: str
    project_id: str | None
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngEnumItemCreate(BaseModel):
    label: str = Field(min_length=1, max_length=128)
    key: str = Field(min_length=1, max_length=64)
    sort_order: int = 0
    enabled: bool = True
    description: str | None = Field(default=None, max_length=512)
    note: str | None = Field(default=None, max_length=512)


class OntologyEngEnumItemOut(BaseModel):
    id: str
    enum_id: str
    label: str
    key: str
    sort_order: int
    enabled: bool
    description: str | None
    note: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngBusinessDatatypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    kind: str = Field(min_length=1, max_length=16)
    scope: str = Field(default="project", max_length=16)
    config: dict = Field(default_factory=dict)
    description: str | None = Field(default=None, max_length=1024)


class OntologyEngBusinessDatatypeOut(BaseModel):
    id: str
    project_id: str | None
    name: str
    kind: str
    config: dict
    enum_id: str | None = None
    description: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngEnumDetailOut(OntologyEngEnumOut):
    items: list[OntologyEngEnumItemOut] = Field(default_factory=list)
    referencing_datatypes: list[OntologyEngBusinessDatatypeOut] = Field(
        default_factory=list
    )


class OntologyEngTypeAttrCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=1024)
    ref_kind: str = Field(min_length=1, max_length=16)
    platform_type: str | None = Field(default=None, max_length=16)
    business_datatype_id: str | None = Field(default=None, max_length=32)


class OntologyEngTypeAttrOut(BaseModel):
    id: str
    type_id: str
    name: str
    code: str
    description: str | None
    ref_kind: str
    platform_type: str | None
    business_datatype_id: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngTypeAttrValueIn(BaseModel):
    value: str | int | float | bool | None = None


class OntologyEngTypeDetailOut(OntologyEngTypeOut):
    attrs: list[OntologyEngTypeAttrOut] = Field(default_factory=list)
    goals: list[OntologyEngGoalOut] = Field(default_factory=list)


class OntologyEngRelationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    from_type_id: str | None = Field(default=None, max_length=32)
    to_type_id: str | None = Field(default=None, max_length=32)
    reversible: bool = False
    reverse_name: str | None = Field(default=None, max_length=128)
    description: str | None = Field(default=None, max_length=1024)
    goal_ids: list[str] = Field(default_factory=list)


class OntologyEngRelationOut(BaseModel):
    id: str
    project_id: str
    version_id: str
    name: str
    from_type_id: str | None = None
    to_type_id: str | None = None
    reversible: bool = False
    reverse_name: str | None = None
    description: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngRelationLinkGoalsIn(BaseModel):
    goal_ids: list[str] = Field(default_factory=list)


class OntologyEngRelationEdgeCreate(BaseModel):
    from_type_id: str = Field(min_length=1, max_length=32)
    to_type_id: str = Field(min_length=1, max_length=32)
    from_ref: str = Field(min_length=1, max_length=128)
    to_ref: str = Field(min_length=1, max_length=128)


class OntologyEngRelationEdgeOut(BaseModel):
    id: str
    relation_id: str
    from_type_id: str
    to_type_id: str
    from_ref: str
    to_ref: str
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class OntologyEngRelationDetailOut(OntologyEngRelationOut):
    goals: list[OntologyEngGoalOut] = Field(default_factory=list)
    edges: list[OntologyEngRelationEdgeOut] = Field(default_factory=list)


class OntologyEngAxiomCreate(BaseModel):
    kind: str = Field(min_length=1, max_length=32)
    level: str = Field(default="error", max_length=16)
    subject_type_id: str = Field(default="", max_length=32)
    config: dict = Field(default_factory=dict)
    description: str | None = Field(default=None, max_length=1024)


class OntologyEngAxiomOut(BaseModel):
    id: str
    project_id: str
    version_id: str
    kind: str
    level: str
    subject_type_id: str
    config: dict
    description: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngDataRuleConditionIn(BaseModel):
    kind: str = Field(min_length=1, max_length=16)
    field_code: str = Field(min_length=1, max_length=64)
    config: dict = Field(default_factory=dict)
    sort_order: int = 0


class OntologyEngDataRuleConditionOut(BaseModel):
    id: str
    rule_id: str
    kind: str
    field_code: str
    config: dict
    sort_order: int
    created_at: datetime
    updated_at: datetime


class OntologyEngDataRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    type_id: str = Field(min_length=1, max_length=32)
    combinator: str = Field(default="or", max_length=8)
    level: str = Field(default="error", max_length=16)
    fail_message: str = Field(min_length=1, max_length=512)
    enabled: bool = True
    description: str | None = Field(default=None, max_length=1024)
    conditions: list[OntologyEngDataRuleConditionIn] = Field(default_factory=list)


class OntologyEngDataRuleOut(BaseModel):
    id: str
    project_id: str
    version_id: str
    type_id: str
    name: str
    combinator: str
    level: str
    fail_message: str
    enabled: bool
    description: str | None
    conditions: list[OntologyEngDataRuleConditionOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class OntologyEngDataRuleEvaluateIn(BaseModel):
    attrs: dict = Field(default_factory=dict)


class OntologyEngDataRuleHitOut(BaseModel):
    rule_id: str
    message: str
    severity: str


class OntologyEngDataRuleEvaluateOut(BaseModel):
    ok: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    hits: list[OntologyEngDataRuleHitOut] = Field(default_factory=list)


class OntologyEngGoalCreate(BaseModel):
    question: str = Field(min_length=1, max_length=256)
    question_source: str | None = Field(default=None, max_length=256)
    business_scenario: str | None = Field(default=None, max_length=256)
    priority: str = Field(default="medium", max_length=16)
    acceptance_criteria: str | None = Field(default=None, max_length=256)


class OntologyEngGoalUpdate(BaseModel):
    question: str | None = Field(default=None, min_length=1, max_length=256)
    question_source: str | None = Field(default=None, max_length=256)
    business_scenario: str | None = Field(default=None, max_length=256)
    priority: str | None = Field(default=None, max_length=16)
    acceptance_criteria: str | None = Field(default=None, max_length=256)


class OntologyEngGoalOut(BaseModel):
    id: str
    project_id: str
    version_id: str
    question: str
    question_source: str | None
    business_scenario: str | None
    priority: str
    acceptance_criteria: str | None
    verify_status: str
    created_at: datetime
    updated_at: datetime


class OntologyEngGoalLinkTypesIn(BaseModel):
    type_ids: list[str] = Field(default_factory=list)


class OntologyEngGoalLinkRelationsIn(BaseModel):
    relation_ids: list[str] = Field(default_factory=list)


class OntologyEngGoalVerificationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    result: str = Field(min_length=1, max_length=16)
    note: str | None = Field(default=None, max_length=512)


class OntologyEngGoalVerificationOut(BaseModel):
    id: str
    goal_id: str
    name: str
    result: str
    note: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngGoalDetailOut(OntologyEngGoalOut):
    types: list[OntologyEngTypeOut] = Field(default_factory=list)
    relations: list[OntologyEngRelationOut] = Field(default_factory=list)
    verifications: list[OntologyEngGoalVerificationOut] = Field(default_factory=list)


class OntologyEngAiTaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=1024)


class OntologyEngAiTaskAttachDocumentIn(BaseModel):
    document_id: str = Field(min_length=1, max_length=32)


class OntologyEngAiTaskOut(BaseModel):
    id: str
    project_id: str
    version_id: str
    name: str
    description: str | None
    status: str
    fail_reason: str | None
    candidate_count: int
    source_kind: str | None
    document_id: str | None
    file_name: str | None
    file_size: int | None
    content_type: str | None
    created_at: datetime
    updated_at: datetime


class OntologyEngAiEvidenceOut(BaseModel):
    ref: str
    kind: str
    file_name: str
    page: int | None
    chapter: str | None
    paragraph_index: int | None
    text: str


class OntologyEngAiRoundOut(BaseModel):
    round_no: int
    round_key: str
    model_name: str
    duration_ms: int
    summary: str
    thinking: str
    status: str
    error: str | None
    candidate_count: int


class OntologyEngAiCandidateOut(BaseModel):
    id: str
    round_no: int
    kind: str
    name: str
    payload: dict[str, Any]
    evidence_refs: list[str]
    adopt_status: str
    adopted_id: str | None = None


class OntologyEngAiAdoptIn(BaseModel):
    candidate_ids: list[str] = Field(default_factory=list, max_length=200)


class OntologyEngAiPipelineOut(BaseModel):
    task: OntologyEngAiTaskOut
    evidence: list[OntologyEngAiEvidenceOut]
    rounds: list[OntologyEngAiRoundOut]
    candidates: list[OntologyEngAiCandidateOut]


class OntologyEngQualityIssueOut(BaseModel):
    code: str
    severity: str
    target_kind: str
    target_id: str
    message: str


class OntologyEngQualityGoalOut(BaseModel):
    goal_id: str
    question: str
    linked: bool
    coverage: str


class OntologyEngQualityReportOut(BaseModel):
    run_id: str = ""
    started_at: datetime | None = None
    pass_rate: float
    issue_count: int
    severe_count: int
    general_count: int
    goal_coverage_rate: float
    issues: list[OntologyEngQualityIssueOut] = Field(default_factory=list)
    goals: list[OntologyEngQualityGoalOut] = Field(default_factory=list)


class OntologyEngQualityExportOut(BaseModel):
    run_id: str
    started_at: datetime
    issues: list[OntologyEngQualityIssueOut] = Field(default_factory=list)
