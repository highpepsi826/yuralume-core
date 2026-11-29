---
doc: flow-chat-turn
tier: atlas
verified_at_commit: 3fc5836
verified_at: 2026-11-21
sources:
  - src/kokoro_link/application/services/chat_service.py
  - src/kokoro_link/application/services/character_service.py
  - src/kokoro_link/application/services/current_intent_reconciler.py
  - src/kokoro_link/application/services/active_llm_provider.py
  - src/kokoro_link/application/services/proactive_dispatcher.py
  - src/kokoro_link/infrastructure/prompt
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py
  - src/kokoro_link/application/services/busy_defer_policy.py
  - src/kokoro_link/application/services/schedule_service.py
  - src/kokoro_link/infrastructure/busy/llm_decider.py
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py
  - src/kokoro_link/domain/value_objects/presence_frame.py
  - src/kokoro_link/application/services/ongoing_interaction.py
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py
  - src/kokoro_link/data/prompts/busy/decider.txt
  - src/kokoro_link/data/prompts/post_turn/processor.txt
  - src/kokoro_link/data/prompts/novelty_gate/gate.txt
  - src/kokoro_link/application/services/schedule_memorializer.py
  - src/kokoro_link/domain/services/shared_activity_evidence.py
  - src/kokoro_link/contracts/post_turn.py
  - src/kokoro_link/infrastructure/state/llm_current_intent_reviewer.py
  - src/kokoro_link/data/prompts/state/current_intent_reconcile.txt
  - frontend/src/utils/scheduleParticipants.ts
  - frontend/src/components/SchedulePanel.vue
  - frontend/src/components/PlayerScheduleCard.vue
  - frontend/src/components/PlayerGoalsPanel.vue
symbols:
  - src/kokoro_link/application/services/character_service.py::_stamp_manual_current_intent
  - src/kokoro_link/application/services/chat_service.py::_register_recent_turns
  - src/kokoro_link/application/services/proactive_dispatcher.py::_summarize_recent_dialogue
  - src/kokoro_link/application/services/proactive_dispatcher.py::_recent_register_turns
  - src/kokoro_link/application/services/proactive_dispatcher.py::_profile_proactive_register
  - src/kokoro_link/application/services/character_freeze_reaper.py::CharacterFreezeReaper
  - src/kokoro_link/infrastructure/prompt/timing_utils.py::format_gap_duration_label
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_format_history_gap_marker
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_format_history_time_anchor
  - src/kokoro_link/application/services/chat_service.py::_compute_idle_minutes
  - src/kokoro_link/application/services/chat_service.py::send_message
  - src/kokoro_link/application/services/chat_service.py::send_message_stream
  - src/kokoro_link/application/services/chat_service.py::_send_message_turn
  - src/kokoro_link/application/services/chat_service.py::_run_post_turn
  - src/kokoro_link/application/services/chat_service.py::_generate_reply_with_tools
  - src/kokoro_link/application/services/chat_service.py::_maybe_defer_reply
  - src/kokoro_link/application/services/chat_service.py::_load_current_schedule
  - src/kokoro_link/application/services/busy_defer_policy.py::BUSY_REPLY_DECIDER_INVOKE_FLOOR
  - src/kokoro_link/application/services/schedule_service.py::apply_adjustments
  - src/kokoro_link/application/services/schedule_service.py::resolve_current
  - src/kokoro_link/application/services/schedule_service.py::_resolve_overlaps
  - src/kokoro_link/application/services/schedule_memorializer.py::memorialize
  - src/kokoro_link/domain/services/shared_activity_evidence.py::derive_shared_activity_evidence
  - src/kokoro_link/application/services/chat_service.py::_do_post_turn
  - src/kokoro_link/infrastructure/busy/llm_decider.py::_build_prompt
  - src/kokoro_link/infrastructure/prompt/llm_novelty_gate.py::_render_register_profile
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py::_render_schedule_block
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_STAGE_PRESENCE_GUIDANCE
  - src/kokoro_link/domain/value_objects/presence_frame.py::PresenceFrame
  - src/kokoro_link/application/services/ongoing_interaction.py::resolve_ongoing_interaction
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py::OngoingInteraction
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py::schedule_yields_to_conversation
  - src/kokoro_link/application/services/chat_service.py::_resolve_ongoing_interaction
  - src/kokoro_link/application/services/schedule_service.py::resolve_activity_at
  - src/kokoro_link/application/services/chat_service.py::_derive_boundary_crossing
  - src/kokoro_link/application/services/chat_service.py::_locate_turn_messages
  - src/kokoro_link/application/services/chat_service.py::run_post_turn_for_record
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py::BoundaryCrossing
  - src/kokoro_link/contracts/post_turn.py::PostTurnProcessorPort
  - src/kokoro_link/infrastructure/prompt/register_blocks.py::render_turn_register_block
  - src/kokoro_link/infrastructure/prompt/sections/context.py::PromptSectionContext
  - src/kokoro_link/infrastructure/prompt/sections/state.py::_state_behavior
  - src/kokoro_link/infrastructure/prompt/sections/state.py::_render_state_behavior_block
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_render_boundary_crossing_section
  - src/kokoro_link/infrastructure/state/llm_current_intent_reviewer.py::_parse
  - src/kokoro_link/infrastructure/state/llm_current_intent_reviewer.py::_build_prompt
  - src/kokoro_link/application/services/current_intent_reconciler.py::_build_recent_dialogue
  - frontend/src/utils/scheduleParticipants.ts::isSharedWithOperator
---

# 流程：聊天回合

`chat_service.py` 有 10,000 行。不要通讀，按這條主線找。

## 兩個入口

| 入口 | 行 | 回傳 |
|---|---|---|
| `send_message` | 2113 | `ChatReplyResponse` |
| `send_message_stream` | 2718 | `(token_stream, StreamFinalizer)` |

