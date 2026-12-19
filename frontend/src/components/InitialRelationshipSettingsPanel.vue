<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { Character, InitialRelationshipPayload } from '@/types/character'
import { UiButton } from '@/components/ui'
import InitialRelationshipWizardModal from './InitialRelationshipWizardModal.vue'
import {
  getInitialRelationship,
  updateInitialRelationship,
} from '@/utils/api/characters'
import {
  evaluateRelationshipState,
  getRelationshipState,
  updateRelationshipState,
  type RelationshipStateResponse,
} from '@/utils/api/relationshipState'

const props = defineProps<{
  character: Character
}>()

const { t } = useI18n()
const seed = ref<InitialRelationshipPayload | null>(null)
const currentState = ref<RelationshipStateResponse | null>(null)
const loading = ref(false)
const saving = ref(false)
const stateBusy = ref(false)
const editorVisible = ref(false)
const editingState = ref(false)
const loadError = ref<string | null>(null)
const saveError = ref<string | null>(null)
const successFeedback = ref<string | null>(null)
const stateFeedback = ref<string | null>(null)
const stateError = ref<string | null>(null)

const draftLabel = ref('')
const draftTone = ref('')
const draftBoundary = ref('')
const draftLiving = ref('')
const draftSummary = ref('')

const stateStatusText = computed(() => {
  if (!currentState.value?.has_state) {
    return t('characterEdit.relationshipState.statusFollowingOrigin')
  }
  return currentState.value.manual_lock
    ? t('characterEdit.relationshipState.statusLocked')
    : t('characterEdit.relationshipState.statusAuto')
})

function syncDraftFromState() {
  draftLabel.value = currentState.value?.current_relationship_label || ''
  draftTone.value = currentState.value?.current_tone_distance || ''
  draftBoundary.value = currentState.value?.current_familiarity_boundary || ''
  draftLiving.value = currentState.value?.current_living_arrangement || ''
  draftSummary.value = currentState.value?.evolution_summary || ''
}

async function load() {
  loading.value = true
  seed.value = null
  currentState.value = null
  loadError.value = null
  saveError.value = null
  successFeedback.value = null
  stateFeedback.value = null
  stateError.value = null
  editingState.value = false
  try {
    const [loadedSeed, loadedState] = await Promise.all([
      getInitialRelationship(props.character.id),
      getRelationshipState(props.character.id).catch(() => null),
    ])
    seed.value = loadedSeed
    currentState.value = loadedState
    syncDraftFromState()
  } catch (error) {
    loadError.value = error instanceof Error
      ? t('characterEdit.initialRelationship.loadFailedWithReason', { reason: error.message })
      : t('characterEdit.initialRelationship.loadFailed')
  } finally {
    loading.value = false
  }
}

function openEditor() {
  saveError.value = null
  successFeedback.value = null
  editorVisible.value = true
}

function closeEditor() {
  if (saving.value) return
  editorVisible.value = false
  saveError.value = null
}

async function save(payload: InitialRelationshipPayload | null) {
  if (!payload || saving.value) return
  saving.value = true
  saveError.value = null
  successFeedback.value = null
  try {
    seed.value = await updateInitialRelationship(props.character.id, payload)
    editorVisible.value = false
    successFeedback.value = t('characterEdit.initialRelationship.saved')
  } catch (error) {
    saveError.value = error instanceof Error
      ? t('characterEdit.initialRelationship.saveFailedWithReason', { reason: error.message })
      : t('characterEdit.initialRelationship.saveFailed')
  } finally {
    saving.value = false
  }
}

function startEditState() {
  stateError.value = null
  stateFeedback.value = null
  syncDraftFromState()
  editingState.value = true
}

function cancelEditState() {
  editingState.value = false
  stateError.value = null
  syncDraftFromState()
}

