export interface ApiErrorBody {
  code: string
  message: string
  detail: unknown
  trace_id: string | null
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  size: number
}

export interface PageParams {
  page?: number
  size?: number
}

export type DependencyState = 'up' | 'down'

export interface DependencyStatus {
  status: DependencyState
  required: boolean
  /** Omitted unless the request carries the metrics token. */
  latency_ms?: number
  error?: string | null
}

export interface ReadinessResponse {
  status: 'ready' | 'degraded' | 'not_ready'
  checks: Record<string, DependencyStatus>
}

export interface HealthResponse {
  status: 'ok'
  app: string
  env: string
}

// ---- identity (mirrors backend app/schemas/identity.py) --------------------

export interface Organization {
  id: string
  code: string
  name: string
  status: string
  created_at: string
}

export type DirectorySourceType = 'wecom' | 'dingtalk' | 'weaver' | 'excel'
/** 'local' = maintained on this platform; otherwise owned by a directory source. */
export type RecordSource = 'local' | 'keycloak' | DirectorySourceType

export interface Department {
  id: string
  parent_id: string | null
  name: string
  sort_order: number
  source: RecordSource
  external_id: string | null
  status: 'active' | 'archived'
  path_name: string | null
}

export interface DepartmentNode extends Department {
  children: DepartmentNode[]
}

export interface DepartmentCreate {
  name: string
  parent_id?: string | null
  sort_order?: number
}

export type DepartmentUpdate = Partial<DepartmentCreate>

export interface RoleBrief {
  id: string
  code: string
  name: string
}

export interface GroupBrief {
  id: string
  name: string
}

export interface UserDepartmentBrief {
  id: string
  name: string
  path_name: string
  is_primary: boolean
}

export interface UserIdentityBrief {
  provider: string
  external_id: string
}

export interface User {
  id: string
  username: string
  email: string | null
  display_name: string | null
  department_id: string | null
  employee_no: string | null
  mobile: string | null
  job_title: string | null
  source: RecordSource
  is_active: boolean
  keycloak_bound: boolean
  last_login_at: string | null
  created_at: string
  departments: UserDepartmentBrief[]
}

export interface UserDetail extends User {
  roles: RoleBrief[]
  groups: GroupBrief[]
  identities: UserIdentityBrief[]
}

export interface UserCreate {
  username: string
  email?: string | null
  display_name?: string | null
  department_id?: string | null
  department_ids?: string[]
  employee_no?: string | null
  mobile?: string | null
  job_title?: string | null
}

export interface UserUpdate {
  email?: string | null
  display_name?: string | null
  department_id?: string | null
  department_ids?: string[]
  employee_no?: string | null
  mobile?: string | null
  job_title?: string | null
  is_active?: boolean
}

export interface PasswordLoginOut {
  username: string
  created: boolean
  temporary_password: string
}

export interface UserQuery extends PageParams {
  keyword?: string
  department_id?: string
  include_sub_departments?: boolean
  group_id?: string
  is_active?: boolean
}

export interface Group {
  id: string
  name: string
  description: string | null
  source: 'local' | 'keycloak'
  member_count: number
}

export interface GroupCreate {
  name: string
  description?: string | null
}

export type GroupUpdate = Partial<GroupCreate>

export interface Permission {
  code: string
  name: string
}

export interface Role {
  id: string
  code: string
  name: string
  description: string | null
  is_system: boolean
  /** Granted automatically to users created by directory sync or first login. */
  is_default: boolean
  permissions: string[]
}

export interface RoleCreate {
  code: string
  name: string
  description?: string | null
}

export type RoleUpdate = Partial<Omit<RoleCreate, 'code'>> & { is_default?: boolean }

export interface RoleBulkAssign {
  action: 'grant' | 'revoke'
  department_ids: string[]
  group_ids: string[]
  include_inactive: boolean
  dry_run: boolean
}

export interface RoleBulkResult {
  matched: number
  changed: number
  unchanged: number
  skipped: number
  dry_run: boolean
}

export interface MeResponse {
  id: string
  username: string
  display_name: string | null
  email: string | null
  employee_no?: string | null
  org: Organization
  department: Department | null
  roles: RoleBrief[]
  groups: GroupBrief[]
  permissions: string[]
  is_platform_admin: boolean
}

// ---- audit ------------------------------------------------------------------

export interface AuditDiffEntry {
  before: unknown
  after: unknown
}

export interface AuditLog {
  id: string
  actor_id: string | null
  actor_name: string | null
  action: string
  resource_type: string | null
  resource_id: string | null
  before: Record<string, unknown> | null
  after: Record<string, unknown> | null
  diff: Record<string, AuditDiffEntry> | null
  ip: string | null
  user_agent: string | null
  trace_id: string | null
  method: string | null
  path: string | null
  status_code: number | null
  created_at: string
}

// ---- knowledge (mirrors backend app/schemas/knowledge.py) ---------------------

export type KbVisibility = 'org' | 'restricted'
export type AclPermission = 'read' | 'edit' | 'manage'
export type AclEffect = 'allow' | 'deny'
export type PrincipalType = 'user' | 'group' | 'role' | 'dept'
export type DocumentStatus = 'uploaded' | 'parsing' | 'parsed' | 'indexing' | 'indexed' | 'failed'
export type ChunkType = 'text' | 'table' | 'title'

export interface AclEntry {
  principal_type: PrincipalType
  principal_id: string
  permission: AclPermission
  effect?: AclEffect
}

export interface AclEntryOut extends AclEntry {
  principal_name: string | null
  /** Users only: "username · employee no." */
  principal_detail?: string | null
  principal_active?: boolean
}

export interface KbAcl {
  visibility: KbVisibility
  entries: AclEntryOut[]
}

export interface KbAclUpdate {
  visibility: KbVisibility
  entries: AclEntry[]
}

export interface DocumentAcl {
  inherit: boolean
  kb_visibility: KbVisibility
  kb_entries: AclEntryOut[]
  entries: AclEntryOut[]
}

export interface DocumentAclUpdate {
  inherit: boolean
  entries: AclEntry[]
}

/** Document protection: watermark, copy protection, lowest permission that may download. */
export interface Protection {
  watermark: boolean
  copy_protect: boolean
  download_permission: AclPermission
}

export interface KnowledgeBase extends Protection {
  id: string
  name: string
  description: string | null
  visibility: KbVisibility
  /** Default periodic review of its documents in days; null = none. */
  review_interval_days: number | null
  created_by: string | null
  created_at: string
  updated_at: string
  document_count: number
  my_permission: AclPermission | null
}

export interface KnowledgeBaseCreate extends Partial<Protection> {
  name: string
  description?: string | null
  visibility?: KbVisibility
  review_interval_days?: number | null
}

export interface KnowledgeBaseUpdate extends Partial<Protection> {
  name?: string
  description?: string | null
  review_interval_days?: number | null
}

export type ReviewState = 'none' | 'ok' | 'due_soon' | 'overdue'
export type DocumentLifecycle =
  | 'draft'
  | 'in_review'
  | 'published'
  | 'retired'
  | 'archived'
export type DocumentClassification = 'internal' | 'confidential' | 'restricted' | 'secret'
export type DocumentLifecycleAction =
  | 'submit'
  | 'approve'
  | 'reject'
  | 'retire'
  | 'archive'
  | 'reopen'

export interface KbDocument {
  id: string
  kb_id: string
  title: string
  filename: string
  mime_type: string
  size_bytes: number
  sha256: string
  version: number
  status: DocumentStatus
  /** Business publication lifecycle (independent of ingest status). */
  lifecycle_status: DocumentLifecycle
  classification: DocumentClassification
  error_message: string | null
  tags: string[]
  metadata: Record<string, unknown>
  effective_from: string | null
  effective_to: string | null
  acl_inherit: boolean
  chunk_count: number | null
  parsed_at: string | null
  chunked_at: string | null
  created_by: string | null
  created_at: string
  updated_at: string
  my_permission: AclPermission | null
  /** The document's own protection settings; null = as the knowledge base. */
  watermark: boolean | null
  copy_protect: boolean | null
  download_permission: AclPermission | null
  /** Effective protection (knowledge base + document). */
  protection: Protection
  can_download: boolean
  /** Responsible person; reminders fall back to the uploader. */
  owner_id: string | null
  owner_name: string | null
  /** Own review interval: null = as the knowledge base, 0 = never. */
  review_interval_days: number | null
  /** Effective interval in days, null = no periodic review. */
  review_interval: number | null
  reviewed_at: string | null
  reviewed_by: string | null
  review_due_at: string | null
  review_state: ReviewState
}

export interface DocumentVersion {
  version: number
  filename: string
  mime_type: string
  size_bytes: number
  sha256: string
  /** Set when this version was created by restoring an older one. */
  restored_from: number | null
  created_by: string | null
  created_by_name: string | null
  created_at: string
}

export type SavedResourceType = 'document' | 'kb'

/** A favorite or recently viewed item the caller can still read. */
export interface SavedItem {
  resource_type: SavedResourceType
  resource_id: string
  title: string
  kb_id: string
  kb_name: string
  filename: string | null
  link: string
  at: string
}

export interface CommentMention {
  id: string
  name: string
}

export interface DocComment {
  id: string
  parent_id: string | null
  author_id: string
  author_name: string
  body: string
  mentions: CommentMention[]
  document_version: number
  created_at: string
  edited: boolean
  resolved_at: string | null
  resolved_by_name: string | null
  deleted: boolean
  can_edit: boolean
  can_delete: boolean
  can_resolve: boolean
  replies: DocComment[]
}

