<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { UiLightbox } from '@/components/ui'
import type { LightboxItem } from '@/components/ui'
import {
  computeExcerptHashHex,
  deletePaintboxVersion,
  paintboxObjectUrl,
  switchPaintboxActiveVersion,
  type PaintboxAnchor,
  type PaintboxScope,
} from '@/utils/api/paintbox'

const props = defineProps<{
  scope: PaintboxScope
  targetId: string
  anchorKey: string
  anchor: PaintboxAnchor
  currentExcerpt: string
}>()

const emit = defineEmits<{
  updated: [anchorKey: string, anchor: PaintboxAnchor | null]
  error: [message: string]
}>()

const { t } = useI18n()
const zoomOpen = ref(false)
const busy = ref(false)
const isStale = ref(false)

watch(
  () => [props.currentExcerpt, props.anchor.excerpt_hash] as const,
  async ([text, savedHash]) => {
    if (!savedHash || !text) {
      isStale.value = false
      return
    }
    try {
      const currentHash = await computeExcerptHashHex(text)
      isStale.value = currentHash !== savedHash
    } catch {
      isStale.value = false
    }
  },
  { immediate: true },
)

const activeIndex = computed(() => {
  const idx = props.anchor.versions.findIndex(v => v.id === props.anchor.active_version_id)
  return idx >= 0 ? idx : Math.max(0, props.anchor.versions.length - 1)
})

const activeVersion = computed(() => props.anchor.versions[activeIndex.value] ?? null)

const activeUrl = computed(() =>
  activeVersion.value
    ? paintboxObjectUrl(props.scope, props.targetId, activeVersion.value.id)
    : '',
)

const lightboxItems = computed<LightboxItem[]>(() =>
  props.anchor.versions.map(v => ({
    url: paintboxObjectUrl(props.scope, props.targetId, v.id),
    alt: v.prompt.slice(0, 120),
    caption: v.prompt.slice(0, 180),
  })),
)

async function stepVersion(delta: number) {
  if (busy.value || props.anchor.versions.length <= 1) return
  const nextIdx = (activeIndex.value + delta + props.anchor.versions.length) % props.anchor.versions.length
  const target = props.anchor.versions[nextIdx]
  if (!target) return
  busy.value = true
  try {
    const res = await switchPaintboxActiveVersion(props.scope, props.targetId, props.anchorKey, target.id)
    emit('updated', props.anchorKey, res.anchor)
  } catch (err) {
    emit('error', err instanceof Error ? err.message : t('paintbox.switchFailed'))
  } finally {
    busy.value = false
  }
}

async function removeActive() {
  if (busy.value || !activeVersion.value) return
  busy.value = true
  try {
    const res = await deletePaintboxVersion(props.scope, props.targetId, props.anchorKey, activeVersion.value.id)
    emit('updated', props.anchorKey, res.anchor)
  } catch (err) {
    emit('error', err instanceof Error ? err.message : t('paintbox.deleteFailed'))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <figure v-if="activeVersion" class="pb-inline">
    <div class="pb-inline__frame">
      <button type="button" class="pb-inline__img-btn" @click="zoomOpen = true">
        <img :src="activeUrl" :alt="activeVersion.prompt.slice(0, 120)" class="pb-inline__img" loading="lazy" />
      </button>
      <div class="pb-inline__bar">
        <span v-if="isStale" class="pb-inline__stale">{{ t('paintbox.staleBadge') }}</span>
        <div class="pb-inline__controls">
          <button
            v-if="anchor.versions.length > 1"
            type="button"
            class="pb-inline__btn"
            :disabled="busy"
            @click="stepVersion(-1)"
          >‹</button>
          <span class="pb-inline__counter">{{ activeIndex + 1 }} / {{ anchor.versions.length }}</span>
          <button
            v-if="anchor.versions.length > 1"
            type="button"
            class="pb-inline__btn"
            :disabled="busy"
            @click="stepVersion(1)"
          >›</button>
          <button
            type="button"
            class="pb-inline__btn pb-inline__btn--danger"
            :disabled="busy"
            :title="t('paintbox.deleteVersion')"
            @click="removeActive"
          >✕</button>
        </div>
      </div>
    </div>

    <UiLightbox
      :visible="zoomOpen"
      :index="activeIndex"
      :items="lightboxItems"
      @close="zoomOpen = false"
    />
  </figure>
</template>

<style scoped>
.pb-inline {
  margin: 8px 0 12px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
}

.pb-inline__frame {
  max-width: min(100%, 420px);
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--color-border);
  background: rgba(0, 0, 0, 0.16);
}

.pb-inline__img-btn {
  display: block;
  padding: 0;
  border: none;
  background: none;
  cursor: zoom-in;
}

.pb-inline__img {
  display: block;
  width: 100%;
  max-height: 460px;
  object-fit: contain;
}

.pb-inline__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  font-size: 12px;
  color: var(--color-text-secondary);
}

.pb-inline__stale {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(245, 158, 11, 0.18);
  color: #fbbf24;
  border: 1px solid rgba(245, 158, 11, 0.4);
}

.pb-inline__controls {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
}

.pb-inline__counter {
  font-variant-numeric: tabular-nums;
}

.pb-inline__btn {
  border: 1px solid var(--color-border);
  background: rgba(255, 255, 255, 0.05);
  color: var(--color-text);
  border-radius: 6px;
  padding: 1px 7px;
  cursor: pointer;
}

.pb-inline__btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.pb-inline__btn--danger:hover:not(:disabled) {
  color: #f87171;
  border-color: rgba(248, 113, 113, 0.5);
}
</style>
