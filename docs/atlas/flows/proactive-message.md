---
doc: flow-proactive-message
tier: atlas
verified_at_commit: 191a01b
verified_at: 2026-11-29
sources:
  - src/kokoro_link/application/services/proactive_dispatcher.py
  - src/kokoro_link/application/services/proactive_contact_debt.py
  - src/kokoro_link/infrastructure/proactive/llm_intention_judge.py
  - src/kokoro_link/infrastructure/proactive/llm_decider.py
  - src/kokoro_link/infrastructure/proactive/heuristic_gate.py
  - src/kokoro_link/data/prompts/proactive/intention_judge.txt
  - src/kokoro_link/data/prompts/proactive/decider_instructions.txt
  - src/kokoro_link/data/prompts/proactive/decider_instructions_style.txt
  - src/kokoro_link/infrastructure/diversity/reply_evidence.py
  - src/kokoro_link/contracts/proactive.py
  - src/kokoro_link/infrastructure/prompt/current_intent.py
  - src/kokoro_link/infrastructure/prompt/character_identity.py
  - src/kokoro_link/application/services/current_intent_reconciler.py
  - src/kokoro_link/application/services/chat_service.py
  - src/kokoro_link/application/services/proactive_delivery/local_adapter.py
  - src/kokoro_link/application/services/proactive_delivery/eligible_binding.py
  - src/kokoro_link/application/services/stage_presence_store.py
  - src/kokoro_link/application/services/outbound_message_segments.py
symbols:
  - src/kokoro_link/application/services/proactive_dispatcher.py::ProactiveDispatcher
  - src/kokoro_link/application/services/proactive_dispatcher.py::evaluate
  - src/kokoro_link/application/services/proactive_dispatcher.py::_compute_idle_minutes
  - src/kokoro_link/application/services/proactive_dispatcher.py::_deliver_web
  - src/kokoro_link/application/services/proactive_dispatcher.py::_summarize_recent_dialogue
  - src/kokoro_link/application/services/proactive_dispatcher.py::_boundary_signal
  - src/kokoro_link/application/services/proactive_dispatcher.py::_record_carry_over
  - src/kokoro_link/application/services/proactive_contact_debt.py::evaluate_contact_debt
  - src/kokoro_link/application/services/proactive_contact_debt.py::resolve_pursuit_strength
  - src/kokoro_link/infrastructure/proactive/heuristic_gate.py::HeuristicProactiveGate
  - src/kokoro_link/infrastructure/proactive/heuristic_gate.py::policy_for
  - src/kokoro_link/infrastructure/proactive/llm_intention_judge.py::_optional_current_intent_block
  - src/kokoro_link/infrastructure/proactive/llm_intention_judge.py::_optional_deferred_intents_block
  - src/kokoro_link/infrastructure/prompt/current_intent.py::render_current_intent_fact_lines
  - src/kokoro_link/application/services/current_intent_reconciler.py::CurrentIntentReconciler
  - src/kokoro_link/application/services/chat_service.py::_send_message_turn
  - src/kokoro_link/application/services/proactive_delivery/local_adapter.py::LocalMessagingProactiveDeliveryAdapter
  - src/kokoro_link/application/services/proactive_delivery/local_adapter.py::_deliver
  - src/kokoro_link/infrastructure/proactive/llm_decider.py::_build_prompt
  - src/kokoro_link/application/services/proactive_dispatcher.py::_proactive_gate_context
  - src/kokoro_link/infrastructure/diversity/reply_evidence.py::build_proactive_opener_rotation_hints
  - src/kokoro_link/infrastructure/diversity/rhythm_cards.py::select_proactive_rhythm_card
  - src/kokoro_link/infrastructure/prompt/character_identity.py::render_character_voice_anchor_lines
  - src/kokoro_link/application/services/proactive_delivery/eligible_binding.py::list_eligible_proactive_bindings
  - src/kokoro_link/application/services/outbound_message_segments.py::send_stage_outbound
  - src/kokoro_link/application/services/stage_presence_store.py::read_stage_presence
  - src/kokoro_link/application/services/proactive_dispatcher.py::_resolve_proactive_interaction_mode
  - src/kokoro_link/application/services/proactive_dispatcher.py::STAGE_PROACTIVE_MIN_IDLE_MINUTES