export interface DocumentContent {
  version: number
  filename: string
  mime_type: string
  content: string
}

export interface VersionText {
  version: number
  /** false: the version was never parsed (or its parse result is gone). */
  available: boolean
  lines: string[]
  truncated: boolean
}

export interface DiffLine {
  op: 'equal' | 'add' | 'del'
  text: string
  old_no: number | null
  new_no: number | null
}

export interface VersionCompare {
  base: DocumentVersion
  target: DocumentVersion
  available: boolean
  same_file: boolean
  added: number
  removed: number
  hunks: DiffLine[][]
  truncated: boolean
}

export interface DocumentDetail extends KbDocument {
  kb_name: string
  kb_review_interval_days: number | null
  versions: DocumentVersion[]
}

export interface DocumentUpdate {
  title?: string
  tags?: string[]
  metadata?: Record<string, unknown>
  effective_from?: string | null
  effective_to?: string | null
  classification?: DocumentClassification | null
  watermark?: boolean | null
  copy_protect?: boolean | null
  download_permission?: AclPermission | null
  owner_id?: string | null
  review_interval_days?: number | null
}

export interface DocumentLifecycleIn {
  action: DocumentLifecycleAction
  reason?: string | null
}

export interface DocumentQuery extends PageParams {
  status?: DocumentStatus
  keyword?: string
  /** attention = due soon or overdue. */
  review?: 'due_soon' | 'overdue' | 'attention'
  /** Only documents I am responsible for. */
  mine?: boolean
  /** Documents that expected page/slide rasters but have none or an extract error. */
  missing_page_images?: boolean
}

export interface UploadInit {
  filename: string
  size_bytes: number
  mime_type?: string | null
  sha256: string
}

export interface UploadInitResult {
  duplicate: boolean
  document: KbDocument | null
  ticket: string | null
  upload_url: string | null
  method: string
  expires_in: number | null
}

export interface UploadResult {
  document: KbDocument
  duplicate: boolean
  new_version: boolean
}

export interface Chunk {
  id: string
  document_version: number
  parent_id: string | null
  level: number
  seq: number
  heading_path: string[]
  content: string
  token_count: number
  page_start: number | null
  page_end: number | null
  sheet_name: string | null
  slide_number: number | null
  chunk_type: ChunkType
}

export interface PagePreview {
  index: number
  url: string
  width: number | null
  height: number | null
}

export interface Preview {
  /** file: original inline (`url`); pages: page images only; none: text only. */
  mode: 'file' | 'pages' | 'none'
  url: string | null
  filename: string
  mime_type: string
  expires_in: number
  pages: PagePreview[]
}

export interface PrincipalOption {
  type: PrincipalType
  id: string
  name: string
  description: string | null
}

export interface DirectoryDepartment {
  id: string
  name: string
  path_name: string | null
  children: DirectoryDepartment[]
}

export interface AuditQuery extends PageParams {
  actor_id?: string
  action?: string
  resource_type?: string
  resource_id?: string
  trace_id?: string
  start?: string
  end?: string
}

// ---- indexing -----------------------------------------------------------------

export type OutboxStatus = 'pending' | 'processing' | 'done' | 'dead'

export interface OutboxEvent {
  id: string
  aggregate_type: string
  aggregate_id: string
  event_type: string
  payload: Record<string, unknown>
  status: OutboxStatus
  retry_count: number
  last_error: string | null
  created_at: string
  processed_at: string | null
  next_attempt_at: string | null
  locked_until: string | null
}

export type OutboxStats = Record<OutboxStatus, number>

export interface OutboxQuery extends PageParams {
  status?: OutboxStatus
  event_type?: string
}

export interface RetryResult {
  count: number
}

export type GenerationStatus = 'building' | 'active' | 'retired' | 'failed'

export interface IndexGeneration {
  version: number
  qdrant_collection: string
  opensearch_index: string
  embedding_model: string
  embedding_dim: number
  status: GenerationStatus
  stats: Record<string, unknown>
  error: string | null
  created_at: string
  activated_at: string | null
  retired_at: string | null
}

export interface BackendDiff {
  count: number
  missing_count: number
  extra_count: number
  missing: string[]
  extra: string[]
}

export interface ConsistencyReport {
  kb_id: string
  generation: number
  checked_at: string
  consistent: boolean
  pg_count: number
  qdrant: BackendDiff
  opensearch: BackendDiff
  reindex_documents: string[]
  skipped_documents: number
}

export interface RepairQueued {
  queued: boolean
  kb_id: string
}

// ---- search / retrieval ----------------------------------------------------------------

export type SearchRoute = 'dense' | 'sparse' | 'graph'

export interface SearchQuery {
  q: string
  kb_ids?: string[]
  tags?: string[]
  doc_types?: string[]
  date_from?: string
  /** Exclusive upper bound. */
  date_to?: string
  top_k?: number
  profile_id?: string
  debug?: boolean
}

export interface SearchDocument {
  id: string
  title: string
  filename: string
  kb_id: string
  kb_name: string
  version: number
  doc_type: string
  tags: string[]
  updated_at: string
}

export interface StageScores {
  dense: number | null
  bm25: number | null
  graph: number | null
  rrf: number
  rerank: number | null
}

export interface StageRanks {
  dense: number | null
  bm25: number | null
  graph: number | null
  rrf: number
  rerank: number | null
}

export interface SearchHit {
  rank: number
  chunk_id: string
  content: string
  /** HTML-escaped, matched terms wrapped in <em>. */
  snippet: string
  highlights: string[]
  title_html: string
  heading_path: string[]
  chunk_type: ChunkType
  page_start: number | null
  page_end: number | null
  sheet_name: string | null
  slide_number: number | null
  /** A published knowledge object entry (document.id = KO id). */
  is_ko: boolean
  document: SearchDocument
  scores: StageScores
  ranks: StageRanks
}

export interface AppliedFilters {
  kbs: { id: string; name: string }[]
  unresolved_kbs: string[]
  tags: string[]
  doc_types: string[]
  date_from: string | null
  date_to: string | null
}

export interface SearchDebug {
  config: RetrievalConfig
  stages: Record<string, unknown>
  timings: Record<string, number>
}

export interface SearchResponse {
  query: string
  normalized_query: string
  exact_terms: string[]
  ignored_operators: string[]
  filters: AppliedFilters
  items: SearchHit[]
  total: number
  took_ms: number
  trace_id: string | null
  profile: { id: string | null; name: string }
  degraded: string[]
  cache_hit: boolean
  debug: SearchDebug | null
}

export interface SearchOptions {
  doc_types: string[]
  tags: string[]
  can_debug: boolean
}

export interface RetrievalConfig {
  dense: {
    enabled: boolean
    top_k: number
    query_instruction: string
    hnsw_ef: number | null
    score_threshold: number | null
    timeout_seconds: number
  }
  sparse: {
    enabled: boolean
    top_k: number
    field_boosts: Record<string, number>
    phrase_boost: number
    minimum_should_match: string | null
    fragment_size: number
    timeout_seconds: number
  }
  graph: {
    enabled: boolean
    top_k: number
    max_hops: number
    relation_types: string[]
    timeout_seconds: number
  }
  fusion: { k: number; weights: Partial<Record<SearchRoute, number>> }
  rerank: {
    enabled: boolean
    top_n: number
    batch_size: number
    concurrency: number
    timeout_seconds: number
    max_chars: number
  }
  cache: { embedding_ttl_seconds: number; result_ttl_seconds: number }
  top_k: number
}

export interface RetrievalProfile {
  id: string | null
  name: string
  description: string | null
  config: RetrievalConfig
  is_active: boolean
  builtin: boolean
  created_at: string | null
  updated_at: string | null
}

export interface RetrievalProfileCreate {
  name: string
  description?: string | null
  config?: RetrievalConfig
}

export type RetrievalProfileUpdate = Partial<RetrievalProfileCreate>

export interface RetrievalTraceSummary {
  id: string
  user_id: string | null
  query: string
  profile_name: string
  generation: number | null
  cache_hit: boolean
  degraded: string[]
  result_count: number
  total_ms: number
  truncated: boolean
  created_at: string
}

export interface RetrievalTrace extends RetrievalTraceSummary {
  normalized_query: string
  filters: Record<string, unknown>
  profile_id: string | null
  config: Record<string, unknown>
  principals_hash: string
  timings: Record<string, number>
  stages: Record<string, unknown>
}

export interface RetrievalTraceQuery extends PageParams {
  user_id?: string
  keyword?: string
  degraded_only?: boolean
}

// ---- chat (mirrors backend app/schemas/chat.py) -----------------------------

export type MessageRole = 'user' | 'assistant'
export type MessageStatus = 'streaming' | 'done' | 'error'
export type Grounding =
  'grounded' | 'uncertain' | 'low_grounding' | 'no_evidence' | 'chitchat' | 'out_of_scope'
export type FeedbackRating = 'up' | 'down'
export type FeedbackReason = 'inaccurate' | 'incomplete' | 'outdated' | 'not_found'

export interface Conversation {
  id: string
  title: string
  kb_ids: string[]
  created_at: string
  updated_at: string
}

export interface ConversationCreate {
  title?: string | null
  kb_ids?: string[]
}

export interface ConversationUpdate {
  title?: string | null
  kb_ids?: string[] | null
}

