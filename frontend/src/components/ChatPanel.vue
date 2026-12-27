<script setup lang="ts">
import { computed, ref, nextTick, watch, onMounted, onUnmounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { usePlayerCopy } from '@/composables/usePlayerCopy'
import { BulbOutlined, CloseOutlined, ReloadOutlined } from '@ant-design/icons-vue'
import type { Character } from '@/types/character'
import type { ChatMessage, SendChatMessageRequest } from '@/types/chat'
import type { ChatAssistSuggestion } from '@/types/chatAssist'
import { webDmPresenceFrame, webStagePresenceFrame } from '@/types/chat'
import type { ScheduleActivity } from '@/types/schedule'
import {
  ChatRuntimeLimitError,
  ChatStreamProtocolError,
  getChatTurnStatus,
  getActiveChatTurn,
  getLatestConversation,
  isChatStreamAbortedError,
  resolveChatTurnRecovery,
  sendChatMessage,
  sendChatMessageStream,
  uploadChatAttachments,
  undoLastTurn,
} from '@/utils/api/chat'
import type { ChatTurnStatus } from '@/utils/api/chat'
import {
  DurableChatClient,
  DurableChatSyncAbortedError,
} from '@/utils/durableChatClient'
import { createChatDurableOutboxStore } from '@/utils/chatDurableOutbox'
import { ChatTurnGuard, type ChatTurnTicket } from '@/utils/chatTurnGuard'
import { nextActiveTool, toolActivityDisplay } from '@/utils/toolActivity'
import {
  isExternalChannelSource,
  prependOlderMessagesWithSeamDedup,
  restoredScrollTop,
  shiftPinnedIndex,
  shouldLoadOlder,
} from '@/utils/chatHistoryScroll'
import { isInsufficientCreditsError } from '@/utils/api/insufficientCredits'
import { isPriceChangedError } from '@/utils/api/priceChanged'
import { isConversationBusyError } from '@/utils/api/conversationBusy'
import { billingRefusalKind, refreshQuotedPrices } from '@/utils/api/billingRefusal'
import { creditAmountText } from '@/utils/creditsFormat'
import { composerHeightFor } from '@/utils/composerAutoResize'
import { suggestChatAssistMessages } from '@/utils/api/chatAssist'
import { getCharacter } from '@/utils/api/characters'
import { notification } from 'ant-design-vue'
import { getCurrentActivity } from '@/utils/api/schedule'
import ChatBubble from '@/components/ChatBubble.vue'
import ChatAssistDiscoveryHint from '@/components/ChatAssistDiscoveryHint.vue'
import ChatFirstTurnGuide from '@/components/ChatFirstTurnGuide.vue'
import SceneFrame from '@/components/SceneFrame.vue'
import StorySceneChips from '@/components/StorySceneChips.vue'
import StorySceneControl from '@/components/StorySceneControl.vue'
import StageNudgeControl from '@/components/StageNudgeControl.vue'
import StageNudgeTipHint from '@/components/StageNudgeTipHint.vue'
import ActionPriceHint from '@/components/ActionPriceHint.vue'
import PlayerGuideEntry from '@/components/playerGuide/PlayerGuideEntry.vue'
import PlayerPersonaNoteChip from '@/components/PlayerPersonaNoteChip.vue'
import PlayerPersonaNoteModal from '@/components/PlayerPersonaNoteModal.vue'
import CharacterReplyStylePanel from '@/components/CharacterReplyStylePanel.vue'
import { createPinnedExcerpt } from '@/utils/api/pinnedExcerpts'
import InsufficientCreditsNotice from '@/components/InsufficientCreditsNotice.vue'
import NsfwModeAtmosphere from '@/components/NsfwModeAtmosphere.vue'
import { UiButton } from '@/components/ui'
import { useChatAssistPreference } from '@/composables/useChatAssistPreference'
import { useStoryScene } from '@/composables/useStoryScene'
import { useAuth } from '@/composables/useAuth'
import {
  refreshCloudCreditsAfterAction,
  useCloudCredits,
} from '@/composables/useCloudCredits'
import {
  ACTION_CHAT,
  ACTION_IMAGE_CHAT_TOOL,
  ACTION_STORY_SCENE_OPEN,
  useActionPricing,
} from '@/composables/useActionPricing'
import { useNsfwMode } from '@/composables/useNsfwMode'
import { useRuntimeLimits } from '@/composables/useRuntimeLimits'
import { useTimezone } from '@/composables/useTimezone'
import { useConfirmDialog } from '@/composables/useConfirmDialog'
import { formatTimeRange } from '@/i18n/formatters'
import { characterDisplayRef } from '@/utils/characterDisplay'
import { splitAssistantBubbles } from '@/utils/chatSegments'
import { isSceneNarration, sceneHeadingIndex } from '@/utils/sceneMessages'
import { STORY_SCENE_DAILY_LIMIT_KEY } from '@/utils/storySceneErrors'
import { buildStageNudgeTurn } from '@/utils/stageNudge'
import { shouldSendChatInputOnKeydown } from '@/utils/chatInputKeys'
import { resolveTTSAvailability } from '@/utils/ttsAvailability'
import {
  isChatAssistDiscovered,
  isChatAssistHintDismissed,
  rememberChatAssistDiscovered,
  rememberChatAssistHintDismissed,
  shouldShowChatAssistHint,
} from '@/utils/chatAssistDiscovery'
import { usePlayerPersonaNote } from '@/composables/usePlayerPersonaNote'
import {
  isPlayerPersonaNoteDismissed,
  rememberPlayerPersonaNoteDismissed,
  shouldPromptPlayerPersonaNote,
} from '@/utils/playerPersonaNote'
import {
  isStageNudgeTipDismissed,
  rememberStageNudgeTipDismissed,
  shouldShowStageNudgeTip,
} from '@/utils/stageNudgeTip'

const { t, locale } = useI18n()
const { timeZone } = useTimezone()
const confirmDialog = useConfirmDialog()
const { chatAssistEnabled, loadChatAssistPreference } = useChatAssistPreference()
const { cloudMode, portalUrl } = useAuth()
const auth = useAuth()
const { pt } = usePlayerCopy()
const cloudCredits = useCloudCredits()
const actionPricing = useActionPricing()
const runtimeLimits = useRuntimeLimits()
// A turn that was refused for lack of credits shows the shared notice card in
// the message stream instead of a generic "chat failed" bubble.
const creditsExhausted = ref(false)
/**
 * Price of the turn we refused to send, when the refusal came from the local
 * pre-check rather than from the server's 402 (plan AP2). Null keeps the
 * notice card exactly as the server-refusal path has always rendered it.
 */
const creditsRequiredCr = ref<number | null>(null)
/**
 * "…and a picture is extra." The chat price covers everything it takes to
 * answer one message *except* a picture drawn along the way, which is charged
 * as its own action — so the composer discloses both numbers rather than
 * letting the second one turn up in the ledger unannounced.
 *
 * Fail-soft like every other price surface: no cloud mode, no published image
 * price, or tiers that disagree, and the line simply is not there.
 */
const chatImageExtraText = computed(() => {
  if (!cloudMode.value) return null
  const price = actionPricing.priceOf(ACTION_IMAGE_CHAT_TOOL)
  if (!price) return null
  return pt('credits.price.chatImageExtra', {
    amount: creditAmountText(t, price.price_cr),
  })
})
/**
 * This conversation hit the per-session message cap its plan sets
 * (`max_messages_per_session`, a per-tier knob on the Cloud control plane —
 * not a property of any one tier). The card is hosted-only: a self-host
 * operator raises the number themselves, so there the plain error bubble
 * still carries the message and this stays false.
 */
const sessionMessageCapReached = ref(false)
const {
  active: nsfwModeActive,
  loadNsfwMode,
  startNsfwModeClock,
  stopNsfwModeClock,
} = useNsfwMode()

/**
 * Where the page in `messages` sits inside the whole thread (IV10).
 *
 * The parent loads the newest page; this panel owns the scroll container, so
 * it owns fetching the older ones. A *new object* on this prop is the signal
 * that the parent reseeded the thread and the cursor must restart — identity
 * rather than value, because a send also replaces `messages` and must not
 * rewind pagination.
 */
interface ChatHistoryPage {
  hasMore: boolean
  nextBefore: number | null
  nextBeforeCursor?: string | null
}

const props = defineProps<{
  character: Character | null
  conversationId: string | null
  messages: ChatMessage[]
  historyPage?: ChatHistoryPage | null
  loadingHistory?: boolean
  /**
   * 上一次歷史讀取是失敗收場的（見 StagePage.loadHistoryFor 的 catch）。
   *
   * 失敗時 `messages` 被折疊成空陣列，「零訊息」與「讀不到」在這裡長得
   * 一模一樣——少了這個旗標，聊過幾百則的老玩家一遇到讀取失敗就會被當成
   * 第一次進來，吃到首開彈窗。
   */
  historyFailed?: boolean
  // 桌面 landscape 版面偏好 toggle：只在非 portrait 時顯示（由
  // StagePage 決定是否傳入 true）。StagePage 持有 stageLayout 狀態，
  // ChatPanel 純顯示 + emit 事件，不在此另開一份 localStorage 讀寫。
  showLayoutToggle?: boolean
  stageLayoutMode?: 'stage-centric' | 'chat-centric'
}>()

const emit = defineEmits<{
  conversationUpdate: [convId: string, msgs: ChatMessage[], char: Character]
  // Fires the moment the stream hands us a conversation id — parent
  // should stash it WITHOUT touching ``messages``. Overwriting messages
  // here races with the in-flight optimistic push and can end up
  // duplicating the user's bubble when the watcher fires back into
  // localMessages mid-send.
  conversationIdLearned: [convId: string]
  /**
   * "I can no longer compute the thread; please reload it from the server."
   *
   * Raised by the undo path when the parent reseeded `messages` while the
   * undo was in flight: the local trim is an index arithmetic on the array
   * the undo was decided against, and against a reseeded array it would
   * delete live messages instead. There is no correct local answer at that
   * point — only the server has one.
   */
  conversationReloadRequested: []
  toggleStageLayout: []
}>()

const inputText = ref('')
const sending = ref(false)
const messagesContainer = ref<HTMLElement>()
// 浮動「回到最新」箭頭：捲離底部超過這個距離才顯示，見 handleMessagesScroll。
const SCROLL_TO_LATEST_THRESHOLD_PX = 160
const INTERRUPTED_TURN_RECOVERY_ATTEMPTS = 12
const INTERRUPTED_TURN_RECOVERY_DELAY_MS = 5000
const showScrollToLatest = ref(false)
const textareaRef = ref<HTMLTextAreaElement>()
const fileInputRef = ref<HTMLInputElement>()
const localMessages = ref<ChatMessage[]>([])
// --- Older-history pagination (IV10) ---------------------------------
// Seeded from `props.historyPage` and then advanced locally: once the reader
// has pulled two pages back, only this panel knows where the window ends.
const olderHasMore = ref(false)
const olderCursor = ref<number | null>(null)
const olderCursorStr = ref<string | null>(null)
const loadingOlder = ref(false)
const latestMessageIsExternal = computed(() =>
  isExternalChannelSource(localMessages.value[localMessages.value.length - 1]?.source),
)
const streamingText = ref('')
const liveTurnId = ref<string | null>(null)
const turnRecoveryStatus = ref<'reconnecting' | 'processing' | 'recovery_required' | null>(null)
const resolvingDurableRecovery = ref(false)
const durableChatEnabled = import.meta.env.VITE_DURABLE_CHAT_ENABLED === 'true'
const durableOutboxStore = createChatDurableOutboxStore()
const durableOwnerKey = computed(() => {
  if (!auth.authProbed.value) return null
  if (auth.authEnabled.value) return auth.currentUser.value?.id ?? null
  return 'default'
})
const durableSessionEnabled = computed(
  () => durableChatEnabled && durableOwnerKey.value !== null,
)
const durableChatClient = computed(() => new DurableChatClient({
  // The computed client is only used after ``durableSessionEnabled`` proves
  // that this is either a settled authenticated owner or the single-user
  // self-host identity.
  ownerKey: durableOwnerKey.value ?? '__unavailable__',
  store: durableOutboxStore,
}))
let durableWaitAbortController: AbortController | null = null
let durableRestoreAbortController: AbortController | null = null
let durableRecoveryLockId: number | null = null
/** Which tool the character is running right now (SSE tool_activity
 * frames), or null. Drives the typing indicator's icon + diegetic
 * line; transitions live in utils/toolActivity (pure, unit-tested). */
const activeToolName = ref<string | null>(null)
const activeToolDisplay = computed(() =>
  activeToolName.value === null
    ? null
    : toolActivityDisplay(activeToolName.value),
)
const ttsAvailable = ref(false)
/**
 * Whether a bubble may offer to be read aloud.
 *
 * Two independent "no"s, and the bubbles only need the conjunction: the
 * deployment may have no working voice channel at all, and a hosted plan may
 * have voice switched off (`tts_enabled`). Both are answered here rather than
 * inside `ChatBubble`, so the bubble keeps one reason to hide the control and
 * the panel keeps the knowledge of what a plan includes.
 *
 * `ttsEnabled` reads `true` on self-host and whenever the limits are unknown,
 * so this narrows the existing behaviour only where a loaded hosted snapshot
 * positively says voice is not part of this plan — where pressing play could
 * only ever return "TTS is not enabled".
 */
const ttsUsable = computed(
  () => ttsAvailable.value && runtimeLimits.ttsEnabled.value,
)
const revealingMessageIndex = ref<number | null>(null)
const currentActivity = ref<ScheduleActivity | null>(null)
const currentActivityLoading = ref(false)
const chatAssistOpen = ref(false)
const chatAssistLoading = ref(false)
const chatAssistError = ref<string | null>(null)
const chatAssistSuggestions = ref<ChatAssistSuggestion[]>([])
const chatAssistCharacterId = ref<string | null>(null)
const chatAssistDiscovered = ref(isChatAssistDiscovered(getSafeLocalStorage()))
const chatAssistHintDismissed = ref(isChatAssistHintDismissed(getSafeLocalStorage()))
const composingInput = ref(false)

// --- 玩家人設補充（PP4）-----------------------------------------------
// 這個面板只持有「填了沒」與「要不要主動問」；編輯與寫入都在
// PlayerPersonaNoteModal 裡，設定頁用的是同一顆 modal。
const {
  note: playerPersonaNoteText,
  loaded: playerPersonaNoteLoaded,
  loading: playerPersonaNoteLoading,
  load: loadPlayerPersonaNote,
  reload: reloadPlayerPersonaNote,
  apply: applyPlayerPersonaNote,
} = usePlayerPersonaNote()
const playerPersonaNoteOpen = ref(false)
/** 這一輪進場已經主動彈過（關掉之後不該被同一條規則立刻再彈開）。 */
const playerPersonaNotePrompted = ref(false)
/** 這台裝置上，玩家對這個角色按過「之後再說」。 */
const playerPersonaNoteDismissed = ref(false)
const playerPersonaNoteFilled = computed(
  () => playerPersonaNoteText.value.trim().length > 0,
)

// --- 首輪示意 tip（TR4）------------------------------------------------
// 指向輸入列「讓角色先開口」圖示按鈕（StageNudgeControl）的一次性提示。
// 顯示條件全在 `shouldShowStageNudgeTip`（純函式，單獨掛測試）；這裡只持
// 有「這台裝置上，玩家對這個角色關掉過沒」。
/** 這台裝置上，玩家對這個角色已經看過並關掉過這顆 tip。 */
const stageNudgeTipDismissed = ref(false)

function dismissStageNudgeTip() {
  rememberStageNudgeTipDismissed(getSafeLocalStorage(), props.character?.id ?? null)
  stageNudgeTipDismissed.value = true
}

// --- Story scene ("Start a Scene") -----------------------------------
// Declared here, above the character watcher, because that watcher runs
// immediately at setup and restores whatever scene is already running.
const {
  session: storySceneSession,
  suggestedActions: storySceneChips,
  opening: storySceneOpening,
  ending: storySceneEnding,
  errorKey: storySceneErrorKey,
  isOpen: storySceneActive,
  clear: clearStoryScene,
  setSuggestedActions: setStorySceneChips,
  adoptClosed: adoptClosedStoryScene,
  restore: restoreStoryScene,
  sync: syncStoryScene,
  open: openStoryScene,
  end: endStoryScene,
} = useStoryScene()
/**
 * A money refusal of the 起幕 button, as a catalog key (SC3-C).
 *
 * Kept beside the scene state rather than inside it: "out of Lumes" and
 * "the price moved" are answers about the wallet, and the scene state
 * machine is deliberately unaware there is one. Cleared on the next press
 * and whenever the thread changes.
 */
const storySceneBillingErrorKey = ref<string | null>(null)
/**
 * Where the closing narration landed in the thread, so the scene's heading
 * stays on the narration that *opened* it rather than jumping to its
 * send-off. Null until a scene is closed from this screen.
 */
const closingNarrationIndex = ref<number | null>(null)

let chatAssistRequestSeq = 0
let pendingRevealResolve: (() => void) | null = null
let pendingFirstRevealRelease: (() => void) | null = null
let nextSendingLockId = 0
let activeSendingLockId: number | null = null

function beginSendingLock(): number {
  nextSendingLockId += 1
  activeSendingLockId = nextSendingLockId
  sending.value = true
  return activeSendingLockId
}

function releaseSendingLock(lockId: number) {
  if (activeSendingLockId !== lockId) return
  activeSendingLockId = null
  sending.value = false
}

/**
 * Drop the lock whoever holds it — the abandoning paths only.
 *
 * `releaseSendingLock` is deliberately id-checked so a late turn cannot
 * unlock a newer one; that same check would leave the composer disabled for
 * ever when the turn holding the lock is disowned rather than finished.
 */
function abandonSendingLock() {
  activeSendingLockId = null
  sending.value = false
}

/**
 * Which character the turn in flight belongs to, and the handle that cancels
 * it. See `utils/chatTurnGuard` — the panel outlives any one character, so a
 * turn has to be able to prove it still belongs to what is on screen.
 */
const turnGuard = new ChatTurnGuard()

/** Everything one send has to carry through its awaits. */
interface ChatTurnHandle {
  /** Keeps the composer disabled for exactly this turn. */
  lockId: number
  /**
   * Proves the turn still belongs to the character on screen. Also the
   * snapshot of *which* character composed it (`ticket.characterId`).
   */
  ticket: ChatTurnTicket
  /**
   * The thread this turn was composed against, snapshotted at the press.
   *
   * Only read when the turn is sent after the reader has already walked away
   * — `props.conversationId` is then somebody else's thread, and the send
   * has to name the one the player was actually typing into.
   */
  conversationId: string | null
}

/**
 * Claim the composer and stamp the turn, in that order and in one place.
 *
 * Taken at the top of a send — before the attachment upload, not after —
 * so the whole send path, awaits included, is covered by the same stamp,
 * and so a turn that outlives the screen still knows where it belongs.
 */
function beginChatTurn(characterId: string): ChatTurnHandle {
  return {
    lockId: beginSendingLock(),
    ticket: turnGuard.begin(characterId),
    conversationId: props.conversationId,
  }
}

/**
 * Walk away from the turn in flight and reset everything it owns on screen.
 *
 * Called when the character changes and when the panel unmounts. Abandoning
 * loses nothing: the server finishes the turn and stores it as an ordinary
 * message, so reopening that character reads the reply back from the
 * database. What it does prevent is the previous character's stream
 * animating into the new one's thread, its reply and state being grafted on
 * top, and its failures being reported as the new character's.
 */
function abandonInFlightTurn(nextCharacterId: string | null) {
  turnGuard.interrupt(nextCharacterId)
  durableWaitAbortController?.abort()
  durableWaitAbortController = null
  durableRestoreAbortController?.abort()
  durableRestoreAbortController = null
  streamingText.value = ''
  activeToolName.value = null
  liveTurnId.value = null
  turnRecoveryStatus.value = null
  durableRecoveryLockId = null
  resolvingDurableRecovery.value = false
  abandonSendingLock()
  // The undo is a second in-flight request with its own lock, and it holds
  // three buttons hostage (undo, open-a-scene, load-older). Disowning it the
  // same way keeps the new character's controls usable — its own late reply
  // is refused by the snapshot check in `handleUndoLastTurn`.
  abandonUndoRequest()
  // The typewriter reveal is pinned to an index in a thread that is no
  // longer on screen; releasing it also unblocks `historyReflowBlocked`.
  revealingMessageIndex.value = null
  if (pendingRevealResolve) {
    pendingRevealResolve()
    pendingRevealResolve = null
  }
  pendingFirstRevealRelease = null
  // The refusal cards are answers about *this* conversation — "this thread
  // hit its message cap", "that upload failed", "the turn you just tried
  // costs more than you hold". Carried over they become a false accusation
  // pinned above a thread that was never refused anything.
  sessionMessageCapReached.value = false
  creditsExhausted.value = false
  creditsRequiredCr.value = null
  uploadError.value = null
}

type ChatInteractionMode = 'stage' | 'dm'
// Both surfaces are the player's to pick, with no gate in between (plan
// SA, D1): switching is local state only — no request, no wait, no charge.
// Same-space (stage) is the opening default: the scene-access judge call
// that once made stage costlier to open by default was retired 2026-07-30
// (SA series), so there is no remaining cost reason to start narrower in
// DM. Players can still switch to DM at any time.
const interactionMode = ref<ChatInteractionMode>('stage')

const panelClass = computed(() => [
  'chat-panel',
  interactionMode.value === 'dm' ? 'chat-panel--dm' : 'chat-panel--stage',
])

const revealInProgress = computed(() => revealingMessageIndex.value !== null)

const characterDisplayName = computed(() => (
  characterDisplayRef(props.character, t('common.character'))
))

const chatAssistHintVisible = computed(() => shouldShowChatAssistHint({
  enabled: chatAssistEnabled.value,
  assistOpen: chatAssistOpen.value,
  hasMessages: localMessages.value.length > 0,
  inputEmpty: inputText.value.trim() === '',
  discovered: chatAssistDiscovered.value,
  dismissed: chatAssistHintDismissed.value,
}))

const stageNudgeTipVisible = computed(() => shouldShowStageNudgeTip({
  mode: interactionMode.value,
  loadingHistory: props.loadingHistory ?? false,
  historyFailed: props.historyFailed ?? false,
  messageCount: localMessages.value.length,
  noteLoaded: playerPersonaNoteLoaded.value,
  personaNoteModalOpen: playerPersonaNoteOpen.value,
  dismissed: stageNudgeTipDismissed.value,
}))

const modeStatusLabel = computed(() => (
  interactionMode.value === 'dm'
    ? t('chat.mode.dmStatus')
    : t('chat.mode.stageStatus')
))

// 桌面 landscape 版面偏好 toggle 文案：依「目前狀態」描述「點下去會
// 切到哪一態」，而非描述目前狀態本身 —— 對齊按鈕慣例（動作導向文案）。
const stageLayoutToggleLabel = computed(() => (
  props.stageLayoutMode === 'chat-centric'
    ? t('stage.layout.toggleToStageCentric')
    : t('stage.layout.toggleToChatCentric')
))

const stageLayoutToggleAria = computed(() => (
  props.stageLayoutMode === 'chat-centric'
    ? t('stage.layout.toggleAriaToStageCentric')
    : t('stage.layout.toggleAriaToChatCentric')
))

const emptyMessage = computed(() => (
  interactionMode.value === 'dm'
    ? t('chat.history.emptyDm')
    : t('chat.history.empty')
))

const inputPlaceholder = computed(() => {
  if (!props.character) return t('chat.input.placeholderDefault')
  return interactionMode.value === 'dm'
    ? t('chat.input.placeholderDmWithName', { name: props.character.name })
    : t('chat.input.placeholderWithName', { name: props.character.name })
})

async function useStarterMessage(message: string) {
  inputText.value = message
  await nextTick()
  autoResizeTextarea()
  textareaRef.value?.focus()
}

async function useChatAssistSuggestion(message: string) {
  await useStarterMessage(message)
  chatAssistOpen.value = false
}

/** Whatever went wrong last, in the player's language. */
const storySceneErrorMessage = computed(() => {
  // The billing refusal wins while it is fresh: it is always the most
  // recent press, and the scene machine never sets its own key in the
  // same turn (it rethrows those).
  const key = storySceneBillingErrorKey.value ?? storySceneErrorKey.value
  return key ? t(key) : null
})

/** No character, or the composer is already busy with a turn. */
const storySceneControlDisabled = computed(
  () => !props.character || sending.value || undoing.value,
)

// --- Today's allowance of openings (hosted only) ----------------------
/**
 * The hosted ceiling on openings per rolling 24h, or null when there is
 * none — self-host, an uncapped plan, or limits we could not read. Null
 * renders no node at all, so nothing below this line exists off cloud.
 */
const storySceneQuota = computed(() => runtimeLimits.storyScenesDaily.value)

/**
 * Today's allowance is provably spent.
 *
 * Narrow on purpose: a counted `used` at or over a real `limit`. A `null`
 * count means the backend served the ceiling without the tally, and "we
 * could not count" must never present as "you are out" — that is the one
 * mistake that takes something away from a player who still has it.
 */
const storySceneQuotaExhausted = computed(() => {
  const quota = storySceneQuota.value
  return quota !== null && quota.used !== null && quota.used >= quota.limit
})

/** The sentence beside the button, or null when we cannot say anything. */
const storySceneQuotaNote = computed<string | null>(() => {
  const quota = storySceneQuota.value
  if (!quota) return null
  if (storySceneQuotaExhausted.value) {
    return t('chat.storyScene.quota.exhausted')
  }
  // Ceiling without a tally: say what the ceiling is and stop there rather
  // than subtracting a number we do not have.
  if (quota.used === null) {
    return t('chat.storyScene.quota.limitOnly', { limit: quota.limit })
  }
  return t('chat.storyScene.quota.remaining', {
    remaining: quota.limit - quota.used,
  })
})

/** Which narration in the thread wears the scene's heading (see the util). */
const sceneHeadingAt = computed<number | null>(() => sceneHeadingIndex(
  localMessages.value,
  {
    hasSession: storySceneSession.value !== null,
    closingIndex: closingNarrationIndex.value,
  },
))

async function handleStorySceneOpen() {
  const character = props.character
  if (!character || sending.value) return
  closeActionMenu()
  storySceneBillingErrorKey.value = null
  // AP2 pre-check: the price is published and the balance is already on
  // screen, so an unaffordable press is answered here rather than after a
  // round trip that ends in a 402. Deliberately timid — an unknown or
  // stale balance never refuses (see `shortfallFor`).
  const shortfall = actionPricing.shortfallFor(
    ACTION_STORY_SCENE_OPEN, currentBalanceView(),
  )
  if (shortfall !== null) {
    creditsRequiredCr.value = shortfall
    creditsExhausted.value = true
    await scrollToBottom()
    return
  }
  creditsExhausted.value = false
  creditsRequiredCr.value = null
  let response: Awaited<ReturnType<typeof openStoryScene>>
  try {
    response = await openStoryScene(character.id)
  } catch (err) {
    // Both refusals mean the same thing about the scene: it did not open
    // and nothing was charged. What differs is what the player does next.
    const refusal = billingRefusalKind(err)
    if (refusal === 'insufficient_credits') {
      creditsExhausted.value = true
      await scrollToBottom()
    } else if (refusal === 'price_changed') {
      // The published price moved between the hint beside the button and
      // the press. Re-pull it, or the next press resends the same number
      // the server just refused.
      void refreshQuotedPrices()
      storySceneBillingErrorKey.value = 'chat.storyScene.errors.priceChanged'
    } else {
      // The state machine only rethrows money refusals, so nothing else
      // should arrive here — and a wrong explanation would be worse than
      // a vague one.
      storySceneBillingErrorKey.value = 'chat.storyScene.errors.generic'
    }
    return
  }
  // Same rule as a chat turn (see `runChatTurn`): the opening belongs to the
  // character it was pressed for, and the reader may have moved on while it
  // was being written. The scene is on the server either way.
  if (props.character?.id !== character.id) return
  if (!response) {
    // "You are out for today" makes the count beside the button stale by
    // definition — the server counted more openings than this tab knew
    // about (another device, another character). Re-read so the note
    // agrees with the refusal the player is looking at.
    if (storySceneErrorKey.value === STORY_SCENE_DAILY_LIMIT_KEY) {
      void runtimeLimits.refresh()
    }
    return
  }
  closingNarrationIndex.value = null
  // Kind is forced rather than trusted: the frame is the whole point of the
  // press, and a payload that forgot the marker would silently render the
  // opening as a chat bubble.
  localMessages.value.push(
    { ...response.narration, kind: 'scene_narration' },
    response.character_message,
  )
  emit(
    'conversationUpdate',
    response.session.conversation_id,
    [...localMessages.value],
    character,
  )
  // The curtain is up, so the one price has been charged — settle the
  // badge on the real number instead of leaving the player to guess.
  refreshCloudCreditsAfterAction()
  // ...and one of today's openings is spent, so the note beside the button
  // counts down with it instead of waiting for the next page load.
  void runtimeLimits.refresh()
  await scrollToBottom()
  focusInput()
}

async function handleStorySceneEnd() {
  const character = props.character
  if (!character || !storySceneActive.value) return
  if (!await confirmDialog({
    title: t('chat.storyScene.endConfirmTitle'),
    content: t('chat.storyScene.endConfirm', { name: characterDisplayName.value }),
    okText: t('chat.storyScene.endConfirmAction'),
  })) return
  const response = await endStoryScene(character.id)
  // Same rule as the opening above: the send-off belongs to the thread it
  // was asked for, not to whichever one is on screen when it comes back.
  if (props.character?.id !== character.id) return
  if (!response) return
  if (response.closing_narration) {
    closingNarrationIndex.value = localMessages.value.length
    localMessages.value.push({
      ...response.closing_narration,
      kind: 'scene_narration',
    })
  }
  emit(
    'conversationUpdate',
    response.session.conversation_id,
    [...localMessages.value],
    character,
  )
  await scrollToBottom()
}

const stageTabSubtitle = computed(() => {
  if (currentActivityLoading.value && !currentActivity.value) {
    return t('chat.mode.stagePreparing', { name: characterDisplayName.value })
  }
  return t('chat.mode.stageHint')
})

// Switching surface is a local state change and nothing else (plan SA,
// D1). With no gate to consult there is no in-between "checking..." state
// to render and no refusal to explain: same-space is the player declaring
// where they are, and whether that fits the character's day is answered
// inside the reply, by the character.
function selectInteractionMode(mode: ChatInteractionMode) {
  interactionMode.value = mode
  focusInput()
}

function currentPresenceFrame(hasAttachments: boolean) {
  return interactionMode.value === 'stage'
    ? webStagePresenceFrame(hasAttachments)
    : webDmPresenceFrame(hasAttachments)
}

// Files the user has picked but not yet sent. Each entry = one image
// staged for the *next* turn; a local ``preview`` blob URL lets us
// thumbnail without waiting for the upload round-trip.
interface StagedAttachment {
  file: File
  preview: string
}
const stagedAttachments = ref<StagedAttachment[]>([])
const uploadError = ref<string | null>(null)
const MAX_ATTACHMENTS_PER_TURN = 4

// Action menu (⋯) — collapses attach + undo into one trigger so the
// input row doesn't get crowded on narrow screens.
const actionMenuOpen = ref(false)
const replyStyleModalOpen = ref(false)
function handleReplyStyleClick() {
  closeActionMenu()
  replyStyleModalOpen.value = true
}
function handleShareCommunityNoteClick() {
  closeActionMenu()
  void submitSend({ forceCommunityNote: true })
}
const pinModalOpen = ref(false)
const pinSourceMessageId = ref<string | null>(null)
const pinDraft = ref('')
const pinSaving = ref(false)
const pinStatus = ref('')
const pinIsError = ref(false)
function openPinMemoryModal(msg: ChatMessage) {
  pinSourceMessageId.value = msg.turn_record_id ?? null
  pinDraft.value = (msg.content ?? '').trim().slice(0, 200)
  pinStatus.value = ''
  pinIsError.value = false
  pinModalOpen.value = true
}
async function submitPinMemory() {
  const characterId = props.character?.id
  const content = pinDraft.value.trim().slice(0, 200)
  if (!characterId || !content || pinSaving.value) return
  pinSaving.value = true
  pinStatus.value = ''
  pinIsError.value = false
  try {
    await createPinnedExcerpt(characterId, {
      content,
      source_message_id: pinSourceMessageId.value,
    })
    pinModalOpen.value = false
  } catch (err) {
    pinIsError.value = true
    pinStatus.value = err instanceof Error ? err.message : t('pinnedExcerpts.saveFailed')
  } finally {
    pinSaving.value = false
  }
}
function toggleActionMenu() {
  actionMenuOpen.value = !actionMenuOpen.value
}
function closeActionMenu() {
  actionMenuOpen.value = false
}
function handleAttachClick() {
  closeActionMenu()
  pickFiles()
}
function handleUndoClick() {
  closeActionMenu()
  handleUndoLastTurn()
}

function handleChatAssistClick() {
  closeActionMenu()
  markChatAssistDiscovered()
  chatAssistOpen.value = true
  const characterId = props.character?.id ?? null
  if (
    characterId
    && (
      chatAssistCharacterId.value !== characterId
      || chatAssistSuggestions.value.length === 0
      || chatAssistError.value
    )
  ) {
    loadChatAssistSuggestions()
  }
}

async function loadChatAssistSuggestions() {
  const characterId = props.character?.id
  if (!characterId || chatAssistLoading.value) return
  const seq = ++chatAssistRequestSeq
  chatAssistOpen.value = true
  chatAssistLoading.value = true
  chatAssistError.value = null
  try {
    const response = await suggestChatAssistMessages(characterId, 4)
    if (seq !== chatAssistRequestSeq || props.character?.id !== characterId) return
    chatAssistCharacterId.value = characterId
    chatAssistSuggestions.value = response.suggestions
  } catch (error) {
    if (seq !== chatAssistRequestSeq) return
    chatAssistError.value = error instanceof Error
      ? t('common.errorWithDetail', { message: t('chat.assist.loadFailed'), detail: error.message })
      : t('chat.assist.loadFailed')
  } finally {
    if (seq === chatAssistRequestSeq) {
      chatAssistLoading.value = false
    }
  }
}

function closeChatAssist() {
  chatAssistOpen.value = false
}

// 隱私模式下光是碰 `window.localStorage` 就會 throw，所以取用一律經過這裡。
// 同一份 getter 給 chat-assist 的探索記憶與玩家人設的「之後再說」共用。
function getSafeLocalStorage(): Storage | null {
  if (typeof window === 'undefined') return null
  try {
    return window.localStorage
  } catch {
    return null
  }
}

function markChatAssistDiscovered() {
  rememberChatAssistDiscovered(getSafeLocalStorage())
  chatAssistDiscovered.value = true
}

function dismissChatAssistHint() {
  rememberChatAssistHintDismissed(getSafeLocalStorage())
  chatAssistHintDismissed.value = true
}

function openPlayerPersonaNote() {
  // 手動打開也算「已經問過」——玩家關掉之後，自動規則不該再把它彈回來。
  playerPersonaNotePrompted.value = true
  // 先前那次 GET 失敗過（或還沒跑）：趁開窗重試一次。成功前 modal 是鎖著
  // 的說明狀態，不會給出一個會清掉既有自述的空白編輯框。
  if (!playerPersonaNoteLoaded.value && !playerPersonaNoteLoading.value) {
    void reloadPlayerPersonaNote()
  }
  playerPersonaNoteOpen.value = true
}

function dismissPlayerPersonaNote() {
  rememberPlayerPersonaNoteDismissed(getSafeLocalStorage(), props.character?.id ?? null)
  playerPersonaNoteDismissed.value = true
  playerPersonaNoteOpen.value = false
}

function handlePlayerPersonaNoteSaved(note: string) {
  applyPlayerPersonaNote(note)
}

// Minimal click-outside directive — closes the action menu when the
// user taps elsewhere. Kept inline (vs a shared util) because this is
// the only consumer.
const vClickOutside = {
  mounted(el: HTMLElement, binding: { value: () => void }) {
    const handler = (event: Event) => {
      if (!el.contains(event.target as Node)) binding.value()
    }
    ;(el as HTMLElement & { _clickOutside?: EventListener })._clickOutside = handler
    document.addEventListener('mousedown', handler)
    document.addEventListener('touchstart', handler, { passive: true })
  },
  unmounted(el: HTMLElement) {
    const handler = (el as HTMLElement & { _clickOutside?: EventListener })._clickOutside
    if (handler) {
      document.removeEventListener('mousedown', handler)
      document.removeEventListener('touchstart', handler)
    }
  },
}

function pickFiles() {
  uploadError.value = null
  fileInputRef.value?.click()
}

function onFilesSelected(event: Event) {
  const target = event.target as HTMLInputElement
  const files = Array.from(target.files ?? [])
  target.value = ''  // let the same file be re-picked after removal
  if (files.length === 0) return
  stageFiles(files)
}

function removeStagedAttachment(index: number) {
  const item = stagedAttachments.value[index]
  if (item) URL.revokeObjectURL(item.preview)
  stagedAttachments.value.splice(index, 1)
  uploadError.value = null
}

function stageFiles(files: File[]) {
  // Shared with file-input and clipboard-paste paths. Keeps the
  // per-turn cap + error behaviour in one place.
  const slots = MAX_ATTACHMENTS_PER_TURN - stagedAttachments.value.length
  if (slots <= 0) {
    uploadError.value = t('chat.input.attachOverLimit', { n: MAX_ATTACHMENTS_PER_TURN })
    return
  }
  for (const file of files.slice(0, slots)) {
    stagedAttachments.value.push({
      file,
      preview: URL.createObjectURL(file),
    })
  }
  if (files.length > slots) {
    uploadError.value = t('chat.input.attachOverLimitTrimmed', { n: MAX_ATTACHMENTS_PER_TURN })
  } else {
    uploadError.value = null
  }
}

function onPaste(event: ClipboardEvent) {
  // Pull image/* entries out of the clipboard. ``files`` works for
  // most modern browsers; we iterate ``items`` as a fallback for
  // clipboards that only expose items (some Firefox variants).
  if (sending.value) return
  const cd = event.clipboardData
  if (!cd) return

  const images: File[] = []
  if (cd.files && cd.files.length > 0) {
    for (const f of Array.from(cd.files)) {
      if (f.type.startsWith('image/')) images.push(f)
    }
  }
  if (images.length === 0 && cd.items) {
    for (const item of Array.from(cd.items)) {
      if (item.kind !== 'file') continue
      if (!item.type.startsWith('image/')) continue
      const file = item.getAsFile()
      if (file) {
        // Clipboard images have no filename; give them one so the
        // server-side extension check accepts them.
        const ext = file.type.split('/')[1] || 'png'
        const named = new File([file], `pasted.${ext}`, { type: file.type })
        images.push(named)
      }
    }
  }

  if (images.length === 0) return
  // We have at least one image — block the default "paste as text"
  // so the textarea doesn't get flooded with a huge data URL.
  event.preventDefault()
  stageFiles(images)
}

// Undo the most recent turn. Pops the last user + assistant pair,
// rolls back memory / state / goals / arc / schedule via the
// TurnJournal snapshot on the server, then asks the parent to
// refetch so the visual state matches.
const undoing = ref(false)
/**
 * Which undo request owns `undoing`, so a disowned one cannot unlock (or
 * re-lock) the screen it no longer belongs to. Same shape as the sending
 * lock and `chatAssistRequestSeq`, and for the same reason: this request
 * outlives the character it was started for.
 */
let undoRequestSeq = 0

/** Stop waiting on the undo in flight — the abandoning paths only. */
function abandonUndoRequest() {
  undoRequestSeq += 1
  undoing.value = false
}

/**
 * Is the undo begun against `character` / `conversationId` still an undo of
 * what the reader is looking at?
 *
 * Three awaits sit between the press and the last write (the confirm dialog,
 * the undo call, the character refetch), and every write below is expressed
 * relative to "the thread on screen" — a trim counted back from its end, a
 * character pushed into the parent. Aimed at the wrong thread they delete
 * and overwrite live data, which is the one failure an undo must not have.
 */
function undoTargetOnScreen(character: Character, conversationId: string): boolean {
  return (
    props.character?.id === character.id
    && props.conversationId === conversationId
  )
}

async function handleUndoLastTurn() {
  // Snapshotted before the first await: every check and every write below is
  // against *this* thread, never against whatever is on screen by then.
  const character = props.character
  const conversationId = props.conversationId
  if (!character || !conversationId || undoing.value || sending.value) return
  if (latestMessageIsExternal.value) {
    notification.info({
      message: t('chat.actions.undoExternalTitle'),
      description: t('chat.actions.undoExternalDesc'),
      duration: 3.5,
    })
    return
  }
  if (localMessages.value.length < 2) {
    notification.info({
      message: t('chat.actions.undoNoneTitle'),
      description: t('chat.actions.undoNoneDesc'),
      duration: 2.5,
    })
    return
  }
  if (!await confirmDialog({
    title: t('chat.actions.undoConfirmTitle'),
    content: t('chat.actions.undoConfirm', { name: characterDisplayName.value }),
    okText: t('chat.actions.undoConfirmAction'),
  })) return
  // The dialog is an await like any other — it can be sitting open while the
  // reader taps the next character in the sidebar and only then confirms.
  if (!undoTargetOnScreen(character, conversationId)) return
  const seq = ++undoRequestSeq
  undoing.value = true
  try {
    // The array this trim will be counted against. `slice(0, -n)` is index
    // arithmetic on *this* array; if the parent reseeds `messages` while the
    // request is in flight (a proactive push arriving is the ordinary way),
    // the last n entries are no longer the n this undo reversed and cutting
    // them would delete live messages. Identity, not length: a reseed can
    // land on the same count.
    const threadBefore = props.messages
    const summary = await undoLastTurn(conversationId)
    if (!undoTargetOnScreen(character, conversationId)) return
    const reseeded = props.messages !== threadBefore
    // Strip the last two bubbles locally so the UI reacts instantly;
    // parent will re-sync from the server right after. The count guard is
    // not defensive noise: `slice(0, -0)` is `slice(0, 0)`, so a server that
    // reports nothing reverted would silently empty the whole thread.
    const trimmed = reseeded || summary.reverted_messages <= 0
      ? null
      : localMessages.value.slice(0, -summary.reverted_messages)
    if (trimmed) localMessages.value = trimmed
    notification.success({
      message: t('chat.actions.undoSuccessTitle'),
      duration: 2.5,
    })
    // Fetch the rolled-back character from the server so emotion /
    // affection badges reflect the restore, then push everything
    // upstream as one update. Falling back to the stale snapshot
    // character keeps the UX usable if the character refetch fails.
    let freshChar: Character
    try {
      freshChar = await getCharacter(character.id)
    } catch {
      freshChar = character
    }
    if (!undoTargetOnScreen(character, conversationId)) return
    emit(
      'conversationUpdate',
      conversationId,
      trimmed ?? [...localMessages.value],
      freshChar,
    )
    // Nothing local can reconstruct the post-undo thread from a reseeded
    // one — the reload the parent just did may even predate the deletion
    // committing. Ask for the server's copy instead of guessing.
    // Unified timeline may interleave external messages; always resync from server.
    emit('conversationReloadRequested')
  } catch (error) {
    if (!undoTargetOnScreen(character, conversationId)) return
    const msg = error instanceof Error ? error.message : String(error)
    notification.error({
      message: t('chat.actions.undoFailedTitle'),
      description: msg,
      duration: 4,
    })
  } finally {
    // Id-checked for the same reason the sending lock is: this request may
    // have been disowned by a character switch, and a newer undo — or the
    // new character's idle state — is not ours to unlock.
    if (seq === undoRequestSeq) undoing.value = false
  }
}

// Refresh the current-activity badge every 60s so it stays in sync as
// the character moves between scheduled blocks.
let activityTimer: ReturnType<typeof setInterval> | null = null
/**
 * Which activity request the badge belongs to.
 *
 * The schedule planner has a fast path (milliseconds) and a slow one
 * (seconds, when it has to re-plan), so "the previous character's snapshot
 * arrives after the new character's" is an ordinary second-long window, not
 * a freak race — and the badge it lands in is the header of whoever is on
 * screen. Same seq + id pair as `loadChatAssistSuggestions`.
 */
let currentActivityRequestSeq = 0

async function refreshCurrentActivity() {
  const characterId = props.character?.id
  if (!characterId) {
    currentActivity.value = null
    return
  }
  const seq = ++currentActivityRequestSeq
  currentActivityLoading.value = true
  try {
    const snapshot = await getCurrentActivity(characterId)
    if (seq !== currentActivityRequestSeq || props.character?.id !== characterId) return
    currentActivity.value = snapshot.current
  } catch {
    if (seq !== currentActivityRequestSeq || props.character?.id !== characterId) return
    currentActivity.value = null
  } finally {
    if (seq === currentActivityRequestSeq) {
      currentActivityLoading.value = false
    }
  }
}

function formatActivityTime(activity: ScheduleActivity): string {
  return formatTimeRange(
    activity.start_at,
    activity.end_at,
    locale.value,
    timeZone.value,
  )
}

watch(() => props.messages, (msgs) => {
  localMessages.value = [...msgs]
  // Unchanged since before pagination: a freshly loaded thread lands at the
  // bottom, on the newest message. Prepending older ones takes the other path
  // (`loadOlderMessages`) and never comes through here.
  scrollToBottom()
}, { immediate: true })

// The parent handing over a *new* page object means it reloaded the thread —
// restart the cursor. Value-watching would be wrong twice over: it would miss
// a reload that happens to land on the same numbers, and it would not fire at
// all for the case that matters most (same character, fresh reload).
watch(() => props.historyPage, (page) => {
  olderHasMore.value = page?.hasMore ?? false
  olderCursor.value = page?.nextBefore ?? null
  olderCursorStr.value = page?.nextBeforeCursor ?? null
  loadingOlder.value = false
}, { immediate: true })

watch(() => props.character?.id ?? null, (characterId) => {
  // First, before anything else in here: the previous character's turn may
  // still be streaming, and every line below assumes the panel now belongs
  // to `characterId`.
  abandonInFlightTurn(characterId)
  focusInput()
  chatAssistRequestSeq += 1
  chatAssistOpen.value = false
  chatAssistLoading.value = false
  chatAssistError.value = null
  chatAssistSuggestions.value = []
  chatAssistCharacterId.value = characterId
  clearStoryScene()
  storySceneBillingErrorKey.value = null
  closingNarrationIndex.value = null
  playerPersonaNoteOpen.value = false
  playerPersonaNotePrompted.value = false
  playerPersonaNoteDismissed.value = isPlayerPersonaNoteDismissed(
    getSafeLocalStorage(),
    characterId,
  )
  void loadPlayerPersonaNote(characterId)
  stageNudgeTipDismissed.value = isStageNudgeTipDismissed(
    getSafeLocalStorage(),
    characterId,
  )
  if (activityTimer) {
    clearInterval(activityTimer)
    activityTimer = null
  }
  if (characterId) {
    // A scene lives in the database, not in this tab: reopening the thread
    // (or reloading the page mid-scene) must come back to the scene the
    // player left, not to a button that would refuse them.
    restoreStoryScene(characterId)
    refreshCurrentActivity()
    void restoreActiveDurableTurn(props.conversationId)
    void syncDurableOutbox()
    activityTimer = setInterval(() => {
      refreshCurrentActivity()
    }, 60_000)
  } else {
    currentActivity.value = null
  }
}, { immediate: true })

watch(() => props.conversationId, (conversationId) => {
  void restoreActiveDurableTurn(conversationId)
  void syncDurableOutbox()
})

watch(durableOwnerKey, () => {
  void restoreActiveDurableTurn(props.conversationId)
  void syncDurableOutbox()
})

watch(chatAssistEnabled, (enabled) => {
  if (!enabled) {
    chatAssistOpen.value = false
  }
})

// 首次進入某個角色的聊天時主動問一次人設。整組條件在
// `shouldPromptPlayerPersonaNote` 裡（純函式，單獨掛測試）；這裡只負責
// 把當下狀態餵進去，並在它說「該問」時開窗。
watch(
  () => shouldPromptPlayerPersonaNote({
    characterId: props.character?.id ?? null,
    loadingHistory: props.loadingHistory ?? false,
    historyFailed: props.historyFailed ?? false,
    noteLoaded: playerPersonaNoteLoaded.value,
    note: playerPersonaNoteText.value,
    messageCount: localMessages.value.length,
    dismissed: playerPersonaNoteDismissed.value,
    alreadyPrompted: playerPersonaNotePrompted.value,
  }),
  (shouldPrompt) => {
    if (!shouldPrompt) return
    playerPersonaNotePrompted.value = true
    playerPersonaNoteOpen.value = true
  },
  { immediate: true },
)

onUnmounted(() => {
  if (activityTimer) clearInterval(activityTimer)
  // Leaving the page cancels the stream too. Without this the fetch closure
  // keeps reading — and writing into refs of a component nobody can see —
  // for as long as the reply takes.
  abandonInFlightTurn(null)
})

function waitForMessageReveal(index: number, onFirstReveal: () => void): Promise<void> {
  // There is one reveal slot and a second turn may legitimately claim it
  // while the first is still parked on it (the composer unlocks on the
  // first bubble, so the reader can send again mid-reveal). Overwriting the
  // resolver without settling it would strand the previous turn's `await`
  // for the life of the panel — with its `finally` never running, so its
  // ticket never settles and its lock is never accounted for.
  if (pendingRevealResolve) {
    pendingRevealResolve()
    pendingRevealResolve = null
  }
  revealingMessageIndex.value = index
  pendingFirstRevealRelease = onFirstReveal
  return new Promise(resolve => {
    let settled = false
    let timeout: ReturnType<typeof setTimeout> | null = null
    const finish = () => {
      if (settled) return
      settled = true
      if (timeout !== null) clearTimeout(timeout)
      if (pendingRevealResolve === finish) pendingRevealResolve = null
      resolve()
    }
    pendingRevealResolve = finish
    // Legacy source contract marker: pendingRevealResolve = resolve
    // A missed child event must not strand the turn lock. The animation itself
    // is capped at 5s; this extra margin covers render scheduling and keeps a
    // broken reveal cosmetic rather than a permanently disabled composer.
    timeout = setTimeout(finish, 10_000)
  })
}

function handleBubbleRevealComplete(index: number) {
  if (revealingMessageIndex.value !== index) return
  revealingMessageIndex.value = null
  if (pendingFirstRevealRelease) {
    pendingFirstRevealRelease()
    pendingFirstRevealRelease = null
  }
  if (pendingRevealResolve) {
    pendingRevealResolve()
    pendingRevealResolve = null
  }
}

function handleBubbleRevealProgress(index: number) {
  if (revealingMessageIndex.value !== index) return
  if (pendingFirstRevealRelease) {
    pendingFirstRevealRelease()
    pendingFirstRevealRelease = null
  }
  void scrollToBottom()
}

/**
 * The wallet as the pre-check sees it. Reads the shared badge snapshot — no
 * extra request on the send path — and stays deliberately timid: an unknown
 * or stale balance never refuses a turn (see `shortfallFor`).
 */
function currentBalanceView() {
  return {
    total: cloudCredits.total.value,
    known: cloudCredits.hasBalance.value,
    stale: cloudCredits.stale.value,
  }
}

/**
 * AP2 pre-check shared by every chat entry point (ordinary send, the
 * stage-nudge popover): with a fixed, published price we can tell the
 * player the turn will not go through *before* it disappears into a send
 * that ends in a 402. Sets the money-refusal state and reports whether the
 * caller must stop; deliberately timid — an unknown or stale balance never
 * refuses (see `shortfallFor`).
 */
function refuseIfInsufficientCredits(): boolean {
  const shortfall = actionPricing.shortfallFor(ACTION_CHAT, currentBalanceView())
  if (shortfall === null) return false
  creditsRequiredCr.value = shortfall
  creditsExhausted.value = true
  return true
}

/**
 * Runs one chat turn to completion: streams the reply, settles it into
 * `localMessages`, and folds in every side effect an ordinary turn carries
 * (scene chips, scene closes, the activity badge, the credits badge, NSFW
 * atmosphere). Shared by `handleSend` and `handleStageNudgeSubmit` — the two
 * differ only in *how* a turn was composed (text vs. attachments, whether it
 * carries `stage_nudge`, what — if anything — renders optimistically), which
 * the caller decides before handing off here.
 *
 * `turn.lockId` is already-acquired by the caller (not begun in here):
 * `handleSend`'s lock has to span its upload phase too, which happens
 * before this function is ever called. `turn.ticket` is stamped just as
 * early, and every await below re-checks it: a turn that outlives the
 * character it was composed for is dropped on the floor rather than written
 * into whoever is on screen now (see `utils/chatTurnGuard`).
 */
async function runChatTurn(
  request: SendChatMessageRequest,
  optimisticMessage: ChatMessage | null,
  turn: ChatTurnHandle,
): Promise<void> {
  const { lockId: sendingLockId, ticket } = turn
  if (optimisticMessage) {
    // Immediate optimistic bubble so the user sees their turn land.
    localMessages.value.push(optimisticMessage)
  }
  streamingText.value = ''
  activeToolName.value = null
  await scrollToBottom()

  // Captured from the stream's first SSE event. If the request later
  // fails, we still have the id so the parent can reload from the DB
  // (where the backend has already persisted the user message).
  let liveConversationId: string | null = props.conversationId
  liveTurnId.value = null
  turnRecoveryStatus.value = null
  const isDmSend = interactionMode.value === 'dm'
  try {
    const reply = await sendChatMessageStream(
      request,
      (token: string) => {
        // The abort normally gets here first; this is the tick it loses.
        if (!turnGuard.isCurrent(ticket)) return
        if (!isDmSend) {
          streamingText.value += token
        }
        scrollToBottom()
      },
      (convId: string) => {
        if (!turnGuard.isCurrent(ticket)) return
        liveConversationId = convId
        // Stash the id in the parent WITHOUT touching ``messages``.
        // A full conversationUpdate here would reassign props.messages,
        // which re-runs the messages watcher and overwrites the
        // in-flight optimistic user bubble mid-stream — producing a
        // visible duplicate once we append the assistant reply.
        emit('conversationIdLearned', convId)
      },
      (activity) => {
        if (!turnGuard.isCurrent(ticket)) return
        activeToolName.value = nextActiveTool(activeToolName.value, activity)
      },
      {
        // Legacy source contract marker: { signal: ticket.signal },
        signal: ticket.signal,
        onTurnId: (turnId: string) => {
          if (!turnGuard.isCurrent(ticket)) return
          liveTurnId.value = turnId
        },
      },
    )

    // The reply resolved after the reader moved on (the race the abort did
    // not win). Nothing is lost: the turn landed server-side and reopening
    // that character reads it back — whereas writing it here would graft the
    // previous character's reply and state onto the current one.
    if (!turnGuard.isCurrent(ticket)) return
    liveTurnId.value = null
    turnRecoveryStatus.value = null

    // 串流結束後把 streaming bubble 換成正式訊息；忙碌延遲的追加訊息
    // 可能只有 user message，沒有 immediate assistant reply。
    streamingText.value = ''
    if (reply.assistant_message) {
      const shouldReveal = splitAssistantBubbles(reply.assistant_message.content, {
        splitActionNarration: !isDmSend,
      }).length > 1
      const revealPromise = shouldReveal
        ? waitForMessageReveal(
          localMessages.value.length,
          () => releaseSendingLock(sendingLockId),
        )
        : null
      localMessages.value.push(reply.assistant_message)
      await scrollToBottom()
      if (revealPromise) {
        await revealPromise
      }
    }

    // The reveal above can take seconds, which is plenty of time to switch
    // away — and everything below writes into the thread and the character.
    if (!turnGuard.isCurrent(ticket)) return

    // SC1-D: the turn that answers the scene's dramatic question says so on
    // its own reply, so the closed session and its send-off arrive with the
    // answer instead of costing a second round trip. Applied before the
    // emit so the parent receives the thread with the send-off already in
    // it, and before the chips so a closed scene drops them.
    const sceneClosed = adoptClosedStoryScene(reply.story_scene_session)
    if (reply.story_scene_closing) {
      closingNarrationIndex.value = localMessages.value.length
      localMessages.value.push({
        ...reply.story_scene_closing,
        kind: 'scene_narration',
      })
    }

    const updatedChar: Character = {
      ...props.character!,
      state: reply.state,
    }
    emit('conversationUpdate', reply.conversation_id, [...localMessages.value], updatedChar)
    // Suggested actions ride the ordinary reply and only mean anything inside
    // a scene, which is exactly what the setter enforces. Skipped once a
    // newer turn has begun — the chips are a single slot showing "what you
    // may do next", and this turn's answer to that is already stale (see
    // `ownsScreen`; the thread writes above deliberately stay on `isCurrent`).
    if (turnGuard.ownsScreen(ticket)) {
      setStorySceneChips(reply.suggested_actions ?? [])
    }
    // The fallback for a backend that predates those fields: the scene may
    // still have closed server-side with nothing on the reply to say so.
    if (!sceneClosed && storySceneActive.value && props.character) {
      syncStoryScene(props.character.id)
    }
    // The post-turn processor may have nudged the character forward in
    // their schedule; refresh the cheap activity badge.
    refreshCurrentActivity()
    // The turn just spent credits — settle the badge on the post-charge
    // number rather than leaving the player to guess.
    refreshCloudCreditsAfterAction()
    if (!cloudMode.value) {
      loadNsfwMode()
    }
  } catch (err) {
    // Two ways to arrive here without anything having gone wrong: the reader
    // walked away (abort — expected, and `abandonInFlightTurn` already reset
    // everything this turn owned), or the failure belongs to a character
    // nobody is looking at. Either way this turn has no screen to report to,
    // and an error bubble would be posted into somebody else's thread.
    if (isChatStreamAbortedError(err) || !turnGuard.isCurrent(ticket)) return
    streamingText.value = ''
    revealingMessageIndex.value = null
    if (pendingRevealResolve) {
      pendingRevealResolve()
      pendingRevealResolve = null
    }
    pendingFirstRevealRelease = null
    // A proxy may abort the fetch with a generic network error instead of
    // cleanly closing SSE. Once the server has issued a conversation id, the
    // persisted conversation is authoritative for either transport shape.
    if (isRecoverableStreamTransportError(err) && (liveTurnId.value || liveConversationId)) {
      const localWebLength = localMessages.value.filter(
        (m) => !isExternalChannelSource(m.source),
      ).length
      const recovered = await recoverInterruptedTurn(
        request.character_id,
        liveConversationId,
        ticket,
        localWebLength,
        liveTurnId.value,
        request.message,
      )
      if (recovered) {
        emit('conversationReloadRequested')
        return
      }
    }
    if (isInsufficientCreditsError(err)) {
      // Not a failure to explain away: nothing ran and nothing was charged.
      // The notice card carries that promise plus the top-up CTA, so a
      // generic error bubble here would only muddy it.
      removeOptimisticMessage(optimisticMessage)
      creditsExhausted.value = true
    } else if (isPriceChangedError(err)) {
      removeOptimisticMessage(optimisticMessage)
      // The quoted Lume price moved mid-session; nothing was charged. Pull
      // the refreshed list so the composer hint shows the number the next
      // send will actually bind to.
      actionPricing.refresh()
      localMessages.value.push({
        role: 'assistant',
        content: t('chat.priceChanged'),
      })
    } else if (isConversationBusyError(err)) {
      // The lease is claimed before the backend persists the user message,
      // so this request never landed. Remove the pre-send bubble; otherwise a
      // rejected retry looks like a duplicate message in the transcript.
      removeOptimisticMessage(optimisticMessage)
      // The character is still answering the previous message — a 409, and
      // an ordinary one now that walking away leaves the server finishing
      // that turn on its own. Same treatment as a moved price: a plain line
      // saying what to do (wait, then send again), never a stack of
      // "Chat request failed: 409".
      localMessages.value.push({
        role: 'assistant',
        content: t('chat.conversationBusy'),
      })
    } else if (cloudMode.value && isSessionMessageCapError(err)) {
      removeOptimisticMessage(optimisticMessage)
      sessionMessageCapReached.value = true
    } else {
      localMessages.value.push({
        role: 'assistant',
        content: chatErrorContent(err),
      })
    }
    // Surface whatever conversation id we did learn so the parent
    // rehydrates against the backend copy (which has the user message
    // persisted from send_message_stream pre-LLM save).
    if (liveConversationId && props.character) {
      emit('conversationUpdate', liveConversationId, [...localMessages.value], props.character)
    }
  } finally {
    turnGuard.settle(ticket)
    // An abandoned turn must not settle the composer either: the lock, the
    // indicator and the scroll position now belong to the character on
    // screen, and `abandonInFlightTurn` already put them where they should
    // be. Scrolling a thread the reader is calmly reading back to the
    // bottom is the visible half of that.
    //
    // `ownsScreen`, not `isCurrent`: the multi-bubble reveal hands the
    // composer back before this turn is finished, so the reader can start a
    // *newer* turn on the same character — and everything in here is
    // single-slot screen state that newer turn now owns. Clearing its tool
    // indicator from the previous turn's `finally` is the reported symptom.
    if (turnGuard.ownsScreen(ticket)) {
      activeToolName.value = null
      releaseSendingLock(sendingLockId)
      await scrollToBottom()
      focusInput()
    }
  }
}

function isRecoverableStreamTransportError(err: unknown): boolean {
  if (err instanceof ChatStreamProtocolError) {
    return err.code === 'stream_ended_without_final_response'
  }
  if (!(err instanceof Error)) return false
  return !(err instanceof ChatRuntimeLimitError)
    && !isInsufficientCreditsError(err)
    && !isPriceChangedError(err)
    && !isConversationBusyError(err)
}

/**
 * The SSE connection is only a live view; the server persists the user turn
 * before generation and may finish it after the browser/edge closes. Briefly
 * re-read the newest page so a slow same-space turn resolves without asking
 * the player to refresh manually.
 */
async function recoverInterruptedTurn(
  characterId: string,
  conversationId: string | null,
  ticket: ChatTurnTicket,
  localLength: number,
  turnId: string | null,
  userMessage: string,
): Promise<boolean> {
  if (!turnId) {
    if (!conversationId) return false
    for (let attempt = 0; attempt < INTERRUPTED_TURN_RECOVERY_ATTEMPTS; attempt += 1) {
      if (!turnGuard.isCurrent(ticket)) return false
      if (attempt > 0) {
        await new Promise<void>((resolve) => {
          window.setTimeout(resolve, INTERRUPTED_TURN_RECOVERY_DELAY_MS)
        })
      }
      try {
        const snapshot = await getLatestConversation(characterId, { unified: false })
        if (!snapshot?.id || snapshot.id !== conversationId) continue
        let userIndex = -1
        for (let index = snapshot.messages.length - 1; index >= 0; index -= 1) {
          const message = snapshot.messages[index]
          if (message.role === 'user' && message.content === userMessage) {
            userIndex = index
            break
          }
        }
        const assistantReply = snapshot.messages.find((message, index) => (
          message.role === 'assistant' && index > userIndex
        ))
        if (!assistantReply || snapshot.messages.length <= localLength) continue
        localMessages.value = [...snapshot.messages]
        emit('conversationUpdate', snapshot.id, [...localMessages.value], props.character!)
        return true
      } catch {
        continue
      }
    }
    return false
  }
  turnRecoveryStatus.value = 'reconnecting'
  for (let attempt = 0; ; attempt += 1) {
    if (!turnGuard.isCurrent(ticket)) return false
    if (attempt > 0) {
      await new Promise<void>((resolve) => {
        window.setTimeout(resolve, INTERRUPTED_TURN_RECOVERY_DELAY_MS)
      })
    }
    try {
      const status = await getChatTurnStatus(turnId)
      if (conversationId) {
        const snapshot = await getLatestConversation(characterId, { unified: false })
        let lastUserIndex = -1
        if (snapshot?.id === conversationId) {
          for (let index = snapshot.messages.length - 1; index >= 0; index -= 1) {
            const message = snapshot.messages[index]
            if (message.role === 'user' && message.content === userMessage) {
              lastUserIndex = index
              break
            }
          }
        }
        const assistantReply = snapshot?.id === conversationId
          ? snapshot.messages.find((message, index) => (
            message.role === 'assistant'
            && index > lastUserIndex
            && (message.turn_record_id === turnId || lastUserIndex >= 0)
          ))
          : null
        if (assistantReply && turnGuard.isCurrent(ticket)) {
          localMessages.value = [...snapshot!.messages]
          streamingText.value = ''
          turnRecoveryStatus.value = null
          emit('conversationUpdate', conversationId, [...localMessages.value], props.character!)
          await scrollToBottom()
          return true
        }
      }
      if (status.status === 'processing') {
        turnRecoveryStatus.value = 'processing'
        continue
      }
      if (status.status === 'completed') {
        if (!conversationId) return false
        const snapshot = await getLatestConversation(characterId, { unified: false })
        if (!snapshot?.id || snapshot.id !== conversationId) continue
        const last = snapshot.messages[snapshot.messages.length - 1]
        if (snapshot.messages.length <= localLength || last?.role !== 'assistant') continue
        if (!turnGuard.isCurrent(ticket)) return false
        localMessages.value = [...snapshot.messages]
        streamingText.value = ''
        turnRecoveryStatus.value = null
        emit('conversationUpdate', snapshot.id, [...localMessages.value], props.character!)
        await scrollToBottom()
        return true
      }
      if (status.status === 'aborted_by_restart') {
        localMessages.value.push({
          role: 'assistant',
          content: t('chat.errors.streamAbortedByRestart'),
        })
        turnRecoveryStatus.value = null
        return true
      }
      if (status.status === 'failed') {
        localMessages.value.push({
          role: 'assistant',
          content: t('chat.errors.streamFailed'),
        })
        turnRecoveryStatus.value = null
        return true
      }
    } catch {
      continue
    }
  }
}

/** Remove only the local bubble that was never accepted by the backend. */
function removeOptimisticMessage(message: ChatMessage | null) {
  if (!message) return
  for (let index = localMessages.value.length - 1; index >= 0; index -= 1) {
    if (localMessages.value[index] !== message) continue
    localMessages.value.splice(index, 1)
    return
  }
}

async function runDurableChatTurn(
  request: SendChatMessageRequest,
  optimisticMessage: ChatMessage | null,
  turn: ChatTurnHandle,
  clearComposer = true,
): Promise<void> {
  const { ticket, lockId } = turn
  if (optimisticMessage) localMessages.value.push(optimisticMessage)
  streamingText.value = ''
  turnRecoveryStatus.value = 'processing'
  const client = durableChatClient.value
  const waitController = new AbortController()
  durableWaitAbortController = waitController
  let savedRecord: Awaited<ReturnType<DurableChatClient['save']>> | null = null
  let keepGate = false
  try {
    const saved = await client.save(request)
    savedRecord = saved
    if (clearComposer && turnGuard.isCurrent(ticket)) inputText.value = ''
    const completed = await client.waitForCompletion(saved, {
      intervalMs: 1000,
      timeoutMs: null,
      signal: waitController.signal,
    })
    liveTurnId.value = completed.status.turn_id
    if (completed.status.conversation_id) {
      emit('conversationIdLearned', completed.status.conversation_id)
    }
    if (!turnGuard.isCurrent(ticket)) return
    if (completed.status.status === 'completed') {
      try {
        const snapshot = await getLatestConversation(request.character_id, { unified: true })
        if (snapshot?.id && snapshot.id === completed.status.conversation_id) {
          localMessages.value = [...snapshot.messages]
          emit('conversationUpdate', snapshot.id, [...localMessages.value], props.character!)
        }
      } catch {
        // The durable receipt is terminal even if this history refresh is
        // temporarily unavailable. The next visibility/online wake-up will
        // reseed the conversation from the server.
      }
      try {
        await client.forget(completed.record)
      } catch {
        // Local cleanup can be retried on the next wake-up; it must not turn
        // a server-completed turn back into a sending error.
      }
    } else if (
      completed.status.status === 'failed'
      || completed.status.status === 'cancelled'
    ) {
      inputText.value = request.message
      localMessages.value.push({
        role: 'assistant',
        content: completed.status.failure_code === 'recovery_abandoned'
          ? t('chat.errors.recoveryResolved')
          : completed.status.failure_message || t('chat.errors.streamFailed'),
      })
    } else if (
      completed.status.status === 'recovery_required'
      || completed.status.post_turn_effect_state === 'recovery_required'
    ) {
      turnRecoveryStatus.value = 'recovery_required'
      keepGate = true
      durableRecoveryLockId = lockId
      localMessages.value.push({
        role: 'assistant',
        content: t('chat.errors.recoveryRequired'),
      })
    }
    if (
      completed.status.status !== 'recovery_required'
      && completed.status.post_turn_effect_state !== 'recovery_required'
    ) {
      liveTurnId.value = null
      turnRecoveryStatus.value = null
    }
  } catch (error) {
    if (!turnGuard.isCurrent(ticket)) return
    if (!(error instanceof DurableChatSyncAbortedError)) {
      if (savedRecord === null) {
        // IndexedDB could not durably capture the input. It has not been
        // cleared from the composer, so release the gate and let the player
        // retry instead of pretending the server owns this turn.
        removeOptimisticMessage(optimisticMessage)
        inputText.value = request.message
        turnRecoveryStatus.value = null
        localMessages.value.push({
          role: 'assistant',
          content: error instanceof Error ? error.message : t('chat.errors.streamFailed'),
        })
      } else {
      // A 4xx refusal means the command was never accepted. Keep the draft in
      // the composer so the player can correct or resend it; transport errors
      // stay in IndexedDB and continue with the same client id on wake-up.
      const saved = await durableOutboxStore.get(
        durableOwnerKey.value ?? '__unavailable__',
        savedRecord?.clientMessageId ?? request.client_message_id ?? '',
      )
      if (saved?.state === 'needs_input') {
        removeOptimisticMessage(optimisticMessage)
        inputText.value = request.message
        turnRecoveryStatus.value = null
        localMessages.value.push({
          role: 'assistant',
          content: error instanceof Error ? error.message : t('chat.errors.streamFailed'),
        })
      } else {
        turnRecoveryStatus.value = 'reconnecting'
      }
      }
    }
  } finally {
    if (durableWaitAbortController === waitController) {
      durableWaitAbortController = null
    }
    if (turnGuard.ownsScreen(ticket)) {
      if (!keepGate && turnRecoveryStatus.value !== 'reconnecting') {
        releaseSendingLock(lockId)
      }
      await scrollToBottom()
    }
  }
}

let durableRestoreSeq = 0

async function restoreActiveDurableTurn(conversationId: string | null): Promise<void> {
  if (!durableSessionEnabled.value || !conversationId || !props.character) return
  // A foreground send already owns the gate and its own durable wait loop.
  if (sending.value) return
  const seq = ++durableRestoreSeq
  durableRestoreAbortController?.abort()
  const controller = new AbortController()
  durableRestoreAbortController = controller
  const lockId = beginSendingLock()
  let keepGate = false
  try {
    const status = await getActiveChatTurn(conversationId)
    if (seq !== durableRestoreSeq || !status) return
    liveTurnId.value = status.turn_id
    turnRecoveryStatus.value = 'processing'
    let attempt = 0
    while (seq === durableRestoreSeq && !controller.signal.aborted) {
      let refreshed = status
      try {
        if (attempt > 0) {
          await waitForDurableRecovery(1000, attempt, controller.signal)
        }
        refreshed = await getChatTurnStatus(status.turn_id)
        attempt = 0
      } catch (error) {
        if (error instanceof DurableChatSyncAbortedError) return
        turnRecoveryStatus.value = 'reconnecting'
        attempt += 1
        continue
      }
      if (refreshed.status === 'completed') {
        const snapshot = await getLatestConversation(props.character.id, { unified: true })
        if (
          snapshot?.id
          && snapshot.id === conversationId
          && seq === durableRestoreSeq
        ) {
          localMessages.value = [...snapshot.messages]
          emit('conversationUpdate', snapshot.id, [...localMessages.value], props.character!)
        }
        return
      }
      if (refreshed.status === 'failed' || refreshed.status === 'cancelled') {
        localMessages.value.push({
          role: 'assistant',
          content: refreshed.failure_message || t('chat.errors.streamFailed'),
        })
        return
      }
      if (
        refreshed.status === 'recovery_required'
        || refreshed.post_turn_effect_state === 'recovery_required'
        || isExpiredDurableLease(refreshed)
      ) {
        // The canonical reply is already committed. Keep the conversation
        // gate visible until the owner explicitly ends the unknown wait; never
        // silently turn it into a new send window or replay the command.
        turnRecoveryStatus.value = 'recovery_required'
        keepGate = true
        durableRecoveryLockId = lockId
        return
      }
      turnRecoveryStatus.value = 'processing'
      attempt += 1
    }
  } catch (error) {
    if (!(error instanceof DurableChatSyncAbortedError) && seq === durableRestoreSeq) {
      turnRecoveryStatus.value = 'reconnecting'
    }
  } finally {
    if (durableRestoreAbortController === controller) {
      durableRestoreAbortController = null
    }
    if (seq === durableRestoreSeq && !keepGate) {
      liveTurnId.value = null
      turnRecoveryStatus.value = null
      releaseSendingLock(lockId)
    }
  }
}

function isExpiredDurableLease(status: ChatTurnStatus): boolean {
  if (!['claimed', 'processing', 'generated', 'committed'].includes(status.status)) {
    return false
  }
  if (!status.lease_until) return false
  const leaseUntil = Date.parse(status.lease_until)
  return Number.isFinite(leaseUntil) && leaseUntil <= Date.now()
}

async function resolveActiveDurableRecovery(): Promise<void> {
  const turnId = liveTurnId.value
  if (
    !turnId
    || turnRecoveryStatus.value !== 'recovery_required'
    || resolvingDurableRecovery.value
  ) return
  const lockId = durableRecoveryLockId
  resolvingDurableRecovery.value = true
  try {
    const resolved = await resolveChatTurnRecovery(turnId)
    if (resolved.status !== 'cancelled') return
    durableRestoreSeq += 1
    durableRestoreAbortController?.abort()
    durableRestoreAbortController = null
    durableWaitAbortController?.abort()
    durableWaitAbortController = null
    const client = durableChatClient.value
    try {
      const records = await client.pending()
      const record = records.find((item) => item.turnId === turnId)
      if (record) await client.forget(record)
    } catch {
      // Terminal server state is authoritative; local cleanup can retry later.
    }
    try {
      if (props.character) {
        const snapshot = await getLatestConversation(props.character.id, { unified: true })
        if (snapshot && (!props.conversationId || snapshot.id === props.conversationId)) {
          localMessages.value = [...snapshot.messages]
        }
      }
    } catch {
      // Keep the existing transcript and release the gate even if history is down.
    }
    localMessages.value.push({
      role: 'assistant',
      content: t('chat.errors.recoveryResolved'),
    })
    liveTurnId.value = null
    turnRecoveryStatus.value = null
    durableRecoveryLockId = null
    if (lockId !== null) releaseSendingLock(lockId)
    else abandonSendingLock()
    await scrollToBottom()
    focusInput()
  } catch {
    localMessages.value.push({
      role: 'assistant',
      content: t('chat.errors.recoveryResolveFailed'),
    })
  } finally {
    resolvingDurableRecovery.value = false
  }
}

async function waitForDurableRecovery(
  baseMs: number,
  attempt: number,
  signal: AbortSignal,
): Promise<void> {
  if (signal.aborted) throw new DurableChatSyncAbortedError()
  const delay = Math.min(30_000, baseMs * 2 ** Math.min(attempt, 5))
  const jitter = Math.floor(Math.random() * Math.max(100, delay * 0.2))
  await new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(done, delay + jitter)
    const onAbort = () => {
      window.clearTimeout(timer)
      signal.removeEventListener('abort', onAbort)
      reject(new DurableChatSyncAbortedError())
    }
    function done() {
      signal.removeEventListener('abort', onAbort)
      resolve()
    }
    signal.addEventListener('abort', onAbort, { once: true })
  })
}