兩者共用同一段前置流程，然後分岔。串流路徑把持久化與 post-turn 交給
`StreamFinalizer`。

## 前置流程（兩個入口共用）

```mermaid
sequenceDiagram
    participant R as route
    participant CS as ChatService
    participant NS as NsfwModeService
    participant LLM as ActiveLLMProvider

    R->>CS: send_message / send_message_stream
    CS->>CS: _begin_turn (1985)
    CS->>CS: _admit_turn (2096) drain 閘門，拒絕或計數
    CS->>CS: _resolve_turn_prelude (2025)
    CS->>CS: 擁有者檢查 (2040-2044)
    CS->>CS: 訂閱守衛 / 解凍 / 載入 operator
    CS->>NS: _content_mode_for_character (1363)
    NS-->>CS: normal | nsfw
    CS->>CS: _load_conversation (4395)
    CS->>LLM: 稍後 _resolve_main_chat_model
```

| 步驟 | 方法 | 行 |
|---|---|---|
| 1 | `_begin_turn` — 對 drain gauge 准入，失敗釋放 handle | 1985 |
| 2 | `_admit_turn` — 原子地拒絕或計數 | 2096 |
| 3 | `_resolve_turn_prelude` — 載入角色、擁有者檢查、訂閱守衛、解凍、載入 operator、綁定 cloud actor、解析 `presence_frame`、決定 content mode、載入 conversation、message session 檢查 | 2025 |
| 4 | `_content_mode_for_character` — 問 `NsfwModeService`，NSFW 時順便續命 | 1363 |
| 5 | `_ensure_runtime_message_session_available` | 5496 |
| 6 | `_acquire_turn_lease`（非串流路徑） | 2087 |

## 非串流主線 `_send_message_turn` (2160)

**上下文組裝（步驟 1–17，全部在 LLM 呼叫之前）：**

| # | 方法 | 行 | 產出 |
|---|---|---|---|
| 1 | `_load_unified_recent_messages` | 2177 | 按時間合併聊天／feed／主動訊息歷史 |
| 2 | `_prepare_prompt_dialogue_context` | 2180 | 視窗化 + 舊對話摘要 |
| 3 | `_memorialize_feed_reactions` | 2192 | 未讀的讚與留言轉成記憶 |
| 4 | `_select_memories` | 2193 | 語意 + 近因檢索 |
| 5 | `_load_active_goals` | 2200 | 角色目標 |
| 6 | `_load_current_schedule` | 2207 | 當前／即將／剛結束／已完成／待邀請活動 |
| 7 | `_ensure_story_events` | 2210 | 當日 story event |
| 8 | `_describe_calendar` | 2212 | 日曆脈絡 |
| 9 | `_describe_weather` | 2213 | 天氣脈絡 |
| 10 | `_load_world_event_context` | 2214 | 世界事件 |
| 11 | `_load_world_event_recall` | 2217 | 回憶起的世界事件 |
| 12 | `_load_upcoming_day_schedules` | 2220 | 多日展望 |
| 13 | `_ensure_story_arc` | 2223 | arc 與到期 beat（可能建立或推進） |
| 14 | `_load_open_scene_session` | 2227 | 進行中的起幕 |
| 15 | `_load_recent_proactive_messages` | 2230 | 最近由角色發起的訊息 |
| 16 | `_load_recent_feed_posts` | 2233 | 最近的 LumeGram 貼文 |
| 17 | `_read_self_repetition_hint` | 2236 | 反覆自我重複的欄位 |

中間兩步不屬於上下文組裝：

- `_resolve_image_trigger` (2253) + `StageNudgeTurn.resolve` (2260) — 剝掉 `/pic`
  標記、解析 stage nudge
- `_maybe_apply_idle_drift` (2274) — 長期未互動的心情漂移（LLM key `idle_drift`）

#### 長時間空白在聊天中如何呈現（查證於 bb2a588，2026-11-22）

- 空白的三個來源都用**牆鐘時間**，沒有任何一處扣除凍結期間：
  - `chat_service.py::_compute_idle_minutes` = `now - state.last_active_at`，餵給
    `_maybe_apply_idle_drift`（超過門檻就讓 LLM 依空白長度調整情緒、好感、`current_intent`）。
  - `sections/dialogue.py::_format_history_time_anchor`：逐字稿每行超過門檻加 `（約 N 前）`。
  - `sections/dialogue.py::_format_history_gap_marker`：相鄰兩輪或最後一輪與本次訊息相隔
    超過 6 小時插入 `——（距離上面這幾句已經隔了…）——`。
- `timing_utils.py::format_gap_duration_label` 最大單位是「個月」，**沒有「年」**：
  3 年顯示為「約 36 個月」。
- 凍結與聊天的關係：`chat_service.py::_maybe_unfreeze_on_interaction` 只在 `frozen_reason` 屬於
  `CHAT_THAWABLE_FREEZE_REASONS`（`idle` / `None`）時於聊天時自動解凍；`manual` 凍結
  只停背景工作，聊天照常但不解凍。`frozen_at` 解凍時被清成 `None`，所以解凍後**沒有
  任何紀錄**可得知凍結了多久。
- 凍結有自動來源：`character_freeze_reaper.py::CharacterFreezeReaper` 由 proactive
  scheduler tick 驅動，在 `auto_freeze_enabled` 開啟時，把 `last_active_at`（無則
  `created_at`）超過閒置門檻的角色以 `idle` 理由凍結；它假設前台聊天會自動解凍。`infrastructure/prompt/` 內沒有任何凍結相關的輸入。

**狀態與短路（18–23）：**

