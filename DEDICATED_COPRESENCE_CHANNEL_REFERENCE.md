# Dedicated Telegram / WhatsApp Co-Presence Channel Reference (`I-40`)

**Status:** **Deployed and Verified (`76ff24c`, `c4p0s7ag10065`)** (by Antigravity, 2026-12-13). Full backend, SQLite migration roundtrip, frontend build, GHCR immutable image (`sha256:3ec912953b8c1f13bdb441ca03bb05bd5130f2580532ebffb858f41f563b441f`), PG custom-format backup (`pre-i40-76ff24c.dump`), OVH `alembic upgrade head`, and Coolify 6/6 health checks completed.

---

## 1. Problem & Goal

目前網頁版同場互動（`web_stage`）存在穩定性隱藏風險，且缺少手機端原生的即時新訊息推播；而外部通訊（Telegram / WhatsApp / LINE / Discord）目前強制為「手機傳訊（`ChatSurface.MESSAGING`）」語境。玩家希望能像在網頁開啟「同場模式」一樣，為同一位角色綁定一組**獨立的 Telegram 或 WhatsApp 同場專用帳號**，享有外部通訊 App 的穩定收發與推播通知，同時保持角色原本的一般傳訊帳號不混淆。

目標：
- 允許同一角色在同一平台（Telegram／WhatsApp，擴及模型定義中的平台）分別綁定一組 `messaging`（一般傳訊）與一組 `stage`（同場互動）帳號，兩者各自擁有獨立憑證與聊天串。
- 透過同場帳號進來的對話自動以**同場互動語境**（`ChatSurface.WEB_STAGE`、完整 `*動作／神態／場景*` 描寫、不進 `busy-defer`、保留 `*...*` 輸出不拆氣泡）運作，且在歷史統一檢視中仍維持「同一位角色」記憶連貫。

---

## 2. Verified Codebase Baseline (at `7ab408e`)

經直接讀取程式確認下列關鍵事實（亦同步記錄於 [chat-turn.md](docs/atlas/flows/chat-turn.md)）：

