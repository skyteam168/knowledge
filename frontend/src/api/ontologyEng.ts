import { del, get, http, post, put } from './http'
import type {
  OntologyEngAxiom,
  OntologyEngAxiomCreate,
  OntologyEngBusinessDatatype,
  OntologyEngAiCandidate,
  OntologyEngAiEvidence,
  OntologyEngAiPipeline,
  OntologyEngAiTask,
  OntologyEngAiTaskCreate,
  OntologyEngDataRule,
  OntologyEngDataRuleCreate,
  OntologyEngBusinessDatatypeCreate,
  OntologyEngEnum,
  OntologyEngEnumCreate,
  OntologyEngEnumDetail,
  OntologyEngEnumItem,
  OntologyEngEnumItemCreate,
  OntologyEngGoal,
  OntologyEngGoalCreate,
  OntologyEngGoalDetail,
  OntologyEngGoalUpdate,
  OntologyEngGoalVerificationCreate,
  OntologyEngProject,
  OntologyEngQualityExport,
  OntologyEngQualityReport,
  OntologyEngProjectCreate,
  OntologyEngProjectUpdate,
  OntologyEngRelation,
  OntologyEngRelationCreate,
  OntologyEngType,
  OntologyEngTypeAttr,
  OntologyEngTypeAttrCreate,
  OntologyEngTypeCreate,
  OntologyEngTypeDetail,
  OntologyEngTypeUpdate,
  OntologyEngVersion,
  OntologyEngVersionCreate,
  OntologyEngVersionUpdate,
  Page,
  PageParams,
} from './types'

const BASE = '/admin/ontology-eng'

export const listOntologyEngProjects = () => get<OntologyEngProject[]>(`${BASE}/projects`)

export const createOntologyEngProject = (body: OntologyEngProjectCreate) =>
  post<OntologyEngProject>(`${BASE}/projects`, body)

export const getOntologyEngProject = (id: string) =>
  get<OntologyEngProject>(`${BASE}/projects/${id}`)

export const updateOntologyEngProject = async (id: string, body: OntologyEngProjectUpdate) =>
  (await http.patch<OntologyEngProject>(`${BASE}/projects/${id}`, body)).data

export const deleteOntologyEngProject = (id: string) => del<void>(`${BASE}/projects/${id}`)

export const listOntologyEngVersions = (projectId: string) =>
  get<OntologyEngVersion[]>(`${BASE}/projects/${projectId}/versions`)

export const createOntologyEngVersion = (projectId: string, body: OntologyEngVersionCreate) =>
  post<OntologyEngVersion>(`${BASE}/projects/${projectId}/versions`, body)

export const updateOntologyEngVersion = async (versionId: string, body: OntologyEngVersionUpdate) =>
  (await http.patch<OntologyEngVersion>(`${BASE}/versions/${versionId}`, body)).data

export const activateOntologyEngVersion = (versionId: string) =>
  post<OntologyEngVersion>(`${BASE}/versions/${versionId}/activate`)

export const listOntologyEngTypes = (projectId: string, versionId: string) =>
  get<OntologyEngType[]>(`${BASE}/projects/${projectId}/versions/${versionId}/types`)

export const createOntologyEngType = (
  projectId: string,
  versionId: string,
  body: OntologyEngTypeCreate,
) => post<OntologyEngType>(`${BASE}/projects/${projectId}/versions/${versionId}/types`, body)

export const getOntologyEngType = (typeId: string) =>
  get<OntologyEngTypeDetail>(`${BASE}/types/${typeId}`)

export const updateOntologyEngType = async (typeId: string, body: OntologyEngTypeUpdate) =>
  (await http.patch<OntologyEngType>(`${BASE}/types/${typeId}`, body)).data

export const linkOntologyEngTypeGoals = (typeId: string, goalIds: string[]) =>
  put<OntologyEngTypeDetail>(`${BASE}/types/${typeId}/goals`, { goal_ids: goalIds })

export const deleteOntologyEngType = (typeId: string) => del<void>(`${BASE}/types/${typeId}`)

export const listOntologyEngRelations = (projectId: string, versionId: string) =>
  get<OntologyEngRelation[]>(`${BASE}/projects/${projectId}/versions/${versionId}/relations`)

export const createOntologyEngRelation = (
  projectId: string,
  versionId: string,
  body: OntologyEngRelationCreate,
) =>
  post<OntologyEngRelation>(`${BASE}/projects/${projectId}/versions/${versionId}/relations`, body)

export const listOntologyEngGoals = (
  projectId: string,
  versionId: string,
  params?: PageParams & { priority?: string; verify_status?: string },
) =>
  get<Page<OntologyEngGoal>>(`${BASE}/projects/${projectId}/versions/${versionId}/goals`, {
    params,
  })

export const createOntologyEngGoal = (
  projectId: string,
  versionId: string,
  body: OntologyEngGoalCreate,
) => post<OntologyEngGoal>(`${BASE}/projects/${projectId}/versions/${versionId}/goals`, body)

export const getOntologyEngGoal = (goalId: string) =>
  get<OntologyEngGoalDetail>(`${BASE}/goals/${goalId}`)

export const updateOntologyEngGoal = async (goalId: string, body: OntologyEngGoalUpdate) =>
  (await http.patch<OntologyEngGoal>(`${BASE}/goals/${goalId}`, body)).data

export const linkOntologyEngGoalTypes = (goalId: string, typeIds: string[]) =>
  put<OntologyEngGoalDetail>(`${BASE}/goals/${goalId}/types`, { type_ids: typeIds })

