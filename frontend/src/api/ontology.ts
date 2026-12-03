import { get, http, post } from './http'
import type {
  ActionApproveIn,
  ActionApprovalOut,
  ActionExecutionListItem,
  ActionExecutionOut,
  ActionInvokeIn,
  ActionType,
  ActionTypeCreate,
  ActionTypeUpdate,
  OntologyRule,
  OntologyRuleCreate,
  OntologyRuleUpdate,
  SchemaDriftCheckIn,
  SchemaDriftCheckOut,
  SchemaImportIn,
  SchemaImportOut,
  SemanticAttribute,
  SemanticAttributeCreate,
  SemanticAttributeUpdate,
  SemanticBatchStatusIn,
  SemanticBatchStatusOut,
  SemanticEntity,
  SemanticEntityCreate,
  SemanticEvidence,
  SemanticEvidenceCreate,
  SemanticItemStatus,
  SemanticMapping,
  SemanticMappingCreate,
  SemanticMetric,
  SemanticMetricCreate,
  SemanticMetricUpdate,
  SemanticSuggestOut,
  SemanticVersion,
  SemanticVersionCreate,
  SemanticVersionDetail,
} from './types'

const BASE = '/admin/ontology'

export const listSemanticVersions = () => get<SemanticVersion[]>(`${BASE}/versions`)

export const createSemanticVersion = (body: SemanticVersionCreate) =>
  post<SemanticVersion>(`${BASE}/versions`, body)

export const getSemanticVersion = (versionId: string) =>
  get<SemanticVersionDetail>(`${BASE}/versions/${versionId}`)

export const getPublishedSemanticVersion = () =>
  get<SemanticVersionDetail | null>(`${BASE}/published`)

export const publishSemanticVersion = (versionId: string) =>
  post<SemanticVersion>(`${BASE}/versions/${versionId}/publish`)

export const rollbackSemanticVersion = (versionId: string) =>
  post<SemanticVersion>(`${BASE}/versions/${versionId}/rollback`)

export const importOntologySchema = (body: SchemaImportIn) =>
  post<SchemaImportOut>(`${BASE}/schema-import`, body)

export const suggestSemanticLabels = (versionId: string, dryRun = false) =>
  post<SemanticSuggestOut>(`${BASE}/versions/${versionId}/suggest`, undefined, {
    params: { dry_run: dryRun },
  })

export const batchSetSemanticStatus = (versionId: string, body: SemanticBatchStatusIn) =>
  post<SemanticBatchStatusOut>(`${BASE}/versions/${versionId}/batch-status`, body)

export const addSemanticEntity = (versionId: string, body: SemanticEntityCreate) =>
  post<SemanticEntity>(`${BASE}/versions/${versionId}/entities`, body)

export const setSemanticEntityStatus = async (entityId: string, status: SemanticItemStatus) =>
  (await http.patch<SemanticEntity>(`${BASE}/entities/${entityId}/status`, { status })).data

export const addSemanticAttribute = (entityId: string, body: SemanticAttributeCreate) =>
  post<SemanticAttribute>(`${BASE}/entities/${entityId}/attributes`, body)

export const updateSemanticAttribute = async (
  attributeId: string,
  body: SemanticAttributeUpdate,
) => (await http.patch<SemanticAttribute>(`${BASE}/attributes/${attributeId}`, body)).data

export const setSemanticAttributeStatus = async (
  attributeId: string,
  status: SemanticItemStatus,
) =>
  (await http.patch<SemanticAttribute>(`${BASE}/attributes/${attributeId}/status`, { status }))
    .data

export const addSemanticMapping = (attributeId: string, body: SemanticMappingCreate) =>
  post<SemanticMapping>(`${BASE}/attributes/${attributeId}/mappings`, body)

export const setSemanticMappingStatus = async (mappingId: string, status: SemanticItemStatus) =>
  (await http.patch<SemanticMapping>(`${BASE}/mappings/${mappingId}/status`, { status })).data

export const listSemanticEvidences = (
  versionId: string,
  params?: { target_kind?: string; target_id?: string },
) => get<SemanticEvidence[]>(`${BASE}/versions/${versionId}/evidences`, { params })

export const addSemanticEvidence = (versionId: string, body: SemanticEvidenceCreate) =>
  post<SemanticEvidence>(`${BASE}/versions/${versionId}/evidences`, body)

export const deleteSemanticEvidence = async (evidenceId: string) => {
  await http.delete(`${BASE}/evidences/${evidenceId}`)
}

