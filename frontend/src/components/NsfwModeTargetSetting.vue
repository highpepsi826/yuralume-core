<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { notification } from 'ant-design-vue'
import {
  getAdminNsfwModeTarget,
  hasReasoningOverride,
  listImageProfiles,
  listProviderModels,
  setAdminNsfwModeTarget,
  type FeatureReasoningOverride,
  type ImageProfileSummary,
  type NsfwModeTarget,
  type NsfwSamplingOverride,
} from '@/utils/api/system'
import { UiButton, UiCombobox } from '@/components/ui'
import ReasoningOverrideFields from '@/components/ReasoningOverrideFields.vue'
import NsfwStructuralFeaturesFields from '@/components/NsfwStructuralFeaturesFields.vue'
import { providerConnectionLabel } from '@/utils/catalogLabels'
import {
  NSFW_IMAGE_GENERATION_OFF,
  hasSelectableNsfwTarget,
  imageProfileIdForSave,
  imageProfileSelectionFromTarget,
} from '@/utils/nsfwModeTarget'

const props = defineProps<{
  providers: string[]
  providersLoaded: boolean
}>()

const { t } = useI18n()

const loaded = ref(false)
const saving = ref(false)
const modelsLoading = ref(false)
const models = ref<string[]>([])
const imageProfiles = ref<ImageProfileSummary[]>([])
const selectedProviderId = ref('')
const selectedModelId = ref('')
const selectedImageProfileId = ref('')
/** Reasoning posture bound onto the NSFW target while the reroute is
 * active — null keeps the target connection's defaults. */
const selectedReasoning = ref<FeatureReasoningOverride | null>(null)
/** Feature keys that stay on the normal route while the mode is
 * active; empty (default) keeps every feature on the NSFW target. */
const selectedStructuralFeatures = ref<string[]>([])
/** Optional per-call sampling overrides for main chat prose while NSFW mode is active. */
const samplingTemperature = ref<string>('')
const samplingTopP = ref<string>('')
const samplingPresencePenalty = ref<string>('')
const samplingFrequencyPenalty = ref<string>('')
/** Single-slot local model friendly mode (I-47 Phase 5). */
const localFriendly = ref(false)
const maxTokens = ref<string>('')
const requestTimeoutSeconds = ref<string>('')
const maxHistoryMessages = ref<string>('')
const maxMemories = ref<string>('')
const configured = ref(false)

function numOrNull(raw: string): number | null {
  const trimmed = raw.trim()
  if (!trimmed) return null
  const parsed = Number(trimmed)
  return Number.isFinite(parsed) ? parsed : null
}

function intOrNull(raw: string): number | null {
  const parsed = numOrNull(raw)
  return parsed === null ? null : Math.round(parsed)
}

function strFromNum(val: number | null | undefined): string {
  return val === null || val === undefined ? '' : String(val)
}

function buildSamplingPayload(): NsfwSamplingOverride | null {
  const temperature = numOrNull(samplingTemperature.value)
  const top_p = numOrNull(samplingTopP.value)
  const presence_penalty = numOrNull(samplingPresencePenalty.value)
  const frequency_penalty = numOrNull(samplingFrequencyPenalty.value)
  if (
    temperature === null
    && top_p === null
    && presence_penalty === null
    && frequency_penalty === null
  ) {
    return null
  }
  return { temperature, top_p, presence_penalty, frequency_penalty }
}

const hasSelectableTarget = computed(() => hasSelectableNsfwTarget({
  llmProviderId: selectedProviderId.value,
  llmModelId: selectedModelId.value,
  imageProfileSelection: selectedImageProfileId.value,
}))

const imageGenerationOff = computed(() => (
  selectedImageProfileId.value === NSFW_IMAGE_GENERATION_OFF
))

