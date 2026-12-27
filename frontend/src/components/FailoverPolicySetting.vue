<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  getFailoverPolicy,
  updateFailoverPolicy,
  type FailoverBreakerSnapshot,
  type FailoverTargetSpec,
} from '@/utils/api/failoverPolicy'
import { UiButton } from '@/components/ui'

defineProps<{
  providers: string[]
  providersLoaded: boolean
}>()

const { t } = useI18n()

const loading = ref(false)
const saving = ref(false)
const statusMsg = ref('')
const isError = ref(false)

const llmEnabled = ref(false)
const ttftCloud = ref(25)
const ttftLocal = ref(90)
const breakerThreshold = ref(2)
const breakerCooldown = ref(60)
const maxFallbacks = ref(2)
const globalChain = ref<FailoverTargetSpec[]>([])
const nsfwChain = ref<FailoverTargetSpec[]>([])

const imageEnabled = ref(false)
const imageRetryOnce = ref(true)
const imageTimeout = ref(90)
const imageGlobalChain = ref<string[]>([])

const availableProviders = ref<string[]>([])
const availableImageProfiles = ref<string[]>([])
const breakers = ref<FailoverBreakerSnapshot[]>([])

function applyResponse(res: Awaited<ReturnType<typeof getFailoverPolicy>>) {
  llmEnabled.value = res.llm.enabled
  ttftCloud.value = res.llm.first_token_timeout_seconds
  ttftLocal.value = res.llm.local_first_token_timeout_seconds
  breakerThreshold.value = res.llm.breaker_failure_threshold
  breakerCooldown.value = res.llm.breaker_cooldown_seconds
  maxFallbacks.value = res.llm.max_fallbacks
  globalChain.value = (res.llm.global_chain || []).map(x => ({ ...x }))
  nsfwChain.value = (res.llm.nsfw_chain || []).map(x => ({ ...x }))
  imageEnabled.value = res.image.enabled
  imageRetryOnce.value = res.image.retry_same_once
  imageTimeout.value = res.image.timeout_seconds
  imageGlobalChain.value = [...(res.image.global_chain || [])]
  availableProviders.value = res.available_providers || []
  availableImageProfiles.value = res.available_image_profiles || []
  breakers.value = res.breakers || []
}

async function load() {
  loading.value = true
  statusMsg.value = ''
  isError.value = false
  try {
    applyResponse(await getFailoverPolicy())
  } catch (err) {
    isError.value = true
    statusMsg.value = err instanceof Error ? err.message : t('failoverPolicy.loadFailed')
  } finally {
    loading.value = false
  }
}

function addTarget(list: FailoverTargetSpec[]) {
  const first = availableProviders.value[0] || ''
  list.push({ provider_id: first, model_id: '', enabled: true })
}

function addImageProfile() {
  const first = availableImageProfiles.value[0] || ''
  if (first) imageGlobalChain.value.push(first)
}

