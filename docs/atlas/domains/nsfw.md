---
doc: nsfw
tier: atlas
verified_at_commit: 6da0c57
verified_at: 2026-11-22
sources:
  - src/kokoro_link/application/services/nsfw_mode.py
  - src/kokoro_link/application/services/nsfw_local_gate.py
  - src/kokoro_link/application/services/studio_nsfw_store.py
  - src/kokoro_link/application/services/messaging_dispatcher.py
  - src/kokoro_link/domain/value_objects/content_flow.py
  - src/kokoro_link/domain/entities/conversation.py
  - src/kokoro_link/contracts/nsfw_safe_summary.py
  - src/kokoro_link/contracts/novelty_gate.py
  - src/kokoro_link/infrastructure/dialogue/llm_safe_summary.py
  - src/kokoro_link/infrastructure/llm/openai_compatible.py
  - src/kokoro_link/api/routes/nsfw_mode.py
  - src/kokoro_link/application/services/active_llm_provider.py
  - src/kokoro_link/application/services/active_image_provider.py
  - src/kokoro_link/infrastructure/prompt/default.py
  - src/kokoro_link/infrastructure/prompt/register_blocks.py
  - src/kokoro_link/infrastructure/prompt/llm_novelty_gate.py
  - src/kokoro_link/infrastructure/prompt/sections/context.py
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py
  - src/kokoro_link/infrastructure/prompt/sections/identity.py
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py
  - src/kokoro_link/application/services/studio_writing_style_store.py
  - src/kokoro_link/infrastructure/prompt/sections/intimacy.py
  - src/kokoro_link/infrastructure/prompt/sections/order.py
  - src/kokoro_link/infrastructure/prompt/sections/registry.py
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py
  - src/kokoro_link/infrastructure/prompt/sections/state.py
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py
  - frontend/src/composables/useNsfwMode.ts
  - frontend/src/components/NsfwModeTargetSetting.vue
  - frontend/src/components/NsfwStructuralFeaturesFields.vue
  - frontend/src/utils/nsfwStructuralFeatures.ts
symbols:
  - src/kokoro_link/application/services/nsfw_mode.py::NsfwModeService
  - src/kokoro_link/application/services/nsfw_mode.py::NsfwModeTarget
  - src/kokoro_link/application/services/nsfw_local_gate.py::NsfwLocalExecutionGate
  - src/kokoro_link/application/services/studio_nsfw_store.py::StudioNsfwConfig
  - src/kokoro_link/application/services/messaging_dispatcher.py::_maybe_handle_nsfw_command
  - src/kokoro_link/domain/value_objects/content_flow.py::sanitize_messages_for_tolerance
  - src/kokoro_link/domain/value_objects/content_flow.py::content_tolerance_for_route
  - src/kokoro_link/application/services/active_llm_provider.py::_nsfw_target_for
  - src/kokoro_link/application/services/chat_service.py::_routed_to_nsfw_target
  - src/kokoro_link/application/services/chat_service.py::_content_tolerance_for_model
  - src/kokoro_link/api/routes/nsfw_mode.py::set_admin_nsfw_mode_target
  - src/kokoro_link/domain/entities/conversation.py::MessageContentMode
  - src/kokoro_link/contracts/nsfw_safe_summary.py::NsfwSafeSummaryPort
  - src/kokoro_link/infrastructure/dialogue/llm_safe_summary.py::LLMNsfwSafeSummarizer
  - src/kokoro_link/infrastructure/llm/openai_compatible.py::OpenAICompatibleChatModel
  - src/kokoro_link/infrastructure/prompt/llm_novelty_gate.py::_strip_soft_axes
  - src/kokoro_link/api/routes/nsfw_mode.py::get_nsfw_mode_preference
  - src/kokoro_link/infrastructure/prompt/default.py::DefaultPromptContextBuilder
  - src/kokoro_link/infrastructure/prompt/sections/context.py::RailsContext
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_instructions_footer
  - src/kokoro_link/infrastructure/prompt/sections/identity.py::_core_principles
  - src/kokoro_link/infrastructure/prompt/sections/intimacy.py::_intimacy_directive
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py::StudioNsfwStyleOptions
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py::render_studio_writing_style_block
  - src/kokoro_link/application/services/studio_writing_style_store.py::read_default_nsfw_studio_writing_style
  - src/kokoro_link/infrastructure/prompt/sections/registry.py::resolve_nsfw_local_lean_context
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py::_schedule
  - src/kokoro_link/infrastructure/prompt/sections/state.py::_render_state_behavior_block
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_render_content_mode_context
---

