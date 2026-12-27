# FORK_DELTA — 與官方版本的差異清冊

**建立：** 2026-11-21
**基線：** `upstream/main`（`Yuralume/yuralume-core`）
**當前分叉：** 171 個本地 commit、494 個檔案、+53,176 / −1,365 行

## 這份文件要解決什麼

這個 fork 在官方版本之上加了很多東西。下次官方更新時，需要回答兩個問題：

1. **官方這次改了什麼？** — `git log upstream/main..local/customizations` 反向看，
   或直接看 GitHub 的 release notes。
2. **我要不要溶合？** — 取決於官方是否已經做了同一件事（那就丟掉自己的）、
   還是做了衝突的設計（那就要手動合）。

本檔記錄**每一個 fork 獨有的功能**，讓第 2 題有依據，而不是每次重新考古。

它不是 changelog，不是設計文件，也不是 deployment runbook。功能的行為細節仍以
對應的 `*_REFERENCE.md` 與 `docs/atlas/` 為準。

## 怎麼用

```powershell
make fork-delta-check
```

會輸出：分叉規模、上游自 merge-base 以來的新 commit、**與 fork 重疊的檔案**
（= 衝突風險最高的地方），以及本檔所有路徑錨點是否仍然存在。

上游更新時的流程：

1. `git fetch upstream` — 只抓不改。
2. `make fork-delta-check` — 看 overlap 清單。
3. 對每個 overlap 檔案，在下表找到它屬於哪個 F-xx，讀「溶合判斷」欄。
4. 依 `AGENTS.md` 的規則 merge `main` 進 `local/customizations`，不要丟掉本地 commit
   來讓 diff 看起來乾淨。
5. merge 完成後更新本檔的「基線」與每個 F-xx 的 `Status`。

## 狀態用語

| 欄位值 | 意義 |
|---|---|
| `KEEP` | fork 獨有，官方沒有。繼續保留。 |
| `MERGE` | 官方有等價或更完整的實作時，手動合併並移除此列。 |
| `WATCH` | 官方可能正在做同一件事。每次上游更新都要重新判斷。 |
| `DROP-CANDIDATE` | 已經不需要，但先留著確認沒有依賴。 |

---

## 差異清冊

### F-01 — Prompt Studio / Prompt 自訂 / Playground

**類型：** feature
**狀態：** WATCH — 這是最可能被上游吸收的功能，也是本 fork 最大的自製區塊。

把 prompt 從硬編碼變成可管理資產：Admin 可覆寫、可存草稿、有唯讀的
playground 可預覽組裝結果。

| 層 | 檔案 |
|---|---|
| api | `src/kokoro_link/api/routes/prompt_customizations.py`、`src/kokoro_link/api/routes/prompt_playground.py` |
| application | `src/kokoro_link/application/services/prompt_customization_service.py`、`src/kokoro_link/application/services/prompt_playground_service.py` |
| infrastructure | `src/kokoro_link/infrastructure/prompt/`、`src/kokoro_link/data/prompts/` |
| frontend | `frontend/src/utils/api/promptCustomizations.ts`、`frontend/src/utils/api/promptPlayground.ts`、`frontend/src/pages/admin/PromptCustomizationsAdminPage.vue`、`frontend/src/components/PromptCustomizationSetting.vue` |

**相關 reference：** `PROMPT_CUSTOMIZATION_IMPLEMENTATION_REFERENCE.md`、
`PROMPT_PLAYGROUND_IMPLEMENTATION_REFERENCE.md`

**溶合判斷：**
- 若上游推出 prompt 管理功能 → 優先評估改用上游的，本 fork 的差異可能只在
  「草稿 / 發布」語意與 role-aware 模板。
- `src/kokoro_link/data/prompts/` 下的 `*_style.txt` 是 fork 特有的附加檔。
  上游若改動同名檔案，會是實質衝突。
- **注意：** 這個功能動了 `prompt/sections/` 與 prompt golden snapshots
  （`tests/unit/prompt_golden/`，21 個檔案）。上游改 prompt 就一定衝突。

---

### F-02 — 診斷匯出與可觀測性

**類型：** feature
**狀態：** WATCH

把診斷從單一服務擴展到多服務：分層匯出控制、時間範圍、持久化 log、
token 計數保留、heartbeat schema、build metadata 內嵌、檔名唯一化。

| 層 | 檔案 |
|---|---|
| api | `src/kokoro_link/api/routes/observability.py` |
| contracts | `src/kokoro_link/contracts/observability.py` |
| infrastructure | `src/kokoro_link/infrastructure/observability/` 下：`diagnostic_buffer.py`、`persistent_diagnostics.py`、`diagnostic_export_sources.py`、`diagnostic_sources.py`、`runtime_diagnostics.py`、`turn_recorder.py`（同目錄） |
| frontend | `frontend/src/utils/api/observability.ts`、`frontend/src/pages/admin/ObservabilityAdminPage.vue` |

**相關 reference：** `DIAGNOSTIC_COMPLETENESS_IMPLEMENTATION_REFERENCE.md`

**溶合判斷：**
- 上游若重做 observability，這整塊要重評。`src/kokoro_link/api/routes/observability.py`
  是 90 天內單檔最熱（16 次），雙方都在動的機率最高。
- 診斷格式若改變，`scripts/` 下的 rehearsal 工具要同步。

---

### F-03 — Durable chat / 同場聊天可恢復性

**類型：** feature + schema
**狀態：** WATCH

把同場聊天做成可跨裝置恢復：`client_message_id` 冪等、turn effect 記錄、
recovery state 前端呈現、runtime role cutover。

| 層 | 檔案 |
|---|---|
| domain | `src/kokoro_link/domain/entities/durable_chat_command.py` |
| contracts | `src/kokoro_link/contracts/durable_chat_commands.py`、`durable_chat_effects.py`、`durable_chat_execution.py` |
| application | `src/kokoro_link/application/services/durable_chat_executor.py`、`durable_chat_handler.py`、`durable_chat_turn.py` |
| persistence | `src/kokoro_link/infrastructure/persistence/sa_durable_chat_commands.py`、`sa_durable_chat_effects.py` |
| frontend | `frontend/src/utils/durableChatClient.ts` |

**相關 reference：** `SAME_SPACE_DURABLE_CHAT_IMPLEMENTATION_REFERENCE.md`

**溶合判斷：**
- **這是 schema 層的改動，溶合成本最高。** 有 migration、有 unique index
  （`uq_chat_turn_commands_owner_client_message`、
  `uq_chat_turn_commands_active_conversation`、`uq_chat_turn_effects_*`）。
- 上游若推出自己的 durable chat，兩邊的 schema 幾乎不可能自動合併，需要人工設計。
- **遷移前必須備份。** 見 `AGENTS.md` §Safety Checks。

---

### F-04 — Commitment reconciliation（承諾同步）

**類型：** feature + schema
**狀態：** WATCH

跨 projection（排程、story arc、goals、pending follow-up）同步承諾身分，
讓同一件事在不同投影裡是同一個 commitment。

| 層 | 檔案 |
|---|---|
| domain | `src/kokoro_link/domain/entities/pending_follow_up.py`、`src/kokoro_link/domain/entities/story_arc.py` |
| application | `src/kokoro_link/application/services/schedule_service.py`、`story_arc_service.py` |
| infrastructure | `src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt` |
| tools | `tools/legacy_commitment_repair_live.sql` |

**相關 reference：** `COMMITMENT_RECONCILIATION_IMPLEMENTATION_REFERENCE.md`

**溶合判斷：**
- `AGENTS.md` 明訂這份 reference 是該行為的唯一權威，改動前必須先讀。
- **migration 存在但尚未在生產執行** — 狀態見 reference 的 Status 段。
- 上游若改 post-turn 契約或 schedule 語意，這裡必衝。

---

### F-05 — 玩家性別／代名詞／persona 閘門（I-09）

**類型：** feature
**狀態：** WATCH

玩家可設定代名詞；角色學習玩家性別但需引用證據才能改稱呼；
persona 衍生的改名受閘門控制。

| 層 | 檔案 |
|---|---|
| domain | `src/kokoro_link/domain/entities/operator_profile.py`、`src/kokoro_link/domain/entities/operator_address_preference.py` |
| application | `src/kokoro_link/application/services/address_preference_observer_service.py`、`src/kokoro_link/application/services/operator_persona_projection_service.py`、`src/kokoro_link/application/services/operator_persona_service.py` |
| infrastructure | `src/kokoro_link/infrastructure/persona/llm_extractor.py`、`src/kokoro_link/infrastructure/persona/llm_consolidator.py`、`src/kokoro_link/data/prompts/persona/extractor.txt` |
| frontend | `frontend/src/components/PersonalSettingsSection.vue` |

**相關 reference：** `GENDER_AND_ADDRESS_SEPARATION_IMPLEMENTATION_REFERENCE.md`、
`PLAYER_IDENTITY_AND_SETTINGS_PLACEMENT_REFERENCE.md`

**溶合判斷：**
- 部分已發布（`PLAYER_IDENTITY_AND_SETTINGS_PLACEMENT` 於 2026-10-24 發布）。
- `GENDER_AND_ADDRESS_SEPARATION` 的清單 1–12 完成但**未 commit／未部署** —
  確認是否已隨其他 commit 落地。
- 上游若改 operator profile schema 或 persona 流程，這裡會衝突。

---

### F-06 — 角色影片預覽與影片參數

**類型：** feature
**狀態：** WATCH

影片生成預覽、可設定的影片參數、profile registry、多家 provider。

| 層 | 檔案 |
|---|---|
| contracts | `src/kokoro_link/contracts/video_profile.py`、`async_video_job.py` |
| infrastructure | `src/kokoro_link/infrastructure/video/profile_registry.py`、`src/kokoro_link/infrastructure/video/elevenlabs_video_provider.py`、`src/kokoro_link/infrastructure/video/openai_compatible_provider.py`；另 `src/kokoro_link/bootstrap/video_profiles.py` |
| application | `src/kokoro_link/application/services/video_storyboard_service.py` |
| frontend | `frontend/src/utils/api/videoPreview.ts` |
| 設定檔 | `video-profiles.json`、`image-profiles.json` |

**相關 reference：** `CHARACTER_VIDEO_PREVIEW_REFERENCE.md`、
`VIDEO_PROVIDER_GENERATION_TEST_REFERENCE.md`

**溶合判斷：**
- 設定檔（`video-profiles.json`、`image-profiles.json`）是部署資料，
  不是程式碼。上游若改 schema，本地的 profile 定義要手動遷移。

---

### F-07 — 頻道 allowlist 警告

**類型：** fix
**狀態：** KEEP

Telegram 綁定帳號的 allowlist 狀態在收合卡片上也顯示警告。
起因：2026-08 的 migration 掉了 allowlist，導致 persona 被靜默扣留兩個月，
而收合卡片只顯示「啟用 + 最近連線」，看起來一切正常。

| 層 | 檔案 |
|---|---|
| frontend | `frontend/src/utils/allowlistWarning.ts`、`frontend/src/components/` 相關帳號卡片 |

**溶合判斷：**
- 這是 UI 層的小修正，上游若重做頻道管理頁面，直接重寫即可。
- 但要保留**語意**：allowlist 未設定時必須可見，不能只放在展開區。

---

### F-08 — 同場聊天節奏、時間錨點、訊息時間戳

**類型：** feature + prompt
**狀態：** WATCH

每行對話加時間錨點、同場扮演節奏控制、前端顯示訊息時間戳。

| 層 | 檔案 |
|---|---|
| infrastructure | `src/kokoro_link/infrastructure/prompt/`（時間錨點相關）、`src/kokoro_link/data/prompts/chat/instructions_footer.txt`、`instructions_footer_style.txt` |
| frontend | `frontend/src/components/ChatPanel.vue` |

**相關 reference：** `SAME_SPACE_DETAIL_GUIDANCE_REFERENCE.md`

**溶合判斷：** 純 prompt 與前端改動，衝突好解，但會影響 prompt golden snapshots。

---

### F-09 — Prompt 中的私密 NPC 同伴

**類型：** feature + prompt
**狀態：** WATCH

把私有的 NPC 同伴名冊帶進聊天 prompt。

| 層 | 檔案 |
|---|---|
| infrastructure | `src/kokoro_link/infrastructure/prompt/`（`peer_roster` / `companion_roster` section） |
| domain | `src/kokoro_link/domain/entities/character_peer_profile.py` |

**溶合判斷：** 若上游有自己的 peer 名冊設計，兩者要二選一，不要並存。

---

### F-10 — AIRP：誠實邊界與承諾一致性

**類型：** fix + prompt
**狀態：** WATCH

角色不得在虛構中做出系統無法兌現的承諾；對外聲明的一致性稽核。

| 層 | 檔案 |
|---|---|
| infrastructure | `src/kokoro_link/infrastructure/prompt/outcome_claim_honesty.py`、`src/kokoro_link/data/prompts/shared/role_boundary.txt`（原重複 `honesty_discipline` 段於 F-23／I-37 Phase A 移除） |
| application | `src/kokoro_link/application/services/`（outcome audit 相關） |

**相關 reference：** `docs/archive/AIRP_HONESTY_BOUNDARY_REFERENCE.md`（已歸檔）、
`PROACTIVE_AUDIT_RECORDING_FIX_REFERENCE.md`

**溶合判斷：**
- `feat: limit outcome audits to image delivery` 這個 commit 縮小了稽核範圍，
  上游若擴大回來要確認是不是刻意的。

---

### F-11 — 基礎 image 與依賴 pin

**類型：** chore / infra
**狀態：** KEEP

`Node` base image 固定在 22.23.4（2026-10 安全更新）。

| 檔案 | `frontend/` 或 `docker/` 下的 Dockerfile |
|---|---|

**溶合判斷：**
- 上游若也 pin 到相同版本 → 直接採用上游的，移除此列。
- 上游若 pin 到不同版本 → 比較安全公告，不要盲目跟隨。

---

### F-12 — 文件與流程（本地特有）

**類型：** docs
**狀態：** KEEP

本 fork 特有的文件體系，上游沒有：

| 檔案 | 用途 |
|---|---|
| `AGENTS.md` | 開發與部署規則（含 OVHcloud/Coolify、PowerShell 環境） |
| `CLAUDE.md` | Claude 專屬慣例 |
| `GEMINI.md` | Antigravity 專屬慣例（只補充，不重述 `AGENTS.md`） |
| `.agents/agents/` | Antigravity subagent 定義（`scanner`、`implementer`，移植自 machine-local `.claude/agents/`） |
| `LOCAL_CUSTOMIZATION_WORKFLOW.md` | 本地客製流程 |
| `FEATURE_MANUAL.md` | 操作者與玩家面向的功能說明 |
| `IDEAS_BACKLOG.md` | 想法待辦 |
| `PENDING_FIXES.md` | 已驗證缺陷待修 |
| `FORK_DELTA.md` | 本檔 |
| `docs/atlas/` | 架構圖譜 |
| `.codex-round.md` | 執行 checkpoint |
| `待修.md` | 早期 compaction workaround 文件（歷史性） |

**溶合判斷：** 上游若也有 `AGENTS.md`，merge 時要逐段合，不要整檔覆蓋。

---

### F-13 — 前端玩家身分與設定位置（I-09 相關）

**類型：** feature
**狀態：** KEEP（已發布）

| 檔案 | `frontend/src/components/PersonalSettingsSection.vue`、`PlayerGuideModal.vue` |
|---|---|

已於 2026-10-24 發布（`32090f1`、`968a1bd`）。

---

### F-14 — NSFW 模式的寫作方向（`intimacy_directive`、界線變體、記憶親密度）

**類型：** feature
**狀態：** KEEP（已發布 2026-11-21，`055580b`）

