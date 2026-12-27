<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  generatePostNetizenComments,
  getPostNetizenComments,
  replyToNetizenComment,
  type NetizenCommentItem,
} from '@/utils/api/feedNetizens'

const props = defineProps<{
  postId: string
  characterName?: string | null
}>()

const { t } = useI18n()

const loaded = ref(false)
const enabled = ref(false)
const comments = ref<NetizenCommentItem[]>([])
const busy = ref(false)
const replyingTo = ref<string | null>(null)
const replyDraft = ref('')
const errorMsg = ref('')

async function load() {
  try {
    const res = await getPostNetizenComments(props.postId)
    enabled.value = res.enabled
    comments.value = res.comments || []
  } catch {
    // Fail-soft inside feed card
  } finally {
    loaded.value = true
  }
}

async function summon(force = false) {
  if (busy.value) return
  busy.value = true
  errorMsg.value = ''
  try {
    const res = await generatePostNetizenComments(props.postId, force)
    comments.value = res.comments || []
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : t('feedNetizens.generateFailed')
  } finally {
    busy.value = false
  }
}

function toggleReply(commentId: string) {
  if (replyingTo.value === commentId) {
    replyingTo.value = null
    replyDraft.value = ''
  } else {
    replyingTo.value = commentId
    replyDraft.value = ''
  }
}

async function submitReply(commentId: string) {
  const text = replyDraft.value.trim()
  if (!text || busy.value) return
  busy.value = true
  errorMsg.value = ''
  try {
    const res = await replyToNetizenComment(props.postId, commentId, text)
    comments.value = res.comments || []
    replyingTo.value = null
    replyDraft.value = ''
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : t('feedNetizens.replyFailed')
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div v-if="loaded && (enabled || comments.length > 0)" class="netizens">
    <div class="netizens__head">
      <span class="netizens__badge">{{ t('feedNetizens.badge') }}</span>
      <button
        v-if="comments.length === 0 && enabled"
        type="button"
        class="netizens__action"
        :disabled="busy"
        @click="summon(false)"
      >
        {{ busy ? t('feedNetizens.summoning') : t('feedNetizens.summon') }}
      </button>
    </div>

    <ul v-if="comments.length > 0" class="netizens__list">
      <li v-for="c in comments" :key="c.id" class="netizens__item">
        <div class="netizens__meta">
          <strong class="netizens__author">{{ c.author }}</strong>
          <span v-if="c.handle_hint" class="netizens__hint">{{ c.handle_hint }}</span>
          <span class="netizens__likes">♥ {{ c.likes }}</span>
        </div>
        <p class="netizens__text">{{ c.text }}</p>
        <div v-if="c.character_reply" class="netizens__char-reply">
          <strong>{{ characterName || t('common.fallback.character') }}：</strong>{{ c.character_reply }}
        </div>
        <ul v-if="c.replies.length > 0" class="netizens__replies">
          <li v-for="r in c.replies" :key="r.id" class="netizens__reply">
            <strong :class="{ 'is-player': r.is_player }">{{ r.author }}</strong>
            <span class="netizens__to"> → {{ r.to }}：</span>
            <span>{{ r.text }}</span>
          </li>
        </ul>
        <button type="button" class="netizens__reply-btn" @click="toggleReply(c.id)">
          {{ t('feedNetizens.reply') }}
        </button>
        <form v-if="replyingTo === c.id" class="netizens__form" @submit.prevent="submitReply(c.id)">
          <input
            v-model="replyDraft"
            type="text"
            maxlength="500"
            :placeholder="t('feedNetizens.replyPlaceholder', { name: c.author })"
          />
          <button type="submit" :disabled="busy || !replyDraft.trim()">{{ t('feedNetizens.send') }}</button>
        </form>
      </li>
    </ul>

    <p v-if="errorMsg" class="netizens__error">{{ errorMsg }}</p>
  </div>
</template>

<style scoped>
.netizens {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px dashed var(--color-border);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.netizens__head { display: flex; align-items: center; justify-content: space-between; }
.netizens__badge {
  font-size: 10px; padding: 1px 6px; border-radius: 999px;
  color: var(--color-text-secondary); background: rgba(255, 255, 255, 0.06);
}
.netizens__action, .netizens__reply-btn {
  border: none; background: transparent; color: var(--color-primary);
  font-size: 11px; cursor: pointer; padding: 0;
}
.netizens__list, .netizens__replies { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.netizens__item { font-size: 12px; display: flex; flex-direction: column; gap: 3px; }
.netizens__meta { display: flex; align-items: center; gap: 6px; }
.netizens__author { font-size: 12px; }
.netizens__hint, .netizens__likes, .netizens__to { font-size: 11px; color: var(--color-text-muted); }
.netizens__text { margin: 0; line-height: 1.4; white-space: pre-wrap; word-break: break-word; }
.netizens__char-reply {
  margin-left: 10px; padding: 3px 8px; border-left: 2px solid var(--color-primary);
  font-size: 11.5px; color: var(--color-text-secondary);
}
.netizens__replies { margin-left: 10px; padding-left: 8px; border-left: 1px solid var(--color-border); }
.netizens__reply { font-size: 11.5px; word-break: break-word; }
.netizens__reply strong.is-player { color: var(--color-primary); }
.netizens__form { display: flex; gap: 6px; margin-top: 4px; }
.netizens__form input {
  flex: 1; font-size: 12px; padding: 4px 8px; border-radius: 6px;
  border: 1px solid var(--color-border); background: var(--color-surface); color: var(--color-text);
}
.netizens__form button {
  font-size: 12px; padding: 4px 10px; border-radius: 6px; border: none;
  background: var(--color-primary); color: #fff; cursor: pointer;
}
.netizens__error { margin: 0; font-size: 11px; color: #f87171; }
</style>