export interface Citation {
  n: number
  document_id: string
  chunk_id: string
  chunk_ids: string[]
  hit_chunk_ids: string[]
  title: string
  filename: string | null
  kb_id: string | null
  kb_name: string | null
  doc_version: number | null
  heading_path: string[]
  page_start: number | null
  page_end: number | null
  sheet_name: string | null
  slide_number: number | null
  quote: string
  score: number | null
  /** Cites a knowledge object: document_id = KO id, doc_version = its published version. */
  is_ko?: boolean
  ko_type?: KoType | null
  /** Presigned page/slide preview when available (may expire). */
  image_url?: string | null
  image_mime_type?: string | null
  /** Source document is copy-protected / download-restricted for the caller. */
  copy_protect?: boolean
}

export interface MessageFeedback {
  rating: FeedbackRating
  reasons: FeedbackReason[]
  comment: string | null
  updated_at: string
}

export interface RelatedConceptMirror {
  object_type: string
  external_id: string
  label: string
}

export interface RelatedConceptKo {
  id: string
  title: string
  ko_type: string
  kb_id: string
}

/** Lightweight concept strip under an answer (terminology + optional mirror / KO). */
export interface RelatedConcept {
  entity_id: string
  canonical_name: string
  entity_type: string
  aliases: string[]
  mirrors: RelatedConceptMirror[]
  knowledge_objects: RelatedConceptKo[]
}

export interface ChatMessage {
  id: string
  role: MessageRole
  content: string
  status: MessageStatus
  intent: string | null
  rewritten_query: string | null
  grounding: Grounding | null
  citations: Citation[]
  trace_id: string | null
  error: string | null
  created_at: string
  feedback: MessageFeedback | null
  knowledge_requested: boolean
  steps: ChatStep[]
  /** Answer cites a copy-protected / download-restricted document. */
  copy_protect?: boolean
  /** Related terminology cards (from SSE / persisted concepts step). */
  concepts?: RelatedConcept[]
}

export type ChatStepName = 'rewrite' | 'retrieve' | 'evidence' | 'generate' | 'concepts'
export type ChatStepStatus = 'running' | 'done' | 'failed'

/** Pipeline progress for the "thinking" panel; no model reasoning, only stage + timings. */
export interface ChatStep {
  step: ChatStepName
  status: ChatStepStatus
  ms?: number
  detail?: Record<string, unknown>
}

export interface ConversationDetail extends Conversation {
  messages: ChatMessage[]
}

export interface AskBody {
  content: string
  kb_ids?: string[] | null
}

export interface FeedbackBody {
  rating: FeedbackRating
  reasons?: FeedbackReason[]
  comment?: string | null
}

export interface KnowledgeGap {
  id: string
  gap_type: string
  status: string
  query: string
  rewritten_query: string | null
  kb_ids: string[]
  kb_id: string | null
  top_score: number | null
  description: string | null
  message_id: string | null
  created_at: string
}

export interface KoSourceRef {
  document_id: string
  title: string
  chunk_id: string | null
  heading_path: string[]
  quote: string | null
}

export interface KoCitation {
  id: string
  ko_type: KoType
  question: string
  variants: string[]
  answer: string
  sources: KoSourceRef[]
  effective_from: string | null
  effective_to: string | null
}

export interface CitationSource {
  n: number
  document: {
    id: string
    title: string
    filename: string
    kb_id: string
    kb_name: string
    version: number
  }
  outdated: boolean
  heading_path: string[]
  page_start: number | null
  page_end: number | null
  sheet_name?: string | null
  slide_number?: number | null
  /** Short-lived ACL-safe URL of the cited page/slide raster, if available. */
  image_url?: string | null
  image_mime_type?: string | null
  anchor_chunk_id: string
  quote: string
  segments: { chunk_id: string; content: string; highlight: boolean }[]
  is_ko?: boolean
  ko?: KoCitation | null
  watermark?: boolean
  copy_protect?: boolean
}

/** Server-sent events of POST /chat/conversations/{id}/messages. */
export interface ChatMetaEvent {
  conversation_id: string
  title: string
  kb_ids: string[]
  user_message_id: string
  message_id: string
  trace_id: string
}

export interface ChatDoneEvent {
  message_id: string
  conversation_id: string
  answer: string
  grounding: Grounding
  intent: string | null
  rewritten_query: string | null
  trace_id: string
  gap_id: string | null
  copy_protect?: boolean
  concepts?: RelatedConcept[]
}

export interface ChatErrorEvent {
  code: string
  message: string
  message_id: string | null
  trace_id: string | null
}

// ---- knowledge loop (mirrors backend app/schemas/curation.py) ----------------

export type GapType = 'no_evidence' | 'low_grounding' | 'negative_feedback' | 'user_request'
export type GapStatus = 'open' | 'in_review' | 'resolved' | 'rejected' | 'duplicate'
export type GapSort = 'frequency' | 'recent'
export type KoType =
  | 'faq'
  | 'qa'
  | 'card'
  | 'policy_summary'
  | 'device'
  | 'process'
  | 'defect'
  | 'policy'
  | 'it_term'
  | 'component'
  | 'failure_mode'

export type KoRelationType =
  | 'related_to'
  | 'part_of'
  | 'depends_on'
  | 'causes'
  | 'mitigates'
  | 'applies_to'

export type KoStatus = 'draft' | 'pending_review' | 'published' | 'deprecated'

export interface KoRelation {
  id: string
  from_ko_id: string
  to_ko_id: string
  relation_type: KoRelationType
  direction: 'outbound' | 'inbound'
  peer_id: string
  peer_title: string
  peer_ko_type: KoType
  peer_status: KoStatus
  created_at: string
  created_by?: string | null
}
export type KoOrigin = 'manual' | 'gap' | 'document'
export type KoVersionStatus =
  'pending_review' | 'published' | 'rejected' | 'withdrawn' | 'superseded' | 'deprecated'
export type ReviewStatus = 'pending' | 'approved' | 'rejected' | 'cancelled'
export type ConflictVerdict = 'conflict' | 'duplicate' | 'consistent' | 'unrelated' | 'unknown'

export interface UserRef {
  id: string
  name: string
}

export type GapPriority = 'low' | 'normal' | 'high' | 'urgent'

export interface Gap {
  id: string
  gap_type: GapType
  status: GapStatus
  query: string
  rewritten_query: string | null
  description: string | null
  kb_id: string | null
  kb_name: string | null
  cluster_id: string | null
  occurrences: number
  cluster_occurrences: number | null
  cluster_size: number | null
  top_score: number | null
  assignee: UserRef | null
  priority: GapPriority
  due_at: string | null
  user_id: string | null
  conversation_id: string | null
  message_id: string | null
  trace_id: string | null
  duplicate_of_id: string | null
  resolution: Record<string, unknown>
  resolved_at: string | null
  created_at: string
  last_seen_at: string
}

export interface GapCluster {
  id: string
  kb_id: string | null
  representative_query: string
  gap_count: number
  occurrences: number
  open_count: number
  sources: Record<string, number>
  last_seen_at: string
}

export interface GapStats {
  by_status: Record<string, number>
  by_source: Record<string, number>
  clusters_open: number
}

export interface GapConversationMessage {
  id: string
  role: MessageRole
  content: string
  grounding: Grounding | null
  citations: Record<string, unknown>[]
  created_at: string
  redacted: boolean
  is_gap_message: boolean
}

export interface GapKoRef {
  id: string
  title: string
  status: KoStatus
  published_version: number | null
}

export interface GapDetail extends Gap {
  conversation: GapConversationMessage[]
  qa_trace: Record<string, unknown> | null
  cluster: GapCluster | null
  similar: Gap[]
  knowledge_objects: GapKoRef[]
}

export interface GapQuery extends PageParams {
  status?: GapStatus[]
  gap_type?: GapType
  kb_id?: string
  cluster_id?: string
  assignee_id?: string
  keyword?: string
  sort?: GapSort
}

export interface GapPatch {
  assignee_id?: string | null
  kb_id?: string | null
  priority?: GapPriority | null
  due_at?: string | null
}

export interface GapDraftBody {
  kb_id?: string | null
  ko_type?: KoType
  document_ids?: string[]
  notes?: string | null
}

export interface ClusterRunResult {
  processed: number
  clustered: number
  new_clusters: number
  folded: number
}

export interface KoSourceIn {
  document_id: string
  chunk_id?: string | null
  quote?: string | null
}

export interface KoSource {
  document_id: string
  chunk_id: string | null
  title: string
  heading_path: string[]
  quote: string | null
  doc_version: number | null
  available: boolean
}

export interface KoFields {
  title?: string | null
  question: string
  variants: string[]
  answer: string
  sources: KoSourceIn[]
  effective_from?: string | null
  effective_to?: string | null
  owner_id?: string | null
  ko_type: KoType
}

export interface KoCreate extends KoFields {
  kb_id: string
  gap_ids?: string[]
}

export type KoUpdate = KoFields

export interface Conflict {
  kind: 'ko' | 'document'
  id: string
  chunk_id: string | null
  title: string
  version: number | null
  score: number | null
  verdict: ConflictVerdict
  reason: string
  excerpt: string
}

export interface KnowledgeObject {
  id: string
  kb_id: string
  kb_name: string | null
  ko_type: KoType
  title: string
  question: string
  variants: string[]
  status: KoStatus
  version: number
  published_version: number | null
  origin: KoOrigin
  owner: UserRef | null
  effective_from: string | null
  effective_to: string | null
  conflict_count: number
  published_at: string | null
  created_at: string
  updated_at: string
}

