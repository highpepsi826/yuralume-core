import axios from 'axios'

const BASE = '/api/v1/admin/observability'
const USAGE_BASE = '/api/v1/admin/usage'

export type OperatorFeedbackKind = 'out_of_character' | 'felt_human'

export interface OperatorFeedback {
  kind?: OperatorFeedbackKind | string
  note?: string
  tags?: string[]
  source?: string
  updated_at?: string
}

export interface TurnRecordSummary {
  id: string
  character_id: string
  conversation_id: string | null
  kind: string
  model_id: string
  prompt_pack_hash: string
  latency_ms: number | null
  prompt_tokens: number | null
  completion_tokens: number | null
  error: string | null
  operator_feedback: OperatorFeedback
  response_excerpt: string
  created_at: string
}

export interface TurnRecordDetail {
  id: string
  character_id: string
  conversation_id: string | null
  kind: string
  model_id: string
  prompt_pack_hash: string
  prompt_assembled: string
  response_text: string
  response_json: Record<string, unknown> | null
  latency_ms: number | null
  prompt_tokens: number | null
  completion_tokens: number | null
  error: string | null
  post_turn_refs: Record<string, unknown>
  operator_feedback: OperatorFeedback
  created_at: string
}

export interface LatencyBucket {
  lower_ms: number
  upper_ms: number | null
  count: number
}

export interface EmotionEventRow {
  id: string
  character_id: string
  operator_id: string
  cause_ref_kind: string
  cause_ref_id: string | null
  valence: number
  arousal: number
  intensity: number
  affection_delta: number
  fatigue_delta: number
  trust_delta: number
  energy_delta: number
  emotion_label: string
  evidence_quote: string
  decay_half_life_minutes: number
  created_at: string
}

export interface ProactiveFunnel {
  sent: number
  decider_skipped: number
  intention_skipped: number
  gate_blocked: number
  errored: number
  disabled: number
  no_binding: number
  total: number
}

export type UsageCapability = '' | 'llm' | 'image' | 'video' | 'tts'

export interface UsageQueryParams {
  from?: string | null
  to?: string | null
  capability?: UsageCapability | string | null
  characterId?: string | null
  limit?: number
}

export interface UsageSummary {
  request_count: number
  succeeded_count: number
  failed_count: number
  cached_count: number
  estimated_usage_count: number
  estimated_cost_count: number
  total_input_quantity: number
  total_output_quantity: number
  total_billable_quantity: number
  cost_currency: string
  total_cost_amount: string
}

export interface UsageFeatureBucket {
  feature_key: string
  capability: string
  request_count: number
  total_input_quantity: number
  total_output_quantity: number
  total_billable_quantity: number
  total_cost_amount: string
}

export interface UsageCharacterFeatureBucket {
  character_id: string | null
  feature_key: string
  capability: string
  request_count: number
  total_input_quantity: number
  total_output_quantity: number
  total_billable_quantity: number
  total_cost_amount: string
}

export interface UsageModelBucket {
  provider_id: string
  model_id: string
  capability: string
  request_count: number
  total_input_quantity: number
  total_output_quantity: number
  total_billable_quantity: number
  total_cost_amount: string
}

export interface UsageCharacterBucket {
  character_id: string | null
  request_count: number
  total_input_quantity: number
  total_output_quantity: number
  total_billable_quantity: number
  total_cost_amount: string
  /** Distinct UTC calendar dates the character produced any event on —
   * the denominator for the cost-modeling background-noise statistic. */
  active_days: number
}

export interface UsageEventRow {
  id: string
  request_id: string
  upstream_request_id: string
  turn_record_id: string | null
  conversation_id: string | null
  character_id: string | null
  operator_id: string
  capability: string
  feature_key: string
  source_surface: string
  routing_mode: string
  provider_id: string
  model_id: string
  profile_id: string
  voice_id: string
  usage_unit: string
  input_quantity: number
  output_quantity: number
  total_quantity: number
  billable_quantity: number
  cached: boolean
  usage_is_estimated: boolean
  cost_currency: string
  cost_amount: string
  cost_is_estimated: boolean
  pricing_source: string
  pricing_version: string
  latency_ms: number | null
  status: string
  error_code: string | null
  error_message: string | null
  artifact_count: number
  output_bytes: number | null
  duration_seconds: string | null
  created_at: string
  completed_at: string | null
}

export interface PersonaCuriosityAttempt {
  id: string
  character_id: string
  operator_id: string
  conversation_id: string | null
  surface: string
  target_layer: number
  target_topic: string
  question_intent: string
  status: string
  created_at: string
  cooldown_until: string | null
  response_turn_id: string | null
  metadata: Record<string, unknown>
}