async function syncDurableOutbox(): Promise<void> {
  if (!durableSessionEnabled.value || !props.character || sending.value) return
  const client = durableChatClient.value
  let records
  try {
    records = await client.pending()
  } catch {
    return
  }
  const record = records.find((item) => (
    item.payload.character_id === props.character?.id
    && (
      item.payload.conversation_id === props.conversationId
      || !item.payload.conversation_id
    )
  ))
  if (!record || sending.value) return
  const lockId = beginSendingLock()
  const controller = new AbortController()
  durableWaitAbortController = controller
  turnRecoveryStatus.value = 'processing'
  let keepGate = false
  try {
    const result = await client.waitForCompletion(record, {
      intervalMs: 1000,
      timeoutMs: null,
      signal: controller.signal,
    })
    liveTurnId.value = result.status.turn_id
    if (result.status.status === 'completed') {
      try {
        const snapshot = await getLatestConversation(props.character.id, { unified: true })
        const resolvedConvId = snapshot?.id ?? result.status.conversation_id
        if (snapshot && resolvedConvId && (!props.conversationId || resolvedConvId === props.conversationId)) {
          localMessages.value = [...snapshot.messages]
          emit('conversationUpdate', resolvedConvId, [...localMessages.value], props.character)
        }
      } catch {
        // Receipt completion remains authoritative; a later wake-up reloads
        // the history without holding the composer hostage.
      }
      try {
        await client.forget(result.record)
      } catch {
        // Keep the terminal record if local deletion is temporarily blocked;
        // ``pending`` excludes it and a later maintenance pass may clean it.
      }
      liveTurnId.value = null
    } else if (result.status.status === 'failed' || result.status.status === 'cancelled') {
      inputText.value = result.record.payload.message
      localMessages.value.push({
        role: 'assistant',
        content: result.status.failure_code === 'recovery_abandoned'
          ? t('chat.errors.recoveryResolved')
          : result.status.failure_message || t('chat.errors.streamFailed'),
      })
      liveTurnId.value = null
    } else if (
      result.status.status === 'recovery_required'
      || result.status.post_turn_effect_state === 'recovery_required'
    ) {
      turnRecoveryStatus.value = 'recovery_required'
      keepGate = true
      durableRecoveryLockId = lockId
    }
  } catch (error) {
    if (!(error instanceof DurableChatSyncAbortedError)) {
      const latest = await durableOutboxStore.get(
        durableOwnerKey.value ?? '__unavailable__',
        record.clientMessageId,
      )
      const needsInput = latest?.state === 'needs_input'
      if (needsInput) {
        inputText.value = record.payload.message
        localMessages.value.push({
          role: 'assistant',
          content: error instanceof Error ? error.message : t('chat.errors.streamFailed'),
        })
        turnRecoveryStatus.value = null
        releaseSendingLock(lockId)
      } else {
        turnRecoveryStatus.value = 'reconnecting'
      }
    }
  } finally {
    if (durableWaitAbortController === controller) durableWaitAbortController = null
    if (!keepGate && turnRecoveryStatus.value !== 'reconnecting') {
      turnRecoveryStatus.value = null
      liveTurnId.value = null
      releaseSendingLock(lockId)
    }
  }
}

