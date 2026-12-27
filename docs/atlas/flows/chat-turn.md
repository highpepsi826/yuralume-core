---
doc: flow-chat-turn
tier: atlas
verified_at_commit: 3fc5836
verified_at: 2026-11-21
sources:
  - src/kokoro_link/application/services/chat_service.py
  - src/kokoro_link/application/services/character_service.py
  - src/kokoro_link/application/services/current_intent_reconciler.py
  - src/kokoro_link/application/services/dialogue_checkpoint/window.py
  - src/kokoro_link/application/services/character_life_context.py
  - src/kokoro_link/application/services/event_curator_service.py
  - src/kokoro_link/application/services/event_seed_dispenser.py
  - src/kokoro_link/application/services/schedule_weather_drift_service.py
  - src/kokoro_link/application/services/active_llm_provider.py
  - src/kokoro_link/application/services/proactive_dispatcher.py
  - src/kokoro_link/bootstrap/settings.py
  - src/kokoro_link/infrastructure/prompt
  - src/kokoro_link/infrastructure/prompt/sections/identity.py
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py
  - src/kokoro_link/application/services/busy_defer_policy.py
  - src/kokoro_link/application/services/schedule_service.py
  - src/kokoro_link/infrastructure/busy/llm_decider.py
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py
  - src/kokoro_link/domain/value_objects/presence_frame.py
  - src/kokoro_link/application/services/ongoing_interaction.py
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py
  - src/kokoro_link/domain/entities/schedule.py
  - src/kokoro_link/application/services/stage_presence_store.py
  - src/kokoro_link/application/services/messaging_dispatcher.py
  - src/kokoro_link/infrastructure/llm/openai_compatible.py
  - src/kokoro_link/contracts/reply_quality.py
  - src/kokoro_link/infrastructure/diversity/reply_evidence.py
  - src/kokoro_link/infrastructure/prompt/weather_freshness.py
  - src/kokoro_link/infrastructure/self_repetition/llm_extractor.py
  - src/kokoro_link/data/prompts/self_repetition/extractor.txt
  - src/kokoro_link/data/prompts/busy/decider.txt
  - src/kokoro_link/data/prompts/post_turn/processor.txt
  - src/kokoro_link/data/prompts/novelty_gate/gate.txt
  - src/kokoro_link/application/services/schedule_memorializer.py
  - src/kokoro_link/domain/services/shared_activity_evidence.py
  - src/kokoro_link/contracts/post_turn.py
  - src/kokoro_link/infrastructure/state/llm_current_intent_reviewer.py
  - src/kokoro_link/data/prompts/state/current_intent_reconcile.txt
  - src/kokoro_link/api/routes/chat.py
  - src/kokoro_link/api/routes/schedule.py
  - src/kokoro_link/application/dto/schedule.py
  - src/kokoro_link/application/services/chat_stream_relay.py
  - src/kokoro_link/application/services/chat_turn_lease.py
  - src/kokoro_link/infrastructure/persistence/sa_conversation_repository.py
  - src/kokoro_link/infrastructure/persistence/models.py
  - src/kokoro_link/application/services/turn_undo_service.py
  - src/kokoro_link/application/services/turn_undo/registry.py
  - src/kokoro_link/application/services/turn_undo/steps/schedule.py
  - src/kokoro_link/domain/services/mirrored_message_dedup.py
  - frontend/src/utils/scheduleParticipants.ts
  - frontend/src/components/SchedulePanel.vue
  - frontend/src/components/PlayerScheduleCard.vue
  - frontend/src/components/PlayerGoalsPanel.vue
  - src/kokoro_link/domain/entities/open_loop.py
  - src/kokoro_link/application/services/open_loop_service.py
  - src/kokoro_link/infrastructure/persistence/sa_open_loop_repository.py
  - src/kokoro_link/infrastructure/prompt/open_loops.py
  - src/kokoro_link/application/services/turn_undo/steps/open_loops.py
  - src/kokoro_link/application/services/outbound_message_segments.py
  - src/kokoro_link/application/services/messaging_account_service.py
  - src/kokoro_link/application/services/proactive_delivery/eligible_binding.py
  - src/kokoro_link/application/services/telegram_polling_service.py
  - src/kokoro_link/domain/entities/messaging_account.py
  - src/kokoro_link/contracts/outbound_deliveries.py
  - src/kokoro_link/infrastructure/messaging/telegram/parser.py
  - src/kokoro_link/infrastructure/messaging/telegram/adapter.py
  - src/kokoro_link/application/services/operator_persona_service.py
  - src/kokoro_link/infrastructure/persona/interaction_strength_calculator.py
  - src/kokoro_link/infrastructure/persistence/sa_turn_journal_repository.py
  - src/kokoro_link/application/services/relationship_milestone_service.py
  - src/kokoro_link/infrastructure/schedule/llm_aftermath.py
  - src/kokoro_link/infrastructure/schedule/llm_planner.py
  - src/kokoro_link/infrastructure/memory/ranker.py
  - src/kokoro_link/application/services/feed_candidates.py
  - src/kokoro_link/application/services/behavioral_pattern_service.py
  - src/kokoro_link/infrastructure/behavior/llm_phrase_habit_extractor.py
  - src/kokoro_link/application/services/output_quality/orchestrator.py
  - src/kokoro_link/infrastructure/prompt/sections/order.py
  - src/kokoro_link/infrastructure/prompt/prose_naturalness.py
  - src/kokoro_link/infrastructure/prompt/state_tone.py
  - src/kokoro_link/infrastructure/prompt/character_identity.py
  - src/kokoro_link/application/services/self_repetition_store.py
  - src/kokoro_link/infrastructure/self_repetition/llm_extractor.py
  - src/kokoro_link/infrastructure/diversity/rhythm_cards.py
  - src/kokoro_link/contracts/llm.py
  - src/kokoro_link/application/services/auto_consolidation_trigger.py
  - src/kokoro_link/application/services/memory_consolidation_service.py
  - src/kokoro_link/infrastructure/memory/clustering.py
  - src/kokoro_link/domain/entities/emotion_event.py
  - src/kokoro_link/contracts/prompt_material_digest.py
  - src/kokoro_link/infrastructure/prompt/llm_material_digester.py
  - src/kokoro_link/data/prompts/prompt/material_digest.txt
  - src/kokoro_link/infrastructure/prompt/initial_relationship.py
  - src/kokoro_link/infrastructure/prompt/player_persona_note_lines.py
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
  - src/kokoro_link/application/services/chat_service.py::_describe_calendar
  - src/kokoro_link/application/services/chat_service.py::_describe_weather
  - src/kokoro_link/application/services/character_life_context.py::_ambient_lines
  - src/kokoro_link/application/services/chat_service.py::_load_world_event_context
  - src/kokoro_link/application/services/chat_service.py::_load_world_event_recall
  - src/kokoro_link/application/services/event_curator_service.py::EventCuratorService
  - src/kokoro_link/application/services/event_seed_dispenser.py::EventSeedDispenser
  - src/kokoro_link/application/services/schedule_weather_drift_service.py::ScheduleWeatherDriftService
  - src/kokoro_link/contracts/reply_quality.py::ReplyDiversityEvidence
  - src/kokoro_link/infrastructure/diversity/reply_evidence.py::build_reply_diversity_evidence
  - src/kokoro_link/infrastructure/prompt/weather_freshness.py::render_weather_fact_lines
  - src/kokoro_link/application/services/chat_service.py::_maybe_schedule_repetition_check
  - src/kokoro_link/application/services/chat_service.py::_do_repetition_check
  - src/kokoro_link/infrastructure/self_repetition/llm_extractor.py::LLMSelfRepetitionExtractor
  - src/kokoro_link/application/services/self_repetition_store.py::write_shared_self_repetition_hint
  - src/kokoro_link/application/services/self_repetition_store.py::read_shared_self_repetition_hint
  - src/kokoro_link/infrastructure/diversity/rhythm_cards.py::select_proactive_rhythm_card
  - src/kokoro_link/application/services/chat_service.py::_reply_quality_risk_score
  - src/kokoro_link/application/services/dialogue_checkpoint/window.py::PROMPT_RAW_TAIL_MESSAGES
  - src/kokoro_link/bootstrap/settings.py::MINIMUM_DIALOGUE_WINDOW_MESSAGES
  - src/kokoro_link/infrastructure/prompt/sections/identity.py::_CORE_PRINCIPLES_LINES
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
  - src/kokoro_link/application/services/messaging_dispatcher.py::handle_inbound
  - src/kokoro_link/application/services/messaging_dispatcher.py::_send_generation_failure_notice
  - src/kokoro_link/infrastructure/llm/openai_compatible.py::_generate_primary
  - src/kokoro_link/application/services/ongoing_interaction.py::resolve_ongoing_interaction
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py::OngoingInteraction
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py::schedule_yields_to_conversation
  - src/kokoro_link/application/services/ongoing_interaction.py::ONGOING_INTERACTION_HOLD
  - src/kokoro_link/domain/entities/schedule.py::has_live_operator_commitment
  - src/kokoro_link/domain/entities/schedule.py::OPERATOR_INVOLVEMENT_ROLES
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_build_prompt
  - src/kokoro_link/domain/entities/schedule.py::is_confirmed_shared_with_operator
  - src/kokoro_link/domain/value_objects/ongoing_interaction.py::StageCopresenceContext
  - src/kokoro_link/application/services/chat_service.py::_derive_stage_copresence
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_render_stage_copresence_section
  - src/kokoro_link/application/services/stage_presence_store.py::write_stage_presence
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
  - src/kokoro_link/api/routes/chat.py::_CHAT_SSE_HEARTBEAT_SECONDS
  - src/kokoro_link/application/services/chat_stream_relay.py::DETACHED_TURN_TIMEOUT_SECONDS
  - src/kokoro_link/application/services/chat_stream_relay.py::TurnStreamRelay
  - src/kokoro_link/application/services/chat_stream_relay.py::next_frame
  - src/kokoro_link/application/services/chat_turn_lease.py::DEFAULT_TURN_LEASE_TTL_SECONDS
  - src/kokoro_link/application/services/chat_service.py::get_latest_conversation
  - src/kokoro_link/infrastructure/persistence/sa_conversation_repository.py::latest_for_character
  - src/kokoro_link/infrastructure/persistence/sa_conversation_repository.py::latest_page_for_character
  - src/kokoro_link/infrastructure/persistence/sa_conversation_repository.py::unified_page_for_character
  - src/kokoro_link/infrastructure/persistence/models.py::MessagingAccountRow
  - src/kokoro_link/application/services/messaging_dispatcher.py::_ensure_conversation
  - src/kokoro_link/application/services/auto_consolidation_trigger.py::maybe_trigger
  - src/kokoro_link/application/services/auto_consolidation_trigger.py::run_scheduled_batch
  - src/kokoro_link/application/services/memory_consolidation_service.py::consolidate
  - src/kokoro_link/infrastructure/memory/clustering.py::cluster_by_similarity
  - src/kokoro_link/contracts/due_jobs.py::MEMORY_CONSOLIDATION_KIND
  - src/kokoro_link/application/services/turn_undo_service.py::undo_last_turn
  - src/kokoro_link/application/services/turn_undo/registry.py::UNDO_STEPS
  - src/kokoro_link/application/services/turn_undo/steps/schedule.py::ScheduleRestoreStep
  - src/kokoro_link/domain/services/mirrored_message_dedup.py::dedupe_mirrored_messages
  - src/kokoro_link/domain/services/mirrored_message_dedup.py::dedupe_unified_display_messages
  - frontend/src/utils/scheduleParticipants.ts::isSharedWithOperator
  - src/kokoro_link/application/services/open_loop_service.py::OpenLoopService
  - src/kokoro_link/infrastructure/persistence/sa_open_loop_repository.py::SAOpenLoopRepository
  - src/kokoro_link/infrastructure/prompt/open_loops.py::render_open_loops_lines
  - src/kokoro_link/application/services/turn_undo/steps/open_loops.py::OpenLoopDeleteStep
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_render_open_loop_section
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_parse_new_open_loops
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_parse_open_loop_updates
  - src/kokoro_link/application/services/chat_service.py::_load_due_open_loops
  - src/kokoro_link/application/services/outbound_message_segments.py::strip_action_narration
  - src/kokoro_link/application/services/outbound_message_segments.py::segment_outbound_message
  - src/kokoro_link/application/services/outbound_message_segments.py::prepare_stage_outbound_messages
  - src/kokoro_link/application/services/outbound_message_segments.py::normalize_whatsapp_stage_italics
  - src/kokoro_link/application/services/messaging_account_service.py::MessagingAccountService
  - src/kokoro_link/application/services/proactive_delivery/eligible_binding.py::list_eligible_proactive_bindings
  - src/kokoro_link/application/services/telegram_polling_service.py::TelegramPollingService
  - src/kokoro_link/domain/entities/messaging_account.py::MessagingAccount
  - src/kokoro_link/domain/value_objects/presence_frame.py::external_stage
  - src/kokoro_link/infrastructure/messaging/telegram/parser.py::_apply_italic_entities
  - src/kokoro_link/infrastructure/messaging/telegram/adapter.py::TelegramAdapter
  - src/kokoro_link/application/services/chat_service.py::_digest_emotion_lines
  - src/kokoro_link/application/services/chat_service.py::_digest_story_arc_lines
  - src/kokoro_link/application/services/chat_service.py::_digest_feed_lines
  - src/kokoro_link/application/services/chat_service.py::_maybe_apply_idle_drift
  - src/kokoro_link/application/services/chat_service.py::_reply_quality_risk_score
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_response_format_instruction
  - src/kokoro_link/application/services/operator_persona_service.py::_render_layer4
  - src/kokoro_link/infrastructure/persona/interaction_strength_calculator.py::InteractionStrengthCalculator
  - src/kokoro_link/infrastructure/persistence/sa_turn_journal_repository.py::SaTurnJournalRepository
  - src/kokoro_link/application/services/relationship_milestone_service.py::RelationshipMilestoneService
  - src/kokoro_link/infrastructure/schedule/llm_aftermath.py::_CLAIM_RULES
  - src/kokoro_link/infrastructure/schedule/llm_planner.py::LLMSchedulePlanner
  - src/kokoro_link/application/services/schedule_service.py::_build_overnight_carryover_note
  - src/kokoro_link/infrastructure/schedule/llm_planner.py::_coerce_operator_involvement
  - src/kokoro_link/infrastructure/schedule/llm_planner.py::_merge_pre_commitments
  - src/kokoro_link/domain/entities/schedule.py::is_online_only_activity
  - src/kokoro_link/domain/entities/schedule.py::is_overnight_sleep_or_stay_activity
  - src/kokoro_link/domain/entities/schedule.py::is_morning_wakeup_continuation_activity
  - src/kokoro_link/domain/entities/schedule.py::OvernightSharedCarryover
  - src/kokoro_link/infrastructure/schedule/llm_planner.py::_apply_overnight_carryover_involvement
  - src/kokoro_link/application/services/schedule_service.py::_detect_overnight_shared_carryover
  - src/kokoro_link/application/services/schedule_service.py::_sync_next_day_overnight_carryover
  - src/kokoro_link/application/services/schedule_service.py::_bridge_continuous_shared_stay
  - src/kokoro_link/infrastructure/memory/ranker.py::rank_hybrid
  - src/kokoro_link/application/services/feed_candidates.py::FeedCandidateCollector
  - src/kokoro_link/application/services/behavioral_pattern_service.py::_observe_phrase_habits
  - src/kokoro_link/infrastructure/behavior/llm_phrase_habit_extractor.py::LLMPhraseHabitExtractor
  - src/kokoro_link/infrastructure/prompt/sections/identity.py::_render_phrase_habit_block
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_retry_directive_block
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_recent_self_lines_block
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_self_repetition_hint_block
  - src/kokoro_link/application/services/output_quality/orchestrator.py::OutputQualityOrchestrator
  - src/kokoro_link/infrastructure/llm/openai_compatible.py::_build_payload
  - src/kokoro_link/infrastructure/prompt/prose_naturalness.py::PROSE_NATURALNESS_LINES
  - src/kokoro_link/application/services/self_repetition_store.py::read_shared_self_repetition_hint
  - src/kokoro_link/contracts/llm.py::SamplingOverrides
  - src/kokoro_link/infrastructure/diversity/reply_evidence.py::detect_overused_phrase_habits
  - src/kokoro_link/infrastructure/diversity/reply_evidence.py::_user_mirroring_evidence_lines
  - src/kokoro_link/infrastructure/prompt/state_tone.py::affection_tone
  - src/kokoro_link/infrastructure/prompt/state_tone.py::energy_tone
  - src/kokoro_link/application/services/operator_persona_service.py::OperatorPersonaService
  - src/kokoro_link/application/services/operator_persona_service.py::_clean_persona_value_for_prompt
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_character_voice_anchor
  - src/kokoro_link/infrastructure/prompt/character_identity.py::render_character_voice_anchor_lines
  - src/kokoro_link/infrastructure/behavior/llm_phrase_habit_extractor.py::is_filtered_phrase_habit
  - src/kokoro_link/domain/entities/emotion_event.py::EmotionEvent
  - src/kokoro_link/domain/entities/emotion_event.py::is_prompt_visible_emotion_event
  - src/kokoro_link/application/services/chat_service.py::_format_attributed_evidence_quote
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_resolve_dialogue_speaker_labels
  - src/kokoro_link/contracts/prompt_material_digest.py::PromptMaterialDigestContext
  - src/kokoro_link/infrastructure/prompt/llm_material_digester.py::_build_prompt
  - src/kokoro_link/infrastructure/prompt/sections/state.py::_render_emotion_events_block
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_ROLE_LABELS
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_format_history_line
  - src/kokoro_link/infrastructure/prompt/initial_relationship.py::render_relationship_context_lines
  - src/kokoro_link/infrastructure/prompt/player_persona_note_lines.py::render_player_persona_note_lines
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