async function save() {
  if (saving.value) return
  saving.value = true
  statusMsg.value = ''
  isError.value = false
  try {
    const clean = (items: FailoverTargetSpec[]) => items
      .filter(i => i.provider_id.trim())
      .map(i => ({
        provider_id: i.provider_id.trim(),
        model_id: i.model_id?.trim() || null,
        enabled: i.enabled !== false,
      }))
    const res = await updateFailoverPolicy({
      llm: {
        enabled: llmEnabled.value,
        first_token_timeout_seconds: Number(ttftCloud.value) || 25,
        local_first_token_timeout_seconds: Number(ttftLocal.value) || 90,
        breaker_failure_threshold: Number(breakerThreshold.value) || 2,
        breaker_cooldown_seconds: Number(breakerCooldown.value) || 60,
        max_fallbacks: Number(maxFallbacks.value) || 2,
        global_chain: clean(globalChain.value),
        feature_chains: {},
        nsfw_chain: clean(nsfwChain.value),
      },
      image: {
        enabled: imageEnabled.value,
        retry_same_once: imageRetryOnce.value,
        timeout_seconds: Number(imageTimeout.value) || 90,
        global_chain: imageGlobalChain.value.filter(Boolean),
        feature_chains: {},
      },
    })
    applyResponse(res)
    statusMsg.value = t('failoverPolicy.saved')
  } catch (err) {
    isError.value = true
    statusMsg.value = err instanceof Error ? err.message : t('failoverPolicy.saveFailed')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="failover-panel">
    <p v-if="loading" class="failover-hint">{{ t('failoverPolicy.loading') }}</p>
    <template v-else>
      <p class="failover-hint">{{ t('failoverPolicy.description') }}</p>

      <div class="failover-section">
        <label class="failover-toggle">
          <input v-model="llmEnabled" type="checkbox" />
          <strong>{{ t('failoverPolicy.llmEnabled') }}</strong>
        </label>

        <div class="failover-grid">
          <label class="failover-field">
            <span>{{ t('failoverPolicy.ttftCloud') }}</span>
            <input v-model.number="ttftCloud" type="number" min="5" max="300" />
          </label>
          <label class="failover-field">
            <span>{{ t('failoverPolicy.ttftLocal') }}</span>
            <input v-model.number="ttftLocal" type="number" min="10" max="600" />
          </label>
          <label class="failover-field">
            <span>{{ t('failoverPolicy.breakerThreshold') }}</span>
            <input v-model.number="breakerThreshold" type="number" min="1" max="10" />
          </label>
          <label class="failover-field">
            <span>{{ t('failoverPolicy.breakerCooldown') }}</span>
            <input v-model.number="breakerCooldown" type="number" min="10" max="600" />
          </label>
          <label class="failover-field">
            <span>{{ t('failoverPolicy.maxFallbacks') }}</span>
            <input v-model.number="maxFallbacks" type="number" min="0" max="5" />
          </label>
        </div>

        <div class="failover-chain">
          <div class="failover-chain__head">
            <span>{{ t('failoverPolicy.globalChain') }}</span>
            <UiButton size="sm" @click="addTarget(globalChain)">{{ t('failoverPolicy.addTarget') }}</UiButton>
          </div>
          <div v-for="(item, idx) in globalChain" :key="`g-${idx}`" class="failover-row">
            <select v-model="item.provider_id">
              <option v-for="pid in availableProviders" :key="pid" :value="pid">{{ pid }}</option>
            </select>
            <input v-model="item.model_id" type="text" :placeholder="t('failoverPolicy.modelPlaceholder')" />
            <label class="failover-mini"><input v-model="item.enabled" type="checkbox" /></label>
            <button type="button" class="failover-rm" @click="globalChain.splice(idx, 1)">×</button>
          </div>
        </div>

        <div class="failover-chain">
          <div class="failover-chain__head">
            <span>{{ t('failoverPolicy.nsfwChain') }}</span>
            <UiButton size="sm" @click="addTarget(nsfwChain)">{{ t('failoverPolicy.addTarget') }}</UiButton>
          </div>
          <p class="failover-warn">{{ t('failoverPolicy.nsfwWarning') }}</p>
          <div v-for="(item, idx) in nsfwChain" :key="`n-${idx}`" class="failover-row">
            <select v-model="item.provider_id">
              <option v-for="pid in availableProviders" :key="pid" :value="pid">{{ pid }}</option>
            </select>
            <input v-model="item.model_id" type="text" :placeholder="t('failoverPolicy.modelPlaceholder')" />
            <label class="failover-mini"><input v-model="item.enabled" type="checkbox" /></label>
            <button type="button" class="failover-rm" @click="nsfwChain.splice(idx, 1)">×</button>
          </div>
        </div>
      </div>

      <div class="failover-section">
        <label class="failover-toggle">
          <input v-model="imageEnabled" type="checkbox" />
          <strong>{{ t('failoverPolicy.imageEnabled') }}</strong>
        </label>
        <label class="failover-toggle">
          <input v-model="imageRetryOnce" type="checkbox" />
          <span>{{ t('failoverPolicy.imageRetryOnce') }}</span>
        </label>
        <div class="failover-chain">
          <div class="failover-chain__head">
            <span>{{ t('failoverPolicy.imageChain') }}</span>
            <UiButton size="sm" :disabled="availableImageProfiles.length === 0" @click="addImageProfile">
              {{ t('failoverPolicy.addProfile') }}
            </UiButton>
          </div>
          <div v-for="(_, idx) in imageGlobalChain" :key="`img-${idx}`" class="failover-row">
            <select v-model="imageGlobalChain[idx]">
              <option v-for="pid in availableImageProfiles" :key="pid" :value="pid">{{ pid }}</option>
            </select>
            <button type="button" class="failover-rm" @click="imageGlobalChain.splice(idx, 1)">×</button>
          </div>
        </div>
      </div>

      <div v-if="breakers.length > 0" class="failover-breakers">
        <div class="failover-chain__head"><span>{{ t('failoverPolicy.breakersTitle') }}</span></div>
        <div v-for="b in breakers" :key="b.key" class="failover-breaker-row">
          <code>{{ b.key }}</code>
          <span>{{ b.status }}</span>
          <span v-if="b.cooldown_remaining_seconds > 0">{{ b.cooldown_remaining_seconds }}s</span>
          <span v-if="b.last_reason">{{ b.last_reason }}</span>
        </div>
      </div>

      <div class="failover-actions">
        <UiButton size="sm" :loading="saving" @click="save">{{ t('failoverPolicy.save') }}</UiButton>
        <span v-if="statusMsg" :class="['failover-status', { 'is-error': isError }]">{{ statusMsg }}</span>
      </div>
    </template>
  </div>
</template>

<style scoped>
.failover-panel { display: flex; flex-direction: column; gap: 14px; }
.failover-hint, .failover-warn { margin: 0; font-size: 12px; color: var(--color-text-secondary); }
.failover-warn { color: #f59e0b; }
.failover-section { display: flex; flex-direction: column; gap: 10px; padding: 12px; border: 1px solid var(--color-border); border-radius: 10px; }
.failover-toggle { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; }
.failover-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 10px; }
.failover-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
.failover-field input, .failover-row input, .failover-row select {
  border: 1px solid var(--color-border); border-radius: 6px; padding: 5px 8px;
  background: var(--color-surface); color: var(--color-text); font-size: 12px;
}
.failover-chain { display: flex; flex-direction: column; gap: 6px; }
.failover-chain__head { display: flex; align-items: center; justify-content: space-between; font-size: 12px; font-weight: 600; }
.failover-row { display: flex; align-items: center; gap: 8px; }
.failover-row select { flex: 1; }
.failover-row input[type="text"] { flex: 1; }
.failover-rm { border: none; background: transparent; color: var(--color-text-muted); cursor: pointer; font-size: 16px; }
.failover-mini { display: inline-flex; align-items: center; }
.failover-breakers { font-size: 12px; display: flex; flex-direction: column; gap: 4px; padding: 10px; border-radius: 8px; background: rgba(255,255,255,0.03); }
.failover-breaker-row { display: flex; gap: 10px; align-items: center; }
.failover-actions { display: flex; align-items: center; gap: 10px; }
.failover-status { font-size: 12px; color: #34d399; }
.failover-status.is-error { color: #f87171; }
</style>