---

# 流程：主動訊息

角色自己開口的那條路。本頁只寫已對照過程式碼的部分；未查證的段落明講。

## 兩層 LLM，順序固定

1. **動機與時機** — `infrastructure/proactive/llm_intention_judge.py`，
   prompt `data/prompts/proactive/intention_judge.txt`。輸出 JSON，其中
   `should_consume_slot` 決定這次 tick 要不要繼續。
2. **組稿與守門** — `infrastructure/proactive/llm_decider.py` 產生訊息草稿，
   之後才過品質守門（`novelty_gate`）。

`llm_intention_judge.py` 與 `llm_decider.py` **兩層都**接收
`infrastructure/prompt/current_intent.py::render_current_intent_fact_lines`，
也就是角色的「當下意圖」原文。這是意圖能左右主動訊息的原因。

## 判斷層看得到什麼（查證於 5d4793b，2026-11-29）

`intention_judge.txt` 的佔位只有這些：
`persona_block`、`role_boundary_block`、`interaction_block`、`now_local`、
`schedule_block`、`optional_current_intent`、`optional_recent_sent`、
`optional_unanswered_streak`、`optional_dialogue_summary`、
`optional_initial_relationship`、`optional_operator_persona`、
`optional_persona_curiosity`、`optional_memories`、`optional_active_goals`、
`optional_calendar`、`optional_weather`、`optional_world_event`、
`optional_story_events`、`optional_active_arc`、`optional_deferred_intents`、
`optional_pace_preference`、`optional_subjective_time`。

**沒有** register 剖面、沒有 `relationship_mode`。所以判斷層不知道某一輪的
爭執是表演性的（PF-13／PF-14 修的訊號只到聊天回合與回覆守門，
`_profile_proactive_register` 拿到的是**草稿寫完之後**用的語域，判斷層在此之前）。

自 PF-16 起，判斷層的 `${interaction_block}`（Python 組裝，不是新模板佔位）
另外帶入：玩家已開啟主動訊息（判斷只提供建議）、玩家設定的最長沉默、
角色此刻的追求強度（`gentle`／`standard`／`intense`）、距離上次實際送出
的小時數與是否已形成聯絡欠帳，以及最近的「不要聯絡／拉黑」訊號年齡和
那之後玩家是否還主動說話。因為走既有 `interaction_block`，baseline 與
hosted overlay 不需要新增同步的佔位。

## 「玩家說不再聯絡」為什麼會讓角色永遠不開口（查證於 5d4793b，2026-11-29）

沒有程式閘門。`should_consume_slot=false` 就跳過，而這個判斷完全是
判斷層 LLM 的自由決定。prompt 的相關條文只有兩條：

- 「不要把『對方暫時沒有回覆』本身當成拒絕理由」——只涵蓋**沉默**，
  沒有涵蓋**明講封鎖**。
- 「擋掉像廣告、日記廣播、捏造緊急性、或逐字重複同一題材的推播」。

沒有任何一條說「表演性的封鎖不算真界線」，也沒有任何一條要求判斷層考慮
「那個封鎖訊號是多久以前、對方有沒有再強化過」。

結果是自我維持的迴圈：`_summarize_recent_dialogue` 每次都把同一段逐字稿
（含「我要拉黑你」「（你已被桃子拉黑）」與角色的「我不再傳了」）餵給判斷層，
判斷層每次都讀成真實封鎖、每次都 skip。時間過去不會改變結論，因為判斷層
手上沒有「這已經過多久」這個判斷依據。

`optional_deferred_intents` 也不是出口：`_optional_deferred_intents_block`
只讀 `context.deferred_intents[0]`，而 `should_consume_slot=false` 的放棄
本來就不會留下可指認的 `revisit_at_iso`。

**另外三個把封鎖固化的來源（查證於 5d4793b，2026-11-29）：**

- `data/prompts/proactive/decider_instructions.txt:7` 把「識相退一步給空間」
  列為允許的心境之一——它沒有時限，可以讀成永久退開。
