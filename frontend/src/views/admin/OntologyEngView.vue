<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  activateOntologyEngVersion,
  addOntologyEngGoalVerification,
  adoptOntologyEngAiCandidates,
  createOntologyEngAiTask,
  createOntologyEngAxiom,
  createOntologyEngBusinessDatatype,
  createOntologyEngDataRule,
  createOntologyEngEnum,
  createOntologyEngEnumItem,
  createOntologyEngGoal,
  createOntologyEngProject,
  createOntologyEngRelation,
  createOntologyEngType,
  createOntologyEngTypeAttr,
  createOntologyEngVersion,
  deleteOntologyEngEnum,
  deleteOntologyEngProject,
  deleteOntologyEngType,
  exportOntologyEngQualityRun,
  getOntologyEngAiPipeline,
  getOntologyEngEnum,
  getOntologyEngGoal,
  getOntologyEngType,
  linkOntologyEngGoalRelations,
  linkOntologyEngGoalTypes,
  linkOntologyEngTypeGoals,
  listOntologyEngAiCandidateSources,
  listOntologyEngAiTasks,
  listOntologyEngAxioms,
  listOntologyEngBusinessDatatypes,
  listOntologyEngDataRules,
  parseOntologyEngAiTask,
  uploadOntologyEngAiTaskFile,
  listOntologyEngEnums,
  listOntologyEngGoals,
  listOntologyEngProjects,
  listOntologyEngRelations,
  listOntologyEngTypeAttrs,
  listOntologyEngTypes,
  listOntologyEngVersions,
  runOntologyEngQualityCheck,
  updateOntologyEngProject,
  updateOntologyEngVersion,
} from '@/api/ontologyEng'
import { listTerminologyEntities } from '@/api/terminology'
import type {
  OntologyEngAiCandidate,
  OntologyEngAiEvidence,
  OntologyEngAiPipeline,
  OntologyEngAiRound,
  OntologyEngAiTask,
  OntologyEngAxiom,
  OntologyEngBusinessDatatype,
  OntologyEngDataRule,
  OntologyEngEnum,
  OntologyEngEnumDetail,
  OntologyEngGoal,
  OntologyEngGoalDetail,
  OntologyEngProject,
  OntologyEngQualityIssue,
  OntologyEngQualityReport,
  OntologyEngRelation,
  OntologyEngType,
  OntologyEngTypeAttr,
  OntologyEngTypeDetail,
  OntologyEngVersion,
  TerminologyEntity,
} from '@/api/types'
import EmptyState from '@/components/EmptyState.vue'

const { t } = useI18n()

const loading = ref(false)
const projects = ref<OntologyEngProject[]>([])
const versions = ref<OntologyEngVersion[]>([])
const types = ref<OntologyEngType[]>([])
const relations = ref<OntologyEngRelation[]>([])
const goals = ref<OntologyEngGoal[]>([])
const goalsTotal = ref(0)
const goalsPage = ref(1)
const goalsSize = 10
const filterPriority = ref('')
const filterStatus = ref('')
const activeTerms = ref<TerminologyEntity[]>([])
const enums = ref<OntologyEngEnum[]>([])
const datatypes = ref<OntologyEngBusinessDatatype[]>([])
const axioms = ref<OntologyEngAxiom[]>([])
const dataRules = ref<OntologyEngDataRule[]>([])
const qualityReport = ref<OntologyEngQualityReport | null>(null)
const qualityLoading = ref(false)
const qualityFocusVisible = ref(false)
const qualityFocusLines = ref<string[]>([])
const qualityFocus = ref<{ kind: string; id: string } | null>(null)
const aiTasks = ref<OntologyEngAiTask[]>([])
const typeAttrs = ref<OntologyEngTypeAttr[]>([])
const selectedTypeId = ref('')
const enumDetail = ref<OntologyEngEnumDetail | null>(null)
const enumDetailVisible = ref(false)

const projectId = ref('')
const versionId = ref('')

const projectDialog = ref(false)
const projectEditing = ref<OntologyEngProject | null>(null)
const projectSaving = ref(false)
const projectForm = reactive({ name: '', namespace: '', description: '' })

const versionDialog = ref(false)
const versionSaving = ref(false)
const versionForm = reactive({
  version_label: '',
  base_version_id: '' as string,
  description: '',
  make_current: false,
})

const typeDialog = ref(false)
const typeSaving = ref(false)
const typeForm = reactive({
  term_id: '',
  parent_id: '',
  color: '#336699',
  display_order: 0,
  description: '',
  goal_ids: [] as string[],
})
const typeDetailVisible = ref(false)
const typeDetail = ref<OntologyEngTypeDetail | null>(null)
const typeDetailLoading = ref(false)
const typeGoalIds = ref<string[]>([])
const typeGoalSaving = ref(false)

const datatypeDialog = ref(false)
const datatypeSaving = ref(false)
const datatypeForm = reactive({
  name: '',
  kind: 'decimal',
  scope: 'project',
  description: '',
  max_length: 64,
  precision: 12,
  scale: 2,
  min: '0',
  max: '1000000',
  unit: '',
  display_format: '%Y-%m-%d',
  enum_id: '',
  true_label: '是',
  false_label: '否',
})

const enumDialog = ref(false)
const enumSaving = ref(false)
const enumForm = reactive({ name: '', scope: 'project', description: '' })
const enumItemForm = reactive({ label: '', key: '', sort_order: 0, enabled: true })
const enumItemSaving = ref(false)

const attrDialog = ref(false)
const attrSaving = ref(false)
const attrForm = reactive({
  name: '',
  code: '',
  description: '',
  ref_kind: 'business',
  platform_type: 'string',
  business_datatype_id: '',
})

const axiomDialog = ref(false)
const axiomSaving = ref(false)
const axiomForm = reactive({
  kind: 'subtype',
  level: 'error',
  subject_type_id: '',
  other_type_id: '',
  relation_id: '',
  description: '',
})

type DataRuleConditionDraft = {
  kind: string
  field_code: string
  enum_values: string
  range_op: string
  range_value: string
  range_value_type: string
  format_pattern: string
}

function emptyConditionDraft(): DataRuleConditionDraft {
  return {
    kind: 'required',
    field_code: '',
    enum_values: '',
    range_op: 'lte',
    range_value: '0',
    range_value_type: 'decimal',
    format_pattern: '%Y-%m-%d',
  }
}

const dataRuleDialog = ref(false)
const dataRuleSaving = ref(false)
const dataRuleForm = reactive({
  name: '',
  type_id: '',
  combinator: 'or',
  level: 'error',
  fail_message: '',
  description: '',
  conditions: [emptyConditionDraft()] as DataRuleConditionDraft[],
})

const relationDialog = ref(false)
const relationSaving = ref(false)
const relationForm = reactive({
  name: '',
  from_type_id: '',
  to_type_id: '',
  reversible: false,
  reverse_name: '',
  description: '',
  goal_ids: [] as string[],
})

const goalDialog = ref(false)
const goalSaving = ref(false)
const goalForm = reactive({
  question: '',
  question_source: '',
  business_scenario: '',
  priority: 'medium',
  acceptance_criteria: '',
})

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<OntologyEngGoalDetail | null>(null)
const detailTab = ref('types')
const linkTypeIds = ref<string[]>([])
const linkRelationIds = ref<string[]>([])
const verifyForm = reactive({ name: '', result: 'covered', note: '' })
const verifySaving = ref(false)

const currentProject = computed(() => projects.value.find((p) => p.id === projectId.value) ?? null)
const currentVersion = computed(() => versions.value.find((v) => v.id === versionId.value) ?? null)

async function loadProjects(): Promise<void> {
  projects.value = await listOntologyEngProjects()
  if (!projectId.value && projects.value.length) {
    projectId.value = projects.value[0].id
  } else if (projectId.value && !projects.value.some((p) => p.id === projectId.value)) {
    projectId.value = projects.value[0]?.id ?? ''
  }
}

async function loadVersions(): Promise<void> {
  if (!projectId.value) {
    versions.value = []
    versionId.value = ''
    return
  }
  versions.value = await listOntologyEngVersions(projectId.value)
  const current = versions.value.find((v) => v.is_current)
  if (current) {
    versionId.value = current.id
  } else if (!versions.value.some((v) => v.id === versionId.value)) {
    versionId.value = versions.value[0]?.id ?? ''
  }
}

async function loadTypes(): Promise<void> {
  if (!projectId.value || !versionId.value) {
    types.value = []
    return
  }
  types.value = await listOntologyEngTypes(projectId.value, versionId.value)
}

async function loadRelations(): Promise<void> {
  if (!projectId.value || !versionId.value) {
    relations.value = []
    return
  }
  relations.value = await listOntologyEngRelations(projectId.value, versionId.value)
}

async function loadGoals(): Promise<void> {
  if (!projectId.value || !versionId.value) {
    goals.value = []
    goalsTotal.value = 0
    return
  }
  const page = await listOntologyEngGoals(projectId.value, versionId.value, {
    page: goalsPage.value,
    size: goalsSize,
    priority: filterPriority.value || undefined,
    verify_status: filterStatus.value || undefined,
  })
  goals.value = page.items
  goalsTotal.value = page.total
}

async function loadActiveTerms(): Promise<void> {
  const page = await listTerminologyEntities({ page: 1, size: 200, status: 'active' })
  activeTerms.value = page.items
}

async function loadEnums(): Promise<void> {
  if (!projectId.value) {
    enums.value = []
    return
  }
  enums.value = await listOntologyEngEnums(projectId.value, true)
}

async function loadDatatypes(): Promise<void> {
  if (!projectId.value) {
    datatypes.value = []
    return
  }
  datatypes.value = await listOntologyEngBusinessDatatypes(projectId.value, true)
}

async function loadAxioms(): Promise<void> {
  if (!projectId.value || !versionId.value) {
    axioms.value = []
    return
  }
  axioms.value = await listOntologyEngAxioms(projectId.value, versionId.value)
}

async function loadDataRules(): Promise<void> {
  if (!projectId.value || !versionId.value) {
    dataRules.value = []
    return
  }
  dataRules.value = await listOntologyEngDataRules(projectId.value, versionId.value)
}

async function runQuality(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  qualityLoading.value = true
  try {
    qualityReport.value = await runOntologyEngQualityCheck(projectId.value, versionId.value)
  } finally {
    qualityLoading.value = false
  }
}

