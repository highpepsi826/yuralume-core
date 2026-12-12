# Web Chat Unified Cross-Channel History (I-39)

**Status:** Approved by owner (2026-12-12, recommended Phase 1 options confirmed) — implementing and deploying per §9 checklist (by Antigravity).

**Backlog:** `IDEAS_BACKLOG.md` `I-39` (relates to `I-09`, `I-40`).

---

## 1. Problem Statement

The LLM prompt path already merges a character's messages across every channel (`web`, `telegram`, `whatsapp`, `line`, `discord`) into a single chronological timeline (`dialogue_window_loader.py::load_unified_recent_window`). However, the Web chat panel only reads `source="web"` conversations:

1. **Missing cross-channel context in Web UI**: Messages exchanged on Telegram or WhatsApp never appear in the Web chat history, so switching from Telegram to Web feels like a broken or split memory.
2. **External-only characters appear blank**: A character the player only chatted with on Telegram shows zero messages on Web (`ConversationResponse` is `None`), even though the character remembers the entire Telegram conversation.
3. **Outbound fan-out duplication risk**: Proactive pushes and scheduled promises are delivered to *both* the `web` conversation and the bound messaging conversation (`ProactiveDispatcher.deliver_pre_composed`). A naive cross-source SQL merge would display every proactive message twice in the Web UI.

---

## 2. Verified Current Baseline (Facts live in Atlas)

All structural facts below are verified against the codebase and recorded in `docs/atlas/flows/chat-turn.md`:

- **Schema (`infrastructure/persistence/models.py`)**:
  - `ConversationRow` carries `character_id`, `source` (`"web"`, `"telegram"`, `"whatsapp"`, `"line"`, `"discord"`), and `version`.
  - `MessageRow` carries global autoincrement `id`, `conversation_id`, per-conversation `position`, `role`, `content`, `kind`, `attachments_json`, and indexed UTC `created_at`.
- **Repository read asymmetry (`sa_conversation_repository.py`)**:
  - `latest_for_character` and `latest_page_for_character` default to `source="web"`, returning only one `web` conversation paginated by per-conversation `MessageRow.position`.
  - `recent_messages_for_character` already queries across all `ConversationRow`s for `character_id`, ordered by `(MessageRow.created_at.desc(), MessageRow.id.desc())`.
- **Fan-out deduplication (`mirrored_message_dedup.py`)**:
  - `dedupe_mirrored_messages` collapses mirror copies within `DEFAULT_MIRROR_WINDOW` (10 minutes) that share `(role, kind, normalized_text, attachment_urls)`, keeping the **earliest** copy so dialogue checkpoint cursors stay deterministic across callers.
- **API & DTOs (`api/routes/chat.py`, `application/dto/chat.py`)**:
  - `GET /api/v1/characters/{character_id}/conversations/latest` takes `limit` + `before: int` (per-conversation `position`) and returns `ConversationResponse(id, character_id, messages, has_more, next_before)`.
  - `ChatMessageResponse` currently has no `source` field (`role`, `content`, `created_at`, `attachments`, `turn_record_id`, `kind`).
