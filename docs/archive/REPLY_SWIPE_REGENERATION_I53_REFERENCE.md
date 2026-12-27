# I-53: 末輪回覆多版本重生成與左右切換（Swipe / Variants）與第三方 `/retry` 設計參考

- **Backlog ID:** `I-53`
- **Status:** `Parked (2026-12-27 — owner decided risk outweighs benefit)`
- **Author:** `(by Antigravity)`
- **Date:** `2026-12-27`
- **Schema / Migration:** **Zero DB migration**（複用 `RuntimeSettingsRepositoryPort` KV 儲存與既有 `TurnJournal` / `TurnUndoService`）
- **Reference:** `xfish987/mios-room`（`Models.kt::withGeneratedVariant` / `steppedVariant`、`ReviewActions.kt`）

> [!NOTE]
> **擱置原因（2026-12-27，by Antigravity）**：owner 評估風險高於收益，決定暫緩 `I-53`：
> 1. 主力使用情境在 Telegram／WhatsApp，重骰後無法原地收折為單一氣泡（多條訊息並列＋延遲提交規則增加操作與心智負擔），且靜置／主動發訊／發 LumeGram 前仍須自動定案處理。
> 2. 查證既有 `TurnUndoService`（20 步）後確認，回滾雖完整覆蓋今日行程、短期目標、`scheduled_promise`／`pending_follow_ups`、記憶與情緒事件，但**不會回滾**明天以後的跨日 `DailySchedule` 行程格、`deferred_intents`，以及已產生的 `uploads/` 圖片檔案／外部已發訊息（另記於 `docs/atlas/flows/chat-turn.md`）。

---

## 1. 問題與目標

Yuralume 目前對已生成的末輪回覆僅提供**毀滅性刪除**（`POST /api/v1/conversations/{conversation_id}/turns/undo`，呼叫 `TurnUndoService.undo_last_turn`），沒有辦法：
1. 在網頁版針對同一個玩家輸入**多骰幾個版本並左右切換比較**（Swipe），且在確認採用前不污染記憶與角色狀態。
2. 在第三方通訊軟體（Telegram、WhatsApp、LINE、Discord）上直接讓角色**重新生成上一輪回覆**。

### 設計目標（雙軌）

- **Track A — WebUI 多版本 Swipe**：非破壞式預覽生成候選版本 → `◀ 1 / N ▶` 即時切換預覽 → 顯式點擊「採用此版」或發送下一句訊息時自動提交（`v1` 原版為零成本 no-op）。
- **Track B — 第三方通道 `/retry`（別名 `/redo`）**：在 `MessagingDispatcher` 指令層實作，與 `/nsfw` 相同層級，**一次覆蓋 Telegram、WhatsApp、LINE、Discord** 四個平台，無需寫入 `messages`。

---

## 2. 現況程式碼基線（已查證）

| 元件 | 位置 | 關鍵事實 |
|---|---|---|
| `TurnUndoService.undo_last_turn` | `src/kokoro_link/application/services/turn_undo_service.py` | 讀取最新 `TurnJournal`，依序執行 20 個 fail-soft 步驟後刪除該 journal。 |
| `UNDO_STEPS` | `src/kokoro_link/application/services/turn_undo/registry.py` | 20 步嚴格順序，第 1 步 `TombstoneStep` 先立墓碑阻斷 in-flight `post_turn`，第 2 步 `DialogueCheckpointGuardStep`，第 3 步 `ConversationTruncateStep`，之後回滾記憶／情緒／狀態／目標／劇情弧／行程／跟進／稱呼／起幕／open loop／story events，最後清掉 `material_digest_cache`。 |
| `TurnJournal` | `src/kokoro_link/domain/entities/turn_journal.py` | 記錄 `turn_index`、`turn_started_at`、`turn_record_id` 與多子系統 pre-turn 快照（每個對話最多保留最新 5 筆）。 |
| `MessagingDispatcher._maybe_handle_nsfw_command` | `src/kokoro_link/application/services/messaging_dispatcher.py` | 在帳號／發送者／綁定驗證後攔截指令，不寫入 `messages`、不觸發 `ChatService` 或 `post_turn`；目前 `container.py` 的 `MessagingDispatcher(...)` **尚未注入 `turn_undo_service`**（實作時須補齊）。 |
| `TelegramAdapter` / `WhatsAppAdapter` / `LineAdapter` / `DiscordAdapter` | `src/kokoro_link/infrastructure/messaging/{telegram,whatsapp,line,discord}/adapter.py` | 四個 adapter 皆僅有 `send` / `send_many`（Telegram 另有 webhook/get_updates），**皆未儲存 outbound `platform_message_id`、無 `editMessageText`、無 `callback_query` 處理**。 |
| `RuntimeSettingsRepositoryPort` | `src/kokoro_link/contracts/runtime_settings.py` | 既有零 migration KV 介面（`I-55`、`I-58` 皆複用此埠）。 |
| `ChatPanel.vue` | `frontend/src/components/ChatPanel.vue` | `latestMessageIsExternal` 與 `handleUndoLastTurn` 已定義「外部通道末輪禁止於 WebUI 直接撤回」的邊界（對應 `chat.actions.undoExternalDesc`）。 |
| `ChatBubble.vue` | `frontend/src/components/ChatBubble.vue` | 負責氣泡渲染與動作按鈕（TTS、釘選記憶 `pinMemory`、`community_note` 卡片）。 |