#### 對話視窗、事實衝突與現實世界脈絡的實際閘門（查證於 e095082，2026-12-13）

- **對話視窗與原文尾端**：
  - `chat_service.py::_RECENT_MESSAGE_LIMIT = 16`（自 `8` 調升）為未啟用 DH3 checkpoint 擴展時的預設載入上限。
  - `dialogue_checkpoint/window.py::PROMPT_RAW_TAIL_MESSAGES = 6`（自 `3` 調升，亦綁定為 `chat_service.py::_PROMPT_RAW_RECENT_MESSAGE_LIMIT`）是必定原文保留的尾端則數（約 3 輪完整往返），由 prompt 組裝器、checkpoint updater（拒收尾端）與 turn undo guard 三方共用；介於 checkpoint 與 raw tail 之間的 `middle` 在預算內原文渲染，超預算由 updater 合併。
  - 三個常數之間有一條測試強制的幾何關係（`tests/unit/test_dialogue_checkpoint_settings.py::test_the_floor_is_pinned_to_the_constants_it_is_derived_from`）：`MINIMUM_DIALOGUE_WINDOW_MESSAGES`（`bootstrap/settings.py`，`16`）`== chat_service.py::_RECENT_MESSAGE_LIMIT`，且必須 `> PROMPT_RAW_TAIL_MESSAGES + WINDOW_PRESSURE_SAFETY_MARGIN`（`window.py::WINDOW_PRESSURE_SAFETY_MARGIN = 3`；目前 `16 > 6 + 3`）。換句話說，調大 raw tail 則數時，`_RECENT_MESSAGE_LIMIT` 與 `MINIMUM_DIALOGUE_WINDOW_MESSAGES` 必須同步調大到至少「新 raw tail + 4」以上，否則這條測試會先炸。