上游的 NSFW mode 只換路由與資料流（模型、圖片 profile、tolerance），
system prompt 與 NORMAL 逐位元組相同。本 fork 讓它同時切換**寫作方向**：

| 項目 | 位置 |
|---|---|
| `intimacy_directive` 區塊（只在 `content_mode == "nsfw"` 渲染，`turn_register` 之後） | `src/kokoro_link/infrastructure/prompt/sections/intimacy.py`、`src/kokoro_link/infrastructure/prompt/sections/order.py` |
| `content_mode` 傳入 prompt context（`RailsContext`） | `src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py`、`src/kokoro_link/application/services/chat_service.py` |
| 「互動界線」NSFW 變體 | `src/kokoro_link/infrastructure/prompt/sections/state.py` |
| 事後記憶：保留已發生的親密程度（仍 born-safe） | `src/kokoro_link/infrastructure/post_turn/llm_processor.py` |

**相關 reference：** `NSFW_INTIMACY_DIRECTION_REFERENCE.md`

**溶合判斷：**
- 上游若開始在 prompt 裡處理 NSFW（例如 prompt 層的尺度開關），優先評估
  改用上游的接法，本 fork 保留的差異應只剩文字取向。
- NORMAL 輸出逐位元組不變，由 prompt golden 的孿生案例
  （`nsfw_intimacy_directive` ↔ `normal_boundary_variant`）把關。
- `chat_service.py` 與 `prompt_golden/snapshots/` 都在下方「衝突熱區」，
  merge 時預期衝突。

### F-15 — NSFW 路由分流（結構性任務不跟隨 NSFW target）

**類型：** feature
**狀態：** WATCH（`6da0c57`，2026-11-22 已部署）

上游的 NSFW mode 只要開啟，任何 `feature_key` 都無條件改走 NSFW target。
本 fork 讓「不吃對話原文」的結構性任務留在正常路由：排程規劃、劇情弧
規劃／改編／季度判斷／重試判讀／完成記憶、動態貼文撰寫／留言回覆、
記憶合併、目標審核（共 11 個 key）。未列入的 feature（含日後新增）一律
仍走 target，fail-closed。

同時修正一個安全前提：原本只要 `content_mode` 是 NSFW，tolerance 就回
`community` 而不論 provider。分流後被 cut-out 的任務可能落到 frontier
provider，因此改用 `content_tolerance_for_route`——只有**真的**走了 NSFW
target 才給 community，否則由實際 provider 決定，露骨原文仍會清洗。

| 項目 | 位置 |
|---|---|
| `content_tolerance_for_route`（舊 helper 簽名與行為不變） | `src/kokoro_link/domain/value_objects/content_flow.py` |
| `structural_features` 欄位與解析／寫入 | `src/kokoro_link/application/services/nsfw_mode.py`（`NsfwModeTarget`） |
| `_nsfw_target_for` 單一判斷點（四個分支） | `src/kokoro_link/application/services/active_llm_provider.py` |
| 回合 tolerance 由實際 provider 決定 | `src/kokoro_link/application/services/chat_service.py` |
| API 欄位（未帶＝保留原值、`[]`＝清空） | `src/kokoro_link/api/routes/nsfw_mode.py` |
| Admin 勾選清單 +「套用建議組合」 | `frontend/src/components/NsfwStructuralFeaturesFields.vue`、`frontend/src/utils/nsfwStructuralFeatures.ts` |

**相關 reference：** `NSFW_ROUTING_CARVE_OUT_REFERENCE.md`

**溶合判斷：**
- 上游若自行加上 feature 分類或「安全 feature」清單，優先評估改用上游的
  分類方式，本 fork 保留的差異應只剩 allowlist 內容。
- 灰區 feature（翻譯、場景寫作、改寫、判讀類、圖片／影片生成）刻意不在
  allowlist 內，需以 diagnostic export 實測輸入後再逐個加入。
- `src/kokoro_link/application/services/active_llm_provider.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/nsfw_mode.py` 都在衝突熱區。

---

## 衝突熱區

以下檔案同時是「fork 改過」與「最可能被上游改」。merge 時優先看這些。

| 檔案 | 為什麼危險 |
|---|---|
| `src/kokoro_link/bootstrap/container.py` | 7,112 行，每個新服務都要改；90 天內 14 次 |
| `src/kokoro_link/infrastructure/persistence/models.py` | 4,104 行，無專屬測試 |
| `src/kokoro_link/api/app.py` | 路由註冊集中一處，90 天內 13 次 |
| `src/kokoro_link/application/services/chat_service.py` | 10,000 行，90 天內 15 次 |
| `src/kokoro_link/api/routes/observability.py` | 90 天內 16 次，單檔最熱 |
| `tests/unit/prompt_golden/snapshots/` | byte-identical 快照，prompt 一變就全紅 |
| `src/kokoro_link/data/prompts/` | fork 有大量 `*_style.txt` 附加檔 |

## 維護規則

- 新增 fork 獨有功能 → 在本檔加一列 `F-xx`，寫明類型、狀態、檔案、溶合判斷。
- 上游吸收某功能 → 把該列狀態改 `MERGE`，合併完成後刪除該列。
- 每次上游 merge 後 → 更新本檔頂部的「基線」與 commit 數。
- 本檔的路徑錨點由 `make fork-delta-check` 驗證；失效路徑會報錯。
- 不要在本檔寫 secrets、聊天內容或資料庫資料列。

### F-16 — 互動中不被行程打斷（ongoing-interaction hold，I-21 第一期）

**類型：** feature
**狀態：** WATCH（第一期 `2aa978a`、第二期 `a37af30`＋`53ab447`，2026-11-22 已部署）

由最近一次來回對話的時間戳推導一個會自動過期（15 分鐘）的「互動中」狀態，
不落庫、不讀訊息文字。三個效果：同場回合不再進忙碌延後；文字介面把「對話
狀態」事實句交給忙碌判斷器；行程 prompt 段在互動期間不把互動開始之後才輪到的
活動寫成「正在做」（含拿掉同場指引的私密時段一點）。不寫行程、不改 post-turn。

| 項目 | 位置 |
|---|---|
| 推導函式與常數 | `src/kokoro_link/application/services/ongoing_interaction.py` |
| 值物件與「行程讓位」判斷 | `src/kokoro_link/domain/value_objects/ongoing_interaction.py` |
| 同場短路、判斷器參數、串流／非串流接線 | `src/kokoro_link/application/services/chat_service.py` |
| 判斷器 port／adapter／template | `src/kokoro_link/contracts/busy_reply_decider.py`、`src/kokoro_link/infrastructure/busy/llm_decider.py`、`src/kokoro_link/data/prompts/busy/decider.txt` |
| 行程段情況一／二與同場指引 | `src/kokoro_link/infrastructure/prompt/sections/schedule.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py` |
| 唯讀時刻查詢 | `src/kokoro_link/application/services/schedule_service.py`（`resolve_activity_at`） |
| 第二期 Part B：共同活動一行（`_is_confirmed_shared_with_operator`） | `src/kokoro_link/infrastructure/prompt/sections/schedule.py` |
| 第二期 Part A：跨越行程邊界時 post-turn 寫回（`_derive_boundary_crossing`、`_locate_turn_messages`、`BoundaryCrossing`、`boundary_crossing` 參數、區塊渲染與模板佔位） | `src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/domain/value_objects/ongoing_interaction.py`、`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt` |
| 第二期 Part C：行程表「和你一起」標記 | `frontend/src/utils/scheduleParticipants.ts`、`frontend/src/components/SchedulePanel.vue`、`frontend/src/components/PlayerScheduleCard.vue`、三個 locale 的 `schedulePanel.participants.withYou` |

**第二期 Part B（已部署）：** 當前活動帶 `operator_confirmed_shared` 時，行程段在「忙碌程度」之後加一行（互動中／不在互動中兩種措辭）；只看結構化角色，不寫任何資料。

**第二期 Part A、Part C（source 已實作，未 commit、未部署）：** `_do_post_turn` 以回合自己的時刻（assistant 訊息 `created_at`）重新推導「互動跨越行程邊界」，成立時 post-turn prompt 多一個區塊並放寬 `schedule_adjustments` 的觸發規則，讓模型決定新增共同活動／延後或移除原定活動；不成立時 prompt 逐字不變。不動 `apply_adjustments`、`_resolve_overlaps`、記憶化、job payload、persistence。Part C 只改前端顯示，API 本來就輸出 `role`。

**相關 reference：** `ONGOING_INTERACTION_HOLD_REFERENCE.md`、`ONGOING_INTERACTION_WRITEBACK_REFERENCE.md`

**溶合判斷：** 上游若自行處理互動中的行程切換，優先採用上游；`chat_service.py`
與 prompt sections 在衝突熱區，merge 時預期衝突。

### F-17 — 約定訊息跟上對話（I-19）

**類型：** feature
**狀態：** WATCH（`106bf4e`，2026-11-22 已部署）

post-turn 看得到角色未發的約定並可輸出 `promise_updates`（已履行／取消／改期）；
約定到期時若對話正在進行，dispatcher 不放行，改由聊天 prompt 的 `due_promises`
段讓角色在回覆裡接上，或在對話結束後補發；post-turn 的 `remove` 可指向未來日子
的活動。無 migration、無新欄位。上游合併時的衝突點：`processor.txt` 的
`${promise_section}` 佔位與 `schedule_adjustments` 規則文字、`SECTION_ORDER`、
`_release_scheduled_promise`。

| 項目 | 位置 |
|---|---|
| post-turn contract（`OpenPromise`、`PromiseUpdate`、`open_promises` 參數） | `src/kokoro_link/contracts/post_turn.py` |
| 約定區塊、`promise_updates` 解析、未來日子 `remove` | `src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt` |
| 套用、到期約定讀取、journal 快照 | `src/kokoro_link/application/services/chat_service.py` |
| 對話中不放行、補發組稿輸入 | `src/kokoro_link/application/services/pending_follow_up_dispatcher.py`、`src/kokoro_link/application/services/ongoing_interaction.py` |
| 組稿 contract 與 prompt | `src/kokoro_link/contracts/scheduled_promise_composer.py`、`src/kokoro_link/infrastructure/busy/llm_scheduled_promise_composer.py` |
| 聊天 prompt 的 `due_promises` 段 | `src/kokoro_link/contracts/prompt.py`、`src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/infrastructure/prompt/sections/schedule.py`、`src/kokoro_link/infrastructure/prompt/sections/order.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py` |
| 回合復原 | `src/kokoro_link/application/services/turn_undo/steps/pending_follow_ups.py` |
| 「在對話中履行」標記 | `src/kokoro_link/domain/entities/pending_follow_up.py` |

**相關 reference：** `PROMISE_DURING_CONVERSATION_REFERENCE.md`

### F-18 — 撒嬌爭執的辨識（relationship_mode，PF-13）

**類型：** feature
**狀態：** WIP（source 完成，未部署）

每輪聊天在組 prompt 之前會多一次輕量剖析，判斷玩家這一輪是
`neutral` / `affectionate_conflict`（表演性的不滿、撒嬌、關係測試）/
`genuine_conflict`（真實受傷）。剖析器現在同時收到**原始**近期對話
（最多 10 則）與既有的最新訊息，因為單看最後一則常常沒有語氣訊號。
判成 `affectionate_conflict` 且信心 ≥ 0.5 時，語域增量換成
`chat/register_guidance_retain`（陪演、挽留、不准跳出戲框），不再注入
warm／neutral 增量；其餘模式行為不變。

無 migration、無新資料表；剖析失敗或信心不足時落回原本行為。
上游合併時的衝突點：`src/kokoro_link/contracts/register_profile.py` 的欄位、
`src/kokoro_link/data/prompts/register/profiler.txt` 的模式判準、
`src/kokoro_link/infrastructure/prompt/register_blocks.py`
的模板選擇、`chat_service.py::_load_register_profile` 的參數。

| 項目 | 位置 |
|---|---|
| 契約欄位與正規化 | `src/kokoro_link/contracts/register_profile.py` |
| 剖析器 prompt | `src/kokoro_link/data/prompts/register/profiler.txt` |
| 剖析器實作與近期對話渲染 | `src/kokoro_link/infrastructure/register/llm_register_profiler.py` |
| 模板選擇 | `src/kokoro_link/infrastructure/prompt/register_blocks.py` |
| 挽留模板 | `src/kokoro_link/data/prompts/chat/register_guidance_retain.txt` |
| 「不准跳出戲框」footer | `src/kokoro_link/data/prompts/chat/instructions_footer.txt` |
| 呼叫端接線 | `src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/chat_turn_aux.py` |

**相關 reference：** `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md`

### F-19 — 玩家說「不要聯絡」時，角色不消失（PF-16）

**類型：** feature / behavior
**狀態：** WIP（source 完成、migration 未部署）

口頭上的「我要拉黑你」「不要再聯絡」「給我空間」一律當成情緒與試探，
真正的停止只有玩家關掉主動訊息開關。角色可以受傷、賭氣、短暫冷處理，
但沉默有上限，且上限由玩家設定（預設 6 小時）。判斷層從「可否決」降級為
「提建議」：只有產品安全紅線（`hold_reason=safety`）可以否決已到期的
聯絡欠帳；時機、沒有動機、重複都只是建議。每日額度用完時，預設留下一筆
待回覆（下一個合適時段再送，玩家先開口即作廢），並把安靜時段接成玩家的
設定。§14.4 的關係衝突姿態也一併開放：`conflict_response_style`
（`auto` / `soothe` / `assertive` / `cool`），角色卡可帶預設，聊天與主動
兩層 prompt 都讀；四種姿態都不能永久退場。

有 migrations（`characters.proactive_pursuit_strength` /
`proactive_max_silence_hours` / `proactive_carry_over_enabled` /
`conflict_response_style`，`p16c0n7act10062` 與 `p16c0n7act10063`），部署前
必須先做資料庫備份並取得 owner 確認。上游合併時的衝突點：
`src/kokoro_link/application/services/proactive_dispatcher.py` 的 gate/skip 段、
`src/kokoro_link/data/prompts/proactive/intention_judge.txt`、
`src/kokoro_link/data/prompts/post_turn/processor.txt`、
`src/kokoro_link/data/prompts/chat/instructions_footer.txt`、
`src/kokoro_link/infrastructure/prompt/register_blocks.py`、
`src/kokoro_link/domain/entities/character.py`、
`src/kokoro_link/infrastructure/persistence/models.py` 與 migration head。

| 項目 | 位置 |
|---|---|
| 產品原則與設計稿 | `CHARACTER_CONTACT_BOUNDARY_POLICY_REFERENCE.md` |
| 欠帳計算 | `src/kokoro_link/application/services/proactive_contact_debt.py` |
| dispatcher（欠帳、待回覆、訊號年齡） | `src/kokoro_link/application/services/proactive_dispatcher.py` |
| 判斷層 prompt 與解析 | `src/kokoro_link/data/prompts/proactive/intention_judge.txt`、`src/kokoro_link/infrastructure/proactive/llm_intention_judge.py` |
| 組稿低壓指令 | `src/kokoro_link/data/prompts/proactive/decider_instructions.txt`、`src/kokoro_link/infrastructure/proactive/llm_decider.py` |
| 角色欄位與 migration | `src/kokoro_link/domain/entities/character.py`、`alembic/versions/p16c0n7act10062_contact_policy.py` |
| 玩家 UI | `frontend/src/components/ProactiveMessageSetting.vue` |

---

### F-20 — ComfyUI Workflow（自架）通用生圖 Provider

**類型：** feature
**狀態：** KEEP