| # | 方法 | 行 | 注意 |
|---|---|---|---|
| 18 | `_load_recent_emotion_events` | 2282 | |
| 19 | `_overlay_emotion_on_state` | 2285 | |
| 20 | `_build_pre_turn_journal` | 2291 | undo 快照，**在任何短路之前** |
| 21 | `_maybe_defer_reply` | 2321 | 忙碌延後短路 → 在 2347 提前返回。細節見「行程如何影響一個回合」 |
| 22 | `_conversation_repository.save` | 2364 | **先存使用者訊息，再呼叫 LLM** |

**模型解析與生成（23–25）：**

| # | 方法 | 行 | 注意 |
|---|---|---|---|
| 23 | `_resolve_main_chat_model` | 2369（本體 1546） | NSFW 開啟時忽略 payload 的 provider/model；否則走 `active_llm_provider` |
| 24 | `_generate_reply_with_tools` | 2375（本體 4470） | **prompt 組裝 + LLM 呼叫 + tool loop** |

`_generate_reply_with_tools` 是唯一同時碰到 prompt 層與 provider 層的地方。改
prompt 或改 tool 行為都會落在這裡。

**收尾（26–39）：**

| # | 方法 | 行 | 注意 |
|---|---|---|---|
| 26 | state engine `on_assistant_reply` | 2443 | |
| 27 | `_track` | 2445 | 軌跡／指標 |
| 28 | `_character_repository.save` / `_conversation_repository.save` | 2477–2479 | 外部聊天路徑用 CAS append (2483) |
| 29 | `_schedule_nsfw_safe_summary_generation` | 2486 | **背景**，回合不等待 |
| 30 | `_touch_memories` | 2500 | |
| 31 | `_maybe_schedule_tts_pregeneration` | 2501 | |
| 32 | `_run_post_turn` | 2557（本體 7087） | 見下 |
| 33 | `_schedule_outcome_claim_audit` | 2606 | 對外聲明一致性稽核 |
| 34 | `_maybe_schedule_goal_review` | 2619 | |
| 35 | `_maybe_schedule_repetition_check` | 2623 | |
| 36 | `_persist_journal` | 2627 | |
| 37 | `_record_turn_safely` | 2629 | |
| 38 | `_record_llm_usage_safely` | 2681 | |
| 39 | `_finish_scene_turn` | 2697（本體 5788） | 場景收尾判定 + action chips |

## Post-turn 的邊界

```mermaid
flowchart LR
    A["_run_post_turn<br/>chat_service.py:7087"] --> B["_maybe_enqueue_post_turn<br/>:7164"]
    A --> C["_do_post_turn<br/>:7379"]
    C --> D["LLMPostTurnProcessor<br/>post_turn/llm_processor.py:101"]
    D -->|"一次 LLM 呼叫"| E["PostTurnResult"]
    E --> F["ScheduleService"]
    E --> G["StoryArcService"]
    E --> H["GoalService"]
    E --> I["MemoryRepositoryPort"]
    C --> J["_apply_state_suggestion :8299"]
```

**關鍵結構事實：** `LLMPostTurnProcessor` 是純 LLM→DTO 適配器。它
**不做持久化、不呼叫任何 repository**。所有副作用都在 `_do_post_turn` 裡發生，
也就是往上一層。找「為什麼記憶被寫入」時不要停在 processor。

`_do_post_turn` 後續還會跑：`_run_persona_extraction` (7925)、
`_apply_observed_address_changes` (7972)、`_persist_peer_meet_intents` (8051)、
`_persist_message_promises` (8124)、`_maybe_schedule_goal_review` (8348)、
`_maybe_schedule_repetition_check` (8483)。

## 行程如何影響一個回合

行程在一個回合裡有三個作用點，順序固定。找「為什麼角色突然說在忙」「為什麼
行程被改了」時從這裡開始。（查證於 `d066b3e`，2026-11-22；I-21 第一期的改動
已併入下文，未 commit 時以 source 為準。）

```mermaid
flowchart LR
    A["_load_current_schedule<br/>當前／即將／剛結束<br/>+ _resolve_ongoing_interaction"] --> B["_maybe_defer_reply<br/>忙碌延後短路"]
    B -->|"延後"| X["短回覆 + PendingFollowUp<br/>不組 prompt、不跑 post-turn"]
    B -->|"不延後"| C["prompt 行程段<br/>_render_schedule_block"]
    C --> D["LLM 回覆"]
    D --> E["post-turn<br/>schedule_adjustments"]
    E -->|"apply_adjustments"| F["今日行程被改寫"]
```

### 1. 忙碌延後短路（`_maybe_defer_reply`）

- 發生在 **prompt 組裝之前**。一旦延後，本回合只回一句短確認並排一列
  `PendingFollowUp`，主 prompt 的任何指引都不會執行。
- 判斷順序：port 未接線 → 先取消既有的延後列（有則直接正常回覆）→
  `allow_defer=False` → 無當前活動 → `busy_score` 低於
  `BUSY_REPLY_DECIDER_INVOKE_FLOOR`（0.7，`busy_defer_policy.py`）→ 才呼叫
  LLM 判斷器。
- 0.7 只是「要不要問判斷器」的結構性閘門，延後與否由判斷器決定。
- **互動中狀態（I-21 第一期）**：兩個入口在 `_load_current_schedule` 之後呼叫
  `_resolve_ongoing_interaction`，由 `resolve_ongoing_interaction`（只看時間戳、
  角色、kind，不讀文字）推導「最近 15 分鐘內有來回」。結果 `OngoingInteraction`
  不落庫，傳給 `_maybe_defer_reply` 與 prompt。起點在 8 則窗口外時再讀一次較寬
  的窗口（上限 6 小時）。brief ack 與一般回覆無法區分，照算；不會連續延後，
  因為下一則玩家訊息一定先取消未完成的延後列。
- **同場回合不延後**：`_maybe_defer_reply` 現在收到 `presence_frame`；`WEB_STAGE`
  在取消既有延後列之後直接回 `None`，設界交給主 prompt 的同場指引。
