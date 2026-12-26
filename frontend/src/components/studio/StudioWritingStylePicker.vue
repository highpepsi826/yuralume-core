<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import UiButton from '@/components/ui/UiButton.vue'
import {
  DEFAULT_STUDIO_NSFW_STYLE_OPTIONS,
  NSFW_STUDIO_STYLE_PRESETS,
  SFW_STUDIO_STYLE_PRESETS,
  STUDIO_CUSTOM_STYLE_MAX_CHARS,
  STUDIO_STYLE_SAMPLE_MAX_CHARS,
  updateStudioWritingStyle,
  type StudioNsfwStyleOptions,
  type StudioWritingStyle,
  type StudioWritingStyleMode,
  type StudioWritingStylePreset,
} from '@/utils/api/studioWritingStyle'
import type { StudioContentMode } from '@/types/fusionStory'

const props = withDefaults(defineProps<{
  modelValue: StudioWritingStyle
  contentMode?: StudioContentMode
}>(), {
  contentMode: 'normal',
})

const emit = defineEmits<{
  'update:modelValue': [value: StudioWritingStyle]
}>()

const { t } = useI18n()

const expanded = ref(false)
const savingDefault = ref(false)
const saveFeedback = ref<'saved' | 'error' | null>(null)

const styleMode = computed<StudioWritingStyleMode>(() =>
  props.contentMode === 'nsfw' ? 'nsfw' : 'sfw',
)
const activePresets = computed<readonly StudioWritingStylePreset[]>(() =>
  styleMode.value === 'nsfw' ? NSFW_STUDIO_STYLE_PRESETS : SFW_STUDIO_STYLE_PRESETS,
)
const nsfwOptions = computed<StudioNsfwStyleOptions>(() => ({
  ...DEFAULT_STUDIO_NSFW_STYLE_OPTIONS,
  ...(props.modelValue.nsfw_options ?? {}),
}))

const currentPresetLabel = computed(() =>
  t(`studio.writingStyle.presets.${props.modelValue.preset}.label`),
)

function patch(partial: Partial<StudioWritingStyle>): void {
  saveFeedback.value = null
  emit('update:modelValue', { ...props.modelValue, ...partial })
}

function patchNsfwOption(key: keyof StudioNsfwStyleOptions, checked: boolean): void {
  patch({
    nsfw_options: {
      ...nsfwOptions.value,
      [key]: checked,
    },
  })
}

function selectPreset(preset: StudioWritingStylePreset): void {
  patch({ preset })
}

async function handleSaveDefault(): Promise<void> {
  savingDefault.value = true
  saveFeedback.value = null
  try {
    const saved = await updateStudioWritingStyle(props.modelValue, styleMode.value)
    emit('update:modelValue', saved)
    saveFeedback.value = 'saved'
  } catch {
    saveFeedback.value = 'error'
  } finally {
    savingDefault.value = false
  }
}
</script>