export interface PersonaCuriosityMetrics {
  window_hours: number
  plan_count: number
  ask_plan_count: number
  no_ask_plan_count: number
  asked_count: number
  answered_count: number
  deflected_count: number
  ignored_count: number
  answered_ratio: number
  deflected_ratio: number
  ignored_ratio: number
  persona_candidate_facts_after_curiosity: number
  repeated_question_guard_incidents: number
}

export interface PersonaCuriosityFlags {
  enabled: boolean
  proactive_enabled: boolean
  env_names: Record<string, string>
}

export interface ListTurnsParams {
  characterId?: string | null
  kind?: string | null
  feedbackKind?: OperatorFeedbackKind | string | null
  sinceIso?: string | null
  limit?: number
}

export async function listTurns(
  params: ListTurnsParams = {},
): Promise<TurnRecordSummary[]> {
  const { data } = await axios.get<TurnRecordSummary[]>(`${BASE}/turns`, {
    params: {
      character_id: params.characterId ?? undefined,
      kind: params.kind ?? undefined,
      feedback_kind: params.feedbackKind ?? undefined,
      since: params.sinceIso ?? undefined,
      limit: params.limit ?? 50,
    },
  })
  return data
}

export async function getTurn(turnId: string): Promise<TurnRecordDetail> {
  const { data } = await axios.get<TurnRecordDetail>(`${BASE}/turns/${turnId}`)
  return data
}

export interface DiagnosticExportFile {
  blob: Blob
  filename: string
  diagnostics?: {
    collection: string
    coverage: string
    missingSources: string[]
    manifestVersion: string | null
  }
}

export interface DiagnosticStatus {
  enabled: boolean
  running: boolean
  queue_depth: number
  dropped_count: number
  persist_failed_count: number
  last_persisted_at: string | null
  logical_bytes: number | null
  soft_limit_bytes: number
  hard_limit_bytes: number
  retention_days: { info: number; error: number }
  housekeeping: {
    last_started_at: string | null
    last_succeeded_at: string | null
    deleted_rows: number
    last_error: string | null
  }
  host_disk: { status: 'unknown' }
  status: 'ok' | 'degraded' | 'unavailable'
  reason?: string
}

export async function getDiagnosticStatus(): Promise<DiagnosticStatus> {
  const { data } = await axios.get<DiagnosticStatus>(`${BASE}/diagnostic-status`)
  return data
}

export type DiagnosticExportType = 'quick' | 'standard' | 'full'

export async function downloadDiagnosticExport(params: {
  characterId: string
  incidentType?: DiagnosticExportType
  since?: string
  until?: string
  includePrompt?: boolean
  includeMessages?: boolean
  includeLogs?: boolean
  includeStorageMetadata?: boolean
}): Promise<DiagnosticExportFile> {
  const response = await axios.get<Blob>(`${BASE}/diagnostic-export`, {
    responseType: 'blob',
    params: {
      character_id: params.characterId,
      incident_type: params.incidentType || 'quick',
      since: params.since || undefined,
      until: params.until || undefined,
      include_prompt: params.includePrompt || undefined,
      include_messages: params.includeMessages || undefined,
      include_logs: params.includeLogs || undefined,
      include_storage_metadata: params.includeStorageMetadata || undefined,
    },
  })
  const disposition = response.headers?.['content-disposition']
  const collection = response.headers?.['x-diagnostic-collection']
  const coverage = response.headers?.['x-diagnostic-coverage']
  const missingHeader = response.headers?.['x-diagnostic-missing-sources']
  let missingSources: string[] = []
  if (missingHeader) {
    try {
      const parsed: unknown = JSON.parse(decodeURIComponent(missingHeader))
      if (Array.isArray(parsed)) missingSources = parsed.filter((item): item is string => typeof item === 'string')
    } catch {
      // Older servers may omit structured missing-source metadata; the manifest remains authoritative.
    }
  }
  return {
    blob: response.data,
    filename: parseDiagnosticFilename(disposition) || fallbackDiagnosticFilename(params.incidentType),
    ...(collection || coverage ? {
      diagnostics: {
        collection: collection || 'unknown',
        coverage: coverage || 'unknown',
        missingSources,
        manifestVersion: response.headers?.['x-diagnostic-manifest-version'] || null,
      },
    } : {}),
  }
}

function parseDiagnosticFilename(header: string | undefined): string | null {
  if (!header) return null
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header)?.[1]
  if (encoded) {
    try {
      return decodeURIComponent(encoded)
    } catch {
      // Fall through to the ASCII filename token.
    }
  }
  return /filename="([^\"]+)"/i.exec(header)?.[1] || null
}