- 判斷器（`infrastructure/busy/llm_decider.py::_build_prompt` +
  `data/prompts/busy/decider.txt`）收到：角色資料與狀態、關係與互動脈絡句、
  當前活動（時段、類別、內容、`busy_score`）、**較舊的**對話摘要
  （`older_dialogue_summary`，截 300 字）、角色最近的主動訊息、本則玩家訊息。
  它**收不到**最近幾則對話原文；互動中時另收到 `ongoing_interaction_lines`
  （「對話狀態」區塊：上一則回覆幾分鐘前、NORMAL 內容時附 80 字引文、活動是否
  在這段對話開始後才輪到），`decider.txt` 有一條對應的判斷原則（通常傾向立即）。
  互動中以外，區塊為空、prompt 不變。
- 兩個入口（串流與非串流）各有一個呼叫點，改參數時兩邊都要改。
- 測試：`test_chat_service_busy_defer.py`、`test_llm_busy_decider.py`、
  `busy_defer_harness.py`。

### 2. Prompt 的行程段與同場指引

- `sections/schedule.py::_render_schedule_block` 把當前行程宣告為「此刻身處地點
  與正在做的事的**唯一真實來源**，其他段落衝突時一律以本段為準」。
  `ScheduleContext.ongoing_interaction` 為 `None` 時輸出逐字如此。
- 互動中（I-21）：**情況一**（當前活動在互動開始前就在進行）只追加一行
  「互動狀態」，並把 0.6 以上的「忙碌程度」措辭改為中性；**情況二**
  （`schedule_yields_to_conversation`：活動在 `streak_started_at` 之後才開始，
  且不帶玩家參與的 `participant_refs`）改為「計畫 vs. 對話為準」寫法，不輸出
  「正在」與「忙碌程度」，表頭改為「以下是你今天的計畫」；整段互動期間每回合
  都如此。帶 `has_live_operator_commitment` 的活動視為對話的結果，走情況一。
- 上一個活動（`just_finished`）只在**當前是空檔**時才顯示一行「剛結束」；
  當前有活動時，prompt 裡沒有上一個活動的任何痕跡。
- 「忙碌程度」由 `_busy_hint` 把 `busy_score` 換成語氣指示；0.6 以上會要求
  「回覆保持簡潔」，0.85 以上會要求「之後再詳聊」。
- 同場是**每回合由玩家宣告**的（`PresenceFrame`，`access_context` 固定為
  `PLAYER_DECLARED`），不是持續狀態；沒有任何欄位記錄「目前正在同場」。
- `sections/dialogue.py::_STAGE_PRESENCE_GUIDANCE` 規定同場時行程仍然有效，
  私密時段（洗澡等）由角色在劇情內設界。同場回合現在不會被延後，所以這段一定
  會生效；唯獨情況二時略過「洗澡…隔著門說話」那一點（它預設角色已獨處），
  其餘三點保留。

### 3. Post-turn 會改寫行程（`schedule_adjustments`）

- post-turn 處理器的輸出含 `schedule_adjustments`（add／remove／modify），在
  `_do_post_turn` 內依序交給 `ScheduleService.reconcile_commitment_adjustments`
  與 `apply_adjustments` 寫回。聊天對話要改寫行程，走的就是這條路徑（手動行程
  API 以 `manual=True` 呼叫同一個方法）。
- 觸發條件寫在 `data/prompts/post_turn/processor.txt` 的 `schedule_adjustments`
  欄位規則：預設空陣列，**僅當使用者或角色明確表達行程變動時**才產出，
  「不確定就不要提」。對話沒有明說，行程就不會動。
- 處理器看到的是今日全部活動的 id 清單與未來幾天的行程。**（I-21 第二期 Part A，
  查證於 Part A 的 source commit，2026-11-22）** 互動跨越行程邊界時，行程段之後
  多一個「互動跨越行程邊界」區塊（`llm_processor.py::_render_boundary_crossing_section`），
  並在 `schedule_adjustments` 規則尾端接上「例外：…依該區段判斷」一句；兩者在
  事實缺席時都渲染為空字串，prompt 與先前逐字相同。區塊內容：互動起點時間與當時
  活動、原定活動的時段與 id、現在時間（皆為營運者時區、回合當下）、四種處置
  （還沒去→add 共同活動並 modify／remove 原活動；已動身→空陣列；對方加入→modify
  成 `operator_confirmed_shared`；看不出來→不調整），估不出來的預設是「現在之後
  30 分鐘」。
- **跨越事實在 `_do_post_turn` 內重新推導**（`chat_service.py::_derive_boundary_crossing`）：
  輸入是 `prior_messages`、本回合自己的 `(user, assistant)` 兩則訊息
  （`_locate_turn_messages`，兩個入口各自由 `assistant_index` 定位：內嵌路徑從剛存
  的 conversation，worker 路徑從 `run_post_turn_for_record` 重讀的 conversation）、
  與儲存的行程。**判斷時刻是 assistant 訊息的 `created_at`，不是 post-turn 的
  `_resolve_now()`**——worker 佇列可能晚到數分鐘，用 job 時鐘會讓 15 分鐘保持期
  與「當前活動」錯位。歷史是 `prior_messages + 本回合兩則`，所以
  `resolve_ongoing_interaction` 的最新回覆就是本回合自己的，起點由本回合往回找；
  起點若貼著 prior 視窗最舊處，再讀一次較寬視窗（與 prior 取聯集，且截在本回合
  玩家訊息之前，排在後面的回合不能把起點往後延）。判斷用第一期的
  `schedule_yields_to_conversation`，所以當前活動已帶玩家參與就不輸出（收斂）。
  沒有 schedule service、沒有本回合訊息（含無玩家訊息的靜默回合）、該時刻無活動、
  或任何例外，一律回 `None`＝不傳＝prompt 不變。job payload 沒有改。