# NSFW／內容流

## 職責

把「這一則訊息屬於哪種內容流」變成一組**寫入時的事實標記**，並據此決定：

1. 這一回合由哪個 LLM provider／model 產生
2. 圖片生成走哪個 profile（或直接拒絕）
3. 歷史紀錄送往 frontier provider 前要不要清洗

核心立場：**不做內容偵測**。`content_flow.py` 檔頭明寫
「They do not inspect text content and must not grow keyword-based
detection.」。所有分流都建立在使用者手動開啟的 mode 上，不是對文字的推論。

## 不屬於這一層的事

- 任何形式的年齡驗證、同意確認、使用者資料標記 — 目前**不存在**。唯一的守門
  條件是「Admin 已配置 target」。
- 圖片內容審查。生成出的圖片不做二次檢查。
- 計費。摘要呼叫走 `FEATURE_NSFW_SAFE_SUMMARY`，計費機制屬 routing／usage 層。

## 三層狀態模型

| 層 | 範圍 | 存放 | 程式位置 |
|---|---|---|---|
| 使用者開關 | per-user | `preferences` 鍵 `nsfw_mode` | `nsfw_mode.py::_read` |
| Admin 目標 | 全站唯一 | `preferences` 鍵 `nsfw_mode_target` | `nsfw_mode.py::get_global_target` |
| 訊息標記 | per-message | `messages.content_mode` + `safe_summary` | `conversation.py` |

三層刻意分離。開關是個人狀態，路由目標是安裝層級設定，而「這則訊息屬於哪種
內容流」是不可回填的寫入事實。

## 生命週期

```mermaid
stateDiagram-v2
    [*] --> Disabled
    Disabled --> Active: enable()
    Active --> Active: refresh_activity()
    Active --> Expired: now >= last_activity + TTL
    Active --> Disabled: disable()
    Expired --> Active: enable()
    Expired --> [*]
```

- TTL 預設 30 分鐘（`NSFW_MODE_DEFAULT_TTL_SECONDS`），下限硬夾 60 秒。
- **惰性判定**：沒有背景排程器打掃。`get_status()` 每次重算
  `last_activity_at + ttl < now`（`_status_from_raw`）。
- 每次寫入訊息時 `chat_service._content_mode_for_character` 會呼叫
  `refresh_activity()` 續命。
- 事件日誌（`enabled` / `disabled` / `expired`）只留最近 50 筆，
  以 `last_activity_at` 去重避免重複寫 expired（`_append_event_to_raw`）。
- `usage_metrics()` 從事件串流反推次數與平均開啟秒數。

## 路由優先序

`active_llm_provider.py` 在任何 feature 路由之前先問 NSFW。判斷只走
**單一 helper** `_nsfw_target_for(feature_key, character)`，四個分支點
（`resolve_model_id`、`_read_preferred_provider`、`_maybe_bind_reasoning`、
`_maybe_bind_vision`）都呼叫它，所以同一回合的 model、routing source 與
reasoning 不會來自不同 provider。