- `data/prompts/post_turn/processor.txt:91` 要求負面事件寫成
  salience ≥ 0.85 的 `relationship` 記憶。玩家說「要拉黑你」會被固化成
  「對方封鎖我」，之後每一輪都經 `optional_memories` 回到判斷層。
- `data/prompts/post_turn/processor.txt:103` 對 `current_intent` 沒有任何
  內容限制，可以寫出「停止聯絡對方」這種自我封口，而意圖又同時餵給
  判斷層與組稿層（見上）。

產品層級的處置見 `CHARACTER_CONTACT_BOUNDARY_POLICY_REFERENCE.md`。

## PF-16：建議制、聯絡欠帳與玩家設定（查證於 191a01b + PF-16 工作區，2026-11-29）

- **`hold_reason`**：判斷層輸出可機器讀取的 skip 原因
  （`safety`／`timing`／`no_motive`／`duplicate`／`other`）。只有 `safety`
  （自傷、醫療危機、未成年、脅迫、NSFW 明確停止訊號）能否決已到期的欠帳；
  其餘都降級為建議。`reason` 是給操作者看的自然語言，dispatcher 不對它分支。
- **放棄必留重評**：`should_consume_slot=false` 且 `inner_motive` 為空時，
  dispatcher 補一筆 12 小時後的重評，動機是系統字串
  「重新確認是否仍要維持沉默」。已有動機的 skip 仍靠 deferred intent 的 TTL
  浮現，不額外塞鬧鐘（額外鬧鐘會每次繞過冷卻）。`safety` 且無動機時不建立。
- **聯絡欠帳**：`proactive_contact_debt.evaluate_contact_debt` 以
  剩餘額度、安靜時段、玩家是否已互動、最後一次**實際送出**（沒有則用角色
  `created_at`）與追求強度門檻（gentle 24h／standard 12h／intense 6h，
  以玩家設定的最長沉默為下限）
  計算。欠帳到期且判斷層的 `hold_reason != "safety"` 時，dispatcher 越過
  skip 進入 decider，並在 prompt 尾端加一段低壓指令；decider 仍可選擇不說。
- **追求強度**：角色欄位 `proactive_pursuit_strength`（`auto` 時由既有的
  `operator_pace_preference` 推導），只決定欠帳門檻，不決定「能不能」。
- **待回覆（carry-over）**：每日額度用完、`proactive_carry_over_enabled=True`
  且玩家已互動時，建立一筆 `trigger="carry_over"` 的 deferred intent；
  重評點是下一個當地日 09:00（安靜時段結束更晚則取較晚者），不在午夜
  額度重置時發。只保留一筆；玩家先說話（`state.last_active_at > created_at`）
  即 consume。
- **安靜時段**：dispatcher 用 `QuietHoursService.window(user_id=character.user_id)`
  解析玩家視窗，透過 gate 的 `quiet_hour_start` / `quiet_hour_end` 參數
  覆寫寫死的 00–07 預設。承諾型 trigger（`PENDING_FOLLOW_UP` /
  `SCHEDULED_PROMISE`）仍走既有豁免。服務未接線時維持 00–07。
- **最長沉默**：`CurrentIntentReconciler` 的自我封口到期改用
  `character.proactive_max_silence_hours`（1–168，預設 6）；
  `auto_review_min_age` 只保留為「多久才值得再問一次」的節流，不是沉默上限。
- **關係衝突姿態**：角色欄位 `conflict_response_style`
  （`auto` / `soothe` / `assertive` / `cool`）由玩家設定或角色卡預設；
  判斷層的 `interaction_block` 與組稿層的角色設定都會帶入
  `render_conflict_response_line` 的一行「關係衝突時的行為」。四種姿態都
  不能永久退場；它只決定「怎麼靠近」，不決定「能不能」。

## PF-17：一次組稿、多通道分流，只算一則（查證於 26ee8e0，2026-11-29）

- 一次主動組稿會送到每個可用 sink（web conversation、Telegram 綁定、hosted
  line），**每個通道各寫一筆 assistant 訊息**；`proactive_attempt` 只有一筆
  `sent`。
