<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  getCharacterReplyStyle,
  updateCharacterReplyStyle,
  type ReplyPreferenceCatalogItem,
} from '@/utils/api/characterReplyStyle'

const props = defineProps<{
  characterId: string
  compact?: boolean
}>()

const emit = defineEmits<{
  saved: []
}>()

const { t } = useI18n()

const MAX_NOTE_CHARS = 300
const loading = ref(false)
const saving = ref(false)
const loadError = ref(false)
const message = ref('')
const isError = ref(false)

const authorNote = ref('')
const selectedPrefs = ref<string[]>([])
const appliesToNsfw = ref(false)
const catalog = ref<ReplyPreferenceCatalogItem[]>([])

const noteLen = computed(() => authorNote.value.length)

async function load() {
  if (!props.characterId) return
  loading.value = true
  loadError.value = false
  message.value = ''
  try {
    const res = await getCharacterReplyStyle(props.characterId)
    authorNote.value = res.author_note || ''
    selectedPrefs.value = [...(res.preferences || [])]
    appliesToNsfw.value = Boolean(res.applies_to_nsfw)
    catalog.value = res.catalog || []
  } catch {
    loadError.value = true
  } finally {
    loading.value = false
  }
}

function togglePref(id: string) {
  const idx = selectedPrefs.value.indexOf(id)
  if (idx >= 0) {
    selectedPrefs.value.splice(idx, 1)
  } else {
    selectedPrefs.value.push(id)
  }
}

async function save() {
  if (saving.value || loading.value || loadError.value) return
  saving.value = true
  message.value = ''
  isError.value = false
  try {
    const res = await updateCharacterReplyStyle(props.characterId, {
      author_note: authorNote.value.trim().slice(0, MAX_NOTE_CHARS),
      preferences: [...selectedPrefs.value],
      applies_to_nsfw: appliesToNsfw.value,
    })
    authorNote.value = res.author_note || ''
    selectedPrefs.value = [...(res.preferences || [])]
    appliesToNsfw.value = Boolean(res.applies_to_nsfw)
    message.value = t('replyStyle.saved')
    emit('saved')
  } catch {
    isError.value = true
    message.value = t('replyStyle.saveFailed')
  } finally {
    saving.value = false
  }
}

async function resetAll() {
  authorNote.value = ''
  selectedPrefs.value = []
  appliesToNsfw.value = false
  await save()
}

watch(() => props.characterId, () => {
  void load()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="reply-style-panel" :class="{ 'reply-style-panel--compact': compact }">
    <p v-if="loading" class="reply-style-hint">{{ t('replyStyle.loading') }}</p>
    <div v-else-if="loadError" class="reply-style-error">
      <span>{{ t('replyStyle.loadFailed') }}</span>
      <button type="button" class="reply-style-btn" @click="load">
        {{ t('replyStyle.retry') }}
      </button>
    </div>
    <template v-else>
      <div class="reply-style-group">
        <div class="reply-style-label">{{ t('replyStyle.preferencesLabel') }}</div>
        <div class="reply-style-chips">
          <button
            v-for="item in catalog"
            :key="item.id"
            type="button"
            class="reply-style-chip"
            :class="{ 'reply-style-chip--active': selectedPrefs.includes(item.id) }"
            :aria-pressed="selectedPrefs.includes(item.id)"
            @click="togglePref(item.id)"
          >
            <span>{{ t(item.label_key) }}</span>
            <span v-if="item.stage_only" class="reply-style-chip__tag">
              {{ t('replyStyle.stageOnlyTag') }}
            </span>
          </button>
        </div>
      </div>

      <div class="reply-style-group">
        <div class="reply-style-label-row">
          <label class="reply-style-label">{{ t('replyStyle.authorNoteLabel') }}</label>
          <span class="reply-style-counter">{{ noteLen }} / {{ MAX_NOTE_CHARS }}</span>
        </div>
        <textarea
          v-model="authorNote"
          class="reply-style-textarea"
          :maxlength="MAX_NOTE_CHARS"
          :rows="compact ? 3 : 4"
          :placeholder="t('replyStyle.authorNotePlaceholder')"
        />
      </div>

      <label class="reply-style-checkbox">
        <input v-model="appliesToNsfw" type="checkbox" />
        <span>{{ t('replyStyle.appliesToNsfw') }}</span>
      </label>

      <p class="reply-style-hint">{{ t('replyStyle.boundaryHint') }}</p>

      <div class="reply-style-actions">
        <button
          type="button"
          class="reply-style-btn reply-style-btn--ghost"
          :disabled="saving"
          @click="resetAll"
        >
          {{ t('replyStyle.reset') }}
        </button>
        <button
          type="button"
          class="reply-style-btn reply-style-btn--primary"
          :disabled="saving"
          @click="save"
        >
          {{ saving ? t('replyStyle.saving') : t('replyStyle.save') }}
        </button>
      </div>

      <p
        v-if="message"
        class="reply-style-status"
        :class="{ 'reply-style-status--error': isError }"
      >
        {{ message }}
      </p>
    </template>
  </div>
</template>

<style scoped>
.reply-style-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.reply-style-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.reply-style-label-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.reply-style-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--color-text);
}

.reply-style-counter {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.reply-style-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.reply-style-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 10px;
  border-radius: 999px;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.reply-style-chip--active {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 14%, transparent);
  color: var(--color-primary);
  font-weight: 600;
}

.reply-style-chip__tag {
  font-size: 10px;
  padding: 1px 5px;
  border-radius: 4px;
  background: color-mix(in srgb, var(--color-text-secondary) 16%, transparent);
  color: var(--color-text-secondary);
}

.reply-style-textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 8px 10px;
  background: var(--color-surface);
  color: var(--color-text);
  font-size: 13px;
  line-height: 1.5;
  resize: vertical;
}

.reply-style-checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--color-text);
  cursor: pointer;
}

.reply-style-hint {
  margin: 0;
  font-size: 12px;
  color: var(--color-text-secondary);
  line-height: 1.45;
}

.reply-style-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.reply-style-btn {
  padding: 6px 14px;
  border-radius: 8px;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
  color: var(--color-text);
  font-size: 13px;
  cursor: pointer;
}

.reply-style-btn--primary {
  border-color: var(--color-primary);
  background: var(--color-primary);
  color: #fff;
}

.reply-style-btn--ghost {
  background: transparent;
}

.reply-style-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.reply-style-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12px;
  color: var(--color-danger, #c0392b);
}

.reply-style-status {
  margin: 0;
  font-size: 12px;
  color: var(--color-primary);
}

.reply-style-status--error {
  color: var(--color-danger, #c0392b);
}
</style>