在管理後台 Provider 設定新增通用的 `comfyui_workflow`（顯示名稱 `ComfyUI Workflow（自架）`）圖片 Provider，將 Workflow JSON 與欄位綁定（Bindings）直接內建於 Yuralume，無需玩家在本機另架外部 Custom Media Gateway。支援任意 ComfyUI API Workflow（Qwen-Image-2.1、FLUX、Minimax H3、SDXL 等）、文生圖與圖生圖參考圖上傳（`/upload/image`＋未使用 `LoadImage` 節點剪枝）、靜態與動態角色 LoRA（`LoraLoader`／`LoraLoaderModelOnly`）、`Authorization: Bearer` 與自訂加密 Header、`/history/{id}` → `/api/jobs/{id}` 自動切換與 `429` 重試。零 DB migration。

| 層 | 檔案 |
|---|---|
| contracts | `src/kokoro_link/contracts/image_profile.py` |
| infrastructure | `src/kokoro_link/infrastructure/tools/comfyui/client.py`、`src/kokoro_link/infrastructure/tools/comfyui/workflow_runner.py`、`src/kokoro_link/infrastructure/tools/comfyui/workflow_generator.py`、`src/kokoro_link/infrastructure/image/profile_registry.py` |
| provider settings | `src/kokoro_link/infrastructure/provider_settings/catalog.py`、`src/kokoro_link/infrastructure/provider_settings/adapter_builders.py`、`src/kokoro_link/infrastructure/provider_settings/runtime_sync.py`、`src/kokoro_link/infrastructure/provider_settings/live_probe.py` |
| api / bootstrap | `src/kokoro_link/api/routes/system.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend | `frontend/src/pages/admin/ProviderSettingsAdminPage.vue`、`frontend/src/components/ImageProfilesPicker.vue`、`frontend/src/utils/api/providerSettings.ts` |

**相關 reference：** `COMFYUI_WORKFLOW_PROVIDER_IMPLEMENTATION_REFERENCE.md`

---

### F-21 — `world_awareness_enabled` 閘門擴展至日曆與天氣（I-36）

**類型：** feature / behavior
**狀態：** KEEP

將原本僅控制新聞／世界事件的 `character.world_awareness_enabled` 閘門擴展覆蓋聊天回合的日曆與天氣注入（`ChatService._describe_calendar`、`_describe_weather`），以及角色生活脈絡的環境資訊（`CharacterLifeContextBuilder._ambient_lines`）。關閉時回傳空值，使奇幻／異世界或手動關閉該旗標的角色不再收到現實天氣與公眾假期；零 DB migration。

| 層 | 檔案 |
|---|---|
| application | `src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/character_life_context.py` |
| tests | `tests/unit/test_world_awareness_calendar_weather_gate.py`、`tests/unit/test_character_life_context.py` |

**相關 reference：** `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md`

---

### F-22 — 網頁版跨通道統一歷史檢視（I-39）

**類型：** feature
**狀態：** KEEP

讓網頁聊天面板整合顯示來自 `web`、`telegram`、`whatsapp`、`line`、`discord` 的統一時間線：在 `GET /api/v1/characters/{character_id}/conversations/latest` 新增向後相容的 `unified=true` 與 `before_cursor`（`(created_at, id)` keyset 游標），於 UI 讀取層對 10 分鐘扇出主動訊息做偏好 `web` 複本的展示去重，並保持 `id` 鎖定 `web` 對話（純外部通道角色時為 `null`）；前端加入外部通道來源標籤、分頁切回靜默刷新、手動刷新按鈕與「尾端為外部訊息時阻擋網頁撤回」防護。零 DB migration。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/services/mirrored_message_dedup.py`、`src/kokoro_link/contracts/repositories.py` |
| infrastructure / persistence | `src/kokoro_link/infrastructure/persistence/sa_conversation_repository.py`、`src/kokoro_link/infrastructure/repositories/in_memory_conversations.py` |
| application / api | `src/kokoro_link/application/dto/chat.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/api/routes/chat.py` |
| frontend | `frontend/src/types/chat.ts`、`frontend/src/utils/api/chat.ts`、`frontend/src/utils/chatHistoryScroll.ts`、`frontend/src/components/ChatBubble.vue`、`frontend/src/components/ChatPanel.vue`、`frontend/src/pages/StagePage.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts` |
| tests | `tests/unit/test_unified_channel_history.py`、`frontend/tests/unifiedChannelHistory.test.ts` |

**相關 reference：** `WEB_UNIFIED_CHANNEL_HISTORY_REFERENCE.md`

---

### F-23 — Chat Prompt 去重、參照修復與 Footer 結構化（I-37 Phase A）

**類型：** prompt / refactor
**狀態：** KEEP

清理並去重聊天 prompt 結構（零 DB migration、未改動線材傳輸）：移除與 `src/kokoro_link/data/prompts/shared/role_boundary.txt` 重複的 `honesty_discipline` section（`SECTION_ORDER` 由 65 減為 64）、合併 `src/kokoro_link/data/prompts/chat/instructions_footer.txt` 重複的留人／不准跳出戲框段落並將長牆規則分點結構化、合併 `character_state` 與 `state_behavior` 相鄰重複的 `0–100` 數值、修復 4 處失效方位參照、移除 `Schedule` 死碼參數 `suppress_location` 並於無行程時略過 `upcoming_days` 提示、以及移除 `PromptSectionContext` 重複的頂層 `turn_register_profile` 槽位。

| 層 | 檔案 |
|---|---|
| data/prompts | `src/kokoro_link/data/prompts/chat/instructions_footer.txt`、`src/kokoro_link/data/prompts/chat/register_guidance_base.txt`、`src/kokoro_link/data/prompts/shared/role_boundary.txt` |
| infrastructure | `src/kokoro_link/infrastructure/prompt/sections/order.py`、`src/kokoro_link/infrastructure/prompt/sections/state.py`、`src/kokoro_link/infrastructure/prompt/sections/schedule.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py` |
| tests | `tests/unit/test_prompt_phase_a_cleanup.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md`

---

### F-24 — Prompt 前綴重分層與 `system_prompt` 線材快取邊界（I-37 Phase B）

**類型：** prompt / llm
**狀態：** KEEP

將聊天 prompt 依實際變動頻率重分層為 `PromptParts(stable_prefix, volatile_turn)`（零 DB migration）：拆分 `emotional_overload_rules` 與 `emotional_overload_trigger`、將常駐核心紀律提煉至前綴區 `core_principles`（當 `chat/instructions_footer` 啟用 Admin/請求覆寫時自動隱藏以免重複或衝突）、將 24h 滾動 `residue` 移至動態區、將 `birthday` 與 `tools` 置於前綴最尾端（避免工具跳數或強制工具使前方靜態規範失效）；擴充 `ChatModelPort`（`system_prompt: str | None = None`）、三個裝飾器（保留合併 token 計費／用量紀錄／舊測試替身自動折疊相容）與正式適配器（`AnthropicChatModel` 送出 `cache_control: {"type": "ephemeral"}`、`OpenAICompatibleChatModel` 與 `CloudGatewayChatModel` 置於 `system`/`instructions`）。

| 層 | 檔案 |
|---|---|
| contracts | `src/kokoro_link/contracts/prompt.py`、`src/kokoro_link/contracts/llm.py` |
| infrastructure | `src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/infrastructure/prompt/sections/order.py`、`src/kokoro_link/infrastructure/prompt/sections/registry.py`、`src/kokoro_link/infrastructure/prompt/sections/identity.py`、`src/kokoro_link/infrastructure/prompt/sections/state.py`、`src/kokoro_link/infrastructure/prompts/loader.py`、`src/kokoro_link/infrastructure/llm/anthropic.py`、`src/kokoro_link/infrastructure/llm/openai_compatible.py`、`src/kokoro_link/infrastructure/llm/cloud_gateway_model.py`、`src/kokoro_link/infrastructure/llm/script_normalizer.py`、`src/kokoro_link/infrastructure/observability/llm_metadata_wrapper.py`、`src/kokoro_link/infrastructure/usage/llm_metering.py` |
| application | `src/kokoro_link/application/services/chat_service.py` |
| tests | `tests/unit/test_prompt_phase_b_caching.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md`

---

### F-25 — 對話原文視窗擴寬、假設分離與事實衝突優先序（I-35 Phase 1）

**類型：** prompt / behavior / config
**狀態：** KEEP

放大聊天對話保留脈絡並強化跨來源邏輯一致性（含 `I-18`／`I-26` 收尾，零 DB migration）：將 `src/kokoro_link/application/services/dialogue_checkpoint/window.py` 的 `PROMPT_RAW_TAIL_MESSAGES` 由 3 調升為 6、並同步將 `src/kokoro_link/application/services/chat_service.py` 的 `_RECENT_MESSAGE_LIMIT` 與 `src/kokoro_link/bootstrap/settings.py` 的 `MINIMUM_DIALOGUE_WINDOW_MESSAGES` 由 8 調升為 16；於 `src/kokoro_link/data/prompts/post_turn/processor.txt` 加入「事實與假設區分紀律」（禁止將假設、玩笑或腦洞升級為既成事實記憶、行程調整或約定訊息）；並於 `src/kokoro_link/infrastructure/prompt/sections/identity.py`（快取前綴 `core_principles` 內）新增「事實衝突優先序」（最新明確對話決定 ＞ 即時天氣與物理現實 ＞ 原訂今日行程 ＞ 較舊記憶／故事節拍）與「假設與玩笑區分」，同時軟化 `src/kokoro_link/infrastructure/prompt/sections/schedule.py` 的標題宣稱以免與現場共識／天氣衝突。另移除 `FEATURE_MANUAL.md` 過時的 `I-18` 已知限制條目。

| 層 | 檔案 |
|---|---|
| bootstrap / application | `src/kokoro_link/bootstrap/settings.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/dialogue_checkpoint/window.py` |
| data/prompts / infrastructure | `src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/infrastructure/prompt/sections/identity.py`、`src/kokoro_link/infrastructure/prompt/sections/schedule.py` |
| tests | `tests/unit/test_i35_phase1_coherence.py`、`tests/unit/test_dialogue_checkpoint_settings.py`、`tests/unit/dialogue_checkpoint/test_merge_concurrency.py`、`tests/unit/test_chat_service.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`

---

### F-26 — 破除重複句構與語感三層防線暨 I-35 Phase 2A（I-42、I-35 Phase 2A）

**類型：** prompt / behavior / quality
**狀態：** KEEP

在零 DB migration 下實作 `I-42`（破除「換話題但句構與語感重複」）三層防線與 `I-35 Phase 2A`（`E1`／`C2`／`D1`／`D2`／`B3`／`E2`）：（1）於 `src/kokoro_link/data/prompts/chat/instructions_footer_style.txt` 與 `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` 補入去 AI 味／破除對稱排比與固定收尾的指引，同時納入 `E1` 非對稱主動性；（2）升級 `src/kokoro_link/data/prompts/self_repetition/extractor.txt` 稽核句型骨架與節奏慣性，並讓 `src/kokoro_link/application/services/chat_service.py` 改以 `character_id` 快取、每 3 輪跨通道讀取統一近期助理回覆；（3）於 `src/kokoro_link/contracts/reply_quality.py` 與 `src/kokoro_link/infrastructure/diversity/reply_evidence.py` 新增純觀測的 `cadence_evidence_lines`（連續問句收尾、相似開場、均勻句長），串接 `src/kokoro_link/infrastructure/prompt/register_blocks.py`、`src/kokoro_link/infrastructure/prompt/llm_novelty_gate.py`、風險計分與 `src/kokoro_link/data/prompts/novelty_gate/gate.txt` 的 `formulaic` 定義；（4）`src/kokoro_link/infrastructure/prompt/sections/schedule.py` 與 `src/kokoro_link/infrastructure/prompt/weather_freshness.py` 補入節慶前中後語氣（`C2`）與天氣顯著性原則（`D2`）；（5）調緊 `src/kokoro_link/application/services/event_curator_service.py` 預設 `match_threshold` 至 `0.38` 及聊天 `peek(limit=2)`（`D1`）；（6）為 `src/kokoro_link/application/services/schedule_weather_drift_service.py` 補齊 `world_awareness_enabled` 閘門並在 `src/kokoro_link/data/prompts/schedule/weather_drift.txt` 要求改寫戶外活動時保留轉折原因（`B3`）。

| 層 | 檔案 |
|---|---|
| contracts / application | `src/kokoro_link/contracts/reply_quality.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/event_curator_service.py`、`src/kokoro_link/application/services/schedule_weather_drift_service.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/diversity/reply_evidence.py`、`src/kokoro_link/infrastructure/prompt/register_blocks.py`、`src/kokoro_link/infrastructure/prompt/llm_novelty_gate.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/prompt/sections/schedule.py`、`src/kokoro_link/infrastructure/prompt/weather_freshness.py`、`src/kokoro_link/data/prompts/chat/instructions_footer_style.txt`、`src/kokoro_link/data/prompts/self_repetition/extractor.txt`、`src/kokoro_link/data/prompts/novelty_gate/gate.txt`、`src/kokoro_link/data/prompts/schedule/weather_drift.txt` |
| tests | `tests/unit/test_i35_phase2a_coherence.py`、`tests/unit/test_schedule_weather_drift_service.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`

---

### F-27 — 對話開放話題追蹤暨聊天／主動關心投放（I-35 Phase 2B／A2）

**類型：** feature / schema / prompt / lifecycle
**狀態：** KEEP