- `_summarize_recent_dialogue` 讀的是 `recent_messages_for_character`（跨來源
  合併），因此同一句話在合併時間軸上出現兩次；判斷層讀到「近半小時已連續
  送出兩則相同道歉」，就把下一則開場判成重複而 skip——即使玩家只收到一則。
- `_collapse_fanout_duplicates`（PF-17）在 sanitize 之後、摘要／逐字尾／
  語域 turns 之前，把「內容完全相同、時間相差 ≤10 分鐘的 assistant 行」收成
  最早那一筆。只收 assistant：玩家自己重複同一句話是行為，不是分流。
- 這是資料形狀的修正，不是政策分支；判斷層仍自行決定要不要開口。

## 與進行中聊天回合的競態窗口（查證於 7ab408e，2026-12-13）

1. **開頭閒置閘門看不到尚未回覆的玩家訊息**：`chat_service.py::_send_message_turn`（及外部通道的 `external_turn.persist_user_turn`）在呼叫 LLM 前即落庫玩家訊息，但 `CharacterState.last_active_at`（`final_state.with_active_now(now)`）直到回合生成完成才寫回 `character_repository`。`proactive_dispatcher.py::_compute_idle_minutes` 只讀 `character.state.last_active_at`，不查最新 `messages` 也不檢 chat turn lease，故 `HeuristicProactiveGate` 的 10 分鐘閒置門檻在回合進行中仍讀到舊值而放行；隨後的 `_summarize_recent_dialogue` 卻會讀到跨來源 `recent_messages_for_character` 裡剛落庫的玩家訊息，使主動管線把該則未回覆訊息當成主動話題素材。
2. **送出前沒有二次新鮮度檢查**：`ProactiveDispatcher.evaluate` 通過 gate 後依序執行摘要、`persona_curiosity`、`proactive_intention`、`proactive_message`、`register_profile`、`novelty_gate`、`outcome_claim_judge`，全程耗時可達數分鐘；進入 `_deliver_web`／`_deliver_external` 前不再重讀 `character.state.last_active_at` 或最新 `messages`，即使期間正常聊天回合已完成回覆，主動訊息仍照常派送。
3. **Web 與外部通道落庫時間戳不一致**：`ProactiveDispatcher._deliver_web` 以 tick 開始時的 `when` 寫入 web `Message`，而 `LocalMessagingProactiveDeliveryAdapter._deliver` 建構 `Message(role=MessageRole.ASSISTANT, content=text)` 未傳 `created_at`（落庫為實際送達牆鐘時間）；兩者時間差等於整次主動評估耗時。

## 同場通道抑制與承諾型去重現況（查證於 7f4a64f，2026-12-19，by Antigravity）

- **Phase 2 已修（`PF-26`，2026-12-19，by Antigravity）：** `HeuristicProactiveGate` 維持 10 分鐘冷卻不變；`ProactiveDispatcher` 已補入 `_effective_idle_minutes`（併查最新落庫訊息）、`_recent_stage_activity`（60 分鐘內於 `_summarize_recent_dialogue` 注入 `【同場互動狀態】`）、送出前 `_pre_delivery_freshness_block_reason` 二次新鮮度檢查（中止競態推播並記 `GATE_BLOCKED`）及 `has_recent_sent_attempt_in_window`。
- `PendingFollowUpDispatcher._should_skip_duplicate_morning_promise` 於清晨 05:00–11:59 檢查同窗已發過早安主動訊息且無媒體義務時，直接取消重複的 `SCHEDULED_PROMISE`。

## 主動訊息反重複、20 張節奏抽牌與語感實況（`I-45`／`F-34` Phase F，2026-12-20，by Antigravity）