function qualityPercent(value: number): string {
  return `${Math.round(value * 100)}%`
}

function qualityStartedLabel(value: string | null): string {
  if (!value) return ''
  return new Date(value).toLocaleString()
}

function qualityRowClass(kind: string) {
  return ({ row }: { row: { id: string } }) =>
    qualityFocus.value?.kind === kind && qualityFocus.value.id === row.id ? 'quality-hit' : ''
}

function qualitySectionId(kind: string): string {
  if (kind === 'axiom') return 'ontology-eng-axioms'
  if (kind === 'goal') return 'ontology-eng-goals'
  if (kind === 'data_rule') return 'ontology-eng-data-rules'
  return 'ontology-eng-types'
}

function openQualityIssue(issue: OntologyEngQualityIssue): void {
  const lines = [issue.message]
  if (issue.target_kind === 'axiom') {
    const axiom = axioms.value.find((row) => row.id === issue.target_id)
    if (axiom) lines.push(axiom.kind, axiom.level, typeNameById(axiom.subject_type_id))
  } else if (issue.target_kind === 'goal') {
    const goal = goals.value.find((row) => row.id === issue.target_id)
    if (goal) lines.push(goal.question)
  } else if (issue.target_kind === 'data_rule') {
    const rule = dataRules.value.find((row) => row.id === issue.target_id)
    if (rule) lines.push(rule.name, rule.fail_message)
  } else {
    lines.push(typeNameById(issue.target_id))
  }
  qualityFocus.value = { kind: issue.target_kind, id: issue.target_id }
  qualityFocusLines.value = lines
  qualityFocusVisible.value = true
  document.getElementById(qualitySectionId(issue.target_kind))?.scrollIntoView({
    behavior: 'smooth',
    block: 'start',
  })
}

async function exportQuality(): Promise<void> {
  const report = qualityReport.value
  if (!projectId.value || !versionId.value || !report?.run_id) return
  const payload = await exportOntologyEngQualityRun(
    projectId.value,
    versionId.value,
    report.run_id,
  )
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `quality-${payload.run_id}.json`
  link.click()
  URL.revokeObjectURL(url)
}

async function loadAiTasks(): Promise<void> {
  if (!projectId.value || !versionId.value) {
    aiTasks.value = []
    return
  }
  aiTasks.value = await listOntologyEngAiTasks(projectId.value, versionId.value)
}

async function loadTypeAttrs(): Promise<void> {
  if (!selectedTypeId.value) {
    typeAttrs.value = []
    return
  }
  typeAttrs.value = await listOntologyEngTypeAttrs(selectedTypeId.value)
}

async function loadScoped(): Promise<void> {
  await Promise.all([
    loadTypes(),
    loadRelations(),
    loadGoals(),
    loadEnums(),
    loadDatatypes(),
    loadAxioms(),
    loadDataRules(),
    loadAiTasks(),
    loadActiveTerms(),
  ])
  if (selectedTypeId.value && !types.value.some((x) => x.id === selectedTypeId.value)) {
    selectedTypeId.value = ''
    typeAttrs.value = []
  } else if (selectedTypeId.value) {
    await loadTypeAttrs()
  }
}

async function reloadAll(): Promise<void> {
  loading.value = true
  try {
    await loadProjects()
    await loadVersions()
    await loadScoped()
  } finally {
    loading.value = false
  }
}

watch(projectId, async () => {
  qualityReport.value = null
  qualityFocus.value = null
  loading.value = true
  try {
    goalsPage.value = 1
    await loadVersions()
    await loadScoped()
  } finally {
    loading.value = false
  }
})

watch(versionId, async () => {
  qualityReport.value = null
  qualityFocus.value = null
  loading.value = true
  try {
    goalsPage.value = 1
    await loadScoped()
  } finally {
    loading.value = false
  }
})

watch([filterPriority, filterStatus], async () => {
  goalsPage.value = 1
  await loadGoals()
})

function openCreateProject(): void {
  projectEditing.value = null
  projectForm.name = ''
  projectForm.namespace = 'https://example.com/onto/'
  projectForm.description = ''
  projectDialog.value = true
}

function openEditProject(): void {
  const p = currentProject.value
  if (!p) return
  projectEditing.value = p
  projectForm.name = p.name
  projectForm.namespace = p.namespace
  projectForm.description = p.description ?? ''
  projectDialog.value = true
}

async function submitProject(): Promise<void> {
  if (!projectForm.name.trim()) {
    ElMessage.warning(t('ontologyEng.nameRequired'))
    return
  }
  if (!projectForm.namespace.trim()) {
    ElMessage.warning(t('ontologyEng.namespaceRequired'))
    return
  }
  projectSaving.value = true
  try {
    if (projectEditing.value) {
      await updateOntologyEngProject(projectEditing.value.id, {
        name: projectForm.name.trim(),
        namespace: projectForm.namespace.trim(),
        description: projectForm.description.trim() || null,
      })
    } else {
      const created = await createOntologyEngProject({
        name: projectForm.name.trim(),
        namespace: projectForm.namespace.trim(),
        description: projectForm.description.trim() || null,
      })
      projectId.value = created.id
    }
    projectDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await reloadAll()
  } finally {
    projectSaving.value = false
  }
}

async function removeProject(): Promise<void> {
  const p = currentProject.value
  if (!p) return
  await ElMessageBox.confirm(
    t('ontologyEng.deleteProjectConfirm', { name: p.name }),
    t('ontologyEng.deleteProject'),
    { type: 'warning' },
  )
  await deleteOntologyEngProject(p.id)
  projectId.value = ''
  ElMessage.success(t('ontologyEng.deleteOk'))
  await reloadAll()
}

function openCreateVersion(): void {
  versionForm.version_label = ''
  versionForm.base_version_id = currentVersion.value?.id ?? ''
  versionForm.description = ''
  versionForm.make_current = false
  versionDialog.value = true
}

async function submitVersion(): Promise<void> {
  if (!projectId.value) return
  if (!versionForm.version_label.trim()) {
    ElMessage.warning(t('ontologyEng.versionLabelRequired'))
    return
  }
  versionSaving.value = true
  try {
    const created = await createOntologyEngVersion(projectId.value, {
      version_label: versionForm.version_label.trim(),
      base_version_id: versionForm.base_version_id || null,
      description: versionForm.description.trim() || null,
      make_current: versionForm.make_current,
    })
    versionDialog.value = false
    versionId.value = created.id
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadProjects()
    await loadVersions()
    await loadScoped()
  } finally {
    versionSaving.value = false
  }
}

async function setCurrent(row: OntologyEngVersion): Promise<void> {
  await activateOntologyEngVersion(row.id)
  ElMessage.success(t('ontologyEng.activateOk'))
  await loadProjects()
  await loadVersions()
}

async function toggleEnabled(row: OntologyEngVersion): Promise<void> {
  if (row.is_current && row.enabled) {
    ElMessage.warning(t('ontologyEng.cannotDisableCurrent'))
    return
  }
  await updateOntologyEngVersion(row.id, { enabled: !row.enabled })
  ElMessage.success(t('ontologyEng.saveOk'))
  await loadVersions()
}

function openCreateType(parentId = ''): void {
  typeForm.term_id = ''
  typeForm.parent_id = parentId
  typeForm.color = '#336699'
  typeForm.display_order = types.value.length
  typeForm.description = ''
  typeForm.goal_ids = []
  void loadActiveTerms()
  void loadGoals()
  typeDialog.value = true
}

async function submitType(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  if (!typeForm.term_id) {
    ElMessage.warning(t('ontologyEng.typeTermRequired'))
    return
  }
  typeSaving.value = true
  try {
    await createOntologyEngType(projectId.value, versionId.value, {
      term_id: typeForm.term_id,
      parent_id: typeForm.parent_id || null,
      color: typeForm.color || null,
      display_order: typeForm.display_order,
      description: typeForm.description.trim() || null,
      goal_ids: typeForm.goal_ids,
    })
    typeDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadTypes()
    await loadGoals()
  } finally {
    typeSaving.value = false
  }
}

function typeParentName(row: OntologyEngType): string {
  if (!row.parent_id) return '—'
  return types.value.find((x) => x.id === row.parent_id)?.name ?? row.parent_id
}

async function openTypeDetail(row: OntologyEngType): Promise<void> {
  selectedTypeId.value = row.id
  typeDetailLoading.value = true
  typeDetailVisible.value = true
  try {
    typeDetail.value = await getOntologyEngType(row.id)
    typeGoalIds.value = typeDetail.value.goals.map((g) => g.id)
    typeAttrs.value = typeDetail.value.attrs
  } finally {
    typeDetailLoading.value = false
  }
}

async function saveTypeGoals(): Promise<void> {
  if (!typeDetail.value) return
  typeGoalSaving.value = true
  try {
    typeDetail.value = await linkOntologyEngTypeGoals(typeDetail.value.id, typeGoalIds.value)
    ElMessage.success(t('ontologyEng.saveOk'))
    if (detail.value) {
      detail.value = await getOntologyEngGoal(detail.value.id)
      linkTypeIds.value = detail.value.types.map((x) => x.id)
    }
  } finally {
    typeGoalSaving.value = false
  }
}

function openCreateDatatype(): void {
  datatypeForm.name = ''
  datatypeForm.kind = 'decimal'
  datatypeForm.scope = 'project'
  datatypeForm.description = ''
  datatypeForm.max_length = 64
  datatypeForm.precision = 12
  datatypeForm.scale = 2
  datatypeForm.min = '0'
  datatypeForm.max = '1000000'
  datatypeForm.unit = 'CNY'
  datatypeForm.display_format = '%Y-%m-%d'
  datatypeForm.enum_id = ''
  datatypeForm.true_label = '是'
  datatypeForm.false_label = '否'
  datatypeDialog.value = true
}

function buildDatatypeConfig(): Record<string, unknown> {
  const kind = datatypeForm.kind
  if (kind === 'text') return { max_length: datatypeForm.max_length }
  if (kind === 'integer') {
    return {
      unit: datatypeForm.unit || undefined,
      min: Number(datatypeForm.min),
      max: Number(datatypeForm.max),
    }
  }
  if (kind === 'decimal') {
    return {
      unit: datatypeForm.unit || undefined,
      min: Number(datatypeForm.min),
      max: Number(datatypeForm.max),
      precision: datatypeForm.precision,
      scale: datatypeForm.scale,
    }
  }
  if (kind === 'boolean') {
    return {
      true_label: datatypeForm.true_label,
      false_label: datatypeForm.false_label,
    }
  }
  if (kind === 'date') return { display_format: datatypeForm.display_format }
  return { enum_id: datatypeForm.enum_id }
}