function fallbackDiagnosticFilename(incidentType: DiagnosticExportType = 'quick'): string {
  const timestamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z')
  return `yuralume-diagnostic-${incidentType}-${timestamp}.zip`
}

export async function updateTurnOperatorFeedback(
  turnId: string,
  payload: {
    kind: OperatorFeedbackKind
    note?: string
    tags?: string[]
  },
): Promise<TurnRecordDetail> {
  const { data } = await axios.put<TurnRecordDetail>(
    `${BASE}/turns/${turnId}/operator-feedback`,
    payload,
  )
  return data
}

export async function latencyHistogram(
  params: { characterId?: string | null; kind?: string | null } = {},
): Promise<LatencyBucket[]> {
  const { data } = await axios.get<LatencyBucket[]>(
    `${BASE}/turns/latency-histogram`,
    {
      params: {
        character_id: params.characterId ?? undefined,
        kind: params.kind ?? undefined,
      },
    },
  )
  return data
}

export async function proactiveFunnel(
  params: { characterId?: string | null; sinceHours?: number } = {},
): Promise<ProactiveFunnel> {
  const { data } = await axios.get<ProactiveFunnel>(`${BASE}/proactive/funnel`, {
    params: {
      character_id: params.characterId ?? undefined,
      since_hours: params.sinceHours ?? 24,
    },
  })
  return data
}

function usageParams(params: UsageQueryParams = {}) {
  return {
    from: params.from ?? undefined,
    to: params.to ?? undefined,
    capability: params.capability || undefined,
    character_id: params.characterId ?? undefined,
    limit: params.limit ?? undefined,
  }
}

export async function usageSummary(
  params: UsageQueryParams = {},
): Promise<UsageSummary> {
  const { data } = await axios.get<UsageSummary>(`${USAGE_BASE}/summary`, {
    params: usageParams(params),
  })
  return data
}

export async function usageByFeature(
  params: UsageQueryParams = {},
): Promise<UsageFeatureBucket[]> {
  const { data } = await axios.get<UsageFeatureBucket[]>(
    `${USAGE_BASE}/by-feature`,
    { params: usageParams(params) },
  )
  return data
}

export async function usageByModel(
  params: UsageQueryParams = {},
): Promise<UsageModelBucket[]> {
  const { data } = await axios.get<UsageModelBucket[]>(
    `${USAGE_BASE}/by-model`,
    { params: usageParams(params) },
  )
  return data
}

export async function usageByCharacter(
  params: UsageQueryParams = {},
): Promise<UsageCharacterBucket[]> {
  const { data } = await axios.get<UsageCharacterBucket[]>(
    `${USAGE_BASE}/by-character`,
    { params: usageParams(params) },
  )
  return data
}

export async function usageByCharacterFeature(
  params: UsageQueryParams = {},
): Promise<UsageCharacterFeatureBucket[]> {
  const { data } = await axios.get<UsageCharacterFeatureBucket[]>(
    `${USAGE_BASE}/by-character-feature`,
    { params: usageParams(params) },
  )
  return data
}

export async function listUsageEvents(
  params: UsageQueryParams = {},
): Promise<UsageEventRow[]> {
  const { data } = await axios.get<UsageEventRow[]>(`${USAGE_BASE}/events`, {
    params: usageParams({ ...params, limit: params.limit ?? 50 }),
  })
  return data
}

export async function exportUsageEventsCsv(
  params: UsageQueryParams = {},
): Promise<Blob> {
  const { data } = await axios.get<Blob>(`${USAGE_BASE}/events.csv`, {
    params: usageParams({ ...params, limit: params.limit ?? 500 }),
    responseType: 'blob',
  })
  return data
}

export async function listPersonaCuriosityAttempts(
  params: {
    characterId: string
    operatorId?: string
    limit?: number
  },
): Promise<PersonaCuriosityAttempt[]> {
  const { data } = await axios.get<PersonaCuriosityAttempt[]>(
    `${BASE}/persona-curiosity/attempts`,
    {
      params: {
        character_id: params.characterId,
        operator_id: params.operatorId ?? 'default',
        limit: params.limit ?? 50,
      },
    },
  )
  return data
}

export async function personaCuriosityMetrics(
  params: {
    characterId: string
    operatorId?: string
    sinceHours?: number
  },
): Promise<PersonaCuriosityMetrics> {
  const { data } = await axios.get<PersonaCuriosityMetrics>(
    `${BASE}/metrics/persona-curiosity`,
    {
      params: {
        character_id: params.characterId,
        operator_id: params.operatorId ?? 'default',
        since_hours: params.sinceHours ?? 72,
      },
    },
  )
  return data
}