為 I-35 第二階段建立受限容量與一次問畢語意的開放話題 ledger（`conversation_open_loops`）：（1）於 `src/kokoro_link/domain/entities/open_loop.py`、`src/kokoro_link/contracts/open_loop.py`、`src/kokoro_link/infrastructure/persistence/models.py`（`ConversationOpenLoopRow`）與 Alembic `alembic/versions/a2o9p3n10064_conversation_open_loops.py`（parent `p16c0n7act10063`）建表與雙索引，並於 `src/kokoro_link/application/dto/character_backup/` 註冊為 `CB0` `CARRY` 表；（2）`src/kokoro_link/application/services/open_loop_service.py` 實作每組 `(character_id, operator_id)` 最多 5 筆進行中、主題正規化去重、預設 `+18h` 追蹤／`+7d` 過期（上限 `+14d`）、`asked` 後 `48h` 未回覆自動過期、及 NSFW 回合跳過新建；（3）整合 `src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt` 與 `src/kokoro_link/infrastructure/post_turn/llm_processor.py` 於單次 `post_turn` 同步抽取 `new_open_loops` 與更新 `open_loop_updates`（僅接受當輪注入的 verified id）；（4）於 `src/kokoro_link/infrastructure/prompt/sections/order.py` volatile 區（`persona_curiosity` 後）掛載 `"open_loops"`（空時回 `[]`，不變動 `stable_prefix` 與 24 張 golden），並於 `ChatService`、`ProactiveDispatcher`（上限 1 筆、實際送出才標 `asked`）、`LLMProactiveDecider`、`TurnUndoService`（`OpenLoopDeleteStep`）與 `src/kokoro_link/bootstrap/container.py` 全線接線。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/entities/open_loop.py`、`src/kokoro_link/contracts/open_loop.py`、`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/contracts/proactive.py` |
| alembic / persistence / backup | `alembic/versions/a2o9p3n10064_conversation_open_loops.py`、`src/kokoro_link/infrastructure/persistence/models.py`、`src/kokoro_link/infrastructure/persistence/sa_open_loop_repository.py`、`src/kokoro_link/infrastructure/repositories/in_memory_open_loops.py`、`src/kokoro_link/application/dto/character_backup/persona.py`、`src/kokoro_link/application/dto/character_backup/registry.py` |
| application / undo / bootstrap | `src/kokoro_link/application/services/open_loop_service.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/proactive_dispatcher.py`、`src/kokoro_link/application/services/turn_undo_service.py`、`src/kokoro_link/application/services/turn_undo/`、`src/kokoro_link/bootstrap/container.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/infrastructure/prompt/open_loops.py`、`src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/infrastructure/prompt/sections/order.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/proactive/llm_decider.py` |
| tests | `tests/unit/test_open_loop_tracking.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md`、`LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`

---

### F-28 — 外部通訊專用同場互動通道與雙向原生斜體渲染（I-40）

**類型：** feature / schema / messaging / frontend
**狀態：** KEEP

允許同一角色於每個外部通訊平台（Telegram、WhatsApp、LINE、Discord）在原本 `messaging`（一般手機傳訊）之外，額外綁定一組獨立的 `stage`（同場互動專用）帳號，並以平台原生斜體對稱渲染 `*動作描寫*`：（1）於 `src/kokoro_link/domain/entities/messaging_account.py`（`MessagingAccount.is_stage`、`normalize_interaction_mode`）、`src/kokoro_link/infrastructure/persistence/models.py`（`MessagingAccountRow.interaction_mode`、`uq_messaging_accounts_platform_character_mode`）及 Alembic `alembic/versions/c4p0s7ag10065_messaging_account_interaction_mode.py`（使用 `batch_alter_table`，`down_revision="a2o9p3n10064"`）將唯一約束自 `(platform, character_id)` 擴充為 `(platform, character_id, interaction_mode)`，並讓 `MessagingAccountService`（`src/kokoro_link/application/services/messaging_account_service.py`）為 WhatsApp `stage` 自動產生 `-stage` `session_id`；（2）新增 `PresenceFrame.external_stage`（`src/kokoro_link/domain/value_objects/presence_frame.py`）於 `MessagingDispatcher`（`src/kokoro_link/application/services/messaging_dispatcher.py`）切為 `ChatSurface.WEB_STAGE` 同場提示詞語境並略過 `busy-defer`，建 Conversation 時標記 `source="<platform>_stage"`（整合進 `I-39` 統一時間軸）；（3）保留資料庫正規 `*action*` 寫法同時支援雙向原生視覺呈現：`Telegram` 入站以 `telegram/parser.py::_apply_italic_entities`（UTF-16 偏移轉換）還原斜體為 `*action*`，`WhatsApp` 同場入站透過 `normalize_whatsapp_stage_italics` 轉換獨立 `_action_`，出站經 `prepare_stage_outbound_messages`（`src/kokoro_link/application/services/outbound_message_segments.py`）不剝離 `*action*`、不做空行拆段，將 Telegram 獨立整行動作轉為 `<blockquote><i>action</i></blockquote>`、行內短動作轉為 `<i>（action）</i>`（解決中文字型在 Telegram 斜體無感問題，含 `parse_mode` 耐用佇列序列化及 `TelegramAdapter` 遇 400 自動純文字重試，並強化 `get_updates` `timeout_seconds + 15s` 與 `TelegramPollingService` 連續 2 次傳輸錯誤才亮紅字），WhatsApp 轉為 `_action_`；（4）`list_eligible_proactive_bindings`（`src/kokoro_link/application/services/proactive_delivery/eligible_binding.py`）嚴格排除 `stage` 帳號接收手機語氣主動推播；（5）更新 REST DTO/routes（`src/kokoro_link/application/dto/messaging.py`、`src/kokoro_link/api/routes/messaging.py`）及前端 `frontend/src/components/ChannelBindingsPanel.vue`、`frontend/src/components/ChatBubble.vue` 與三語 i18n。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/entities/messaging_account.py`、`src/kokoro_link/domain/value_objects/presence_frame.py`、`src/kokoro_link/contracts/messaging.py`、`src/kokoro_link/contracts/outbound_deliveries.py` |
| alembic / persistence | `alembic/versions/c4p0s7ag10065_messaging_account_interaction_mode.py`、`src/kokoro_link/infrastructure/persistence/models.py`、`src/kokoro_link/infrastructure/persistence/sa_messaging_account_mapping.py`、`src/kokoro_link/infrastructure/persistence/sa_messaging_account_repository.py`、`src/kokoro_link/infrastructure/repositories/in_memory_messaging_accounts.py` |
| application / messaging / api | `src/kokoro_link/application/services/messaging_account_service.py`、`src/kokoro_link/application/services/outbound_message_segments.py`、`src/kokoro_link/application/services/messaging_dispatcher.py`、`src/kokoro_link/application/services/proactive_delivery/eligible_binding.py`、`src/kokoro_link/infrastructure/messaging/telegram/parser.py`、`src/kokoro_link/infrastructure/messaging/telegram/adapter.py`、`src/kokoro_link/application/dto/messaging.py`、`src/kokoro_link/api/routes/messaging.py` |
| frontend / i18n / tests | `frontend/src/types/messaging.ts`、`frontend/src/components/ChannelBindingsPanel.vue`、`frontend/src/components/ChatBubble.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_dedicated_copresence_channel.py` |

**相關 reference：** `DEDICATED_COPRESENCE_CHANNEL_REFERENCE.md`

---

### F-29 — 7 天連貫性修復 Phase 1（共同活動區間證據與半自動過夜、`material_digest` 時區、`MessageRow` 互動熱度與里程碑掃描）

**類型：** bugfix / behavior / quality
**狀態：** KEEP

修復 7 天唯讀審查（`CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`）定位的三項零 migration P0 缺陷：（1）`PF-22`：`src/kokoro_link/domain/services/shared_activity_evidence.py` 支援 `has_user_message_in_window`（`ScheduleMemorializer` 與 `FeedCandidateCollector` 查詢最近 80 則 `messages` 覆蓋 `[start_at, end_at)`，避免 `ONLY_AFTER` 抹除共同參與）與 `assume_confirmed_shared_occurred=True`（依 owner 2026-12-19 半自動角色生活方向，`operator_confirmed_shared` 無反證即判 `VERIFIED`；`pending`/`expired`/`wish` 維持 `SOLO_ONLY`），並同步調整 `src/kokoro_link/infrastructure/schedule/llm_aftermath.py` 與 `src/kokoro_link/bootstrap/container.py` 接線；（2）`PF-24`：`src/kokoro_link/application/services/chat_service.py` 的 `_digest_emotion_lines` 與 `_digest_feed_lines` 依 operator `local_tz` 轉換時間戳，並自 `_digest_story_arc_lines` 移除尚未發生的 `upcoming_arc_beats`；（3）`PF-25`：`src/kokoro_link/infrastructure/persona/interaction_strength_calculator.py` 改查 `MessageRow`（join `ConversationRow`，`role='user'`）取代被 `prune_for_conversation(keep=5)` 截斷的 `TurnJournalRow`，且 `src/kokoro_link/application/services/relationship_milestone_service.py` 的 `_latest_band` 改為掃描最近 50 筆 `RELATIONSHIP_MILESTONE` 直到找到最新含 `band:` tag 之列。

| 層 | 檔案 |
|---|---|
| domain / bootstrap | `src/kokoro_link/domain/services/shared_activity_evidence.py`、`src/kokoro_link/bootstrap/container.py` |
| application | `src/kokoro_link/application/services/schedule_memorializer.py`、`src/kokoro_link/application/services/feed_candidates.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/relationship_milestone_service.py` |
| infrastructure | `src/kokoro_link/infrastructure/schedule/llm_aftermath.py`、`src/kokoro_link/infrastructure/persona/interaction_strength_calculator.py` |
| tests | `tests/unit/test_phase1_coherence_fixes.py`、`tests/unit/test_shared_activity_evidence.py` |

**相關 reference：** `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`

---

### F-30 — 7 天連貫性修復 Phase 2（`idle_drift` 扣睡眠／同睡、跨日過夜延續、主動二次新鮮度與早安去重、Feed 同場矛盾抑制）

**類型：** bugfix / behavior / quality
**狀態：** KEEP

修復 7 天唯讀審查定位的兩項零 migration P1 缺陷：（1）`PF-23`：`src/kokoro_link/application/services/chat_service.py` 新增 `_effective_idle_minutes_excluding_sleep_and_shared`（`_adjust_idle_minutes_for_schedule`）於計算 `idle_drift` 前扣除睡眠／休息與 `operator_confirmed_shared` 區間（合併重疊區間，48h 以上長離線維持原值）；`src/kokoro_link/application/services/schedule_service.py` 新增 `_build_overnight_carryover_note` 讀取前晚 `>= 21:00` 或跨日的共同／睡眠地點活動與深夜 `stage` 同場對話，並於 `src/kokoro_link/infrastructure/schedule/llm_planner.py::_build_prompt` 附加隔日 00:00 睡眠／同醒地點承接規則；（2）`PF-26`：維持 `HeuristicProactiveGate` 10 分鐘冷卻不變，`src/kokoro_link/application/services/proactive_dispatcher.py` 新增 `_effective_idle_minutes`（併查最新落庫訊息）、`_recent_stage_activity`（60 分鐘內於 `_summarize_recent_dialogue` 注入 `【同場互動狀態】`）、送出前 `_pre_delivery_freshness_block_reason` 二次新鮮度檢查與 `has_recent_sent_attempt_in_window`；`src/kokoro_link/application/services/pending_follow_up_dispatcher.py` 新增 `_should_skip_duplicate_morning_promise` 於同晨已發過早安且無媒體義務時略過重複 `SCHEDULED_PROMISE`；`src/kokoro_link/application/services/feed_candidates.py` 新增 `_has_recent_stage_activity` 於活躍 `stage` 期間抑制 `_collect_silence` 與未驗證單人睡眠／日常貼文候選。

| 層 | 檔案 |
|---|---|
| application | `src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/schedule_service.py`、`src/kokoro_link/application/services/proactive_dispatcher.py`、`src/kokoro_link/application/services/pending_follow_up_dispatcher.py`、`src/kokoro_link/application/services/feed_candidates.py` |
| infrastructure | `src/kokoro_link/infrastructure/schedule/llm_planner.py` |
| tests | `tests/unit/test_phase2_coherence_fixes.py`、`tests/unit/test_proactive_dispatcher.py`、`tests/unit/test_proactive_dispatcher_dialogue_summary.py`、`tests/unit/test_feed_candidate_silence_source.py` |

**相關 reference：** `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`

---

### F-31 — 7 天連貫性修復 Phase 3（`stage` 第一人稱「我」規則、`novelty_gate` 直接問句／親密豁免、記憶槽位 `8 → 10` 含近 24h 高顯著度保底）

**類型：** prompt / behavior / quality
**狀態：** KEEP

修復 7 天唯讀審查定位的零 migration P2 缺陷 `PF-27`：（1）`Fix 3A`：`src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_response_format_instruction` 的 stage 分支明確要求 `*...*` 動作／表情／感官描寫使用第一人稱「我」或省略主語自然第一人稱視角（禁以角色本名或「他／她」第三人稱自稱）；`messaging`／texting 分支位元組不變，並同步更新 23 份 stage golden snapshots（`stage_nudge_messaging.prompt.txt` 不變）；（2）`Fix 3B`：`src/kokoro_link/data/prompts/novelty_gate/gate.txt` 明確加入直接問句與親密情感延續豁免，並於 `src/kokoro_link/application/services/chat_service.py::_reply_quality_risk_score` 將非衝突語域下的 `emotional_intensity` 權重調為 `0.70`（衝突語域、`vulnerable_disclosure` 與重複證據維持原權重）；（3）`Fix 3C`：`src/kokoro_link/infrastructure/memory/ranker.py::rank_hybrid` 新增 `reserved_recent_slots`／`recent_window_hours`／`recent_min_salience`（不影響既有呼叫者），並於 `chat_service.py::_select_memories` 將 `_MEMORY_PROMPT_TOP_K` 自 `8` 擴至 `10`（保留原 8 格語意贏家＋2 格近 24h 高顯著度保底，不足時由語意排序補齊）。

| 層 | 檔案 |
|---|---|
| data/prompts | `src/kokoro_link/data/prompts/novelty_gate/gate.txt` |
| infrastructure | `src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/memory/ranker.py` |
| application | `src/kokoro_link/application/services/chat_service.py` |
| tests | `tests/unit/test_phase3_coherence_fixes.py`、`tests/unit/prompt_golden/snapshots/` |

**相關 reference：** `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`

---

### F-32 — 起始關係與演進中目前關係分離（I-44）

**類型：** feature / schema / prompt / frontend
**狀態：** KEEP