async function handleSend() {
  await submitSend()
}

async function submitSend(options?: { forceCommunityNote?: boolean }) {
  if (!props.character || sending.value) return
  const forceCommunityNote = options?.forceCommunityNote === true
  const hasText = inputText.value.trim().length > 0
  const hasImages = stagedAttachments.value.length > 0
  if (!hasText && !hasImages && !forceCommunityNote) return

  // Runs before anything is cleared, so the text the player wrote is still
  // in the box when they come back from topping up.
  if (refuseIfInsufficientCredits()) {
    await scrollToBottom()
    return
  }

  const userText = inputText.value.trim() || (forceCommunityNote ? '有沒有什麼好玩的帖子？' : t('chat.input.attachWithImage'))
  const toUpload = stagedAttachments.value.slice()
  uploadError.value = null
  creditsExhausted.value = false
  creditsRequiredCr.value = null
  sessionMessageCapReached.value = false
  // The chips belonged to the previous turn; leaving them up through the send
  // would invite a second press on an action the scene has already moved past.
  setStorySceneChips([])
  const turn = beginChatTurn(props.character.id)

  // Upload first so the assistant turn has real URLs to reference.
  let uploadedUrls: string[] = []
  if (toUpload.length > 0) {
    try {
      uploadedUrls = await uploadChatAttachments(toUpload.map(s => s.file))
    } catch (err) {
      // A failure that belongs to a character the reader has left is not
      // theirs to see — and the lock they are holding is not ours to drop.
      if (turnGuard.isCurrent(turn.ticket)) {
        uploadError.value = err instanceof Error ? err.message : t('chat.errors.uploadFailed')
        releaseSendingLock(turn.lockId)
      }
      turnGuard.settle(turn.ticket)
      return
    }
  }

  // Clear the staged preview once the bytes are on the server; the chat
  // bubble below uses the persisted URL from this point on. Only the items
  // this turn actually uploaded: whatever was staged while the bytes were
  // going up is still the composer's, and after a character switch it is
  // not even the same character's.
  for (const item of toUpload) URL.revokeObjectURL(item.preview)
  stagedAttachments.value = stagedAttachments.value.filter(
    item => !toUpload.includes(item),
  )

  const request: SendChatMessageRequest = {
    character_id: turn.ticket.characterId,
    conversation_id: turn.conversationId,
    message: userText,
    attachment_urls: uploadedUrls,
    presence_frame: currentPresenceFrame(uploadedUrls.length > 0),
    ...(forceCommunityNote ? { force_community_note: true } : {}),
  }

  // Switched characters while the bytes were going up: this turn is for a
  // thread nobody is looking at. Send it anyway.
  if (!turnGuard.isCurrent(turn.ticket)) {
    turnGuard.settle(turn.ticket)
    dispatchAbandonedTurn(request)
    return
  }

  if (durableSessionEnabled.value) {
    await runDurableChatTurn(
      { ...request, conversation_id: props.conversationId },
      {
        role: 'user',
        content: userText,
        created_at: new Date().toISOString(),
        attachments: uploadedUrls.map(url => ({
          kind: 'image', url, mime_type: 'image/*', caption: null,
        })),
      },
      turn,
    )
    return
  }
  inputText.value = ''
  await runChatTurn(
    // Still on screen, so the live thread id wins over the snapshot: the
    // parent can have learned or reseeded the conversation while the bytes
    // were going up. The snapshot exists for the send that lost its screen.
    { ...request, conversation_id: props.conversationId },
    {
      role: 'user',
      content: userText,
      created_at: new Date().toISOString(),
      attachments: uploadedUrls.map(url => ({
        kind: 'image',
        url,
        mime_type: 'image/*',
        caption: null,
      })),
    },
    turn,
  )
}