export interface ReviewTask {
  id: string
  ko_id: string
  ko_title: string | null
  kb_id: string | null
  ko_version: number
  status: ReviewStatus
  submitted_by: UserRef | null
  note: string | null
  reviewer: UserRef | null
  comment: string | null
  decided_at: string | null
  conflicts: Conflict[]
  created_at: string
}

export interface KoDraftMaterial {
  n: number
  title: string
  quote: string
  document_id?: string
  chunk_id?: string | null
  heading_path?: string[]
}

export interface KoAiDraft {
  title?: string
  question?: string
  variants?: string[]
  answer?: string
  sources?: KoSourceIn[]
  citations?: number[]
  method?: 'llm' | 'fallback'
  error?: string | null
  materials?: KoDraftMaterial[]
  similar?: string[]
  gap_id?: string
  document_id?: string
}

export interface KnowledgeObjectDetail extends KnowledgeObject {
  answer: string
  sources: KoSource[]
  acl_inherit: boolean
  gap_ids: string[]
  ai_draft: KoAiDraft
  conflicts: Conflict[]
  conflicts_checked_at: string | null
  pending_review: ReviewTask | null
  reviews: ReviewTask[]
  can_edit: boolean
  can_review: boolean
}

export interface KoVersion {
  id: string
  ko_id: string
  version: number
  ko_type: KoType
  title: string
  question: string
  variants: string[]
  answer: string
  sources: Record<string, unknown>[]
  effective_from: string | null
  effective_to: string | null
  status: KoVersionStatus
  note: string | null
  created_by: UserRef | null
  created_at: string
  published_at: string | null
  published_by: UserRef | null
}

export interface KoQuery extends PageParams {
  kb_id?: string
  status?: KoStatus
  ko_type?: KoType
  owner_id?: string
  keyword?: string
}

export interface ReviewTaskQuery extends PageParams {
  status?: ReviewStatus | null
}

export interface Notification {
  id: string
  kind: string
  title: string
  body: string | null
  resource_type: string | null
  resource_id: string | null
  link: string | null
  read_at: string | null
  created_at: string
}

// ---- analytics -------------------------------------------------------------

export interface NamedRef {
  id: string
  name: string
}

export interface AnalyticsFilters {
  orgs: NamedRef[]
  kbs: NamedRef[]
  org_id: string
  timezone: string
}

export interface AnalyticsQuery {
  org_id?: string
  kb_id?: string
  date_from?: string
  date_to?: string
}

export interface UsageSummary {
  questions: number
  active_users_avg: number
  active_users_peak: number
  knowledge_questions: number
  answered: number
}

export interface QualitySummary {
  feedback_up: number
  feedback_down: number
  like_rate: number | null
  refusal_rate: number | null
  low_grounding_rate: number | null
  avg_citations: number | null
  error_rate: number | null
  gaps_new: number
  gaps_resolved: number
}

export interface DailyPoint {
  day: string
  active_users: number
  questions: number
  grounded: number
  uncertain: number
  low_grounding: number
  no_evidence: number
  chitchat: number
  out_of_scope: number
  errors: number
  citations: number
  feedback_up: number
  feedback_down: number
  gaps_new: number
  gaps_resolved: number
  like_rate: number | null
  refusal_rate: number | null
  low_grounding_rate: number | null
  avg_citations: number | null
}

export type LatencyStage = 'retrieval' | 'rerank' | 'first_token' | 'total'

export interface LatencyStat {
  stage: LatencyStage
  count: number
  p50: number | null
  p95: number | null
  avg: number | null
}

export interface LatencyDaily {
  day: string
  stages: LatencyStat[]
}

export interface KbHeat {
  kb_id: string
  kb_name: string
  questions: number
  active_users_peak: number
  citations: number
  feedback_down: number
  gaps_new: number
}

export interface TopQuestion {
  query: string
  count: number
  unanswered: number
}

export interface AnalyticsOverview {
  org_id: string
  kb_id: string | null
  date_from: string
  date_to: string
  usage: UsageSummary
  quality: QualitySummary
  daily: DailyPoint[]
  latency: LatencyStat[]
  latency_daily: LatencyDaily[]
  kb_heat: KbHeat[]
  top_questions: TopQuestion[]
  refreshed_at: string | null
}

export interface ContentDocument {
  id: string
  title: string
  filename: string
  kb_id: string
  kb_name: string
  status: DocumentStatus
  created_at: string
  updated_at: string
  effective_to: string | null
  last_cited: string | null
  error_message: string | null
}

export interface ContentKo {
  id: string
  title: string
  kb_id: string
  kb_name: string
  effective_to: string | null
}

export interface AnalyticsContent {
  org_id: string
  kb_id: string | null
  knowledge_bases: number
  documents: number
  chunks: number
  published_kos: number
  document_status: { status: DocumentStatus; count: number }[]
  index: {
    outbox_pending: number
    outbox_processing: number
    outbox_dead: number
    oldest_pending_seconds: number | null
    failed_documents: ContentDocument[]
  }
  zombie_days: number
  zombie_total: number
  zombie_documents: ContentDocument[]
  expiring_days: number
  expired_documents: number
  expiring_documents: ContentDocument[]
  expiring_kos: ContentKo[]
}

export interface AnalyticsRefreshResult {
  days: string[]
  rows: number
}

export type LlmUsageKind = 'chat' | 'embedding' | 'rerank'

export interface LlmUsageTotals {
  calls: number
  errors: number
  estimated_calls: number
  fallback_calls: number
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  avg_latency_ms: number | null
}

export interface LlmUsageSummary extends LlmUsageTotals {
  users: number
}

export interface LlmUsageDaily {
  day: string
  calls: number
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
}

export interface LlmUsageModel extends LlmUsageTotals {
  kind: LlmUsageKind
  model: string
}

export interface LlmUsageFeature extends LlmUsageTotals {
  feature: string
}

export interface LlmUsageUser extends LlmUsageTotals {
  user_id: string
  username: string | null
  display_name: string | null
  department: string | null
  is_service: boolean
  assistant_tokens: number
}

export interface LlmUsage {
  org_id: string
  user_id: string | null
  date_from: string
  date_to: string
  summary: LlmUsageSummary
  daily: LlmUsageDaily[]
  by_model: LlmUsageModel[]
  by_feature: LlmUsageFeature[]
  users: LlmUsageUser[]
  users_total: number
  refreshed_at: string | null
}

export type ModelKind = 'chat' | 'embedding' | 'rerank'
export type ModelScene = 'chat' | 'chat_fallback' | 'embedding' | 'rerank'

export interface ModelProvider {
  id: string
  name: string
  base_url: string
  has_api_key: boolean
  api_key_hint: string | null
  enabled: boolean
  source: string
  model_count: number
  in_use: boolean
  last_synced_at: string | null
  created_at: string
}

export interface ModelProviderInput {
  name?: string
  base_url?: string
  api_key?: string | null
  clear_api_key?: boolean
  enabled?: boolean
}

export interface ModelSyncResult {
  listed: number
  added: number
  missing: string[]
}

export interface ModelItem {
  id: string
  provider_id: string
  provider_name: string
  provider_enabled: boolean
  name: string
  kind: ModelKind
  origin: string
  base_url: string | null
  path: string | null
  effective_base_url: string
  detected_dim: number | null
  scenes: ModelScene[]
  last_check_status: 'ok' | 'error' | null
  last_check_at: string | null
  last_check_latency_ms: number | null
  last_check_message: string | null
}

export interface ModelInput {
  provider_id?: string
  name?: string
  kind?: ModelKind
  base_url?: string | null
  path?: string | null
}

export interface ModelCheckResult {
  ok: boolean
  latency_ms: number
  first_token_ms: number | null
  message: string
  sample: string | null
  dim: number | null
  warning: string | null
  checked_at: string
}

export interface ModelSceneInfo {
  scene: ModelScene
  kind: ModelKind
  model: string | null
  base_url: string | null
  provider_name: string | null
  model_id: string | null
  source: 'page' | 'config' | 'index'
  editable: boolean
  dim: number | null
  note: string | null
  last_check_status: 'ok' | 'error' | null
  last_check_at: string | null
}

export interface ModelOverview {
  scenes: ModelSceneInfo[]
  refresh_seconds: number
}

export interface ModelRoutesInput {
  chat_model_id: string | null
  chat_fallback_model_id?: string | null
  force?: boolean
}

export interface ModelCheckFailure {
  scene: ModelScene
  model: string
  message: string
}

// ---- onboarding guides (mirrors backend app/schemas/guide.py) ---------------------

export type GuideStatus = 'completed' | 'skipped'

export interface GuideProgress {
  guide_key: string
  version: number
  status: GuideStatus
  updated_at: string
}

export interface LlmUsageQuery {
  org_id?: string
  user_id?: string
  date_from?: string
  date_to?: string
}

// ---- evaluation ------------------------------------------------------------

export type EvalCaseSource = 'manual' | 'feedback' | 'gap'
export type EvalImportSource = 'feedback' | 'gap'
export type EvalRunStatus = 'pending' | 'running' | 'done' | 'failed'
export type EvalMetrics = Record<string, number | null>