- 事實經 `PostTurnProcessorPort.process(boundary_crossing=…)` 傳入，呼叫點用
  `_accepts_keyword` 守衛，只在非 `None` 時才放進 kwargs。
- 寫回沿用既有路徑：`reconcile_commitment_adjustments`（只管帶 commitment_key 的
  modify）→ `apply_adjustments`；規則本身沒改。回合復原已涵蓋：
  `_build_pre_turn_journal` 在回合前快照當日行程（`prev_daily_schedule`），
  `ScheduleRestoreStep` 整日覆寫還原，測試鎖在
  `tests/unit/test_post_turn_boundary_crossing.py`。**限制：** 快照只有「回合當下
  的當日」一天，所以寫到其他日期的調整不會被還原（既有行為，非本期引入）。
- `apply_adjustments` 的規則：新增或修改的時段與既有時段重疊時，把既有時段的
  **開始時間往後推**；已記憶化（`memorialized`）的活動不可 modify／remove；
  remove／modify 只能針對今日既有活動，add 可以帶 `target_date_iso` 指向未來
  日子（該日無行程時建立 `is_planned=False` 的種子）。
- post-turn 在背景執行，改寫可能晚於下一個回合才生效。

### 4. 行程記憶化不看對話（查證於 `d54864b`，2026-11-22）

- `_load_current_schedule` 每個回合都會以背景工作觸發
  `ScheduleMemorializer.memorialize`。它掃今天與昨天的行程，**只要活動的
  `end_at` 早於現在且尚未記憶化，就寫成一則「做過了」的記憶**並設
  `memorialized`。它不讀對話，不知道角色在對話裡其實沒去做那件事。
- 「是否與玩家一起」由 `derive_shared_activity_evidence` 從結構化資料判斷：
  活動要帶玩家的 `participant_refs`（已答應的角色），且
  `CharacterState.last_active_at` 落在活動時段內，才算已驗證的共同活動。
  只比對**最後一次**活躍時間：玩家在活動中聊過、活動結束後又傳訊息，會被判成
  「只在之後出現」。
- 記憶化之後活動成為不可變的錨點：`_apply_modify` 與 remove 都會跳過它，
  `_resolve_overlaps` 遇到它也只會改動別的活動。

### 5. Post-turn 的執行位置與重疊規則（查證於 `d54864b`，2026-11-22）

- `_do_post_turn` 有兩個入口：回合內的背景工作，以及託管環境 worker 的
  `run_post_turn_for_record`。後者由回合紀錄重建，輸入只有角色、conversation、
  本輪兩句文字與先前訊息；**回合當下算出的任何狀態都帶不過去**，要用就得在
  `_do_post_turn` 內從訊息與行程重新推導。
- 每回合最多 4 筆 `schedule_adjustments`（`_MAX_ADJUSTMENTS`）。
- `_resolve_overlaps` 依開始時間排序後逐一處理：與前一個活動重疊時，把
  **後開始的那個**的開始時間推到前一個的結束時間；若因此整段被吃掉就直接
  丟棄。所以「新增一段共同活動」會自動把原定活動往後擠短，甚至擠掉。

### 6. 聊天 prompt 看不到「這個活動是和玩家一起的」（查證於 `d54864b`，2026-11-22）

- **（I-21 第二期 Part B，查證於 Part B 的 source commit，2026-11-22）** 聊天 prompt 現在會顯示共同參與：當前活動帶 operator 的 `operator_confirmed_shared`（只看 `participant_refs` 結構化角色，`_is_confirmed_shared_with_operator`）時，`_render_schedule_block` 在一般分支（非情況二）於「忙碌程度」之後、「互動狀態」之前加一行；`ongoing_interaction` 非 `None` 與為 `None` 各一種措辭。`operator_invite_pending`、`operator_wish`、已過期角色、無玩家參與的活動輸出不變。以下兩點是 Part B 之前的描述，聊天 prompt 與前端行程表部分已過時。
- `_render_schedule_block` 的同伴顯示（`_companions`）只列角色型的
  `participant_refs` 與 `companion_names`，**不列玩家**。即使當前活動是玩家
  已答應的共同活動（`operator_confirmed_shared`），聊天 prompt 也只寫
  「正在「…」」，沒有任何一句說明這是和對方一起的。
- 前端行程表：`SchedulePanel.vue` 與 `PlayerScheduleCard.vue` 的角色同伴顯示仍只取
  `actor_kind === 'character'` 與 `companion_names`；**（I-21 第二期 Part C，查證於
  Part C 的 source commit，2026-11-22）** 另加一個「和你一起」標記，只在活動帶
  operator 的 `operator_confirmed_shared`（`frontend/src/utils/scheduleParticipants.ts::isSharedWithOperator`）
  時顯示；邀請中、念頭、過期角色都不顯示。API 的 `ParticipantRefResponse` 本來就輸出
  `role`，沒有改後端；文字是 `schedulePanel.participants.withYou`（三個語系檔）。
- 玩家參與狀態目前只被 post-turn、行程規劃、記憶化、主動訊息判斷與動態牆讀取。

### 7. 約定訊息與回合的交互（I-19，查證於 I-19 的 source 改動，2026-11-22）

- 回合開始（忙碌延後短路之後）：`_load_due_promises` 把已到期仍未發的約定放進
  prompt 的 `due_promises` 段。延後短路的回合不讀、不注入。
- 回合結束的 post-turn：看得到該角色所有未發的約定，可輸出 `promise_updates`
  把它們判為已履行、取消或改期；見面型約定提前履行時，同一區塊要求用
  `schedule_adjustments` 把行程對齊。
- 回合之外：dispatcher 在對話進行中不放行約定。
- 完整機制、閘門與檔案位置在 [change-map.md](../change-map.md) #6
  「I-19 之後的約定流程」。

### 8. 「離開／拉黑」訊號在 prompt 裡被怎麼對待（查證於 5a12e33，2026-11-29）