- **事後記憶假設分離與聊天事實衝突優先序（I-35 Phase 1 B1/B2，2026-12-13）**：
  - `data/prompts/post_turn/processor.txt` 加入獨立的「事實與假設區分紀律」段，明文禁止將假設性討論、玩笑、反話或「如果…會怎樣」寫成既成事實寫入 `memories`（極少數需留存時須明標「（假設討論／開玩笑）」且 `salience <= 0.35`）、也禁止據此輸出 `schedule_adjustments` 或 `message_promises`。
  - `infrastructure/prompt/sections/identity.py::_CORE_PRINCIPLES_LINES`（位於可快取前綴 `core_principles` 內）加入「事實衝突優先序」（**最新明確的對話決定與現場共識 ＞ 即時天氣與物理現實 ＞ 原訂今日行程 ＞ 較舊記憶或故事節拍**）與「假設與玩笑區分」；同時 `infrastructure/prompt/sections/schedule.py::_render_schedule_block` 在非進行中互動分支把標題自過強的「唯一真實來源…一律以本段為準」軟化為「基準…依上方『事實衝突優先序』以現場對話與現實為準」。
- **日曆、天氣與世界事件（新聞）的實際注入與閘門**：
  - `chat_service.py::_describe_calendar` 與 `_describe_weather`（透過 `ScheduleService`，天氣為 async Open-Meteo adapter）皆依 `operator` 所在地／時區取值並 fail-soft 回空字串；在 `order.py::SECTION_ORDER` 中位於 `timing` 之後、`schedule` 之前（每輪重算區，不屬前綴快取）。
  - `chat_service.py::_load_world_event_context`（最多 peek **2** 則未領取事件，原 3 則，I-35 Phase 2A 收斂；前綴補 `prompt_location_fact(operator)`）與 `_load_world_event_recall`（`_WORLD_EVENT_RECALL_LIMIT = 3`、`_WORLD_EVENT_RECALL_MAX_AGE_DAYS = 3` 天內，用於接續主動訊息已消耗的新聞話題）**皆受 `character.world_awareness_enabled` 閘門控制**；關閉時兩段皆為空。
  - **此閘門現已覆蓋聊天與生活脈絡中的日曆與天氣**（I-36，查證於 2026-12-12）：`chat_service.py::_describe_calendar(today_local, *, character, operator=None)` 與 `_describe_weather(today_local, *, character, operator=None)` 均接收 `character` 並檢查 `getattr(character, "world_awareness_enabled", False)`（兩個呼叫點皆已傳入 `character`），為 `False` 時直接回傳 `""`，使奇幻／異世界或手動關閉此旗標的角色不再收到現實天氣與公眾假期。
  - **`character_life_context.py::_ambient_lines` 亦已對齊同一閘門**（I-36，查證於 2026-12-12）：`_ambient_lines` 與同檔的 `_world_event_lines` 一致，開頭先檢查 `getattr(character, "world_awareness_enabled", False)`，關閉時直接回傳 `()`；另 `_ambient_lines` 的 docstring 記錄了一條同層事實：天氣／節慶的 `operator` 解析在跨玩家 encounter 時，由發起方的 operator 決定（2026-07-26 owner 決策），而非 site-level fallback。（註：`feed_composer_service.py` 與 `proactive_dispatcher.py` 仍有各自的日曆／天氣輔助方法，不在本次 I-36 範圍內。）
  - 該欄位的建立時預設不是全域固定值：DTO 層 `world_awareness_enabled: bool | None = None` 表示「交給服務決定」，由 `domain/value_objects/world_frame.py::default_world_awareness_enabled(frame)` 依角色的 `world_frame` 決定——`modern`／`any` 預設為 `True`，`fantasy`／`school`／`custom` 及任何未識別值預設為 `False`；一旦建立時有明確值（含明確 `False`）即永遠覆蓋此預設（遷移 `alembic/versions/r9f6d3e20015_character_world_awareness.py`）。

#### `describe_calendar` 實際輸出診斷（C1，查證於 2026-12-04，由 Claude；2026-12-04 同日更正）

I-18 原始問題陳述是「角色好像不知道今天星期幾、明天是不是假期」，但完整讀過管線後，**計算邏輯本身跟原始問題陳述的假設不符**——這不是一個尚待建置的功能，而是一個已經存在、相當完整、且經查證**目前在生產環境正確啟用**的功能：