export const checkSchemaDrift = (body: SchemaDriftCheckIn, opts?: { silent?: boolean }) =>
  post<SchemaDriftCheckOut>(`${BASE}/schema-drift/check`, body, { silent: opts?.silent })

export const acceptSemanticRemap = (
  mappingId: string,
  body: { column_name: string; column_data_type?: string | null },
) =>
  post<{
    draft_version_id: string
    mapping_id: string
    attribute_id: string
    table_name: string
    old_column: string
    new_column: string
    status: string
  }>(`${BASE}/mappings/${mappingId}/accept-remap`, body)

export const acceptSemanticRemapBatch = (
  body: {
    items: Array<{
      mapping_id: string
      column_name: string
      column_data_type?: string | null
    }>
    approve_mappings?: boolean
    publish?: boolean
  },
) =>
  post<{
    draft_version_id: string
    applied: Array<{
      draft_version_id: string
      mapping_id: string
      attribute_id: string
      table_name: string
      old_column: string
      new_column: string
      status: string
    }>
    skipped: Array<{ mapping_id: string; reason: string }>
    approved_mapping_ids: string[]
    published: boolean
    published_version_id: string | null
  }>(`${BASE}/mappings/accept-remap-batch`, body)

export const previewMetricPlanSql = (
  body: {
    metric_id?: string
    code?: string
    filters?: Record<string, unknown>
    group_by?: string[]
    execution_mode?: string
  },
  opts?: { silent?: boolean },
) =>
  post<{
    metric_code: string
    dialect: string | null
    preferred_backend: string | null
    eligible: boolean
    reason: string | null
    statements: Array<{
      kind: string
      role: string | null
      table_name: string | null
      sql: string
      params: unknown[]
    }>
    warnings: Array<Record<string, unknown>>
  }>(`${BASE}/metrics/plan-preview`, body, { silent: opts?.silent })

export const executeMetricPlan = (
  body: {
    metric_id?: string
    code?: string
    filters?: Record<string, unknown>
    group_by?: string[]
    execution_mode?: string
    max_rows?: number
  },
  opts?: { silent?: boolean },
) =>
  post<{
    metric_code: string
    value: number | null
    unit: string | null
    scanned_rows: number
    truncated: boolean
    elapsed_ms: number
    execution_backend: string
    groups: Array<{
      group: Record<string, string>
      value: number | null
      detail: Record<string, number | null>
    }>
    plan: {
      preferred_backend?: string | null
      warnings?: Array<Record<string, unknown>>
    }
  }>(`${BASE}/metrics/execute`, body, { silent: opts?.silent })

export const addSemanticMetric = (versionId: string, body: SemanticMetricCreate) =>
  post<SemanticMetric>(`${BASE}/versions/${versionId}/metrics`, body)

export const updateSemanticMetric = async (metricId: string, body: SemanticMetricUpdate) =>
  (await http.patch<SemanticMetric>(`${BASE}/metrics/${metricId}`, body)).data

export const setSemanticMetricStatus = async (
  metricId: string,
  status: SemanticItemStatus,
) => (await http.patch<SemanticMetric>(`${BASE}/metrics/${metricId}/status`, { status })).data

export const listOntologyRules = () => get<OntologyRule[]>(`${BASE}/rules`)

export const createOntologyRule = (body: OntologyRuleCreate) =>
  post<OntologyRule>(`${BASE}/rules`, body)

export const patchOntologyRule = async (ruleId: string, body: OntologyRuleUpdate) =>
  (await http.patch<OntologyRule>(`${BASE}/rules/${ruleId}`, body)).data

export const listActionTypes = (enabledOnly = false) =>
  get<ActionType[]>(`${BASE}/action-types`, { params: { enabled_only: enabledOnly } })

export const createActionType = (body: ActionTypeCreate) =>
  post<ActionType>(`${BASE}/action-types`, body)

export const patchActionType = async (actionId: string, body: ActionTypeUpdate) =>
  (await http.patch<ActionType>(`${BASE}/action-types/${actionId}`, body)).data

export const dryRunAction = (body: ActionInvokeIn) =>
  post<ActionExecutionOut>(`${BASE}/actions/dry-run`, body)

export const approveAction = (body: ActionApproveIn) =>
  post<ActionApprovalOut>(`${BASE}/actions/approve`, body)

export const invokeAction = (body: ActionInvokeIn) =>
  post<ActionExecutionOut>(`${BASE}/actions/invoke`, body)

export const listActionExecutions = (limit = 50) =>
  get<ActionExecutionListItem[]>(`${BASE}/actions/executions`, {
    params: { limit },
  })