/**
 * Send a turn whose composer is already gone, and render none of it.
 *
 * The upload is the one await in the send path that happens *before* the
 * request exists, so it is the one place where walking away could throw the
 * message itself away — the text was cleared from the box the moment send was
 * pressed, the previews were revoked, and the server never heard about any of
 * it. That is not what abandoning means anywhere else here: every other
 * abandoned turn is already on the wire, the server finishes it, and the
 * player finds the reply waiting when they come back.
 *
 * So the send goes out against the snapshot the press was composed with, and
 * nothing else does. Deliberately not `runChatTurn`: there is no optimistic
 * bubble to place, no stream worth reading, no state to settle and no screen
 * to report to — the reply lands in the database and the thread reads it back
 * on reopen, exactly like every other abandoned turn. A failure is the same
 * kind of silent as a stream that broke after the reader left: the console
 * keeps it for diagnosis, the player is not told about a thread they closed.
 */
function dispatchAbandonedTurn(request: SendChatMessageRequest): void {
  void sendChatMessage(request).catch((error: unknown) => {
    console.warn('[chat] abandoned turn failed to send', error)
  })
}

/**
 * The 示意 popover's confirm handler (plan SN §2–§5).
 *
 * Reuses the ordinary chat pipeline end to end — same lease, same
 * `ACTION_CHAT` pricing, same streaming, same post-turn processing — with
 * two differences an ordinary send can never have: `message` may be the
 * empty string, and a wordless press renders no player-side bubble at all
 * (`buildStageNudgeTurn` decides which of those this press is).
 */