- **渲染內容遠比「星期幾」豐富**：`infrastructure/calendar/facts.py::build_calendar_facts` 產出 `CalendarFacts`，包含今日 ISO 日期＋星期標籤、是否國定假日（含假日名稱）、是否落在連續假期區間內（`_detect_run`，含「連假第 N 天／連假最後一天」framing，上限 `_MAX_RUN_LENGTH=10` 天防止資料異常）、未來 `_LOOKAHEAD_DAYS=14` 天內最近的國定假日、過去 `_LOOKBACK_DAYS=14` 天內最近的國定假日、季節標籤。`to_prompt_block()` 把這些渲染成完整中文區塊，`sections/schedule.py::_render_calendar_block` 原文整段注入 prompt，**沒有截斷**（`_calendar` 區段呼叫 `_render_calendar_block(ctx.schedule.calendar_context)`，後者只在空字串時回傳 `[]`，非空則整段帶 `.strip()` 貼入）。
- **Region 解析走每個角色自己的 operator，不是部署層固定值**：`chat_service.py::_describe_calendar` → `ScheduleService.describe_calendar` → `_calendar_context_port.describe(target, region=calendar_region_from_operator(operator))`；`calendar_region_from_operator`（`location_context.py:12`）讀 `operator.country_code`，`None` 時才落回 provider 建構時的部署預設值。驗證過 owner 自己的生產庫：兩個 operator profile 的 `country_code` 都已正確設為 `HK`，不是空值，所以不會落回部署預設。
- **開關有 admin UI，而且會熱重載——這點本次審查第一次查證時誤判，已更正**：`frontend/src/pages/admin/SiteSettingsAdminPage.vue` 有一個完整的「行事曆」區塊（i18n 鍵 `admin.siteSettings.calendar.*`），含「啟用行事曆」checkbox 與地區輸入框，透過 `PUT /api/v1/admin/app-settings/calendar` 寫入 `app_runtime_settings` 表（鍵名是 `site.calendar`，**不是**裸的 `calendar`——第一次查證用錯鍵名才誤判成「沒有覆寫列」）。容器內確實有 `bootstrap/site_settings_providers.py::ReloadableCalendarProvider`（`container.py:3707` 建構），每次讀取都跟 `SiteSettingsHolder.calendar()` 的快取快照比對，不同就重建底層 `HolidaysCalendarProvider`——跟天氣/GeoIP 走同一套熱重載機制，不需要重啟容器。
- **生產環境實際狀態（唯讀查詢重新核對，2026-12-04）**：`app_runtime_settings` 表的 `site.calendar` 鍵值為 `{"enabled":true,"region":"HK"}`（寫入時間 2026-08-09），即行事曆功能**目前已啟用，地區正確設為香港**，與兩個 operator profile 的 `country_code=HK` 一致。
- **結論**：C1 診斷完整結束——機制正確、開關存在、目前生產環境已開啟且地區正確。I-18 原始症狀（如果仍在發生）**不是**行事曆功能被關閉或配置錯誤造成的；若角色回覆仍顯得缺乏時間感，根因在別處（例如 prompt 組裝的其他環節、或症狀本身已經是舊的）。
- **與專案自己文件的矛盾（已於 I-35 Phase 1 C1 清理，2026-12-13）**：`FEATURE_MANUAL.md` 原已知限制清單第 7 條把 `I-18`（日期時間感）列為「待調查」與 §4.4 矛盾，現已移除該過時條目並重編後續編號。
  - 聊天路徑（`chat_service.py`）與主動／角色互動路徑（`character_life_context.py`）各自組裝這三類現實脈絡，沒有共用同一份快取或渲染結果。

#### 反重複管線、世界事件策展與天氣漂移實況（查證並更新於 I-35 Phase 2A＋I-42，2026-12-13）

- **三層反重複與語感破框防線（`I-42` + `E1`）**：
  - **前防（尾端文風與近期自言提醒）**：`data/prompts/chat/instructions_footer_style.txt` 與 `sections/dialogue.py::_render_recent_self_lines_block` 明確禁避機械對稱句（「不是…而是…」等）、三段工整模板、連續問句收尾與齊一字數，要求長短句交錯、錯開開場／收尾形態並納入 `E1` 非對稱主動性（小岔題／溫和異議）。
  - **中防（跨通道每 3 輪句構點名）**：`chat_service.py::_DEFAULT_SELF_REPETITION_INTERVAL` 縮短為 `3`，`_self_repetition_cache` 改以 `character_id` 鍵值快取（跨 Telegram／Web 共享），`_do_repetition_check` 優先讀取 `recent_messages_for_character` + `dedupe_mirrored_messages`；`data/prompts/self_repetition/extractor.txt` 改為針對「句型骨架、開場／收尾定型與節奏慣性」輸出第二人稱建議。
  - **後防（非攔截式節奏統計＋`novelty_gate`）**：`infrastructure/diversity/reply_evidence.py::build_reply_diversity_evidence` 除 embedding cosine 外，新增純觀測 `ReplyDiversityEvidence.cadence_evidence_lines`（連續問句收尾、相似開場形態、字數變異係數 `< 0.15`），僅作為路由風險訊號（`_reply_quality_risk_score` 權重 `0.7`）與裁判證據（`register_blocks.py`、`llm_novelty_gate.py`），並於 `data/prompts/novelty_gate/gate.txt` 將跨話題句構同構納入 `formulaic=true`（嚴守 LLM-first，不硬攔）。
- **世界事件策展與排序（`D1`）**：
  - `application/services/event_seed_dispenser.py::EventSeedDispenser` 僅負責原子領取（`claim`／`commit`／`release`）與聊天唯讀 `peek(limit=2)`，不做興趣評分。
  - 真正策展篩選在 `application/services/event_curator_service.py::EventCuratorService`（`curate()`）：先檢查 `character.world_awareness_enabled` 與 `operator_region`，再以角色＋玩家興趣向量對 `window_days=7`、`candidate_pool_size=300` 做 embedding cosine 排序（預設 `match_threshold=0.38`、`exclude_threshold=0.55`、`max_new_per_pass=8`、收件匣上限 `30`）。
- **天氣漂移矯正與節慶／天氣語氣原則（`B3`、`C2`、`D2`）**：
  - `application/services/schedule_weather_drift_service.py::ScheduleWeatherDriftService`（`vet()`）開頭已對齊 `character.world_awareness_enabled` 閘門（關閉時立即返回 `None`），針對當前與未來 2 段（4 小時 `_WINDOW_HORIZON`，排除 `OPERATOR_INVOLVEMENT_ROLES` 與 `encounter_partner`）改寫受天氣影響的行程；`data/prompts/schedule/weather_drift.txt` 要求因天氣突變移至室內或改法時於 `description` 保留簡短轉折原因。
  - `sections/schedule.py::_render_calendar_block` 與 `weather_freshness.py::render_weather_fact_lines` 維持事實層純淨，僅於提示外框補上節慶前中後語氣（`C2`）與顯著天氣原則（`D2`）。

#### 反重複、語感與採樣層實況（`I-45`／`F-34` 已實作，2026-12-19，by Antigravity）