---

## 3. Track B：第三方通道 `/retry`＋`/pick` 設計（含演進紀錄）

### 3.1 技術限制與被否決的初版方案

- **WhatsApp / LINE 協定限制**：不支援對已發出的機器人訊息原地編輯成新文字，亦不支援附掛左右切換箭頭按鈕。
- **Telegram 現況限制**：現有 `TelegramAdapter` 僅實作 `send_message` / `send_photo` / `get_updates`，未保存出站 `platform_message_id`，也未接入 `editMessageText` 與 `callback_query` 輪詢分發。
- **初版方案（已否決）**：原先設計為一打 `/retry` 就立即執行 `TurnUndoService.undo_last_turn` 刪除 `v1` 再重新 `send_message`。**缺點**：`v1` 的對話與記憶立刻遺失，萬一 `v2` 更差就再也無法切回 `v1`。
- **Phase 2 展望（Non-Goal）**：未來若有需要，可在 Telegram 額外儲存 outbound `platform_message_id` 並新增 `editMessageText` + inline `◀ / ▶ / ↻` 按鈕。

### 3.2 修正後方案：共用 KV 非破壞式暫存池（`/retry`＋`/pick N`）

與 Track A（WebUI）共用同一份 `reply_swipes:{conversation_id}` KV 暫存池，一次覆蓋 **Telegram、WhatsApp、LINE、Discord**（在 `account`、`sender`、`binding` 驗證通過後攔截，絕不把指令寫入 `messages`）：

1. **原回覆 `v1` 照常落庫與寫記憶**，完全不動。
2. **輸入 `/retry`（別名 `/redo`）**（可連續多骰，上限 5 版）：
   - **完全不執行 `undo`、不刪 `v1`、不刪記憶**。
   - 若 KV 尚無紀錄，先將已落庫的 `v1` 登記為版本 `1`；非破壞式生成 `v2..v5`（遵守 `I-07` failover、`I-49` `P0_INTERACTIVE_CHAT`、`I-54` 相容矩陣、`I-52` 偏好、NSFW 模式與輕量防重複提示）存進 KV，並作為新訊息發送到聊天室，尾端附一行提示：
     > `（版本 2/5｜可再 /retry、輸入 /pick 1 切回前版；直接發下一句即採用此版）`
   - 保留 `I-55` `community_note` 純文字降級與分段投遞。
3. **輸入 `/pick N`（別名 `/use N`）**：
   - 僅切換 `selected_index`，**不回檔、不刪其他版本**，回覆一行確認並附前 ~20 字預覽，允許 `/pick 1` ↔ `/pick 3` ↔ `/pick 2` 自由比較。
4. **定案（Commit）時機**：
   - 在玩家發送下一句正常對話時才執行：若停留在 `v1`（`index === 0`），為**零成本 no-op**；若停留在 `v2..v5`，於回覆下一句之前（約 100–200ms，不需額外呼叫主 LLM）自動對 `v1` 執行 `TurnUndoService.undo_last_turn` 並寫入選定版本、補跑非同步 `post_turn` 記憶萃取，再無縫接續回覆。

### 3.3 靜置／主動訊息／LumeGram 閉環設計（雙重保險＋定案後可回切）

**邊界問題**：若玩家骰出 `v2` 後就放下手機沒再說話，純「延遲提交（lazy commit）」會導致：
- `proactive_dispatcher` 讀取 DB 的 `conversation.messages` → 讀到仍是 **`v1`**，依 `v1` 發主動訊息並打失效 `v2` 的錨點；
- `feed_composer_service` 讀取 `memory_items` → 讀到仍是 **`v1` 的記憶**，而非 `v2`。