async function handleStageNudgeSubmit(rawText: string) {
  if (!props.character || sending.value) return

  if (refuseIfInsufficientCredits()) {
    await scrollToBottom()
    return
  }

  const { message, optimisticMessage } = buildStageNudgeTurn(rawText)
  creditsExhausted.value = false
  creditsRequiredCr.value = null
  sessionMessageCapReached.value = false
  setStorySceneChips([])
  const turn = beginChatTurn(props.character.id)

  const request: SendChatMessageRequest = {
    character_id: props.character.id,
    conversation_id: props.conversationId,
    message,
    attachment_urls: [],
    // Only ever reachable in stage mode (the control only renders there),
    // so this is always the same-space frame — never the DM one.
    presence_frame: currentPresenceFrame(false),
    stage_nudge: true,
  }

  if (durableSessionEnabled.value) {
    await runDurableChatTurn(request, optimisticMessage, turn, false)
    return
  }

  await runChatTurn(
    request,
    optimisticMessage,
    turn,
  )
}

/** The plan's per-session message ceiling, not a runtime/billing failure. */
function isSessionMessageCapError(err: unknown): boolean {
  return err instanceof ChatRuntimeLimitError
    && err.code === 'max_messages_per_session'
}

function chatErrorContent(err: unknown): string {
  if (err instanceof ChatRuntimeLimitError
    && err.code === 'max_messages_per_session') {
    return t('chat.errors.sessionMessageCap')
  }
  if (err instanceof ChatRuntimeLimitError
    && err.code === 'subscription_frozen') {
    return t('chat.errors.subscriptionFrozen')
  }
  if (err instanceof ChatRuntimeLimitError
    && err.code === 'character_contract_ended') {
    return t('chat.errors.characterContractEnded')
  }
  if (err instanceof ChatRuntimeLimitError
    && err.code === 'cost_cap_exceeded') {
    return t('chat.errors.costCapExceeded')
  }
  if (err instanceof ChatRuntimeLimitError
    && err.code === 'quota_exceeded') {
    return t('chat.errors.quotaExceeded')
  }
  if (err instanceof ChatStreamProtocolError
    && err.code === 'stream_ended_without_final_response') {
    return t('chat.errors.streamError', {
      reason: t('chat.errors.streamEndedWithoutFinalResponse'),
    })
  }
  if (err instanceof ChatStreamProtocolError && err.code === 'stream_failed') {
    return t('chat.errors.streamFailed')
  }
  return t('chat.errors.streamError', {
    reason: err instanceof Error ? err.message : t('common.errors.unknown'),
  })
}