export async function listEmotionEvents(
  params: {
    characterId: string
    operatorId?: string
    sinceHours?: number
    limit?: number
  },
): Promise<EmotionEventRow[]> {
  const { data } = await axios.get<EmotionEventRow[]>(`${BASE}/emotion-events`, {
    params: {
      character_id: params.characterId,
      operator_id: params.operatorId ?? 'default-operator',
      since_hours: params.sinceHours ?? 24,
      limit: params.limit ?? 100,
    },
  })
  return data
}

/**
 * Subsystem health trend dashboard payload.
 */
export interface SubsystemHealthMetrics {
  window_hours: number
  emotion_causality_ratio: number
  emotion_causality_by_kind: Record<string, number>
  proactive_send_ratio: number
  proactive_intention_skipped_ratio: number
  proactive_gate_blocked_ratio: number
  emotion_followup_window_hours: number
  emotion_followup_count: number
  emotion_high_intensity_total: number
  emotion_followup_ratio: number
}

export async function subsystemHealthMetrics(
  params: {
    characterId: string
    operatorId?: string
    sinceHours?: number
    followupHours?: number
  },
): Promise<SubsystemHealthMetrics> {
  const { data } = await axios.get<SubsystemHealthMetrics>(
    `${BASE}/metrics/subsystem-health`,
    {
      params: {
        character_id: params.characterId,
        operator_id: params.operatorId ?? 'default',
        since_hours: params.sinceHours ?? 72,
        followup_hours: params.followupHours ?? 24,
      },
    },
  )
  return data
}

/**
 * HUMANIZATION_ROADMAP §3.1 —— 人格演化軌跡 audit row.
 *
 * Source: ``GET /admin/observability/disposition-drift?character_id=...``
 */
export interface DispositionDriftRecord {
  id: string
  character_id: string
  dimension: 'self_centeredness' | 'candor' | 'sharing_drive' | 'associativeness'
  from_band: 'low' | 'medium' | 'high'
  to_band: 'low' | 'medium' | 'high'
  reason: string
  evidence_quote: string
  decided_at: string
}

export async function listDispositionDrift(
  params: { characterId: string; limit?: number },
): Promise<DispositionDriftRecord[]> {
  const { data } = await axios.get<DispositionDriftRecord[]>(
    `${BASE}/disposition-drift`,
    {
      params: {
        character_id: params.characterId,
        limit: params.limit ?? 20,
      },
    },
  )
  return data
}

/**
 * HUMANIZATION_ROADMAP §4.5 — quiet hours window.
 */
export interface QuietHours {
  start: number
  end: number
}

export async function getQuietHours(): Promise<QuietHours> {
  const { data } = await axios.get<QuietHours>(
    `/api/v1/admin/app-settings/quiet-hours`,
  )
  return data
}

export async function setQuietHours(window: QuietHours): Promise<QuietHours> {
  const { data } = await axios.put<QuietHours>(
    `/api/v1/admin/app-settings/quiet-hours`,
    window,
  )
  return data
}

/**
 * HUMANIZATION_ROADMAP §4.5 — per-kind latency percentile report. No SLO
 * numbers, owner decided to keep this descriptive (trend only).
 */
export interface LatencyKindStats {
  kind: string
  count: number
  p50_ms: number | null
  p90_ms: number | null
  p95_ms: number | null
  p99_ms: number | null
  max_ms: number | null
}

export interface LatencyReport {
  window_hours: number
  overall_count: number
  per_kind: LatencyKindStats[]
}

export async function latencyReport(
  params: { sinceHours?: number } = {},
): Promise<LatencyReport> {
  const { data } = await axios.get<LatencyReport>(`${BASE}/latency-report`, {
    params: { since_hours: params.sinceHours ?? 24 },
  })
  return data
}

/**
 * HUMANIZATION_ROADMAP §4.4 / §4.1 — read-only humanization flag snapshot.
 *
 * All flags are env-driven; the UI surfaces them so operators don't have
 * to grep ``.env``. To change a flag the operator still has to edit env
 * vars and restart — the response carries the env-prefix so the UI can
 * spell out the env var name next to each toggle.
 */
export interface HumanizationFlags {
  relationship_milestone_enabled: boolean
  disposition_drift_enabled: boolean
  self_reflection_enabled: boolean
  behavioral_pattern_enabled: boolean
  deferred_intent_enabled: boolean
  route_b_enabled: boolean
  body_state_enabled: boolean
  subjective_time_enabled: boolean
  address_preference_enabled: boolean
  env_prefix: string
}