**修正設計（三層保險，零 DB migration）**：
1. **靜置自動定案**：`coordinator` 每分鐘排程 tick 檢查，若候選集停置 **5–10 分鐘**無切換也無發言，背景自動定案目前 `selected_index` 的版本。
2. **主動發訊／發 LumeGram 前強制 Flush 護欄**：`proactive_dispatcher` 與 `feed_composer_service` 讀取脈絡／記憶前，先呼叫 `flush_pending_for_character(character_id)`，若有未定案候選版則立即定案再生成。
3. **定案後仍可回切 `v1`（直到下一則新訊息真正落下）**：定案 `v2` 時會建立新的 `TurnJournal`，KV 不急著刪掉候選文字，僅更新 `committed_index`（直到下一個新回合——玩家下一句話或角色主動發訊——真正落地才清除 KV）。因此即使系統已自動幫玩家定案 `v2`，只要期間沒有新訊息，回來打 `/pick 1` 仍能用新 journal 回滾 `v2` 並切回 `v1`。

**仍殘留的體驗取捨（也是本輪決定擱置的主因之一）**：
- 第三方 App 聊天視窗上 `v1`、`v2`、`v3` 仍會一條條往下堆疊（無法收折成單一氣泡）。
- 靜置自動定案會以「最後停留在畫面上的那一版」為默認意願：若覺得 `v2` 較差想留 `v1`，**收手機前記得打一句 `/pick 1`**；一旦角色已發出新的主動訊息，即不可再切回 `v1`。

---

## 4. Track A：WebUI 多版本 Swipe 設計（零 Migration）

### 4.1 儲存結構（`RuntimeSettingsRepositoryPort` KV）

- Key：`reply_swipes:{conversation_id}`
- 值（JSON，僅保留**當前末輪**的候選集，一旦進入下一輪或完成 commit 即清除）：

```json
{
  "conversation_id": "...",
  "turn_index": 42,
  "user_message_hash": "sha256:...",
  "original_assistant_created_at": "2026-12-27T13:00:00+00:00",
  "selected_index": 0,
  "variants": [
    {
      "index": 0,
      "is_original": true,
      "content": "...",
      "attachments": [],
      "content_mode": "normal",
      "generated_at": "2026-12-27T13:00:00+00:00",
      "model_id": "...",
      "duration_ms": 1820
    }
  ]
}
```

- 錨點校驗：讀取或提交時，核對 `journal.turn_index`、`user_message_hash` 與 `original_assistant_created_at`；若任何一項對不上（代表對話已前進、已撤回或被外部通道接寫），自動視為 stale 並清除該 KV，絕不誤寫。
- 上限：預設最多 `5` 版（`v1` 原版 + `v2..v5` 4 次重生成，見 `Q3`）。

### 4.2 API 端點（`src/kokoro_link/api/routes/chat.py`）

所有端點皆執行 `_ensure_conversation_owner`（跨使用者統一回傳 `404`）與 `resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT)`：

1. `GET /api/v1/chat/conversations/{conversation_id}/swipe`
   - 讀取目前有效的未提交候選集（重新整理頁面後仍可繼續切換預覽）。若無或已過期回傳 `{ "active": false }`。
2. `POST /api/v1/chat/conversations/{conversation_id}/swipe/generate`
   - **非破壞式預覽生成**：
     - 驗證：最新 `TurnJournal` 存在、末輪為「玩家 → 助理」、對話未忙碌、未超過版本上限、符合 WebUI Swipe 邊界（`Q4`）。
     - 若 KV 尚無紀錄，先以當前已落庫的末輪助理回覆初始化 `v1`（`index=0`, `is_original=true`）。
     - 以 `conversation.messages[:journal.turn_index]` 歷史 + 原始玩家訊息組裝 prompt，加入：
       - 溫度微調（`+0.10` 並依模型與 `I-54` 矩陣 clamp）；
       - 輕量防重複提示（帶入既有候選開頭短句，引導模型換切入點而非同義改寫）。
     - 呼叫主 LLM（支援 `I-07` 主副輪換、遵守 `NSFW` / 一般模式與 `I-52` 作者註／偏好）。
     - **不寫入 `messages`、不修改 `CharacterState`、不寫入 `memory_items`、不派發 `post_turn`**。中途取消或失敗不覆蓋既有 `v1` 與已產生的候選。
     - 成功後寫入 KV 並將 `selected_index` 指向新產生的候選，回傳完整候選集。