export interface EvalDataset {
  id: string
  name: string
  description: string | null
  case_count: number
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface EvalDatasetCreate {
  name: string
  description?: string | null
}

export interface EvalCaseFields {
  question: string
  reference_answer: string | null
  expected_document_ids: string[]
  expected_chunk_ids: string[]
  kb_ids: string[]
  tags: string[]
}

export interface EvalCase extends EvalCaseFields {
  id: string
  dataset_id: string
  source: EvalCaseSource
  source_id: string | null
  created_at: string
  updated_at: string
}

export interface EvalCandidate {
  source: EvalImportSource
  source_id: string
  question: string
  reference_answer: string | null
  expected_document_ids: string[]
  expected_chunk_ids: string[]
  kb_ids: string[]
  created_at: string
  imported: boolean
}

export interface EvalCandidateQuery extends PageParams {
  source: EvalImportSource
  dataset_id?: string
  keyword?: string
}

export interface EvalImportResult {
  created: number
  skipped: number
}

export interface EvalRunCreate {
  dataset_id: string
  profile_id: string
  name?: string | null
  judge_enabled: boolean
}

export interface EvalRun {
  id: string
  dataset_id: string
  dataset_name: string
  name: string | null
  profile_id: string | null
  profile_name: string
  config: Record<string, unknown>
  environment: Record<string, unknown>
  judge_enabled: boolean
  status: EvalRunStatus
  case_count: number
  done_count: number
  metrics: EvalMetrics
  error: string | null
  started_at: string | null
  finished_at: string | null
  created_by: string | null
  created_at: string
}

export interface EvalRetrievedItem {
  rank: number
  chunk_id: string
  document_id: string
  title: string
  score: number | null
  is_ko: boolean
  relevant: boolean
}

export interface EvalResult {
  id: string
  run_id: string
  case_id: string
  question: string
  reference_answer: string | null
  expected_document_ids: string[]
  retrieved: EvalRetrievedItem[]
  metrics: EvalMetrics
  answer: string | null
  citations: Record<string, unknown>[]
  grounding: Grounding | null
  judge: Record<string, unknown>
  latency_ms: number
  error: string | null
}

export interface EvalCompare {
  runs: EvalRun[]
  metric_keys: string[]
  config_diff: { key: string; values: Record<string, unknown> }[]
  cases: { case_id: string; question: string; metrics: Record<string, EvalMetrics> }[]
}

// ---- open platform (mirrors backend app/schemas/open_api.py) -------------------

export type ApiScope = 'retrieve' | 'chat' | 'mcp' | 'entity' | 'on_behalf' | 'action'
export type ApiPrincipalType = 'dept' | 'group' | 'role'
export type ApiClientStatus = 'active' | 'disabled'

export interface ApiPrincipalRef {
  type: ApiPrincipalType
  id: string
}

export interface ApiPrincipal extends ApiPrincipalRef {
  name: string | null
}

export interface ApiClientBody {
  name: string
  description?: string | null
  owner_department_id?: string | null
  contact?: string | null
  kb_ids: string[]
  principals: ApiPrincipalRef[]
  scopes: ApiScope[]
  rate_limit_per_minute?: number
  daily_quota?: number
  ip_allowlist?: string[]
  expires_at?: string | null
}

export interface ApiClientUpdate extends Partial<ApiClientBody> {
  status?: ApiClientStatus
  clear_expires_at?: boolean
}

export interface ApiClient {
  id: string
  name: string
  description: string | null
  owner_department_id: string | null
  owner_department_name: string | null
  contact: string | null
  status: ApiClientStatus
  service_user_id: string
  kbs: NamedRef[]
  principals: ApiPrincipal[]
  scopes: ApiScope[]
  rate_limit_per_minute: number
  effective_rate_per_minute: number
  daily_quota: number
  ip_allowlist: string[]
  expires_at: string | null
  last_used_at: string | null
  created_at: string
  updated_at: string
  active_keys: number
  calls_today: number
}

export interface ApiKey {
  id: string
  name: string
  prefix: string
  status: 'active' | 'revoked'
  expires_at: string | null
  last_used_at: string | null
  last_used_ip: string | null
  created_at: string
  revoked_at: string | null
}

export interface ApiKeyCreated extends ApiKey {
  secret: string
}

export interface ApiCallLog {
  id: string
  key_id: string | null
  endpoint: string
  status_code: number
  error_code: string | null
  latency_ms: number
  ip: string | null
  query: string | null
  kb_ids: string[]
  result_count: number
  document_ids: string[]
  trace_id: string | null
  created_at: string
}

export interface ApiUsage {
  days: { day: string; calls: number; errors: number; avg_latency_ms: number }[]
  total_calls: number
  total_errors: number
  by_endpoint: Record<string, number>
  by_status: Record<string, number>
}

export interface OpenApiOptions {
  kbs: NamedRef[]
  departments: NamedRef[]
  groups: NamedRef[]
  roles: NamedRef[]
  scopes: ApiScope[]
  default_rate_per_minute: number
  max_top_k: number
}

export interface OpenChunk {
  rank: number
  chunk_id: string
  document_id: string
  title: string
  kb_id: string
  kb_name: string
  heading_path: string[]
  content: string
  score: number | null
  page_start: number | null
  page_end: number | null
  is_ko: boolean
}

export interface OpenRetrieveResult {
  query: string
  kb_ids: string[]
  items: OpenChunk[]
  total: number
  trace_id: string | null
  took_ms: number
}

// ---- organization directory sync ------------------------------------------------

export type SyncMode = 'preview' | 'apply'
export type SyncStatus = 'running' | 'succeeded' | 'failed' | 'aborted'

export interface DirectorySource {
  id: string
  type: DirectorySourceType
  name: string
  is_primary: boolean
  enabled: boolean
  sync_interval_minutes: number
  config: Record<string, unknown>
  secrets_set: string[]
  login_supported: boolean
  login_configured: boolean
  last_sync_at: string | null
  last_status: SyncStatus | null
  last_run_id: string | null
  next_sync_at: string | null
  created_at: string
  updated_at: string
}

export interface DirectorySourceBody {
  type: DirectorySourceType
  name: string
  is_primary: boolean
  enabled: boolean
  sync_interval_minutes: number
  config: Record<string, unknown>
}

export type DirectorySourceUpdate = Partial<Omit<DirectorySourceBody, 'type'>>

export interface DirectoryTestResult {
  ok: boolean
  departments: number
  users: number
  active_users: number
  warnings: string[]
  error: string | null
  duration_ms: number
}

export interface SyncStats {
  departments?: Record<string, number>
  users?: Record<string, number>
  identities?: Record<string, number>
}

export interface SyncRun {
  id: string
  source_id: string
  mode: SyncMode
  status: SyncStatus
  forced: boolean
  stats: {
    stats?: SyncStats
    warnings?: string[]
    aborted?: boolean
    abort_reason?: string | null
    error_detail?: unknown
  }
  error: string | null
  triggered_by: string | null
  started_at: string
  finished_at: string | null
  duration_ms: number
}

export interface SyncChange {
  action: string
  changes?: string[]
  name?: string | null
  path?: string
  username?: string | null
  employee_no?: string | null
  title?: string | null
  match?: string | null
  external_id?: string | null
  before?: string | null
  mobile?: string | null
  email?: string | null
}

export interface SyncRunDetail extends SyncRun {
  changes: Record<string, SyncChange[]>
}

// ---- admin assistant (workflow events) --------------------------------------------------

export interface AgentMessage {
  role: 'user' | 'assistant'
  content: string
}

export type AgentStage =
  | 'understand'
  | 'clarify'
  | 'query'
  | 'answer'
  | 'resolve'
  | 'plan'
  | 'risk'
  | 'approval'
  | 'execute'
  | 'verify'

export type AgentStageStatus = 'running' | 'done' | 'failed' | 'blocked' | 'waiting' | 'skipped'

/** A problem the admin resolves; `reason` + `params` are localized by the UI. */
export interface AgentIssue {
  reason: string
  params: Record<string, string>
  options?: string[]
  step?: number
  tool?: string
  task?: string
  index?: number
}

export type AgentRisk = 'low' | 'medium' | 'high'

export interface AgentPlanStep {
  tool: string
  args: Record<string, unknown>
  /** Names, or raw codes (permission / visibility / principal_type) the UI localizes. */
  display: Record<string, string>
  warnings: Record<string, string>[]
  risk: AgentRisk
  risk_reasons: Record<string, string>[]
}

export interface AgentPlan {
  run_id: string
  steps: AgentPlanStep[]
  risk: AgentRisk
  needs_ack: boolean
  expires_in: number
}

export type AgentStepStatus = 'pending' | 'running' | 'done' | 'failed' | 'not_run' | 'rolled_back'

export type AgentOutcome =
  | 'answered'
  | 'clarify'
  | 'awaiting_approval'
  | 'done'
  | 'failed'
  | 'blocked'
  | 'expired'
  | 'cancelled'
  | 'out_of_scope'
  | 'error'

export type AgentRunStatus =
  | 'running'
  | 'answered'
  | 'clarify'
  | 'out_of_scope'
  | 'awaiting_approval'
  | 'executing'
  | 'done'
  | 'failed'
  | 'cancelled'
  | 'error'

export interface AgentRun {
  id: string
  message: string
  status: AgentRunStatus
  intent: string | null
  language: string | null
  /** "tools" (native function calling) or "json". */
  understand_mode: string | null
  risk: AgentRisk | null
  step_count: number
  created_at: string
  executed_at: string | null
}

export interface AgentStoredEvent {
  type: string
  data: Record<string, unknown>
}

export interface AgentRunDetail extends AgentRun {
  expires_at: string | null
  events: AgentStoredEvent[]
  exec_events: AgentStoredEvent[]
}

export type TerminologyEntityType =
  | 'device'
  | 'process'
  | 'defect'
  | 'policy'
  | 'it_term'
  | 'other'
  | 'component'
  | 'failure_mode'
  | 'material'
  | 'product'

export type TerminologyStatus = 'active' | 'disabled'

export interface TerminologyAlias {
  id: string
  entity_id: string
  alias: string
  lang: string
  created_at: string
}

export interface TerminologyEntity {
  id: string
  canonical_name: string
  entity_type: TerminologyEntityType | string
  description: string | null
  english_name: string | null
  business_abbr: string | null
  source: string | null
  status: TerminologyStatus | string
  aliases: TerminologyAlias[]
  created_at: string
  updated_at: string
}

export interface TerminologyEntityCreate {
  canonical_name: string
  entity_type?: string
  description?: string | null
  english_name?: string | null
  business_abbr?: string | null
  source?: string | null
  status?: string
  aliases?: string[]
}

export interface TerminologyEntityUpdate {
  canonical_name?: string
  entity_type?: string
  description?: string | null
  english_name?: string | null
  business_abbr?: string | null
  source?: string | null
  status?: string
}

export interface TerminologyAliasCreate {
  alias: string
  lang?: string
}

export type TerminologyRelationKind = 'inherits' | 'contains' | 'related'

export interface TerminologyRelation {
  id: string
  from_id: string
  to_id: string
  kind: TerminologyRelationKind | string
  created_by?: string | null
  created_at: string
  updated_at: string
}

export interface TerminologyRelationCreate {
  from_id: string
  to_id: string
  kind: TerminologyRelationKind | string
}

export interface ConceptGraphNode {
  id: string
  label: string
  kind: string
  meta: Record<string, string>
}

export interface ConceptGraphEdge {
  source: string
  target: string
  relation: string
}

export interface TerminologyNeighborhood {
  entity: TerminologyEntity
  nodes: ConceptGraphNode[]
  edges: ConceptGraphEdge[]
}

export type StructuredSourceType = 'erp' | 'mes' | 'manual' | 'qms' | 'plm' | 'wms'
export type StructuredObjectType =
  | 'device'
  | 'work_order'
  | 'spare_part'
  | 'site'
  | 'area'
  | 'line'
  | 'equipment'
  | 'component'
  | 'material'
  | 'operation'
  | 'process_parameter'
  | 'failure_mode'
  | 'event'
  | 'factory'
  | 'production_order'
  | 'inventory'
  | 'employee'
export type StructuredDomainKind = 'equipment' | 'generic'

export interface StructuredSource {
  id: string
  name: string
  type: StructuredSourceType | string
  enabled: boolean
  meta: Record<string, unknown>
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface StructuredSourceCreate {
  name: string
  type?: string
  enabled?: boolean
  meta?: Record<string, unknown>
}

export interface StructuredSyncResult {
  source_id: string
  source_name: string
  connector: string
  status: string
  dry_run: boolean
  force_full?: boolean
  mode?: string
  stats: Record<string, unknown>
  warnings: string[]
  synced_at?: string | null
  triggered_by?: string | null
  sync_cursor?: Record<string, unknown> | null
}

export interface StructuredObjectAcl {
  object_type: string
  object_id: string
  entries: AclEntryOut[]
}

export interface StructuredDomain {
  id: string
  code: string
  name: string
  kind: StructuredDomainKind | string
  description: string | null
  enabled: boolean
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface StructuredDomainCreate {
  code: string
  name: string
  description?: string | null
  enabled?: boolean
}

export interface StructuredRecord {
  id: string
  domain_id: string
  source_id: string
  object_type: string
  external_id: string
  title: string
  status: string
  parent_object_type?: string | null
  parent_external_id?: string | null
  occurred_at?: string | null
  ended_at?: string | null
  event_type?: string | null
  attrs: Record<string, unknown>
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface StructuredRecordCreate {
  domain_id: string
  source_id: string
  object_type: string
  external_id: string
  title: string
  status?: string
  attrs?: Record<string, unknown>
  parent_object_type?: string | null
  parent_external_id?: string | null
}

export interface StructuredRecordUpdate {
  title?: string
  status?: string
  attrs?: Record<string, unknown>
  parent_object_type?: string | null
  parent_external_id?: string | null
}

export interface StructuredAttrDef {
  name: string
  kind: string
  required: boolean
  description: string
  unit: string | null
  allowed_units: string[] | null
  minimum: number | null
  maximum: number | null
  enum_values: string[] | null
}

export interface StructuredAttrSchema {
  object_type: string
  label: string
  description: string
  attributes: StructuredAttrDef[]
  json_schema: Record<string, unknown>
}

export interface ObjectRelation {
  id: string
  relation_type: string
  relation_local_name: string
  from_kind: string
  from_id: string
  from_object_type: string | null
  to_kind: string
  to_id: string
  to_object_type: string | null
  created_by: string | null
  created_at: string
  updated_at: string
  warnings: string[]
}

export interface ObjectRelationCreate {
  relation_type: string
  from_kind: string
  from_id: string
  from_object_type?: string | null
  to_kind: string
  to_id: string
  to_object_type?: string | null
}

export interface EquipDevice {
  id: string
  source_id: string
  external_id: string
  name: string
  status: string
  location: string | null
  meta: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface EquipWorkOrder {
  id: string
  source_id: string
  external_id: string
  device_external_id: string | null
  title: string
  status: string
  opened_at: string | null
  meta: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface EquipSparePart {
  id: string
  source_id: string
  external_id: string
  name: string
  sku: string | null
  qty_on_hand: number
  meta: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface StructuredLink {
  id: string
  object_type: StructuredObjectType | string
  object_id: string
  terminology_entity_id: string | null
  terminology_name: string | null
  ko_id: string | null
  ko_title: string | null
  created_by: string | null
  created_at: string
}

export interface StructuredLinkCreate {
  object_type: string
  object_id: string
  terminology_entity_id?: string | null
  ko_id?: string | null
}

export interface StructuredResolve {
  object_type: string
  object_id: string
  external_id: string
  source_id: string
  label: string
  status: string
  links: StructuredLink[]
  canonical_id?: string | null
  matched_via?: string
  matched_system?: string | null
  matched_external_id?: string | null
  record_external_id?: string | null
}

/** Ontology Studio (semantic layer) */

export type SemanticItemStatus =
  'draft' | 'approved' | 'rejected' | 'archived' | 'stale' | 'invalid'
export type SemanticVersionStatus = 'draft' | 'published' | 'archived'

export interface SemanticVersion {
  id: string
  name: string
  status: SemanticVersionStatus | string
  is_active: boolean
  notes: string | null
  published_at: string | null
  published_by: string | null
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface SemanticVersionCreate {
  name: string
  notes?: string | null
}

export interface SemanticEntity {
  id: string
  version_id: string
  local_name: string
  label: string
  description: string | null
  object_type: string | null
  status: SemanticItemStatus | string
  created_at: string
  updated_at: string
}

export interface SemanticEntityCreate {
  local_name: string
  label: string
  description?: string | null
  object_type?: string | null
}

export interface SemanticAttribute {
  id: string
  version_id: string
  entity_id: string
  name: string
  label: string
  description: string | null
  attr_kind: string
  unit?: string | null
  enum_map?: Record<string, { standard: string; label: string; labels?: Record<string, string> | null }>
  labels?: Record<string, string>
  compute_expr?: string | null
  compute_inputs?: string[]
  status: SemanticItemStatus | string
  created_at: string
  updated_at: string
}

export interface SemanticAttributeCreate {
  name: string
  label: string
  description?: string | null
  attr_kind?: string
  unit?: string | null
  enum_map?: Record<string, unknown>
  labels?: Record<string, string>
  compute_expr?: string | null
  compute_inputs?: string[]
}

export interface SemanticAttributeUpdate {
  label?: string | null
  description?: string | null
  attr_kind?: string | null
  unit?: string | null
  enum_map?: Record<string, unknown> | null
  labels?: Record<string, string> | null
  compute_expr?: string | null
  compute_inputs?: string[] | null
}

export interface SemanticEvidence {
  id: string
  version_id: string
  target_kind: 'entity' | 'attribute' | string
  target_id: string
  evidence_kind: 'ko' | 'document' | 'chunk' | string
  evidence_id: string
  note: string | null
  created_by?: string | null
  created_at: string
  updated_at: string
}

export interface SemanticEvidenceCreate {
  target_kind: 'entity' | 'attribute'
  target_id: string
  evidence_kind: 'ko' | 'document' | 'chunk'
  evidence_id: string
  note?: string | null
}

export interface SemanticMapping {
  id: string
  version_id: string
  attribute_id: string
  source_id: string | null
  table_name: string
  column_name: string
  column_data_type?: string | null
  source_of_truth?: boolean
  freshness_sla_seconds?: number | null
  status: SemanticItemStatus | string
  drift_reason?: string | null
  created_at: string
  updated_at: string
}

export interface SemanticMappingCreate {
  table_name: string
  column_name: string
  source_id?: string | null
  column_data_type?: string | null
  source_of_truth?: boolean
  freshness_sla_seconds?: number | null
}

export interface SchemaDriftCheckIn {
  source_id: string
  table_name?: string | null
  current_tables?: Array<{
    name: string
    columns: Array<{ name: string; data_type?: string | null; nullable?: boolean | null }>
  }>
}

export interface SchemaDriftRemapCandidate {
  column_name: string
  data_type?: string | null
  score: number
  reason: string
}

export interface SchemaDriftRemapSuggestion {
  mapping_id: string
  attribute_id: string
  attribute_name?: string | null
  table_name: string
  old_column: string
  candidates: SchemaDriftRemapCandidate[]
}

export interface SchemaDriftCheckOut {
  status: string
  source_id: string
  source_name?: string | null
  version_id?: string | null
  summary: {
    missing_columns: number
    type_changed: number
    new_columns: number
    affected_mappings: number
    healed_mappings?: number
  }
  changes: Array<Record<string, unknown>>
  affected_mappings: Array<Record<string, unknown>>
  healed_mappings?: Array<Record<string, unknown>>
  remap_suggestions?: SchemaDriftRemapSuggestion[]
  schema_source?: string | null
}

export interface SemanticMetricOperand {
  attribute_id: string
  aggregation: string
  alias?: string | null
}

export interface SemanticMetricDependency {
  id: string
  metric_id: string
  version_id: string
  dep_kind: string
  ref_id: string
  role: string
  alias?: string | null
  local_name?: string | null
  label?: string | null
  mappings?: Array<Record<string, unknown>>
}

export interface SemanticMetric {
  id: string
  version_id: string
  code: string
  name: string
  description: string | null
  aliases: string[]
  language: string
  owners: string[]
  status: SemanticItemStatus | string
  aggregation: string
  formula: string
  numerator?: SemanticMetricOperand | null
  denominator?: SemanticMetricOperand | null
  expression?: string | null
  unit?: string | null
  precision?: number | null
  time_dimension_attribute_id?: string | null
  default_time_grain: string
  supported_time_grains: string[]
  default_filters: unknown[]
  required_filters: string[]
  allowed_filters: string[]
  dependencies: SemanticMetricDependency[]
  created_by?: string | null
  created_at: string
  updated_at: string
}

export interface SemanticMetricCreate {
  code: string
  name: string
  description?: string | null
  aliases?: string[]
  language?: string
  owners?: string[]
  aggregation: string
  formula: string
  numerator?: SemanticMetricOperand | null
  denominator?: SemanticMetricOperand | null
  expression?: string | null
  unit?: string | null
  precision?: number | null
  time_dimension_attribute_id?: string | null
  default_time_grain?: string
  supported_time_grains?: string[]
  default_filters?: unknown[]
  required_filters?: string[]
  allowed_filters?: string[]
  dependencies?: Array<{
    dep_kind: string
    ref_id: string
    role: string
    alias?: string | null
  }>
}

export interface SemanticMetricUpdate {
  name?: string | null
  description?: string | null
  aliases?: string[] | null
  formula?: string | null
  unit?: string | null
  precision?: number | null
}

export interface SemanticVersionDetail extends SemanticVersion {
  entities: SemanticEntity[]
  attributes: SemanticAttribute[]
  mappings: SemanticMapping[]
  evidences?: SemanticEvidence[]
  metrics?: SemanticMetric[]
}

export interface SchemaColumnIn {
  name: string
  data_type?: string | null
  comment?: string | null
}

export interface SchemaTableIn {
  name: string
  columns: SchemaColumnIn[]
  comment?: string | null
}

export interface SchemaImportIn {
  version_id?: string | null
  version_name?: string | null
  source_id?: string | null
  tables: SchemaTableIn[]
  auto_approve?: boolean
}

export interface SchemaImportStats {
  version_id: string
  entities_created: number
  entities_unchanged: number
  attributes_created: number
  attributes_unchanged: number
  mappings_created: number
  mappings_unchanged: number
}

export interface SchemaImportOut {
  version: SemanticVersion
  stats: SchemaImportStats
}

export interface SemanticSuggestOut {
  version_id: string
  entities_updated: number
  attributes_updated: number
  suggestions: Record<string, unknown>[]
}

export interface MysqlConnectIn {
  host: string
  port?: number
  database: string
  user: string
  password_env?: string
  password?: string | null
  charset?: string
  source_id?: string | null
}

export interface MysqlTableInfo {
  name: string
  table_type: string
  approx_rows: number
  comment?: string | null
}

export interface MysqlListTablesOut {
  database: string
  tables: MysqlTableInfo[]
}

export interface MysqlColumnInfo {
  name: string
  type: string
  nullable?: string | null
  key?: string | null
}

export interface MysqlProbeOut {
  database: string
  table: string
  columns: MysqlColumnInfo[]
  row_count: number
  samples: Record<string, unknown>[]
}

export interface PostgresConnectIn {
  host: string
  port?: number
  database: string
  user: string
  password_env?: string
  password?: string | null
  schema?: string
  source_id?: string | null
}

export interface PostgresListTablesOut {
  database: string
  schema: string
  tables: MysqlTableInfo[]
}

export interface PostgresProbeOut {
  database: string
  schema: string
  table: string
  columns: MysqlColumnInfo[]
  row_count: number
  samples: Record<string, unknown>[]
}

export interface MongoConnectIn {
  host: string
  port?: number
  database: string
  user?: string
  password_env?: string
  password?: string | null
  auth_source?: string
  source_id?: string | null
}

export interface MongoListCollectionsOut {
  database: string
  tables: MysqlTableInfo[]
}

export interface MongoProbeOut {
  database: string
  table: string
  columns: MysqlColumnInfo[]
  row_count: number
  samples: Record<string, unknown>[]
}

export interface MssqlConnectIn {
  host: string
  port?: number
  database: string
  user: string
  password_env?: string
  password?: string | null
  schema?: string
  source_id?: string | null
}

export interface MssqlListTablesOut {
  database: string
  schema: string
  tables: MysqlTableInfo[]
}

export interface MssqlProbeOut {
  database: string
  schema: string
  table: string
  columns: MysqlColumnInfo[]
  row_count: number
  samples: Record<string, unknown>[]
}

export interface SemanticBatchStatusIn {
  entity_ids?: string[]
  attribute_ids?: string[]
  mapping_ids?: string[]
  metric_ids?: string[]
  status: SemanticItemStatus
}

export interface SemanticBatchStatusOut {
  entities_updated: number
  attributes_updated: number
  mappings_updated: number
  metrics_updated?: number
}

export interface CanonicalEntity {
  id: string
  object_type: string
  display_name: string
  status: string
  structured_object_type?: string | null
  structured_object_id?: string | null
  created_at: string
  updated_at: string
  identifiers?: IdentifierOut[]
}

export interface CanonicalCreate {
  object_type: string
  display_name: string
  structured_object_type?: string | null
  structured_object_id?: string | null
  status?: string
}

export interface IdentifierOut {
  id: string
  canonical_id: string
  system: string
  id_kind: string
  external_id: string
  is_primary: boolean
  created_at: string
  updated_at: string
}

export interface IdentifierCreate {
  system: string
  external_id: string
  id_kind?: string
  is_primary?: boolean
}

export interface ResolveMatchIn {
  identifiers: Array<{ system: string; external_id: string; id_kind?: string }>
}

export interface ResolveMatchOut {
  status: string
  canonical_ids: string[]
  canonical?: CanonicalEntity | null
}

export interface OntologyRule {
  id: string
  name: string
  description: string | null
  priority: number
  enabled: boolean
  condition: Record<string, unknown>
  verdict: string
  message: string | null
  created_by?: string | null
  created_at: string
  updated_at: string
}

export interface OntologyRuleCreate {
  name: string
  description?: string | null
  priority?: number
  enabled?: boolean
  condition?: Record<string, unknown>
  verdict?: string
  message?: string | null
}

export interface OntologyRuleUpdate {
  name?: string | null
  description?: string | null
  priority?: number | null
  enabled?: boolean | null
  condition?: Record<string, unknown> | null
  verdict?: string | null
  message?: string | null
}

export interface ActionType {
  id: string
  name: string
  description: string | null
  input_schema: Record<string, unknown>
  preconditions: Record<string, unknown>
  risk: string
  systems: string[]
  enabled: boolean
  created_by?: string | null
  created_at: string
  updated_at: string
}

export interface ActionTypeCreate {
  name: string
  description?: string | null
  input_schema?: Record<string, unknown>
  preconditions?: Record<string, unknown>
  risk?: string
  systems?: string[]
  enabled?: boolean
}

export interface ActionTypeUpdate {
  description?: string | null
  input_schema?: Record<string, unknown> | null
  preconditions?: Record<string, unknown> | null
  risk?: string | null
  systems?: string[] | null
  enabled?: boolean | null
}

export interface ActionInvokeIn {
  action_type: string
  payload?: Record<string, unknown>
  idempotency_key: string
  approval_id?: string | null
  dry_run?: boolean
}

export interface ActionApproveIn {
  action_type: string
  payload?: Record<string, unknown>
  acknowledge_risk?: boolean
}

export interface ActionApprovalOut {
  id: string
  action_type: string
  expires_at: string
  acknowledge_risk: boolean
}

export interface ActionExecutionOut {
  id?: string | null
  status: string
  action_type: string
  result?: Record<string, unknown>
  error?: string | null
  approval_id?: string | null
  rule_verdict?: string | null
}

export interface ActionExecutionListItem {
  id: string
  action_type: string
  status: string
  idempotency_key: string
  error?: string | null
  rule_verdict?: string | null
  result?: Record<string, unknown>
  created_at: string
  duration_ms?: number | null
}

/** Ontology engineering projects (QONT1). */
export interface OntologyEngProject {
  id: string
  name: string
  namespace: string
  description: string | null
  current_version_id: string | null
  current_version_label: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngProjectCreate {
  name: string
  namespace: string
  description?: string | null
}

export interface OntologyEngProjectUpdate {
  name?: string
  namespace?: string
  description?: string | null
}

export interface OntologyEngVersion {
  id: string
  project_id: string
  version_label: string
  base_version_id: string | null
  enabled: boolean
  is_current: boolean
  description: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngVersionCreate {
  version_label: string
  base_version_id?: string | null
  description?: string | null
  make_current?: boolean
}

export interface OntologyEngVersionUpdate {
  description?: string | null
  enabled?: boolean
}

export interface OntologyEngType {
  id: string
  project_id: string
  version_id: string
  name: string
  term_id: string | null
  parent_id: string | null
  color: string | null
  display_order: number
  description: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngTypeCreate {
  name?: string | null
  term_id?: string | null
  parent_id?: string | null
  color?: string | null
  display_order?: number
  description?: string | null
  goal_ids?: string[]
}

export interface OntologyEngTypeUpdate {
  parent_id?: string | null
  color?: string | null
  display_order?: number
  description?: string | null
  clear_parent?: boolean
}

export interface OntologyEngTypeDetail extends OntologyEngType {
  attrs: OntologyEngTypeAttr[]
  goals: OntologyEngGoal[]
}

export type OntologyEngDatatypeKind = 'text' | 'integer' | 'decimal' | 'boolean' | 'date' | 'enum'

export interface OntologyEngEnum {
  id: string
  project_id: string | null
  name: string
  description: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngEnumCreate {
  name: string
  scope?: 'project' | 'global'
  description?: string | null
}

export interface OntologyEngEnumItem {
  id: string
  enum_id: string
  label: string
  key: string
  sort_order: number
  enabled: boolean
  description: string | null
  note: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngEnumItemCreate {
  label: string
  key: string
  sort_order?: number
  enabled?: boolean
  description?: string | null
  note?: string | null
}

export interface OntologyEngBusinessDatatype {
  id: string
  project_id: string | null
  name: string
  kind: OntologyEngDatatypeKind | string
  config: Record<string, unknown>
  enum_id: string | null
  description: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngBusinessDatatypeCreate {
  name: string
  kind: OntologyEngDatatypeKind | string
  scope?: 'project' | 'global'
  config?: Record<string, unknown>
  description?: string | null
}

export interface OntologyEngEnumDetail extends OntologyEngEnum {
  items: OntologyEngEnumItem[]
  referencing_datatypes: OntologyEngBusinessDatatype[]
}

export type OntologyEngAttrRefKind = 'platform' | 'business'

export interface OntologyEngTypeAttr {
  id: string
  type_id: string
  name: string
  code: string
  description: string | null
  ref_kind: OntologyEngAttrRefKind | string
  platform_type: string | null
  business_datatype_id: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngTypeAttrCreate {
  name: string
  code: string
  description?: string | null
  ref_kind: OntologyEngAttrRefKind | string
  platform_type?: string | null
  business_datatype_id?: string | null
}

export interface OntologyEngRelation {
  id: string
  project_id: string
  version_id: string
  name: string
  from_type_id: string | null
  to_type_id: string | null
  reversible: boolean
  reverse_name: string | null
  description: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngRelationCreate {
  name: string
  from_type_id?: string | null
  to_type_id?: string | null
  reversible?: boolean
  reverse_name?: string | null
  description?: string | null
  goal_ids?: string[]
}

export interface OntologyEngRelationDetail extends OntologyEngRelation {
  goals: OntologyEngGoal[]
  edges: OntologyEngRelationEdge[]
}

export interface OntologyEngRelationEdge {
  id: string
  relation_id: string
  from_type_id: string
  to_type_id: string
  from_ref: string
  to_ref: string
  warnings?: string[]
  created_at: string
  updated_at: string
}

export type OntologyEngAxiomKind =
  'subtype' | 'equivalent' | 'disjoint' | 'domain_range' | 'attr_range'

export type OntologyEngAxiomLevel = 'hint' | 'warning' | 'error'

export interface OntologyEngAxiom {
  id: string
  project_id: string
  version_id: string
  kind: OntologyEngAxiomKind | string
  level: OntologyEngAxiomLevel | string
  subject_type_id: string
  config: Record<string, unknown>
  description: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngAxiomCreate {
  kind: OntologyEngAxiomKind | string
  level?: OntologyEngAxiomLevel | string
  subject_type_id: string
  config?: Record<string, unknown>
  description?: string | null
}

export type OntologyEngDataRuleConditionKind = 'required' | 'enum' | 'range' | 'format'
export type OntologyEngDataRuleCombinator = 'or' | 'and'

export interface OntologyEngDataRuleCondition {
  id: string
  rule_id: string
  kind: OntologyEngDataRuleConditionKind | string
  field_code: string
  config: Record<string, unknown>
  sort_order: number
  created_at: string
  updated_at: string
}

export interface OntologyEngDataRuleConditionIn {
  kind: OntologyEngDataRuleConditionKind | string
  field_code: string
  config?: Record<string, unknown>
  sort_order?: number
}

export interface OntologyEngDataRule {
  id: string
  project_id: string
  version_id: string
  type_id: string
  name: string
  combinator: OntologyEngDataRuleCombinator | string
  level: OntologyEngAxiomLevel | string
  fail_message: string
  enabled: boolean
  description: string | null
  conditions: OntologyEngDataRuleCondition[]
  created_at: string
  updated_at: string
}

export interface OntologyEngDataRuleCreate {
  name: string
  type_id: string
  combinator?: OntologyEngDataRuleCombinator | string
  level?: OntologyEngAxiomLevel | string
  fail_message: string
  enabled?: boolean
  description?: string | null
  conditions: OntologyEngDataRuleConditionIn[]
}

export type OntologyEngAiTaskStatus = 'pending' | 'succeeded' | 'failed'

export interface OntologyEngAiTask {
  id: string
  project_id: string
  version_id: string
  name: string
  description: string | null
  status: OntologyEngAiTaskStatus | string
  fail_reason: string | null
  candidate_count: number
  source_kind: string | null
  document_id: string | null
  file_name: string | null
  file_size: number | null
  content_type: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngAiTaskCreate {
  name: string
  description?: string | null
}

export interface OntologyEngAiEvidence {
  ref: string
  kind: string
  file_name: string
  page: number | null
  chapter: string | null
  paragraph_index: number | null
  text: string
}

export interface OntologyEngAiRound {
  round_no: number
  round_key: string
  model_name: string
  duration_ms: number
  summary: string
  thinking: string
  status: string
  error: string | null
  candidate_count: number
}

export interface OntologyEngAiCandidate {
  id: string
  round_no: number
  kind: string
  name: string
  payload: Record<string, unknown>
  evidence_refs: string[]
  adopt_status: string
  adopted_id: string | null
}

export interface OntologyEngAiPipeline {
  task: OntologyEngAiTask
  evidence: OntologyEngAiEvidence[]
  rounds: OntologyEngAiRound[]
  candidates: OntologyEngAiCandidate[]
}

export interface OntologyEngQualityIssue {
  code: string
  severity: string
  target_kind: string
  target_id: string
  message: string
}

export interface OntologyEngQualityGoal {
  goal_id: string
  question: string
  linked: boolean
  coverage: string
}

export interface OntologyEngQualityReport {
  run_id: string
  started_at: string | null
  pass_rate: number
  issue_count: number
  severe_count: number
  general_count: number
  goal_coverage_rate: number
  issues: OntologyEngQualityIssue[]
  goals: OntologyEngQualityGoal[]
}

export interface OntologyEngQualityExport {
  run_id: string
  started_at: string
  issues: OntologyEngQualityIssue[]
}

export type OntologyEngGoalPriority = 'high' | 'medium' | 'low'
export type OntologyEngGoalVerifyStatus = 'covered' | 'pending' | 'uncovered'

export interface OntologyEngGoal {
  id: string
  project_id: string
  version_id: string
  question: string
  question_source: string | null
  business_scenario: string | null
  priority: OntologyEngGoalPriority | string
  acceptance_criteria: string | null
  verify_status: OntologyEngGoalVerifyStatus | string
  created_at: string
  updated_at: string
}

export interface OntologyEngGoalCreate {
  question: string
  question_source?: string | null
  business_scenario?: string | null
  priority?: OntologyEngGoalPriority | string
  acceptance_criteria?: string | null
}

export interface OntologyEngGoalUpdate {
  question?: string
  question_source?: string | null
  business_scenario?: string | null
  priority?: OntologyEngGoalPriority | string
  acceptance_criteria?: string | null
}

export interface OntologyEngGoalVerification {
  id: string
  goal_id: string
  name: string
  result: 'covered' | 'uncovered' | string
  note: string | null
  created_at: string
  updated_at: string
}

export interface OntologyEngGoalVerificationCreate {
  name: string
  result: 'covered' | 'uncovered' | string
  note?: string | null
}

export interface OntologyEngGoalDetail extends OntologyEngGoal {
  types: OntologyEngType[]
  relations: OntologyEngRelation[]
  verifications: OntologyEngGoalVerification[]
}