一個回合的組裝裡，與「玩家鬧要走」直接相關的段落只有四處，全部偏向**尊重／留白**，
沒有任何一處要求角色抗拒或挽留：

- **語域基底**（`data/prompts/chat/register_guidance_base.txt`，由
  `infrastructure/prompt/register_blocks.py::render_turn_register_block` 注入）：
  「最高原則：若對方有脆弱揭露，先保護安全感與尊重」。
- **語域增量**：`register_blocks.py` 的 `warmth_earned` 只要
  `vulnerable_disclosure` 為真、或 `emotional_intensity >= 0.65`、
  `help_seeking >= 0.65`、`seriousness >= 0.75` 任一成立，就換成
  `register_guidance_warm.txt`——內容是「先承認對方的感受」。
  「我要拉黑你」很容易被 `data/prompts/register/profiler.txt`（LLM 剖析器，
  提示「寧可保守保留 true」）判成脆弱揭露，於是走溫和路線。
- **當下意圖**（`infrastructure/prompt/sections/state.py` §當下意圖，約 490 行）：
  這裡印的是 `CharacterState.current_intent` 原文，而它由上一輪的
  `data/prompts/post_turn/processor.txt` 產生（欄位說明：一句話、第一人稱、
  玩家可見）。若 post-turn 寫出「…也尊重她需要空間的選擇」，下一輪就會照著執行。
  意圖是**資料**，不是靜態 prompt，但影響力等同指令。
  Admin 現在可以直接編輯：`CharacterEditPanel.vue` 的狀態區有
  `current_intent` textarea；比對新舊意圖與蓋章都在伺服器端
  （`application/services/character_service.py::_stamp_manual_current_intent`，
  由 `update_character` 在 `payload_to_state` 後呼叫）。文字有變時
  `updated_at`／`checked_at` 設為當下、`source="manual"`、`status` 依內容為
  `valid` 或 `cleared`、候選時間與鍵清空；未變則不動任何 `current_intent_*`
  欄位。編輯欄在 Admin（`showStateSettings=true` 時的狀態區）與玩家側邊欄（獨立
  `shouldShowIntentEditor` 區塊，`showStateSettings` 為 false 也顯示）都可見。
  （查證於工作區，2026-11-29）
- **情緒過載模式**（`sections/state.py::_render_emotional_overload_block`，
  約 158 行）：授權的樣式原本包含「直接離開對話／逃跑／掛電話」，等於把
  「不再傳訊息」寫成 prompt 裡**合法**的輸出。PF-14 §13.3 已把這一項換成
  訊息介面成立的表現（訊息突然變短、只回一個字或一個音、句子破碎或寫一半
  停住、明顯延遲才回）；語無倫次、長省略／沉默、哽咽哭泣、只回一個動作描寫
  仍保留。收斂與退出段、以及低數值時的「當前已達過載觸發閾值」行都未改動。
  （查證於 f3661fd 後的工作區，2026-11-29）

反面：非 NSFW 的互動界線（`sections/state.py` 約 289–294 行）只說
「越界、粗魯時請冷淡、反問、拒絕繼續」，指向的是拉開距離；
「在明確的停止訊號之後真的停下來」那句只存在於 NSFW 版本的
`_NSFW_BOUNDARY_LINE`（約 56 行），本場景不適用。
`src/kokoro_link/data/prompts/` 全庫搜「尊重」只有語域基底那一行，
沒有任何一句把「離開／拉黑」定義成撒嬌、測試或需要被挽留的訊號。

結論：這是**全域 prompt 的取向缺口**（所有角色都一樣），不是某個角色卡設定造成的；
每輪的 `current_intent` 與語域剖面是放大器。

**記憶側（同一份診斷包）**：post-turn 每回合各寫一筆記憶，內容由
`data/prompts/post_turn/processor.txt` 依「本輪使用者訊息＋本輪角色回覆」摘要，
`created_at` 是寫入時間（`_payload_to_item` 不傳時間，`MemoryItem.create` 用 now），
**不存來源訊息 id**。因此相鄰兩回合若立場相反，記憶只會留下其中一筆，
讀者無從判斷它對應哪一句。2026-11-28 那一段就是如此：14:34 說「自己滾回來喔，
我不會去撿」，14:36 說「我會忍不住想去撈人」，而被引用的記憶逐字對應 14:36。
記憶沒有記錯，是角色跨回合漂移。另外 `AutoConsolidationTrigger`
（`application/services/auto_consolidation_trigger.py`，門檻 200 筆、
冷卻 6 小時）會在回合後改寫既有記憶內容，這是第二個「記憶與原句不同」的來源。

**兩個時鐘（同一份診斷包，14:34 UTC）**：一個回合的語氣其實由兩個不同時鐘的訊號
決定，原本互不校正；PF-12 起，狀態段會讀一次快變訊號。

- **慢變**：`affection` / `trust` / `fatigue` / `energy` / `emotion` 只在 post-turn
  依 `affection_delta` 等更新，有上限（好感 100 即頂），整場衝突可能只掉 5 點。
- **快變**：`RegisterProfile` 每輪重算。PF-13 之前 `register/profiler.txt` 只看
  「最新使用者訊息」；14:34 的最新訊息是「（桃子已滾走回不到信息）」這種敘事
  旁白，剖面因此讀成情緒強度 0.20、幽默容許 0.80。PF-13 之後剖析器改讀原始
  近期對話，見下一段。

