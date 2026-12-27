<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  cancelWaitingPaintboxTasks,
  enqueuePaintboxTasks,
  extractPaintboxPrompts,
  getPaintboxState,
  type PaintboxAspect,
  type PaintboxExcerptInput,
  type PaintboxScope,
  type PaintboxTask,
} from '@/utils/api/paintbox'

const props = defineProps<{
  open: boolean
  scope: PaintboxScope
  targetId: string
  selectedItems: PaintboxExcerptInput[]
  tasks: PaintboxTask[]
  maxImagesPerWork: number
  imageCount: number
}>()

const emit = defineEmits<{
  close: []
  stateRefresh: []
  error: [message: string]
  clearSelection: []
}>()

const { t } = useI18n()
const aspect = ref<PaintboxAspect>('portrait')
const evictOldest = ref(true)
const extracting = ref(false)
const enqueueing = ref(false)
const cancelling = ref(false)
const statusNote = ref('')
const draftPrompts = reactive<Record<string, string>>({})

let pollTimer: number | null = null

const hasActiveTasks = computed(() =>
  props.tasks.some(task => task.status === 'waiting' || task.status === 'running'),
)

const waitingCount = computed(() =>
  props.tasks.filter(task => task.status === 'waiting').length,
)

const recentTasks = computed(() => props.tasks.slice(-10).reverse())

function stopPolling() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
}