| 條件 | routing_source | 結果 |
|---|---|---|
| mode 開啟，feature **不在** `structural_features` | `nsfw_mode` | 用 target 的 provider/model |
| mode 開啟，feature **在** `structural_features` | 正常值（`active_model` 等） | 走正常路由 |
| feature 未列入（含日後新增） | `nsfw_mode` | 留在 target（fail-closed） |
| mode 關閉但訊息已標記 | `nsfw_content` | 改用**已配置但未啟用**的 target |
| target provider 未註冊 | — | 拋錯，拒絕 fallback |
| mode 開啟且 `image_profile_id is None` | `nsfw_mode` | 拒絕產圖 |
| mode 開啟但 image profile 已失效 | `nsfw_mode` | 拒絕產圖 |

`structural_features` 存在 target 的 `preferences` JSON 內（缺鍵＝空
tuple，舊設定不需遷移）。API 未帶此欄位＝保留原值，`[]`＝清空——讓不認識
此欄位的舊前端存檔時不會默默把分流關掉。預設 11 個 key：排程規劃／天氣
偏移、劇情弧規劃／改編／季度判斷／重試判讀／完成記憶、動態貼文撰寫／
留言回覆、記憶合併、目標審核。灰區（翻譯、場景寫作、改寫、判讀、圖片／
影片）刻意不放行。設計：`NSFW_ROUTING_CARVE_OUT_REFERENCE.md`。

`image_profile_id: null` 是運營者明確選擇「NSFW 模式下不產圖」，不是未設定。
前端 `nsfwModeTarget.ts::NSFW_IMAGE_GENERATION_OFF` 只是 `<select>` 的哨兵字串，
存檔時轉回 null，永不進 payload。

`reasoning` 覆寫綁在 target 上；正常路由的 feature／group posture 不會帶過去。
被分流的 feature 則相反：它拿到的是自己正常路由的 reasoning posture
（同一 helper，所以與 model 一致）。

Rule B 例外：呼叫端明確帶 `content_tolerance=community` 時，即使 feature 在
`structural_features` 內，`nsfw_content` 分支仍會把呼叫改到**已配置但未啟用**
的 target。這是上游既有行為，未改動；分流不覆蓋它。

### 輔助呼叫的 tolerance 分離（PF-20 已修，查證於 2026-12-06）

`content_tolerance_for_llm_provider` 的 frontier 白名單只有六個 id
（`anthropic`、`gemini`、`google_gemini`、`openai`、`openrouter`、`xai`）。
**其他一律是 `community`**，包括每一個 `custom_openai_compatible*` 連線。
主聊天模型掛在中轉／自架 provider 時，主聊天本身的 `content_tolerance`
（`chat_service._content_tolerance_for_model`）為 `community`。

PF-20 修正前，三個輔助呼叫（`_load_register_profile`、`_novelty_context_factory`、
`_precompute_material_digest`／`_load_cached_prompt_material_digest`）直接吃進
主模型的 `content_tolerance`，導致在 NORMAL 回合也被 `active_llm_provider` 的
`nsfw_content` 分支劫持到已配置的 NSFW target（無視 `feature_models` 與
`structural_features`）。

**現狀（PF-20 已修）：**
- 與 `image_recognition` 對齊，這三個輔助呼叫在 `chat_service.py` 兩條回合路徑
  （串流與工具）以及 `_resolve_digest_content_tolerance` 改用內容模式驅動的
  `routing_content_tolerance = _content_tolerance_for_content_mode(content_mode)`
  （`NORMAL` → `frontier`、`NSFW` → `community`），不再借用主聊天 provider 的
  `content_tolerance`。
- `_load_register_profile` 與 `_novelty_context_factory` 在抽取近期訊息前都會先
  執行 `sanitize_messages_for_tolerance(..., content_tolerance=...)`，確保 NORMAL
  回合若歷史殘留舊 NSFW 訊息仍以 `safe_summary` 替換或丟棄（fail-closed）。
- 設計與驗證見 `docs/archive/AUX_LLM_NSFW_ROUTING_FIX_REFERENCE.md`（2026-12-12 Owner 實測驗證通過已結案）。