- **`phrase_habit` 淨化與 volatile 冷卻（`Q1=A`）**：`llm_phrase_habit_extractor.py::LLMPhraseHabitExtractor`、`behavioral_pattern_service.py::_observe_phrase_habits` 與 `chat_service.py::_load_phrase_habit_lines` 以引號正規化去重並排除純稱呼與裸單字語尾助詞；`phrase_habit` 保留於快取前綴，由 `reply_evidence.py::detect_overused_phrase_habits` 於 volatile 區 `_self_repetition` 輸出高頻冷卻覆寫。
- **`retry_directive` 排序與動態尾句**：`sections/order.py::SECTION_ORDER` 已將 `retry_directive` 移至 `instructions_footer` 之後；`OutputQualityOrchestrator` 會將 `verdict` 傳入支援該參數的 `regenerate` 回呼；`sections/dialogue.py::_render_retry_directive_block` 僅於 `lacks_novelty` 命中時要求補新細節。
- **指紋摘要、去重複貼上與擴充觀測（`Q3=A`）**：`sections/dialogue.py::_render_recent_self_lines_block` 改輸出近 5 輪結構指紋；`register_blocks.py::render_diversity_evidence_block` 於已有獨立 `self_repetition` 區段時傳 `include_hint_text=False`；`reply_evidence.py::_cadence_evidence_lines` 新增連續 2 段、同場 ≥2 組 `*...*`、高頻助詞／省略號、連續稱呼起手與文字聊天 8 則 0 問句觀測；`self_repetition_store.py::read_shared_self_repetition_hint` 透過 `app_runtime_settings`（`self_rep_hint:` 前綴）跨進程共享。
- **採樣參數與去 AI 腔（`Q2`、`Q4=A`）**：`contracts/llm.py::SamplingOverrides` 經熱更新 `site.llm_sampling`（`SiteSettingsHolder.llm_sampling()`）僅套用於聊天（含 tool / stream / no-tool）與主動本文生成，重試時自動昇溫；`prose_naturalness.py::PROSE_NATURALNESS_LINES` 注入快取前綴 `core_principles` 並共用至主動訊息，同步串聯 `self_repetition/extractor.txt` 與 `novelty_gate/gate.txt`。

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

#### 同場互動未更新當前行程的觸發邊界與盲區（查證於 37909ca，2026-12-20；已由 `F-37` Phase 1 修正，by Antigravity）

- **現行行為（`F-37` Phase 1A/1B）**：
  - `is_stage`（`presence_frame.surface is ChatSurface.WEB_STAGE`）已貫穿 `_run_post_turn`、`_maybe_enqueue_post_turn`、`PostTurnEnqueuer` job payload（`"is_stage"`）、`PostTurnHandler`、`run_post_turn_for_record`（並對缺欄位的舊 payload 以 `conversation.source.endswith("_stage")` 雙重保險識別）與 `_do_post_turn`；同時每回合透過 `stage_presence_store.py::write_stage_presence` 寫入跨進程 `stage_presence:` KV（含 `web_stage` 與所有外部通道），供 `ProactiveDispatcher` 判定同場狀態。
  - 當 `boundary_crossing is None` 且 `is_stage=True` 時，`chat_service.py::_derive_stage_copresence` 以 `assistant_msg.created_at` 查詢當前活動；若未 `memorialized` 且非 `is_confirmed_shared_with_operator`，則注入 `StageCopresenceContext`，由 `llm_processor.py::_render_stage_copresence_section` 與 `_STAGE_COPRESENCE_RULE` 重用既有 `${boundary_section}`／`${boundary_rule}` 佔位提示模型對齊（涵蓋中段進入、停頓 >15 分鐘跨節與 `operator_wish`／`operator_invite_pending` 時段；同時明文提醒不可填「線上聊天」且同起點 `add` 須搭配 `modify`/`remove`）。一旦標為 `operator_confirmed_shared` 即收斂停止觸發。
  - `ongoing_interaction.py::schedule_yields_to_conversation` 現改用 `domain/entities/schedule.py::is_confirmed_shared_with_operator`（`sections/schedule.py::_is_confirmed_shared_with_operator` 亦委派至此），使 `operator_wish` 與 `operator_invite_pending` 不再阻斷 Case 2 讓路與 `BoundaryCrossing`。
- **同起點重疊規則（不變）**：`schedule_service.py::_resolve_overlaps` 仍以 `start_at` 穩定排序，若 `post_turn` 新增同起點活動卻未同步輸出 `modify` 或 `remove`，原活動仍會吞掉新段。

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

## 回合失敗時發生什麼（查證於 b6324db，2026-11-30）

`messaging_dispatcher.py::handle_inbound` 只把兩種例外交還給傳輸層重送：
`ConversationBusyError` 與 `ServerDrainingError`。兩者都成立於回合**尚未寫入任何
狀態**之前，且先 `_rollback_delivery` 釋放去重標記，讓 Telegram 重投遞。

其餘任何例外（供應商 5xx、回應解析失敗、post-turn 例外）走同一條路：
`_send_generation_failure_notice` 送一則固定的 `channel.reply_generation_failed`
文案（deterministic，不再呼叫 LLM），receipt 記為 `generation_failed` /
`chat_service_error`，然後**直接 return**。訊息不會重送——回合可能已寫入部分狀態
並計費，重跑不安全——玩家必須自己再開口一次。

供應商端的暫時性錯誤沒有重試。`openai_compatible.py::_generate_primary` 內的
`post_completion` 只對「錯誤內容明示要改 payload」的情形重試
（`_MAX_PRESCRIBED_RETRIES`：改模型名、`max_tokens` 改名、system 併入 user、
丟未知參數），5xx 直接 `_raise_with_body` 拋出。**一次 502 就越過整個回合。**
也沒有跨供應商自動切換；換供應商只能由管理端改設定。

查「聊天到底打去哪個供應商」時，`active_llm_provider.py` 的解析順序是：
角色 `feature_models` → 全域 `feature_models`（聊天看 `feature_models.chat`）
→ 全域 `active_model` → container 預設。**`active_model` 不一定是聊天用的那個**；
管理端改了主模型挑選器，聊天仍可能走 `feature_models.chat` 指定的 provider。

## 串流路徑的差異

`_start_message_stream` (2783) 重複前置與步驟 1–24，然後：

- `_describe_tools` (2982) + `asyncio.create_task(_generate_reply_with_tools(...))` (3003)
- 額外跑 `_load_prompt_template_overrides` (3127)、`_overlay_emotion_on_state` (3144)、
  `_fetch_address_preference` (3148)、`_resolve_experiment_overlay` (3152)、
  `_resolve_addresses` (3157)、`_load_address_change_lines` (3161)
- 品質閘門：`_reply_quality_gate_required` (3277) → `_review_chat_draft` (3290)
- 持久化與 post-turn 交給回傳的 `StreamFinalizer`

### SSE 心跳與 `TurnStreamRelay` detach 機制（查證於 b097484，2026-12-06，已部署）

- 網頁聊天（含同場 `web_stage`）在未啟用 durable chat 前端時，由 `POST /api/v1/chat/messages/stream`（`api/routes/chat.py`）驅動；`TurnStreamRelay`（`chat_stream_relay.py`）將回合的 token drain 與 `finalizer.finish` 放到獨立 task，使客戶端斷線時不直接中止生成。
- 路由的 `event_generator()` 以迴圈呼叫 `TurnStreamRelay.next_frame(timeout=_CHAT_SSE_HEARTBEAT_SECONDS)`（`15.0s`），逾時送出 `: heartbeat\n\n` 後繼續，收到 `None` 才結束。`next_frame` 直接對 `asyncio.Queue.get()` 做 `wait_for`，取消 waiter 不會破壞佇列或提早觸發 `relay.detach()`（取代先前對 `anext(relay.frames())` 做 `wait_for` 而在 15s 誤殺 async generator 的缺陷 PF-21）。
- `DETACHED_TURN_TIMEOUT_SECONDS`（`300.0s`，對齊 LLM 單次 HTTP read timeout）與 `chat_turn_lease.py::DEFAULT_TURN_LEASE_TTL_SECONDS`（`180s`）已脫鉤：後者只限制**進程崩潰**後的對話鎖殘留時間（存活中的回合每 `ttl/3 = 60s` 續約，最長 `900s`），前者限制**客戶端真的斷線後仍存活**的回合最多佔用對話多久，使含生圖的斷線回合有 300s 窗口完成。

## 跨通道訊息讀取與通訊帳號限制（查證於 3e8ac31，2026-12-12）