將不可變的創角相遇起點（`character_operator_relationship_seeds`）與隨互動自動演進的目前關係現況（`character_operator_relationship_states`）拆離：（1）新增 `RelationshipEvolutionState` domain entity、`src/kokoro_link/contracts/relationship_evolution.py` ports、`CharacterOperatorRelationshipStateRow` ORM 與 Alembic migration `alembic/versions/r3l4ev0l10066_relationship_evolution_states.py`（`down_revision = "c4p0s7ag10065"`），並註冊 `CB0` `CARRY` 備份 DTO 與 `CharacterDataErasure`；（2）擴充 `src/kokoro_link/infrastructure/prompt/initial_relationship.py`（`render_relationship_context_lines`、`render_arc_planner_relationship_lines`）並在 `current_state` 為空時維持與舊函式位元組完全相同（24 份 `prompt_golden/` 零變更），同步接線 `ChatService`、`ProactiveDispatcher`、`ScheduleService`、`StoryArcService`、`DramaToArcDraftService` 與 `SideStorySceneMaterialProvider`；`current_living_arrangement` 可隨互動演進，而 `schedule_involvement_policy`、`proactive_permission`、`proactive_cadence_hint` 嚴格保留由玩家透過不可變種子控制；（3）新增 `RelationshipEvolutionService`、`LLMRelationshipEvolutionJudge` 與 `relationship_evolution.txt`，掛載為 `PersonaDreamService` 末尾 fail-soft 階段（預設 48h 冷卻＋≥15 則新訊息＋成熟舊角首次 bootstrap，`manual_lock=true` 跳過，記憶輸入經 NSFW `content_mode`／`tags` 過濾）；（4）新增 `GET`/`PATCH`/`POST evaluate` 路由（`src/kokoro_link/api/routes/relationship_state.py`，`manual_lock` 時 `POST evaluate` 回 409）並擴充 `operator_persona` 快照回傳，更新 `InitialRelationshipSettingsPanel.vue`、`OperatorPersonaPanel.vue` 與三語 i18n。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/entities/relationship_evolution_state.py`、`src/kokoro_link/contracts/relationship_evolution.py` |
| alembic / persistence / backup / erasure | `alembic/versions/r3l4ev0l10066_relationship_evolution_states.py`、`src/kokoro_link/infrastructure/persistence/models.py`、`src/kokoro_link/infrastructure/persistence/sa_relationship_evolution_repository.py`、`src/kokoro_link/infrastructure/repositories/in_memory_relationship_evolution.py`、`src/kokoro_link/application/dto/character_backup/persona.py`、`src/kokoro_link/application/dto/character_backup/registry.py`、`src/kokoro_link/application/services/character_data_erasure.py` |
| application / bootstrap | `src/kokoro_link/application/services/relationship_evolution_service.py`、`src/kokoro_link/application/services/persona_dream_service.py`、`src/kokoro_link/application/services/feature_keys.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/proactive_dispatcher.py`、`src/kokoro_link/application/services/schedule_service.py`、`src/kokoro_link/application/services/story_arc_service.py`、`src/kokoro_link/application/services/drama_to_arc_draft_service.py`、`src/kokoro_link/application/services/story_scene_side_story.py`、`src/kokoro_link/bootstrap/settings.py`、`src/kokoro_link/bootstrap/container.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/prompt/initial_relationship.py`、`src/kokoro_link/infrastructure/persona/llm_relationship_evolution_judge.py`、`src/kokoro_link/data/prompts/persona/relationship_evolution.txt` |
| api | `src/kokoro_link/api/routes/relationship_state.py`、`src/kokoro_link/api/routes/operator_persona.py`、`src/kokoro_link/api/app.py` |
| frontend / i18n | `frontend/src/utils/api/relationshipState.ts`、`frontend/src/utils/api/operatorPersona.ts`、`frontend/src/components/InitialRelationshipSettingsPanel.vue`、`frontend/src/components/OperatorPersonaPanel.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts` |
| tests | `tests/unit/test_relationship_evolution.py` |

**相關 reference：** `RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE.md`

---

### F-33 — Post-turn 記憶防重記與日常打趣／玩笑中事實分級規則

**類型：** prompt / quality
**狀態：** KEEP

針對線上觀察到 `post_turn` 將前則主動訊息重提的舊互動再次寫入 `memory_items`（繞過字元 bigram 去重並佔滿 Phase 3 近 24h 高顯著度保底名額），以及切換模型後日常打趣與玩笑中夾帶生活事實被整輪過濾的差異，微調 `src/kokoro_link/data/prompts/post_turn/processor.txt`：（1）新增「只記本輪新事，禁止重寫前情舊互動」，明訂 `近期對話脈絡` 僅供理解指代與語氣，禁重記前幾輪或剛才主動訊息回顧的舊動作；（2）細分 `事實與假設區分紀律` 與 `memories` 規則：純假設／腦洞維持省略或 `<= 0.35`（禁改行程與承諾），當下真實互動的可愛打趣允許標註 `（開玩笑／打趣）`、`salience 0.40–0.55`、`audience="private"` 留存（不搶佔 `>= 0.70` 保底槽位），玩笑語氣夾帶的真實生活事實則白話記錄事實本身（`salience 0.55–0.65`）。

| 層 | 檔案 |
|---|---|
| data/prompts | `src/kokoro_link/data/prompts/post_turn/processor.txt` |
| tests | `tests/unit/test_post_turn_processor.py` |

**相關 reference：** 無（零 migration prompt 品質微調）

---

### F-34 — 角色說話多樣性、節奏輪換、熱更新採樣滑桿、去 AI 腔三層紀律與主動 20 張節奏抽牌（I-45）

**類型：** feature / prompt / llm / quality / frontend
**狀態：** KEEP

針對 7 天唯讀審查（353 則去重角色發言）與 owner 回饋的模板化與 AI 腔問題，實作零 migration 五階段修復並於 2026-12-20 補齊 **Phase F** 與 **Phase G**（`SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md`，決策 `Q1=A`、`Q2=管理端滑桿`、`Q3=A`、`Q4=A`）：（1）**Phase A**：`llm_phrase_habit_extractor.py`（`canonicalize_phrase_habit`、`is_filtered_phrase_habit`）與 `behavioral_pattern_service.py::_observe_phrase_habits`／`chat_service.py::_load_phrase_habit_lines` 加入引號正規化去重並排除純稱呼與裸單字語尾助詞；`Q1=A` 保留 `phrase_habit` 於快取前綴，由 `reply_evidence.py::detect_overused_phrase_habits` 於 volatile 區 `_self_repetition` 輸出冷卻覆寫；`sections/order.py::SECTION_ORDER` 將 `retry_directive` 移至 `instructions_footer` 之後，`orchestrator.py::_regenerate` 支援傳入 `verdict`，`sections/dialogue.py::_render_retry_directive_block` 依 `retry_axes` 動態決定尾句；重整 Telegram／Stage 格式指引；`register_blocks.py::render_diversity_evidence_block` 支援 `include_hint_text=False` 消除雙重貼上；`Q3=A` `_render_recent_self_lines_block` 改為近 5 輪結構指紋摘要；（2）**Phase B**：鬆綁 `src/kokoro_link/data/prompts/proactive/decider_instructions.txt` 與 `decider_instructions_style.txt`，`reply_evidence.py::build_proactive_opener_rotation_hints` 提供正向開場輪換，`proactive_dispatcher.py` 接入 async embedding 自相似與當日 `used_story_event_ids_today` 防重複；（3）**Phase C**：`reply_evidence.py::_cadence_evidence_lines` 新增連續 2 段式、同場多組 `*...*`、高頻助詞／省略號、連續稱呼起手與文字聊天低問句率觀測，新增 `self_repetition_store.py` 透過 `app_runtime_settings`（`self_rep_hint:` 前綴）跨進程共享；（4）**Phase D**：新增 `contracts/llm.py::SamplingOverrides` 與 `bind_sampling_overrides`（`OpenAICompatibleChatModel`、`AnthropicChatModel`、`ScriptNormalizingChatModel`），新增熱更新設定群組 `llm_sampling`（`SITE_SETTINGS_HOT_GROUPS`、`SiteSettingsAdminPage.vue` 互動滑桿與三語 i18n），僅套用聊天與主動生成並在品質重試時昇溫；（5）**Phase E**（`Q4=A`）：新增 `infrastructure/prompt/prose_naturalness.py::PROSE_NATURALNESS_LINES` 共享常數注入快取前綴 `core_principles` 與主動 `llm_decider.py::_build_prompt`，並同步擴充 `src/kokoro_link/data/prompts/self_repetition/extractor.txt` 與 `src/kokoro_link/data/prompts/novelty_gate/gate.txt`；（6）**Phase F**（修正「對話殺手」退化，零話題／寵物限制）：`self_repetition_store.py` 改存 JSON（`45 分鐘 TTL` ＋ `remaining_uses=2`，舊純文字忽略）；`chat_service.py::_do_repetition_check` 與 `LLMSelfRepetitionExtractor` 改傳成對 `recent_messages`＋`speaking_style`；`src/kokoro_link/data/prompts/self_repetition/extractor.txt` 移除寵物／話題限制並明禁字數上限與強制單句；聊天與主動解耦並移除 `15–25 字碎片短句` 推力；新增 `src/kokoro_link/infrastructure/diversity/rhythm_cards.py`（主動 20 張世界觀／種族中立 Roll-Card 牌組、條件自適應 `world_news_or_lore`、避開最近 4 張、`rhythm_deck:` KV 共享；即時聊天維持不抽卡）；`dialogue.py` 明定回應本輪訊息／圖片／打趣高於反重複提示；`reply_evidence.py` 新增連續 3 則 `<= 22` 字軟平衡提醒並將無問句門檻調為 6 則；（7）**Phase G**（人設貼合強化與剩餘 AI 味精細去毒，零 migration）：`llm_phrase_habit_extractor.py::is_filtered_phrase_habit` 擴充為 5 類攔截（稱呼變體、單字與複合／並列填充語助詞與轉折詞、AI 公式／管教／簽收套路、動作描寫與純 emoji 習慣、泛用關係角色自稱）並移除 `_build_prompt` 動作小癖好／加入寧缺勿濫；`chat_service.py::_load_phrase_habit_lines` 預讀上限 `8 -> 25`；`sections/order.py::SECTION_ORDER` 於 `latest_user_message` 與 `instructions_footer` 之間插入 volatile `character_voice_anchor`（`dialogue.py::_character_voice_anchor` 委派共用 `src/kokoro_link/infrastructure/prompt/character_identity.py::render_character_voice_anchor_lines`，並同步接軌主動 `llm_decider.py::_build_prompt`）；`state_tone.py::affection_tone(>=80)` 與 `energy_tone(>=70)` 去模板化改為角色中立；`prose_naturalness.py::PROSE_NATURALNESS_LINES` 新增第 5 條（僅聊天／主動，含文青「卻像／彷彿」反差比喻與三段式主動開場約束，不動創作層）；`operator_persona_service.py::_clean_persona_value_for_prompt` 於渲染期剝離尾端免責附註（零 DB 變更、空值回退原值），同步更新 `src/kokoro_link/data/prompts/persona/extractor.txt`、`src/kokoro_link/data/prompts/persona/consolidator.txt` 與 `src/kokoro_link/data/prompts/schedule/planner.txt` rule 10；（8）**Phase H**（反鏡像／反鸚鵡學舌，選項 A，2026-12-27，零 migration）：`character_identity.py::render_character_voice_anchor_lines` 新增 `include_anti_mirroring: bool = False`（僅聊天 `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` 開啟，主動維持 `False`），同步更新 `src/kokoro_link/data/prompts/chat/instructions_footer_style.txt` 與 `prose_naturalness.py::PROSE_NATURALNESS_LINES` 第 5 條（正向優先、明講維持原本篇幅與熱度、不動創作層）；`reply_evidence.py::_user_mirroring_evidence_lines` 掃描近 4 組 `(USER, ASSISTANT)` 對話對（跳過 `<= 6` 字極短句、保守 `>= 2` 命中門檻）偵測開場複製、換主詞對稱句構與同款 emoji；`src/kokoro_link/data/prompts/self_repetition/extractor.txt` 新增第 4 類鏡像覆誦檢查。

| 層 | 檔案 |
|---|---|
| contracts / bootstrap | `src/kokoro_link/contracts/llm.py`、`src/kokoro_link/contracts/proactive.py`、`src/kokoro_link/bootstrap/settings.py`、`src/kokoro_link/bootstrap/site_settings_holder.py`、`src/kokoro_link/bootstrap/app_runtime_settings_seed.py`、`src/kokoro_link/bootstrap/container.py` |
| application | `src/kokoro_link/application/services/behavioral_pattern_service.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/chat_turn_aux.py`、`src/kokoro_link/application/services/operator_persona_service.py`、`src/kokoro_link/application/services/proactive_dispatcher.py`、`src/kokoro_link/application/services/self_repetition_store.py`、`src/kokoro_link/application/services/output_quality/orchestrator.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/app_runtime_settings/schemas.py`、`src/kokoro_link/infrastructure/behavior/llm_phrase_habit_extractor.py`、`src/kokoro_link/infrastructure/diversity/reply_evidence.py`、`src/kokoro_link/infrastructure/llm/openai_compatible.py`、`src/kokoro_link/infrastructure/llm/anthropic.py`、`src/kokoro_link/infrastructure/llm/script_normalizer.py`、`src/kokoro_link/infrastructure/proactive/llm_decider.py`、`src/kokoro_link/infrastructure/prompt/character_identity.py`、`src/kokoro_link/infrastructure/prompt/prose_naturalness.py`、`src/kokoro_link/infrastructure/prompt/state_tone.py`、`src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/infrastructure/prompt/register_blocks.py`、`src/kokoro_link/infrastructure/prompt/sections/order.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py`、`src/kokoro_link/infrastructure/prompt/sections/identity.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/data/prompts/chat/instructions_footer_style.txt`、`src/kokoro_link/data/prompts/self_repetition/extractor.txt`、`src/kokoro_link/data/prompts/novelty_gate/gate.txt`、`src/kokoro_link/data/prompts/proactive/decider_instructions.txt`、`src/kokoro_link/data/prompts/proactive/decider_instructions_style.txt`、`src/kokoro_link/data/prompts/persona/extractor.txt`、`src/kokoro_link/data/prompts/persona/consolidator.txt`、`src/kokoro_link/data/prompts/schedule/planner.txt` |
| frontend / i18n / tests | `frontend/src/utils/api/appSettings.ts`、`frontend/src/pages/admin/SiteSettingsAdminPage.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_speech_diversity_and_prose_i45.py`、`tests/unit/test_phase_g_voice_and_detox.py`、`tests/unit/test_phase_h_anti_mirroring_i45.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md`

---

### F-35 — 創作專區（短篇／分歧劇場／劇情弧場景）去 AI 腔、聲線指紋、文風預設／樣本與獨立保守採樣滑桿（I-46）

**類型：** feature / prompt / llm / quality / studio / frontend
**狀態：** KEEP

依據正式庫唯讀成品抽樣實證（全部 4 篇 `fusion_stories` 與最新 20 筆 `story_events`）與 2025–2026 小說寫作實務，實作全案零 migration 四階段強化（`STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md`）：（1）**Phase 1**：將 `src/kokoro_link/infrastructure/prompt/prose_naturalness.py` 拆為 `SHARED_PROSE_CORE_LINES`、與 I-45 逐字相容的 `PROSE_NATURALNESS_LINES`，以及針對實證痛點校準的 `FICTION_PROSE_LINES`／`FICTION_PROSE_COMPACT_LINES`（嚴控「像…」湊數比喻、微部位動作輪換、禁段尾偽哲理昇華與動作後翻譯情緒、旁白／對白聲線分離、不空轉起幕與貼合 `target_chars`）；接軌 `fusion`、`branching` 與 `story/`（壓低 `story_events` 長句與 `……`）；（2）**Phase 2**：於 `src/kokoro_link/application/services/fusion_character_brief.py` 擴充 `CharacterBrief.speaking_style`、`personality_summary`、`voice_summary()` 與 `render_voice_fingerprints_block()`（純人設、不夾帶記憶，守住 `branching` 隔離），修復 `FusionStoryCritic`、`FusionStoryPolisher`（whole／spot）與 `BranchingDramaCritic` 聲線盲區；（3）**Phase 3**：新增 `src/kokoro_link/infrastructure/diversity/fiction_evidence.py`（7 項確定性純觀測統計餵給 Critic，含旁白「像」密度、微部位套詞、三連頓號／`不是…是…`、連續同開頭與句長 CV、`……`/`——` 密度、重複 4 字片語與篇幅超標）；修正 `fusion_story_service.py` 過時 docstring；（4）**Phase 4**：新增 `src/kokoro_link/infrastructure/prompt/studio_writing_style.py`（預設 `web_novel` 明快網文節奏＋`balanced`／`plain_literary`／`visual_novel`／`custom`＋Few-Shot 文風參考樣本）與 `src/kokoro_link/application/services/studio_writing_style_store.py`（重用 `app_runtime_settings` 隔離前綴 `studio_style:` 存個人預設與作品鎖定快照），開放 `GET/PUT /api/v1/studio/writing-style` 與共用 `StudioWritingStylePicker.vue`；新增獨立保守熱更新設定群組 `studio_sampling`（`SITE_SETTINGS_HOT_GROUPS`、`SiteSettingsAdminPage.vue` 滑桿與三語 i18n），透過 `src/kokoro_link/infrastructure/prompt/studio_sampling.py` 僅套用散文寫作與潤稿路徑（絕不觸及 JSON 規劃／審稿／分類／互動回應）。

| 層 | 檔案 |
|---|---|
| api / dto / bootstrap | `src/kokoro_link/api/routes/studio_jobs.py`、`src/kokoro_link/api/routes/fusion_story.py`、`src/kokoro_link/api/routes/branching_drama.py`、`src/kokoro_link/application/dto/studio_writing_style.py`、`src/kokoro_link/application/dto/fusion_story.py`、`src/kokoro_link/application/dto/branching_drama.py`、`src/kokoro_link/bootstrap/settings.py`、`src/kokoro_link/bootstrap/site_settings_holder.py`、`src/kokoro_link/bootstrap/app_runtime_settings_seed.py`、`src/kokoro_link/bootstrap/container.py` |
| application | `src/kokoro_link/application/services/fusion_character_brief.py`、`src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/application/services/fusion_story_critic.py`、`src/kokoro_link/application/services/fusion_story_polisher.py`、`src/kokoro_link/application/services/fusion_story_service.py`、`src/kokoro_link/application/services/branching_drama_director.py`、`src/kokoro_link/application/services/branching_drama_critic.py`、`src/kokoro_link/application/services/branching_drama_polisher.py`、`src/kokoro_link/application/services/branching_drama_service.py`、`src/kokoro_link/application/services/studio_writing_style_store.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/app_runtime_settings/schemas.py`、`src/kokoro_link/infrastructure/diversity/fiction_evidence.py`、`src/kokoro_link/infrastructure/prompt/prose_naturalness.py`、`src/kokoro_link/infrastructure/prompt/studio_writing_style.py`、`src/kokoro_link/infrastructure/prompt/studio_sampling.py`、`src/kokoro_link/data/prompts/fusion/writer.txt`、`src/kokoro_link/data/prompts/fusion/critic.txt`、`src/kokoro_link/data/prompts/fusion/polisher_whole.txt`、`src/kokoro_link/data/prompts/fusion/polisher_spot.txt`、`src/kokoro_link/data/prompts/branching/critic.txt`、`src/kokoro_link/data/prompts/branching/polisher.txt`、`src/kokoro_link/data/prompts/story/beat_scene_writer.txt`、`src/kokoro_link/data/prompts/story/expander_scene.txt` |
| frontend / i18n / tests | `frontend/src/utils/api/studioWritingStyle.ts`、`frontend/src/utils/api/appSettings.ts`、`frontend/src/components/studio/StudioWritingStylePicker.vue`、`frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、`frontend/src/pages/admin/SiteSettingsAdminPage.vue`、`frontend/src/types/fusionStory.ts`、`frontend/src/types/branchingDrama.ts`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_studio_prose_and_fiction_i46.py`、`tests/unit/test_site_settings_hot_reload.py` |

**相關 reference：** `STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md`

---

### F-36 — 說話者歸屬防反轉、人稱視角防撞、同場第二人稱旁白指引與逐字稿實名錨點

**類型：** bugfix / prompt / quality
**狀態：** KEEP

針對線上排查確認之說話者與主客體反轉四大結構性成因（`SPEAKER_ATTRIBUTION_AND_PERSPECTIVE_FIX_REFERENCE.md`，零 migration）：（1）**Workstream A**：`EmotionEventCandidate` 新增選填 `speaker`、`src/kokoro_link/data/prompts/post_turn/processor.txt` 與 `llm_processor.py::_parse_emotion_events` 解析正規化；`chat_service.py::_format_attributed_evidence_quote` 以明確 `speaker` 或唯一子字串 fallback 冪等加上「`<玩家>說：「…」`／`<角色>說：「…」`」前綴；`domain/entities/emotion_event.py::is_prompt_visible_emotion_event` 於 `_digest_emotion_lines`（切片前）與 `sections/state.py::_render_emotion_events_block` 過濾 `proactive:*` 系統內部遙測（保留 DB 寫入供可觀測性）；`PromptMaterialDigestContext`、`llm_material_digester.py` 與 `src/kokoro_link/data/prompts/prompt/material_digest.txt` 傳入雙方實名並明訂防反轉紀律；（2）**Workstream B**：`src/kokoro_link/infrastructure/prompt/initial_relationship.py`（`known_context`／`user_profile_notes`）與 `player_persona_note_lines.py` 補上視角提醒；（3）**Workstream C**：`sections/dialogue.py::_STAGE_PRESENCE_GUIDANCE`（index 4，保留 `I-21` index 2 跳過索引）、`src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/data/prompts/register/profiler.txt`、`src/kokoro_link/data/prompts/dialogue/checkpoint_merge.txt` 補上玩家 `*你...他*` 第二人稱旁白與台詞視角區分規則；（4）**Workstream D**：`sections/dialogue.py::_resolve_dialogue_speaker_labels` 於雙方皆有實名時將 `近期對話` 行首改為 `<玩家>：`／`<角色>（你）：`，並在維持 `LATEST_USER_MESSAGE_MARKER` 不變（相容 `FakeChatModel`）前提下於上方加入實名短錨點；匿名／無實名時回退 `使用者：`／`角色：`。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/entities/emotion_event.py`、`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/contracts/prompt_material_digest.py` |
| application | `src/kokoro_link/application/services/chat_service.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/infrastructure/prompt/llm_material_digester.py`、`src/kokoro_link/infrastructure/prompt/initial_relationship.py`、`src/kokoro_link/infrastructure/prompt/player_persona_note_lines.py`、`src/kokoro_link/infrastructure/prompt/sections/state.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/data/prompts/prompt/material_digest.txt`、`src/kokoro_link/data/prompts/register/profiler.txt`、`src/kokoro_link/data/prompts/dialogue/checkpoint_merge.txt` |
| tests | `tests/unit/test_speaker_attribution_and_perspective.py`、`tests/unit/test_prompt_builder_player_persona_note.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `SPEAKER_ATTRIBUTION_AND_PERSPECTIVE_FIX_REFERENCE.md`

---

### F-37 — 同場行程即時寫回與同場主動訊息（I-21、I-05）

**類型：** feature / bugfix / co-presence
**狀態：** KEEP

補完同場（`stage`）互動期間的行程即時對齊與同場主動開口（`COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md`，零 migration）：（1）**Phase 1B**：`domain/entities/schedule.py::is_confirmed_shared_with_operator` 作為唯一結構判定，`ongoing_interaction.py::schedule_yields_to_conversation` 與 `sections/schedule.py::_is_confirmed_shared_with_operator` 改用之，修正 `operator_wish`／`operator_invite_pending` 誤擋 Case 2 讓路與 `BoundaryCrossing`；（2）**Phase 1A**：`is_stage` 貫穿內嵌與分散式 `post_turn`（`post_turn_runner.py` payload＋`conversation.source.endswith("_stage")` 雙重保險）、`stage_presence_store.py` 以 `app_runtime_settings` 前綴 `stage_presence:` 跨進程記錄最新互動模式與時間、`ChatService._derive_stage_copresence` 與 `llm_processor.py::_render_stage_copresence_section` 在非跨界同場回合提示對齊未標記 `operator_confirmed_shared` 的當前時段（重用 `${boundary_section}`／`${boundary_rule}`）；（3）**Phase 2（`I-05`）**：`ProactiveDispatcher._resolve_proactive_interaction_mode` 以雙訊號（實體共同行程或 ≤2 小時同場且未切回遠距）判定 `"stage"` 模式、靜置門檻 `STAGE_PROACTIVE_MIN_IDLE_MINUTES = 15.0`；`eligible_binding.py::list_eligible_proactive_bindings` 支援 `interaction_mode` 雙軌，`"stage"` 優先只發外部同場綁定（經 `outbound_message_segments.py::send_stage_outbound` 保留 `*...*` 原生斜體並寫入 `<platform>_stage`）、無則退回 WebUI、絕不退回一般 `messaging` 外部頻道；`llm_intention_judge.py` 與 `src/kokoro_link/infrastructure/proactive/llm_decider.py` 於 Python 側條件注入同場語境（不動 baseline lock），前端 `ChannelBindingsPanel.vue` 重新開放 `stage` 綁定 `🔔/🔕` 開關。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/entities/schedule.py`、`src/kokoro_link/domain/value_objects/ongoing_interaction.py`、`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/contracts/proactive.py` |
| application | `src/kokoro_link/application/services/stage_presence_store.py`、`src/kokoro_link/application/services/post_turn_runner.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/outbound_message_segments.py`、`src/kokoro_link/application/services/proactive_delivery/eligible_binding.py`、`src/kokoro_link/application/services/proactive_delivery/local_adapter.py`、`src/kokoro_link/application/services/proactive_dispatcher.py` |
| infrastructure | `src/kokoro_link/infrastructure/prompt/sections/schedule.py`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/infrastructure/proactive/heuristic_gate.py`、`src/kokoro_link/infrastructure/proactive/llm_intention_judge.py`、`src/kokoro_link/infrastructure/proactive/llm_decider.py` |
| frontend / i18n | `frontend/src/components/ChannelBindingsPanel.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts` |
| tests | `tests/unit/test_stage_schedule_writeback.py`、`tests/unit/test_stage_proactive_messaging.py`、`tests/unit/test_prompt_builder_schedule.py` |

**相關 reference：** `COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md`

---

### F-38 — 連續共處區間覆蓋、隔日過夜承接與行程「和我一起」手動勾選（I-21）

**類型：** feature / bugfix / frontend
**狀態：** KEEP

補完跨日過夜與同日連續留宿的結構化 `operator_confirmed_shared` 旗標一致性，並開放 UI 手動勾選（`CONTINUOUS_SHARED_STAY_AND_OVERNIGHT_CARRYOVER_REFERENCE.md`，零 migration）：（1）**Part 1（隔日過夜承接）**：`src/kokoro_link/domain/entities/schedule.py` 新增共用 `OvernightSharedCarryover`、`is_online_only_activity`、`is_overnight_sleep_or_stay_activity` 與 `is_morning_wakeup_continuation_activity`（`proactive_dispatcher.py` 改為重用）；`schedule_service.py::_detect_overnight_shared_carryover` 傳遞結構化過夜事實給 `llm_planner.py::LLMSchedulePlanner`，`_coerce_operator_involvement` 仍嚴禁一般時段自產 `operator_confirmed_shared`，僅由 `_apply_overnight_carryover_involvement` 放行 `00:00` 起的連續晨間前綴（`_drop_unconfirmed_future_operator_events` 放行已確認共同段）；`_sync_next_day_overnight_carryover` 在明日排程已預先生成且非手動編輯時同步補標未記憶化晨間段；（2）**Part 2（同日連續共處橋接）**：`src/kokoro_link/data/prompts/post_turn/processor.txt` 新增連續共處／留宿區間規則並將 `src/kokoro_link/infrastructure/post_turn/llm_processor.py::_MAX_ADJUSTMENTS` 升至 `6`；`schedule_service.py::_bridge_continuous_shared_stay` 在 `not manual` 時自動將相鄰兩筆實體 `operator_confirmed_shared` 活動（間隔 `<= 4h`、同地點或晚間 `17:00+` 延伸過夜、中段無通勤／上班／上課／開會且未記憶化）的中段補標為 `operator_confirmed_shared`；（3）**Part 3（手動勾選）**：`src/kokoro_link/contracts/post_turn.py` 新增 `clear_operator_involvement`、`src/kokoro_link/application/dto/schedule.py` 與 `src/kokoro_link/api/routes/schedule.py` 支援 `shared_with_operator`；`frontend/src/utils/api/schedule.ts`、`frontend/src/components/PlayerScheduleCard.vue`、`frontend/src/components/SchedulePanel.vue` 與三語系 locales 加入「和我一起」勾選框。

| 層 | 檔案 |
|---|---|
| domain / contracts | `src/kokoro_link/domain/entities/schedule.py`、`src/kokoro_link/contracts/schedule_planner.py`、`src/kokoro_link/contracts/post_turn.py` |
| application / api | `src/kokoro_link/application/dto/schedule.py`、`src/kokoro_link/application/services/schedule_service.py`、`src/kokoro_link/application/services/proactive_dispatcher.py`、`src/kokoro_link/api/routes/schedule.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/schedule/llm_planner.py`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt` |
| frontend / i18n | `frontend/src/utils/api/schedule.ts`、`frontend/src/components/PlayerScheduleCard.vue`、`frontend/src/components/SchedulePanel.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts` |
| tests | `tests/unit/test_continuous_shared_stay_and_carryover.py`、`tests/unit/test_post_turn_schedule_adjustments.py` |