function applyTarget(nextTarget: NsfwModeTarget | null): void {
  if (!nextTarget) return
  selectedProviderId.value = nextTarget.llm_provider_id
  selectedModelId.value = nextTarget.llm_model_id
  selectedImageProfileId.value
    = imageProfileSelectionFromTarget(nextTarget.image_profile_id)
  selectedReasoning.value = nextTarget.reasoning ?? null
  selectedStructuralFeatures.value = [...(nextTarget.structural_features ?? [])]
  samplingTemperature.value = strFromNum(nextTarget.sampling?.temperature)
  samplingTopP.value = strFromNum(nextTarget.sampling?.top_p)
  samplingPresencePenalty.value = strFromNum(nextTarget.sampling?.presence_penalty)
  samplingFrequencyPenalty.value = strFromNum(nextTarget.sampling?.frequency_penalty)
  localFriendly.value = Boolean(nextTarget.local_friendly)
  maxTokens.value = strFromNum(nextTarget.max_tokens)
  requestTimeoutSeconds.value = strFromNum(nextTarget.request_timeout_seconds)
  maxHistoryMessages.value = strFromNum(nextTarget.max_history_messages)
  maxMemories.value = strFromNum(nextTarget.max_memories)
}

async function loadModels(providerId: string, preferredModelId: string | null = null): Promise<void> {
  models.value = []
  if (!providerId) {
    selectedModelId.value = ''
    return
  }
  modelsLoading.value = true
  try {
    const nextModels = await listProviderModels(providerId)
    models.value = nextModels
    selectedModelId.value = preferredModelId && nextModels.includes(preferredModelId)
      ? preferredModelId
      : nextModels[0] ?? ''
  } catch (error) {
    selectedModelId.value = ''
    notification.error({
      message: t('nsfwModeTargetSetting.errors.modelsLoadFailed'),
      description: error instanceof Error ? error.message : String(error),
      duration: 4,
    })
  } finally {
    modelsLoading.value = false
  }
}

async function loadAll(): Promise<void> {
  if (!props.providersLoaded) return
  loaded.value = false
  try {
    const [profileList, pref] = await Promise.all([
      listImageProfiles(),
      getAdminNsfwModeTarget(),
    ])
    imageProfiles.value = profileList
    configured.value = pref.configured
    const existingTarget = pref.target
    if (existingTarget) {
      applyTarget(existingTarget)
    } else {
      selectedProviderId.value = props.providers[0] ?? ''
      selectedImageProfileId.value = profileList[0]?.id ?? ''
    }
    await loadModels(selectedProviderId.value, existingTarget?.llm_model_id ?? null)
  } catch (error) {
    notification.error({
      message: t('nsfwModeTargetSetting.errors.loadFailed'),
      description: error instanceof Error ? error.message : String(error),
      duration: 4,
    })
  } finally {
    loaded.value = true
  }
}

async function handleProviderChange(event: Event): Promise<void> {
  const providerId = (event.target as HTMLSelectElement).value
  selectedProviderId.value = providerId
  await loadModels(providerId)
}

async function saveTarget(): Promise<void> {
  if (!hasSelectableTarget.value) {
    notification.warning({
      message: t('nsfwModeTargetSetting.errors.targetRequired'),
      duration: 3,
    })
    return
  }
  saving.value = true
  try {
    const result = await setAdminNsfwModeTarget({
      llm_provider_id: selectedProviderId.value,
      llm_model_id: selectedModelId.value,
      image_profile_id: imageProfileIdForSave(selectedImageProfileId.value),
      reasoning: hasReasoningOverride(selectedReasoning.value)
        ? selectedReasoning.value
        : null,
      structural_features: [...selectedStructuralFeatures.value],
      sampling: buildSamplingPayload(),
      local_friendly: localFriendly.value,
      max_tokens: intOrNull(maxTokens.value),
      request_timeout_seconds: intOrNull(requestTimeoutSeconds.value),
      max_history_messages: intOrNull(maxHistoryMessages.value),
      max_memories: intOrNull(maxMemories.value),
    })
    configured.value = result.configured
    applyTarget(result.target)
    notification.success({
      message: t('nsfwModeTargetSetting.notifications.saved'),
      duration: 2,
    })
  } catch (error) {
    notification.error({
      message: t('nsfwModeTargetSetting.errors.saveFailed'),
      description: error instanceof Error ? error.message : String(error),
      duration: 4,
    })
  } finally {
    saving.value = false
  }
}