- **網頁聊天讀取預設只取 `source="web"`，可選 `unified=true` 跨通道檢視（I-39，2026-12-12）**：`GET /api/v1/chat/characters/{character_id}/conversations/latest`（`api/routes/chat.py`）呼叫 `ChatService.get_latest_conversation`；預設（`unified=false`）仍走 `SAConversationRepository.latest_for_character` / `latest_page_for_character`（預設 `source="web"`），供舊前端與斷線復原使用。網頁聊天面板現改傳 `unified=true`（及 `(created_at, id)` keyset 游標 `before_cursor`）呼叫 `SAConversationRepository.unified_page_for_character`，跨來源合併訊息並以 `dedupe_unified_display_messages` 對 10 分鐘內扇出鏡像做偏好 `web` 的展示去重，同時維持回傳的 `id` 鎖定 `web` 對話（無網頁對話時為 `null`）。
- **通訊平台帳號支援同平台雙模式（`messaging` 與 `stage`，I-40，實作於 2026-12-13）**：`MessagingAccountRow`（`infrastructure/persistence/models.py`、遷移 `c4p0s7ag10065`）改為 `uq_messaging_accounts_platform_character_mode(platform, character_id, interaction_mode)`，允許每個角色於同一平台各綁定最多一組 `messaging`（一般手機傳訊）與一組 `stage`（同場互動）帳號；WhatsApp `stage` 自動使用 `character-<sanitized>-stage` session ID，全平台 bot token／session 全域唯一性與 `TelegramPollingService` 每帳號獨立搶鎖維持不變。
- **同場外部通道入站／出站與雙向原生斜體（I-40，實作於 2026-12-13）**：`MessagingDispatcher.handle_inbound` 依 `account.is_stage` 分流——`stage` 帳號建立 `PresenceFrame.external_stage(platform=...)`（`ChatSurface.WEB_STAGE`、`PLAYER_DECLARED`），使 `_presence_frame_uses_texting_style` 回傳 `False`（完整同場 `*動作*` 語境並於 `chat_service.py` 略過 `busy-defer`），並建立 `Conversation(source=f"{account.platform.value}_stage")` 納入 `I-39` 統一時間軸。入站前先由 `telegram/parser.py::_apply_italic_entities`（以 UTF-16 code-unit offset 換算）或 `outbound_message_segments.py::normalize_whatsapp_stage_italics` 將平台原生斜體轉回正規 `*action*`；資料庫回覆維持 `*action*`；出站由 `prepare_stage_outbound_messages` 取代 `segment_outbound_message`，不呼叫 `strip_action_narration()` 也不按空行拆段（僅在超過平台上限如 Telegram 4,096 字元時依段落切塊），轉為 Telegram `parse_mode="HTML"`（獨立整行動作採原生 `<blockquote><i>action</i></blockquote>`、同行行內動作採 `<i>（action）</i>`，並於 `TelegramAdapter` 遇 400 解析失敗自動去標籤純文字重試，且 `outbound_deliveries.py` 支援 `parse_mode` 序列化重試）或 WhatsApp `_action_`；另 `TelegramAdapter.get_updates` 設 `max(30s, timeout_seconds + 15s)` timeout 並配合 `TelegramPollingService` 連續第 2 次傳輸失敗才寫入 `polling_last_error`。一般 `messaging` 帳號維持 `segment_outbound_message` 剝離與多氣泡拆段不變。
- **同場帳號主動訊息隔離**：`proactive_delivery/eligible_binding.py::list_eligible_proactive_bindings` 略過 `account.is_stage` 帳號，防止同場通道劫持手機語氣的主動推播或排程約定提醒。
- **撤回單一對話限制與跨通道扇出鏡像去重（查證於 c23c8a7，2026-12-12）**：`TurnUndoService.undo_last_turn(conversation_id)` 只會讀取並回滾該單一 `conversation_id` 的最新一筆 journal，不感知其他通道上更新的回合；另 `mirrored_message_dedup.py::dedupe_mirrored_messages` 會在 10 分鐘（`DEFAULT_MIRROR_WINDOW`）內合併相同 `(role, kind, normalized_text, attachment_urls)` 的跨通道扇出鏡像，且固定保留**最早**那一筆以確保 checkpoint 游標一致。
- **`TurnUndoService` 20 步回滾範圍與已知缺口（查證於 3191f7d，2026-12-27）**：`registry.py::UNDO_STEPS` 依序執行 20 步 fail-soft 回滾——首步 `TombstoneStep` 立墓碑阻斷 in-flight `post_turn`，整份還原 `goals`／當日 `prev_daily_schedule`（`ScheduleRestoreStep`）／`CharacterState`／active arc，並依 anchor（`turn_record_id`）優先＋時間窗清除 `scheduled_promise`／`pending_follow_ups`、`memory_items`、`open_loops`、`character_encounter_intents` 與 `material_digest_cache`；但**不會**回滾明天以後的跨日 `DailySchedule` 行程格（快照僅含當日，而 `reconcile_commitment_adjustments` 可跨日異動）、`deferred_intents`，以及外部副作用（已寫入 `uploads/` 的圖片檔、已發送至第三方通道的訊息、與刻意保留的 `turn_records`／計費紀錄）。

## 開放話題追蹤（Open-Loop Persistence，I-35 Phase 2B / A2）（查證於 2026-12-13）

- **資料表與容量上限**：`ConversationOpenLoopRow`（`infrastructure/persistence/models.py`、`alembic/versions/a2o9p3n10064_conversation_open_loops.py`）儲存每組 `(character_id, operator_id)` 尚未結案的玩家近況／待辦（status 為 `open`／`asked`／`resolved`／`expired`／`dismissed`）。`OpenLoopService`（`application/services/open_loop_service.py`）強制進行中上限 **5** 筆、正規化主題去重、預設追蹤時間 `+18h`、過期 `+7d`（上限 `+14d`），且 `asked` 後 **48h** 未回覆於下次讀取時惰性標記 `expired`。`content_mode == "nsfw"` 時跳過新建。
- **聊天與主動投放**：`ChatService._load_due_open_loops` 每次讀取前先清理過期，再取最多 2 筆到期項目填入 `DialogueContext.due_open_loops`，由 `sections/order.py` volatile 區的 `"open_loops"`（`render_open_loops_lines`）渲染，空時回 `[]` 不動到 `stable_prefix`。`ProactiveDispatcher` 透過 `get_due_for_proactive` 取最多 1 筆放進 `ProactiveContext.due_open_loops` 並由 `LLMProactiveDecider` 渲染柔和提示，且僅於 `ProactiveOutcome.SENT` 送出後呼 `mark_proactive_asked(surface="proactive")`。
- **Post-turn 與撤回**：`ChatService._do_post_turn` 先讀取當下 active open loops，傳入 `PostTurnProcessorPort.process(..., active_open_loops=...)`（以 `_accepts_keyword` 保護相容 stub），於同一次 LLM 呼叫同時產出 `new_open_loops`（最多 2 筆）與 `open_loop_updates`（依 shown 集合交集與 `OPEN_LOOP_SHORT_ID_CHARS=8` 驗證），並於 `UndoneTurnGate` 檢查後寫回。`TurnUndoService` 的 `OpenLoopDeleteStep` 會依 `turn_started_at` 刪除該輪新建的 open loop。

## 上下文連貫性結構查證（查證於 7f4a64f，2026-12-19，by Antigravity）

