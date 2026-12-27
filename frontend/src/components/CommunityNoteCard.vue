<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  getCommunityNote,
  replyToCommunityNote,
  type CommunityNoteDetail,
} from '@/utils/api/communityNotes'

const props = defineProps<{
  characterId: string
  url: string
  caption?: string | null
}>()

const { t } = useI18n()

const note = ref<CommunityNoteDetail | null>(null)
const open = ref(false)
const loading = ref(false)
const replying = ref(false)
const activeFloorId = ref('op')
const activeTargetAuthor = ref('')
const draft = ref('')
const errorMsg = ref('')

const noteId = computed(() => {
  const parts = props.url.split('?')[0].split('/').filter(Boolean)
  return parts[parts.length - 1] || ''
})

async function ensureLoaded() {
  if (note.value || loading.value || !props.characterId || !noteId.value) return
  loading.value = true
  try {
    note.value = await getCommunityNote(props.characterId, noteId.value)
    if (!activeTargetAuthor.value && note.value) {
      activeTargetAuthor.value = note.value.author
    }
  } catch {
    errorMsg.value = t('communityNotes.loadFailed')
  } finally {
    loading.value = false
  }
}

async function openCard() {
  open.value = true
  await ensureLoaded()
}

function selectTarget(floorId: string, author: string) {
  activeFloorId.value = floorId
  activeTargetAuthor.value = author
}

async function sendReply() {
  const text = draft.value.trim()
  if (!text || !note.value || replying.value) return
  replying.value = true
  errorMsg.value = ''
  try {
    note.value = await replyToCommunityNote(props.characterId, note.value.id, {
      floor_id: activeFloorId.value,
      target_author: activeTargetAuthor.value || note.value.author,
      text,
    })
    draft.value = ''
  } catch (err) {
    errorMsg.value = err instanceof Error ? err.message : t('communityNotes.replyFailed')
  } finally {
    replying.value = false
  }
}

onMounted(() => {
  void ensureLoaded()
})
</script>

<template>
  <div class="cn-wrap">
    <button type="button" class="cn-card" @click="openCard">
      <div class="cn-card__tag">
        {{ note?.world_mode === 'world' ? t('communityNotes.badgeWorld') : t('communityNotes.badgeModern') }}
      </div>
      <div class="cn-card__title">{{ note?.title || caption || t('communityNotes.fallbackTitle') }}</div>
      <div v-if="note?.cover" class="cn-card__cover">{{ note.cover }}</div>
      <div class="cn-card__meta">
        <span v-if="note?.author">@{{ note.author }}</span>
        <span v-if="note?.location">· {{ note.location }}</span>
        <span v-if="note">· {{ t('communityNotes.commentCount', { n: note.comments.length + note.player_replies.length }) }}</span>
      </div>
    </button>

    <div v-if="open" class="cn-backdrop" @click.self="open = false">
      <div class="cn-modal" role="dialog" :aria-label="note?.title || t('communityNotes.fallbackTitle')">
        <div class="cn-modal__head">
          <h4>{{ note?.title || caption }}</h4>
          <button type="button" class="cn-close" @click="open = false">×</button>
        </div>

        <p v-if="loading" class="cn-hint">{{ t('communityNotes.loading') }}</p>
        <template v-else-if="note">
          <div class="cn-meta-bar">
            <span>@{{ note.author }}</span>
            <span v-if="note.location">· {{ note.location }}</span>
            <span class="cn-fictional">{{ t('communityNotes.fictionalHint') }}</span>
          </div>
          <p class="cn-body">{{ note.body }}</p>
          <div v-if="note.tags.length" class="cn-tags">
            <span v-for="tag in note.tags" :key="tag" class="cn-tag">#{{ tag }}</span>
          </div>

          <button type="button" class="cn-reply-target" @click="selectTarget('op', note.author)">
            {{ t('communityNotes.replyOp', { name: note.author }) }}
          </button>

          <ul class="cn-comments">
            <li v-for="c in note.comments" :key="c.id" class="cn-comment">
              <div class="cn-comment__head">
                <strong>{{ c.author }}</strong>
                <span class="cn-likes">♥ {{ c.likes }}</span>
                <button type="button" class="cn-mini-btn" @click="selectTarget(c.id, c.author)">
                  {{ t('communityNotes.reply') }}
                </button>
              </div>
              <p class="cn-comment__text">{{ c.text }}</p>
              <ul v-if="c.responses.length" class="cn-sub">
                <li v-for="r in c.responses" :key="r.id">
                  <strong>{{ r.author }}：</strong>{{ r.text }}
                </li>
              </ul>
            </li>
          </ul>

          <div v-if="note.player_replies.length" class="cn-player-thread">
            <div class="cn-subhead">{{ t('communityNotes.threadReplies') }}</div>
            <div v-for="r in note.player_replies" :key="r.id" class="cn-reply-row">
              <strong :class="{ 'is-player': r.is_player }">{{ r.author }}</strong>
              <span> → {{ r.to }}：</span>
              <span>{{ r.text }}</span>
            </div>
          </div>

          <form class="cn-form" @submit.prevent="sendReply">
            <input
              v-model="draft"
              type="text"
              maxlength="500"
              :placeholder="t('communityNotes.replyPlaceholder', { name: activeTargetAuthor || note.author })"
            />
            <button type="submit" :disabled="replying || !draft.trim()">
              {{ replying ? t('communityNotes.sending') : t('communityNotes.send') }}
            </button>
          </form>
        </template>
        <p v-if="errorMsg" class="cn-error">{{ errorMsg }}</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.cn-wrap { margin-top: 4px; }