async function saveCurrentState() {
  if (stateBusy.value) return
  stateBusy.value = true
  stateError.value = null
  stateFeedback.value = null
  try {
    currentState.value = await updateRelationshipState(props.character.id, {
      current_relationship_label: draftLabel.value,
      current_tone_distance: draftTone.value,
      current_familiarity_boundary: draftBoundary.value,
      current_living_arrangement: draftLiving.value,
      evolution_summary: draftSummary.value,
    })
    editingState.value = false
    stateFeedback.value = t('characterEdit.relationshipState.saved')
  } catch (error) {
    stateError.value = error instanceof Error
      ? error.message
      : t('characterEdit.relationshipState.saveFailed')
  } finally {
    stateBusy.value = false
  }
}

async function toggleManualLock() {
  if (stateBusy.value) return
  stateBusy.value = true
  stateError.value = null
  stateFeedback.value = null
  try {
    const nextLock = !(currentState.value?.manual_lock ?? false)
    currentState.value = await updateRelationshipState(props.character.id, {
      manual_lock: nextLock,
    })
    stateFeedback.value = t('characterEdit.relationshipState.saved')
  } catch (error) {
    stateError.value = error instanceof Error
      ? error.message
      : t('characterEdit.relationshipState.saveFailed')
  } finally {
    stateBusy.value = false
  }
}

async function runEvaluateNow() {
  if (stateBusy.value) return
  stateBusy.value = true
  stateError.value = null
  stateFeedback.value = null
  try {
    const res = await evaluateRelationshipState(props.character.id)
    currentState.value = res.state
    syncDraftFromState()
    stateFeedback.value = res.updated
      ? t('characterEdit.relationshipState.evaluateUpdated')
      : t('characterEdit.relationshipState.evaluateNoChange', { reason: res.reason })
  } catch (error) {
    stateError.value = error instanceof Error
      ? error.message
      : t('characterEdit.relationshipState.saveFailed')
  } finally {
    stateBusy.value = false
  }
}

async function resetCurrentStateToOrigin() {
  if (stateBusy.value) return
  stateBusy.value = true
  stateError.value = null
  stateFeedback.value = null
  try {
    currentState.value = await updateRelationshipState(props.character.id, {
      reset_to_origin: true,
    })
    syncDraftFromState()
    editingState.value = false
    stateFeedback.value = t('characterEdit.relationshipState.resetDone')
  } catch (error) {
    stateError.value = error instanceof Error
      ? error.message
      : t('characterEdit.relationshipState.saveFailed')
  } finally {
    stateBusy.value = false
  }
}

function scheduleLabel(value: string | undefined): string {
  const labels: Record<string, string> = {
    none: 'none',
    mention_only: 'mentionOnly',
    invite_required: 'inviteRequired',
    shared_allowed: 'sharedAllowed',
  }
  return t(`characterCreate.initialRelationship.scheduleOptions.${labels[value || 'none'] || 'none'}`)
}

watch(() => props.character.id, () => { void load() }, { immediate: true })
</script>