- **共同活動證據盲區（`PF-22`，Phase 1 已修於 2026-12-19，by Antigravity）**：`shared_activity_evidence.py::derive_shared_activity_evidence` 原僅以單一 `CharacterState.last_active_at` 判定 `[activity.start_at, activity.end_at)`，導致過夜睡眠與事後發訊（`ONLY_AFTER`）必判 `UNVERIFIED`。現已擴充 `has_user_message_in_window`（`ScheduleMemorializer` 與 `feed_candidates.py::FeedCandidateCollector._collect_schedule` 查詢跨通道 `messages` 區間證據）與 `assume_confirmed_shared_occurred=True`（`operator_confirmed_shared` 無反證即判 `VERIFIED`，配合 `llm_aftermath.py` 一致文案；`pending`/`expired`/`wish` 維持 `SOLO_ONLY`）。`operator_invite_expired` 在 `_SOLO_ONLY_ROLES` 中仍不核對實際對話。
- **`idle_drift` 與跨日排程（`PF-23`，Phase 2 已修於 2026-12-19；`F-38` 強化於 2026-12-21，by Antigravity）**：`chat_service.py::_maybe_apply_idle_drift` 現透過 `_adjust_idle_minutes_for_schedule`／`_effective_idle_minutes_excluding_sleep_and_shared` 扣除覆蓋的睡眠／休息與 `operator_confirmed_shared` 區間（超過 48h 的長離線維持原值）；`schedule_service.py::_build_overnight_carryover_note` 與 `schedule/llm_planner.py::_build_prompt` 承接前一晚 `>= 21:00` 或跨日的共同活動／睡眠地點與深夜 `stage` 同場紀錄。原 `_coerce_operator_involvement` 會洗掉 `operator_confirmed_shared` 的隔日過夜承接缺口已由 `F-38` 補齊：
  - **隔日過夜承接（Part 1）**：`schedule_service.py::_detect_overnight_shared_carryover` 偵測前一晚真實確認之實體過夜段（跨午夜、`23:30–23:59` 結束，或 `21:00+` 睡眠／留宿且排除 `is_online_only_activity`），透過 `OvernightSharedCarryover` 傳入 `LLMSchedulePlanner.plan_day`；`_coerce_operator_involvement` 仍嚴禁一般時段自產 `operator_confirmed_shared`，僅由 `_apply_overnight_carryover_involvement` 針對 `00:00` 起的連續晨間前綴（`start_local.hour < 12`：睡眠段＋緊鄰且具共處描述的起床／早餐段）補標 `operator_confirmed_shared`，且 `_drop_unconfirmed_future_operator_events` 放行已確認共同段；若明日行程已預先生成（`is_planned=True`、`not manually_adjusted`），`_sync_next_day_overnight_carryover` 會同步補標其未記憶化的 `00:00` 睡眠與緊鄰晨間段。
  - **同日連續共處區間覆蓋（Part 2）**：`data/prompts/post_turn/processor.txt` 加入連續共處／留宿區間指引並將 `_MAX_ADJUSTMENTS` 調升至 `6`；`_apply_adjustments_for_date`（`not manual`）另於 `_resolve_overlaps` 後執行 `_bridge_continuous_shared_stay`，當相鄰兩筆實體 `operator_confirmed_shared` 活動間隔 `<= 4h` 且符合同地點或晚間 `17:00+` 延伸至過夜／`23:00+` 時（排除 `is_online_only_activity` 端點與中段通勤／上班／上課／開會，不阻擋寵物 `companion_names`），自動將中段未記憶化區塊升級為 `operator_confirmed_shared`（完整納入 `TurnUndoService` 還原）。
  - **手動 UI 切換（Part 3）**：`POST`/`PATCH /api/v1/characters/{character_id}/schedule/activities` 支援 `shared_with_operator`（`ScheduleAdjustment.clear_operator_involvement` 顯式清除 operator ref 並保留其他角色／NPC 參與者），玩家側邊欄 `PlayerScheduleCard.vue` 與後台 `SchedulePanel.vue` 新增／編輯表單皆提供「和我一起」勾選框（`manual=True`，不觸發自動橋接／跨日同步且維持 `memorialized` 保護）。
- **`prompt_material_digest` 時區與未來節拍（`PF-24`，Phase 1 已修於 2026-12-19，by Antigravity）**：`chat_service.py::_digest_emotion_lines` 與 `_digest_feed_lines` 現已依 `_operator_timezone(operator)` 轉為本地時區後再 `.isoformat(timespec="minutes")`；`_digest_story_arc_lines` 已移除未來 `upcoming_arc_beats`，僅保留 `arc.title` 與 `arc.premise`。
- **`self_repetition` 審稿員重構、TTL／次數衰減與主動訊息解耦（`I-45` Phase F 已實作，2026-12-20，by Antigravity）**：針對 `1e5690a` 查證之單側視野與無衰減問題，現已改為 `chat_service.py::_do_repetition_check` 傳入成對 `recent_messages` 與角色 `speaking_style` 給 `LLMSelfRepetitionExtractor.extract`；`data/prompts/self_repetition/extractor.txt` 已移除寵物／話題限制並明禁字數上限與強制單句；`self_repetition_store.py` 改存 JSON（`45 分鐘 TTL` ＋ `remaining_uses=2`，舊版純文字自動忽略）；聊天側 `_render_self_repetition_hint_block` 標示「回應本輪訊息／圖片／打趣永遠優先」；**即時聊天維持不抽卡**。主動訊息側已完全解耦聊天室 `self_rep_hint`（見 `proactive-message.md`）。
- **聊天反鏡像／反鸚鵡學舌（`I-45` Phase H，選項 A，2026-12-27，by Antigravity）**：為防止角色照抄玩家開場笑聲／語助詞、換主詞複讀對稱句構與複製同款 emoji（同時避免過度約束造成「不做不錯」縮短回覆），採三層正向優先＋保守門檻：(1) `character_identity.py::render_character_voice_anchor_lines(..., include_anti_mirroring=True)` 僅於聊天路徑（`sections/dialogue.py::_render_character_voice_anchor_block`）追加尾端提醒，主動訊息維持 `False`；`chat/instructions_footer_style.txt` 與 `prose_naturalness.py::PROSE_NATURALNESS_LINES` 第 5 條同步擴充且明寫「維持原本篇幅與熱度」（不動創作層）；(2) `reply_evidence.py::_user_mirroring_evidence_lines` 掃描近 4 組相鄰 `(USER, ASSISTANT)` 對話對（跳過 `<= 6` 字極短句，去 `*動作*` 前綴），僅於 `>= 2` 組命中開場／換主詞句構重疊或同款 emoji 時輸出中性提醒；(3) `data/prompts/self_repetition/extractor.txt` 新增第 4 類鏡像覆誦檢查，保留既有反縮句護欄。
- **互動熱度表截斷與里程碑迴圈（`PF-25`，Phase 1 已修於 2026-12-19，by Antigravity）**：`interaction_strength_calculator.py::InteractionStrengthCalculator` 現已改查 `MessageRow`（join `ConversationRow`，`role='user'`），不再受 `sa_turn_journal_repository.py::SaTurnJournalRepository.prune_for_conversation(keep=5)` 截斷影響；`relationship_milestone_service.py::RelationshipMilestoneService._latest_band` 現掃描最近 50 筆 `RELATIONSHIP_MILESTONE` 直到找到最新含 `band:` tag 之列。
- **視角規則、品質守門與記憶排序（`PF-27`，Phase 3 已修於 2026-12-19，by Antigravity）**：`dialogue.py::_render_response_format_instruction` stage 分支已明確要求 `*...*` 動作／感官描寫使用第一人稱「我」（`messaging` 分支不變）；`novelty_gate/gate.txt` 已加入直接問句與親密情感延續豁免，且 `chat_service.py::_reply_quality_risk_score` 將非衝突語域下的 `emotional_intensity` 權重調為 `0.70`；`infrastructure/memory/ranker.py::rank_hybrid` 支援 `reserved_recent_slots=2`（24h、`salience >= 0.70`），配合 `_MEMORY_PROMPT_TOP_K=10` 保留原 8 格語意贏家＋2 格近 24h 高顯著度保底。
- **人設錨點、狀態語氣、`phrase_habit` 過濾與 `operator_persona` 渲染期剝離（`I-45` Phase G 已實作，2026-12-20，by Antigravity）**：`sections/order.py::SECTION_ORDER` 於 `latest_user_message` 與 `instructions_footer` 之間新增 volatile 區塊 `character_voice_anchor`（`dialogue.py::_character_voice_anchor` 委派共用 `character_identity.py::render_character_voice_anchor_lines`，僅讀 `personality` 與 `speaking_style`，不觸及 `CharacterDisposition` 且不動 stable prefix）；`state_tone.py::affection_tone(>=80)` 與 `energy_tone(>=70)` 已去模板化改回角色中立描述；`llm_phrase_habit_extractor.py::is_filtered_phrase_habit` 已擴充為 5 類防自我污染過濾並收斂 `_build_prompt`（寧缺勿濫、移除動作小癖好），且 `chat_service.py::_load_phrase_habit_lines` 預讀上限調為 `25`；`PROSE_NATURALNESS_LINES` 新增第 5 條（僅聊天／主動，含文青「卻像／彷彿」反差比喻與「感嘆＋比喻＋你會不會…」三段式約束，不動創作層）；`OperatorPersonaService` 透過 `_clean_persona_value_for_prompt` 於渲染期剝離尾端免責附註（不改寫資料庫、空值回退原值），同步收斂 `persona/extractor.txt`、`consolidator.txt` 與 `schedule/planner.txt` rule 10。