async function submitDatatype(): Promise<void> {
  if (!projectId.value) return
  if (!datatypeForm.name.trim()) {
    ElMessage.warning(t('ontologyEng.nameRequired'))
    return
  }
  datatypeSaving.value = true
  try {
    await createOntologyEngBusinessDatatype(projectId.value, {
      name: datatypeForm.name.trim(),
      kind: datatypeForm.kind,
      scope: datatypeForm.scope as 'project' | 'global',
      config: buildDatatypeConfig(),
      description: datatypeForm.description.trim() || null,
    })
    datatypeDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadDatatypes()
  } finally {
    datatypeSaving.value = false
  }
}

function openCreateEnum(): void {
  enumForm.name = ''
  enumForm.scope = 'project'
  enumForm.description = ''
  enumDialog.value = true
}

async function submitEnum(): Promise<void> {
  if (!projectId.value) return
  if (!enumForm.name.trim()) {
    ElMessage.warning(t('ontologyEng.nameRequired'))
    return
  }
  enumSaving.value = true
  try {
    await createOntologyEngEnum(projectId.value, {
      name: enumForm.name.trim(),
      scope: enumForm.scope as 'project' | 'global',
      description: enumForm.description.trim() || null,
    })
    enumDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadEnums()
  } finally {
    enumSaving.value = false
  }
}

async function openEnumDetail(row: OntologyEngEnum): Promise<void> {
  enumDetail.value = await getOntologyEngEnum(row.id)
  enumItemForm.label = ''
  enumItemForm.key = ''
  enumItemForm.sort_order = enumDetail.value.items.length
  enumItemForm.enabled = true
  enumDetailVisible.value = true
}

async function submitEnumItem(): Promise<void> {
  if (!enumDetail.value) return
  if (!enumItemForm.label.trim() || !enumItemForm.key.trim()) return
  enumItemSaving.value = true
  try {
    await createOntologyEngEnumItem(enumDetail.value.id, {
      label: enumItemForm.label.trim(),
      key: enumItemForm.key.trim(),
      sort_order: enumItemForm.sort_order,
      enabled: enumItemForm.enabled,
    })
    enumDetail.value = await getOntologyEngEnum(enumDetail.value.id)
    enumItemForm.label = ''
    enumItemForm.key = ''
    enumItemForm.sort_order = enumDetail.value.items.length
    ElMessage.success(t('ontologyEng.saveOk'))
  } finally {
    enumItemSaving.value = false
  }
}

async function removeEnum(row: OntologyEngEnum): Promise<void> {
  await deleteOntologyEngEnum(row.id)
  ElMessage.success(t('ontologyEng.deleteOk'))
  await loadEnums()
}

async function selectType(row: OntologyEngType): Promise<void> {
  await openTypeDetail(row)
}

function openCreateAttr(): void {
  if (!selectedTypeId.value) return
  attrForm.name = ''
  attrForm.code = ''
  attrForm.description = ''
  attrForm.ref_kind = 'business'
  attrForm.platform_type = 'string'
  attrForm.business_datatype_id = datatypes.value[0]?.id ?? ''
  attrDialog.value = true
}

async function submitAttr(): Promise<void> {
  if (!selectedTypeId.value) return
  if (!attrForm.name.trim() || !attrForm.code.trim()) {
    ElMessage.warning(t('ontologyEng.nameRequired'))
    return
  }
  attrSaving.value = true
  try {
    await createOntologyEngTypeAttr(selectedTypeId.value, {
      name: attrForm.name.trim(),
      code: attrForm.code.trim(),
      description: attrForm.description.trim() || null,
      ref_kind: attrForm.ref_kind,
      platform_type: attrForm.ref_kind === 'platform' ? attrForm.platform_type : null,
      business_datatype_id: attrForm.ref_kind === 'business' ? attrForm.business_datatype_id : null,
    })
    attrDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadTypeAttrs()
  } finally {
    attrSaving.value = false
  }
}

function openCreateAxiom(): void {
  axiomForm.kind = 'subtype'
  axiomForm.level = 'error'
  axiomForm.subject_type_id = types.value[0]?.id ?? ''
  axiomForm.other_type_id = types.value[1]?.id ?? ''
  axiomForm.relation_id = relations.value[0]?.id ?? ''
  axiomForm.description = ''
  axiomDialog.value = true
}

function buildAxiomConfig(): Record<string, unknown> {
  if (axiomForm.kind === 'subtype') return { parent_type_id: axiomForm.other_type_id }
  if (axiomForm.kind === 'equivalent' || axiomForm.kind === 'disjoint') {
    return { other_type_id: axiomForm.other_type_id }
  }
  if (axiomForm.kind === 'domain_range') return { relation_id: axiomForm.relation_id }
  return {}
}

async function submitAxiom(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  if (!axiomForm.subject_type_id) {
    ElMessage.warning(t('ontologyEng.axiomSubject'))
    return
  }
  axiomSaving.value = true
  try {
    await createOntologyEngAxiom(projectId.value, versionId.value, {
      kind: axiomForm.kind,
      level: axiomForm.level,
      subject_type_id: axiomForm.subject_type_id,
      config: buildAxiomConfig(),
      description: axiomForm.description.trim() || null,
    })
    axiomDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadAxioms()
  } finally {
    axiomSaving.value = false
  }
}

function openCreateDataRule(): void {
  dataRuleForm.name = ''
  dataRuleForm.type_id = types.value[0]?.id ?? ''
  dataRuleForm.combinator = 'or'
  dataRuleForm.level = 'error'
  dataRuleForm.fail_message = ''
  dataRuleForm.description = ''
  dataRuleForm.conditions = [emptyConditionDraft()]
  dataRuleDialog.value = true
}

function addDataRuleCondition(): void {
  dataRuleForm.conditions.push(emptyConditionDraft())
}

function removeDataRuleCondition(idx: number): void {
  if (dataRuleForm.conditions.length <= 1) return
  dataRuleForm.conditions.splice(idx, 1)
}

function buildDataRuleConditionConfig(c: DataRuleConditionDraft): Record<string, unknown> {
  if (c.kind === 'enum') {
    const values = c.enum_values
      .split(/[,，\n]/)
      .map((x) => x.trim())
      .filter(Boolean)
    return { values }
  }
  if (c.kind === 'range') {
    return {
      op: c.range_op,
      value: c.range_value,
      value_type: c.range_value_type,
    }
  }
  if (c.kind === 'format') {
    return { pattern: c.format_pattern || '%Y-%m-%d' }
  }
  return {}
}

const aiTaskDialog = ref(false)
const aiTaskSaving = ref(false)
const aiTaskForm = reactive({ name: '', description: '' })
const aiUploadInput = ref<HTMLInputElement | null>(null)
const aiUploadTaskId = ref('')

function openCreateAiTask(): void {
  aiTaskForm.name = ''
  aiTaskForm.description = ''
  aiTaskDialog.value = true
}

async function submitAiTask(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  if (!aiTaskForm.name.trim()) {
    ElMessage.warning(t('ontologyEng.aiTaskName'))
    return
  }
  aiTaskSaving.value = true
  try {
    await createOntologyEngAiTask(projectId.value, versionId.value, {
      name: aiTaskForm.name.trim(),
      description: aiTaskForm.description.trim() || null,
    })
    aiTaskDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadAiTasks()
  } finally {
    aiTaskSaving.value = false
  }
}

function pickAiUpload(taskId: string): void {
  aiUploadTaskId.value = taskId
  aiUploadInput.value?.click()
}

async function onAiFileSelected(ev: Event): Promise<void> {
  const input = ev.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || !aiUploadTaskId.value) return
  await uploadOntologyEngAiTaskFile(aiUploadTaskId.value, file)
  ElMessage.success(t('ontologyEng.saveOk'))
  await loadAiTasks()
}

async function runAiParse(taskId: string): Promise<void> {
  const parsed = await parseOntologyEngAiTask(taskId)
  if (parsed.status === 'failed') {
    ElMessage.warning(parsed.fail_reason || t('ontologyEng.aiStatusFailed'))
  } else {
    ElMessage.success(t('ontologyEng.saveOk'))
  }
  await loadAiTasks()
}

const aiPipelineVisible = ref(false)
const aiPipelineLoading = ref(false)
const aiPipeline = ref<OntologyEngAiPipeline | null>(null)
const aiReviewTaskId = ref('')
const aiReviewTab = ref('process')
const aiSelectedIds = ref<string[]>([])
const aiSourceVisible = ref(false)
const aiSources = ref<OntologyEngAiEvidence[]>([])
const aiAdopting = ref(false)

const aiReviewTabs = [
  { kind: 'goal', label: 'ontologyEng.goals' },
  { kind: 'term', label: 'ontologyEng.aiTabTerms' },
  { kind: 'enum', label: 'ontologyEng.enums' },
  { kind: 'type', label: 'ontologyEng.types' },
  { kind: 'attribute', label: 'ontologyEng.aiTabAttrs' },
  { kind: 'relation', label: 'ontologyEng.relations' },
  { kind: 'axiom', label: 'ontologyEng.axioms' },
  { kind: 'data_rule', label: 'ontologyEng.dataRules' },
]

async function openAiPipeline(taskId: string): Promise<void> {
  aiReviewTaskId.value = taskId
  aiReviewTab.value = 'process'
  aiSelectedIds.value = []
  aiPipelineVisible.value = true
  aiPipelineLoading.value = true
  aiPipeline.value = null
  try {
    aiPipeline.value = await getOntologyEngAiPipeline(taskId)
  } finally {
    aiPipelineLoading.value = false
  }
}

function aiCandidates(kind: string): OntologyEngAiCandidate[] {
  return (aiPipeline.value?.candidates || []).filter((item) => item.kind === kind)
}

function aiAdoptLabel(status: string): string {
  if (status === 'adopted') return t('ontologyEng.aiAdopted')
  if (status === 'pending') return t('ontologyEng.aiAdoptPending')
  return status
}

function onAiSelection(rows: OntologyEngAiCandidate[]): void {
  aiSelectedIds.value = rows.map((item) => item.id)
}