<template>
  <div class="style-picker">
    <button
      type="button"
      class="style-picker__toggle"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span class="style-picker__toggle-left">
        <span class="style-picker__label">{{ t('studio.writingStyle.label') }}</span>
        <span class="style-picker__badge">{{ currentPresetLabel }}</span>
      </span>
      <span class="style-picker__chevron" :data-open="expanded">▾</span>
    </button>

    <div v-if="expanded" class="style-picker__body">
      <div class="style-picker__presets" role="radiogroup" :aria-label="t('studio.writingStyle.presetGroupLabel')">
        <button
          v-for="preset in activePresets"
          :key="preset"
          type="button"
          class="style-picker__chip"
          :data-active="modelValue.preset === preset"
          @click="selectPreset(preset)"
        >
          {{ t(`studio.writingStyle.presets.${preset}.label`) }}
        </button>
      </div>
      <p class="field-hint style-picker__hint">
        {{ t(`studio.writingStyle.presets.${modelValue.preset}.hint`) }}
      </p>

      <div v-if="styleMode === 'nsfw'" class="style-picker__nsfw-opts">
        <span class="field-label">{{ t('studio.writingStyle.nsfwOptions.title') }}</span>
        <label class="style-picker__check">
          <input
            type="checkbox"
            :checked="nsfwOptions.explicit_lexicon"
            @change="patchNsfwOption('explicit_lexicon', ($event.target as HTMLInputElement).checked)"
          >
          <span>{{ t('studio.writingStyle.nsfwOptions.explicitLexicon') }}</span>
        </label>
        <label class="style-picker__check">
          <input
            type="checkbox"
            :checked="nsfwOptions.onomatopoeia"
            @change="patchNsfwOption('onomatopoeia', ($event.target as HTMLInputElement).checked)"
          >
          <span>{{ t('studio.writingStyle.nsfwOptions.onomatopoeia') }}</span>
        </label>
        <label class="style-picker__check">
          <input
            type="checkbox"
            :checked="nsfwOptions.dirty_talk_and_inner"
            @change="patchNsfwOption('dirty_talk_and_inner', ($event.target as HTMLInputElement).checked)"
          >
          <span>{{ t('studio.writingStyle.nsfwOptions.dirtyTalkAndInner') }}</span>
        </label>
      </div>

      <div class="style-picker__field">
        <div class="style-picker__field-head">
          <label class="field-label">{{ t('studio.writingStyle.customLabel') }}</label>
          <span class="style-picker__counter">
            {{ modelValue.custom_instructions.length }}/{{ STUDIO_CUSTOM_STYLE_MAX_CHARS }}
          </span>
        </div>
        <textarea
          class="field-textarea"
          rows="2"
          :maxlength="STUDIO_CUSTOM_STYLE_MAX_CHARS"
          :value="modelValue.custom_instructions"
          :placeholder="t('studio.writingStyle.customPlaceholder')"
          @input="patch({ custom_instructions: ($event.target as HTMLTextAreaElement).value })"
        />
      </div>

      <div class="style-picker__field">
        <div class="style-picker__field-head">
          <label class="field-label">{{ t('studio.writingStyle.sampleLabel') }}</label>
          <span class="style-picker__counter">
            {{ modelValue.style_sample.length }}/{{ STUDIO_STYLE_SAMPLE_MAX_CHARS }}
          </span>
        </div>
        <textarea
          class="field-textarea"
          rows="3"
          :maxlength="STUDIO_STYLE_SAMPLE_MAX_CHARS"
          :value="modelValue.style_sample"
          :placeholder="t('studio.writingStyle.samplePlaceholder')"
          @input="patch({ style_sample: ($event.target as HTMLTextAreaElement).value })"
        />
        <p class="field-hint">{{ t('studio.writingStyle.sampleHint') }}</p>
      </div>

      <div class="style-picker__actions">
        <UiButton
          variant="secondary"
          size="sm"
          :loading="savingDefault"
          @click="handleSaveDefault"
        >
          {{ t('studio.writingStyle.saveDefault') }}
        </UiButton>
        <span v-if="saveFeedback === 'saved'" class="style-picker__feedback style-picker__feedback--ok">
          {{ t('studio.writingStyle.savedDefault') }}
        </span>
        <span v-else-if="saveFeedback === 'error'" class="style-picker__feedback style-picker__feedback--err">
          {{ t('studio.writingStyle.saveDefaultFailed') }}
        </span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.style-picker {
  border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.12));
  border-radius: 10px;
  background: var(--surface-subtle, rgba(255, 255, 255, 0.03));
  overflow: hidden;
}

.style-picker__toggle {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.65rem 0.85rem;
  background: transparent;
  border: 0;
  color: inherit;
  cursor: pointer;
  text-align: left;
}

.style-picker__toggle-left {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.style-picker__nsfw-opts {
  display: grid;
  gap: 6px;
  padding: 10px;
  border-radius: 8px;
  border: 1px solid rgba(var(--color-primary-rgb), 0.25);
  background: rgba(var(--color-primary-rgb), 0.06);
}

.style-picker__check {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--color-text-secondary);
  cursor: pointer;
}

.style-picker__label {
  font-size: 0.875rem;
  font-weight: 600;
}

.style-picker__badge {
  font-size: 0.75rem;
  padding: 0.15rem 0.5rem;
  border-radius: 999px;
  background: var(--accent-soft, rgba(120, 140, 255, 0.18));
  color: var(--accent-text, inherit);
}

.style-picker__chevron {
  transition: transform 0.15s ease;
  opacity: 0.75;
}

.style-picker__chevron[data-open='true'] {
  transform: rotate(180deg);
}

.style-picker__body {
  padding: 0 0.85rem 0.85rem;
  display: flex;
  flex-direction: column;
  gap: 0.65rem;
}

.style-picker__presets {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.style-picker__chip {
  padding: 0.3rem 0.65rem;
  font-size: 0.8125rem;
  border-radius: 999px;
  border: 1px solid var(--border-subtle, rgba(255, 255, 255, 0.16));
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.style-picker__chip[data-active='true'] {
  border-color: var(--accent, #7c8cff);
  background: var(--accent-soft, rgba(120, 140, 255, 0.22));
  font-weight: 600;
}

.style-picker__hint {
  margin: 0;
}

.style-picker__field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.style-picker__field-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.style-picker__counter {
  font-size: 0.75rem;
  opacity: 0.65;
  font-variant-numeric: tabular-nums;
}

.style-picker__actions {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  flex-wrap: wrap;
}

.style-picker__feedback {
  font-size: 0.8125rem;
}

.style-picker__feedback--ok {
  color: var(--color-success, #4ade80);
}

.style-picker__feedback--err {
  color: var(--color-danger, #f87171);
}
</style>