`sections/state.py::_render_state_behavior_block` 原本只用絕對門檻
（`infrastructure/prompt/state_tone.py`），看不到本輪語域剖面。PF-12 的
source 已完成（**未 commit／未部署**）：`PromptSectionContext`
（`sections/context.py`）新增頂層欄位 `turn_register_profile`（預設
`None`），`infrastructure/prompt/default.py::_build_context` 把 `build()`
已收到的剖面原樣放入；`sections/state.py::_state_behavior` 將它傳給
`_render_state_behavior_block(turn_profile=...)`。一般模式下，當
`relationship_mode` 是 `affectionate_conflict` 或 `genuine_conflict`，
狀態段標題改成「狀態對照（慢變的長期底色；本輪語氣以上方語域為準，不要把
這些數字複述出來）：」，四行（好感度／信任度／疲勞度／精力）都只列數字、
不帶 `state_tone.py` 的語氣片語，並在互動界線之前加一行「這是情緒張力較高
的回合：好感度高是長期底色，不代表此刻可以開玩笑；本輪語氣以上方語域為準。」
（PF-14 §13.1 把四行全部改為裸數字；PF-12 原本只降級好感度那一行，另外三行
仍輸出絕對門檻的語氣。）`turn_profile is None`、`neutral` 與未知模式仍走
`state_tone.py` 的絕對門檻；NSFW 分支完全不看剖面，輸出與接線前相同。
（查證於 f3661fd 後的工作區，2026-11-29）

同一項也補了 post-turn 的寫入側：`data/prompts/post_turn/processor.txt`
的 state 段新增一類負向指引——玩家反覆表達要離開、說討厭你、威脅拉黑，
或整段對話在升溫，屬於關係衝突而不是閒聊，`affection_delta` 與
`trust_delta` 應為負值，`emotion` 不應維持「開心」。這只影響 LLM 對
delta 的判斷，不改任何數值語意。
（查證於 f445232 後的工作區，2026-11-29）

**表演性的不滿 vs 真實受傷**（查證於 5a12e33 後的工作區，2026-11-29）：PF-13 已接線。
`RegisterProfile.relationship_mode`（`neutral` / `affectionate_conflict` /
`genuine_conflict`）由 `register/profiler.txt` 每輪判定；剖析器的輸入現在包含
**原始**近期對話：`chat_service.py::_send_message_turn` 與工具回合把
`_load_unified_recent_messages` 已載入的清單（不含本輪新訊息）經
`chat_turn_aux.load_turn_aux_context(register_recent_messages=...)` 傳進
`ChatService._load_register_profile`，由 `_register_recent_turns` 只保留
`user` / `assistant`、取最後 10 則，寫入 `RegisterProfileContext.recent_turns`。
像「（桃子已滾走回不到信息）」這種本身沒有情緒訊號的旁白，因此能靠前幾輪的
語氣被判成 `affectionate_conflict`，而不是被 LLM 摘要洗掉。

`infrastructure/prompt/register_blocks.py::render_turn_register_block` 依模式選模板：
`relationship_mode == "affectionate_conflict"` 且
`relationship_mode_confidence >= AFFECTIONATE_CONFLICT_MIN_CONFIDENCE`（0.5）時，
用 `chat/register_guidance_retain.txt` 取代 warm／neutral 增量，**不輸出**
warm 那組「先承認對方的感受」的行；其餘情況（`profile is None`、`neutral`、
`genuine_conflict`、信心不足 0.5）與接線前 byte-identical。retain 模板要求
「用表演接住表演」、不准說教／心理諮商化／用第三人稱分析，且不能靠沉默結束。
`chat/instructions_footer.txt` 也追加了同向的兩條紀律：「不准跳出戲框」與
「尊重脆弱 ≠ 尊重分手訊號」。

另外三處 `RegisterProfileContext(` 建構點原本都帶預設空 `recent_turns`。
PF-14 §13.2 之後，主動訊息那條也把原始近期對話餵給剖析器：
`proactive_dispatcher.py::_summarize_recent_dialogue` 已經為摘要載入逐字訊息，
`_recent_register_turns` 從同一份（已 sanitize 的）清單取最後 10 則
`user` / `assistant` 非空訊息放進 `_RecentDialogue.recent_turns`，經
`_profile_proactive_register` 傳入 `RegisterProfileContext`；**沒有額外查詢**，
沒有 summarizer／沒有訊息／載入失敗時仍是空 tuple。貼文組稿
（`feed_composer_service.py`）與角色相遇（`character_encounter_service.py`）
手上只有條列與 topic、沒有原始輪次，維持空值——這是設計稿 §13.2 明列的刻意
不做，不是遺漏。語域模板與狀態段現在都依同一個
`RegisterProfile.relationship_mode` 調整；後者只在衝突模式下改寫好感度
描述，不會改動任何數值。
（查證於 582df4b 後的工作區，2026-11-29）

品質守門也讀得到同一個模式：`infrastructure/prompt/llm_novelty_gate.py::_render_register_profile`
在「本輪語域剖面」區塊多印一行 `relationship_mode=<mode> (<信心>)`，
`data/prompts/novelty_gate/gate.txt` 的 `register_mismatch` 因此在
`affectionate_conflict`／`genuine_conflict` 時，會把明顯過暖、說教、或直接
放棄／退場（例如「我尊重你的選擇」「我不再傳了」）判為不符。這是第二道防線，
不影響生成路徑；`profile is None` 時該區塊輸出不變。
（查證於 5eb5ca9 後的工作區，2026-11-29）

**當下意圖會把角色鎖在冷戰裡（PF-15，查證於 2026-11-29；已修於工作區）：**
`current_intent` 由 `infrastructure/prompt/current_intent.py::render_current_intent_fact_lines`
餵進主動訊息兩層判斷（`infrastructure/proactive/llm_intention_judge.py`、
`llm_decider.py`）。玩家不說話時沒有 post-turn 去覆寫它，而重審
（`application/services/current_intent_reconciler.py`）只在
`_deterministic_verdict` 回 `review` 時跑 LLM，且
`data/prompts/state/current_intent_reconcile.txt` 原本寫「不確定時 keep」——
「尊重對方不聯絡」永遠算可能，於是那條意圖 12 小時又 12 小時地留著。

