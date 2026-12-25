<script setup lang="ts">
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  type BackgroundJobQueueStats,
  type DeadBackgroundJob,
  type ResourceGateEventRow,
  type RuntimeProcessHeartbeat,
  type SchedulingStatusResponse,
  getBackgroundJobsStats,
  getSchedulingStatus,
  listDeadBackgroundJobs,
  redriveBackgroundJob,
} from '@/utils/api/observability'
import { UiButton } from '@/components/ui'

const { t } = useI18n()

const loading = ref(false)
const error = ref<string | null>(null)
const autoRefresh = ref(false)
const lastUpdated = ref<string | null>(null)
const redrivingId = ref<string | null>(null)

const scheduling = ref<SchedulingStatusResponse | null>(null)
const queueStats = ref<BackgroundJobQueueStats | null>(null)
const deadJobs = ref<DeadBackgroundJob[]>([])

let timerId: ReturnType<typeof setInterval> | null = null

function priorityLabel(value: unknown): string {
  if (typeof value !== 'number') return '—'
  const map: Record<number, string> = {
    0: 'P0',
    1: 'P1',
    2: 'P2',
    3: 'P3',
    4: 'P4',
  }
  return map[value] ?? `P${value}`
}

function eventShortName(name: string): string {
  return name.replace('resource_gate.', '')
}

function formatUtc(iso: string | null | undefined): string {
  if (!iso) return '—'
  try {
    return new Date(iso).toISOString().replace('T', ' ').slice(0, 19) + ' UTC'
  } catch {
    return iso
  }
}

function formatAge(seconds: number | null | undefined): string {
  if (typeof seconds !== 'number' || Number.isNaN(seconds) || seconds <= 0) return '0s'
  if (seconds < 60) return `${Math.round(seconds)}s`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`
  return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`
}

function formatDueIn(seconds: number): string {
  if (seconds <= 0) return t('observabilityPanel.scheduling.dueNow')
  return `+${formatAge(seconds)}`
}

function inQueueCount(): number {
  const counts = queueStats.value?.status_counts
  if (!counts) return 0
  return (counts.queued ?? 0) + (counts.claimed ?? 0)
}

function shortCommit(sha: string | null | undefined): string {
  if (!sha) return '—'
  return sha.slice(0, 7)
}

function roleFlags(hb: RuntimeProcessHeartbeat): string {
  const flags: string[] = []
  if (hb.background_coordinator_alive) flags.push('coordinator')
  if (hb.durable_worker_alive) flags.push('worker')
  if (hb.connector_runtime_state) flags.push(`connector:${hb.connector_runtime_state}`)
  return flags.length > 0 ? flags.join(', ') : '—'
}

function eventPool(row: ResourceGateEventRow): string {
  const pool = row.metadata?.pool_key
  if (typeof pool === 'string' && pool) return pool
  const kind = row.metadata?.job_kind
  if (typeof kind === 'string' && kind) return kind
  return '—'
}

function eventTiming(row: ResourceGateEventRow): string {
  const m = row.metadata ?? {}
  if (typeof m.wait_ms === 'number') return `wait ${m.wait_ms}ms`
  if (typeof m.hold_ms === 'number') return `hold ${m.hold_ms}ms`
  if (typeof m.defer_seconds === 'number') return `defer +${m.defer_seconds}s`
  return '—'
}

function eventDetail(row: ResourceGateEventRow): string {
  const m = row.metadata ?? {}
  const parts: string[] = []
  if (typeof m.outcome === 'string' && m.outcome) parts.push(m.outcome)
  if (typeof m.purpose === 'string' && m.purpose) parts.push(m.purpose)
  if (typeof m.job_id === 'string' && m.job_id) parts.push(`job:${m.job_id.slice(0, 8)}`)
  return parts.length > 0 ? parts.join(' · ') : '—'
}

function isHttp404(err: unknown): boolean {
  if (typeof err !== 'object' || err === null) return false
  const maybe = err as { response?: { status?: number } }
  return maybe.response?.status === 404
}