## 外送前清洗

`content_tolerance` 只有兩個值：

- `community` — 全放行（自架／本地／未知 provider）
- `frontier` — `anthropic` / `openai` / `gemini` / `xai` / `openrouter`，
  NSFW 內容不可見

兩個判斷函式分工：

| 函式 | 語意 | 用於 |
|---|---|---|
| `content_tolerance_for_llm_provider` | `content_mode == NSFW` 一律 community | 20+ 個既有外送點（未變） |
| `content_tolerance_for_route` | 只有**真的**走了 NSFW target 才 community，否則由實際 provider 決定 | `chat_service._content_tolerance_for_model` |

分流後這是必要的：被 cut-out 的任務在 NSFW 期間可能落到 frontier provider，
若沿用舊判定會拿到 community，露骨原文就不會被清洗。主聊天回合
（`_resolve_main_chat_model`）拿不到 target 時視為在 target 上，未知路由
不會放寬 tolerance。

`sanitize_messages_for_tolerance` 對 frontier 的處理：

1. 非 NSFW → 原樣通過
2. NSFW 且有 `safe_summary` → 換成摘要、清空 attachments、降級為 NORMAL
3. NSFW 但摘要為空 → **整則丟棄**（fail-closed）

這個函式被 20+ 個外送點呼叫，涵蓋主聊天、對話檢查點、排程、主動訊息
dispatcher、pending follow-up、story arc、場景收尾、支線、角色生活脈絡、
備份還原計畫。新增任何「把歷史餵給模型」的路徑都必須經過它。

另有 Rule B：`requires_community_routing_for_unreplaceable_nsfw` — 訊息被標記
卻還沒有摘要時，若 prompt 必須保留原文，強制改走社群模型。用於
`llm_follow_up_composer`、`llm_scheduled_promise_composer`。

## 安全摘要（查證於 2026-12-25，by Antigravity）

`LLMNsfwSafeSummarizer` 由外置範本 `dialogue/nsfw_safe_summary.txt` 載入指令，
把受限訊息改寫成保留情緒、關係進展、承諾與開放話題的繁中短句。輸入截斷 1600 字，
輸出上限 300 字。

- **重試與可觀測性（I-47，原 `PF-08` 已修）**：暫時性 LLM 例外會退避 0.5 秒重試一次；
  兩次皆失敗仍 fail-closed 回傳空字串（該訊息對 frontier 永久隱形），每次完成或失敗
  皆記錄結構化診斷事件 `nsfw.safe_summary`（不含原文）。
- **單次合併 JSON 摘要**：新增 `summarize_pair()` 以單次 LLM JSON 呼叫同時摘要
  user 與 assistant 兩則訊息，避免單槽本地模型遭遇 2 路並發；JSON 解析失敗時退回
  **串行**單筆 `summarize()`（絕不並發）。
- 產生時機：回合結束後非同步（`_schedule_nsfw_safe_summary_generation`），
  `local_friendly=True` 時透過 `NsfwLocalExecutionGate.background(...)` 排隊。

## 內容取向（查證於 2026-12-25，by Antigravity）

NSFW mode 不只換模型，也換**寫作方向**。`content_mode` 從 `chat_service` 的
既有 prelude（寫入時事實）一路傳到 `DefaultPromptContextBuilder.build()`／
`build_parts()` → `RailsContext.content_mode`（預設 `"normal"`），並支援 6 份外置
範本（`important=True`, `player_editable=False`）：