**相關 reference：** `CONTINUOUS_SHARED_STAY_AND_OVERNIGHT_CARRYOVER_REFERENCE.md`

---

### F-39 — NSFW 模式全面優化：女性向主動前戲節奏、外置範本、獨立採樣、本地單排程友好與 Telegram `/nsfw` 指令（I-47）

**類型：** feature / prompt / llm / messaging / frontend
**狀態：** KEEP

依據 2026-12-25 review 與 owner 決策（`Q1`–`Q5`、`L1`–`L3`），在不變更 DB schema（零 migration）與不改變 NORMAL 輸出（23 個 NORMAL `prompt_golden` 零 diff）前提下實作全五期優化（`NSFW_MODE_OPTIMIZATION_REFERENCE.md`）：（1）**Phase 1（外置範本與衝突修復）**：新增 6 份不可由玩家覆寫的外置範本（`src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_messaging.txt`、`src/kokoro_link/data/prompts/chat/nsfw_boundary_line.txt`、`src/kokoro_link/data/prompts/chat/nsfw_footer_anchor_stage.txt`、`src/kokoro_link/data/prompts/chat/nsfw_footer_anchor_messaging.txt`、`src/kokoro_link/data/prompts/dialogue/nsfw_safe_summary.txt`）並註冊於 `src/kokoro_link/infrastructure/prompts/registry.py`；`src/kokoro_link/infrastructure/prompt/sections/intimacy.py` 依 `stage`/`messaging` 分流並強化女性向主動推進、前戲與官能刺激（`IQ3_XXS` 高密度語句、性格化不 OOC）；`src/kokoro_link/infrastructure/prompt/sections/state.py` 改為裸數字搭配 `nsfw_boundary_line`；`register_blocks.py` 新增輕量親密語域；`src/kokoro_link/infrastructure/prompt/sections/dialogue.py` 放寬同場微反應衝突、追加尾端 recency 錨點；（2）**Phase 2（干擾抑制與 `novelty_gate` Option A）**：NSFW 靜音 `persona_curiosity`／`open_loops`／`due_promises`、豁免 `_maybe_defer_reply`；`llm_novelty_gate.py::_strip_soft_axes` 僅保留硬失敗軸（`PF-19` 安全：不新增佔位符）；（3）**Phase 3 & 5D（獨立採樣、上限覆寫與 Admin UI）**：`NsfwModeTarget` 新增 `sampling`、`local_friendly`、`max_tokens`、`request_timeout_seconds`、`max_history_messages`、`max_memories`（缺鍵相容、API absent 保留／`null` 清除）；`OpenAICompatibleChatModel.with_runtime_overrides` 套用 `max_tokens` 與 httpx `read` timeout；連動 `TurnStreamRelay` `detached_timeout_seconds`；`NsfwModeTargetSetting.vue` 與三語 i18n 新增設定表單；（4）**Phase 4A & 5A–5C（安全摘要與本地單排程友好化）**：`LLMNsfwSafeSummarizer` 加入 1 次退避重試、`nsfw.safe_summary` 診斷事件（解除 `PF-08`）與 `summarize_pair()` 單次合併 JSON（解析失敗退回串行單筆）；新增 `NsfwLocalExecutionGate`（短交易 CAS lease＋前台優先，串流開啟 prefill 前取得租約並於結束／錯誤／取消釋放）；`local_friendly=True` 時啟用 `resolve_nsfw_local_lean_context`（`nsfw_local_lean` 由 `13,306` 縮至 `5,229` chars）、`max_history_messages=12`／`max_memories=8`、跳過非必要前後台 LLM 呼叫並解鎖無圖真串流（同時修正 `default.py::build_parts` 漏傳 `nsfw_local_friendly` 與 `schedule.py::_schedule` 遺漏 `_loc` 定義）；（5）**Phase 4B（Telegram `/nsfw` 快捷指令）**：`MessagingDispatcher._maybe_handle_nsfw_command` 於授權後攔截精確 `/nsfw`、`/nsfw on`、`/nsfw off`（雲端模式拒絕、絕不寫入 `messages`）。