.cn-card {
  width: 100%; max-width: 280px; text-align: left; cursor: pointer;
  padding: 10px 12px; border-radius: 12px;
  border: 1px solid var(--color-border);
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.06), rgba(139, 92, 246, 0.08));
  color: var(--color-text); display: flex; flex-direction: column; gap: 4px;
}
.cn-card__tag { font-size: 10px; color: var(--color-primary); font-weight: 600; }
.cn-card__title { font-size: 13px; font-weight: 600; line-height: 1.35; }
.cn-card__cover { font-size: 12px; color: var(--color-text-secondary); }
.cn-card__meta { font-size: 11px; color: var(--color-text-muted); display: flex; gap: 4px; flex-wrap: wrap; }
.cn-backdrop {
  position: fixed; inset: 0; z-index: 1250; background: rgba(0, 0, 0, 0.5);
  display: flex; align-items: center; justify-content: center; padding: 16px;
}
.cn-modal {
  width: min(520px, 100%); max-height: 85vh; overflow-y: auto;
  background: var(--color-surface); border: 1px solid var(--color-border);
  border-radius: 14px; padding: 16px; display: flex; flex-direction: column; gap: 10px;
}
.cn-modal__head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.cn-modal__head h4 { margin: 0; font-size: 15px; }
.cn-close { border: none; background: transparent; color: var(--color-text-secondary); font-size: 20px; cursor: pointer; }
.cn-meta-bar { display: flex; gap: 6px; flex-wrap: wrap; font-size: 11.5px; color: var(--color-text-muted); align-items: center; }
.cn-fictional { margin-left: auto; font-size: 10px; padding: 1px 6px; border-radius: 999px; background: rgba(255,255,255,0.06); }
.cn-body { margin: 0; font-size: 13px; line-height: 1.55; white-space: pre-wrap; }
.cn-tags { display: flex; gap: 6px; flex-wrap: wrap; }
.cn-tag { font-size: 11px; color: var(--color-primary); }
.cn-reply-target, .cn-mini-btn {
  align-self: flex-start; border: none; background: transparent; color: var(--color-primary);
  font-size: 11.5px; cursor: pointer; padding: 0;
}
.cn-comments { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.cn-comment { padding: 8px; border-radius: 8px; background: rgba(255,255,255,0.03); font-size: 12px; }
.cn-comment__head { display: flex; align-items: center; gap: 8px; }
.cn-comment__text { margin: 4px 0 0; }
.cn-likes { font-size: 11px; color: var(--color-text-muted); }
.cn-sub { list-style: none; margin: 6px 0 0 10px; padding-left: 8px; border-left: 1px solid var(--color-border); font-size: 11.5px; }
.cn-player-thread { padding-top: 6px; border-top: 1px dashed var(--color-border); display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
.cn-subhead { font-size: 11px; color: var(--color-text-muted); }
.cn-reply-row strong.is-player { color: var(--color-primary); }
.cn-form { display: flex; gap: 8px; }
.cn-form input {
  flex: 1; padding: 6px 10px; border-radius: 8px; border: 1px solid var(--color-border);
  background: var(--color-bg); color: var(--color-text); font-size: 12.5px;
}
.cn-form button {
  padding: 6px 12px; border-radius: 8px; border: none; background: var(--color-primary); color: #fff; cursor: pointer; font-size: 12.5px;
}
.cn-hint { margin: 0; font-size: 12px; color: var(--color-text-secondary); }
.cn-error { margin: 0; font-size: 12px; color: #f87171; }
</style>