export const linkOntologyEngGoalRelations = (goalId: string, relationIds: string[]) =>
  put<OntologyEngGoalDetail>(`${BASE}/goals/${goalId}/relations`, {
    relation_ids: relationIds,
  })

export const addOntologyEngGoalVerification = (
  goalId: string,
  body: OntologyEngGoalVerificationCreate,
) => post<OntologyEngGoalDetail>(`${BASE}/goals/${goalId}/verifications`, body)

export const listOntologyEngEnums = (projectId: string, includeGlobal = true) =>
  get<OntologyEngEnum[]>(`${BASE}/projects/${projectId}/enums`, {
    params: { include_global: includeGlobal },
  })

export const createOntologyEngEnum = (projectId: string, body: OntologyEngEnumCreate) =>
  post<OntologyEngEnum>(`${BASE}/projects/${projectId}/enums`, body)

export const getOntologyEngEnum = (enumId: string) =>
  get<OntologyEngEnumDetail>(`${BASE}/enums/${enumId}`)

export const deleteOntologyEngEnum = (enumId: string) => del<void>(`${BASE}/enums/${enumId}`)

export const listOntologyEngEnumItems = (enumId: string, enabledOnly = false) =>
  get<OntologyEngEnumItem[]>(`${BASE}/enums/${enumId}/items`, {
    params: { enabled_only: enabledOnly },
  })

export const createOntologyEngEnumItem = (enumId: string, body: OntologyEngEnumItemCreate) =>
  post<OntologyEngEnumItem>(`${BASE}/enums/${enumId}/items`, body)

export const listOntologyEngBusinessDatatypes = (projectId: string, includeGlobal = true) =>
  get<OntologyEngBusinessDatatype[]>(`${BASE}/projects/${projectId}/business-datatypes`, {
    params: { include_global: includeGlobal },
  })

export const createOntologyEngBusinessDatatype = (
  projectId: string,
  body: OntologyEngBusinessDatatypeCreate,
) => post<OntologyEngBusinessDatatype>(`${BASE}/projects/${projectId}/business-datatypes`, body)

export const listOntologyEngTypeAttrs = (typeId: string) =>
  get<OntologyEngTypeAttr[]>(`${BASE}/types/${typeId}/attrs`)

export const createOntologyEngTypeAttr = (typeId: string, body: OntologyEngTypeAttrCreate) =>
  post<OntologyEngTypeAttr>(`${BASE}/types/${typeId}/attrs`, body)

export const validateOntologyEngTypeAttrValue = (attrId: string, value: unknown) =>
  post<{ ok: boolean }>(`${BASE}/type-attrs/${attrId}/validate`, { value })

export const listOntologyEngAxioms = (projectId: string, versionId: string) =>
  get<OntologyEngAxiom[]>(`${BASE}/projects/${projectId}/versions/${versionId}/axioms`)

export const createOntologyEngAxiom = (
  projectId: string,
  versionId: string,
  body: OntologyEngAxiomCreate,
) => post<OntologyEngAxiom>(`${BASE}/projects/${projectId}/versions/${versionId}/axioms`, body)

export const listOntologyEngDataRules = (projectId: string, versionId: string, typeId?: string) =>
  get<OntologyEngDataRule[]>(`${BASE}/projects/${projectId}/versions/${versionId}/data-rules`, {
    params: typeId ? { type_id: typeId } : undefined,
  })

export const createOntologyEngDataRule = (
  projectId: string,
  versionId: string,
  body: OntologyEngDataRuleCreate,
) =>
  post<OntologyEngDataRule>(`${BASE}/projects/${projectId}/versions/${versionId}/data-rules`, body)

export const listOntologyEngAiTasks = (projectId: string, versionId: string) =>
  get<OntologyEngAiTask[]>(`${BASE}/projects/${projectId}/versions/${versionId}/ai-tasks`)

export const createOntologyEngAiTask = (
  projectId: string,
  versionId: string,
  body: OntologyEngAiTaskCreate,
) => post<OntologyEngAiTask>(`${BASE}/projects/${projectId}/versions/${versionId}/ai-tasks`, body)

export const uploadOntologyEngAiTaskFile = (taskId: string, file: File) => {
  const form = new FormData()
  form.append('file', file)
  return post<OntologyEngAiTask>(`${BASE}/ai-tasks/${taskId}/upload`, form)
}

export const parseOntologyEngAiTask = (taskId: string) =>
  post<OntologyEngAiTask>(`${BASE}/ai-tasks/${taskId}/parse`, {})

export const getOntologyEngAiPipeline = (taskId: string) =>
  get<OntologyEngAiPipeline>(`${BASE}/ai-tasks/${taskId}/pipeline`)

export const listOntologyEngAiCandidateSources = (taskId: string, candidateId: string) =>
  get<OntologyEngAiEvidence[]>(`${BASE}/ai-tasks/${taskId}/candidates/${candidateId}/sources`)

export const adoptOntologyEngAiCandidates = (taskId: string, candidateIds: string[]) =>
  post<OntologyEngAiCandidate[]>(`${BASE}/ai-tasks/${taskId}/adopt`, { candidate_ids: candidateIds })

export const runOntologyEngQualityCheck = (projectId: string, versionId: string) =>
  get<OntologyEngQualityReport>(
    `${BASE}/projects/${projectId}/versions/${versionId}/quality`,
  )

export const exportOntologyEngQualityRun = (projectId: string, versionId: string, runId: string) =>
  get<OntologyEngQualityExport>(
    `${BASE}/projects/${projectId}/versions/${versionId}/quality/runs/${runId}/export`,
  )