| 層 | 檔案 |
|---|---|
| api / bootstrap / contracts | `src/kokoro_link/api/routes/nsfw_mode.py`、`src/kokoro_link/api/routes/chat.py`、`src/kokoro_link/bootstrap/container.py`、`src/kokoro_link/contracts/llm.py`、`src/kokoro_link/contracts/novelty_gate.py` |
| application | `src/kokoro_link/application/services/nsfw_mode.py`、`src/kokoro_link/application/services/nsfw_local_gate.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/chat_turn_aux.py`、`src/kokoro_link/application/services/messaging_dispatcher.py` |
| infrastructure / prompts | `src/kokoro_link/infrastructure/dialogue/llm_safe_summary.py`、`src/kokoro_link/infrastructure/llm/openai_compatible.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/infrastructure/prompt/register_blocks.py`、`src/kokoro_link/infrastructure/prompt/llm_novelty_gate.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/prompt/sections/identity.py`、`src/kokoro_link/infrastructure/prompt/sections/intimacy.py`、`src/kokoro_link/infrastructure/prompt/sections/registry.py`、`src/kokoro_link/infrastructure/prompt/sections/schedule.py`、`src/kokoro_link/infrastructure/prompt/sections/state.py`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_messaging.txt`、`src/kokoro_link/data/prompts/chat/nsfw_boundary_line.txt`、`src/kokoro_link/data/prompts/chat/nsfw_footer_anchor_stage.txt`、`src/kokoro_link/data/prompts/chat/nsfw_footer_anchor_messaging.txt`、`src/kokoro_link/data/prompts/dialogue/nsfw_safe_summary.txt` |
| frontend / i18n / tests | `frontend/src/utils/api/system.ts`、`frontend/src/components/NsfwModeTargetSetting.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_nsfw_mode_optimization_i47.py`、`tests/unit/test_nsfw_mode_routes.py`、`tests/unit/test_prompt_builder_state_behavior.py`、`tests/unit/prompt_golden/` |

**相關 reference：** `NSFW_MODE_OPTIMIZATION_REFERENCE.md`

---

### F-40 — 統一供應商資源槽排程器（`ResourceSlotGate`）與跨進程排程整理（I-49）

**類型：** infrastructure / scheduling / llm / media / i18n
**狀態：** KEEP

依據 2026-12-25 盤點與 owner 確認，在不新增 DB migration（`alembic_version` 維持 `r3l4ev0l10066`）前提下，將分散於 4 個容器的 LLM／Image／Embedder 並發與優先權收斂至統一供應商出口閘門（`UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md`）：（1）**連線層資源欄位**：`catalog.py` 於 `custom_openai_compatible`、`local_openai_compatible`、`comfyui`、`comfyui_workflow`、`custom_media_gateway` 新增選填 `max_concurrency`（`1..32`）與 `resource_pool`（slug `a-z0-9_-`），並於 `custom_openai_compatible`／`local_openai_compatible` 開放既有規範鍵 `timeout_seconds`（`10..1800`，接入 `OpenAICompatibleChatModel`）；`provider_connection_service.py` 驗證範圍，三語系 locales 補齊欄位說明；留空即維持雲端零開銷直通；（2）**跨進程 `ResourceSlotGate` 與 `P0–P4`**：重用 `background_runtime_leases`（`rslot:{h16}:{idx}`，90s TTL＋30s 心跳續期＋`asyncio.shield` 釋放）與 `app_runtime_settings`（`rwait:{h16}` 跨進程優先權信號），內建 per-task `_HELD_POOLS` 可重入守衛防死鎖，無 DB lease 時退回程序內 `asyncio.Condition`；（3）**Adapter 出口包裹**：新增 `GatedChatModel`（串流開啟 prefill 前持鎖、克隆覆寫保留包裹）、`GatedImageProvider`、`GatedEmbedder`；（4）**舊閘門收斂與上游整理**：`NsfwLocalExecutionGate` 委派至 `ResourceSlotGate`（維持 `local_friendly=True` 隱含單槽保護）；卸除孤兒 `LLMSerialisationGate` 接線並標註 deprecated；`release_claim` 擴充選填 `due_at`，`ShadowDryRunWorker` 遇 `P0`/`P1` 忙線將 `P4` 任務延後 `+30s` 且不扣 `attempt_count`；`WorldEventScheduler` 掛 `P4`；`chat_turn_aux` Wave 2 在 `is_single_slot=True` 時自動改串行；各主要入口補齊 `resource_priority_scope`；部署端同步將 Coolify `connector` 改為 `YURALUME_BACKGROUND_BACKEND=postgres`。

| 層 | 檔案 |
|---|---|
| contracts | `src/kokoro_link/contracts/resource_gate.py`、`src/kokoro_link/contracts/background_jobs.py`、`src/kokoro_link/contracts/image_profile.py` |
| application | `src/kokoro_link/application/services/resource_slot_gate.py`、`src/kokoro_link/application/services/nsfw_local_gate.py`、`src/kokoro_link/application/services/background_shadow_worker.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/chat_turn_aux.py`、`src/kokoro_link/application/services/messaging_dispatcher.py`、`src/kokoro_link/application/services/durable_chat_executor.py`、`src/kokoro_link/application/services/world_event_scheduler.py`、`src/kokoro_link/application/services/pending_follow_up_release.py`、`src/kokoro_link/application/services/fusion_story_service.py`、`src/kokoro_link/application/services/branching_drama_service.py`、`src/kokoro_link/application/services/character_image_service.py`、`src/kokoro_link/application/services/provider_connection_service.py` |
| infrastructure / api / bootstrap | `src/kokoro_link/infrastructure/llm/gated_model.py`、`src/kokoro_link/infrastructure/llm/openai_compatible.py`、`src/kokoro_link/infrastructure/llm/priority_gate.py`、`src/kokoro_link/infrastructure/image/gated_provider.py`、`src/kokoro_link/infrastructure/image/profile_registry.py`、`src/kokoro_link/infrastructure/embedder/gated_embedder.py`、`src/kokoro_link/infrastructure/provider_settings/catalog.py`、`src/kokoro_link/infrastructure/provider_settings/adapter_builders.py`、`src/kokoro_link/infrastructure/provider_settings/runtime_sync.py`、`src/kokoro_link/infrastructure/persistence/sa_background_jobs.py`、`src/kokoro_link/infrastructure/repositories/in_memory_background_jobs.py`、`src/kokoro_link/infrastructure/tools/comfyui/tool.py`、`src/kokoro_link/api/routes/chat.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend / i18n / tests | `frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`frontend/src/utils/api/observability.ts`、`frontend/src/components/observability/SchedulingMonitorPanel.vue`、`frontend/src/components/observability/ObservabilityPanel.vue`、`tests/unit/test_resource_slot_gate_i49.py`、`tests/unit/test_scheduling_observability_api.py` |

**相關 reference：** `UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md`

---

### F-41 — 創作專區（短篇小說／分歧劇場）NSFW 模式支援與本地單槽重新排程（I-48）

**類型：** feature / studio / nsfw / llm / media / scheduling / frontend
**狀態：** KEEP

在 `I-49`（`F-40`）統一資源槽基礎上，零 DB migration 補齊創作專區 NSFW 路由與本地單槽排程（`STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md`，含 v2.1 線上實測修正）：（1）**作品級 NSFW 快照與 TTL 隔離**：新增 `studio_nsfw_store.py`（重用 `app_runtime_settings` `studio_nsfw:fusion:{id}` / `studio_nsfw:drama:{id}` 鎖定 `content_mode`），建立前同步檢核（雲端鎖定 403、未配置目標 400），全程讀 `configured_target` 不受聊天 30m TTL 影響，`normal` 作品維持不吃全域 NSFW 路由；（2）**8 執行器全本地路由、3 份外置範本與 NSFW 去 AI 腔拆分**：全部 8 個創作執行器接通 `character` / `content_tolerance` / `nsfw_target` runtime overrides（`max_tokens >= 2048` 地板、正文優先套用 `nsfw_target.sampling`、保留 `GatedChatModel` 包裹與隱含單槽兜底）；v2.1 起 NSFW 作品一律固定走本地 NSFW 目標（大綱／分歧／語氣分類不再送往會洗白劇情的雲端模型，強化成人向大綱指引）；新增 `src/kokoro_link/data/prompts/fusion/nsfw_planner.txt`、`src/kokoro_link/data/prompts/fusion/nsfw_writer.txt`、`src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_interact_addon.txt`，並拆分 `render_fiction_prose_block(..., nsfw=True)` 移除「旁白克制／兩段克制」與親密身體部位禁令＋開頭結尾雙錨定；（3）**自架生圖接通與停圖絕不 fallback（`Q4`）**：`container.py::_build_scene_image_port` 在自架 `ActiveImageProvider.has_registered_profiles()` 為真時接通 `ActiveProviderSceneImageAdapter`，擴充作品級 `content_mode="nsfw"` 圖片路由（讀 `configured_target`，`image_profile_id=None` 時預生圖靜默跳過、手動重繪回 `SceneImageUnavailable`）；（4）**單槽自適應調度、包裝鏈透傳與防 Cloudflare `524`（v2.1）**：補齊 `BranchingDramaService.start_session` `P0_INTERACTIVE_CHAT` scope、`MeteredChatModel` / `ScriptNormalizingChatModel` 透傳 `is_single_slot` / `resource_slot_policy` / `with_*_overrides`，以及 `OpenAICompatibleChatModel` 單槽 SSE `stream_collect_for_generate`；`is_single_slot or (nsfw and local_friendly)` 時，短篇小說自動建立改直出（0 輪潤稿）、手動潤飾限 1 輪 `spot_only`，分歧劇場降為 `concurrency=1`、`initial_outline_depth=1`、`prefetch_depth=1`、跳過同步 `_review_and_polish`；（5）**前端與三語 i18n**：新增 `StudioNsfwOptions.vue`（v2.1 移除玩家端執行模式切換，僅保留單一 NSFW 勾選），接通 `FusionStoryPage.vue` / `BranchingDramaPage.vue`。

| 層 | 檔案 |
|---|---|
| contracts / domain | `src/kokoro_link/contracts/active_image.py`、`src/kokoro_link/contracts/scene_image.py`、`src/kokoro_link/domain/entities/branching_drama.py` |
| application | `src/kokoro_link/application/services/studio_nsfw_store.py`、`src/kokoro_link/application/services/active_image_provider.py`、`src/kokoro_link/application/services/fusion_character_brief.py`、`src/kokoro_link/application/services/fusion_story_service.py`、`src/kokoro_link/application/services/fusion_story_planner.py`、`src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/application/services/fusion_story_critic.py`、`src/kokoro_link/application/services/fusion_story_polisher.py`、`src/kokoro_link/application/services/branching_drama_service.py`、`src/kokoro_link/application/services/branching_drama_planner.py`、`src/kokoro_link/application/services/branching_drama_director.py`、`src/kokoro_link/application/services/branching_drama_critic.py`、`src/kokoro_link/application/services/branching_drama_polisher.py`、`src/kokoro_link/application/dto/fusion_story.py`、`src/kokoro_link/application/dto/branching_drama.py` |
| infrastructure / api / bootstrap | `src/kokoro_link/infrastructure/prompt/studio_sampling.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/infrastructure/image/active_provider_scene_image.py`、`src/kokoro_link/infrastructure/image/comfy_scene_image.py`、`src/kokoro_link/data/prompts/fusion/nsfw_planner.txt`、`src/kokoro_link/data/prompts/fusion/nsfw_writer.txt`、`src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_interact_addon.txt`、`src/kokoro_link/api/routes/fusion_story.py`、`src/kokoro_link/api/routes/branching_drama.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend / i18n / tests | `frontend/src/components/studio/StudioNsfwOptions.vue`、`frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、`frontend/src/types/fusionStory.ts`、`frontend/src/types/branchingDrama.ts`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_studio_nsfw_and_local_i48.py` |

**相關 reference：** `STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md`

---

### F-42 — 女性向美學／PO18 文風融合（`mio的生巧克力v1.0`）與 SFW／NSFW × 雲端／本地 2×2 分層（I-50）

**類型：** feature / studio / chat / nsfw / prompt / frontend
**狀態：** KEEP

抽離 `mio的生巧克力v1.0.mio.json`（ChocoChip 1.5）之女性向精華（繁體去醫學化 PO18 動詞名詞詞庫、魚骨寫作法不水時間軸、美型肖像與材質光影、擬聲詞融入正文、色氣粗口／內心反差開關與防崩人設底線），剔除英文 `Pre-analysis` COT、正則隱藏、Jailbreak／無視年齡條文與 `<Comments>`／`<Theater>`，零 DB migration 落地於創作專區與聊天同場：（1）**SFW／NSFW 獨立文風預設**：`src/kokoro_link/infrastructure/prompt/studio_writing_style.py` 新增 2 個 SFW 女性向預設（`jinjiang_portrait`、`literary_sensual`）與 3 個 NSFW PO18 預設（`po18_intense`、`po18_sweet`、`po18_dark_tension`）＋ `StudioNsfwStyleOptions` 3 獨立開關；`studio_writing_style_store.py` 拆分 `studio_style:default:{uid}` 與 `studio_style:nsfw_default:{uid}`，API `GET/PUT /api/v1/studio/writing-style?mode=sfw|nsfw` 向後相容；（2）**雲端／本地自動分層**：`StudioExecutionPlan.model_tier` 依 `is_single_slot` 自動切換 `cloud` 完整版與 `local` 精簡版（`literary_sensual` 本地自動降維防偽文青）；（3）**聊天同場與起幕強化**：SFW `stage` 預設附 `src/kokoro_link/data/prompts/chat/stage_aesthetic_hint.txt`（`messaging` 位元組不變）；NSFW `stage` 升級 `src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage.txt`（雲端完整版）並新增 `src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage_local.txt`（`local_friendly=True` 本地精簡版）；微調 `src/kokoro_link/data/prompts/chat/nsfw_intimacy_messaging.txt` 與 `llm_scene_opener.py`；（4）**前端與三語 i18n**：`StudioWritingStylePicker.vue` 依 `contentMode` 自動切換 SFW／NSFW 文風組與 3 個獨立開關。

| 層 | 檔案 |
|---|---|
| data（範本） | `src/kokoro_link/data/prompts/chat/stage_aesthetic_hint.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage_local.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_messaging.txt` |
| infrastructure / application / api | `src/kokoro_link/infrastructure/prompt/studio_writing_style.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/prompt/sections/intimacy.py`、`src/kokoro_link/infrastructure/story/llm_scene_opener.py`、`src/kokoro_link/application/services/studio_writing_style_store.py`、`src/kokoro_link/application/dto/studio_writing_style.py`、`src/kokoro_link/api/routes/studio_jobs.py`、`src/kokoro_link/application/services/studio_nsfw_store.py`、`src/kokoro_link/application/services/fusion_story_service.py`、`src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/application/services/fusion_story_polisher.py`、`src/kokoro_link/application/services/branching_drama_service.py`、`src/kokoro_link/application/services/branching_drama_director.py`、`src/kokoro_link/application/services/branching_drama_polisher.py` |
| frontend / i18n / tests | `frontend/src/utils/api/studioWritingStyle.ts`、`frontend/src/components/studio/StudioWritingStylePicker.vue`、`frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_chocolate_style_split_i50.py` |

**相關 reference：** `CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md`

---

### F-43 — 跨供應商採樣參數護欄、SSE 過載重試與創作專區雲端防截斷續寫（I-54）

**類型：** infrastructure / llm / studio
**狀態：** KEEP

參考 `mios-room` 的模型參數防護與防截斷經驗，零 DB migration 補強 LLM adapter 與創作專區長篇寫手（`TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`，Track A）：（1）`AnthropicChatModel` 加入單一採樣器護欄（`temperature` 夾限 `[0.0, 1.0]`，兩者同設時省略 `top_p`；thinking 省略兩者），並以實例共享 `_sampling_unsupported_models` 在收到 HTTP `400` 時自動退回一次移除採樣參數並記憶；（2）`OpenAICompatibleChatModel` 完整保留 `_LearnedQuirks` 與 `_max_tokens_param`，新增 `OpenAICompatibleStreamError`、`_parse_sse_error`（忽略 `"error": null` 健康 chunk、解析非空錯誤與可重試分類）、`generate_with_finish()` 與首字前（`chars == 0`）過載單次重試（HTTP `{429, 502, 503, 529}` 或 retryable SSE error，退避 `min(retry_after or 1.5, 3.0)s`）；（3）`GatedChatModel`、`ScriptNormalizingChatModel`、`MeteredChatModel` 透傳 `generate_with_finish()`；（4）`studio_sampling.py` 新增 `has_unclosed_code_fence`、`stitch_continuation` 與選用 `auto_continue_on_truncation`（最多 1 次續寫，單槽本地或 `nsfw_target.local_friendly=True` 自動關閉，一般聊天永不啟用），僅掛於 `fusion_story_writer.py` 與 `branching_drama_director.py` 散文生成路徑。