3. `POST /api/v1/chat/conversations/{conversation_id}/swipe/commit`
   - Body：`{ "index": int }`
   - **提交規則**：
     - `index == 0`（`v1` 原版）：**零成本 no-op**——不回滾、不重跑 `post_turn`，僅清除 `reply_swipes:{conversation_id}` KV，直接回傳目前訊息。
     - `index > 0`（`v2..v5`）：
       1. 取得該對話的 turn lease（若忙碌回 `409 conversation_busy`）。
       2. 核對錨點仍有效，擷取 `original_user_message` 與 `chosen_variant`。
       3. 執行 `TurnUndoService.undo_last_turn(conversation_id)` 乾淨回滾 `v1` 的全部衍生狀態與記憶（並立墓碑阻斷 `v1` 殘留的 `post_turn`）。
       4. 呼叫 `ChatService.commit_swipe_variant(...)`：寫入原始玩家訊息 + 所選助理版本（保留原本 `content_mode`、`attachments` 與時間戳策略），重新建立新 `TurnJournal`（使採用後仍可撤回或再次 Swipe），更新 `CharacterState` 並重新派發 `post_turn`（萃取新版本的記憶／承諾／情緒事件）。
       5. 清除 `reply_swipes:{conversation_id}` KV，回傳更新後的 `ChatReplyResponse`。
4. `DELETE /api/v1/chat/conversations/{conversation_id}/swipe`
   - 放棄未提交候選，保留 `v1` 原版並清除 KV。

### 4.3 前端 UI（`ChatBubble.vue` + `ChatPanel.vue` + `frontend/src/utils/api/chat.ts`）

- 僅在**最新一則助理回覆氣泡**且符合資格（非串流中、非撤回中、遵守 `Q4` 外部通道邊界）時顯示輕量 `↻`（重生成）按鈕。
- 當候選數 ≥ 2 時，氣泡下方顯示精簡控制列：
  - `◀ 2 / 3 ▶` 切換箭頭（即時切換預覽文字，不打後端寫入）；
  - 當停留在尚未提交的候選（`index > 0`）時，顯示淡色「預覽中」標記與 **「採用此版」** 按鈕；
  - 當停留在原版（`index === 0`）時，隱藏「採用此版」或顯示已採用狀態。
- **送出下一句時的自動提交（`Q2=A`）**：若玩家在預覽 `v2..v5` 時直接輸入並送出下一句，前端在呼叫 `send_message` 前先呼叫 `POST .../swipe/commit` 鎖定玩家眼前看到的該版本，確保角色無縫接續該版本回覆。
- 三語系 i18n 同步補齊：`zh-TW.ts`、`en-US.ts`、`ja-JP.ts`。

---

## 5. 不可變資料與硬性不變式

1. **零 DB migration**：不新增資料表或欄位，不更動 Alembic head（`r3l4ev0l10066`）。
2. **`post_turn` 一致性**：任何被替換的舊版本必須先經過 `TurnUndoService.undo_last_turn` 的 `TombstoneStep`，杜絕舊版背景任務在回滾後回寫記憶或承諾。
3. **權限隔離**：所有 WebUI Swipe 端點必須通過 `_ensure_conversation_owner`（跨使用者統一 `404`）；第三方 `/retry` 必須通過既有 `account` / `sender` / `binding` 授權。
4. **模式與路由一致**：
   - NSFW 模式與一般模式嚴格維持原輪次的 `content_mode`，遵守 `nsfw_chain` fail-closed；
   - 遵守 `I-49` 單槽本地排程 `ResourcePriority.P0_INTERACTIVE_CHAT`；
   - 遵守 `I-07` 主副 API failover 與 `I-54` 跨模型家族參數相容矩陣（如 Claude 單一採樣器、推理模型停用 temperature）。
5. **不碰既有歷史**：不提供多輪回溯樹或中間樓層 Swipe；僅限末輪。

### 5.1 既有 `TurnUndoService` 回滾實況盤點與未來重開前置清單（Reopen Checklist）

> 查證於 `3191f7d`（2026-12-27）；已同步摘要至 `docs/atlas/flows/chat-turn.md`。