async function refresh(): Promise<void> {
  if (loading.value) return
  loading.value = true
  error.value = null
  const errors: string[] = []
  try {
    const [schedRes, statsRes, deadRes] = await Promise.allSettled([
      getSchedulingStatus(50),
      getBackgroundJobsStats(),
      listDeadBackgroundJobs(50),
    ])

    if (schedRes.status === 'fulfilled') {
      scheduling.value = schedRes.value
      lastUpdated.value = schedRes.value.generated_at
    } else {
      const err = schedRes.reason
      errors.push(err instanceof Error ? err.message : t('observabilityPanel.errors.loadFailed'))
    }

    if (statsRes.status === 'fulfilled') {
      queueStats.value = statsRes.value
    } else if (isHttp404(statsRes.reason)) {
      queueStats.value = {
        shadow_enabled: false,
        status_counts: {},
        kind_counts: {},
        oldest_queued_age_seconds: 0,
        total: 0,
        coordinator: null,
        worker: null,
        lease: null,
      }
    } else {
      const err = statsRes.reason
      errors.push(err instanceof Error ? err.message : t('observabilityPanel.errors.loadFailed'))
    }

    if (deadRes.status === 'fulfilled') {
      deadJobs.value = deadRes.value
    } else if (isHttp404(deadRes.reason)) {
      deadJobs.value = []
    } else {
      const err = deadRes.reason
      errors.push(err instanceof Error ? err.message : t('observabilityPanel.errors.loadFailed'))
    }

    if (errors.length > 0) {
      error.value = errors.join(' · ')
    }
  } finally {
    loading.value = false
  }
}

async function onRedrive(job: DeadBackgroundJob): Promise<void> {
  if (!window.confirm(t('observabilityPanel.scheduling.confirmRedrive', { kind: job.kind, id: job.id.slice(0, 8) }))) {
    return
  }
  redrivingId.value = job.id
  error.value = null
  try {
    await redriveBackgroundJob(job.id)
    await refresh()
  } catch (err) {
    error.value = err instanceof Error ? err.message : t('observabilityPanel.errors.saveFailed')
  } finally {
    redrivingId.value = null
  }
}

function stopTimer(): void {
  if (timerId !== null) {
    clearInterval(timerId)
    timerId = null
  }
}

watch(autoRefresh, (enabled) => {
  stopTimer()
  if (enabled) {
    timerId = setInterval(() => {
      refresh()
    }, 5000)
  }
})

onMounted(() => {
  refresh()
})

onUnmounted(() => {
  stopTimer()
})

defineExpose({ refresh })
</script>