export async function getHumanizationFlags(): Promise<HumanizationFlags> {
  const { data } = await axios.get<HumanizationFlags>(
    `/api/v1/admin/app-settings/humanization-flags`,
  )
  return data
}

export async function getPersonaCuriosityFlags(): Promise<PersonaCuriosityFlags> {
  const { data } = await axios.get<PersonaCuriosityFlags>(
    `/api/v1/admin/app-settings/persona-curiosity-flags`,
  )
  return data
}

// I-49 Phase 2 — Scheduling & Resource Slot Monitor

export interface ResourceSlotState {
  slot_index: number
  occupied: boolean
  owner_id: string | null
  epoch: number | null
  lease_until: string | null
}

export interface ResourcePoolConnectionSummary {
  id: string
  runtime_provider_id: string
  label: string
  provider: string
  capabilities: string[]
  max_concurrency: number
  timeout_seconds: number | null
}

export interface ResourcePoolStatus {
  pool_key: string
  resource_pool: string | null
  max_concurrency: number
  occupied_slots: number
  slots: ResourceSlotState[]
  active_p0_p1: boolean
  min_priority: number | null
  signal_until: string | null
  last_p0_until: string | null
  local_active_count: number
  local_waiter_count: number
  connections: ResourcePoolConnectionSummary[]
}

export interface ResourceGateEventRow {
  id: string
  created_at: string
  name: string
  level: string
  metadata: Record<string, unknown>
}

export interface RuntimeProcessHeartbeat {
  instance_id: string
  process_role: string
  service_name: string
  health_state: string
  build_commit_sha: string
  build_tag: string
  background_coordinator_alive: boolean
  durable_worker_alive: boolean
  connector_runtime_state: string
  started_at: string
  last_seen_at: string
  fresh: boolean
}

export interface ActiveBackgroundJob {
  id: string
  kind: string
  status: string
  priority: number
  character_id: string | null
  character_name: string | null
  due_at: string
  due_in_seconds: number
  attempt_count: number
  max_attempts: number
  lease_owner: string | null
  lease_until: string | null
}

export interface SchedulingStatusResponse {
  generated_at: string
  resource_pools: ResourcePoolStatus[]
  recent_gate_events: ResourceGateEventRow[]
  queued_jobs: ActiveBackgroundJob[]
  heartbeats: RuntimeProcessHeartbeat[]
}

export interface BackgroundJobShadowCounters {
  enqueued: number
  deduped: number
  claimed: number
  completed: number
  skipped: number
  failed: number
  lease_lost: number
}

export interface BackgroundJobLeaseInfo {
  owner_id: string
  epoch: number
  lease_until: string
  held: boolean
}

export interface BackgroundJobQueueStats {
  shadow_enabled: boolean
  status_counts: Record<string, number>
  kind_counts: Record<string, number>
  oldest_queued_age_seconds: number
  total: number
  coordinator: BackgroundJobShadowCounters | null
  worker: BackgroundJobShadowCounters | null
  lease: BackgroundJobLeaseInfo | null
}

export interface DeadBackgroundJob {
  id: string
  kind: string
  status: string
  idempotency_key: string
  character_id: string | null
  attempt_count: number
  max_attempts: number
  last_error: string | null
  finished_at: string | null
  updated_at: string
}

export interface RedriveJobResult {
  job_id: string
  redriven: boolean
}

export async function getSchedulingStatus(
  eventLimit = 50,
): Promise<SchedulingStatusResponse> {
  const { data } = await axios.get<SchedulingStatusResponse>(
    `${BASE}/scheduling-status`,
    { params: { event_limit: eventLimit } },
  )
  return data
}

export async function getBackgroundJobsStats(): Promise<BackgroundJobQueueStats> {
  const { data } = await axios.get<BackgroundJobQueueStats>(
    '/api/v1/admin/background-jobs/stats',
  )
  return data
}

export async function listDeadBackgroundJobs(
  limit = 50,
): Promise<DeadBackgroundJob[]> {
  const { data } = await axios.get<DeadBackgroundJob[]>(
    '/api/v1/admin/background-jobs/dead',
    { params: { limit } },
  )
  return data
}

export async function redriveBackgroundJob(
  jobId: string,
): Promise<RedriveJobResult> {
  const { data } = await axios.post<RedriveJobResult>(
    `/api/v1/admin/background-jobs/${encodeURIComponent(jobId)}/redrive`,
  )
  return data
}