#### ✅ 目前已完整追蹤與回滾的項目（`turn_undo/registry.py::UNDO_STEPS` 共 20 步）
1. `TombstoneStep`（第 1 步先立墓碑，阻斷仍在 worker 執行中的 in-flight `post_turn`）
2. `DialogueCheckpointGuardStep`（標記受影響 checkpoint 過期）
3. `ConversationTruncateStep`（截斷回 `journal.turn_index`）
4. `MemoryDeleteStep`（刪除該輪寫入的 `memory_items`）
5. `StateSnapshotDeleteStep`、`EmotionEventDeleteStep`、`PersonaEvidenceRejectStep`
6. `CharacterStateRestoreStep`（還原數值與狀態）
7. `GoalRestoreStep`（整份覆蓋還原短期目標 `goals`）
8. `ArcRestoreStep`、`CreatedArcDeleteStep`
9. `ScheduleRestoreStep`（**僅限當日** `prev_daily_schedule` 快照覆蓋還原）
10. `PendingFollowUpRestoreStep`（優先以 `turn_record_id` 精準刪除該輪建立的 `scheduled_promise`／busy-defer，並復原被取消或合併的舊列）
11. `AddressPreferenceRestoreStep`、`SceneSessionRestoreStep`
12. `EncounterIntentDeleteStep`（以 `turn_record_id` 精準刪除跨角約見）
13. `PersonaCuriosityDeleteStep`、`OpenLoopDeleteStep`、`StoryEventDeleteStep`
14. `MaterialDigestCacheInvalidateStep`（最後清除 material digest 快取）

#### ⚠️ 已知缺口與未來重開前必補事項
1. **未來跨日 `DailySchedule`（明天以後）**：`TurnJournal.prev_daily_schedule` 僅快照當日，但 `ScheduleService.reconcile_commitment_adjustments`／`apply_adjustments` 可跨日異動未來日期。重開前須擴充為快照受影響日期（或未來多日）並在回滾時同步還原。
2. **`deferred_intents`**：目前不在 20 步清單內，重開前須評估是否補上 `UndoStep` 或改由 `turn_record_id` anchor 清除。
3. **帶圖回合（`/pic` 或工具生圖）**：`TurnUndoService` 不會刪除已寫入 `uploads/` 的圖片檔，也不會收回已傳出的第三方訊息；若重骰文字會使原圖變孤兒檔或從對話歷史消失。重開時應明確**禁止對帶圖回合重骰**，或限定僅重骰配文並保留原附件。
4. **`I-55` `community_note` 獨立 KV**：對話內引用會移除，但獨立 KV 內貼文資料保留至自然滾出 30 篇上限（可接受，明確記錄即可）。
5. **`turn_records` 與用量／計費紀錄**：刻意保留（因上游 API 呼叫確實發生過）。

### Explicit Non-Goals（本輪不做）

- Telegram `editMessageText` 原地改寫訊息與 inline `◀ / ▶ / ↻` 按鈕（留待 Phase 2 評估）。
- WhatsApp / LINE 原地編輯訊息（受協定限制）。
- 非末輪的歷史樓層分支樹（Conversation Tree）。
- 自動重跑工具呼叫的外部副作用（如重新生成圖片或再次發送外部通知；若原輪含附件，預設保留附件或僅重生成文字）。

---

## 6. 預計受影響檔案

### 後端
- `src/kokoro_link/application/services/reply_swipe_service.py`（新增）：KV 讀寫、錨點驗證、上限控制、非破壞式候選生成與採樣微調邏輯。
- `src/kokoro_link/application/services/chat_service.py`：新增 `generate_swipe_candidate(...)`（只組 prompt 與呼叫 LLM，零 DB 副作用）與 `commit_swipe_variant(...)`（在 undo 後寫入選定版本、建立新 `TurnJournal`、觸發 `post_turn`）。
- `src/kokoro_link/application/services/messaging_dispatcher.py`：新增 `turn_undo_service` 選填依賴與 `_maybe_handle_retry_command`（`/retry`、`/redo`）。
- `src/kokoro_link/bootstrap/container.py`：初始化 `reply_swipe_service` 並將 `turn_undo_service` 注入 `MessagingDispatcher`。
- `src/kokoro_link/api/routes/chat.py`：新增 `GET` / `POST /generate` / `POST /commit` / `DELETE` `/chat/conversations/{conversation_id}/swipe` 端點。