1. **每角色每平台僅能一組帳號的雙重約束**：
   - Schema：[models.py](src/kokoro_link/infrastructure/persistence/models.py#L994-L998) 上 `MessagingAccountRow` 設有多欄位唯一鍵 `uq_messaging_accounts_platform_character = UNIQUE(platform, character_id)`，且檔頭註解已明言未來可直接放寬。
   - Service：[messaging_account_service.py](src/kokoro_link/application/services/messaging_account_service.py#L56-L60) 的 `create()` 先呼叫 `find_for_character(platform, character_id)` 擋下第二組同平台帳號；另已檢查全域唯一的憑證規則（Telegram `bot_token`、Discord `bot_token`、WhatsApp `(sidecar_url, session_id)`）。
   - WhatsApp 預設 `session_id`：[messaging_account_service.py](src/kokoro_link/application/services/messaging_account_service.py#L267-L273) `_default_whatsapp_session_id` 目前回傳 `character-<id>`，若同角色開第二組 WhatsApp（`stage`）會直接衝突，須依模式區分為 `character-<id>-stage`（僅 `stage` 加後綴，`messaging` 維持原名零破壞）。
2. **單一 Polling Owner 邊界已按 `account.id` 隔離**：
   - [telegram_polling_service.py](src/kokoro_link/application/services/telegram_polling_service.py#L186-L256) 以 `list_polling_candidates()` 掃描所有啟用帳號，透過 `_split_duplicate_bot_tokens` 阻擋共用 token 後，對每個 `account.id` 獨立搶鎖（`try_acquire_polling_lock`）與維護 `polling_offset`。同架構在 [whatsapp_gateway_service.py](src/kokoro_link/application/services/whatsapp_gateway_service.py) 亦以 `account.id` 搶 gateway lease。因此同一角色兩支不同 Telegram Bot（或兩組 WhatsApp session）可安全並存於單一 `connector` 進程。
3. **同場語境與 `*動作*` 輸出剝離點**：
   - Inbound：[messaging_dispatcher.py](src/kokoro_link/application/services/messaging_dispatcher.py#L239-L251) 目前無條件建立 `PresenceFrame.messaging(platform=...)`，並為首次聯繫建立 `Conversation(source=account.platform.value)`。
   - Prompt：[sections/dialogue.py](src/kokoro_link/infrastructure/prompt/sections/dialogue.py#L353-L442) 由 `_presence_frame_uses_texting_style(frame)` 控制——只要 `frame.surface is ChatSurface.WEB_STAGE` 且 `access_context != TEXT_MESSAGE_ONLY`，Prompt 自動切換為同場模式並允許 `*動作*`（[chat_service.py](src/kokoro_link/application/services/chat_service.py#L4152) 亦會略過 `busy-defer`）。
   - Outbound 剝離：`MessagingDispatcher._deliver_outbound` 經 [outbound_message_segments.py](src/kokoro_link/application/services/outbound_message_segments.py#L20-L57) 的 `segment_outbound_message` → `strip_action_narration`，**會直接刪除所有 `*...*` 動作描寫並依空行拆成多則短訊息**。同場通道必須繞過此剝離並保留完整段落（Telegram 僅在超過 4,096 字元安全上限時分段送出）。
4. **主動訊息（Proactive）與約定訊息路由風險**：
   - [eligible_binding.py](src/kokoro_link/application/services/proactive_delivery/eligible_binding.py#L97-L121) 的 `list_eligible_proactive_bindings` 會掃描該角色所有 `enabled` account 底下 `binding.enabled && binding.accepts_proactive` 的綁定並依 `updated_at desc` 排序。若不區分 `interaction_mode`，同場帳號一旦啟用主動推播，可能會劫持一般手機語氣的 proactive／promise 推播（反而在 Telegram 收到「你剛在手機發訊息給你」的錯位語氣）。
5. **跨通道統一歷史與 `CB0` 邊界**：
   - [chat_service.py](src/kokoro_link/application/services/chat_service.py#L6332-L6356) `_load_unified_recent_messages` 已跨所有 `Conversation.source` 合併記憶／最近對話。為同場外部對話標記 `source=f"{account.platform.value}_stage"`（如 `telegram_stage`、`whatsapp_stage`），可讓 `I-39` 網頁檢視與診斷清楚辨識來源，且自動納入統一對話視窗。
   - [registry.py](src/kokoro_link/application/dto/character_backup/registry.py#L650-L662) `CB0` 將 `messaging_accounts` 與 `channel_bindings` 歸為 `EXCLUDE_CROSS_OR_DEPLOYMENT`（`_B_LAYER`），因此新增欄位無須新增備份 DTO，但仍須維持 `models.py` 與 `CB0` test 全綠。

---

## 3. Agreed Scope & Explicit Non-Goals

### In Scope
1. **Schema & Additive Migration**：`messaging_accounts` 新增 `interaction_mode VARCHAR(24) NOT NULL DEFAULT 'messaging'`（可選 `'messaging' | 'stage'`，含 check/domain 驗證），將唯一鍵從 `(platform, character_id)` 換為 `uq_messaging_accounts_platform_character_mode(platform, character_id, interaction_mode)`（待 Q3 確認適用範圍）。
2. **Domain / DTO / Repository / Service**：
   - `MessagingInteractionMode` (`messaging` / `stage`) 值物件或常數。
   - `MessagingAccount` 實體、ORM mapping、`SAMessagingAccountRepository`、`InMemoryMessagingAccountRepository`、`MessagingAccountService`（含 `(platform, character_id, interaction_mode)` 查重與 WhatsApp stage `session_id` `-stage` 後綴）、REST DTO（建立／讀取／回應帶出 `interaction_mode`）。
3. **Inbound / Prompt / Outbound Co-Presence Semantics**：
   - `PresenceFrame.external_stage(platform=..., has_attachments=...)`：`surface=ChatSurface.WEB_STAGE`，`channel` 保留真實平台（`telegram` / `whatsapp` / `line` / `unknown`），`display_name` 標記「Telegram 同場」／「WhatsApp 同場」等，支援 `I-39` 與診斷。
   - `MessagingDispatcher`：若 `account.interaction_mode == "stage"`，建立 `PresenceFrame.external_stage(...)`，建立對話時帶入 `source=f"{account.platform.value}_stage"`，並對 outbound 採用保留 `*...*` 與段落結構的同場傳送 helper（尊重 Q1／Telegram 4,096 字上限切段）。
4. **Proactive & Follow-Up Isolation（依 Q2 定案）**：確保一般手機傳訊主動推播不會誤打進同場帳號（或依 Q2 設計專責規則）。
5. **Frontend 管理介面 & `I-39` 顯示標籤**：
   - `frontend/src/types/messaging.ts`、`frontend/src/utils/api/messaging.ts`、`frontend/src/components/ChannelBindingsPanel.vue` 新增帳號角色選擇（`一般通訊`／`同場互動`）與清單徽章提示。
   - `frontend/src/components/ChatPanel.vue`（或來源標籤對照）支援顯示 `Telegram（同場）`、`WhatsApp（同場）` 等 `*_stage` 來源名稱。

### Explicit Non-Goals
- 不改動單角色同平台同模式超過 1 組帳號（仍維持每角色每平台：最多 1 組 `messaging` + 1 組 `stage`）。
- 不修改 WhatsApp sidecar 外部容器本身（仍透過既有 `sidecar_url` + 獨立 `session_id`）。
- 不在未取得 owner 確認備份與 `alembic upgrade head` 前更動任何正式機資料庫或容器。

---

## 4. Immutable-Data & Safety Invariants

1. **Backward Compatibility**：所有既有 `messaging_accounts` 資料列以 `server_default="messaging"` 無痛升級，既有一般傳訊行為 byte-level 不變。
2. **Single Telegram Polling Owner**：每個啟用中的 Telegram account 維持獨立 `bot_token`（全域唯一不可重複）、獨立 `account_id` polling lease 與 `connector` 單進程擁有權；絕不在本地 Compose 或多台同時啟動輪詢。
3. **No Secret Exposure**：`MessagingAccountResponse` 持續僅輸出 `has_credentials`，不輸出 `bot_token` / `api_token`。
4. **Full Downgrade Path**：Alembic migration 必須提供完整 `downgrade()`（若尚無重複同角色同平台帳號時可還原 `uq_messaging_accounts_platform_character` 並刪除 `interaction_mode`）。
5. **Persona Disclosure Safety**：同場帳號仍完整遵守 `persona_safe_for_account(account)`（空 `allowed_sender_refs` 時同樣不洩漏或誤寫私人畫像）。

---

## 5. Locked Design Decisions (Q1, Q2, Q3 — Approved 2026-12-13)

Owner 已確認以下三個核心決策：

1. **Q1 — 同場帳號雙向原生斜體渲染與單則完整段落（Locked）**：
   - **Outbound（`stage` 帳號）**：完整保留 `*動作／場景描寫*` 與段落結構，以單則完整訊息送出（僅超過平台字元上限時依段落安全切塊；不做空行多氣泡拆段，不呼叫 `strip_action_narration()`）：
     - **Telegram**：跳脫 HTML 字元（`&`、`<`、`>`），獨立整行動作轉為 Telegram 原生引文框 `<blockquote><i>action</i></blockquote>`（因繁體中文字型在 Telegram 對純斜體無明顯傾斜），與台詞同行的行內動作轉為 `<i>（action）</i>`（不重複加括號）並以 `parse_mode="HTML"` 送出；若 Telegram 回應 HTTP 400 `can't parse entities` 解析失敗，自動移除標籤以純文字重試一次。另 `get_updates` 長輪詢 HTTP timeout 設為 `max(30s, timeout + 15s)` 且連續第 2 次傳輸失敗才寫入卡片 `polling_last_error`。
     - **WhatsApp**：將單行 `*action*` 轉為 WhatsApp 原生斜體 `_action_`（避免觸發 WhatsApp `*bold*`）。
     - **Discord**：保留正規 `*action*`（Discord 原生渲染 `*...*` 為斜體）。
     - **LINE**：保留 `*action*` 與完整段落純文字送出。
   - **DB 持久化規範**：Assistant 回覆寫入 DB 時一律保持正規 `*action*` 格式，確保網頁 `I-39` 統一時間軸斜體顯示一致。
   - **Inbound（玩家輸入斜體識別）**：
     - **Telegram (`telegram/parser.py`)**：解析 `message.entities` / `caption_entities` 中 `type == "italic"` 的範圍（嚴格以 Telegram Bot API UTF-16 code-unit offset 換算 Python 字元索引，正確處理 emoji surrogate pair），自動將尚未被 `*...*` 包住的斜體片段還原包裝為 `*...*`。
     - **WhatsApp (`stage` 帳號 dispatcher 正規化)**：將獨立的 WhatsApp 原生斜體 `_action_` 還原為 `*action*`（避開 URL 與 `foo_bar` 識別字）。
     - 玩家直接輸入 `*動作*`、`（動作）` 或自然文字亦維持原樣通過。

2. **Q2 — 主動訊息與約定提醒隔離：Option 1（Locked）**：
   - `proactive_delivery/eligible_binding.py::list_eligible_proactive_bindings` 嚴格略過 `account.is_stage`（`interaction_mode == "stage"`）帳號；同場通道不參與手機語氣的主動推播與排程約定外發，只在玩家於該通道發言時即時同場回應。
   - 前端 `ChannelBindingsPanel.vue` 對 `stage` 帳號隱藏／停用 `accepts_proactive` 切換並加註明確說明。

3. **Q3 — 支援「同場獨立通道」的平台範圍：Option 2（Locked）**：
   - 全平台（**Telegram、WhatsApp、LINE、Discord**）在後端 schema / API 與前端 `ChannelBindingsPanel.vue` 建立表單皆開放選擇 `interaction_mode`（`messaging` 一般通訊 vs `stage` 同場互動），每位角色於每個平台可同時擁有一組 `messaging` 與一組 `stage` 帳號。

---

## 6. Affected Components

| 層 | 檔案 | 預期改動 |
|---|---|---|
| Domain | `src/kokoro_link/domain/value_objects/presence_frame.py` | 擴充 `ChatChannel`（含 `WHATSAPP` 等完整通道識別）與 `PresenceFrame.external_stage(...)` |
| Domain | `src/kokoro_link/domain/entities/messaging_account.py` | 新增 `interaction_mode`（`messaging` / `stage`）與驗證 |
| Contracts | `src/kokoro_link/contracts/messaging.py` | `find_for_character(platform, character_id, *, interaction_mode="messaging")`（向後相容預設） |
| ORM & Alembic | `src/kokoro_link/infrastructure/persistence/models.py`、`alembic/versions/<rev>_messaging_account_interaction_mode.py` | 新增 `interaction_mode` 欄位、更換唯一鍵為 `(platform, character_id, interaction_mode)` |
| Persistence / Repo | `sa_messaging_account_mapping.py`、`sa_messaging_account_repository.py`、`in_memory_messaging_accounts.py` | 讀寫 `interaction_mode` 與三欄查詢 |
| Application | `messaging_account_service.py`、`outbound_message_segments.py`、`messaging_dispatcher.py`、`proactive_delivery/eligible_binding.py` | `create` 查重與 WhatsApp `-stage` session_id、stage outbound `*...*` 保留與 4096 切塊、stage `PresenceFrame` + `source`、proactive 隔離 |
| API / DTO | `src/kokoro_link/application/dto/messaging.py`、`src/kokoro_link/api/routes/messaging.py` | `CreateMessagingAccountRequest`／`MessagingAccountResponse` 支援 `interaction_mode`；I-39 `/conversations/latest` 若有來源過濾需相容 `*_stage` |
| Localization | `src/kokoro_link/data/locales/` / `fallback_texts.py` | 補齊 `presence.channel.*` 對 `同場` 的顯示字串（若需要） |
| Frontend | `frontend/src/types/messaging.ts`、`frontend/src/components/ChannelBindingsPanel.vue`、`ChatPanel.vue`（及 i18n） | 建立／管理頁面選擇 `一般通訊` vs `同場互動`、`stage` 徽章與來源標籤 |

---

## 7. Migration & Compatibility Plan

1. **Alembic parent**：現有庫與 repo head 皆為 `a2o9p3n10064`。
2. **Migration 步驟（待實作後部署時經 owner 授權執行）**：
   - 確認線上 `alembic_version == a2o9p3n10064`。
   - 執行 `yuralume-postgresql-backup.service` + `pg_restore --list` 驗證＋下載本機留存。
   - 單次執行受控 `alembic upgrade head`：`ADD COLUMN interaction_mode VARCHAR(24) NOT NULL DEFAULT 'messaging'` → `DROP CONSTRAINT uq_messaging_accounts_platform_character` → `ADD CONSTRAINT uq_messaging_accounts_platform_character_mode UNIQUE (platform, character_id, interaction_mode)`。
   - 既有現有帳號完全無資料遷移風險；若需 rollback，`downgrade()` 檢查／刪除多出之 `stage` 列（或在確認無衝突下還原舊 constraint）後移除 `interaction_mode`。

---

## 8. Test Cases

1. **Domain & Service**：`MessagingAccount` 與 `MessagingAccountService` 允許同角色同平台建立 1 組 `messaging` + 1 組 `stage`、阻擋第 2 組同模式帳號、持續阻擋重複 `bot_token`／WhatsApp `session_id`，且 WhatsApp `stage` 自動產生 `-stage` session_id。
2. **Persistence & Migration Roundtrip**：`SAMessagingAccountRepository` + SQLite Alembic `a2o9p3n10064` → `<new_rev>` upgrade／downgrade／re-upgrade roundtrip 與既有列預設 `'messaging'`。
3. **Dispatcher & Prompt Wiring**：
   - `stage` 帳號進線時建立 `PresenceFrame.external_stage(...)`（`surface == WEB_STAGE`）、`Conversation(source="<platform>_stage")`，且回覆 prompt 啟用同場 `*動作*` 指引並跳過 `busy-defer`。
   - Outbound 送出時完整保留 `*...*` 動作段落不剝離（並測試超過 4,096 字元安全切段）；`messaging` 帳號保持剝離與多氣泡拆段不變。
4. **Proactive Isolation & Polling Independence**：`list_eligible_proactive_bindings` 排除 `stage` 帳號（依 Q2）；兩組同角色 Telegram Bot 在 `TelegramPollingService` 各自搶鎖與推進 offset；`CB0` (`test_character_backup_registry.py`) 全數通過；24 張 prompt golden 不變。

---

## 9. Deployment Status & Ordered Implementation Checklist

**Deployment Status:** **Deployed and Verified (`76ff24c`, GH Actions `49083703664`, `alembic_version=c4p0s7ag10065`, Coolify 6/6 `running:healthy`).** Pending owner interactive playtest (admin login & binding a dedicated `stage` bot).

- [x] 1. Owner reviews `DEDICATED_COPRESENCE_CHANNEL_REFERENCE.md` and resolves Q1, Q2, Q3.
- [x] 2. Implement Domain / Contract / ORM / Alembic migration (`interaction_mode` + 3-col unique constraint) / SA & InMemory repositories.
- [x] 3. Implement `MessagingAccountService`, `PresenceFrame.external_stage`, stage-preserving outbound delivery (native italic input/output + HTTP 400 fallback), `MessagingDispatcher` routing, and proactive isolation (`eligible_binding.py`).
- [x] 4. Update API DTO/routes, frontend `ChannelBindingsPanel.vue` + i18n + `ChatBubble.vue` `*_stage` badges, and verify frontend build (`npm run build` / `vue-tsc -b`).
- [x] 5. Add unit & SQLite migration roundtrip tests (`tests/unit/test_dedicated_copresence_channel.py`); run targeted backend suites + `atlas_check.py` + `fork_delta_check.py`.
- [x] 6. Scoped commit (`76ff24c`), push, GHCR build (`49083703664`), **owner-confirmed DB backup (`pre-i40-76ff24c.dump`) + `alembic upgrade head` (`a2o9p3n10064` → `c4p0s7ag10065`)**, Coolify 4-role deploy, and production verification.