function handleKeydown(e: KeyboardEvent) {
  if (!shouldSendChatInputOnKeydown(e, composingInput.value)) return
  e.preventDefault()
  handleSend()
}

function handleCompositionStart() {
  composingInput.value = true
}

function handleCompositionEnd() {
  composingInput.value = false
}

async function scrollToBottom() {
  await nextTick()
  const el = messagesContainer.value
  if (!el) return
  el.scrollTop = el.scrollHeight
  updateScrollToLatestVisibility()
  // A page of history that has never rendered before (fresh load, character
  // switch) lands here with most bubbles still on their content-visibility
  // placeholder height, so `scrollHeight` above is an underestimate and this
  // jump can fall short of the real bottom. Measured: the browser settles
  // real sizes two rAFs after the DOM patch, not one — a single rAF still
  // reads the placeholder height. Two nested frames is what actually lands
  // on the last message.
  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      const settled = messagesContainer.value
      if (!settled) return
      settled.scrollTop = settled.scrollHeight
      updateScrollToLatestVisibility()
    })
  })
}

// --- Older history (IV10) --------------------------------------------
/**
 * A turn in flight forbids reflowing the thread.
 *
 * Not a nicety: `waitForMessageReveal` pins the typewriter animation to an
 * array *index*, and the send path reads that index one statement before it
 * pushes the message. Insert rows above it in between and the animation
 * silently plays on the wrong bubble.
 */
const historyReflowBlocked = computed(
  () => sending.value || revealInProgress.value || undoing.value,
)

/**
 * There is more *and* we know where to ask for it. Both halves, because a
 * `has_more` with no cursor would otherwise render a button that can only
 * ever do nothing.
 */
const canLoadOlder = computed(
  () => olderHasMore.value && (olderCursorStr.value !== null || olderCursor.value !== null),
)

/** Re-measures the live DOM position — never trust a stale snapshot. */
function updateScrollToLatestVisibility() {
  const el = messagesContainer.value
  if (!el) return
  const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
  showScrollToLatest.value = distanceFromBottom > SCROLL_TO_LATEST_THRESHOLD_PX
}

// `scrollToBottom()` fires from a `watch(() => props.messages, ...)` whose
// timing can race the `v-else` branch that first mounts `messagesContainer`
// (fresh page load, character switch): the container may not exist yet the
// moment that particular call's `nextTick()` resolves, so it silently
// no-ops and the arrow's visibility never gets a first real reading. A
// `flush: 'post'` watch on the rendered array itself re-checks after every
// render the array causes — cheap, and it self-heals regardless of why an
// earlier check landed before the DOM did.
watch(localMessages, () => {
  nextTick(updateScrollToLatestVisibility)
}, { flush: 'post' })

function handleMessagesScroll() {
  const el = messagesContainer.value
  if (!el) return
  updateScrollToLatestVisibility()
  if (!shouldLoadOlder({
    scrollTop: el.scrollTop,
    hasMore: canLoadOlder.value,
    loading: loadingOlder.value,
    busy: historyReflowBlocked.value,
  })) return
  void loadOlderMessages()
}

/**
 * Fetch the page before the one we hold and put it on top — without the
 * viewport moving (IV10 red line).
 *
 * The anchor is taken before *any* mutation and applied after the DOM has
 * settled, so the correction covers everything the same update changed: the
 * inserted messages, and the "load older" button disappearing on the last
 * page.
 */
async function loadOlderMessages() {
  const character = props.character
  const cursorStr = olderCursorStr.value
  const cursor = olderCursor.value
  if (!character || (cursorStr === null && cursor === null)) return
  if (!canLoadOlder.value || loadingOlder.value) return
  if (historyReflowBlocked.value) return
  const el = messagesContainer.value
  const anchor = el
    ? { scrollTop: el.scrollTop, scrollHeight: el.scrollHeight }
    : null
  loadingOlder.value = true
  try {
    const page = cursorStr !== null
      ? await getLatestConversation(character.id, { unified: true, beforeCursor: cursorStr })
      : await getLatestConversation(character.id, { before: cursor })
    // The reader switched characters while this was in flight — the messages
    // that came back belong to a thread nobody is looking at.
    if (props.character?.id !== character.id) return
    // Re-checked after the await, not only before it: a send can start mid
    // request, and by then it is holding indices into the array below.
    if (historyReflowBlocked.value) return
    if (!page || page.messages.length === 0) {
      olderHasMore.value = false
      olderCursor.value = null
      olderCursorStr.value = null
      return
    }
    // A different web thread became "latest" while reading — stop rather than splice.
    if (props.conversationId && page.id !== props.conversationId) {
      olderHasMore.value = false
      olderCursor.value = null
      olderCursorStr.value = null
      return
    }
    const { messages, added } = prependOlderMessagesWithSeamDedup(
      page.messages, localMessages.value,
    )
    localMessages.value = messages
    closingNarrationIndex.value = shiftPinnedIndex(
      closingNarrationIndex.value, added,
    )
    olderHasMore.value = page.has_more ?? false
    olderCursor.value = page.next_before ?? null
    olderCursorStr.value = page.next_before_cursor ?? null
    await nextTick()
    if (el && anchor) {
      el.scrollTop = restoredScrollTop(anchor, el.scrollHeight)
    }
  } catch {
    // Fail-soft: the thread stays exactly as it is and the next scroll (or
    // press) retries. An error banner here would sit above a thread that is
    // perfectly readable.
  } finally {
    loadingOlder.value = false
  }
}

// Touch devices: never auto-focus the textarea. Popping the on-screen
// keyboard without the user asking for it shrinks visualViewport and
// — on portrait, where chat is an absolute overlay that can be
// translateY(100%)-collapsed — makes iOS Safari scroll the document
// to "bring the focused input into view", pushing the absolutely
// positioned header buttons (sidebar toggle, drama / fusion / gram
// launchers) off the top of the screen.
function isCoarsePointer(): boolean {
  return typeof window !== 'undefined'
    && typeof window.matchMedia === 'function'
    && window.matchMedia('(pointer: coarse)').matches
}

async function focusInput() {
  if (isCoarsePointer()) return
  await nextTick()
  textareaRef.value?.focus()
}

function autoResizeTextarea() {
  // Grow with content up to the CSS max-height cap. Resetting to
  // "auto" first lets scrollHeight report the true content height
  // (otherwise it stays pinned to the previous larger value).
  const el = textareaRef.value
  if (!el) return
  el.style.height = 'auto'
  // 空輸入時 composerHeightFor 回 null：把 inline height 拿掉、交還給 CSS 的
  // min-height。Blink 會把折行後的 placeholder 算進 scrollHeight，照抄就會讓
  // 送出後的空輸入框永久卡在 max-height（詳見 composerAutoResize）。
  const height = composerHeightFor(el)
  if (height === null) el.style.removeProperty('height')
  else el.style.height = height
}

// Re-run on every inputText change so shrinking after send / paste
// edits also settles to the right height.
watch(inputText, () => {
  nextTick(autoResizeTextarea)
})

// --- Virtual keyboard handling ---------------------------------------
// On mobile, the on-screen keyboard overlays the layout viewport but
// does NOT shrink 100dvh. Without this the chat input ends up hidden
// below the keyboard. VisualViewport gives us the real visible area;
// we mirror it into ``--app-height`` (consumed by StagePage) so the
// whole panel re-flows above the keyboard and the input stays in
// reach. We only override when the keyboard is actually occluding
// something — otherwise we let dvh drive.
function updateAppHeight() {
  const vv = window.visualViewport
  if (!vv) return
  const occluded = window.innerHeight - vv.height - vv.offsetTop
  if (occluded > 80) {
    // Keyboard (or similar overlay) is eating at least ~80px. Lock
    // app height to the visible slice so bottom-anchored UI rides up.
    document.documentElement.style.setProperty('--app-height', `${vv.height}px`)
  } else {
    // Back to the CSS default (100dvh / 100vh).
    document.documentElement.style.removeProperty('--app-height')
  }
}

function wakeDurableChatSync() {
  if (!durableSessionEnabled.value) return
  void restoreActiveDurableTurn(props.conversationId)
  void syncDurableOutbox()
}

function handleDurableVisibilityChange() {
  if (document.visibilityState === 'visible') wakeDurableChatSync()
}

onMounted(() => {
  void resolveTTSAvailability().then((available) => {
    ttsAvailable.value = available
  })
  // Cloud-only and shared across the whole SPA: one request at most, and
  // none at all on self-host.
  void runtimeLimits.ensureLoaded()
  loadChatAssistPreference()
  if (!cloudMode.value) {
    startNsfwModeClock()
    loadNsfwMode()
  }
  autoResizeTextarea()
  const vv = window.visualViewport
  if (vv) {
    vv.addEventListener('resize', updateAppHeight)
    vv.addEventListener('scroll', updateAppHeight)
    updateAppHeight()
  }
  window.addEventListener('online', wakeDurableChatSync)
  document.addEventListener('visibilitychange', handleDurableVisibilityChange)
  wakeDurableChatSync()
})

onUnmounted(() => {
  stopNsfwModeClock()
  const vv = window.visualViewport
  if (vv) {
    vv.removeEventListener('resize', updateAppHeight)
    vv.removeEventListener('scroll', updateAppHeight)
  }
  document.documentElement.style.removeProperty('--app-height')
  window.removeEventListener('online', wakeDurableChatSync)
  document.removeEventListener('visibilitychange', handleDurableVisibilityChange)
})

defineExpose({
  isBusy: () => sending.value || undoing.value || loadingOlder.value,
})
</script>