watch(
  () => [props.open, hasActiveTasks.value] as const,
  ([isOpen, active]) => {
    if (isOpen && active) {
      if (pollTimer === null) {
        pollTimer = window.setInterval(async () => {
          emit('stateRefresh')
          try {
            const st = await getPaintboxState(props.scope, props.targetId)
            if (!st.tasks.some(task => task.status === 'waiting' || task.status === 'running')) {
              stopPolling()
            }
          } catch {
            /* ignore transient poll failures */
          }
        }, 2500)
      }
    } else {
      stopPolling()
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => stopPolling())

async function handleExtract() {
  if (!props.selectedItems.length || extracting.value) return
  extracting.value = true
  statusNote.value = ''
  try {
    const res = await extractPaintboxPrompts(props.scope, props.targetId, props.selectedItems)
    for (const item of res.items) {
      draftPrompts[item.anchor_key] = item.prompt
    }
    statusNote.value = t('paintbox.extractedCount', { n: res.items.length })
  } catch (err) {
    emit('error', err instanceof Error ? err.message : t('paintbox.extractFailed'))
  } finally {
    extracting.value = false
  }
}

async function handleEnqueue() {
  if (!props.selectedItems.length || enqueueing.value) return
  const payloadItems = props.selectedItems
    .map(item => ({
      anchor_key: item.anchor_key,
      excerpt: item.excerpt,
      prompt: (draftPrompts[item.anchor_key] || item.excerpt.slice(0, 300)).trim(),
      aspect: aspect.value,
      evict_oldest_non_active: evictOldest.value,
    }))
    .filter(item => item.prompt.length > 0)
  if (!payloadItems.length) return
  enqueueing.value = true
  statusNote.value = ''
  try {
    const res = await enqueuePaintboxTasks(props.scope, props.targetId, payloadItems)
    statusNote.value = t('paintbox.enqueuedCount', { n: res.tasks.length })
    emit('stateRefresh')
    emit('clearSelection')
  } catch (err) {
    emit('error', err instanceof Error ? err.message : t('paintbox.enqueueFailed'))
  } finally {
    enqueueing.value = false
  }
}

async function handleCancelWaiting() {
  if (cancelling.value || waitingCount.value === 0) return
  cancelling.value = true
  try {
    const res = await cancelWaitingPaintboxTasks(props.scope, props.targetId)
    statusNote.value = t('paintbox.cancelledCount', { n: res.cancelled_count })
    emit('stateRefresh')
  } catch (err) {
    emit('error', err instanceof Error ? err.message : t('paintbox.cancelFailed'))
  } finally {
    cancelling.value = false
  }
}
</script>

<template>
  <aside v-if="open" class="pb-drawer" role="dialog" :aria-label="t('paintbox.title')">
    <header class="pb-drawer__head">
      <div>
        <h4 class="pb-drawer__title">{{ t('paintbox.title') }}</h4>
        <div class="pb-drawer__meta">{{ imageCount }} / {{ maxImagesPerWork }}</div>
      </div>
      <button type="button" class="pb-drawer__close" @click="emit('close')">×</button>
    </header>

    <div class="pb-drawer__body">
      <p class="pb-drawer__hint">{{ t('paintbox.hint') }}</p>

      <div class="pb-drawer__row">
        <label class="pb-drawer__label">{{ t('paintbox.aspectLabel') }}</label>
        <select v-model="aspect" class="pb-drawer__select">
          <option value="portrait">{{ t('paintbox.aspectPortrait') }}</option>
          <option value="landscape">{{ t('paintbox.aspectLandscape') }}</option>
          <option value="square">{{ t('paintbox.aspectSquare') }}</option>
        </select>
      </div>

      <label class="pb-drawer__check">
        <input v-model="evictOldest" type="checkbox" />
        <span>{{ t('paintbox.evictOldest') }}</span>
      </label>

      <div v-if="!selectedItems.length" class="pb-drawer__empty">
        {{ t('paintbox.emptySelection') }}
      </div>

      <div v-else class="pb-drawer__list">
        <div v-for="item in selectedItems" :key="item.anchor_key" class="pb-drawer__item">
          <div class="pb-drawer__excerpt">{{ item.excerpt.slice(0, 90) }}</div>
          <textarea
            v-model="draftPrompts[item.anchor_key]"
            rows="3"
            class="pb-drawer__textarea"
            :placeholder="t('paintbox.promptPlaceholder')"
          />
        </div>
      </div>

      <div class="pb-drawer__actions">
        <button
          type="button"
          class="pb-drawer__btn"
          :disabled="!selectedItems.length || extracting"
          @click="handleExtract"
        >
          {{ extracting ? t('paintbox.extracting') : t('paintbox.extractBtn') }}
        </button>
        <button
          type="button"
          class="pb-drawer__btn pb-drawer__btn--primary"
          :disabled="!selectedItems.length || enqueueing"
          @click="handleEnqueue"
        >
          {{ enqueueing ? t('paintbox.enqueueing') : t('paintbox.enqueueBtn', { n: selectedItems.length }) }}
        </button>
      </div>

      <p v-if="statusNote" class="pb-drawer__note">{{ statusNote }}</p>

      <div v-if="recentTasks.length" class="pb-drawer__tasks">
        <div class="pb-drawer__tasks-head">
          <span>{{ t('paintbox.queueTitle') }}</span>
          <button
            v-if="waitingCount > 0"
            type="button"
            class="pb-drawer__link"
            :disabled="cancelling"
            @click="handleCancelWaiting"
          >
            {{ t('paintbox.cancelWaiting', { n: waitingCount }) }}
          </button>
        </div>
        <ul class="pb-drawer__task-list">
          <li v-for="task in recentTasks" :key="task.id" class="pb-drawer__task">
            <span class="pb-drawer__badge" :data-status="task.status">{{ t(`paintbox.status.${task.status}`) }}</span>
            <span class="pb-drawer__task-text">{{ task.prompt.slice(0, 48) }}</span>
            <span v-if="task.error" class="pb-drawer__task-err">{{ task.error }}</span>
          </li>
        </ul>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.pb-drawer {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  width: min(94vw, 390px);
  z-index: 60;
  display: flex;
  flex-direction: column;
  background: var(--color-surface, #161821);
  border-left: 1px solid var(--color-border);
  box-shadow: -8px 0 28px rgba(0, 0, 0, 0.35);
}

.pb-drawer__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid var(--color-border);
}

.pb-drawer__title {
  margin: 0;
  font-size: 15px;
}

.pb-drawer__meta {
  font-size: 11px;
  color: var(--color-text-secondary);
}

.pb-drawer__close {
  border: none;
  background: none;
  color: var(--color-text-secondary);
  font-size: 20px;
  cursor: pointer;
}

.pb-drawer__body {
  padding: 14px 16px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.pb-drawer__hint,
.pb-drawer__empty,
.pb-drawer__note {
  margin: 0;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.pb-drawer__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.pb-drawer__label,
.pb-drawer__check {
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.pb-drawer__select,
.pb-drawer__textarea {
  width: 100%;
  border-radius: 8px;
  border: 1px solid var(--color-border);
  background: rgba(255, 255, 255, 0.04);
  color: var(--color-text);
  padding: 6px 8px;
  font-size: 12px;
}

.pb-drawer__select {
  width: auto;
}

.pb-drawer__list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pb-drawer__item {
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pb-drawer__excerpt {
  font-size: 11px;
  color: var(--color-text-secondary);
}

.pb-drawer__actions {
  display: flex;
  gap: 8px;
}

.pb-drawer__btn {
  flex: 1;
  border: 1px solid var(--color-border);
  background: rgba(255, 255, 255, 0.06);
  color: var(--color-text);
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 12px;
  cursor: pointer;
}

.pb-drawer__btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.pb-drawer__btn--primary {
  background: var(--color-primary, #6d5dfc);
  border-color: transparent;
  color: #fff;
}

.pb-drawer__tasks {
  border-top: 1px solid var(--color-border);
  padding-top: 10px;
}

.pb-drawer__tasks-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  margin-bottom: 6px;
}

.pb-drawer__link {
  border: none;
  background: none;
  color: #fbbf24;
  font-size: 12px;
  cursor: pointer;
}

.pb-drawer__task-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pb-drawer__task {
  font-size: 11px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.pb-drawer__badge {
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
}

.pb-drawer__badge[data-status='completed'] {
  color: #4ade80;
}

.pb-drawer__badge[data-status='failed'] {
  color: #f87171;
}

.pb-drawer__badge[data-status='running'] {
  color: #60a5fa;
}

.pb-drawer__task-err {
  color: #f87171;
  width: 100%;
}
</style>