| 層 | 檔案 |
|---|---|
| infrastructure / llm | `src/kokoro_link/infrastructure/llm/anthropic.py`、`src/kokoro_link/infrastructure/llm/openai_compatible.py`、`src/kokoro_link/infrastructure/llm/gated_model.py`、`src/kokoro_link/infrastructure/llm/script_normalizer.py`、`src/kokoro_link/infrastructure/usage/llm_metering.py` |
| infrastructure / prompt | `src/kokoro_link/infrastructure/prompt/studio_sampling.py` |
| application | `src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/application/services/branching_drama_director.py` |
| tests | `tests/unit/test_llm_param_compat_and_stream_i54.py` |

**相關 reference：** `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`

---

### F-44 — 角色級「作者註」與輕量回覆偏好開關（I-52）

**類型：** feature / prompt / api / frontend
**狀態：** KEEP

在不動 DB schema（零 migration）且保持 `stable_prefix` 與 24/24 `prompt_golden/` 位元組不變前提下，提供玩家角色級的輕量對話微調（`TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`，Track B）：（1）`app_runtime_settings` KV 鍵 `char_reply_style:{character_id}` 存放最多 300 字 `author_note`、7 個開關（`no_godmoding`、`more_dialogue`（`stage_only`）、`shorter_replies`、`more_proactive`、`listen_first`、`male_focus_otome`、`anti_cliche_bias`）與 `applies_to_nsfw`（預設 `False`；若勾選且 `nsfw_local_friendly=True` 自動精簡為最多 2 項 / 120 字）；（2）新增 volatile 區段 `author_note_and_preferences` 置於 `latest_user_message` 與 `character_voice_anchor` 之間（空設定不輸出任何字元）；（3）API `GET/PUT /api/v1/characters/{character_id}/reply-style` 驗證角色擁有權；（4）前端 `CharacterReplyStylePanel.vue` 同時掛於角色設定摺疊區與聊天室「⋯」選單快捷彈窗，並補齊三語系 i18n。

| 層 | 檔案 |
|---|---|
| infrastructure / prompt | `src/kokoro_link/infrastructure/prompt/character_reply_style.py`、`src/kokoro_link/infrastructure/prompt/sections/order.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/prompt/default.py` |
| application / api | `src/kokoro_link/application/services/character_reply_style_store.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/api/routes/character_reply_style.py`、`src/kokoro_link/api/app.py` |
| frontend / i18n / tests | `frontend/src/utils/api/characterReplyStyle.ts`、`frontend/src/components/CharacterReplyStylePanel.vue`、`frontend/src/components/CharacterSettingsSection.vue`、`frontend/src/components/ChatPanel.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_character_reply_style_i52.py` |

**相關 reference：** `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`

---

### F-45 — 混合詞法記憶檢索、Embedder 逾時快取、硬事實證據守衛與 NSFW 隔離收藏釘選（I-51）

**類型：** feature / memory / prompt / api / frontend
**狀態：** KEEP

Phase 1 零 DB migration 升級記憶召回與事實可靠性（`TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`，Track C）：（1）`chat_service.py::_embed_query` 包裹 `2.5s` 逾時護欄（事件 `memory.query_embed_timeout`）與 64 筆 / 120s TTL `OrderedDict` LRU 快取；（2）新增純函式 `lexical_ranker.py`（中文 2-gram、停用詞、`[a-z0-9_]{2,}`、同義詞群、IDF＋長度阻尼），`ranker.py::rank_hybrid` 新增可選 `query_text`＋`lexical_weight=0.12` RRF 加成（保留 `F-31` 24h 高顯著度保底槽）與 `rank_lexical_fallback`（`0.45 * lex + 0.35 * salience + 0.20 * recency`），`_select_memories` 僅撈有界近 `120` 筆候選池（零全表掃描）；（3）`post_turn` 提示與 `llm_processor.py` 新增 `fact_type`（`event` / `statement` / `state` / `hard_fact`）與 `evidence_quote` 逐字證據校驗，未通過驗證的 `hard_fact` 將 `salience` 壓至 `<= 0.45` 並記錄 `memory.evidence_unverified`（不誤殺普通情節記憶）；（4）新增 `pinned_memory_store.py` 與 `GET/POST/DELETE /api/v1/characters/{character_id}/pinned-excerpts`（KV `pinned_excerpts:{character_id}`，每角上限 3 則 / 200 字，寫入時鎖定不可變 `content_mode`）；`ChatService._load_pinned_memory_lines` 採雙重閘門（須同時符合 `content_tolerance == "community"` 與 `routing_content_tolerance == "community"`），嚴防自訂／社群主模型在 NORMAL 回合帶入 NSFW 收藏摘錄；前端提供 `PinnedExcerptsPanel.vue`（掛於記憶瀏覽面板）與聊天氣泡 ★ 快捷收藏彈窗。

| 層 | 檔案 |
|---|---|
| infrastructure / memory | `src/kokoro_link/infrastructure/memory/lexical_ranker.py`、`src/kokoro_link/infrastructure/memory/ranker.py` |
| infrastructure / post_turn / prompt | `src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/infrastructure/prompt/sections/context.py`、`src/kokoro_link/infrastructure/prompt/sections/state.py`、`src/kokoro_link/infrastructure/prompt/default.py` |
| application / api | `src/kokoro_link/application/services/pinned_memory_store.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/api/routes/pinned_excerpts.py`、`src/kokoro_link/api/app.py` |
| frontend / i18n / tests | `frontend/src/utils/api/pinnedExcerpts.ts`、`frontend/src/components/PinnedExcerptsPanel.vue`、`frontend/src/components/MemoryBrowserPanel.vue`、`frontend/src/components/ChatBubble.vue`、`frontend/src/components/ChatPanel.vue`、`frontend/src/i18n/locales/zh-TW.ts`、`frontend/src/i18n/locales/en-US.ts`、`frontend/src/i18n/locales/ja-JP.ts`、`tests/unit/test_memory_hybrid_and_evidence_i51.py` |

**相關 reference：** `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`

---

### F-46 — 主備 API 自動故障轉移、TTFT 逾時、斷路器與 SFW 圖片備援（I-07）

**類型：** feature / infrastructure / llm / image / admin
**狀態：** KEEP

零 DB migration 新增主備 API 輪換與故障轉移保護（`PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md`，全案採用選項 A）：（1）`app_runtime_settings` KV 鍵 `provider_failover_policy` 儲存全域與 per-feature LLM 備援鏈、單獨 `nsfw_chain`（空＝絕不 fallback 到正常／雲端模型）與 SFW 圖片備援鏈（含 `I-43` 同 profile 重試 1 次與備援 profile 切換）；（2）新增記憶體斷路器 `ProviderCircuitBreaker`（`N=2` 次連續可重試失敗後熔斷 `60s`、`half_open` 單請求探測）；（3）新增 `FailoverChatModel`（首字前 TTFT 逾時：雲端 `25s`／本地單槽 `90s`，串流開始吐字後不切換）與 `FailoverImageProvider`（僅限 SFW），由 `PreferenceBackedActiveLLMProvider` 與 `PreferenceBackedActiveImageProvider` 自動包裝；（4）提供管理員 API `GET/PUT /api/v1/system/failover-policy`（含即時斷路器快照）與後台元件 `FailoverPolicySetting.vue`（掛於 `ModelsAdminPage.vue`）。

| 層 | 檔案 |
|---|---|
| infrastructure | `src/kokoro_link/infrastructure/llm/circuit_breaker.py`、`src/kokoro_link/infrastructure/llm/failover_model.py`、`src/kokoro_link/infrastructure/image/failover_provider.py` |
| application / api | `src/kokoro_link/application/services/failover_policy_store.py`、`src/kokoro_link/application/services/active_llm_provider.py`、`src/kokoro_link/application/services/active_image_provider.py`、`src/kokoro_link/bootstrap/container.py`、`src/kokoro_link/api/routes/failover_policy.py`、`src/kokoro_link/api/app.py` |
| frontend / i18n / tests | `frontend/src/utils/api/failoverPolicy.ts`、`frontend/src/components/FailoverPolicySetting.vue`、`frontend/src/pages/admin/ModelsAdminPage.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`、`tests/unit/test_provider_failover_i07.py` |

**相關 reference：** `PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md`

---

### F-47 — LumeGram AI 路人／網民圍觀留言與樓中樓互動（I-58）

**類型：** feature / feed / prompt / api / frontend
**狀態：** KEEP

零 DB migration 為角色自己的 LumeGram 貼文加入可互動 AI 路人圍觀留言，並與真實 `feed_comments`／`memory_items` 嚴格隔離（`LUMEGRAM_NPC_NETIZEN_COMMENTS_I58_REFERENCE.md`，全案採用選項 A）：（1）KV 鍵 `feed_netizens:{character_id}`（每角滾動保留 40 篇）與 `feed_netizen_settings:{character_id}`（預設關閉）；（2）新增 `feature_key = "feed_netizen_comments"` / `"feed_netizen_reply"` 與模板 `src/kokoro_link/data/prompts/feed/netizen_comments.txt`、`src/kokoro_link/data/prompts/feed/netizen_reply.txt`，依 `world_awareness_enabled` 自動切換現代網民或異世界傳聞語境，自架於貼文發布後 fail-soft 背景生成（0–1 則可選角色回覆）；（3）API 擴充 `src/kokoro_link/api/routes/feed.py` 四支端點並驗證角色擁有權；（4）前端 `FeedNetizenComments.vue` 掛於 `FeedCard.vue`（明顯標註 AI 虛構圍觀），`FeedNetizenSetting.vue` 掛於角色設定區。

| 層 | 檔案 |
|---|---|
| prompts | `src/kokoro_link/data/prompts/feed/netizen_comments.txt`、`src/kokoro_link/data/prompts/feed/netizen_reply.txt` |
| application / api | `src/kokoro_link/application/services/feed_netizen_store.py`、`src/kokoro_link/application/services/feed_netizen_service.py`、`src/kokoro_link/application/services/feed_composer_service.py`、`src/kokoro_link/application/services/feature_keys.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/api/routes/feed.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend / i18n / tests | `frontend/src/utils/api/feedNetizens.ts`、`frontend/src/components/FeedNetizenComments.vue`、`frontend/src/components/FeedNetizenSetting.vue`、`frontend/src/components/FeedCard.vue`、`frontend/src/components/CharacterSettingsSection.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`、`tests/unit/test_feed_netizen_comments_i58.py` |

**相關 reference：** `LUMEGRAM_NPC_NETIZEN_COMMENTS_I58_REFERENCE.md`

---

### F-48 — 聊中互動社群趣帖卡片、LLM 意圖路由與樓中樓回覆（I-55）

**類型：** feature / chat / prompt / api / frontend
**狀態：** KEEP

零 DB migration 在主聊天中新增虛構社群趣帖分享卡片與樓中樓互動（`IN_CHAT_COMMUNITY_NOTE_I55_REFERENCE.md`，全案採用選項 A）：（1）KV 鍵 `community_notes:{character_id}`（滾動保留 30 則）與 `community_note_settings:{character_id}`（預設關閉），內容永不寫入 `memory_items`；（2）新增 `feature_key = "community_note_intent"` / `"community_note_reply"`，語意路由純 LLM（絕無關鍵字正則），NSFW 或本地單槽自動跳過並保留 `⋯` 手動觸發（`force_community_note=true`）；（3）新增 volatile prompt 區段 `community_note_directive`（置於 `author_note_and_preferences` 之前，`prompt_golden/` 24/24 位元組不變）；解析與剝離 `<share_note>...</share_note>` 後轉為 `MessageAttachment(kind="community_note")`，聊天氣泡前端同步剝除未閉合串流標籤，Telegram 等外部通道自動純文字降級；（4）回流主聊天互動摘要上限 500 字並明標「虛構社群貼文素材，非角色或玩家經歷」。

| 層 | 檔案 |
|---|---|
| prompts | `src/kokoro_link/data/prompts/chat/community_note_directive.txt`、`src/kokoro_link/data/prompts/chat/community_note_reply.txt`、`src/kokoro_link/infrastructure/prompt/sections/{order,context,dialogue}.py`、`src/kokoro_link/infrastructure/prompt/default.py` |
| application / api | `src/kokoro_link/application/services/community_note_store.py`、`src/kokoro_link/application/services/community_note_service.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/messaging_dispatcher.py`、`src/kokoro_link/application/dto/chat.py`、`src/kokoro_link/api/routes/community_notes.py`、`src/kokoro_link/api/app.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend / i18n / tests | `frontend/src/utils/api/communityNotes.ts`、`frontend/src/components/CommunityNoteCard.vue`、`frontend/src/components/CommunityNoteSetting.vue`、`frontend/src/components/CharacterSettingsSection.vue`、`frontend/src/components/ChatBubble.vue`、`frontend/src/components/ChatPanel.vue`、`frontend/src/types/chat.ts`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`、`tests/unit/test_community_notes_i55.py` |

**相關 reference：** `IN_CHAT_COMMUNITY_NOTE_I55_REFERENCE.md`

---

### F-49 — 創作專區「按行選段配圖」Paintbox 與歷史圖庫（I-56）

**類型：** feature / studio / media / api / frontend
**狀態：** KEEP

零 DB migration 為短篇小說（Fusion Story）與分歧劇場（Branching Drama）新增段落級插圖佇列與版本畫箱（`STUDIO_PAINTBOX_ILLUSTRATION_I56_REFERENCE.md`，全案採用選項 A，NovelAI 列入 Phase 2）：（1）KV 鍵 `paintbox:{scope}:{target_id}`（`scope` ∈ `{"fusion", "drama"}`），每錨點上限 5 版（支援淘汰最舊非啟用版）、每作品上限 40 張，並以 `excerpt_hash = sha256(normalized)[:12]` 標記原文更新過期徽章；（2）新增 `feature_key = "studio_paintbox_prompt"` 與 `src/kokoro_link/data/prompts/studio/paintbox_prompt.txt`，**NSFW Fail-Closed**：NSFW 作品提煉畫面必帶 `content_tolerance="community"` 與 `character=characters[0]`，生圖遇到 `image_profile_id=None` 或無可用 NSFW profile 時直接拒絕且絕不 fallback；（3）背景佇列強制單作品串行（`concurrency=1`），單張標 `P1_INTERACTIVE_MEDIA`、批次（≥2）標 `P3_STUDIO_BATCH`，支援取消等待中任務與 `ObjectStoragePort` 同步刪檔；（4）`src/kokoro_link/api/routes/paintbox.py` 提供 7 支受保護端點（角色擁有權驗證＋圖片 MIME 白名單與 `nosniff`）；前端 `PaintboxDrawer.vue`／`PaintboxInlineImage.vue` 掛於 `FusionStoryViewer.vue` 與 `BranchingDramaPlayer.vue`。

| 層 | 檔案 |
|---|---|
| prompts | `src/kokoro_link/data/prompts/studio/paintbox_prompt.txt` |
| application / api | `src/kokoro_link/application/services/paintbox_store.py`、`src/kokoro_link/application/services/paintbox_service.py`、`src/kokoro_link/application/services/feature_keys.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/api/routes/paintbox.py`、`src/kokoro_link/api/app.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend / i18n / tests | `frontend/src/utils/api/paintbox.ts`、`frontend/src/components/studio/PaintboxDrawer.vue`、`frontend/src/components/studio/PaintboxInlineImage.vue`、`frontend/src/components/fusion-story/FusionStoryViewer.vue`、`frontend/src/components/branching-drama/BranchingDramaPlayer.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`、`tests/unit/test_studio_paintbox_i56.py` |

**相關 reference：** `STUDIO_PAINTBOX_ILLUSTRATION_I56_REFERENCE.md`