<template>
  <div class="sched-monitor">
    <div class="sched-toolbar">
      <div class="sched-meta">
        <span class="sched-hint">{{ t('observabilityPanel.time.technicalUtcHint') }}</span>
        <span v-if="lastUpdated" class="sched-updated">
          {{ t('observabilityPanel.scheduling.lastUpdated', { time: formatUtc(lastUpdated) }) }}
        </span>
      </div>
      <div class="sched-actions">
        <label class="sched-auto-toggle">
          <input v-model="autoRefresh" type="checkbox" />
          <span>{{ t('observabilityPanel.scheduling.autoRefresh') }}</span>
        </label>
        <UiButton size="sm" :loading="loading" @click="refresh">
          {{ t('common.actions.refresh') }}
        </UiButton>
      </div>
    </div>

    <p v-if="error" class="sched-error">{{ error }}</p>

    <!-- Card 1: Resource Slot Pools & Gate Events -->
    <div class="sched-card">
      <h4 class="sched-card-title">{{ t('observabilityPanel.scheduling.poolsTitle') }}</h4>
      <p class="sched-card-desc">{{ t('observabilityPanel.scheduling.poolsHint') }}</p>

      <p
        v-if="scheduling && scheduling.resource_pools.length === 0"
        class="sched-empty"
      >
        {{ t('observabilityPanel.scheduling.noPools') }}
      </p>

      <div v-else-if="scheduling" class="pool-grid">
        <div
          v-for="pool in scheduling.resource_pools"
          :key="pool.pool_key"
          class="pool-item"
          :class="{ busy: pool.occupied_slots > 0, pressure: pool.active_p0_p1 }"
        >
          <div class="pool-head">
            <span class="pool-key">{{ pool.pool_key }}</span>
            <span class="pill" :class="pool.occupied_slots > 0 ? 'pill-busy' : 'pill-idle'">
              {{ pool.occupied_slots }} / {{ pool.max_concurrency }}
            </span>
            <span v-if="pool.min_priority !== null" class="pill pill-prio">
              {{ priorityLabel(pool.min_priority) }}
            </span>
            <span v-if="pool.active_p0_p1" class="pill pill-pressure">
              {{ t('observabilityPanel.scheduling.foregroundActive') }}
            </span>
          </div>

          <div v-if="pool.connections.length > 0" class="pool-conns">
            <span
              v-for="conn in pool.connections"
              :key="conn.id"
              class="conn-chip"
            >
              {{ conn.label }}
              <template v-if="conn.capabilities.length > 0">
                ({{ conn.capabilities.join('/') }})
              </template>
              <template v-if="conn.timeout_seconds">
                · {{ conn.timeout_seconds }}s
              </template>
            </span>
          </div>

          <div v-if="pool.slots.some(s => s.occupied)" class="pool-leases">
            <div
              v-for="slot in pool.slots.filter(s => s.occupied)"
              :key="slot.slot_index"
              class="lease-line"
            >
              #{{ slot.slot_index }} · {{ slot.owner_id || '—' }}
              <span v-if="slot.lease_until"> · {{ formatUtc(slot.lease_until) }}</span>
            </div>
          </div>
          <div v-else class="pool-idle-line">
            {{ t('observabilityPanel.scheduling.idle') }}
          </div>
        </div>
      </div>

      <h5 class="sched-sub-title">{{ t('observabilityPanel.scheduling.eventsTitle') }}</h5>
      <p
        v-if="!scheduling || scheduling.recent_gate_events.length === 0"
        class="sched-empty"
      >
        {{ t('observabilityPanel.scheduling.noEvents') }}
      </p>
      <div v-else class="table-wrap">
        <table class="sched-table">
          <thead>
            <tr>
              <th>{{ t('observabilityPanel.scheduling.colTime') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colEvent') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colPool') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colPriority') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colTiming') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colDetail') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in scheduling.recent_gate_events" :key="row.id">
              <td class="mono">{{ formatUtc(row.created_at) }}</td>
              <td>
                <span class="pill" :class="`pill-ev-${eventShortName(row.name)}`">
                  {{ eventShortName(row.name) }}
                </span>
              </td>
              <td class="mono">{{ eventPool(row) }}</td>
              <td>{{ priorityLabel(row.metadata?.priority) }}</td>
              <td class="mono">{{ eventTiming(row) }}</td>
              <td>{{ eventDetail(row) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Card 2: Background Jobs Queue -->
    <div class="sched-card">
      <h4 class="sched-card-title">{{ t('observabilityPanel.scheduling.queueTitle') }}</h4>
      <p v-if="!queueStats" class="sched-empty">{{ t('common.state.loading') }}</p>
      <p v-else-if="!queueStats.shadow_enabled" class="sched-empty">
        {{ t('observabilityPanel.scheduling.queueDisabled') }}
      </p>
      <div v-else class="queue-body">
        <div class="queue-summary-row">
          <div class="stat-box">
            <span class="stat-label">{{ t('observabilityPanel.scheduling.queuedCount') }}</span>
            <span class="stat-val">
              {{ inQueueCount() }}
              <span v-if="(queueStats.status_counts.claimed ?? 0) > 0" class="pill pill-busy">
                claimed: {{ queueStats.status_counts.claimed }}
              </span>
            </span>
          </div>
          <div class="stat-box">
            <span class="stat-label">{{ t('observabilityPanel.scheduling.oldestQueued') }}</span>
            <span class="stat-val">{{ formatAge(queueStats.oldest_queued_age_seconds) }}</span>
          </div>
          <div class="stat-box stat-box-wide">
            <span class="stat-label">{{ t('observabilityPanel.scheduling.coordinatorLease') }}</span>
            <span v-if="queueStats.lease" class="stat-val mono">
              <span class="pill" :class="queueStats.lease.held ? 'pill-ok' : 'pill-warn'">
                {{ queueStats.lease.held ? t('observabilityPanel.scheduling.leaseHeld') : t('observabilityPanel.scheduling.leaseExpired') }}
              </span>
              epoch {{ queueStats.lease.epoch }} · {{ formatUtc(queueStats.lease.lease_until) }}
            </span>
            <span v-else class="stat-val">—</span>
          </div>
        </div>

        <div class="chip-row">
          <span
            v-for="(count, st) in queueStats.status_counts"
            :key="st"
            class="pill"
            :class="st === 'dead' && count > 0 ? 'pill-danger' : 'pill-neutral'"
          >
            {{ st }}: {{ count }}
          </span>
        </div>

        <div v-if="Object.keys(queueStats.kind_counts).length > 0" class="chip-row">
          <span
            v-for="(count, kind) in queueStats.kind_counts"
            :key="kind"
            class="conn-chip mono"
          >
            {{ kind }}: {{ count }}
          </span>
        </div>

        <h5 class="sched-sub-title">
          {{ t('observabilityPanel.scheduling.queuedListTitle') }} ({{ scheduling?.queued_jobs?.length ?? 0 }})
        </h5>
        <p v-if="!scheduling?.queued_jobs || scheduling.queued_jobs.length === 0" class="sched-empty">
          {{ t('observabilityPanel.scheduling.noQueued') }}
        </p>
        <div v-else class="table-wrap">
          <table class="sched-table">
            <thead>
              <tr>
                <th>{{ t('observabilityPanel.scheduling.colStatus') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colKind') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colCharacter') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colPriority') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colDueAt') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colAttempts') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="job in scheduling.queued_jobs" :key="job.id">
                <td>
                  <span class="pill" :class="job.status === 'claimed' ? 'pill-busy' : 'pill-prio'">
                    {{ job.status === 'claimed' ? t('observabilityPanel.scheduling.statusClaimed') : t('observabilityPanel.scheduling.statusQueued') }}
                  </span>
                </td>
                <td class="mono">{{ job.kind }}</td>
                <td>{{ job.character_name || (job.character_id ? job.character_id.slice(0, 8) : '—') }}</td>
                <td class="mono">{{ priorityLabel(job.priority) }}</td>
                <td class="mono">
                  {{ formatUtc(job.due_at) }}
                  <span class="pill" :class="job.due_in_seconds <= 0 ? 'pill-busy' : 'pill-neutral'">
                    {{ formatDueIn(job.due_in_seconds) }}
                  </span>
                </td>
                <td class="mono">{{ job.attempt_count }}/{{ job.max_attempts }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <h5 class="sched-sub-title">
          {{ t('observabilityPanel.scheduling.deadTitle') }} ({{ deadJobs.length }})
        </h5>
        <p v-if="deadJobs.length === 0" class="sched-empty">
          {{ t('observabilityPanel.scheduling.noDead') }}
        </p>
        <div v-else class="table-wrap">
          <table class="sched-table">
            <thead>
              <tr>
                <th>{{ t('observabilityPanel.scheduling.colKind') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colAttempts') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colError') }}</th>
                <th>{{ t('observabilityPanel.scheduling.colTime') }}</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="job in deadJobs" :key="job.id">
                <td class="mono">{{ job.kind }}</td>
                <td class="mono">{{ job.attempt_count }}/{{ job.max_attempts }}</td>
                <td class="err-cell">{{ job.last_error || '—' }}</td>
                <td class="mono">{{ formatUtc(job.finished_at || job.updated_at) }}</td>
                <td>
                  <UiButton
                    size="sm"
                    :loading="redrivingId === job.id"
                    @click="onRedrive(job)"
                  >
                    {{ t('observabilityPanel.scheduling.redrive') }}
                  </UiButton>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Card 3: Runtime Fleet Heartbeats -->
    <div class="sched-card">
      <h4 class="sched-card-title">{{ t('observabilityPanel.scheduling.heartbeatsTitle') }}</h4>
      <p
        v-if="!scheduling || scheduling.heartbeats.length === 0"
        class="sched-empty"
      >
        {{ t('observabilityPanel.scheduling.noHeartbeats') }}
      </p>
      <div v-else class="table-wrap">
        <table class="sched-table">
          <thead>
            <tr>
              <th>{{ t('observabilityPanel.scheduling.colRole') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colHealth') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colCommit') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colFlags') }}</th>
              <th>{{ t('observabilityPanel.scheduling.colLastSeen') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="hb in scheduling.heartbeats" :key="hb.instance_id">
              <td class="mono">{{ hb.process_role }}</td>
              <td>
                <span class="pill" :class="hb.fresh && hb.health_state === 'healthy' ? 'pill-ok' : 'pill-warn'">
                  {{ hb.health_state }} · {{ hb.fresh ? t('observabilityPanel.scheduling.fresh') : t('observabilityPanel.scheduling.stale') }}
                </span>
              </td>
              <td class="mono">{{ shortCommit(hb.build_commit_sha) }}</td>
              <td class="mono">{{ roleFlags(hb) }}</td>
              <td class="mono">{{ formatUtc(hb.last_seen_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sched-monitor {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.sched-toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
}

.sched-meta {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.sched-hint,
.sched-updated,
.sched-card-desc,
.sched-empty,
.pool-idle-line {
  color: var(--color-text-muted, #9aa0b8);
  font-size: 0.85rem;
  margin: 0;
}

.sched-actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.sched-auto-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.85rem;
  cursor: pointer;
}

.sched-error {
  color: #f87171;
  font-size: 0.9rem;
  margin: 0;
}

.sched-card {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 10px;
  padding: 1rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.sched-card-title {
  margin: 0;
  font-size: 1rem;
}

.sched-sub-title {
  margin: 0.35rem 0 0;
  font-size: 0.88rem;
  color: var(--color-text-muted, #b4bad0);
}

.pool-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 0.75rem;
}

.pool-item {
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  padding: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  background: rgba(0, 0, 0, 0.16);
}

.pool-item.busy {
  border-color: rgba(251, 191, 36, 0.45);
}

.pool-item.pressure {
  border-color: rgba(248, 113, 113, 0.55);
}

.pool-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
}

.pool-key {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-weight: 600;
  font-size: 0.9rem;
}

.pool-conns,
.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.conn-chip {
  font-size: 0.78rem;
  padding: 0.18rem 0.5rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.pool-leases {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.lease-line {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.78rem;
  color: #fbbf24;
}

.queue-body {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.queue-summary-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.stat-box {
  min-width: 120px;
  padding: 0.55rem 0.8rem;
  border-radius: 8px;
  background: rgba(0, 0, 0, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}

.stat-box-wide {
  flex: 1;
  min-width: 240px;
}

.stat-label {
  font-size: 0.75rem;
  color: var(--color-text-muted, #9aa0b8);
}

.stat-val {
  font-size: 0.95rem;
  font-weight: 600;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
}

.pill {
  display: inline-flex;
  align-items: center;
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  font-size: 0.74rem;
  font-weight: 600;
}

.pill-idle,
.pill-ok {
  background: rgba(34, 197, 94, 0.18);
  color: #4ade80;
}

.pill-busy,
.pill-warn,
.pill-ev-deferred {
  background: rgba(251, 191, 36, 0.18);
  color: #fbbf24;
}

.pill-pressure,
.pill-danger {
  background: rgba(248, 113, 113, 0.18);
  color: #f87171;
}

.pill-prio,
.pill-ev-acquired {
  background: rgba(129, 140, 248, 0.22);
  color: #a5b4fc;
}

.pill-ev-released,
.pill-neutral {
  background: rgba(255, 255, 255, 0.08);
  color: #d1d5db;
}

.table-wrap {
  overflow-x: auto;
}

.sched-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.82rem;
}

.sched-table th,
.sched-table td {
  padding: 0.45rem 0.55rem;
  border-bottom: 1px solid rgba(255, 255, 255, 0.07);
  text-align: left;
  vertical-align: top;
}

.sched-table th {
  color: var(--color-text-muted, #9aa0b8);
  font-weight: 500;
}

.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}

.err-cell {
  max-width: 340px;
  word-break: break-word;
  color: #fca5a5;
}
</style>