function aiRowSelectable(row: OntologyEngAiCandidate): boolean {
  return row.adopt_status !== 'adopted'
}

async function showAiSource(candidateId: string): Promise<void> {
  if (!aiReviewTaskId.value) return
  aiSources.value = await listOntologyEngAiCandidateSources(aiReviewTaskId.value, candidateId)
  aiSourceVisible.value = true
}

async function adoptAi(ids: string[]): Promise<void> {
  if (!aiReviewTaskId.value || !ids.length) return
  aiAdopting.value = true
  try {
    await adoptOntologyEngAiCandidates(aiReviewTaskId.value, ids)
    ElMessage.success(t('ontologyEng.saveOk'))
    aiPipeline.value = await getOntologyEngAiPipeline(aiReviewTaskId.value)
    aiSelectedIds.value = []
    await loadScoped()
  } finally {
    aiAdopting.value = false
  }
}

function aiStatusLabel(status: string): string {
  if (status === 'succeeded') return t('ontologyEng.aiStatusSucceeded')
  if (status === 'failed') return t('ontologyEng.aiStatusFailed')
  if (status === 'pending') return t('ontologyEng.aiStatusPending')
  if (status === 'timeout') return t('ontologyEng.aiRoundTimeout')
  return status
}

function aiRoundTitle(round: OntologyEngAiRound): string {
  const titles: Record<string, string> = {
    goals_terms_enums: t('ontologyEng.aiRoundGoals'),
    type_skeleton: t('ontologyEng.aiRoundTypes'),
    attrs_relations: t('ontologyEng.aiRoundAttrs'),
    axioms_rules: t('ontologyEng.aiRoundAxioms'),
  }
  return titles[round.round_key] || round.round_key
}

function aiRoundCandidates(roundNo: number) {
  return (aiPipeline.value?.candidates || []).filter((item) => item.round_no === roundNo)
}