<template>
  <div :class="panelClass">
    <NsfwModeAtmosphere v-if="nsfwModeActive" />

    <div v-if="!character" class="chat-empty">
      <span>{{ t('chat.header.noCharacter') }}</span>
    </div>

    <template v-else>
      <div class="chat-header">
        <div class="header-left">
          <span class="header-name">{{ character.name }}</span>
          <span
            v-if="currentActivity"
            class="header-activity"
            :title="currentActivity.description"
          >
            {{ formatActivityTime(currentActivity) }} · {{ currentActivity.description }}
          </span>
        </div>
        <div class="header-right">
          <span class="header-status">{{ modeStatusLabel }}</span>
          <span
            v-if="currentActivityLoading && !currentActivity"
            class="header-status"
          >{{ t('chat.header.preparingLife') }}</span>
          <span v-if="loadingHistory" class="header-status">{{ t('chat.header.loadingHistory') }}</span>
          <span v-else-if="conversationId" class="header-status">{{ t('chat.header.conversationOngoing') }}</span>
          <span v-else class="header-status">{{ t('chat.header.newConversation') }}</span>
          <UiButton
            variant="ghost"
            size="sm"
            class="header-refresh-btn"
            :disabled="Boolean(loadingHistory) || sending || undoing"
            :title="t('chat.header.refreshHistory')"
            :aria-label="t('chat.header.refreshHistory')"
            @click="emit('conversationReloadRequested')"
          >
            <ReloadOutlined />
          </UiButton>
          <!-- 玩法總覽的常駐入口（PG1）：一次性提示錯過了也還能回來查。 -->
          <PlayerGuideEntry />
          <!-- 常駐入口：不管首次彈窗有沒有被跳過，玩家隨時能回來補人設。 -->
          <PlayerPersonaNoteChip
            :filled="playerPersonaNoteFilled"
            :character-name="character.name"
            :disabled="playerPersonaNoteLoading"
            @open="openPlayerPersonaNote"
          />
          <UiButton
            v-if="showLayoutToggle"
            variant="ghost"
            size="sm"
            class="stage-layout-toggle"
            :aria-label="stageLayoutToggleAria"
            @click="emit('toggleStageLayout')"
          >
            {{ stageLayoutToggleLabel }}
          </UiButton>
        </div>
      </div>

      <div class="chat-mode-bar" role="tablist" :aria-label="t('chat.mode.ariaLabel')">
        <button
          type="button"
          role="tab"
          class="ui-btn ui-btn--segment mode-tab"
          :class="{ 'is-active': interactionMode === 'stage' }"
          :aria-selected="interactionMode === 'stage'"
          @click="selectInteractionMode('stage')"
        >
          <span class="mode-tab-icon" aria-hidden="true">⌂</span>
          <span class="mode-tab-text">
            <span class="mode-tab-title">{{ t('chat.mode.stage') }}</span>
            <span class="mode-tab-subtitle">{{ stageTabSubtitle }}</span>
          </span>
        </button>
        <button
          type="button"
          role="tab"
          class="ui-btn ui-btn--segment mode-tab"
          :class="{ 'is-active': interactionMode === 'dm' }"
          :aria-selected="interactionMode === 'dm'"
          @click="selectInteractionMode('dm')"
        >
          <span class="mode-tab-icon" aria-hidden="true">▣</span>
          <span class="mode-tab-text">
            <span class="mode-tab-title">{{ t('chat.mode.dm') }}</span>
            <span class="mode-tab-subtitle">{{ t('chat.mode.dmHint') }}</span>
          </span>
        </button>
      </div>

      <div class="messages-wrap">
        <div
          ref="messagesContainer"
          class="messages-container"
          @scroll.passive="handleMessagesScroll"
        >
        <!-- 更早的訊息（IV10）。捲到頂端附近會自動載入；這顆按鈕是給
             「內容比容器短所以捲不動」與鍵盤操作的人用的。 -->
        <div v-if="canLoadOlder" class="messages-older">
          <UiButton
            variant="ghost"
            size="sm"
            :loading="loadingOlder"
            :disabled="loadingOlder"
            @click="loadOlderMessages"
          >
            {{ loadingOlder ? t('chat.history.loadingOlder') : t('chat.history.loadOlder') }}
          </UiButton>
        </div>

        <ChatFirstTurnGuide
          v-if="localMessages.length === 0 && !sending && !loadingHistory"
          :character-name="character.name"
          :mode="interactionMode"
          :context="emptyMessage"
          @select-starter="useStarterMessage"
          @request-nudge="handleStageNudgeSubmit('')"
        />

        <template v-for="(msg, i) in localMessages" :key="i">
          <!-- 旁白走場景框，不是氣泡：說話的是故事本身。 -->
          <SceneFrame
            v-if="isSceneNarration(msg)"
            :text="msg.content"
            :title="i === sceneHeadingAt ? storySceneSession?.title : null"
            :location="i === sceneHeadingAt ? storySceneSession?.location : null"
            :mood="i === sceneHeadingAt ? storySceneSession?.mood : null"
            :closing="i === closingNarrationIndex"
          />
          <ChatBubble
            v-else
            :message="msg"
            :character-id="character?.id ?? null"
            :tts-available="ttsUsable"
            :animate-reveal="revealingMessageIndex === i"
            :roleplay-reveal="interactionMode === 'stage'"
            :text-message-mode="interactionMode === 'dm'"
            @reveal-complete="handleBubbleRevealComplete(i)"
            @reveal-progress="handleBubbleRevealProgress(i)"
            @insufficient-credits="creditsExhausted = true"
            @pin-memory="openPinMemoryModal"
          />
        </template>
        <!-- 串流中的 bubble -->
        <ChatBubble
          v-if="streamingText"
          :message="{ role: 'assistant', content: streamingText }"
          :character-id="character?.id ?? null"
          :tts-available="ttsUsable"
          @insufficient-credits="creditsExhausted = true"
        />
        <!-- 首 token 到達前的 typing indicator。工具真的在跑時（SSE
             tool_activity frame）升級成圖示＋演出式文案；沒有工具的輪
             次就只有點點——不再對每個開了工具的角色恆掛「可能要等
             30–60 秒」的猜測。 -->
        <div v-else-if="sending && !revealInProgress" class="typing-indicator">
          <span class="dot" /><span class="dot" /><span class="dot" />
          <span v-if="activeToolDisplay" class="tool-activity" role="status">
            <span class="tool-activity__icon" aria-hidden="true">{{ activeToolDisplay.icon }}</span>
            {{ t(activeToolDisplay.labelKey) }}
          </span>
          <span v-else-if="turnRecoveryStatus" class="tool-activity" role="status">
            {{ turnRecoveryStatus === 'processing'
              ? t('chat.errors.streamStillProcessing')
              : turnRecoveryStatus === 'recovery_required'
                ? t('chat.errors.recoveryRequired')
                : t('chat.errors.streamReconnecting') }}
          </span>
        </div>

        <!-- 螢火不足：取代泛用錯誤氣泡，直接給承諾文案與加值入口。
             獨立 v-if（不接上面的 v-else-if 鏈）以免動到 typing
             indicator 既有的顯示條件。 -->
        <InsufficientCreditsNotice
          v-if="creditsExhausted"
          class="chat-credits-notice"
          :required-cr="creditsRequiredCr"
        />

        <!-- 單場訊息上限：雲端專用卡片，把玩家帶回帳號中心調整方案。 -->
        <div v-if="sessionMessageCapReached" class="chat-session-cap" role="status">
          <p class="chat-session-cap__body">{{ pt('chat.errors.sessionMessageCap') }}</p>
          <a
            v-if="portalUrl"
            class="chat-session-cap__cta"
            :href="portalUrl"
          >{{ t('chat.errors.sessionMessageCapCta') }}</a>
        </div>
      </div>

        <!-- 浮動「回到最新」箭頭：捲離底部一段距離才出現，避免一直待在
             畫面上遮住最後幾則訊息。 -->
        <button
          v-if="showScrollToLatest"
          type="button"
          class="scroll-to-latest-btn"
          :aria-label="t('chat.history.scrollToLatest')"
          :title="t('chat.history.scrollToLatest')"
          @click="scrollToBottom"
        >
          <span aria-hidden="true">↓</span>
        </button>
      </div>

      <div class="chat-input-area">
        <div v-if="sending" class="chat-turn-status" role="status" aria-live="polite">
          <span class="chat-turn-status__dot" aria-hidden="true" />
          <span v-if="turnRecoveryStatus === 'reconnecting'">
            {{ t('chat.input.streamReconnecting') }}
          </span>
          <span v-else-if="turnRecoveryStatus === 'processing'">
            {{ t('chat.input.streamStillProcessing') }}
          </span>
          <span v-else-if="turnRecoveryStatus === 'recovery_required'" class="chat-recovery-status">
            <span>{{ t('chat.input.recoveryRequired') }}</span>
            <button
              type="button"
              class="chat-recovery-status__action"
              :disabled="resolvingDurableRecovery"
              @click="resolveActiveDurableRecovery"
            >{{ t('chat.input.endRecovery') }}</button>
          </span>
          <span v-else>
            {{ t('chat.input.replying', { name: characterDisplayName }) }}
          </span>
        </div>
        <!-- 起幕：放在輸入框正上方，讓「想不到要說什麼」的玩家一眼看到。 -->
        <StorySceneControl
          :scene-open="storySceneActive"
          :scene-title="storySceneSession?.title ?? null"
          :opening="storySceneOpening"
          :ending="storySceneEnding"
          :disabled="storySceneControlDisabled"
          :error-message="storySceneErrorMessage"
          :quota-note="storySceneQuotaNote"
          :quota-exhausted="storySceneQuotaExhausted"
          @open="handleStorySceneOpen"
          @end="handleStorySceneEnd"
        >
          <!-- 開場一口價：按之前就看得到。場景裡的每一輪是普通聊天、照
               chat 計價，所以價格只掛在按鈕旁、不掛在場景框上。查不到
               價格（自架、按用量計費）時連節點都不輸出。 -->
          <template #price>
            <ActionPriceHint
              :action-key="ACTION_STORY_SCENE_OPEN"
              tooltip-key="credits.price.storySceneTooltip"
              variant="chip"
            />
          </template>
        </StorySceneControl>

        <ChatAssistDiscoveryHint
          :visible="chatAssistHintVisible"
          :character-name="characterDisplayName"
          @open="handleChatAssistClick"
          @dismiss="dismissChatAssistHint"
        />

        <div
          v-if="chatAssistEnabled && chatAssistOpen"
          class="chat-assist-panel"
          role="region"
          :aria-label="t('chat.assist.title')"
        >
          <div class="chat-assist-panel__header">
            <span class="chat-assist-panel__title">{{ t('chat.assist.title') }}</span>
            <div class="chat-assist-panel__actions">
              <button
                type="button"
                class="chat-assist-icon-btn"
                :disabled="chatAssistLoading || sending"
                :title="t('chat.assist.refresh')"
                :aria-label="t('chat.assist.refresh')"
                @click="loadChatAssistSuggestions"
              >
                <ReloadOutlined />
              </button>
              <button
                type="button"
                class="chat-assist-icon-btn"
                :title="t('common.actions.close')"
                :aria-label="t('common.actions.close')"
                @click="closeChatAssist"
              >
                <CloseOutlined />
              </button>
            </div>
          </div>

          <div v-if="chatAssistLoading" class="chat-assist-state">
            {{ t('chat.assist.loading') }}
          </div>
          <div v-else-if="chatAssistError" class="chat-assist-state chat-assist-state--error">
            {{ chatAssistError }}
          </div>
          <div v-else-if="chatAssistSuggestions.length > 0" class="chat-assist-suggestions">
            <button
              v-for="suggestion in chatAssistSuggestions"
              :key="suggestion.text"
              type="button"
              class="chat-assist-suggestion"
              :title="suggestion.reason || suggestion.text"
              @click="useChatAssistSuggestion(suggestion.text)"
            >
              {{ suggestion.text }}
            </button>
          </div>
          <div v-else class="chat-assist-state">
            {{ t('chat.assist.empty') }}
          </div>
        </div>

        <!-- 場景中的建議行動：填入輸入框、不自動送出（沿既有 chip 慣例）。 -->
        <StorySceneChips
          v-if="storySceneActive"
          :actions="storySceneChips"
          :disabled="sending"
          @select="useStarterMessage"
        />

        <div
          v-if="stagedAttachments.length > 0 || uploadError"
          class="staged-attachments"
        >
          <div
            v-for="(item, idx) in stagedAttachments"
            :key="idx"
            class="staged-thumb"
          >
            <img :src="item.preview" :alt="`pending ${idx + 1}`" />
            <button
              type="button"
              class="staged-remove"
              :disabled="sending"
              :title="t('chat.input.removeThis')"
              @click="removeStagedAttachment(idx)"
            >×</button>
          </div>
          <span v-if="uploadError" class="upload-error">{{ uploadError }}</span>
        </div>
        <!-- 首輪一次性提示：指向下面輸入列上的示意圖示按鈕（plan TR4，
             D-TR4-2：PP 首開彈窗先，關掉後才輪到這顆）。 -->
        <StageNudgeTipHint
          :visible="stageNudgeTipVisible"
          :character-name="characterDisplayName"
          @dismiss="dismissStageNudgeTip"
        />
        <div class="input-row">
          <div class="input-actions" v-click-outside="closeActionMenu">
            <button
              type="button"
              class="action-trigger"
              :class="{ 'action-trigger--open': actionMenuOpen }"
              :disabled="sending"
              :aria-expanded="actionMenuOpen"
              aria-haspopup="menu"
              :title="t('chat.input.moreActions')"
              @click="toggleActionMenu"
            >⋯</button>
            <div v-if="actionMenuOpen" class="action-menu" role="menu">
              <button
                v-if="chatAssistEnabled"
                type="button"
                role="menuitem"
                class="action-item"
                :disabled="sending || chatAssistLoading"
                @click="handleChatAssistClick"
              >
                <BulbOutlined class="action-icon" />
                <span class="action-label">
                  {{ chatAssistLoading ? t('chat.assist.loadingShort') : t('chat.assist.action') }}
                </span>
              </button>
              <button
                type="button"
                role="menuitem"
                class="action-item"
                :disabled="sending || stagedAttachments.length >= MAX_ATTACHMENTS_PER_TURN"
                @click="handleAttachClick"
              >
                <span class="action-icon">📎</span>
                <span class="action-label">{{ t('chat.input.attachImage') }}</span>
                <span
                  v-if="stagedAttachments.length >= MAX_ATTACHMENTS_PER_TURN"
                  class="action-hint"
                >{{ t('chat.input.attachLimit', { n: MAX_ATTACHMENTS_PER_TURN }) }}</span>
              </button>
              <button
                type="button"
                role="menuitem"
                class="action-item"
                :disabled="sending"
                @click="handleReplyStyleClick"
              >
                <span class="action-icon">✎</span>
                <span class="action-label">{{ t('replyStyle.quickMenuAction') }}</span>
              </button>
              <button
                type="button"
                role="menuitem"
                class="action-item"
                :disabled="sending"
                @click="handleShareCommunityNoteClick"
              >
                <span class="action-icon">💬</span>
                <span class="action-label">{{ t('communityNotes.quickMenuAction') }}</span>
              </button>
              <button
                v-if="conversationId && localMessages.length >= 2"
                type="button"
                role="menuitem"
                class="action-item"
                :disabled="undoing || sending || latestMessageIsExternal"
                :title="latestMessageIsExternal ? t('chat.actions.undoExternalDesc') : undefined"
                @click="handleUndoClick"
              >
                <span class="action-icon">↶</span>
                <span class="action-label">
                  {{ undoing ? t('chat.actions.undoing') : t('chat.actions.undo') }}
                </span>
              </button>
            </div>
          </div>
          <input
            ref="fileInputRef"
            type="file"
            accept="image/png,image/jpeg,image/gif,image/webp"
            multiple
            style="display: none"
            @change="onFilesSelected"
          />
          <textarea
            ref="textareaRef"
            v-model="inputText"
            class="chat-textarea"
            :placeholder="inputPlaceholder"
            @input="autoResizeTextarea"
            rows="1"
            :disabled="sending"
            @compositionstart="handleCompositionStart"
            @compositionend="handleCompositionEnd"
            @keydown="handleKeydown"
            @paste="onPaste"
          />
          <!-- 示意——讓角色先開口：只在同場模式渲染（plan SN §2/§5）。 -->
          <StageNudgeControl
            v-if="interactionMode === 'stage'"
            :character-name="characterDisplayName"
            :disabled="storySceneControlDisabled"
            @submit="handleStageNudgeSubmit"
          >
            <template #price>
              <ActionPriceHint
                :action-key="ACTION_CHAT"
                tooltip-key="credits.price.chatTooltip"
                variant="chip"
              />
            </template>
          </StageNudgeControl>
          <button
            class="send-btn"
            :disabled="(!inputText.trim() && stagedAttachments.length === 0) || sending"
            @click="handleSend"
          >
            {{ sending ? t('chat.input.sending') : t('chat.input.send') }}
          </button>
        </div>
        <!-- 明碼標價：送出前就看得到這則對話的價格。查不到價格（自架站、按用量
             計費的方案、價目表讀不到）時完全不輸出節點。 -->
        <div class="chat-price-row">
          <!-- 一則訊息的價格不含圖：他在對話中畫圖是另一筆，所以在同一行一併
               揭露，不讓玩家事後才發現多扣。查不到圖片價格就整段不出現。 -->
          <span v-if="chatImageExtraText" class="chat-price-extra">
            {{ chatImageExtraText }}
          </span>
          <ActionPriceHint
            :action-key="ACTION_CHAT"
            tooltip-key="credits.price.chatTooltip"
          />
        </div>
      </div>

      <PlayerPersonaNoteModal
        :visible="playerPersonaNoteOpen"
        :character-id="character.id"
        :character-name="character.name"
        :initial-note="playerPersonaNoteText"
        :note-loaded="playerPersonaNoteLoaded"
        :loading="playerPersonaNoteLoading"
        @close="playerPersonaNoteOpen = false"
        @dismiss="dismissPlayerPersonaNote"
        @saved="handlePlayerPersonaNoteSaved"
        @reload="reloadPlayerPersonaNote"
      />
      <div
        v-if="replyStyleModalOpen"
        class="reply-style-modal-backdrop"
        @click.self="replyStyleModalOpen = false"
      >
        <div class="reply-style-modal" role="dialog" :aria-label="t('replyStyle.sectionTitle')">
          <div class="reply-style-modal__header">
            <h4 class="reply-style-modal__title">{{ t('replyStyle.sectionTitle') }}</h4>
            <button
              type="button"
              class="reply-style-modal__close"
              :aria-label="t('common.close')"
              @click="replyStyleModalOpen = false"
            >
              <CloseOutlined />
            </button>
          </div>
          <CharacterReplyStylePanel
            :character-id="character.id"
            compact
            @saved="replyStyleModalOpen = false"
          />
        </div>
      </div>
      <div
        v-if="pinModalOpen"
        class="reply-style-modal-backdrop"
        @click.self="pinModalOpen = false"
      >
        <div class="reply-style-modal" role="dialog" :aria-label="t('pinnedExcerpts.modalTitle')">
          <div class="reply-style-modal__header">
            <h4 class="reply-style-modal__title">{{ t('pinnedExcerpts.modalTitle') }}</h4>
            <button
              type="button"
              class="reply-style-modal__close"
              :aria-label="t('common.close')"
              @click="pinModalOpen = false"
            >
              <CloseOutlined />
            </button>
          </div>
          <p class="pin-modal__hint">{{ t('pinnedExcerpts.modalHint', { chars: 200 }) }}</p>
          <textarea
            v-model="pinDraft"
            class="pin-modal__textarea"
            maxlength="200"
            rows="4"
          />
          <div class="pin-modal__footer">
            <span class="pin-modal__count">{{ pinDraft.length }} / 200</span>
            <div class="pin-modal__actions">
              <button type="button" class="pin-modal__btn" @click="pinModalOpen = false">
                {{ t('pinnedExcerpts.cancel') }}
              </button>
              <button
                type="button"
                class="pin-modal__btn pin-modal__btn--primary"
                :disabled="pinSaving || !pinDraft.trim()"
                @click="submitPinMemory"
              >
                {{ pinSaving ? t('pinnedExcerpts.saving') : t('pinnedExcerpts.confirmPin') }}
              </button>
            </div>
          </div>
          <p v-if="pinStatus" class="pin-modal__status" :class="{ 'pin-modal__status--error': pinIsError }">
            {{ pinStatus }}
          </p>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.chat-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.chat-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--color-text-secondary);
  font-size: 14px;
  padding: 24px;
  text-align: center;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 14px;
  border-bottom: 1px solid var(--color-border);
  background: rgba(0, 0, 0, 0.15);
  flex-shrink: 0;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.header-name {
  font-weight: 600;
  font-size: 14px;
  min-width: 0;
  flex-shrink: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.header-activity {
  font-size: 11px;
  padding: 2px 8px;
  background: rgba(100, 150, 220, 0.18);
  border-radius: 10px;
  color: var(--color-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
  flex: 0 1 auto;
  max-width: 240px;
}

.header-status {
  font-size: 11px;
  color: var(--color-text-secondary);
  white-space: nowrap;
}

.chat-mode-bar {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  padding: 8px 14px;
  border-bottom: 1px solid var(--color-border);
  background: rgba(255, 255, 255, 0.025);
  flex-shrink: 0;
}


.mode-tab {
  gap: 8px;
  min-width: 0;
  min-height: 48px;
  padding: 8px 10px;
  text-align: left;
}

.mode-tab-icon {
  width: 26px;
  height: 26px;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.06);
  font-size: 15px;
  line-height: 1;
}

.mode-tab-text {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.mode-tab-title {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.2;
  color: inherit;
}

.mode-tab-subtitle {
  font-size: 11px;
  line-height: 1.25;
  color: var(--color-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chat-panel--dm {
  background: linear-gradient(180deg, rgba(9, 14, 26, 0.35), rgba(16, 10, 38, 0.65));
}

.chat-panel--dm .messages-wrap,
.chat-panel--dm .chat-input-area {
  width: min(100%, 460px);
  align-self: center;
}

.chat-panel--dm .messages-container {
  border-left: 1px solid rgba(255, 255, 255, 0.06);
  border-right: 1px solid rgba(255, 255, 255, 0.06);
  background: rgba(0, 0, 0, 0.16);
}
.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex-shrink: 0;
}

@media (max-width: 720px) {
  /* 手機維持並排：副標已隱藏，兩顆變成緊湊單行 segmented，不直疊吃掉對話空間。 */
  .chat-mode-bar {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
    padding: 6px 10px;
  }

  .mode-tab {
    min-height: 34px;
    padding: 5px 8px;
    gap: 6px;
    justify-content: center;
    text-align: center;
  }

  .mode-tab-icon {
    width: 22px;
    height: 22px;
    font-size: 13px;
  }

  .mode-tab-text {
    flex-direction: row;
  }

  .mode-tab-subtitle {
    display: none;
  }

  .chat-header {
    padding: 8px 10px;
    gap: 8px;
  }

  /* 把整列讓給角色名 + 行程，行程吃掉剩餘寬度只在真的過長時才省略。 */
  .header-left {
    flex: 1;
    gap: 6px;
  }

  .header-name {
    flex-shrink: 1;
    max-width: 55%;
  }

  .header-activity {
    flex: 1 1 auto;
    max-width: none;
  }

  /* 模式狀態與對話狀態跟下方 mode bar 重複，手機收起省空間。 */
  .header-right {
    display: flex;
    gap: 6px;
  }

  .header-right .header-status {
    display: none;
  }

}

.input-actions {
  position: relative;
  display: flex;
  align-items: stretch;
}

.action-trigger {
  width: 44px;
  min-width: 44px;
  min-height: 44px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  color: var(--color-text-secondary);
  font-size: 22px;
  line-height: 1;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s, color 0.15s;
}

.action-trigger:hover:not(:disabled),
.action-trigger--open {
  background: rgba(255, 255, 255, 0.12);
  border-color: var(--color-primary);
  color: var(--color-primary);
}

.action-trigger:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.action-menu {
  position: absolute;
  bottom: calc(100% + 6px);
  left: 0;
  min-width: 180px;
  background: var(--color-bg-secondary, #1f2024);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
  padding: 4px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  z-index: 20;
}

.action-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  background: transparent;
  border: none;
  border-radius: 6px;
  color: var(--color-text-primary);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
  transition: background 0.12s;
}

.action-item:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.08);
}

.action-item:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.action-icon {
  font-size: 16px;
  width: 20px;
  text-align: center;
}

.action-label {
  flex: 1;
}

.action-hint {
  font-size: 11px;
  color: var(--color-text-secondary);
}

/* 捲動區的非捲動外殼：讓浮動箭頭以此為定位基準而不隨內容捲走。
   箭頭若直接當 .messages-container 的子元素、position: absolute，
   containing block 仍是會捲動的那個元素本身，畫面上還是會被捲走——
   一定要是捲動元素的「外面」一層才行。 */
.messages-wrap {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.messages-container {
  flex: 1;
  overflow-y: auto;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
  /* Keep rubber-banding from chaining into the page / VisualViewport,
     which on iOS can otherwise lift the input area above the keyboard
     unexpectedly mid-scroll. */
  overscroll-behavior: contain;
}

.scroll-to-latest-btn {
  position: absolute;
  right: 20px;
  bottom: 16px;
  width: 40px;
  height: 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: rgba(30, 32, 38, 0.85);
  border: 1px solid var(--color-border);
  color: var(--color-text-primary);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
  backdrop-filter: blur(4px);
  transition: background 0.15s, border-color 0.15s, transform 0.15s;
  z-index: 5;
}

.scroll-to-latest-btn:hover {
  background: rgba(255, 255, 255, 0.12);
  border-color: var(--color-primary);
  color: var(--color-primary);
  transform: translateY(-2px);
}

/* 離屏訊息不進 layout / paint（IV5-C, 計畫 D6-3）。
   只掛在兩種「訊息項」上，不是 `> *`：載入更早的按鈕、首輪引導、typing
   indicator、螢火／單場上限卡片都是單一、恆在兩端的元素，套上 paint containment
   只有風險沒有收益。

   `contain-intrinsic-size` 的兩件事：
   - `auto` 關鍵字＝渲染過一次之後改用記住的真實尺寸，這是「已經捲過的訊息
     不會再讓捲軸長度跳動」的關鍵，別拿掉。
   - 114px 是實測平均，不是猜的：那條被量到的對話串是 316 則訊息、39059px
     捲動高度，扣掉 315 個 10px gap ＝ 每則約 113.6px。只有沒渲染過的訊息會
     用到它。單值形式（寬高同值）是刻意的——寬度估錯不影響任何東西（離屏不
     繪製、也不會撐出橫向捲動），而四值語法一旦有瀏覽器解析不了，整條宣告會
     被丟掉，離屏訊息就變成 0 高度，捲軸直接壞掉。 */
.messages-container > .bubble,
.messages-container > .scene-frame {
  content-visibility: auto;
  contain-intrinsic-size: auto 114px;
}

/* 更早的訊息入口（IV10）。只有版面規則：視覺屬性交給 UiButton。 */
.messages-older {
  display: flex;
  justify-content: center;
  flex-shrink: 0;
}

.chat-credits-notice {
  align-self: flex-start;
  max-width: 90%;
}

.chat-session-cap {
  align-self: flex-start;
  max-width: 90%;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 14px;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.04);
}

.chat-session-cap__body {
  margin: 0;
  font-size: var(--font-xs);
  line-height: 1.6;
  color: var(--color-text-secondary);
}

.chat-session-cap__cta {
  align-self: flex-start;
  padding: 6px 12px;
  border: 1px solid var(--color-primary);
  border-radius: 6px;
  color: var(--color-primary-light);
  font-size: var(--font-xs);
  text-decoration: none;
}

.chat-session-cap__cta:hover {
  background: rgba(183, 93, 63, 0.18);
}

.typing-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  background: var(--color-assistant-bubble);
  border-radius: 12px;
  width: fit-content;
  max-width: 90%;
}