| 區塊 | 位置 | NORMAL | NSFW |
|---|---|---|---|
| `intimacy_directive` | `sections/intimacy.py::_intimacy_directive` | `[]`（整段不渲染） | 依 `_presence_frame_uses_texting_style` 與 `nsfw_local_friendly` 三向分流載入 `chat/nsfw_intimacy_stage.txt`（雲端完整美型＋魚骨＋PO18 詞庫）、`chat/nsfw_intimacy_stage_local.txt`（本地高密度精簡 PO18 詞庫，保住 −61% 瘦身）或 `chat/nsfw_intimacy_messaging.txt`（純文字訊息，禁 `*...*`）（`I-50` 更新於 2026-12-26，by Antigravity） |
| `state_behavior` 的「互動界線」 | `sections/state.py::_render_state_behavior_block` | 既有文字，逐字不變 | 四項數值改為裸數字（0–100，無冷淡評語），界線行載入自 `chat/nsfw_boundary_line.txt` |
| `turn_register` | `register_blocks.py::render_turn_register_block` | 既有 `register_guidance_*` | 輕量成人向親密模式語域行，不載入日常聊天／「溫柔必須賺得」規範 |
| `instructions_footer` 尾端錨點 | `sections/dialogue.py::_instructions_footer` | 無 | 追加 `chat/nsfw_footer_anchor_stage.txt` 或 `chat/nsfw_footer_anchor_messaging.txt` 強化 recency |
| 干擾段抑制 | `sections/dialogue.py`、`sections/schedule.py` | 正常渲染 | `persona_curiosity`、`open_loops`、`due_promises` 一律靜音為 `[]`；`_maybe_defer_reply` 豁免 NSFW |
| `novelty_gate` | `llm_novelty_gate.py::_strip_soft_axes` | 全軸檢查 | **Option A**：僅保留硬失敗軸，移除 `SOFT_AXES`；`local_friendly=True` 時完全跳過 LLM `novelty_gate` 呼叫（`PF-19` 安全：不新增佔位符） |

要點：

- **NORMAL 逐位元組不變**。23 個既有 NORMAL `prompt_golden` 快照零 diff；新增
  `nsfw_messaging` 與 `nsfw_local_lean` 兩個 NSFW 快照（`nsfw_intimacy_directive` 同步更新）。
- **不是內容偵測**：gating 讀的是 `content_mode` 這個寫入事實，不掃描文字，
  本層「不做內容偵測」的立場不變。
- **角色卡的 `禁忌`／`boundaries` 照舊渲染**，那是角色設定，不是模式設定。
- 事後記憶（`post_turn` 的 `_render_content_mode_context`）仍是 born-safe，
  保留雙方已發生過的親密程度（不含細節）。

設計與驗收：`NSFW_MODE_OPTIMIZATION_REFERENCE.md`（延伸自 `NSFW_INTIMACY_DIRECTION_REFERENCE.md`）。

## 本地單排程模型友好化（I-47，查證於 2026-12-25，by Antigravity）

`NsfwModeTarget`（`preferences["nsfw_mode_target"]` JSON，零 DB migration，預設／`None`
鍵省略以保持舊格式相容）新增以下選填欄位，並於 Admin UI `NsfwModeTargetSetting.vue`
開放設定（absent 保留舊值、`null` 清除）：

- **獨立採樣覆寫 `sampling`**（`SamplingOverrides`）：`temperature`、`top_p`、
  `presence_penalty`、`frequency_penalty`；NSFW 主聊天優先使用，不影響 NORMAL 與非 prose 呼叫。
- **執行上限覆寫**：`max_tokens`、`request_timeout_seconds`（透過
  `OpenAICompatibleChatModel.with_runtime_overrides` 克隆套用並共享 `_quirks_by_model`；
  同時連動 `TurnStreamRelay` 的 `detached_timeout_seconds`）。