### 自動記憶整併移轉至 `worker` 排程與 `pgvector` HNSW 增量聚類（PF-28 已修，2026-12-20，by Antigravity）

- **歷史根因**：`ChatService._maybe_auto_consolidate` 原於回合結束後以 fire-and-forget `create_task` 直接在 `connector`／`app` 主事件迴圈觸發 `AutoConsolidationTrigger.maybe_trigger`，一次拉取全部記憶與 `tags_embedding` 並同步跑純 Python O(N²) `cluster_by_similarity`，於 2026-12-19（Jc 7,184 筆、`memory_items` ~226 MB）凍結 `connector` 13 分 12 秒（`15:38:19–15:51:31 UTC`）。
- **現行架構**：
  - `ChatService._maybe_auto_consolidate` 現為 no-op；自動整併改由 `contracts/due_jobs.py::MEMORY_CONSOLIDATION_KIND`（`priority=5`、`capability=JobCapability.LLM`、`base_interval_seconds=21_600.0`、`knob_gate=KnobGate.BACKGROUND`）在 `worker` 執行（單程序 self-host 由 `ProactiveScheduler` 透過同一 `CharacterTickExecutor.step_memory_consolidation` 執行）。
  - `MemoryConsolidationService.consolidate` Stage 1 改呼叫 `list_decay_candidates`（零向量欄位）；Stage 2 在 PostgreSQL 改走 `SAMemoryRepository.find_similar_pairs_for_candidates`（bound-parameter HNSW probe＋`SET LOCAL hnsw.iterative_scan = relaxed_order` inside savepoint，避免 correlated `CROSS JOIN LATERAL` 退化 `Seq Scan`），Python 端僅對稀疏 `(id_a, id_b)` 邊做 Union-Find、跨類型 round-robin＋大群組優先排序，並透過 `get_by_ids(include_tags_embedding=False)` 只載入被選中群組成員。非 PG 後端（SQLite／InMemory）保留 `cluster_by_similarity` 並包進 `asyncio.to_thread`。
  - **同輪連續消化（Burst Continuation）**：當單批（`max_candidates=100`／`max_clusters=20`）仍有剩餘工作且有進度時，`CharacterKindHandler` 透過 `explicit_next_due = now + 30s` 排入下一批（`idempotency_key` 附 `:cont:<n>`、`payload` 攜帶 `continuation_batch` 與 `cursor_created_at`），續跑批次使用 `15s` 單飛鎖冷卻；熔斷上限 `MEMORY_CONSOLIDATION_MAX_CONTINUATION_BATCHES=10`（單次爆發最多 200 群／1,000 筆候選記憶），否則回歸 6 小時週期。

## 身分／說話者歸屬與人稱視角結構查證（查證於 f631bba，2026-12-20，by Antigravity）

- **`emotion_events` 缺說話者欄位且 `material_digest` 缺主客體脈絡**：`domain/entities/emotion_event.py::EmotionEvent.evidence_quote` 與 `data/prompts/post_turn/processor.txt` 的 `emotion_events` 規則僅要求摘錄對話原句（≤80 字），不區分亦不記錄該句出自使用者或角色。`chat_service.py::_digest_emotion_lines`（以及未啟用摘要時的 `sections/state.py::_render_emotion_events_block`）直接輸出裸引句；`contracts/prompt_material_digest.py::PromptMaterialDigestContext` 僅含 `character_id`／`operator_id`（不含角色名與玩家名），`data/prompts/prompt/material_digest.txt` 亦未提醒 `evidence_quote` 可能為使用者發言，且輸入將其與角色第一人稱的 `self_reflections`、`story_events`、`recent_feed_posts` 並列。摘要模型因此會把無主語或第一人稱的使用者引句改寫為「角色本人說／做」，寫入 `prompt_material_digests` 並於下一輪透過 `近期素材事實摘要` 注入主 prompt。此外，`_load_recent_emotion_events`／`_digest_emotion_lines` 未過濾 `proactive:gate_blocked` 類內部事件，會佔用 `events[:8]` 名額並滲入摘要。
- **Prompt 尾端近因區與前綴區存在多套未標註視角轉換的人稱座標**：主 prompt 系統指令採「你＝角色、對方／使用者＝玩家」、記憶採「我＝角色」、簡介／同伴清單／對話檢查點摘要採第三人稱「他／她」；但 `player_persona_note_lines.py::render_player_persona_note_lines` 原文輸出玩家第一人稱自述（`我＝玩家、你＝角色`），而 `initial_relationship.py::render_relationship_context_lines` 在 `SECTION_ORDER` 尾端緊鄰 `latest_user_message` 處原文輸出玩家設定的 `known_context` 與 `user_profile_notes`，未附帶人稱視角提示——若玩家以乙女遊戲第二人稱（「你＝玩家、他＝角色」）撰寫起始背景或補充，緊接 `最新使用者訊息` 之前即出現與系統指令完全相反的「你／他」映射。
- **同場（`stage`）玩家第二人稱旁白缺乏解讀指引**：`sections/dialogue.py::_render_response_format_instruction` 與 `_STAGE_PRESENCE_GUIDANCE` 僅規範角色回覆中的 `*...*` 動作須用第一人稱「我」，對玩家在同一則訊息內混用第二人稱旁白（`*你...他*`，以「你」指玩家自己、「他」指角色）與第一人稱台詞（`「我...你」`）的寫法，主聊天、`post_turn`、`register/profiler` 與 `dialogue_checkpoint` 均無相應解讀說明。
- **對話歷史扁平化與泛稱標籤**：`infrastructure/llm/openai_compatible.py::_build_payload` 將整份動態 prompt（含 `recent_dialogue` 與 `latest_user_message`）置於單一 `role="user"` 訊息中，逐字稿行首由 `sections/dialogue.py::_ROLE_LABELS` 標示為泛稱 `使用者`／`角色`（非具體雙方稱呼），未提供 API 層 `user`/`assistant` 角色邊界。
- **已落地修復（`F-36` / `SPEAKER_ATTRIBUTION_AND_PERSPECTIVE_FIX_REFERENCE.md`，2026-12-20，zero migration，by Antigravity）**：
  - `contracts/post_turn.py::EmotionEventCandidate` 新增選填 `speaker`，`post_turn/processor.txt` 與 `llm_processor.py::_parse_emotion_events` 解析說話者；`chat_service.py::_format_attributed_evidence_quote` 以明確 `speaker` 或唯一子字串 fallback 冪等加上「`<玩家>說：「…」`／`<角色>說：「…」`」前綴；`_record_emotion_event_from_state_suggestion` 自動加上角色名前綴。
  - `domain/entities/emotion_event.py::is_prompt_visible_emotion_event` 在 `_digest_emotion_lines`（切片前）與 `sections/state.py::_render_emotion_events_block` 過濾 `proactive:*` 內部遙測事件（保留 DB 寫入供可觀測性使用）；`PromptMaterialDigestContext` 與 `prompt/material_digest.txt` 傳入雙方實名並明訂防反轉紀律。
  - `initial_relationship.py`（`known_context`、`user_profile_notes`）與 `player_persona_note_lines.py` 補上視角提醒；`dialogue.py::_STAGE_PRESENCE_GUIDANCE`（index 4，不影響 `I-21` index 2 跳過邏輯）、`post_turn/processor.txt`、`register/profiler.txt`、`dialogue/checkpoint_merge.txt` 補上玩家 `*你...他*` 同場旁白與台詞人稱區分規則。
  - `dialogue.py::_resolve_dialogue_speaker_labels` 在雙方皆有實名時將 `近期對話` 行首改為 `<玩家>：`／`<角色>（你）：`，並在 `LATEST_USER_MESSAGE_MARKER`（維持不變以相容 `FakeChatModel`）上方加上實名提示行。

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