- **解耦聊天 `self_rep_hint`**：`ProactiveDispatcher` 與 `LLMProactiveDecider._build_prompt` 已不再注入聊天室 `self_repetition_hint`，避免聊天的局部文體修補指令壓縮主動訊息。
- **20 張世界觀／種族中立 Roll-Card 牌組**：`infrastructure/diversity/rhythm_cards.py::select_proactive_rhythm_card` 分 5 大類共 20 張牌（避開最近 4 張，經 `app_runtime_settings` 獨立前綴 `rhythm_deck:` 失敗容錯共享；不碰 `CharacterDisposition` 欄位）；其中 `world_news_or_lore` 條件自適應：`world_awareness_enabled && has_world_event_seed` → 真實新聞觀點、`world_frame != "modern"` → 輕量架空見聞／傳聞（不改寫主線／不捏造永久 NPC）、現代角關閉新聞或無新聞種子則排除。
- **其餘既有機制**：`LLMProactiveDecider._build_prompt` 共用 `PROSE_NATURALNESS_LINES`（含 Phase G 第 5 條：文青「卻像／彷彿」反差比喻與「感嘆＋比喻＋你會不會…」三段式約束）與 `reply_evidence.py::build_proactive_opener_rotation_hints`（已移除 `15–25 字碎片短句` 等長縮短指令，僅留稱呼起手／`……`／問句二選一），並在 `decider_instructions` 之前插入共用 2 行尾端聲線錨點 `character_identity.py::render_character_voice_anchor_lines`（僅讀 `personality`＋`speaking_style`，2026-12-20，by Antigravity）；另過濾 `used_story_event_ids_today`，`LLMProactiveDecider` 透過 `site_settings_holder.llm_sampling` 套用聊天／主動共用採樣參數，品質重試（`is_quality_retry=True`）自動昇溫。

## 同場主動訊息（`I-05`／`F-37`，2026-12-20，by Antigravity）

- **雙訊號模式判定（`_resolve_proactive_interaction_mode`）**：`PENDING_FOLLOW_UP`、`SCHEDULED_PROMISE`、`ADMIN_REACTIVATION` 維持 `"messaging"`；其餘觸發在玩家未切回一般遠距 `messaging` 的前提下，若符合下列任一條件即切換為 `"stage"`：(1) 當前行程為 `is_confirmed_shared_with_operator` 且非純線上遠距聊天（`_is_online_only_activity` 為 `False`）；(2) 最近一次同場互動（跨 `*_stage` 對話串或 `stage_presence_store.py::read_stage_presence` 之 `web_stage` 紀錄）距今 ≤ **2 小時**（`STAGE_PROACTIVE_RECENT_WINDOW`）。
- **靜置門檻與安全護欄**：`"stage"` 模式透過 `HeuristicProactiveGate.check(..., min_idle_minutes=15.0)` 使用 `STAGE_PROACTIVE_MIN_IDLE_MINUTES`（遠距維持 10 分鐘）；安靜時段、睡眠／就寢活動、冷卻時間、每日額度、起幕（Story Scene）與送出前二次新鮮度檢查照常生效。
- **投遞優先順序（`eligible_binding.py`＋`local_adapter.py`＋`ProactiveDispatcher`）**：
  1. 優先查詢啟用且 `accepts_proactive=True` 的外部 `stage` 綁定（`list_eligible_proactive_bindings(..., interaction_mode="stage")`）；命中時**僅發外部同場頻道**（關閉本次 `web_enabled`，WebUI 透過 `I-39` 統一時間軸同步顯示），經 `outbound_message_segments.py::send_stage_outbound` 保留 `*...*` 轉平台原生斜體並落庫 `<platform>_stage`。
  2. 無外部 `stage` 綁定時，若 `character.accepts_web_proactive=True` 則退回 WebUI（`_deliver_web`）。
  3. 兩者皆無時記 `NO_BINDING`，**絕不退回**一般遠距 `messaging` 外部頻道或 hosted 遠距通道。
- **Python 側條件語境（不動 `baseline.lock.json`）**：`ProactiveContext.interaction_mode="stage"` 時，`llm_intention_judge.py` 追加 `_STAGE_PROACTIVE_JUDGE_LINES`、`llm_decider.py` 跳過遠距 `rhythm_card_line` 並於 `decider_instructions` 後追加 `_STAGE_PROACTIVE_DECIDER_FRAMING`（允許簡短第一人稱 `*...*` 動作、單段連貫輸出、禁遠距措辭、字數上限放寬至 450）。`"messaging"` 模式輸出逐字不變。

## 相關

- 意圖本身的生命週期（誰寫、誰清、6 小時門檻）見
  [chat-turn.md §8 的 PF-15 段](chat-turn.md)。
- 改動落點：[change-map.md](../change-map.md) #4。