<template>
  <div class="initial-relationship-settings">
    <p v-if="loading" class="initial-relationship-settings__state">
      {{ t('characterEdit.initialRelationship.loading') }}
    </p>

    <template v-else-if="!loadError">
      <div class="initial-relationship-settings__summary">
        <div class="initial-relationship-settings__section-header">
          <span>{{ t('characterEdit.relationshipState.originBadge') }}</span>
        </div>
        <div class="initial-relationship-settings__row">
          <span>{{ t('characterEdit.initialRelationship.relationshipLabel') }}</span>
          <strong>{{ seed?.relationship_label || t('characterEdit.initialRelationship.unset') }}</strong>
        </div>
        <div class="initial-relationship-settings__row">
          <span>{{ t('characterEdit.initialRelationship.scheduleLabel') }}</span>
          <strong>{{ scheduleLabel(seed?.schedule_involvement_policy) }}</strong>
        </div>
        <div class="initial-relationship-settings__row">
          <span>{{ t('characterEdit.initialRelationship.proactiveLabel') }}</span>
          <strong>
            {{ seed?.proactive_permission
              ? t('characterEdit.initialRelationship.proactiveEnabled')
              : t('characterEdit.initialRelationship.proactiveDisabled') }}
          </strong>
        </div>
      </div>

      <div class="initial-relationship-settings__actions">
        <UiButton
          variant="secondary"
          size="sm"
          :disabled="loading || saving"
          @click="openEditor"
        >
          {{ seed ? t('characterEdit.initialRelationship.editAction') : t('characterEdit.initialRelationship.setAction') }}
        </UiButton>
      </div>

      <p
        v-if="successFeedback"
        class="initial-relationship-settings__feedback initial-relationship-settings__feedback--success"
        role="status"
      >
        {{ successFeedback }}
      </p>

      <!-- I-44: Evolving current relationship state -->
      <div class="initial-relationship-settings__summary">
        <div class="initial-relationship-settings__section-header">
          <span>{{ t('characterEdit.relationshipState.title') }}</span>
          <span class="initial-relationship-settings__badge" :class="{ 'is-locked': currentState?.manual_lock }">
            {{ stateStatusText }}
          </span>
        </div>
        <p class="initial-relationship-settings__state">
          {{ t('characterEdit.relationshipState.hint') }}
        </p>

        <template v-if="!editingState">
          <div class="initial-relationship-settings__row">
            <span>{{ t('characterEdit.relationshipState.labelField') }}</span>
            <strong>{{ currentState?.current_relationship_label || t('characterEdit.initialRelationship.unset') }}</strong>
          </div>
          <div
            v-if="currentState?.current_tone_distance"
            class="initial-relationship-settings__row initial-relationship-settings__row--stacked"
          >
            <span>{{ t('characterEdit.relationshipState.toneField') }}</span>
            <strong>{{ currentState.current_tone_distance }}</strong>
          </div>
          <div
            v-if="currentState?.current_living_arrangement"
            class="initial-relationship-settings__row initial-relationship-settings__row--stacked"
          >
            <span>{{ t('characterEdit.relationshipState.livingField') }}</span>
            <strong>{{ currentState.current_living_arrangement }}</strong>
          </div>
          <div
            v-if="currentState?.evolution_summary"
            class="initial-relationship-settings__row initial-relationship-settings__row--stacked"
          >
            <span>{{ t('characterEdit.relationshipState.summaryField') }}</span>
            <strong>{{ currentState.evolution_summary }}</strong>
          </div>
          <div
            v-if="currentState?.evidence_note"
            class="initial-relationship-settings__row initial-relationship-settings__row--stacked"
          >
            <span>{{ t('characterEdit.relationshipState.evidenceField') }}</span>
            <strong>{{ currentState.evidence_note }}</strong>
          </div>

          <div class="initial-relationship-settings__actions">
            <UiButton variant="secondary" size="sm" :disabled="stateBusy" @click="startEditState">
              {{ t('characterEdit.relationshipState.editAction') }}
            </UiButton>
            <UiButton variant="secondary" size="sm" :disabled="stateBusy" @click="toggleManualLock">
              {{ currentState?.manual_lock
                ? t('characterEdit.relationshipState.unlockAction')
                : t('characterEdit.relationshipState.lockAction') }}
            </UiButton>
            <UiButton
              variant="secondary"
              size="sm"
              :disabled="stateBusy || Boolean(currentState?.manual_lock)"
              @click="runEvaluateNow"
            >
              {{ t('characterEdit.relationshipState.evaluateAction') }}
            </UiButton>
            <UiButton
              v-if="currentState?.has_state"
              variant="secondary"
              size="sm"
              :disabled="stateBusy"
              @click="resetCurrentStateToOrigin"
            >
              {{ t('characterEdit.relationshipState.resetAction') }}
            </UiButton>
          </div>
        </template>

        <div v-else class="initial-relationship-settings__form">
          <label class="initial-relationship-settings__field">
            <span>{{ t('characterEdit.relationshipState.labelField') }}</span>
            <input v-model="draftLabel" type="text" maxlength="80" />
          </label>
          <label class="initial-relationship-settings__field">
            <span>{{ t('characterEdit.relationshipState.toneField') }}</span>
            <input v-model="draftTone" type="text" maxlength="80" />
          </label>
          <label class="initial-relationship-settings__field">
            <span>{{ t('characterEdit.relationshipState.livingField') }}</span>
            <input v-model="draftLiving" type="text" maxlength="240" />
          </label>
          <label class="initial-relationship-settings__field">
            <span>{{ t('characterEdit.relationshipState.boundaryField') }}</span>
            <textarea v-model="draftBoundary" rows="2" maxlength="400" />
          </label>
          <label class="initial-relationship-settings__field">
            <span>{{ t('characterEdit.relationshipState.summaryField') }}</span>
            <textarea v-model="draftSummary" rows="2" maxlength="400" />
          </label>
          <div class="initial-relationship-settings__actions">
            <UiButton variant="primary" size="sm" :disabled="stateBusy" @click="saveCurrentState">
              {{ t('characterEdit.relationshipState.saveAction') }}
            </UiButton>
            <UiButton variant="secondary" size="sm" :disabled="stateBusy" @click="cancelEditState">
              {{ t('characterEdit.relationshipState.cancelAction') }}
            </UiButton>
          </div>
        </div>

        <p
          v-if="stateError"
          class="initial-relationship-settings__feedback initial-relationship-settings__feedback--error"
          role="alert"
        >
          {{ stateError }}
        </p>
        <p
          v-else-if="stateFeedback"
          class="initial-relationship-settings__feedback initial-relationship-settings__feedback--success"
          role="status"
        >
          {{ stateFeedback }}
        </p>
      </div>
    </template>

    <div v-else class="initial-relationship-settings__actions">
      <UiButton variant="secondary" size="sm" :disabled="loading" @click="load">
        {{ t('common.actions.retry') }}
      </UiButton>
    </div>

    <p
      v-if="loadError"
      class="initial-relationship-settings__feedback initial-relationship-settings__feedback--error"
      role="alert"
    >
      {{ loadError }}
    </p>

    <InitialRelationshipWizardModal
      :visible="editorVisible"
      mode="edit"
      :card-name="character.name"
      :card="null"
      :initial-relationship="seed"
      :loading="saving"
      :error="saveError"
      @close="closeEditor"
      @confirm="save"
    />
  </div>