- **精簡上下文 `local_friendly`（預設 `false`）**：
  - `resolve_nsfw_local_lean_context` 剪除 `NSFW_LOCAL_LEAN_SUPPRESSED_SECTIONS`
    （如 `knowledge_boundary`、`health_care`、`story_*`、`recent_feed`、`self_reflection` 等），
    `_core_principles` 切換為精簡 `_NSFW_LEAN_CORE_PRINCIPLES_LINES`，`_schedule` 僅留當前活動；
    實測 `nsfw_local_lean` 由 `13,306` chars 縮減至 `5,229` chars（約 −61%）且 `stable_prefix` 維持跨輪穩定。
  - 原文尾段預設上限 `max_history_messages=12`、記憶預設上限 `max_memories=8`（對齊實機 32K resident KV）。
- **呼叫瘦身與停圖解鎖串流**：`local_friendly=True` 時跳過 `idle_drift`、inline 對話摘要、
  `persona_curiosity`、`register_profile`、`novelty_gate`、重複檢查、`persona_extract` 與
  `material_digest`；當 `image_profile_id is None` 或 `local_friendly=True` 時濾除生圖工具解鎖真串流。
- **跨進程單槽閘門 `NsfwLocalExecutionGate`**：以短交易 `runtime_settings` CAS lease
  （`nsfw_local_slot:lease` / `nsfw_local_slot:fg_active`）保護單槽本地模型不被 `app`／`worker`／
  `connector` 並發打爆；串流路徑在 `_stream_capturing(...)` 開啟連線／prefill **前**即取得
  `foreground` 租約，並於串流結束、例外或取消時以 `asyncio.shield` 釋放；無 KV 時退回程序內 `asyncio.Lock`。

## 其他面

| 面 | 行為 | 位置 |
|---|---|---|
| 角色卡備份／匯出 | `BackupNsfwCollapseStats` 折疊 NSFW 訊息、跳過帶標籤記憶與被標記的 operator profile 欄位 | `character_backup_export_service.py` |
| 記憶標籤 | NSFW 回合的記憶加 `content_mode:nsfw` | `chat_service.py::_with_nsfw_memory_tags` |
| Prompt Playground | 走同一套 tolerance 判定 | `prompt_playground_service.py` |
| 雲端模式 | 開關與 target 寫入皆 403，回應 `locked: true` | `api/routes/nsfw_mode.py` |
| Telegram 快捷指令 | 授權私訊（`messaging`／`stage`）精確比對 `/nsfw`、`/nsfw on`、`/nsfw off`（雲端模式拒絕）；直接回覆狀態，**不寫入 `messages`** 亦不呼叫 `ChatService`（查證於 2026-12-25，by Antigravity） | `messaging_dispatcher.py::_maybe_handle_nsfw_command` |
| 創作專區作品級 NSFW（`I-48`／`F-41`） | 短篇小說與分歧劇場建立時將 `content_mode`／`execution_profile` 鎖定於 `app_runtime_settings`（`studio_nsfw:*`，零 migration），全程讀 `configured_target`（不受聊天 30m TTL 影響）、圖片 `image_profile_id=None` 時靜默跳圖且絕不 fallback；v2.1 起 NSFW 大綱／分歧／語氣分類／正文／潤稿全面固定走本地 NSFW 目標；v3 起短篇 NSFW 改用獨立 5 幕 PO18 範本（`fusion/nsfw_planner.txt`、`fusion/nsfw_writer.txt`，允許 4–6 幕、禁報時開場／推拿說明書／偽文青怪話／混英文）並提供防重複預設採樣 `STUDIO_NSFW_DEFAULT_SAMPLING`（後台手動設定優先）（查證於 2026-12-26，by Antigravity） | `studio_nsfw_store.py::StudioNsfwConfig` |
| SFW／NSFW 獨立文風與雲端／本地分層（`I-50`／`F-42`） | 創作專區拆為 `studio_style:default:{uid}`（SFW：原有 4＋`jinjiang_portrait`＋`literary_sensual`＋`custom`）與 `studio_style:nsfw_default:{uid}`（NSFW：`po18_intense`／`po18_sweet`／`po18_dark_tension`＋3 獨立開關 `explicit_lexicon`／`onomatopoeia`／`dirty_talk_and_inner`），依 `StudioExecutionPlan.model_tier` 自動區分 `cloud`／`local` 渲染深度；聊天 SFW `stage` 預設附 `chat/stage_aesthetic_hint.txt`（`messaging` 位元組不變）（查證於 2026-12-26，by Antigravity） | `studio_writing_style.py::render_studio_writing_style_block` |
| 前端 | `useNsfwMode` 模組層 singleton，內建 30 秒時鐘算倒數；`NsfwModeAtmosphere` 在 ChatPanel 疊氛圍層 | `frontend/src/composables/` |

