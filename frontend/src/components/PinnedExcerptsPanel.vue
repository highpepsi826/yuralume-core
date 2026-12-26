<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  createPinnedExcerpt,
  deletePinnedExcerpt,
  listPinnedExcerpts,
  type PinnedExcerptItem,
} from '@/utils/api/pinnedExcerpts'
import { UiButton } from '@/components/ui'

const props = defineProps<{
  characterId: string
}>()

const { t } = useI18n()

const items = ref<PinnedExcerptItem[]>([])
const maxItems = ref(3)
const maxChars = ref(200)
const loading = ref(false)
const busy = ref(false)
const errorMsg = ref<string | null>(null)
const draft = ref('')

const canAdd = computed(() => (
  !busy.value
  && items.value.length < maxItems.value
  && draft.value.trim().length > 0
  && draft.value.trim().length <= maxChars.value
))

async function load() {
  if (!props.characterId) {
    items.value = []
    return
  }
  loading.value = true
  errorMsg.value = null
  try {
    const res = await listPinnedExcerpts(props.characterId)
    items.value = res.items || []
    maxItems.value = res.max_items || 3
    maxChars.value = res.max_chars || 200
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : t('pinnedExcerpts.loadFailed')
  } finally {
    loading.value = false
  }
}

async function addExcerpt() {
  if (!canAdd.value || !props.characterId) return
  busy.value = true
  errorMsg.value = null
  try {
    const res = await createPinnedExcerpt(props.characterId, {
      content: draft.value.trim().slice(0, maxChars.value),
    })
    items.value = res.items || []
    draft.value = ''
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : t('pinnedExcerpts.saveFailed')
  } finally {
    busy.value = false
  }
}

async function removeExcerpt(id: string) {
  if (busy.value || !props.characterId) return
  busy.value = true
  errorMsg.value = null
  try {
    const res = await deletePinnedExcerpt(props.characterId, id)
    items.value = res.items || []
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : t('pinnedExcerpts.deleteFailed')
  } finally {
    busy.value = false
  }
}

watch(() => props.characterId, () => {
  void load()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="pinned-excerpts">
    <div class="pinned-excerpts__head">
      <h4 class="pinned-excerpts__title">{{ t('pinnedExcerpts.title') }}</h4>
      <span class="pinned-excerpts__count">{{ items.length }} / {{ maxItems }}</span>
    </div>
    <p class="pinned-excerpts__hint">{{ t('pinnedExcerpts.hint', { max: maxItems, chars: maxChars }) }}</p>

    <div v-if="loading" class="pinned-excerpts__status">{{ t('pinnedExcerpts.loading') }}</div>
    <div v-else-if="items.length === 0" class="pinned-excerpts__empty">
      {{ t('pinnedExcerpts.empty') }}
    </div>
    <ul v-else class="pinned-excerpts__list">
      <li v-for="item in items" :key="item.id" class="pinned-excerpts__item">
        <div class="pinned-excerpts__body">
          <span v-if="item.content_mode === 'nsfw'" class="pinned-excerpts__badge">NSFW</span>
          <span class="pinned-excerpts__text">{{ item.content }}</span>
        </div>
        <button
          type="button"
          class="pinned-excerpts__remove"
          :disabled="busy"
          :aria-label="t('pinnedExcerpts.remove')"
          @click="removeExcerpt(item.id)"
        >×</button>
      </li>
    </ul>

    <div v-if="items.length < maxItems" class="pinned-excerpts__add">
      <textarea
        v-model="draft"
        class="pinned-excerpts__input"
        :maxlength="maxChars"
        rows="2"
        :placeholder="t('pinnedExcerpts.placeholder')"
      />
      <div class="pinned-excerpts__add-row">
        <span class="pinned-excerpts__chars">{{ draft.length }} / {{ maxChars }}</span>
        <UiButton size="sm" :disabled="!canAdd" :loading="busy" @click="addExcerpt">
          {{ t('pinnedExcerpts.add') }}
        </UiButton>
      </div>
    </div>
    <p v-else class="pinned-excerpts__full">{{ t('pinnedExcerpts.limitReached', { max: maxItems }) }}</p>

    <p v-if="errorMsg" class="pinned-excerpts__error">{{ errorMsg }}</p>
  </section>
</template>

<style scoped>
.pinned-excerpts {
  padding: 12px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.02);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pinned-excerpts__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.pinned-excerpts__title {
  margin: 0;
  font-size: 13px;
  font-weight: 600;
}

.pinned-excerpts__count,
.pinned-excerpts__chars {
  font-size: 11px;
  color: var(--color-text-muted);
}

.pinned-excerpts__hint,
.pinned-excerpts__status,
.pinned-excerpts__empty,
.pinned-excerpts__full {
  margin: 0;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.pinned-excerpts__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pinned-excerpts__item {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid var(--color-border);
}

.pinned-excerpts__body {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  line-height: 1.45;
  word-break: break-word;
}

.pinned-excerpts__badge {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(244, 63, 94, 0.16);
  color: #fb7185;
  border: 1px solid rgba(244, 63, 94, 0.35);
}

.pinned-excerpts__remove {
  flex-shrink: 0;
  border: none;
  background: transparent;
  color: var(--color-text-muted);
  cursor: pointer;
  font-size: 16px;
  line-height: 1;
  padding: 0 4px;
}

.pinned-excerpts__remove:hover:not(:disabled) {
  color: var(--color-text);
}

.pinned-excerpts__add {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pinned-excerpts__input {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-surface);
  color: var(--color-text);
  padding: 8px;
  font-size: 12px;
  resize: vertical;
}

.pinned-excerpts__add-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.pinned-excerpts__error {
  margin: 0;
  font-size: 12px;
  color: #f87171;
}
</style>