onMounted(loadAll)

watch(() => props.providersLoaded, (next) => {
  if (next && !loaded.value) {
    void loadAll()
  }
})
</script>

<template>
  <div class="nsfw-mode-target-setting">
    <p class="hint">{{ t('nsfwModeTargetSetting.hint') }}</p>

    <div v-if="!loaded || !providersLoaded" class="loading-hint">
      {{ t('common.state.loading') }}
    </div>

    <div v-else class="target-grid">
      <label class="target-field">
        <span class="field-label">{{ t('nsfwModeTargetSetting.fields.provider') }}</span>
        <select
          v-model="selectedProviderId"
          class="field-select"
          :disabled="saving || providers.length === 0"
          @change="handleProviderChange"
        >
          <option v-if="providers.length === 0" value="">
            {{ t('nsfwModeTargetSetting.empty.providers') }}
          </option>
          <option v-for="provider in providers" :key="provider" :value="provider">
            {{ provider }}
          </option>
        </select>
      </label>

      <label class="target-field">
        <span class="field-label">{{ t('nsfwModeTargetSetting.fields.model') }}</span>
        <UiCombobox
          v-model="selectedModelId"
          :options="models"
          :loading="modelsLoading"
          :disabled="saving"
          :placeholder="models.length === 0 && !modelsLoading
            ? t('nsfwModeTargetSetting.empty.models')
            : t('nsfwModeTargetSetting.fields.model')"
          :aria-label="t('nsfwModeTargetSetting.fields.model')"
        />
      </label>

      <label class="target-field">
        <span class="field-label">{{ t('nsfwModeTargetSetting.fields.imageProfile') }}</span>
        <select
          v-model="selectedImageProfileId"
          class="field-select"
          :disabled="saving"
        >
          <option v-if="imageProfiles.length === 0" value="">
            {{ t('nsfwModeTargetSetting.empty.imageProfiles') }}
          </option>
          <option
            v-for="profile in imageProfiles"
            :key="profile.id"
            :value="profile.id"
          >
            {{ providerConnectionLabel(t, profile.label) }}
          </option>
          <option :value="NSFW_IMAGE_GENERATION_OFF">
            {{ t('nsfwModeTargetSetting.options.imageGenerationOff') }}
          </option>
        </select>
        <span v-if="imageGenerationOff" class="field-hint">
          {{ t('nsfwModeTargetSetting.hints.imageDisabled') }}
        </span>
      </label>
    </div>

    <ReasoningOverrideFields
      v-if="loaded && providersLoaded"
      v-model="selectedReasoning"
    />

    <div v-if="loaded && providersLoaded" class="nsfw-extra-panel">
      <div class="nsfw-extra-title">{{ t('nsfwModeTargetSetting.sampling.title') }}</div>
      <p class="hint">{{ t('nsfwModeTargetSetting.sampling.hint') }}</p>
      <div class="target-grid target-grid--four">
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.sampling.temperature') }}</span>
          <input
            v-model="samplingTemperature"
            type="number"
            step="0.05"
            min="0"
            max="2"
            class="field-input"
            placeholder="0.85–0.95"
            :disabled="saving"
          >
        </label>
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.sampling.topP') }}</span>
          <input
            v-model="samplingTopP"
            type="number"
            step="0.01"
            min="0"
            max="1"
            class="field-input"
            placeholder="0.90–0.95"
            :disabled="saving"
          >
        </label>
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.sampling.presencePenalty') }}</span>
          <input
            v-model="samplingPresencePenalty"
            type="number"
            step="0.05"
            min="-2"
            max="2"
            class="field-input"
            placeholder="0.2–0.4"
            :disabled="saving"
          >
        </label>
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.sampling.frequencyPenalty') }}</span>
          <input
            v-model="samplingFrequencyPenalty"
            type="number"
            step="0.05"
            min="-2"
            max="2"
            class="field-input"
            placeholder="0"
            :disabled="saving"
          >
        </label>
      </div>
    </div>

    <div v-if="loaded && providersLoaded" class="nsfw-extra-panel">
      <div class="nsfw-extra-title">{{ t('nsfwModeTargetSetting.localFriendly.title') }}</div>
      <label class="nsfw-toggle-row">
        <input v-model="localFriendly" type="checkbox" :disabled="saving">
        <span>{{ t('nsfwModeTargetSetting.localFriendly.enable') }}</span>
      </label>
      <p class="hint">{{ t('nsfwModeTargetSetting.localFriendly.hint') }}</p>
      <div class="target-grid target-grid--four">
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.localFriendly.maxTokens') }}</span>
          <input
            v-model="maxTokens"
            type="number"
            step="64"
            min="128"
            max="8192"
            class="field-input"
            placeholder="1024–1536"
            :disabled="saving"
          >
        </label>
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.localFriendly.requestTimeoutSeconds') }}</span>
          <input
            v-model="requestTimeoutSeconds"
            type="number"
            step="30"
            min="60"
            max="900"
            class="field-input"
            placeholder="300"
            :disabled="saving"
          >
        </label>
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.localFriendly.maxHistoryMessages') }}</span>
          <input
            v-model="maxHistoryMessages"
            type="number"
            step="1"
            min="4"
            max="16"
            class="field-input"
            placeholder="12"
            :disabled="saving"
          >
        </label>
        <label class="target-field">
          <span class="field-label">{{ t('nsfwModeTargetSetting.localFriendly.maxMemories') }}</span>
          <input
            v-model="maxMemories"
            type="number"
            step="1"
            min="0"
            max="10"
            class="field-input"
            placeholder="8"
            :disabled="saving"
          >
        </label>
      </div>
    </div>

    <NsfwStructuralFeaturesFields
      v-if="loaded && providersLoaded"
      v-model="selectedStructuralFeatures"
      :disabled="saving"
    />

    <div class="target-actions">
      <span
        class="target-state"
        :class="{ 'is-configured': configured }"
      >
        {{
          configured
            ? t('nsfwModeTargetSetting.status.configured')
            : t('nsfwModeTargetSetting.status.unconfigured')
        }}
      </span>
      <UiButton
        variant="primary"
        :loading="saving"
        :disabled="!loaded || !hasSelectableTarget"
        @click="saveTarget"
      >
        {{ t('nsfwModeTargetSetting.actions.save') }}
      </UiButton>
    </div>
  </div>
</template>

<style scoped>
.nsfw-mode-target-setting {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.hint,
.loading-hint {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: 12px;
  line-height: 1.5;
}

.target-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.target-grid--four {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.nsfw-extra-panel {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 10px;
  border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.08));
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.02);
}

.nsfw-extra-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.nsfw-toggle-row {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--color-text-primary);
  cursor: pointer;
}

.field-input {
  width: 100%;
  padding: 6px 8px;
  border: 1px solid var(--color-border-subtle, rgba(255, 255, 255, 0.14));
  border-radius: 6px;
  background: var(--color-bg-input, rgba(0, 0, 0, 0.2));
  color: var(--color-text-primary);
  font-size: 12px;
}

.target-field {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.target-actions {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.target-state {
  color: var(--color-text-secondary);
  font-size: 12px;
}

.target-state.is-configured {
  color: #b8c2d6;
}

@media (max-width: 820px) {
  .target-grid,
  .target-grid--four {
    grid-template-columns: 1fr;
  }
}
</style>