**現狀（工作區，待 commit）：**
- Reconciler 在送審前取最近 8 則對話（`recent_messages_for_character`，
  `sanitize_messages_for_tolerance` 過濾），渲染為 `使用者：…／角色：…` 純文字
  傳入 reviewer；prompt 新增 `${recent_dialogue}` 段讓模型看到對話脈絡。
- Reviewer 輸出新增第四行 `自我封口：是｜否`；`CurrentIntentReview` 新增
  `self_silencing: bool = False`；`_parse` 解析，缺此行預設 `False`。
- 確定性過期（`_run_review` 後段）：模型回 `keep` 且 `self_silencing=True`
  且年齡 ≥ `_AUTO_REVIEW_MIN_AGE`（6h）→ 強制改為 `clear`／`expired`，
  source=`reconciler`，不採用模型結果。這是程式保證，不再依賴 prompt 規則。
- `_deterministic_verdict` 的既有分支未改動；確定性過期只在模型結果回來後才發生。
- Container 注入 `conversation_repository=conversation_repository`（`None` 時降級為空字串，行為與舊版相同）。
- 玩家側邊欄編輯入口：`PlayerGoalsPanel.vue` 的當下意圖區塊新增 ✎ 按鈕可直接
  PATCH 當下意圖（呼叫 `updateCharacter`，僅替換 `state.current_intent`）；
  意圖為空時顯示「點擊新增」入口。Admin 的 `CharacterEditPanel.vue` 編輯欄保留不動。
  （查證於工作區，2026-11-29）

**PF-16 之後（查證於工作區，2026-11-29）**：`register_guidance_retain.txt`
不再固定要求「追問、加碼」，改為服從每個語域分支都會帶入的「關係衝突時
的行為」一行；文字來源是角色欄位 `conflict_response_style`
（`auto` / `soothe` / `assertive` / `cool`），由玩家設定或角色卡預設。
四種姿態都不能永久退場；最長沉默仍受 `proactive_max_silence_hours` 約束。
`footer` 的同一段紀律也改成「追上去、留人——姿態依角色設定與當下情境」。

### 已知缺口

- 第 4、6 點合起來，就是「約會中離開一陣子再回來，角色當玩家不在」與
  「對話裡沒去洗澡，事後卻記得洗過」的成因。第二期（Part A/B/C）已在 source 處理
  前者的 prompt／行程表側與後者的 post-turn 寫回，設計見
  `ONGOING_INTERACTION_WRITEBACK_REFERENCE.md`。記憶化本身仍不讀對話，已記憶化的
  活動（含互動開始時的那一個）不會被補寫成共同活動。
- I-21 第一期已解決「互動中被忙碌延後」與「prompt 把新活動寫成正在做」。
  **仍未解決（第二期）**：行程本身不會因互動而改寫，其他讀行程的功能（主動訊息、
  feed、記憶化）仍把該時段當成已發生；超過 15 分鐘後回來的約會延續不處理。
  設計見 `ONGOING_INTERACTION_HOLD_REFERENCE.md`。
- 「排程中的約定訊息在聊天進行中仍會照發」（I-19）已處理，見上方第 7 點。
- 本頁其他段落的行號是 `3fc5836` 時的值，`chat_service.py` 之後有變動，行號
  已漂移（例如 `_maybe_defer_reply` 的呼叫點、`_run_post_turn` 本體）。以
  symbol 名稱搜尋為準；整頁重新對照時一併修正。

## 串流路徑的差異

`_start_message_stream` (2783) 重複前置與步驟 1–24，然後：

- `_describe_tools` (2982) + `asyncio.create_task(_generate_reply_with_tools(...))` (3003)
- 額外跑 `_load_prompt_template_overrides` (3127)、`_overlay_emotion_on_state` (3144)、
  `_fetch_address_preference` (3148)、`_resolve_experiment_overlay` (3152)、
  `_resolve_addresses` (3157)、`_load_address_change_lines` (3161)
- 品質閘門：`_reply_quality_gate_required` (3277) → `_review_chat_draft` (3290)
- 持久化與 post-turn 交給回傳的 `StreamFinalizer`

## 不可違反

- 使用者訊息在 LLM 呼叫**之前**就持久化（2364）。這是崩潰恢復的基礎，不要改成
  生成後才寫。
- `_build_pre_turn_journal` 必須在任何短路之前（2291），否則 undo 會缺快照。
- `_schedule_nsfw_safe_summary_generation` 是背景工作，回合不得等待（見
  `invariants.md` §A）。
- 送往 frontier 的歷史必須經 `sanitize_messages_for_tolerance`。
- 每個副作用對 `(turn_id, effect_kind)` 唯一，非冪等工作前先 claim。

## 測試

`chat_service.py` **沒有單一綜合測試檔**。覆蓋刻意拆成約 80 個檔案：

- 模組層：`tests/unit/test_chat_service.py`（31）、`test_chat_service_busy_defer.py`（19）
- harness：`busy_defer_harness.py`、`chat_stream_route_harness.py`、
  `external_chat_turn_harness.py`、`_messaging_harness.py`
- 行為層：`test_chat_tool_use.py`、`test_chat_vision_input.py`、
  `test_chat_turn_lease.py`、`test_chat_drain_gating.py`、`test_chat_idle_drift.py`、
  `test_chat_stage_nudge.py`、`test_chat_reply_quality_gate.py`、
  `test_chat_action_billing.py`、`test_chat_prompt_mirror_dedup.py`、
  `test_chat_world_event_recall.py`、`test_turn_undo*.py`、`test_story_scene_*_turn.py`
- 整合：`tests/integration/test_chat_user_isolation.py`（5）、
  `test_external_chat_turn_route_pg.py`（3）

改一個 turn-path 行為，預期要動「模組檔 + 該行為檔 + 可能一個 harness」。