function formatDuration(ms: number): string {
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)}s`
  return `${ms}ms`
}

async function submitDataRule(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  if (!dataRuleForm.name.trim() || !dataRuleForm.type_id) {
    ElMessage.warning(t('ontologyEng.dataRuleName'))
    return
  }
  if (!dataRuleForm.fail_message.trim()) {
    ElMessage.warning(t('ontologyEng.dataRuleFailMessage'))
    return
  }
  if (dataRuleForm.conditions.some((c) => !c.field_code.trim())) {
    ElMessage.warning(t('ontologyEng.dataRuleField'))
    return
  }
  dataRuleSaving.value = true
  try {
    await createOntologyEngDataRule(projectId.value, versionId.value, {
      name: dataRuleForm.name.trim(),
      type_id: dataRuleForm.type_id,
      combinator: dataRuleForm.combinator,
      level: dataRuleForm.level,
      fail_message: dataRuleForm.fail_message.trim(),
      description: dataRuleForm.description.trim() || null,
      conditions: dataRuleForm.conditions.map((c, i) => ({
        kind: c.kind,
        field_code: c.field_code.trim(),
        config: buildDataRuleConditionConfig(c),
        sort_order: i,
      })),
    })
    dataRuleDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadDataRules()
  } finally {
    dataRuleSaving.value = false
  }
}

async function removeType(row: OntologyEngType): Promise<void> {
  await deleteOntologyEngType(row.id)
  ElMessage.success(t('ontologyEng.deleteOk'))
  await loadTypes()
  if (detail.value) {
    detail.value = await getOntologyEngGoal(detail.value.id)
    linkTypeIds.value = detail.value.types.map((x) => x.id)
  }
}

function openCreateRelation(): void {
  relationForm.name = ''
  relationForm.from_type_id = types.value[0]?.id ?? ''
  relationForm.to_type_id = types.value[1]?.id ?? types.value[0]?.id ?? ''
  relationForm.reversible = false
  relationForm.reverse_name = ''
  relationForm.description = ''
  relationForm.goal_ids = []
  void loadGoals()
  relationDialog.value = true
}

function typeNameById(id: string | null): string {
  if (!id) return '—'
  return types.value.find((x) => x.id === id)?.name ?? id
}

async function submitRelation(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  if (!relationForm.name.trim()) {
    ElMessage.warning(t('ontologyEng.relationNameRequired'))
    return
  }
  if (relationForm.reversible && !relationForm.reverse_name.trim()) {
    ElMessage.warning(t('ontologyEng.relationReverseName'))
    return
  }
  relationSaving.value = true
  try {
    await createOntologyEngRelation(projectId.value, versionId.value, {
      name: relationForm.name.trim(),
      from_type_id: relationForm.from_type_id || null,
      to_type_id: relationForm.to_type_id || null,
      reversible: relationForm.reversible,
      reverse_name: relationForm.reversible ? relationForm.reverse_name.trim() || null : null,
      description: relationForm.description.trim() || null,
      goal_ids: relationForm.goal_ids,
    })
    relationDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadRelations()
  } finally {
    relationSaving.value = false
  }
}

function openCreateGoal(): void {
  goalForm.question = ''
  goalForm.question_source = ''
  goalForm.business_scenario = ''
  goalForm.priority = 'medium'
  goalForm.acceptance_criteria = ''
  goalDialog.value = true
}

async function submitGoal(): Promise<void> {
  if (!projectId.value || !versionId.value) return
  if (!goalForm.question.trim()) {
    ElMessage.warning(t('ontologyEng.questionRequired'))
    return
  }
  goalSaving.value = true
  try {
    await createOntologyEngGoal(projectId.value, versionId.value, {
      question: goalForm.question.trim(),
      question_source: goalForm.question_source.trim() || null,
      business_scenario: goalForm.business_scenario.trim() || null,
      priority: goalForm.priority,
      acceptance_criteria: goalForm.acceptance_criteria.trim() || null,
    })
    goalDialog.value = false
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadGoals()
  } finally {
    goalSaving.value = false
  }
}

async function openGoalDetail(row: OntologyEngGoal): Promise<void> {
  detailVisible.value = true
  detailLoading.value = true
  detailTab.value = 'types'
  try {
    detail.value = await getOntologyEngGoal(row.id)
    linkTypeIds.value = detail.value.types.map((x) => x.id)
    linkRelationIds.value = detail.value.relations.map((x) => x.id)
    verifyForm.name = ''
    verifyForm.result = 'covered'
    verifyForm.note = ''
  } finally {
    detailLoading.value = false
  }
}

async function saveTypeLinks(): Promise<void> {
  if (!detail.value) return
  detail.value = await linkOntologyEngGoalTypes(detail.value.id, linkTypeIds.value)
  ElMessage.success(t('ontologyEng.saveOk'))
  await loadGoals()
}

async function saveRelationLinks(): Promise<void> {
  if (!detail.value) return
  detail.value = await linkOntologyEngGoalRelations(detail.value.id, linkRelationIds.value)
  ElMessage.success(t('ontologyEng.saveOk'))
  await loadGoals()
}

async function submitVerification(): Promise<void> {
  if (!detail.value) return
  if (!verifyForm.name.trim()) {
    ElMessage.warning(t('ontologyEng.verificationNameRequired'))
    return
  }
  verifySaving.value = true
  try {
    detail.value = await addOntologyEngGoalVerification(detail.value.id, {
      name: verifyForm.name.trim(),
      result: verifyForm.result,
      note: verifyForm.note.trim() || null,
    })
    verifyForm.name = ''
    verifyForm.note = ''
    ElMessage.success(t('ontologyEng.saveOk'))
    await loadGoals()
  } finally {
    verifySaving.value = false
  }
}

function versionLabelOf(id: string | null): string {
  if (!id) return '—'
  return versions.value.find((v) => v.id === id)?.version_label ?? id
}

function priorityLabel(value: string): string {
  if (value === 'high') return t('ontologyEng.priorityHigh')
  if (value === 'low') return t('ontologyEng.priorityLow')
  return t('ontologyEng.priorityMedium')
}

function statusLabel(value: string): string {
  if (value === 'covered') return t('ontologyEng.statusCovered')
  if (value === 'uncovered') return t('ontologyEng.statusUncovered')
  return t('ontologyEng.statusPending')
}

onMounted(() => {
  void reloadAll()
})
</script>

<template>
  <div class="page" v-loading="loading">
    <div class="page-header">
      <div>
        <div class="title">{{ t('ontologyEng.title') }}</div>
        <div class="hint">{{ t('ontologyEng.hint') }}</div>
      </div>
      <el-button type="primary" @click="openCreateProject">{{
        t('ontologyEng.createProject')
      }}</el-button>
    </div>

    <div class="toolbar">
      <el-select
        v-model="projectId"
        :placeholder="t('ontologyEng.selectProject')"
        filterable
        style="min-width: 240px"
      >
        <el-option v-for="p in projects" :key="p.id" :label="p.name" :value="p.id" />
      </el-select>
      <el-select
        v-model="versionId"
        :placeholder="t('ontologyEng.selectVersion')"
        filterable
        style="min-width: 160px"
        :disabled="!projectId"
      >
        <el-option
          v-for="v in versions"
          :key="v.id"
          :label="
            v.is_current ? `${v.version_label} (${t('ontologyEng.current')})` : v.version_label
          "
          :value="v.id"
          :disabled="!v.enabled && !v.is_current"
        />
      </el-select>
      <el-button :disabled="!currentProject" @click="openEditProject">{{
        t('ontologyEng.editProject')
      }}</el-button>
      <el-button :disabled="!currentProject" type="danger" plain @click="removeProject">
        {{ t('ontologyEng.deleteProject') }}
      </el-button>
    </div>

    <EmptyState
      v-if="!projects.length"
      :description="t('ontologyEng.emptyProjects')"
      :action-label="t('ontologyEng.createProject')"
      @action="openCreateProject"
    />

    <template v-else-if="currentProject">
      <el-card shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.versions') }}</span>
            <el-button type="primary" link @click="openCreateVersion">{{
              t('ontologyEng.createVersion')
            }}</el-button>
          </div>
        </template>
        <el-table :data="versions" size="small" empty-text="—">
          <el-table-column
            :label="t('ontologyEng.versionLabel')"
            prop="version_label"
            width="120"
          />
          <el-table-column :label="t('ontologyEng.baseVersion')" min-width="120">
            <template #default="{ row }">{{ versionLabelOf(row.base_version_id) }}</template>
          </el-table-column>
          <el-table-column
            :label="t('ontologyEng.description')"
            prop="description"
            min-width="160"
          />
          <el-table-column :label="t('ontologyEng.current')" width="90">
            <template #default="{ row }">
              <el-tag v-if="row.is_current" type="success" size="small">{{
                t('ontologyEng.current')
              }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column :label="t('ontologyEng.enabled')" width="100">
            <template #default="{ row }">
              <el-tag :type="row.enabled ? 'info' : 'danger'" size="small">
                {{ row.enabled ? t('ontologyEng.enabled') : t('ontologyEng.disabled') }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column width="220" align="right">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                :disabled="row.is_current || !row.enabled"
                @click="setCurrent(row as OntologyEngVersion)"
              >
                {{ t('ontologyEng.setCurrent') }}
              </el-button>
              <el-button link @click="toggleEnabled(row as OntologyEngVersion)">
                {{ row.enabled ? t('ontologyEng.disable') : t('ontologyEng.enable') }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card id="ontology-eng-goals" shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>
              {{ t('ontologyEng.goals') }}
              <span v-if="currentVersion" class="muted">
                · {{ currentProject.name }} / {{ currentVersion.version_label }}
              </span>
            </span>
            <el-button type="primary" link :disabled="!versionId" @click="openCreateGoal">
              {{ t('ontologyEng.createGoal') }}
            </el-button>
          </div>
        </template>
        <div class="toolbar filters">
          <el-select
            v-model="filterPriority"
            clearable
            :placeholder="t('ontologyEng.filterPriority')"
            style="width: 140px"
          >
            <el-option :label="t('ontologyEng.priorityHigh')" value="high" />
            <el-option :label="t('ontologyEng.priorityMedium')" value="medium" />
            <el-option :label="t('ontologyEng.priorityLow')" value="low" />
          </el-select>
          <el-select
            v-model="filterStatus"
            clearable
            :placeholder="t('ontologyEng.filterStatus')"
            style="width: 140px"
          >
            <el-option :label="t('ontologyEng.statusCovered')" value="covered" />
            <el-option :label="t('ontologyEng.statusPending')" value="pending" />
            <el-option :label="t('ontologyEng.statusUncovered')" value="uncovered" />
          </el-select>
        </div>
        <EmptyState v-if="!goals.length" :description="t('ontologyEng.emptyGoals')" />
        <template v-else>
          <el-table :data="goals" size="small" :row-class-name="qualityRowClass('goal')">
            <el-table-column :label="t('ontologyEng.question')" prop="question" min-width="220" />
            <el-table-column :label="t('ontologyEng.priority')" width="90">
              <template #default="{ row }">{{ priorityLabel(row.priority) }}</template>
            </el-table-column>
            <el-table-column :label="t('ontologyEng.verifyStatus')" width="110">
              <template #default="{ row }">{{ statusLabel(row.verify_status) }}</template>
            </el-table-column>
            <el-table-column
              :label="t('ontologyEng.businessScenario')"
              prop="business_scenario"
              min-width="140"
            />
            <el-table-column width="100" align="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openGoalDetail(row as OntologyEngGoal)">
                  {{ t('ontologyEng.goalDetail') }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <div class="pager">
            <el-pagination
              v-model:current-page="goalsPage"
              :page-size="goalsSize"
              :total="goalsTotal"
              layout="total, prev, pager, next"
              @current-change="loadGoals"
            />
          </div>
        </template>
      </el-card>

      <el-card id="ontology-eng-types" shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.types') }}</span>
            <el-button type="primary" link :disabled="!versionId" @click="openCreateType()">
              {{ t('ontologyEng.createType') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!types.length" :description="t('ontologyEng.emptyTypes')" />
        <el-table
          v-else
          :data="types"
          size="small"
          highlight-current-row
          :row-class-name="qualityRowClass('type')"
          @row-click="selectType"
        >
          <el-table-column :label="t('ontologyEng.typeName')" prop="name" min-width="140" />
          <el-table-column :label="t('ontologyEng.typeParent')" min-width="120">
            <template #default="{ row }">{{ typeParentName(row as OntologyEngType) }}</template>
          </el-table-column>
          <el-table-column :label="t('ontologyEng.typeColor')" width="90">
            <template #default="{ row }">
              <span
                v-if="(row as OntologyEngType).color"
                class="color-dot"
                :style="{ background: (row as OntologyEngType).color || undefined }"
              />
              <span v-else>—</span>
            </template>
          </el-table-column>
          <el-table-column :label="t('ontologyEng.typeOrder')" prop="display_order" width="90" />
          <el-table-column width="220" align="right">
            <template #default="{ row }">
              <el-button
                link
                type="primary"
                @click.stop="openCreateType((row as OntologyEngType).id)"
              >
                {{ t('ontologyEng.addChildType') }}
              </el-button>
              <el-button link type="primary" @click.stop="openTypeDetail(row as OntologyEngType)">
                {{ t('ontologyEng.typeDetail') }}
              </el-button>
              <el-button link type="danger" @click.stop="removeType(row as OntologyEngType)">
                {{ t('ontologyEng.deleteType') }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.datatypes') }}</span>
            <el-button type="primary" link :disabled="!projectId" @click="openCreateDatatype">
              {{ t('ontologyEng.createDatatype') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!datatypes.length" :description="t('ontologyEng.emptyDatatypes')" />
        <el-table v-else :data="datatypes" size="small">
          <el-table-column :label="t('ontologyEng.name')" prop="name" min-width="140" />
          <el-table-column :label="t('ontologyEng.datatypeKind')" prop="kind" width="100" />
          <el-table-column :label="t('ontologyEng.datatypeScope')" width="110">
            <template #default="{ row }">
              {{
                (row as OntologyEngBusinessDatatype).project_id
                  ? t('ontologyEng.scopeProject')
                  : t('ontologyEng.scopeGlobal')
              }}
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.enums') }}</span>
            <el-button type="primary" link :disabled="!projectId" @click="openCreateEnum">
              {{ t('ontologyEng.createEnum') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!enums.length" :description="t('ontologyEng.emptyEnums')" />
        <el-table v-else :data="enums" size="small">
          <el-table-column :label="t('ontologyEng.enumName')" prop="name" min-width="140" />
          <el-table-column :label="t('ontologyEng.datatypeScope')" width="110">
            <template #default="{ row }">
              {{
                (row as OntologyEngEnum).project_id
                  ? t('ontologyEng.scopeProject')
                  : t('ontologyEng.scopeGlobal')
              }}
            </template>
          </el-table-column>
          <el-table-column width="160" align="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEnumDetail(row as OntologyEngEnum)">
                {{ t('ontologyEng.enumItems') }}
              </el-button>
              <el-button link type="danger" @click="removeEnum(row as OntologyEngEnum)">
                {{ t('common.delete') }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card id="ontology-eng-axioms" shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.axioms') }}</span>
            <el-button type="primary" link :disabled="!versionId" @click="openCreateAxiom">
              {{ t('ontologyEng.createAxiom') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!axioms.length" :description="t('ontologyEng.emptyAxioms')" />
        <el-table v-else :data="axioms" size="small" :row-class-name="qualityRowClass('axiom')">
          <el-table-column :label="t('ontologyEng.axiomKind')" prop="kind" width="120" />
          <el-table-column :label="t('ontologyEng.axiomLevel')" prop="level" width="100" />
          <el-table-column :label="t('ontologyEng.axiomSubject')" min-width="120">
            <template #default="{ row }">
              {{ typeNameById((row as OntologyEngAxiom).subject_type_id) }}
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card id="ontology-eng-data-rules" shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.dataRules') }}</span>
            <el-button type="primary" link :disabled="!versionId" @click="openCreateDataRule">
              {{ t('ontologyEng.createDataRule') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!dataRules.length" :description="t('ontologyEng.emptyDataRules')" />
        <el-table
          v-else
          :data="dataRules"
          size="small"
          :row-class-name="qualityRowClass('data_rule')"
        >
          <el-table-column :label="t('ontologyEng.dataRuleName')" prop="name" min-width="120" />
          <el-table-column :label="t('ontologyEng.types')" min-width="100">
            <template #default="{ row }">
              {{ typeNameById((row as OntologyEngDataRule).type_id) }}
            </template>
          </el-table-column>
          <el-table-column
            :label="t('ontologyEng.dataRuleCombinator')"
            prop="combinator"
            width="90"
          />
          <el-table-column :label="t('ontologyEng.axiomLevel')" prop="level" width="90" />
          <el-table-column
            :label="t('ontologyEng.dataRuleFailMessage')"
            prop="fail_message"
            min-width="160"
          />
          <el-table-column :label="t('ontologyEng.dataRuleConditionKind')" min-width="140">
            <template #default="{ row }">
              {{
                (row as OntologyEngDataRule).conditions
                  .map((c) => `${c.kind}:${c.field_code}`)
                  .join(', ')
              }}
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.quality') }}</span>
            <el-button
              type="primary"
              link
              :disabled="!qualityReport"
              @click="exportQuality"
            >
              {{ t('ontologyEng.qualityExport') }}
            </el-button>
            <el-button
              type="primary"
              link
              :disabled="!versionId"
              :loading="qualityLoading"
              @click="runQuality"
            >
              {{ t('ontologyEng.qualityRun') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!qualityReport" :description="t('ontologyEng.qualityEmpty')" />
        <template v-else>
          <p class="hint">
            {{ t('ontologyEng.qualityPassRate') }} {{ qualityPercent(qualityReport.pass_rate) }}
            · {{ t('ontologyEng.qualityIssues') }} {{ qualityReport.issue_count }}
            · {{ t('ontologyEng.qualitySevere') }} {{ qualityReport.severe_count }}
            · {{ t('ontologyEng.qualityGeneral') }} {{ qualityReport.general_count }}
            · {{ t('ontologyEng.qualityCoverage') }}
            {{ qualityPercent(qualityReport.goal_coverage_rate) }}
            · {{ t('ontologyEng.qualityStarted') }}
            {{ qualityStartedLabel(qualityReport.started_at) }}
          </p>
          <el-table :data="qualityReport.issues" size="small">
            <el-table-column :label="t('ontologyEng.qualitySevere')" prop="severity" width="100" />
            <el-table-column :label="t('ontologyEng.qualityMessage')" prop="message" min-width="240" />
            <el-table-column width="100" align="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openQualityIssue(row as OntologyEngQualityIssue)">
                  {{ t('ontologyEng.qualityOpen') }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </template>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.aiTasks') }}</span>
            <el-button type="primary" link :disabled="!versionId" @click="openCreateAiTask">
              {{ t('ontologyEng.createAiTask') }}
            </el-button>
          </div>
        </template>
        <input
          ref="aiUploadInput"
          type="file"
          accept=".txt,.pdf,.html,.xlsx,.xls,.docx,.csv,.md,.ttl"
          style="display: none"
          @change="onAiFileSelected"
        />
        <EmptyState v-if="!aiTasks.length" :description="t('ontologyEng.emptyAiTasks')" />
        <el-table v-else :data="aiTasks" size="small">
          <el-table-column :label="t('ontologyEng.aiTaskName')" prop="name" min-width="120" />
          <el-table-column :label="t('ontologyEng.aiTaskStatus')" width="110">
            <template #default="{ row }">
              {{ aiStatusLabel((row as OntologyEngAiTask).status) }}
            </template>
          </el-table-column>
          <el-table-column :label="t('ontologyEng.aiTaskFile')" min-width="140">
            <template #default="{ row }">
              {{ (row as OntologyEngAiTask).file_name || '-' }}
            </template>
          </el-table-column>
          <el-table-column
            :label="t('ontologyEng.aiTaskCandidates')"
            prop="candidate_count"
            width="90"
          />
          <el-table-column :label="t('common.actions')" width="280">
            <template #default="{ row }">
              <el-button link type="primary" @click="pickAiUpload((row as OntologyEngAiTask).id)">
                {{ t('ontologyEng.aiTaskUpload') }}
              </el-button>
              <el-button link type="primary" @click="runAiParse((row as OntologyEngAiTask).id)">
                {{ t('ontologyEng.aiTaskParse') }}
              </el-button>
              <el-button link type="primary" @click="openAiPipeline((row as OntologyEngAiTask).id)">
                {{ t('ontologyEng.aiReview') }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-card>

      <el-card shadow="never" class="block">
        <template #header>
          <div class="card-head">
            <span>{{ t('ontologyEng.relations') }}</span>
            <el-button type="primary" link :disabled="!versionId" @click="openCreateRelation">
              {{ t('ontologyEng.createRelation') }}
            </el-button>
          </div>
        </template>
        <EmptyState v-if="!relations.length" :description="t('ontologyEng.emptyRelations')" />
        <el-table v-else :data="relations" size="small">
          <el-table-column :label="t('ontologyEng.relationName')" prop="name" min-width="120" />
          <el-table-column :label="t('ontologyEng.relationFrom')" min-width="100">
            <template #default="{ row }">
              {{ typeNameById((row as OntologyEngRelation).from_type_id) }}
            </template>
          </el-table-column>
          <el-table-column :label="t('ontologyEng.relationTo')" min-width="100">
            <template #default="{ row }">
              {{ typeNameById((row as OntologyEngRelation).to_type_id) }}
            </template>
          </el-table-column>
          <el-table-column :label="t('ontologyEng.relationReverseName')" min-width="120">
            <template #default="{ row }">
              {{ (row as OntologyEngRelation).reverse_name || '—' }}
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </template>

    <el-dialog
      v-model="projectDialog"
      :title="projectEditing ? t('ontologyEng.editProject') : t('ontologyEng.createProject')"
      width="480px"
    >
      <el-form label-width="96px">
        <el-form-item :label="t('ontologyEng.name')" required>
          <el-input v-model="projectForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.namespace')" required>
          <el-input v-model="projectForm.namespace" :placeholder="t('ontologyEng.namespaceHint')" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="projectForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="projectDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="projectSaving" @click="submitProject">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="versionDialog" :title="t('ontologyEng.createVersion')" width="480px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.versionLabel')" required>
          <el-input v-model="versionForm.version_label" placeholder="v1.1" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.baseVersion')">
          <el-select v-model="versionForm.base_version_id" clearable style="width: 100%">
            <el-option :label="t('ontologyEng.noBase')" value="" />
            <el-option v-for="v in versions" :key="v.id" :label="v.version_label" :value="v.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="versionForm.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.makeCurrent')">
          <el-switch v-model="versionForm.make_current" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="versionDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="versionSaving" @click="submitVersion">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="typeDialog" :title="t('ontologyEng.createType')" width="520px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.typeTerm')" required>
          <el-select
            v-model="typeForm.term_id"
            filterable
            style="width: 100%"
            :placeholder="t('ontologyEng.typeTermRequired')"
          >
            <el-option
              v-for="term in activeTerms"
              :key="term.id"
              :label="term.canonical_name"
              :value="term.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.typeParent')">
          <el-select v-model="typeForm.parent_id" clearable style="width: 100%">
            <el-option :label="t('ontologyEng.typeParentNone')" value="" />
            <el-option v-for="tp in types" :key="tp.id" :label="tp.name" :value="tp.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.typeColor')">
          <el-color-picker v-model="typeForm.color" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.typeOrder')">
          <el-input-number v-model="typeForm.display_order" :min="0" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.typeGoals')">
          <el-select v-model="typeForm.goal_ids" multiple filterable style="width: 100%">
            <el-option v-for="g in goals" :key="g.id" :label="g.question" :value="g.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="typeForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="typeDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="typeSaving" @click="submitType">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="typeDetailVisible" :title="t('ontologyEng.typeDetail')" size="520px">
      <div v-loading="typeDetailLoading">
        <template v-if="typeDetail">
          <h3>{{ typeDetail.name }}</h3>
          <p>
            {{ t('ontologyEng.typeParent') }}:
            {{ typeParentName(typeDetail) }}
          </p>
          <div class="card-head">
            <span>{{ t('ontologyEng.typeAttrs') }}</span>
            <el-button type="primary" link @click="openCreateAttr">
              {{ t('ontologyEng.createAttr') }}
            </el-button>
          </div>
          <EmptyState v-if="!typeAttrs.length" :description="t('ontologyEng.emptyAttrs')" />
          <el-table v-else :data="typeAttrs" size="small">
            <el-table-column :label="t('ontologyEng.attrName')" prop="name" />
            <el-table-column :label="t('ontologyEng.attrCode')" prop="code" width="120" />
            <el-table-column :label="t('ontologyEng.attrRefKind')" prop="ref_kind" width="120" />
          </el-table>
          <div class="card-head" style="margin-top: 16px">
            <span>{{ t('ontologyEng.typeGoals') }}</span>
          </div>
          <el-select v-model="typeGoalIds" multiple filterable style="width: 100%">
            <el-option v-for="g in goals" :key="g.id" :label="g.question" :value="g.id" />
          </el-select>
          <div style="margin-top: 8px">
            <el-button type="primary" :loading="typeGoalSaving" @click="saveTypeGoals">
              {{ t('ontologyEng.linkGoals') }}
            </el-button>
          </div>
        </template>
      </div>
    </el-drawer>

    <el-dialog v-model="datatypeDialog" :title="t('ontologyEng.createDatatype')" width="520px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.name')" required>
          <el-input v-model="datatypeForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.datatypeKind')">
          <el-select v-model="datatypeForm.kind" style="width: 100%">
            <el-option label="text" value="text" />
            <el-option label="integer" value="integer" />
            <el-option label="decimal" value="decimal" />
            <el-option label="boolean" value="boolean" />
            <el-option label="date" value="date" />
            <el-option label="enum" value="enum" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.datatypeScope')">
          <el-select v-model="datatypeForm.scope" style="width: 100%">
            <el-option :label="t('ontologyEng.scopeProject')" value="project" />
            <el-option :label="t('ontologyEng.scopeGlobal')" value="global" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="datatypeForm.kind === 'text'" label="max_length">
          <el-input-number v-model="datatypeForm.max_length" :min="1" />
        </el-form-item>
        <template v-if="datatypeForm.kind === 'integer' || datatypeForm.kind === 'decimal'">
          <el-form-item label="unit"><el-input v-model="datatypeForm.unit" /></el-form-item>
          <el-form-item label="min"><el-input v-model="datatypeForm.min" /></el-form-item>
          <el-form-item label="max"><el-input v-model="datatypeForm.max" /></el-form-item>
        </template>
        <template v-if="datatypeForm.kind === 'decimal'">
          <el-form-item label="precision">
            <el-input-number v-model="datatypeForm.precision" :min="1" />
          </el-form-item>
          <el-form-item label="scale">
            <el-input-number v-model="datatypeForm.scale" :min="0" />
          </el-form-item>
        </template>
        <template v-if="datatypeForm.kind === 'boolean'">
          <el-form-item label="true">
            <el-input v-model="datatypeForm.true_label" />
          </el-form-item>
          <el-form-item label="false">
            <el-input v-model="datatypeForm.false_label" />
          </el-form-item>
        </template>
        <el-form-item v-if="datatypeForm.kind === 'date'" label="format">
          <el-input v-model="datatypeForm.display_format" />
        </el-form-item>
        <el-form-item v-if="datatypeForm.kind === 'enum'" :label="t('ontologyEng.enums')">
          <el-select v-model="datatypeForm.enum_id" style="width: 100%">
            <el-option v-for="e in enums" :key="e.id" :label="e.name" :value="e.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="datatypeForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="datatypeDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="datatypeSaving" @click="submitDatatype">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="enumDialog" :title="t('ontologyEng.createEnum')" width="420px">
      <el-form label-width="96px">
        <el-form-item :label="t('ontologyEng.enumName')" required>
          <el-input v-model="enumForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.datatypeScope')">
          <el-select v-model="enumForm.scope" style="width: 100%">
            <el-option :label="t('ontologyEng.scopeProject')" value="project" />
            <el-option :label="t('ontologyEng.scopeGlobal')" value="global" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="enumForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="enumDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="enumSaving" @click="submitEnum">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="enumDetailVisible" :title="t('ontologyEng.enumItems')" size="480px">
      <template v-if="enumDetail">
        <p>{{ enumDetail.name }}</p>
        <el-table :data="enumDetail.items" size="small">
          <el-table-column :label="t('ontologyEng.enumLabel')" prop="label" />
          <el-table-column :label="t('ontologyEng.enumKey')" prop="key" width="100" />
          <el-table-column :label="t('ontologyEng.enabled')" width="80">
            <template #default="{ row }">{{ row.enabled ? '✓' : '—' }}</template>
          </el-table-column>
        </el-table>
        <h4>{{ t('ontologyEng.referencingDatatypes') }}</h4>
        <el-table :data="enumDetail.referencing_datatypes" size="small">
          <el-table-column prop="name" :label="t('ontologyEng.name')" />
          <el-table-column prop="kind" width="100" />
        </el-table>
        <el-form label-width="80px" class="enum-item-form">
          <el-form-item :label="t('ontologyEng.enumLabel')">
            <el-input v-model="enumItemForm.label" />
          </el-form-item>
          <el-form-item :label="t('ontologyEng.enumKey')">
            <el-input v-model="enumItemForm.key" />
          </el-form-item>
          <el-form-item :label="t('ontologyEng.enabled')">
            <el-switch v-model="enumItemForm.enabled" />
          </el-form-item>
          <el-button type="primary" :loading="enumItemSaving" @click="submitEnumItem">
            {{ t('ontologyEng.addEnumItem') }}
          </el-button>
        </el-form>
      </template>
    </el-drawer>

    <el-dialog v-model="attrDialog" :title="t('ontologyEng.createAttr')" width="480px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.attrName')" required>
          <el-input v-model="attrForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.attrCode')" required>
          <el-input v-model="attrForm.code" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.attrRefKind')">
          <el-select v-model="attrForm.ref_kind" style="width: 100%">
            <el-option :label="t('ontologyEng.attrPlatform')" value="platform" />
            <el-option :label="t('ontologyEng.attrBusiness')" value="business" />
          </el-select>
        </el-form-item>
        <el-form-item
          v-if="attrForm.ref_kind === 'platform'"
          :label="t('ontologyEng.attrPlatform')"
        >
          <el-select v-model="attrForm.platform_type" style="width: 100%">
            <el-option label="string" value="string" />
            <el-option label="integer" value="integer" />
            <el-option label="decimal" value="decimal" />
            <el-option label="boolean" value="boolean" />
            <el-option label="date" value="date" />
          </el-select>
        </el-form-item>
        <el-form-item v-else :label="t('ontologyEng.attrBusiness')">
          <el-select v-model="attrForm.business_datatype_id" style="width: 100%">
            <el-option v-for="dt in datatypes" :key="dt.id" :label="dt.name" :value="dt.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="attrForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="attrDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="attrSaving" @click="submitAttr">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="qualityFocusVisible" :title="t('ontologyEng.qualityOpen')" width="520px">
      <p class="hint">{{ t('ontologyEng.qualityReadonly') }}</p>
      <p v-for="(line, index) in qualityFocusLines" :key="index" class="detail-q">{{ line }}</p>
      <template #footer>
        <el-button @click="qualityFocusVisible = false">{{ t('common.close') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="axiomDialog" :title="t('ontologyEng.createAxiom')" width="520px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.axiomKind')">
          <el-select v-model="axiomForm.kind" style="width: 100%">
            <el-option :label="t('ontologyEng.kindSubtype')" value="subtype" />
            <el-option :label="t('ontologyEng.kindEquivalent')" value="equivalent" />
            <el-option :label="t('ontologyEng.kindDisjoint')" value="disjoint" />
            <el-option :label="t('ontologyEng.kindDomainRange')" value="domain_range" />
            <el-option :label="t('ontologyEng.kindAttrRange')" value="attr_range" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.axiomLevel')">
          <el-select v-model="axiomForm.level" style="width: 100%">
            <el-option :label="t('ontologyEng.levelHint')" value="hint" />
            <el-option :label="t('ontologyEng.levelWarning')" value="warning" />
            <el-option :label="t('ontologyEng.levelError')" value="error" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.axiomSubject')" required>
          <el-select v-model="axiomForm.subject_type_id" style="width: 100%">
            <el-option v-for="tp in types" :key="tp.id" :label="tp.name" :value="tp.id" />
          </el-select>
        </el-form-item>
        <el-form-item
          v-if="
            axiomForm.kind === 'subtype' ||
            axiomForm.kind === 'equivalent' ||
            axiomForm.kind === 'disjoint'
          "
          :label="
            axiomForm.kind === 'subtype' ? t('ontologyEng.typeParent') : t('ontologyEng.types')
          "
        >
          <el-select v-model="axiomForm.other_type_id" style="width: 100%">
            <el-option v-for="tp in types" :key="tp.id" :label="tp.name" :value="tp.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="axiomForm.kind === 'domain_range'" :label="t('ontologyEng.relations')">
          <el-select v-model="axiomForm.relation_id" style="width: 100%">
            <el-option v-for="r in relations" :key="r.id" :label="r.name" :value="r.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="axiomForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="axiomDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="axiomSaving" @click="submitAxiom">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-drawer v-model="aiPipelineVisible" :title="t('ontologyEng.aiReview')" size="760px">
      <div v-loading="aiPipelineLoading">
        <p v-if="aiPipeline?.task.fail_reason" class="hint">{{ aiPipeline.task.fail_reason }}</p>
        <el-tabs v-if="aiPipeline" v-model="aiReviewTab">
          <el-tab-pane :label="t('ontologyEng.aiTaskRounds')" name="process">
            <el-collapse>
              <el-collapse-item :title="t('ontologyEng.aiRoundEvidence')" name="evidence">
                <el-table :data="aiPipeline.evidence" size="small">
                  <el-table-column :label="t('ontologyEng.aiEvidenceRef')" prop="ref" width="70" />
                  <el-table-column
                    :label="t('ontologyEng.aiCandidateKind')"
                    prop="kind"
                    width="110"
                  />
                  <el-table-column :label="t('ontologyEng.aiRoundSummary')" min-width="220">
                    <template #default="{ row }">
                      <span class="ai-evidence-text">{{ row.text }}</span>
                    </template>
                  </el-table-column>
                </el-table>
              </el-collapse-item>
            </el-collapse>
            <el-collapse>
              <el-collapse-item
                v-for="round in aiPipeline.rounds"
                :key="round.round_no"
                :name="round.round_no"
              >
                <template #title>
                  {{ aiRoundTitle(round) }}
                  · {{ aiStatusLabel(round.status) }} · {{ round.model_name }} ·
                  {{ formatDuration(round.duration_ms) }}
                </template>
                <p>{{ round.summary }}</p>
                <el-collapse>
                  <el-collapse-item
                    :title="t('ontologyEng.aiRoundThinking')"
                    :name="`think-${round.round_no}`"
                  >
                    <pre class="ai-thinking">{{ round.thinking || '-' }}</pre>
                  </el-collapse-item>
                </el-collapse>
                <el-table :data="aiRoundCandidates(round.round_no)" size="small">
                  <el-table-column
                    :label="t('ontologyEng.aiCandidateKind')"
                    prop="kind"
                    width="120"
                  />
                  <el-table-column
                    :label="t('ontologyEng.aiCandidateName')"
                    prop="name"
                    min-width="140"
                  />
                  <el-table-column :label="t('ontologyEng.aiAdopt')" width="90">
                    <template #default="{ row }">{{ aiAdoptLabel(row.adopt_status) }}</template>
                  </el-table-column>
                  <el-table-column :label="t('ontologyEng.aiEvidenceRef')" min-width="100">
                    <template #default="{ row }">
                      {{ row.evidence_refs.join(', ') || '-' }}
                    </template>
                  </el-table-column>
                </el-table>
              </el-collapse-item>
            </el-collapse>
          </el-tab-pane>
          <el-tab-pane
            v-for="tab in aiReviewTabs"
            :key="tab.kind"
            :label="t(tab.label)"
            :name="tab.kind"
          >
            <div class="ai-adopt-bar">
              <el-button
                size="small"
                type="primary"
                :disabled="!aiSelectedIds.length"
                :loading="aiAdopting"
                @click="adoptAi(aiSelectedIds)"
              >
                {{ t('ontologyEng.aiAdoptBatch') }}
              </el-button>
            </div>
            <el-table
              :data="aiCandidates(tab.kind)"
              size="small"
              @selection-change="onAiSelection"
            >
              <el-table-column
                type="selection"
                width="42"
                :selectable="aiRowSelectable"
              />
              <el-table-column :label="t('ontologyEng.aiCandidateName')" prop="name" min-width="140" />
              <el-table-column :label="t('ontologyEng.aiTaskStatus')" width="90">
                <template #default="{ row }">{{ aiAdoptLabel(row.adopt_status) }}</template>
              </el-table-column>
              <el-table-column :label="t('ontologyEng.aiEvidenceRef')" min-width="90">
                <template #default="{ row }">
                  {{ row.evidence_refs.join(', ') || '-' }}
                </template>
              </el-table-column>
              <el-table-column :label="t('common.actions')" width="150">
                <template #default="{ row }">
                  <el-button link type="primary" @click="showAiSource(row.id)">
                    {{ t('ontologyEng.aiSource') }}
                  </el-button>
                  <el-button
                    link
                    type="primary"
                    :disabled="row.adopt_status === 'adopted'"
                    :loading="aiAdopting"
                    @click="adoptAi([row.id])"
                  >
                    {{ t('ontologyEng.aiAdopt') }}
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-drawer>

    <el-dialog v-model="aiSourceVisible" :title="t('ontologyEng.aiSource')" width="640px">
      <el-table :data="aiSources" size="small">
        <el-table-column :label="t('ontologyEng.aiEvidenceRef')" prop="ref" width="70" />
        <el-table-column :label="t('ontologyEng.aiCandidateKind')" prop="kind" width="100" />
        <el-table-column :label="t('ontologyEng.aiSourcePage')" width="70">
          <template #default="{ row }">{{ row.page ?? '-' }}</template>
        </el-table-column>
        <el-table-column :label="t('ontologyEng.aiSourceChapter')" min-width="120">
          <template #default="{ row }">{{ row.chapter || '-' }}</template>
        </el-table-column>
        <el-table-column :label="t('ontologyEng.aiSourceParagraph')" width="70">
          <template #default="{ row }">{{ row.paragraph_index ?? '-' }}</template>
        </el-table-column>
        <el-table-column :label="t('ontologyEng.aiRoundSummary')" min-width="220">
          <template #default="{ row }">
            <span class="ai-evidence-text">{{ row.text }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>

    <el-dialog v-model="aiTaskDialog" :title="t('ontologyEng.createAiTask')" width="480px">
      <el-form label-width="100px">
        <el-form-item :label="t('ontologyEng.aiTaskName')" required>
          <el-input v-model="aiTaskForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="aiTaskForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="aiTaskDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="aiTaskSaving" @click="submitAiTask">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="dataRuleDialog" :title="t('ontologyEng.createDataRule')" width="620px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.dataRuleName')" required>
          <el-input v-model="dataRuleForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.types')" required>
          <el-select v-model="dataRuleForm.type_id" style="width: 100%">
            <el-option v-for="tp in types" :key="tp.id" :label="tp.name" :value="tp.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.dataRuleCombinator')">
          <el-select v-model="dataRuleForm.combinator" style="width: 100%">
            <el-option :label="t('ontologyEng.combinatorOr')" value="or" />
            <el-option :label="t('ontologyEng.combinatorAnd')" value="and" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.axiomLevel')">
          <el-select v-model="dataRuleForm.level" style="width: 100%">
            <el-option :label="t('ontologyEng.levelHint')" value="hint" />
            <el-option :label="t('ontologyEng.levelWarning')" value="warning" />
            <el-option :label="t('ontologyEng.levelError')" value="error" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.dataRuleFailMessage')" required>
          <el-input v-model="dataRuleForm.fail_message" />
        </el-form-item>
        <div
          v-for="(cond, idx) in dataRuleForm.conditions"
          :key="idx"
          style="
            border: 1px solid var(--el-border-color);
            border-radius: 6px;
            padding: 12px;
            margin-bottom: 12px;
          "
        >
          <el-form-item :label="t('ontologyEng.dataRuleConditionKind')">
            <el-select v-model="cond.kind" style="width: 100%">
              <el-option :label="t('ontologyEng.condRequired')" value="required" />
              <el-option :label="t('ontologyEng.condEnum')" value="enum" />
              <el-option :label="t('ontologyEng.condRange')" value="range" />
              <el-option :label="t('ontologyEng.condFormat')" value="format" />
            </el-select>
          </el-form-item>
          <el-form-item :label="t('ontologyEng.dataRuleField')" required>
            <el-input v-model="cond.field_code" />
          </el-form-item>
          <el-form-item v-if="cond.kind === 'enum'" :label="t('ontologyEng.condEnum')">
            <el-input v-model="cond.enum_values" type="textarea" :rows="2" placeholder="a,b,c" />
          </el-form-item>
          <el-form-item v-if="cond.kind === 'range'" :label="t('ontologyEng.condRange')">
            <el-select v-model="cond.range_op" style="width: 120px; margin-right: 8px">
              <el-option label="gt" value="gt" />
              <el-option label="gte" value="gte" />
              <el-option label="lt" value="lt" />
              <el-option label="lte" value="lte" />
              <el-option label="eq" value="eq" />
              <el-option label="neq" value="neq" />
            </el-select>
            <el-input v-model="cond.range_value" style="width: 120px; margin-right: 8px" />
            <el-select v-model="cond.range_value_type" style="width: 120px">
              <el-option label="decimal" value="decimal" />
              <el-option label="integer" value="integer" />
            </el-select>
          </el-form-item>
          <el-form-item v-if="cond.kind === 'format'" :label="t('ontologyEng.condFormat')">
            <el-input v-model="cond.format_pattern" placeholder="%Y-%m-%d" />
          </el-form-item>
          <el-button
            v-if="dataRuleForm.conditions.length > 1"
            link
            type="danger"
            @click="removeDataRuleCondition(idx)"
          >
            {{ t('common.delete') }}
          </el-button>
        </div>
        <el-button link type="primary" @click="addDataRuleCondition">
          {{ t('ontologyEng.addCondition') }}
        </el-button>
        <el-form-item :label="t('ontologyEng.description')" style="margin-top: 12px">
          <el-input v-model="dataRuleForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dataRuleDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="dataRuleSaving" @click="submitDataRule">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="relationDialog" :title="t('ontologyEng.createRelation')" width="520px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.relationName')" required>
          <el-input v-model="relationForm.name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.relationFrom')">
          <el-select v-model="relationForm.from_type_id" style="width: 100%">
            <el-option v-for="tp in types" :key="tp.id" :label="tp.name" :value="tp.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.relationTo')">
          <el-select v-model="relationForm.to_type_id" style="width: 100%">
            <el-option v-for="tp in types" :key="tp.id" :label="tp.name" :value="tp.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.relationReversible')">
          <el-switch v-model="relationForm.reversible" />
        </el-form-item>
        <el-form-item
          v-if="relationForm.reversible"
          :label="t('ontologyEng.relationReverseName')"
          required
        >
          <el-input v-model="relationForm.reverse_name" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.typeGoals')">
          <el-select v-model="relationForm.goal_ids" multiple filterable style="width: 100%">
            <el-option v-for="g in goals" :key="g.id" :label="g.question" :value="g.id" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.description')">
          <el-input v-model="relationForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="relationDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="relationSaving" @click="submitRelation">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="goalDialog" :title="t('ontologyEng.createGoal')" width="520px">
      <el-form label-width="110px">
        <el-form-item :label="t('ontologyEng.question')" required>
          <el-input v-model="goalForm.question" maxlength="256" show-word-limit />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.questionSource')">
          <el-input v-model="goalForm.question_source" maxlength="256" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.businessScenario')">
          <el-input v-model="goalForm.business_scenario" maxlength="256" />
        </el-form-item>
        <el-form-item :label="t('ontologyEng.priority')">
          <el-select v-model="goalForm.priority" style="width: 100%">
            <el-option :label="t('ontologyEng.priorityHigh')" value="high" />
            <el-option :label="t('ontologyEng.priorityMedium')" value="medium" />
            <el-option :label="t('ontologyEng.priorityLow')" value="low" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('ontologyEng.acceptanceCriteria')">
          <el-input
            v-model="goalForm.acceptance_criteria"
            maxlength="256"
            type="textarea"
            :rows="2"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="goalDialog = false">{{ t('common.cancel') }}</el-button>
        <el-button type="primary" :loading="goalSaving" @click="submitGoal">
          {{ t('common.save') }}
        </el-button>
      </template>
    </el-dialog>

    <el-drawer
      v-model="detailVisible"
      :title="t('ontologyEng.goalDetail')"
      size="560px"
      destroy-on-close
    >
      <div v-loading="detailLoading" v-if="detail" class="detail">
        <p class="detail-q">{{ detail.question }}</p>
        <p class="muted">
          {{ priorityLabel(detail.priority) }} · {{ statusLabel(detail.verify_status) }}
        </p>
        <el-tabs v-model="detailTab">
          <el-tab-pane :label="t('ontologyEng.tabTypes')" name="types">
            <el-select v-model="linkTypeIds" multiple filterable style="width: 100%">
              <el-option v-for="x in types" :key="x.id" :label="x.name" :value="x.id" />
            </el-select>
            <div class="detail-actions">
              <el-button type="primary" size="small" @click="saveTypeLinks">
                {{ t('ontologyEng.linkTypes') }}
              </el-button>
            </div>
            <el-table :data="detail.types" size="small" class="mt">
              <el-table-column :label="t('ontologyEng.typeName')" prop="name" />
            </el-table>
          </el-tab-pane>
          <el-tab-pane :label="t('ontologyEng.tabRelations')" name="relations">
            <el-select v-model="linkRelationIds" multiple filterable style="width: 100%">
              <el-option v-for="x in relations" :key="x.id" :label="x.name" :value="x.id" />
            </el-select>
            <div class="detail-actions">
              <el-button type="primary" size="small" @click="saveRelationLinks">
                {{ t('ontologyEng.linkRelations') }}
              </el-button>
            </div>
            <el-table :data="detail.relations" size="small" class="mt">
              <el-table-column :label="t('ontologyEng.relationName')" prop="name" />
            </el-table>
          </el-tab-pane>
          <el-tab-pane :label="t('ontologyEng.tabVerifications')" name="verifications">
            <el-form label-width="96px" class="verify-form">
              <el-form-item :label="t('ontologyEng.verificationName')" required>
                <el-input v-model="verifyForm.name" />
              </el-form-item>
              <el-form-item :label="t('ontologyEng.verificationResult')">
                <el-select v-model="verifyForm.result" style="width: 100%">
                  <el-option :label="t('ontologyEng.statusCovered')" value="covered" />
                  <el-option :label="t('ontologyEng.statusUncovered')" value="uncovered" />
                </el-select>
              </el-form-item>
              <el-form-item :label="t('ontologyEng.verificationNote')">
                <el-input v-model="verifyForm.note" type="textarea" :rows="2" />
              </el-form-item>
              <el-button type="primary" :loading="verifySaving" @click="submitVerification">
                {{ t('ontologyEng.addVerification') }}
              </el-button>
            </el-form>
            <EmptyState
              v-if="!detail.verifications.length"
              :description="t('ontologyEng.emptyVerifications')"
            />
            <el-table v-else :data="detail.verifications" size="small" class="mt">
              <el-table-column
                :label="t('ontologyEng.verificationName')"
                prop="name"
                min-width="120"
              />
              <el-table-column :label="t('ontologyEng.verificationResult')" width="100">
                <template #default="{ row }">{{ statusLabel(row.result) }}</template>
              </el-table-column>
              <el-table-column
                :label="t('ontologyEng.verificationNote')"
                prop="note"
                min-width="140"
              />
            </el-table>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}
.title {
  font-size: 18px;
  font-weight: 600;
}
.hint {
  margin-top: 4px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
  max-width: 720px;
}
.toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.filters {
  margin-bottom: 12px;
}
.block {
  border: 1px solid var(--el-border-color-lighter);
}
.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.ai-thinking {
  white-space: pre-wrap;
  margin: 0;
  font-family: inherit;
  line-height: 1.5;
}
.ai-evidence-text {
  white-space: pre-wrap;
}
.ai-adopt-bar {
  margin-bottom: 8px;
}
.muted {
  color: var(--el-text-color-secondary);
  font-weight: 400;
  font-size: 13px;
}
.enum-item-form {
  margin-top: 16px;
}
.color-dot {
  display: inline-block;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  vertical-align: middle;
  border: 1px solid var(--el-border-color);
}
.pager {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}
.detail-q {
  font-size: 15px;
  font-weight: 600;
  margin: 0 0 4px;
}
:deep(tr.quality-hit td) {
  background: var(--el-color-warning-light-9);
}
.detail-actions {
  margin-top: 10px;
}
.mt {
  margin-top: 12px;
}
.verify-form {
  margin-bottom: 8px;
}
</style>
