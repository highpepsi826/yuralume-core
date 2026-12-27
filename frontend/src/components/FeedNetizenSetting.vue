<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  getFeedNetizenSettings,
  updateFeedNetizenSettings,
} from '@/utils/api/feedNetizens'

const props = defineProps<{ characterId: string }>()
const { t } = useI18n()

const enabled = ref(false)
const saving = ref(false)
const msg = ref('')

async function load() {
  if (!props.characterId) return
  try {
    const res = await getFeedNetizenSettings(props.characterId)
    enabled.value = res.enabled
  } catch {
    // ignore
  }
}

async function toggle() {
  if (saving.value) return
  saving.value = true
  msg.value = ''
  try {
    const res = await updateFeedNetizenSettings(props.characterId, { enabled: enabled.value })
    enabled.value = res.enabled
    msg.value = t('feedNetizens.saved')
  } finally {
    saving.value = false
  }
}

watch(() => props.characterId, () => { void load() }, { immediate: true })
</script>

<template>
  <label class="netizen-toggle">
    <input v-model="enabled" type="checkbox" :disabled="saving" @change="toggle" />
    <span>{{ t('feedNetizens.settingToggle') }}</span>
    <span v-if="msg" class="netizen-toggle__msg">{{ msg }}</span>
  </label>
</template>

<style scoped>
.netizen-toggle { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; }
.netizen-toggle__msg { font-size: 11px; color: #34d399; }
</style>
