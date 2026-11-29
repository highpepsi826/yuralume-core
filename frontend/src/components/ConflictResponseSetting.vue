<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { notification } from 'ant-design-vue'
import type { Character, ConflictResponseStyle } from '@/types/character'
import { updateCharacter } from '@/utils/api/characters'

const props = defineProps<{
  character: Character
}>()

const emit = defineEmits<{
  updated: [character: Character]
}>()

const { t } = useI18n()
const OPTIONS: ConflictResponseStyle[] = ['auto', 'soothe', 'assertive', 'cool']
const style = ref<ConflictResponseStyle>(
  props.character.conflict_response_style ?? 'auto',
)
const saving = ref(false)

watch(
  () => [
    props.character.id,
    props.character.conflict_response_style,
  ] as const,
  () => {
    if (!saving.value) {
      style.value = props.character.conflict_response_style ?? 'auto'
    }
  },
  { immediate: true },
)

async function onChange() {
  const next = style.value
  const previous = props.character.conflict_response_style ?? 'auto'
  if (next === previous || saving.value) return
  saving.value = true
  try {
    const updated = await updateCharacter(props.character.id, {
      conflict_response_style: next,
    })
    style.value = updated.conflict_response_style ?? next
    emit('updated', updated)
  } catch (error) {
    style.value = previous
    notification.error({
      message: t('playerSidebar.conflictResponse.saveFailed'),
      description: error instanceof Error
        ? error.message
        : t('playerSidebar.conflictResponse.saveFailedHint'),
      duration: 3,
    })
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="conflict-response-setting">
    <div class="conflict-response-head">
      <span class="conflict-response-title">
        {{ t('playerSidebar.conflictResponse.label') }}
      </span>
      <span v-if="saving" class="conflict-response-saving">
        {{ t('common.state.saving') }}
      </span>
    </div>
    <select
      v-model="style"
      class="conflict-response-select"
      :disabled="saving"
      @change="onChange"
    >
      <option v-for="option in OPTIONS" :key="option" :value="option">
        {{ t(`playerSidebar.conflictResponse.options.${option}.label`) }}
      </option>
    </select>
    <p class="conflict-response-hint">
      {{ t(`playerSidebar.conflictResponse.options.${style}.hint`) }}
    </p>
    <p class="conflict-response-hint">
      {{ t('playerSidebar.conflictResponse.hint') }}
    </p>
  </div>
</template>

<style scoped>
.conflict-response-setting {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.conflict-response-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.conflict-response-title {
  color: var(--color-text);
  font-size: 12px;
  font-weight: 600;
}

.conflict-response-saving {
  color: var(--color-text-secondary);
  font-size: 11px;
}

.conflict-response-select {
  min-height: 32px;
  padding: 4px 8px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.04);
  color: var(--color-text);
  font-size: 12px;
}

.conflict-response-hint {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 11px;
  line-height: 1.45;
}
</style>