### 前端
- `frontend/src/utils/api/chat.ts`：新增 Swipe API client 型別與呼叫函式。
- `frontend/src/components/ChatBubble.vue`：新增末輪 `↻` 重生成按鈕、`◀ 1 / N ▶` 切換列、「預覽中」標記與「採用此版」按鈕。
- `frontend/src/components/ChatPanel.vue`：管理 Swipe 狀態、頁面重載還原（`GET .../swipe`）、發送下一句時自動 commit 預覽版。
- `frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`：新增對應文案。

---

## 7. 測試計畫與實作清單

### 必測案例
1. **Swipe 非破壞性**：生成 `v2`、`v3` 期間，`messages`、`CharacterState`、`memory_items` 與 `TurnJournal` 均未改變；呼叫 `DELETE` 或 commit `v1` 不觸發 undo 也不重跑 `post_turn`。
2. **Swipe 採納提交**：commit `v2` 會先執行 `TurnUndoService.undo_last_turn`（確認 `TombstoneStep` 已立起），再寫入 `v2`、建立新 `TurnJournal` 並派發 `post_turn`。
3. **錨點失效防護**：對話被外部新訊息或撤回推進後，`GET` / `commit` 自動偵測 stale 並清理 KV，不覆寫新歷史。
4. **權限與上限**：跨使用者存取回傳 `404`；超過候選上限回傳 `409`；對話忙碌回傳 `409`。
5. **第三方 `/retry` & `/redo`**：
   - 授權檢查通過後不將 `/retry` 寫入 `messages`；
   - 成功保留原始 `user_text`、`attachment_urls`、`PresenceFrame`（`external_stage` vs `messaging`）與 NSFW 模式；
   - 末輪為主動訊息或無 `TurnJournal` 時優雅拒絕；
   - 支援 `I-55` `community_note` 純文字降級且不拋例外。
6. **模型相容與防重複**：遵守 `I-54` 參數相容（不對 Claude 同時傳 `temperature` 與 `top_p`），並注入輕量防重複提示。
7. **前端**：`npm run build` 通過；切換候選不改動後端狀態，送出下一句時正確觸發 auto-commit。

### 實作順序（待 owner 核准後啟動）
1. 後端 `reply_swipe_service.py` + `chat_service.py`（`generate_swipe_candidate` / `commit_swipe_variant`）
2. API 路由 `chat.py` + `container.py` 接線
3. 第三方 `messaging_dispatcher.py` `/retry`（`/redo`）+ `container.py` 注入 `turn_undo_service`
4. 單元測試（Swipe 非破壞性／提交／stale／404／`/retry`）
5. 前端 `chat.ts` / `ChatBubble.vue` / `ChatPanel.vue` + 3 語系 i18n
6. `npm run build`、`atlas-check`、`fork-delta-check`、部署 Coolify 並驗證

---

## 8. 待 Owner 確認決策（`Q1`–`Q4`）

| 編號 | 決策項目 | 選項 A（建議） | 選項 B |
|---|---|---|---|
| **Q1** | 第三方通道支援範圍 | **(Recommended)** Phase 1 同步加入 `/retry`（別名 `/redo`），覆蓋 Telegram／WhatsApp／LINE／Discord（撤回舊輪並重發新訊息）；Telegram 原地編輯與 inline 按鈕留待 Phase 2 | 僅做 WebUI Swipe，暫不做第三方通道 `/retry` |
| **Q2** | WebUI 採用（Commit）時機 | **(Recommended)** 自由 `◀ / ▶` 預覽不改動記憶，同時提供「採用此版」按鈕，且**玩家直接發送下一句時自動採用當前顯示的版本**（停在原版 `v1` 則為零成本 no-op） | 必須明確點擊「採用此版」後，才能發送下一句訊息 |
| **Q3** | 候選版本上限與多樣性微調 | **(Recommended)** 最多 5 版（1 原版 + 4 次重生成）；溫度微調 `+0.10`（clamp 且遵守 `I-54` 相容矩陣）＋輕量防重複提示 | 最多 3 版，不做溫度微調與防重複提示 |
| **Q4** | WebUI 對外部通道末輪的 Swipe 邊界 | **(Recommended)** 與現有 Undo 邊界（`latestMessageIsExternal`）一致，WebUI Swipe 僅開放於網頁對話輪次；第三方輪次請直接在 Telegram／WhatsApp 內輸入 `/retry` | 也允許在 WebUI 對外部通道末輪執行 Swipe（僅替換 Yuralume 內脈絡，不同步回外部 App） |

---

## Deployment Status

- **Current status:** `Design Draft`（尚未修改任何 `src/` 或 `frontend/` 程式碼，待 owner 確認 `Q1`–`Q4`）。
