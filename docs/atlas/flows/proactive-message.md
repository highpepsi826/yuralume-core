---
doc: flow-proactive-message
tier: atlas
verified_at_commit: 5d4793b
verified_at: 2026-11-29
sources:
  - src/kokoro_link/application/services/proactive_dispatcher.py
  - src/kokoro_link/infrastructure/proactive/llm_intention_judge.py
  - src/kokoro_link/infrastructure/proactive/llm_decider.py
  - src/kokoro_link/data/prompts/proactive/intention_judge.txt
  - src/kokoro_link/contracts/proactive.py
  - src/kokoro_link/infrastructure/prompt/current_intent.py
  - src/kokoro_link/application/services/current_intent_reconciler.py
symbols:
  - src/kokoro_link/application/services/proactive_dispatcher.py::ProactiveDispatcher
  - src/kokoro_link/application/services/proactive_dispatcher.py::_summarize_recent_dialogue
  - src/kokoro_link/application/services/proactive_dispatcher.py::_profile_proactive_register
  - src/kokoro_link/infrastructure/proactive/llm_intention_judge.py::_optional_current_intent_block
  - src/kokoro_link/infrastructure/proactive/llm_intention_judge.py::_optional_deferred_intents_block
  - src/kokoro_link/infrastructure/prompt/current_intent.py::render_current_intent_fact_lines
  - src/kokoro_link/application/services/current_intent_reconciler.py::CurrentIntentReconciler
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

## 相關

- 意圖本身的生命週期（誰寫、誰清、6 小時門檻）見
  [chat-turn.md §8 的 PF-15 段](chat-turn.md)。
- 改動落點：[change-map.md](../change-map.md) #4。
