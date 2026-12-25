<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { useNsfwMode } from '@/composables/useNsfwMode'
import type {
  StudioContentMode,
  StudioExecutionProfile,
} from '@/types/fusionStory'

const props = withDefaults(defineProps<{
  contentMode: StudioContentMode
  executionProfile: StudioExecutionProfile
  showImageDisabledHint?: boolean
}>(), {
  showImageDisabledHint: false,
})

const emit = defineEmits<{
  (e: 'update:contentMode', value: StudioContentMode): void
  (e: 'update:executionProfile', value: StudioExecutionProfile): void
}>()

const { t } = useI18n()
const { configured, locked, target, status, loadNsfwMode } = useNsfwMode()

onMounted(() => {
  if (status.value === null) {
    void loadNsfwMode()
  }
})

const available = computed(() => !locked.value && configured.value)
const isNsfw = computed(() => props.contentMode === 'nsfw')
const imageDisabled = computed(
  () => props.showImageDisabledHint && target.value !== null && target.value.image_profile_id == null,
)

function toggleNsfw(event: Event): void {
  const checked = (event.target as HTMLInputElement).checked
  emit('update:contentMode', checked ? 'nsfw' : 'normal')
}

function selectProfile(profile: StudioExecutionProfile): void {
  emit('update:executionProfile', profile)
}
</script>

<template>
  <div v-if="available" class="studio-nsfw-options">
    <label class="studio-nsfw-options__toggle">
      <input
        type="checkbox"
        :checked="isNsfw"
        @change="toggleNsfw"
      >
      <span class="studio-nsfw-options__title">{{ t('studio.nsfw.toggleLabel') }}</span>
    </label>
    <p class="studio-nsfw-options__hint">
      {{ t('studio.nsfw.toggleHint') }}
    </p>

    <div v-if="isNsfw" class="studio-nsfw-options__body">
      <span class="studio-nsfw-options__label">{{ t('studio.nsfw.executionProfileLabel') }}</span>
      <div class="studio-nsfw-options__pills">
        <button
          type="button"
          class="studio-nsfw-options__pill"
          :class="{ 'is-active': executionProfile === 'auto' }"
          @click="selectProfile('auto')"
        >
          {{ t('studio.nsfw.profileAuto') }}
        </button>
        <button
          type="button"
          class="studio-nsfw-options__pill"
          :class="{ 'is-active': executionProfile === 'local_serial' }"
          @click="selectProfile('local_serial')"
        >
          {{ t('studio.nsfw.profileLocalSerial') }}
        </button>
      </div>
      <p v-if="imageDisabled" class="studio-nsfw-options__warn">
        {{ t('studio.nsfw.imageDisabledHint') }}
      </p>
    </div>
  </div>
</template>

<style scoped>
.studio-nsfw-options {
  display: grid;
  gap: 6px;
  padding: 12px;
  border-radius: 8px;
  border: 1px solid rgba(var(--color-primary-rgb), 0.25);
  background: rgba(var(--color-surface-rgb, 24, 18, 48), 0.45);
}

.studio-nsfw-options__toggle {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: var(--color-text);
  font-size: var(--font-sm);
  font-weight: 600;
}

.studio-nsfw-options__hint,
.studio-nsfw-options__warn {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--color-text-secondary);
}

.studio-nsfw-options__warn {
  color: var(--color-warning, #f0b464);
}

.studio-nsfw-options__body {
  display: grid;
  gap: 6px;
  margin-top: 4px;
}

.studio-nsfw-options__label {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.studio-nsfw-options__pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.studio-nsfw-options__pill {
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid rgba(var(--color-primary-rgb), 0.35);
  background: transparent;
  color: var(--color-text-secondary);
  font-size: 12px;
  cursor: pointer;
}

.studio-nsfw-options__pill.is-active {
  background: rgba(var(--color-primary-rgb), 0.28);
  border-color: rgba(var(--color-primary-rgb), 0.8);
  color: var(--color-text);
  font-weight: 600;
}
</style>