## 不變式

- `content_mode` **不得**由掃描文字推導，**不得**事後回填
  （`conversation.py:45` class docstring）。
- 外送路徑必須 fail-closed：沒有摘要就丟棄，不可退回原文。
- NSFW 請求**永不**fallback 到正常 image profile；provider 未註冊即拋錯。
- `image_profile_id` 的空字串在 `_target_or_raise` 收斂為 `None`，
  不允許假 profile id 進入 registry 查詢。
- 雲端模式下 NSFW 不可開啟。
- **tolerance 必須由呼叫實際走到的 provider 決定**。分流後「NSFW 模式＝
  community」不再恆真：被 cut-out 的任務可能落到 frontier provider，此時若
  沿用舊判定，露骨原文就不會被清洗。新的外送點若同時可能被分流，必須用
  `content_tolerance_for_route`（或等價的 route-aware 判定），不可用
  `content_tolerance_for_llm_provider` 的 `current_content_mode` 覆寫。
- **`structural_features` 預設 fail-closed**。未列入的 feature（含日後新增）
  一律留在 NSFW target；不得改成型別白名單「預設安全」。

## 相關 feature reference

- `NSFW_ROUTING_CARVE_OUT_REFERENCE.md` — 結構性任務的分流與 tolerance 修正。
- `PROMPT_CUSTOMIZATION_IMPLEMENTATION_REFERENCE.md` — tolerance 與 prompt
  組裝互動。

## 已知缺口

- **無年齡確認閘門**。唯一守門是「Admin 已先配置 target」，UI 層沒有任何確認步驟。
- **`nsfw_content` 會在使用者未開 mode 時改路由**。只要歷史裡有標記訊息且當下
  provider 是 frontier，就會切到社群模型。安全上正確，但使用者不會知道模型換了。
  更寬的一條見上節：主模型只要是自訂 provider（非六個 frontier id），普通回合的
  `register_profile`／`novelty_gate`／`prompt_material_digest` 就會被改路由，
  與訊息標記完全無關。
- **摘要重試失敗後仍為 fail-closed**。`I-47` 已補齊 1 次退避重試、`summarize_pair()`
  單次合併 JSON（失敗退回串行單筆），以及結構化診斷事件 `nsfw.safe_summary`（原 `PF-08`
  已移除）；兩次皆失敗時仍回傳空字串，對 frontier 模型保持隱形以確保不外洩原文。
- **`content_mode` 不可回填**這條規則寫得很硬。未來若想做「事後標記舊訊息」的
  遷移，必須先改這個不變式，且需要 owner 明確批准。
- **分流清單的灰區尚未以實測證據決策**。翻譯、場景寫作、改寫、判讀、圖片／
  影片等 feature 仍全部走 target；要放行必須先用 diagnostic export 確認輸入
  不含對話原文。
  - **翻譯類（含 `tts_translate`）已由 owner 於 2026-11-22 明確決定維持在
    NSFW target**，不列入分流。理由是翻譯可能拿到需要原文才能處理的內容，
    放回一般路由反而會失敗。這是產品決定，不是待辦；不要「順手」把它加進
    `structural_features`。
- **分流只影響 LLM 路由**。圖片 profile 的選擇不受 `structural_features`
  影響，NSFW 模式期間仍沿用 target 的 `image_profile_id`。