- **Frontend history loading, recovery & undo (`StagePage.vue`, `ChatPanel.vue`, `api/chat.ts`)**:
  - `StagePage.vue::loadHistoryFor` reloads on character select, mount, character reset, and `proactive_message` SSE events — **not** on browser tab focus (`visibilitychange`).
  - `ChatPanel.vue` interrupted-turn recovery calls `getLatestConversation(characterId)` and checks `snapshot.id === conversationId` and `snapshot.messages.length > localLength`.
  - `ChatPanel.vue::handleUndoLastTurn` calls `undoLastTurn(conversationId)` (`TurnUndoService.undo_last_turn` rolls back only that single `conversation_id`'s latest journal) and locally slices `localMessages.value.slice(0, -summary.reverted_messages)` when not reseeded — which would delete external-channel messages if they sit at the tail of `localMessages`.

---

## 3. Agreed Scope (Phase 1) & Explicit Non-Goals

### In Scope

1. **Opt-in Unified Read on Existing Endpoint (`GET /api/v1/characters/{character_id}/conversations/latest`)**:
   - Add query parameters `unified: bool = False` and `before_cursor: str | None = None` (opaque keyset cursor encoding `(created_at_iso_utc, message_row_id)`).
   - When `unified=False` (default), behavior is 100% unchanged for existing callers, rolling deploys, and `ChatPanel` interrupted-turn recovery.
2. **Cross-Channel Keyset Pagination in Repository (`SAConversationRepository` & `InMemoryConversationRepository`)**:
   - Add `unified_page_for_character(character_id, *, limit, before_cursor=None) -> UnifiedConversationPage | None`:
     - Resolves `web_conversation_id` separately via `_latest_conversation_stmt(character_id, source="web")` so Web sends and undo **never** hijack a Telegram/WhatsApp `conversation_id`.
     - Queries `MessageRow` joined with `ConversationRow` (`ConversationRow.character_id == character_id`) ordered by `(MessageRow.created_at.desc(), MessageRow.id.desc())`.
     - Over-fetches cleanly within a deterministic keyset window so cross-channel fan-out mirror collapse cannot starve a page prematurely while guaranteeing strict monotonicity of `(created_at, id)` cursors.
     - Applies **display-level fan-out dedup** (same 10-minute structural match as `dedupe_mirrored_messages`, **only in this UI-read path**): when a mirror cluster includes a `source="web"` copy, prefer keeping the `web` copy (so a proactive push fanned out to both Web and Telegram appears once without a misleading Telegram-only badge); otherwise keep the earliest copy.
     - Returns `None` only when the character has **zero** conversations across all sources; if only Telegram/WhatsApp conversations exist, returns the merged messages with `web_conversation_id=None`.
3. **Backwards-Compatible Additive DTO Fields (`application/dto/chat.py`, `frontend/src/types/chat.ts`)**:
   - `ChatMessageResponse`: add `source: str = "web"` (`"web"` | `"telegram"` | `"whatsapp"` | `"line"` | `"discord"` | …).
   - `ConversationResponse`: widen `id: str | None = None` (null only when `unified=True` and the character has no `web` conversation yet) and add `next_before_cursor: str | None = None`.
4. **Frontend Unified Loading & Safe Recovery (`StagePage.vue`, `ChatPanel.vue`, `api/chat.ts`)**:
   - `StagePage.vue::loadHistoryFor` requests `getLatestConversation(characterId, { unified: true })`.
   - `ChatPanel.vue::loadOlderMessages` passes `{ unified: true, before_cursor: olderStringCursor }` and stops paging if `id` switches unexpectedly or cursor is exhausted.
   - `ChatPanel.vue` interrupted-turn recovery explicitly calls `getLatestConversation(characterId, { unified: false })` so concurrent Telegram replies never confuse Web stream recovery, then triggers a parent unified reload once the web turn finishes.
5. **Channel Origin Badge (`ChatBubble.vue` + 3-locale i18n)**:
   - When `message.source` is present and `!== 'web'`, render a subtle channel pill/label next to the bubble timestamp (e.g. `Telegram`, `WhatsApp`, `LINE`, `Discord`).
   - Messages from `web` (including proactive pushes fanned out to both `web` and Telegram) stay clean with no extra badge.
6. **Undo Safety Guard (`ChatPanel.vue`)**:
   - `undoLastTurn` only rolls back the Web conversation (`conversationId`). If the latest visible message in `localMessages` has `source && source !== 'web'`, disable / block Undo with a clear explanation ("最新訊息來自 Telegram／外部通道，無法從網頁撤回") so the player never accidentally deletes an older hidden Web turn underneath a newer Telegram message.
   - After a successful Web undo, always reload from server (`emit('conversationReloadRequested')`) rather than blind tail slicing when unified history is active.
7. **Tab-Focus & Manual Refresh (`StagePage.vue`, `ChatPanel.vue`)**:
   - Add a `document.visibilitychange` listener (with short cooldown, e.g. 10s, and skipped while `sending` or `undoing`) so switching back from Telegram/WhatsApp to an already-open Web tab silently refreshes the unified thread.
   - Add a compact manual refresh icon button in the `ChatPanel.vue` header for immediate on-demand sync.

### Explicit Non-Goals

- **Zero DB schema change**: No new tables, no new columns, no Alembic migration.
- **No outbound Web → Telegram/WhatsApp mirroring**: Sending on Web still stays on Web; a dedicated Telegram/WhatsApp co-presence channel is `I-40`.
- **No cross-channel Undo**: Web Undo will not delete or retract messages sent on Telegram/WhatsApp.
- **No changes to LLM context or checkpoint rules**: `dialogue_window_loader.py::load_unified_recent_window` and `mirrored_message_dedup.py::dedupe_mirrored_messages` remain untouched so checkpoint coverage boundaries stay byte-identical.
- **No Phase 1 cross-container SSE push for every inbound Telegram turn**: `connector` and `app` run as separate containers; broadcasting every Telegram turn over a new realtime outbox topic is deferred to optional Phase 2 unless the owner specifically requests live split-screen updates without tab switching.
- **No changes to existing character, conversation, message, or schedule records**.

---

## 4. Immutable-Data & Hard-Rule Boundaries

- **Existing DB rows untouched (`docs/atlas/invariants.md`)**: All merging and fan-out dedup happen strictly at read time in memory; no `MessageRow` or `ConversationRow` is mutated or deleted.
- **`content_mode` / `safe_summary` (§A, HARD)**: Display path renders stored messages owned by the authenticated operator; no content scanning or tolerance inference is added.
- **Single Telegram polling owner (§H)**: `I-39` does not touch `MessagingAccountRow`, `telegram_polling_service.py`, or `connector` polling leases.
- **No `datetime.now()` in `application/`/`domain/` (§E)**: Any timestamp handling or refresh cooldown in backend stays pure UTC-aware from stored `MessageRow.created_at` (or `ClockPort` if ever needed); frontend cooldown uses browser monotonic/clock APIs.
- **`SECTION_ORDER` & prompt goldens**: Completely unaffected (read/UI change only).

---

## 5. Affected Components

### Backend
- `src/kokoro_link/contracts/repositories.py`: Add `UnifiedMessageItem` / `UnifiedConversationPage` (or optional `source` on `ConversationMessagePage` entries) and `unified_page_for_character(...)` on `ConversationRepositoryPort`.
- `src/kokoro_link/infrastructure/persistence/sa_conversation_repository.py`: Implement `unified_page_for_character` with `(created_at, id)` opaque cursor pagination and display-level fan-out dedup.
- `src/kokoro_link/infrastructure/repositories/in_memory_conversations.py`: Implement matching `unified_page_for_character` twin for unit tests.
- `src/kokoro_link/application/dto/chat.py`: Add `source: str = "web"` to `ChatMessageResponse`, `id: str | None = None` and `next_before_cursor: str | None = None` to `ConversationResponse` (plus `from_unified_page`).
- `src/kokoro_link/application/services/chat_service.py`: Update `get_latest_conversation` to accept `unified: bool = False` and `before_cursor: str | None = None`.
- `src/kokoro_link/api/routes/chat.py`: Expose `unified: bool = Query(default=False)` and `before_cursor: str | None = Query(default=None)` on `GET /characters/{character_id}/conversations/latest`.

### Frontend & i18n
- `frontend/src/types/chat.ts`: Add optional `source?: string` to `ChatMessage`, `id: string | null` and `next_before_cursor?: string | null` to `ConversationSnapshot`.
- `frontend/src/utils/api/chat.ts`: Support `unified?: boolean` and `beforeCursor?: string | null` in `getLatestConversation`.
- `frontend/src/pages/StagePage.vue`: Load unified thread on character open / proactive event / tab focus (`visibilitychange` with cooldown).
- `frontend/src/components/ChatPanel.vue`: Support string `beforeCursor` pagination, seam dedup on prepend, `unified: false` for interrupted-turn recovery, Undo guard when tail message is external, and manual refresh button.
- `frontend/src/components/ChatBubble.vue`: Render subtle external-channel origin badge when `message.source && message.source !== 'web'`.
- `frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`: Add channel badge labels, manual refresh label, and external-tail undo guard notice.

### Documentation & Atlas
- `docs/atlas/flows/chat-turn.md`: Update `跨通道訊息讀取與通訊帳號限制` once shipped.
- `FEATURE_MANUAL.md`: Document unified cross-channel message display in Web chat (`〔FORK〕`).
- `FORK_DELTA.md`: Add `F-22` entry.

---

## 6. Migration & Compatibility Plan

- **Zero DB migration**: Uses existing `messages(conversation_id, created_at, id)` and `conversations(character_id, source)` tables and existing `ix_messages_created_at` index.
- **Rolling-deploy safe**: `GET /api/v1/characters/{character_id}/conversations/latest` defaults to `unified=False` and keeps existing `id`, `messages`, `has_more`, `next_before` fields intact. Old cached frontends see zero behavior change; once the new frontend requests `unified=true`, it receives `source` and `next_before_cursor`.

---

## 7. Test Cases

1. **Repository unit tests (`SA` + `InMemory` parity)**:
   - Merges `web`, `telegram`, `whatsapp` messages in chronological `(created_at, id)` order and preserves each message's `source`.
   - Keyset pagination via `before_cursor` returns strictly older messages with no duplicates or skipped rows across page boundaries (including tie-breaking identical `created_at` via `MessageRow.id`).
   - Outbound fan-out dedup collapses identical proactive messages delivered to both `web` and `telegram` within 10 minutes, preferring the `web` copy when present; does *not* collapse genuinely repeated user/assistant texts > 10 minutes apart.
   - Character with **only** Telegram messages returns `web_conversation_id=None` and all Telegram messages.
2. **Route & Service tests**:
   - `unified=False` preserves exact legacy `ConversationResponse` and `before` position pagination.
   - `unified=True` returns `source` per message, `id=web_conversation_id` (or `None`), and `next_before_cursor`; rejects malformed `before_cursor` cleanly with HTTP 422/400.
3. **Frontend checks**:
   - `npx vue-tsc -b`, `npx vite build`, and `npx vitest run` (including helper tests for external-tail undo guard, seam dedup on older-page prepend, and channel badge visibility).

---

## 8. Deployment Status

Implemented and tested (backend 74 passed, frontend `vue-tsc -b` + `vite build` + 133 targeted vitest passed, `atlas_check` 0 errors, `fork_delta_check` OK); committing and deploying to production (by Antigravity).

---

## 9. Ordered Implementation Checklist (Pending Approval)

- [x] 1. Owner confirms this design file and §10 open questions.
- [x] 2. Add `UnifiedMessageItem` / `UnifiedConversationPage` and `unified_page_for_character` to `contracts/repositories.py`, `sa_conversation_repository.py`, and `in_memory_conversations.py`.
- [x] 3. Extend `ChatMessageResponse`, `ConversationResponse`, `ChatService.get_latest_conversation`, and `GET /characters/{character_id}/conversations/latest`.
- [x] 4. Write backend unit & integration tests (SA + InMemory + route tests) and run pytest.
- [x] 5. Update frontend API/types, `StagePage.vue`, `ChatPanel.vue` (pagination, recovery, undo guard, visibility refresh, refresh button), `ChatBubble.vue` (source badge), and three-locale i18n.
- [x] 6. Run `npx vue-tsc -b`, `npx vite build`, and `npx vitest run`.
- [x] 7. Update `docs/atlas/flows/chat-turn.md`, `FEATURE_MANUAL.md`, `FORK_DELTA.md` (`F-22`), and `IDEAS_BACKLOG.md`; run `atlas_check.py` and `fork_delta_check.py`.
- [ ] 8. Commit scoped changes, push `local/customizations`, wait for GHCR digest, deploy Coolify app roles, and verify production.

---

## 10. Open Questions for Owner Confirmation

1. **Refresh timing when you are already looking at the Web tab**:
   - **Phase 1 proposed**: Auto-refresh silently when you switch back to / focus the Web browser tab (`visibilitychange` with 10s cooldown) **plus** a manual refresh button in the chat header.
   - **Alternative**: Do you also need live side-by-side updates *while the Web tab stays open in front of you* as you type on your phone in Telegram (which would require a new cross-container SSE push event from `connector` → `app` via outbox)? *(Recommendation: start with tab-focus + refresh button in Phase 1; add live SSE push later only if needed.)*
2. **Channel badge visibility**:
   - **Proposed**: Show a small pill (`Telegram` / `WhatsApp` / `LINE` / `Discord`) beside the timestamp **only** on messages from external channels, while keeping `web` messages and fanned-out proactive pushes unbadged (clean UI). Confirm this matches your preference?