</template>

<style scoped>
.initial-relationship-settings {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.initial-relationship-settings__state,
.initial-relationship-settings__feedback {
  margin: 0;
  color: var(--color-text-secondary);
  font-size: var(--font-xs);
  line-height: 1.55;
}

.initial-relationship-settings__summary {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px 10px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.02);
}

.initial-relationship-settings__section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: var(--font-xs);
  font-weight: 600;
  color: var(--color-text-primary);
}

.initial-relationship-settings__badge {
  font-size: 11px;
  font-weight: 500;
  color: #7dc49a;
}

.initial-relationship-settings__badge.is-locked {
  color: #fbbf24;
}

.initial-relationship-settings__row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  color: var(--color-text-secondary);
  font-size: var(--font-xs);
  line-height: 1.5;
}

.initial-relationship-settings__row > span {
  flex-shrink: 0;
  white-space: nowrap;
}

.initial-relationship-settings__row strong {
  color: var(--color-text-primary);
  font-weight: 600;
  text-align: right;
  overflow-wrap: anywhere;
}

.initial-relationship-settings__row--stacked {
  flex-direction: column;
  align-items: stretch;
  gap: 3px;
  padding-top: 6px;
  border-top: 1px solid rgba(255, 255, 255, 0.06);
}

.initial-relationship-settings__row--stacked strong {
  text-align: left;
  font-weight: 500;
  line-height: 1.55;
}

@media (max-width: 640px) {
  .initial-relationship-settings__section-header {
    flex-wrap: wrap;
  }

  .initial-relationship-settings__row {
    flex-direction: column;
    align-items: stretch;
    gap: 2px;
  }

  .initial-relationship-settings__row strong {
    text-align: left;
  }
}

.initial-relationship-settings__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.initial-relationship-settings__form {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.initial-relationship-settings__field {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--font-xs);
  color: var(--color-text-secondary);
}

.initial-relationship-settings__field input,
.initial-relationship-settings__field textarea {
  padding: 6px 8px;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: rgba(0, 0, 0, 0.2);
  color: var(--color-text-primary);
  font-size: var(--font-xs);
}

.initial-relationship-settings__feedback--success {
  color: #7dc49a;
}

.initial-relationship-settings__feedback--error {
  color: #fca5a5;
}
</style>
