<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  getCommunityNoteSettings,
  updateCommunityNoteSettings,
} from '@/utils/api/communityNotes'

const props = defineProps<{ characterId: string }>()
const { t } = useI18n()

const enabled = ref(false)
const saving = ref(false)
const msg = ref('')

async function load() {
  if (!props.characterId) return
  try {
    enabled.value = (await getCommunityNoteSettings(props.characterId)).enabled
  } catch {
    // ignore
  }
}

async function toggle() {
  if (saving.value) return
  saving.value = true
  msg.value = ''
  try {
    enabled.value = (await updateCommunityNoteSettings(props.characterId, { enabled: enabled.value })).enabled
    msg.value = t('communityNotes.saved')
  } finally {
    saving.value = false
  }
}

watch(() => props.characterId, () => { void load() }, { immediate: true })
</script>

<template>
  <label class="cn-toggle">
    <input v-model="enabled" type="checkbox" :disabled="saving" @change="toggle" />
    <span>{{ t('communityNotes.settingToggle') }}</span>
    <span v-if="msg" class="cn-toggle__msg">{{ msg }}</span>
  </label>
</template>

<style scoped>
.cn-toggle { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; }
.cn-toggle__msg { font-size: 11px; color: #34d399; }
</style>