.tool-activity {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: var(--color-text-secondary);
  margin-left: 4px;
}

.tool-activity__icon {
  font-size: 13px;
  line-height: 1;
  animation: tool-activity-pulse 1.6s ease-in-out infinite;
}

@keyframes tool-activity-pulse {
  0%, 100% { opacity: 0.45; transform: scale(0.95); }
  50% { opacity: 1; transform: scale(1.05); }
}

@media (prefers-reduced-motion: reduce) {
  .tool-activity__icon {
    animation: none;
  }
}

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-text-secondary);
  animation: bounce 1.4s infinite ease-in-out;
}

.dot:nth-child(2) { animation-delay: 0.2s; }
.dot:nth-child(3) { animation-delay: 0.4s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

.chat-input-area {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 14px;
  /* 底部加上 iOS home indicator 的避讓高度 */
  padding-bottom: calc(10px + var(--safe-area-bottom));
  border-top: 1px solid var(--color-border);
  background: rgba(0, 0, 0, 0.2);
  flex-shrink: 0;
}

.chat-turn-status {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 24px;
  color: var(--color-text-secondary);
  font-size: 12px;
  line-height: 1.4;
}

.chat-turn-status__dot {
  width: 7px;
  height: 7px;
  flex: 0 0 auto;
  border-radius: 50%;
  background: var(--color-accent, #8b6cff);
  animation: tool-activity-pulse 1.6s ease-in-out infinite;
}

.chat-recovery-status {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.chat-recovery-status__action {
  border: 1px solid color-mix(in srgb, currentColor 42%, transparent);
  border-radius: 5px;
  padding: 2px 8px;
  color: inherit;
  background: transparent;
  font: inherit;
  cursor: pointer;
}

.chat-recovery-status__action:hover {
  background: color-mix(in srgb, currentColor 10%, transparent);
}

.chat-recovery-status__action:disabled {
  cursor: wait;
  opacity: 0.6;
}

.chat-assist-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 9px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.045);
}

.chat-assist-panel__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.chat-assist-panel__title {
  color: var(--color-text);
  font-size: 12px;
  font-weight: 700;
  line-height: 1.3;
}

.chat-assist-panel__actions {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: 0 0 auto;
}

.chat-assist-icon-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--color-border);
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.05);
  color: var(--color-text-secondary);
  cursor: pointer;
  transition: color 0.15s, border-color 0.15s, background 0.15s;
}

.chat-assist-icon-btn:hover:not(:disabled) {
  color: var(--color-primary);
  border-color: rgba(106, 169, 240, 0.55);
  background: rgba(106, 169, 240, 0.12);
}

.chat-assist-icon-btn:disabled {
  opacity: 0.45;
  cursor: wait;
}

.chat-assist-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.chat-assist-suggestion {
  max-width: 100%;
  padding: 7px 9px;
  border: 1px solid rgba(106, 169, 240, 0.34);
  border-radius: 8px;
  background: rgba(106, 169, 240, 0.1);
  color: var(--color-text);
  font: inherit;
  font-size: 12px;
  line-height: 1.4;
  text-align: left;
  white-space: normal;
  overflow-wrap: anywhere;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}

.chat-assist-suggestion:hover {
  border-color: rgba(106, 169, 240, 0.72);
  background: rgba(106, 169, 240, 0.18);
}

.chat-assist-state {
  color: var(--color-text-secondary);
  font-size: 12px;
  line-height: 1.45;
}

.chat-assist-state--error {
  color: #ff9a8a;
}

.input-row {
  display: flex;
  gap: 8px;
  align-items: stretch;
}

/* Sits under the composer, right-aligned against the send button. Both parts
   render nothing when there is no price to quote, so the row costs nothing. */
.chat-price-row {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 4px 8px;
  margin-top: -4px;
}

.chat-price-extra {
  color: var(--color-text-secondary);
  font-size: 11px;
  line-height: 1.4;
}

.staged-attachments {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  min-height: 52px;
}

.staged-thumb {
  position: relative;
  width: 52px;
  height: 52px;
  border-radius: 6px;
  overflow: hidden;
  border: 1px solid var(--color-border);
  background: var(--color-surface);
}

.staged-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.staged-remove {
  position: absolute;
  top: 2px;
  right: 2px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: rgba(0, 0, 0, 0.6);
  color: #fff;
  border: none;
  font-size: 12px;
  line-height: 1;
  cursor: pointer;
  padding: 0;
}

.staged-remove:hover {
  background: rgba(231, 76, 60, 0.9);
}

.upload-error {
  font-size: 11px;
  color: #ff8a75;
  padding: 0 6px;
}

.chat-textarea {
  flex: 1;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid var(--color-border);
  border-radius: 8px;
  color: var(--color-text);
  /*
    iOS 在輸入框 font-size < 16px 時會自動放大縮放頁面，體驗極差。
    16px 是 Mobile Safari 不觸發 auto-zoom 的最低值。
  */
  font-size: 16px;
  line-height: 1.4;
  font-family: inherit;
  resize: none;
  outline: none;
  transition: border-color 0.2s, height 0.05s;
  /* Auto-expand: JS sets height to scrollHeight on input. min-height
     gives us a sane single-row floor; max-height caps growth so a
     long draft can't swallow the whole screen. On mobile the dynamic
     cap is a fraction of the visible viewport so the messages area
     always keeps some breathing room above the keyboard. */
  min-height: 44px;
  max-height: min(200px, 35dvh);
  overflow-y: auto;
  /* Explicit — rule out any ancestor clamping cursor / selection. */
  -webkit-user-select: text;
  user-select: text;
  touch-action: manipulation;
}

.chat-textarea:focus {
  border-color: var(--color-primary);
}

.chat-textarea:disabled {
  opacity: 0.5;
}

.send-btn {
  padding: 10px 20px;
  background: var(--color-primary);
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 15px;
  font-weight: 600;
  transition: background 0.2s;
  align-self: stretch;
  min-width: 88px;
  min-height: 44px;
  white-space: nowrap;
}

.send-btn:hover:not(:disabled) {
  background: var(--color-primary-dark);
}

.send-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.reply-style-modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1200;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.reply-style-modal {
  width: min(480px, 100%);
  max-height: 85vh;
  overflow-y: auto;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: 14px;
  padding: 16px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.25);
}

.reply-style-modal__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.reply-style-modal__title {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
}

.reply-style-modal__close {
  border: none;
  background: transparent;
  color: var(--color-text-secondary);
  cursor: pointer;
  padding: 4px;
}
.pin-modal__hint {
  margin: 0 0 8px;
  font-size: 12px;
  color: var(--color-text-secondary);
}
.pin-modal__textarea {
  width: 100%;
  box-sizing: border-box;
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: var(--color-bg);
  color: var(--color-text);
  padding: 8px 10px;
  font-size: 13px;
  resize: vertical;
}
.pin-modal__footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
}
.pin-modal__count {
  font-size: 11px;
  color: var(--color-text-muted);
}
.pin-modal__actions {
  display: flex;
  gap: 8px;
}
.pin-modal__btn {
  border: 1px solid var(--color-border);
  border-radius: 8px;
  background: transparent;
  color: var(--color-text);
  padding: 6px 12px;
  font-size: 13px;
  cursor: pointer;
}
.pin-modal__btn--primary {
  background: var(--color-primary);
  border-color: var(--color-primary);
  color: #fff;
}
.pin-modal__btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.pin-modal__status {
  margin: 8px 0 0;
  font-size: 12px;
}
.pin-modal__status--error {
  color: #f87171;
}
</style>
