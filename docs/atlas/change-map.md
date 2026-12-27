---
doc: change-map
tier: atlas
verified_at_commit: 3fc5836
verified_at: 2026-11-21
sources:
  - src/kokoro_link/application/services/feature_keys.py
  - src/kokoro_link/application/services/active_llm_provider.py
  - src/kokoro_link/application/services/active_image_provider.py
  - src/kokoro_link/application/services/chat_service.py
  - src/kokoro_link/infrastructure/prompt
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py
  - src/kokoro_link/infrastructure/persistence/models.py
  - src/kokoro_link/bootstrap/container.py
  - src/kokoro_link/application/services/pending_follow_up_dispatcher.py
  - src/kokoro_link/application/services/pending_follow_up_release.py
  - src/kokoro_link/application/services/proactive_dispatcher.py
  - src/kokoro_link/data/prompts/busy/scheduled_promise_composer.txt
  - src/kokoro_link/application/services/ongoing_interaction.py
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py
  - src/kokoro_link/infrastructure/llm/openai_compatible.py
  - src/kokoro_link/infrastructure/llm/anthropic.py
  - src/kokoro_link/infrastructure/llm/cloud_gateway_model.py
  - src/kokoro_link/infrastructure/prompt/open_loops.py
  - src/kokoro_link/application/services/open_loop_service.py
  - src/kokoro_link/application/services/feed_candidates.py
  - src/kokoro_link/application/services/feed_composer_service.py
  - src/kokoro_link/infrastructure/image/openai_provider.py
  - src/kokoro_link/application/services/character_service.py
  - src/kokoro_link/api/routes/initial_relationship.py
  - src/kokoro_link/application/services/relationship_names_service.py
  - src/kokoro_link/application/services/persona_dream_service.py
  - src/kokoro_link/application/services/relationship_coherence_service.py
  - src/kokoro_link/infrastructure/prompt/initial_relationship.py
  - src/kokoro_link/application/services/relationship_evolution_service.py
  - src/kokoro_link/api/routes/relationship_state.py
  - src/kokoro_link/infrastructure/memory/deduplicator.py
  - src/kokoro_link/data/prompts/post_turn/processor.txt
  - src/kokoro_link/application/services/fusion_character_brief.py
  - src/kokoro_link/application/services/fusion_story_service.py
  - src/kokoro_link/application/services/fusion_story_writer.py
  - src/kokoro_link/application/services/fusion_story_critic.py
  - src/kokoro_link/application/services/fusion_story_polisher.py
  - src/kokoro_link/application/services/branching_drama_service.py
  - src/kokoro_link/application/services/branching_drama_director.py
  - src/kokoro_link/application/services/branching_drama_critic.py
  - src/kokoro_link/application/services/branching_drama_polisher.py
  - src/kokoro_link/infrastructure/prompt/prose_naturalness.py
  - src/kokoro_link/infrastructure/diversity/fiction_evidence.py
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py
  - src/kokoro_link/application/services/studio_writing_style_store.py
  - src/kokoro_link/infrastructure/prompt/studio_sampling.py
  - src/kokoro_link/infrastructure/app_runtime_settings/schemas.py
  - src/kokoro_link/application/services/studio_execution_lease.py
  - src/kokoro_link/application/services/studio_nsfw_store.py
  - src/kokoro_link/infrastructure/memory/lexical_ranker.py
  - src/kokoro_link/infrastructure/memory/ranker.py
  - src/kokoro_link/application/services/pinned_memory_store.py
  - src/kokoro_link/application/services/character_reply_style_store.py
  - src/kokoro_link/infrastructure/prompt/character_reply_style.py
  - src/kokoro_link/api/routes/character_reply_style.py
  - src/kokoro_link/api/routes/pinned_excerpts.py
  - src/kokoro_link/application/services/failover_policy_store.py
  - src/kokoro_link/infrastructure/llm/circuit_breaker.py
  - src/kokoro_link/infrastructure/llm/failover_model.py
  - src/kokoro_link/infrastructure/image/failover_provider.py
  - src/kokoro_link/api/routes/failover_policy.py
  - src/kokoro_link/application/services/feed_netizen_store.py
  - src/kokoro_link/application/services/feed_netizen_service.py
  - src/kokoro_link/application/services/community_note_store.py
  - src/kokoro_link/application/services/community_note_service.py
  - src/kokoro_link/application/services/paintbox_store.py
  - src/kokoro_link/application/services/paintbox_service.py
  - src/kokoro_link/api/routes/paintbox.py
  - src/kokoro_link/application/services/preference_validator.py
symbols:
  - src/kokoro_link/application/services/feature_keys.py::FEATURE_GROUP_MEMBERS
  - src/kokoro_link/application/services/active_llm_provider.py::PreferenceBackedActiveLLMProvider
  - src/kokoro_link/application/services/active_llm_provider.py::_read_nsfw_target
  - src/kokoro_link/application/services/chat_service.py::ChatService
  - src/kokoro_link/infrastructure/prompt/sections/order.py::SECTION_ORDER
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::LLMPostTurnProcessor
  - src/kokoro_link/application/services/pending_follow_up_dispatcher.py::PendingFollowUpDispatcher
  - src/kokoro_link/application/services/pending_follow_up_release.py::PendingFollowUpReleaseReconciler
  - src/kokoro_link/application/services/proactive_dispatcher.py::ProactiveDispatcher
  - src/kokoro_link/application/services/schedule_service.py::ScheduleService
  - src/kokoro_link/application/services/ongoing_interaction.py::minutes_since_active_conversation
  - src/kokoro_link/application/services/pending_follow_up_dispatcher.py::promise_intent_has_media_obligation
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_render_open_promise_section
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_parse_promise_updates
  - src/kokoro_link/infrastructure/prompt/sections/schedule.py::_render_due_promises_block
  - src/kokoro_link/application/services/chat_service.py::_rescheduled_promise
  - src/kokoro_link/infrastructure/llm/openai_compatible.py::OpenAICompatibleChatModel
  - src/kokoro_link/infrastructure/llm/anthropic.py::AnthropicChatModel
  - src/kokoro_link/infrastructure/llm/cloud_gateway_model.py::CloudGatewayChatModel
  - src/kokoro_link/infrastructure/prompt/sections/state.py::_render_emotional_overload_block
  - src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_response_format_instruction
  - src/kokoro_link/infrastructure/prompt/open_loops.py::render_open_loops_lines
  - src/kokoro_link/application/services/open_loop_service.py::OpenLoopService
  - src/kokoro_link/application/services/feed_candidates.py::FeedCandidateCollector
  - src/kokoro_link/application/services/feed_composer_service.py::FeedComposerService
  - src/kokoro_link/infrastructure/image/openai_provider.py::OpenAIImageProvider
  - src/kokoro_link/application/services/character_service.py::_save_initial_relationship_seed
  - src/kokoro_link/api/routes/initial_relationship.py::update_initial_relationship
  - src/kokoro_link/application/services/relationship_names_service.py::RelationshipNamesService
  - src/kokoro_link/application/services/persona_dream_service.py::_run_consolidation_inner
  - src/kokoro_link/application/services/relationship_coherence_service.py::RelationshipCoherenceService
  - src/kokoro_link/infrastructure/prompt/initial_relationship.py::render_initial_relationship_seed_lines
  - src/kokoro_link/infrastructure/prompt/initial_relationship.py::render_relationship_context_lines
  - src/kokoro_link/application/services/relationship_evolution_service.py::RelationshipEvolutionService
  - src/kokoro_link/infrastructure/persistence/models.py::CharacterOperatorRelationshipStateRow
  - src/kokoro_link/api/routes/relationship_state.py::get_relationship_state
  - src/kokoro_link/infrastructure/memory/deduplicator.py::deduplicate
  - src/kokoro_link/application/services/fusion_character_brief.py::CharacterBrief
  - src/kokoro_link/application/services/fusion_character_brief.py::FusionCharacterBriefBuilder
  - src/kokoro_link/application/services/fusion_story_service.py::FusionStoryService
  - src/kokoro_link/application/services/fusion_story_writer.py::FusionStoryWriter
  - src/kokoro_link/application/services/fusion_story_critic.py::FusionStoryCritic
  - src/kokoro_link/application/services/fusion_story_polisher.py::FusionStoryPolisher
  - src/kokoro_link/application/services/branching_drama_service.py::BranchingDramaService
  - src/kokoro_link/application/services/branching_drama_director.py::_build_narrate_prompt
  - src/kokoro_link/application/services/branching_drama_director.py::_build_scene_response_prompt
  - src/kokoro_link/application/services/branching_drama_critic.py::BranchingDramaCritic
  - src/kokoro_link/application/services/branching_drama_polisher.py::BranchingDramaPolisher
  - src/kokoro_link/infrastructure/prompt/prose_naturalness.py::FICTION_PROSE_LINES
  - src/kokoro_link/infrastructure/diversity/fiction_evidence.py::build_fiction_cadence_evidence
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py::StudioWritingStyle
  - src/kokoro_link/application/services/studio_writing_style_store.py::read_default_studio_writing_style
  - src/kokoro_link/infrastructure/prompt/studio_sampling.py::generate_with_studio_sampling
  - src/kokoro_link/infrastructure/prompt/studio_sampling.py::generate_with_studio_model
  - src/kokoro_link/infrastructure/app_runtime_settings/schemas.py::StudioSamplingRuntimeConfig
  - src/kokoro_link/bootstrap/container.py::_build_scene_image_port
  - src/kokoro_link/application/services/studio_execution_lease.py::StudioLeaseSession
  - src/kokoro_link/application/services/studio_nsfw_store.py::StudioNsfwConfig
  - src/kokoro_link/application/services/studio_nsfw_store.py::resolve_studio_execution_plan
  - src/kokoro_link/infrastructure/prompt/studio_sampling.py::STUDIO_NSFW_DEFAULT_SAMPLING
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py::render_studio_writing_style_block
  - src/kokoro_link/infrastructure/prompt/studio_writing_style.py::StudioNsfwStyleOptions
  - src/kokoro_link/infrastructure/llm/anthropic.py::_sampling_unsupported_models
  - src/kokoro_link/infrastructure/llm/openai_compatible.py::OpenAICompatibleStreamError
  - src/kokoro_link/infrastructure/llm/openai_compatible.py::_parse_sse_error
  - src/kokoro_link/infrastructure/prompt/studio_sampling.py::stitch_continuation
  - src/kokoro_link/infrastructure/prompt/character_reply_style.py::render_character_reply_style_lines
  - src/kokoro_link/application/services/character_reply_style_store.py::read_character_reply_style
  - src/kokoro_link/application/services/chat_service.py::_load_reply_style_lines
  - src/kokoro_link/application/services/chat_service.py::_load_pinned_memory_lines
  - src/kokoro_link/infrastructure/memory/lexical_ranker.py::score_lexical_candidates
  - src/kokoro_link/infrastructure/memory/ranker.py::rank_lexical_fallback
  - src/kokoro_link/application/services/pinned_memory_store.py::filter_pinned_excerpts_for_tolerance
  - src/kokoro_link/infrastructure/post_turn/llm_processor.py::_verify_hard_fact_evidence
  - src/kokoro_link/application/services/failover_policy_store.py::FailoverPolicy
  - src/kokoro_link/infrastructure/llm/circuit_breaker.py::ProviderCircuitBreaker
  - src/kokoro_link/infrastructure/llm/failover_model.py::FailoverChatModel
  - src/kokoro_link/infrastructure/image/failover_provider.py::FailoverImageProvider
  - src/kokoro_link/application/services/feed_netizen_store.py::FeedNetizenSettings
  - src/kokoro_link/application/services/feed_netizen_service.py::FeedNetizenService
  - src/kokoro_link/application/services/community_note_store.py::CommunityNote
  - src/kokoro_link/application/services/community_note_service.py::CommunityNoteService
  - src/kokoro_link/application/services/community_note_service.py::parse_and_strip_share_note
  - src/kokoro_link/application/services/paintbox_store.py::PaintboxAnchor
  - src/kokoro_link/application/services/paintbox_service.py::PaintboxService
  - src/kokoro_link/api/routes/paintbox.py::enqueue_paintbox_tasks
  - src/kokoro_link/application/services/preference_validator.py::ModelPreferenceValidator
  - src/kokoro_link/application/services/preference_validator.py::_model_id_is_valid
---

# 改動地圖

用法：先用下表找到你的改動落在哪一列，再讀該列的細節區塊。若某列的「必跑測試」
不足以涵蓋你的改動，先補測試再改程式。

選題依據：最近 90 天（140 commits）檔案觸及頻率。這只決定**這頁收錄哪些列**，
不影響列內容——列內容一律以當前程式碼為準。

## 摘要表

| # | 我想改的東西 | 主要層 | 核心檔案 | 必跑測試 |
|---|---|---|---|---|
| 1 | 聊天回覆的模型與路由選擇 | application | `active_llm_provider.py` | `test_active_llm_provider.py` |
| 2 | Prompt 組裝與 section 順序 | infrastructure | `prompt/sections/`, `prompt/default.py` | `prompt_sections/`, `prompt_golden/` |
| 3 | Prompt 自訂（Admin 覆寫） | application + api | `prompt_customization_service.py` | `test_prompt_customization_service.py` |
| 4 | 主動訊息決策與派送 | application + infrastructure | `proactive_dispatcher.py` | `test_proactive_dispatcher.py` |
| 5 | 排程建立與規劃 | application + infrastructure | `schedule_service.py`, `schedule/llm_planner.py` | `test_schedule_service*.py` |
| 6 | Pending follow-up／deferred intent | domain + application | `pending_follow_up.py` | `test_pending_follow_up_*.py` |
| 7 | Story arc 與 story event | application + infrastructure | `story_arc_service.py` | `test_story_arc_service*.py` |
| 8 | Feed 貼文／留言／反應 | application + infrastructure | `feed_composer_service.py` | `test_feed_composer_service.py` |
| 9 | 對話檢查點與記憶整合 | application + infrastructure | `dialogue_checkpoint/`, `post_turn/` | `dialogue_checkpoint/` |
| 10 | 診斷匯出與可觀測性 | api + infrastructure | `routes/observability.py` | `test_observability_routes.py` |
| 11 | Schema 變更與 migration | infrastructure | `persistence/models.py` | 見細節（無專屬測試） |
| 12 | 服務接線與 DI 註冊 | bootstrap | `container.py` | 全套 unit suite |
| 13 | 創作專區（短篇小說／分歧劇場／劇情弧場景） | application + infrastructure | `fusion_story_*.py`, `branching_drama_*.py` | `test_fusion_*.py`, `test_branching_*.py` |
| — | 前端聊天面板與 i18n | frontend | `ChatPanel.vue`, locale bundles | 專案無前端測試 |

---

## 1. 聊天回覆的模型與路由選擇

**層：** `application`

**檔案：**
- `application/services/active_llm_provider.py` — `PreferenceBackedActiveLLMProvider` (:86)
  - `resolve()` :102（provider 解析 + reasoning/vision/script normalization 綁定）
  - `resolve_model_id()` :178
  - `_read_preferred_provider()` :591
  - `resolve_routing_source()` :310
- `application/services/feature_keys.py` — `FEATURE_CHAT`、`GLOBAL_FEATURE_KEYS` (:633)
- `application/services/chat_service.py` — `_resolve_main_chat_model` (:1546)

**模型優先序（由高到低）：**

| # | 分支 | routing_source | 行 |
|---|---|---|---|
| 1 | Active NSFW-mode target（feature 在 `structural_features` 內則跳過） | `nsfw_mode` | 192–195 |
| 2 | Community tolerance → 已配置 NSFW target（無則拋錯） | `nsfw_content` | 196–205 |
| 3 | 角色層 `feature_model_for(key)` | `character_feature` | 209–223 |
| 4 | 全域 `feature_models[key]` | `global_feature` | 225–245 |
| 5 | 全域群組 `feature_model_groups[...]` | `global_group` | 249–269 |
| 6 | 全域 `active_model` | `active_model` | 272–289 |
| 7 | 無可解析 | `provider_default` | 288–290 |

Provider 解析的順序完全相同（`_read_preferred_provider` :591）。

**功能群組（Admin「LLM 路由」的分組卡片）：** `feature_keys.py::FEATURE_GROUP_MEMBERS`
把功能分成 8 組，`FEATURE_TO_GROUP` 反查。群組設定只是上表第 5 步；第 4 步
全域 `feature_models[key]` 優先於群組，所以單一功能可以從群組裡抽出來改用別的模型。
群組的「建議模型能力」文字（`FEATURE_GROUP_MODEL_GUIDANCE`）只是說明，不影響路由。
- `core_structured_memory`（核心結構化記憶，8）：`post_turn`、`persona_extract`、
  `memory_consolidate`、`dialogue_summary`、`goal_review`、`persona_curiosity`、
  `character_encounter_reflect`、`peer_knowledge_consolidate`。輸出會寫入長期狀態；
  其中 `post_turn` 的輸入最廣（見 §聊天回合寫行程、約定），也寫最多種狀態。
- `light_observers`（輕量觀察與短判斷，13）：`activity_aftermath`、
  `schedule_weather_drift`、`idle_drift`、`busy_reply_decide`、`chat_repetition_check`、
  `address_preference_observer`、`chat_assist`、`story_scene_chips`、
  `outcome_claim_judge`、`player_knowledge_disclosure`、`prompt_material_digest`、
  `register_profile`、`sillytavern_normalize`。
（查證於 fdd5630，2026-12-03）

**不可違反：**
- 順序固定。新增分支必須插在正確位置，且補上對應的 `routing_source` 標籤。
- NSFW target 的 provider 未註冊時**拋錯，不得 fallback**（`_require_registered_nsfw_provider` :708）。
- 角色層若 pin 了 provider 或 model 但沒有 reasoning，回 `None`（用連線預設），
  不得繼承低層的 reasoning posture（:416–425）。
- NSFW／community 路由跳過 vision 綁定（:455–458）。

**必跑測試：** `tests/unit/test_active_llm_provider.py`（62）
雲端變體另跑 `tests/unit/test_cloud_active_llm_provider.py`（19）。

**跨供應商採樣護欄與 SSE 錯誤重試（`I-54`／`F-43`，查證於 `85adbf5`，2026-12-27，by Antigravity）：** `AnthropicChatModel` 加入單一採樣器夾限與 HTTP `400` 退回記憶集合 `_sampling_unsupported_models`；`OpenAICompatibleChatModel` 保留既有 `_LearnedQuirks`／`_max_tokens_param`，並新增 `OpenAICompatibleStreamError`、`_parse_sse_error`（忽略 `"error": null`）、`generate_with_finish()` 與首字前（`chars == 0`）過載單次退避重試。`GatedChatModel`／`ScriptNormalizingChatModel`／`MeteredChatModel` 皆透傳 `generate_with_finish()`。

**主備 API 自動故障轉移與斷路器（`I-07`／`F-46`，查證於 `51efc07`，2026-12-27，by Antigravity）：** `PreferenceBackedActiveLLMProvider` 與 `PreferenceBackedActiveImageProvider` 讀取 KV `provider_failover_policy`（`failover_policy_store.py::FailoverPolicy`），於需要時分別以 `FailoverChatModel`（首字前 TTFT 逾時 25s 雲端／90s 本地單槽、吐字後不切換、`nsfw_chain` 為空時絕不 fallback）與 `FailoverImageProvider`（僅限 SFW，含重試一次與備援 profile）包裝；共用記憶體斷路器 `ProviderCircuitBreaker`（`N=2` / `60s`）。管理端路由為 `GET/PUT /api/v1/system/failover-policy`。`FEATURE_GROUP_LIGHT_OBSERVERS` 現為 **18** 項（新增 `feed_netizen_comments`、`feed_netizen_reply`、`community_note_intent`、`community_note_reply`、`studio_paintbox_prompt`；查證於 `784d201`，2026-12-27）。

**啟動偏好修復採非破壞保留 `model_id`（方案 B，已修並查證於 2026-12-27，by Antigravity）：** 每個容器啟動時經 `bootstrap/startup_seeds.py::_repair_model_preferences` 執行 `preference_validator.py::ModelPreferenceValidator.repair()`。`OpenAICompatibleChatModel` 與 `AnthropicChatModel` 現皆暴露 `last_list_models_fallback`，於 `list_models()` 因 DNS／網路／HTTP ≥400 或空清單退回 `[self._model]` 時標記為 `True`。`_model_id_is_valid` 會在例外、空串列或 fallback 旗標為真（沿 `.inner_model`／`._inner` 解包）時跳過驗證；且即使供應商回傳非空權威清單卻未含該 `model_id`，只要 `provider_id` 仍已註冊，亦僅記 warning 而**絕不將 `model_id` 清空為 `None`**。已移除的 `provider_id`、未知鍵名與畸形 `reasoning`／`supports_vision` 仍照常修復。

**輔助呼叫的 NSFW 路由隔離（PF-20 已修）：** `register_profile`、`novelty_gate`、
`prompt_material_digest` 已與 `image_recognition` 對齊，改依本輪 `content_mode`
（`routing_content_tolerance`）路由並對歷史訊息做 `sanitize_messages_for_tolerance`，
主聊天掛自訂 provider 時不再於 NORMAL 回合誤走 NSFW target。細節見
[domains/nsfw.md](domains/nsfw.md)「輔助呼叫的 tolerance 分離」。
（查證於 2026-12-06，by Antigravity）

---

## 2. Prompt 組裝與 section 順序

**層：** `infrastructure`（組裝在 `application` 被呼叫）

**檔案：**
- `infrastructure/prompt/sections/order.py` — `SECTION_ORDER` :38–178，**70 個 section**、`PREFIX_BOUNDARY_SECTION = "presence_frame"`（`I-52`／`F-44` 新增 `"author_note_and_preferences"`（index 66）；`I-55`／`F-48` 於其前新增 volatile 區段 `"community_note_directive"`（index 65），未開啟時省略並維持 `prompt_golden/` 24/24 位元組不變；查證於 `41eda61`，2026-12-27，by Antigravity）
- `infrastructure/prompt/sections/registry.py` — `assemble_parts()`、`assemble()`、`default_registry()`、`PromptSectionRegistry.ordered()`
- `infrastructure/prompt/sections/` — `identity.py`、`dialogue.py`、`state.py`、`schedule.py`、`story.py`、`intimacy.py`、`context.py`、`vision.py`、`health_care.py`、`tools.py`、`text.py`
- `infrastructure/prompt/default.py` — `build_parts()`、`build()`、`assemble_parts`
- 解析器順序：`DEFAULT_RESOLVERS`

**組裝流程：** 每個 section 先渲染 → 依序跑 resolvers（`resolve_experiment_overlay`
→ `resolve_material_digest_takeover` → `resolve_scene_exclusivity`）→ 按
`SECTION_ORDER` 的 order 值在 `presence_frame` 切分為 `PromptParts(stable_prefix, volatile_turn)`（`ChatService` 將 `stable_prefix` 經 `system_prompt` 送出，`AnthropicChatModel` 加掛 `cache_control: ephemeral`）。**表格決定順序，不是模組 import 順序。**

**區段大綱（9 段；前 3 段屬可快取前綴 `system_prompt`）：**
1. 可快取前綴（operator & character identity）— `operator_language` … `phrase_habit`
2. 可快取前綴（常駐規則）— `knowledge_boundary`、`health_care`、`emotional_overload_rules`、`core_principles`
3. 可快取前綴（半穩定尾）— `birthday`、`tools`
4. 回合框架（volatile 起點）— `presence_frame`、`turn_register`、`intimacy_directive`
5. 內在狀態 — `character_state`、`state_behavior`、`emotional_overload_trigger`、`direction`
6. 腳本化場景 — `story_scene`、`today_scene`
7. 時地與行程 — `timing` … `upcoming_days`
8. 素材與敘事（含 24h `residue`）— `material_digest`、`residue`、`emotion_events` … `arc_history`
9. 對話與回合尾 — `conversation_id` … `persona_curiosity`、`open_loops` … `due_promises`、`stage_nudge` … `instructions_footer`

**不可違反：**
- 前綴必須穩定，否則 prefix cache 失效（order.py 檔頭 :1–31）。
- `character_profile` 必須在 `state_behavior` 之前（:49–51）。
- `schedule` 必須在 `story_events` 與 `material_digest` 之前（:120–122）。
- `vision_legend` 必須在 `image_recognition` 之前，且兩者都在對話記錄之前（:140–142）。
- 組裝只讀寫入時標記，不得檢查文字決定 tolerance（見 `invariants.md` §G）。

**必跑測試：**
- `tests/unit/prompt_sections/test_section_registry.py`（17，含順序不變式）
- `tests/unit/prompt_golden/`（**24 個 `GOLDEN_CASES`**，byte-identical 快照；查證於 `58502e5`，2026-12-13）
- `tests/unit/test_prompt_*.py`（45 個檔，合計 440 個測試函式）

**改完快照的處理：** 只有確認變更是刻意的，才用
`ALLOW_PROMPT_GOLDEN_UPDATE=1 python scripts/regen_prompt_goldens.py` 重生。
不要手改 snapshot。

**I-37 結構與傳輸稽核事實（查證於 58502e5，2026-12-13，by Antigravity）：**
1. **傳輸與快取邊界實況**：`DefaultPromptContextBuilder.build()` 輸出單一純文字字串；三條正式 LLM 適配器（`OpenAICompatibleChatModel._build_payload` / `_build_responses_payload`、`AnthropicChatModel._build_payload`、`CloudGatewayChatModel._build_payload`）均只放固定 6 字 `_SYSTEM_PROMPT = "You are a roleplay character backend."` 於 system 欄，將整份組裝字串（含前綴、volatile、`recent_dialogue`、`latest_user_message`、`instructions_footer`）塞進單一 `role="user"` 訊息（Responses non-structured 路徑為頂層 `instructions`＋`input`）。`LATEST_USER_MESSAGE_MARKER` 僅在 `fake.py` 解析。`AnthropicChatModel` 未送出任何 `cache_control` 斷點（Anthropic 原生端點不會對 DH5 前綴做快取；OpenAI / DeepSeek / OpenRouter 僅靠 `messages[1].content` 隱式前綴比對）。
2. **前綴佔比與靜態規則分布**：抽樣 5 個 golden case（`minimal` 6,270 chars 至 `full_material` 11,832 chars），DH5 前綴（`SECTION_ORDER[:19]`）無工具時僅佔 **28.0%–33.7%**（有工具 `tools_and_outcomes` 佔 **48.1%**）。反觀完全不隨單輪變動的靜態規則大幅留在 volatile 區：`instructions_footer`（#65，2,368 chars，佔 `minimal` 37.8% / `full_material` 20.0%）、`emotional_overload` 本體（#25，609 chars 常駐，僅末行閾值依 state 動態附加）、`presence_frame` 靜態規約（#20，381 chars）；且 `upcoming_days`（#37）無任何行程時仍固定輸出 101 chars 提示。
3. **前綴區內的實際變動點**：`tools`（#17）在多跳工具最終跳清空（`tools_for_hop=[]`）或強制工具（`forced_tool_name`）時會變動，使後面的 `honesty_discipline`（#18）與 `health_care`（#19）一併失效；`residue`（#16）依 24 小時滑動窗與 `ctx.time.now` 進出；`birthday`（#14）於生日前 7 天逐日變化；`body_state`（#11）目前僅由角色更新 API 寫入，不在回合間自動漂移。
4. **已查證的重複規則與失效方向參照**：
   - 圖片交付／虛構照片／角色生活免工具規則於前綴區連續出現 **3 次**（`role_boundary.txt` #15、`tools_block.py` #17、`honesty.py` #18）。
   - 「保護脆弱」出現 3 處（`turn_register`、`material_digest` / `self_reflection`、`instructions_footer`）；「保護脆弱 ≠ 接受離開／不准跳出戲框」於 `turn_register` 與 `instructions_footer`（第 2 段＋第 5 段「另外兩條紀律」）重複 3–4 次。
   - `character_state`（#23）與 `state_behavior`（#24）相鄰重複印出同一組四項 0–100 數值。
   - 失效 `上方`／`下方` 參照：`state.py::_render_emotional_overload_block`（#25）稱「上方記憶」但 `memory` 在 #58；`role_boundary.txt`（#15）稱「上面的『過去事件』『關係筆記』」但 `memory` 在 #58；`dialogue.py::_render_response_format_instruction`（#65）稱「下方格式範例」但範例在同一段前方；`schedule.py::_render_schedule_block` 的 `suppress_location`（引用「上方『世界框架 / 此刻所在』」）全程式無任何呼叫點傳 `True`。
   - `PromptSectionContext` 同時在 `ctx.dialogue.turn_register_profile` 與頂層 `ctx.turn_register_profile` 保存同一欄位。
5. **`material_digest` 實際縮減量**：預設啟用（`bootstrap/settings.py` `material_digest_enabled=True`），但於 `full_material`（11,832 chars，50 段）vs `material_digest_hit`（10,970 chars，46 段）僅縮減 **862 chars（7.3%）**，因被抑制的 5 段體積遠小於未受抑制的常駐規則與對話軌。

**I-37 Phase A／Phase B 已落地調整（2026-12-13，by Antigravity）：**
- **Phase A**：移除重複 `honesty_discipline`（以 `shared/role_boundary.txt` 為單一權威）、拆細 `instructions_footer.txt` 並移除重複段、精簡 `register_guidance_base.txt`、`character_state` 與 `state_behavior` 合併數值、修正 4 處失效方位參照、移除 `schedule.py` 死碼 `suppress_location` 並於無行程時略過 `upcoming_days`、移除 `PromptSectionContext` 重複頂層 `turn_register_profile`。
- **Phase B**：拆分靜態 `emotional_overload_rules` 與動態 `emotional_overload_trigger`、將常駐規則（`最高原則之一/二`＋`性格狀態對照`＋`時間錨與日期權威`）提煉至 `core_principles`（`chat/instructions_footer` 被覆寫時自動隱藏）、`residue` 移出至動態區、`tools` 與 `birthday` 置於前綴最尾端（`minimal` 前綴佔比達 **63.0%**），並透過 `assemble_parts()` / `build_parts()` 經 `ChatModelPort(..., system_prompt=...)` 與適配器（`AnthropicChatModel` 加掛 `cache_control: {"type": "ephemeral"}`、`OpenAICompatibleChatModel`／`CloudGatewayChatModel` 置於 `system`／`instructions`、`MeteredChatModel`／`MetadataCapturingChatModel` 合併計費與 trace）送出。

**stage 格式規則與 `material_digest` 時區缺口（查證於 7f4a64f，2026-12-19，by Antigravity）：** `PF-27` 已於 Phase 3 修正（`dialogue.py::_render_response_format_instruction` stage 分支明確要求 `*...*` 使用第一人稱「我」；`novelty_gate/gate.txt` 豁免直接問句與親密延續並校準非衝突 `emotional_intensity` 權重）；`PF-24`（`chat_service.py::_digest_emotion_lines`／`_digest_feed_lines` 本地時區與 `_digest_story_arc_lines` 移除未來節拍）已於 Phase 1 修正（詳見 [flows/chat-turn.md](flows/chat-turn.md)）。

**身分／說話者歸屬與人稱視角缺口（查證於 f631bba，2026-12-20；Workstreams A–D 已實作於 `F-36`，by Antigravity）：** 四項結構性成因——(1) `emotion_events.evidence_quote` 無說話者標記且 `material_digest` 無角色／玩家名與歸屬規則（已補 `speaker`、`_format_attributed_evidence_quote`、`is_prompt_visible_emotion_event` 過濾 `proactive:*` 與實名防反轉）；(2) 尾端 `initial_relationship`（`known_context` / `user_profile_notes`）與 `player_persona_note` 補上視角提醒；(3) `stage`（`_STAGE_PRESENCE_GUIDANCE` index 4）及 `post_turn`／`register`／`checkpoint_merge` 補上玩家 `*你...他*` 旁白解讀指引；(4) `dialogue.py::_resolve_dialogue_speaker_labels` 為 `recent_dialogue` 與 `LATEST_USER_MESSAGE_MARKER` 上方提示行補上實名錨點（wire format 仍維持單一 `user` message）。詳見 [flows/chat-turn.md](flows/chat-turn.md)「身分／說話者歸屬與人稱視角結構查證」。

---

## 3. Prompt 自訂（Admin 覆寫）

**層：** `application` + `api` + `frontend`

**檔案：**
- `application/services/prompt_customization_service.py`
- `api/routes/prompt_customizations.py`
- `frontend/src/pages/admin/PromptCustomizationsAdminPage.vue`
- `frontend/src/components/PromptCustomizationSetting.vue`
- `frontend/src/utils/api/promptCustomizations.ts`

**不可違反：**
- 玩家不得透過覆寫替換身分、事實脈絡、安全／角色邊界、工具指令、輸出契約、
  排程規則（`PROMPT_CUSTOMIZATION_IMPLEMENTATION_REFERENCE.md:12-15,39-42`）。
- 草稿是私有的，在發布前永不生效（`PROMPT_PLAYGROUND_IMPLEMENTATION_REFERENCE.md:14-17`）。

**必跑測試：** `tests/unit/test_prompt_customization_service.py`（13）、
`test_prompt_playground_service.py`、`test_prompt_playground_routes.py`、
`test_prompt_template_routes.py`。

---

## 4. 主動訊息決策與派送

**層：** `application` + `infrastructure`

（PF-16 於 2026-11-29 更新：新增 `proactive_contact_debt.py`、判斷層
`hold_reason`／訊號年齡、玩家安靜時段與 carry-over、關係衝突姿態
`conflict_response_style`（`register_blocks.py` 的「關係衝突時的行為」）；
見 `flows/proactive-message.md` 的 PF-16 段。）

（查證於 7f4a64f，2026-12-19，by Antigravity：`PF-26` 已於 Phase 2 修正——`HeuristicProactiveGate` 維持 10 分鐘冷卻，`ProactiveDispatcher` 補入 `_effective_idle_minutes`、`_recent_stage_activity`（60 分鐘內注入 `【同場互動狀態】`）、送出前 `_pre_delivery_freshness_block_reason` 二次新鮮度檢查與 `has_recent_sent_attempt_in_window`；`PendingFollowUpDispatcher._should_skip_duplicate_morning_promise` 略過同晨重複早安，詳見 [flows/proactive-message.md](flows/proactive-message.md)。`I-45`／`F-34` 另補齊共享 `self_repetition_hint`、開場形狀正向輪換、當日 `story_events` 防重發、`site.llm_sampling` 熱更新採樣與重試昇溫。`I-05`／`F-37`（2026-12-20）新增同場主動訊息雙訊號判定、15m 靜置門檻與「外部 `stage` 優先 → WebUI 退路 → 不跨去 `messaging`」分流。）

**檔案：**
- `application/services/proactive_dispatcher.py`（90 天內 8 次）
- `application/services/proactive_contact_debt.py`（PF-16 的欠帳計算）
- `infrastructure/proactive/llm_decider.py`
- `infrastructure/proactive/llm_intention_judge.py`
- `infrastructure/proactive/heuristic_gate.py`
- `infrastructure/prompt/register_blocks.py`（衝突姿態）
- `data/prompts/proactive/intention_judge.txt`、`decider_instructions.txt`
- `contracts/proactive.py`
- 相關 feature key：`FEATURE_PROACTIVE_INTENTION`、`FEATURE_PROACTIVE_MESSAGE`

**必跑測試：** `test_proactive_dispatcher*.py`、`test_proactive_contact_debt.py`、
`test_heuristic_gate.py`、`test_llm_proactive_intention_judge.py`

**不可違反：**
- 入站投遞 at-most-once，重複一律偏向丟棄（見 `invariants.md` §D）。
- 送往 frontier 前必須 `sanitize_messages_for_tolerance`；若標記訊息沒有
  `safe_summary` 且必須保留原文，走 Rule B 強制社群模型。
- `runtime_process_heartbeats` 只是診斷證據，沒有租約語意。

**必跑測試：** `tests/unit/test_proactive_dispatcher.py`（37），加上 9 個 sibling
檔：`_arc`(5)、`_context`(4)、`_deferred_intent`、`_dialogue_summary`、
`_event_mention`、`_honesty`、`_hosted`、`_just_finished`、`_pre_send_ledger`、
`_story_scene`(6)。整合：`test_pending_follow_up_release_pg.py`、
`test_sa_visible_output_dedup.py`。

---

## 5. 排程建立與規劃

**層：** `application` + `infrastructure/schedule`

**檔案：**
- `application/services/schedule_service.py`
- `infrastructure/schedule/llm_planner.py`
- `infrastructure/persistence/sa_schedule_mapping.py`
- feature key：`FEATURE_SCHEDULE_PLAN`、`FEATURE_SCHEDULE_WEATHER_DRIFT`

**不可違反：**
- 每 `(character, date)` 只能有一份日常排程（`models.py:646-647`）。
- 帶排程時間的實體拒絕 naive datetime（`album_item.py:67`、`pending_follow_up.py:84`）。
- 時間來源用 `ClockPort`，不要 `datetime.now(`（見 `invariants.md` §E）。

**聊天回合也會寫行程：** 除了 planner，聊天回合的 post-turn 會透過
`apply_adjustments` 改寫行程。改行程行為前先讀
[flows/chat-turn.md](flows/chat-turn.md)「行程如何影響一個回合」，那裡記錄了
行程在回合中的作用點、post-turn 改寫的觸發條件、記憶化不看對話、重疊規則，
以及聊天 prompt 看不到玩家參與狀態。（查證於 `d54864b`，2026-11-22）

**未來日子的活動：** post-turn 的 `remove` 可以指向「未來行程」清單裡的活動
（I-19 Part 2）；`modify` 仍只限今日。細節見 #6「I-19 之後的約定流程」。
（查證於 I-19 的 source 改動，2026-11-22）

**過夜／共同活動證據盲區與跨日排程缺口（查證於 7f4a64f，2026-12-19，by Antigravity）：** `PF-22`（`derive_shared_activity_evidence` 區間訊息證據＋`operator_confirmed_shared` 無反證判 `VERIFIED`）已於 Phase 1 修正；`PF-23`（`chat_service.py::_maybe_apply_idle_drift` 扣除睡眠與共同活動區間、`schedule_service.py::_build_overnight_carryover_note` 與 `llm_planner.py::_build_prompt` 跨日延續過夜地點／共處）已於 Phase 2 修正（見 [flows/chat-turn.md](flows/chat-turn.md)）。`I-21`／`F-37`（2026-12-20）另補齊 `stage` 同場回合的 `StageCopresenceContext` 即時對齊提示與 `is_confirmed_shared_with_operator` 共用判定（修正 `operator_wish` 誤擋讓路／寫回）；`F-38`（2026-12-21）再補齊隔日過夜承接連續晨間前綴與預先生成明日同步、同日連續共處區間 `<= 4h` 防漏橋接（`_MAX_ADJUSTMENTS=6`），以及側邊欄與後台行程新增／編輯「和我一起」手動勾選框。

**必跑測試：** `tests/unit/test_schedule_service.py`（16）、`_calendar`(8)、
`_cross_instance`(7)、`_future_commitment`(5)、`_weather_refresh`(7)、
`_window`(7) — 合計 34。

---

## 6. Pending follow-up／deferred intent

**層：** `domain` + `application`

**檔案：**
- `domain/entities/pending_follow_up.py`（90 天內 5 次）
- `domain/entities/deferred_intent.py`
- `infrastructure/persistence/sa_pending_follow_up_repository.py`
- `application/services/pending_follow_up_dispatcher.py`
- `contracts/pending_follow_up.py`

**不可違反：**
- `delivery_slot_key` 是投遞窗口去重鍵，**不得**當成承諾身分
  （`COMMITMENT_RECONCILIATION_IMPLEMENTATION_REFERENCE.md:27-29`）。
- 每個 delivery slot 對開啟中的 scheduled promise 只能有一列
  （`models.py:1920-1936`）；對同一開啟中的承諾重試要回傳既有列，不得新增。
- deferred intent 的 TTL 是資料列屬性，過期列在注入前過濾。

**忙碌延後（`BUSY_DEFER`）從哪裡來：** 聊天回合的 `_maybe_defer_reply`。判斷
順序、0.7 閘門、判斷器看得到與看不到什麼，見
[flows/chat-turn.md](flows/chat-turn.md)「行程如何影響一個回合」第 1 點。
（查證於 `d066b3e`，2026-11-22）

**約定訊息（`SCHEDULED_PROMISE`）到期時怎麼放行：**（查證於 `fe4910b`，2026-11-22）

- 建立：post-turn 的 `message_promises` →
  `chat_service.py::ChatService._persist_message_promises`
  （`PendingFollowUp.new_promise`）。帶 `commitment_key` 的改期走
  `_reconcile_message_promises`，只會改時間與 intent。**post-turn 沒有「這個約定
  已在對話中履行／取消」的輸出**，也收不到開啟中的約定清單。
- 放行：`pending_follow_up_dispatcher.py::PendingFollowUpDispatcher._maybe_release`
  → `_release_scheduled_promise`。只擋兩件事：角色不存在（取消）、角色 frozen
  （留在 queued）。**不看 `busy_score`，也不看玩家此刻是否正在和角色對話**——
  到點就 `marked_resolving` → 組稿 → `deliver_pre_composed`。
- 組稿（`data/prompts/busy/scheduled_promise_composer.txt`）收到：intent、約定
  時間與遲到標記、原始玩家句、當前／剛結束的活動、**一段對話摘要**
  （`_safe_summarize`：只讀 `row.conversation_id` 那一條 conversation 的最近
  40 則，不是跨來源的統一時間線）。它不知道「對話正在進行中」，模板對赴約型的
  指引是「我來了，我們開始吧」。
- 派送：`ProactiveDispatcher.deliver_pre_composed` 對 web thread 與綁定的通訊
  軟體同時 fan-out，不經過主動訊息的冷卻與 `_is_playing_a_scene` 暫停
  （該方法的 docstring 明說：延後應該由 follow-up dispatcher 自己的放行判斷
  負責，這裡擋下等於刪掉訊息）。
- 聊天回合看不到約定：`infrastructure/prompt/sections/` 沒有任何一段列出開啟中
  或到期的約定，角色在對話中只能靠對話歷史／記憶想起自己答應過什麼。
- 「現在不放行」的兩種既有寫法：(1) 原樣留在 queued 回 `False`（frozen、
  busy-defer 仍在忙）；(2) `PendingFollowUp.honesty_parked(retry_at=…)`，會把
  `scheduled_for` **往後改寫**，原約定時間就此遺失（沒有另一個欄位保存）。
- 託管環境的重試節奏：放行由到期事件 job 觸發
  （`pending_follow_up_release.py::PendingFollowUpReleaseEnqueuer`，
  `due_at == scheduled_for`）；job 回 `not_released` 後，下一次機會來自
  `PendingFollowUpReleaseReconciler`（約 15 分鐘一次）掃到「仍 queued 且已到期」
  的列再重新入列。
- 回合復原：回合開始時快照的是**該 conversation** 的開啟列
  （`list_open_for_conversation`），不是角色的全部開啟列。
- 同場聊天沒有獨立的 conversation：它是 web conversation 上帶
  `presence_frame.surface = web_stage` 的回合；`Message` 本身不記錄 surface。

**約定改期與提早履行時，哪些東西會動：**（查證於 `fe4910b`，2026-11-22）

- post-turn 的輸入有今日與未來幾天的行程、進行中的目標、story beat，**沒有開啟中
  的約定清單**。它不知道角色還欠著哪些約定，所以無法把舊約定收掉。
- 約定就地改期只有一條路：`ChatService._reconcile_message_promises`，條件是新的
  `message_promises` 帶 `commitment_key`，且該 key 恰好對到一列開啟中的約定。
  成立時改 `scheduled_for`／intent 並重算 `dedupe_key`、`delivery_slot_key`；
  之後 `_persist_message_promises` 的 `repo.add` 以 delivery slot 去重，不會多一列。
- **沒有任何 prompt 模板要求模型為約定產生 `commitment_key`**
  （`data/prompts/` 全目錄無此字樣；`processor.txt` 的輸出範例也沒有）。模型只會
  在渲染出的行程／目標行尾看到既有的 key（`llm_processor.py` 的行程與目標區塊）。
  所以 key 只在模型自發輸出時才存在。未帶 key 的改期：舊列原樣留著，新列另外
  建立，兩個時間各發一則。
- 改期後舊的到期事件 job 不會重排：`_reconcile_message_promises` 只 `repo.save`，
  沒有呼叫 `_maybe_enqueue_follow_up_release`。舊 job 觸發時因未到期而略過，
  新時間由 reconciler（約 15 分鐘）補入列。
- 行程側：`llm_processor.py` 的 adjustment 解析對 `remove`／`modify` 一律把
  `target_date_iso` 清成 `None`，`ScheduleService.apply_adjustments` 因此把它們
  歸到今日；指向未來日子活動的 `remove`／`modify` 即使 id 通過驗證（未來行程的
  id 在 `known_ids` 內）也找不到目標，等同沒做。唯一能碰未來日子活動的是
  `reconcile_commitment_adjustments`（僅帶 key 的 `modify`），但目標日期同樣已被
  清掉，只能在原日期內改時間，**不能跨日搬移**（見 `PENDING_FIXES.md` PF-10）。
- 提早到場：行程只在對話明說變動或互動跨越行程邊界時才被改寫（見
  [flows/chat-turn.md](flows/chat-turn.md) §3）。玩家比約定時間早出現、自然聊起來，
  兩者都不成立，約定的共同活動仍停在原時段。

**I-19 之後的約定流程：**（查證於 `fe4910b` 加上 I-19 的 source 改動，2026-11-22；
與上面兩段衝突時以本段為準——上面兩段保留的是改動前的機制與成因。）

- **post-turn 看得到約定**：`ChatService._do_post_turn` 透過
  `_load_open_promises_for_post_turn` 自己讀該角色 `queued` 的約定（排除
  `resolving` 與 honesty-repair 列），以 `open_promises` 傳給處理器（`_accepts_keyword`
  守衛，空清單不傳）。`llm_processor.py::_render_open_promise_section` 渲染到模板
  的 `${promise_section}`（與 `${boundary_section}` 同一行，無約定時為空字串）。
  模型看到的是 id 前 8 碼，最多列 8 筆。
- **`promise_updates`**：`_parse_promise_updates` 只接受清單內的 id（短碼需唯一），
  action 為 `fulfilled`／`cancelled`／`rescheduled`；含媒體交付的約定拒絕
  `fulfilled`；每筆約定只取第一個判定，最多 6 筆。媒體判斷是
  `pending_follow_up_dispatcher.py::promise_intent_has_media_obligation`
  （與派送端同一個 regex，屬關鍵字判斷）。
- **套用**：`ChatService._apply_promise_updates`，在 `message_promises` 落庫
  **之前**執行。逐列重讀，只在列仍是該角色 `queued` 的約定時寫入。`fulfilled` →
  `marked_resolved`，`resolved_message` 以
  `PROMISE_FULFILLED_IN_CONVERSATION_MARKER`（「在對話中履行」）開頭；`cancelled` →
  `cancelled`；`rescheduled` → `_rescheduled_promise`（與 `commitment_key` 路徑共用
  的重算）後 `_maybe_enqueue_follow_up_release`。release job 的 idempotency key 含
  時間窗，所以新時間會得到新 job，舊 job 觸發時因未到期而略過。
- **未來日子的 `remove`**：`_parse_adjustments` 對 id 屬於未來行程的 `remove`
  保留該活動所在日期（取自渲染出的行程，不取模型輸出），`apply_adjustments` 因此
  到那一天移除。`modify` 仍只能改今日（PF-10 第 2 點的跨日搬移未做）。
- **放行前的保留**：`_release_scheduled_promise` 在 `marked_resolving` 之前讀跨來源
  時間線（`_load_unified_timeline`，80 則），
  `ongoing_interaction.py::minutes_since_active_conversation` 非 `None` 就原樣留在
  `queued` 回 `False`。成立條件：15 分鐘內角色回過玩家，或最新一則 CHAT 是玩家
  發的且在 15 分鐘內。讀不到時間線視為不在對話。只套用於約定，`BUSY_DEFER`
  不變。下一次機會是 reconciler（約 15 分鐘）。
- **補發的組稿**：約定的摘要改讀跨來源時間線（`_safe_summarize(unified=True)`；
  busy-defer 仍讀單一 conversation）。
  `ScheduledPromiseComposeInput.conversation_minutes_at_scheduled` 是「在約定時刻
  當下是否正在對話」（同一函式以 `scheduled_for` 為 now 計算）；非 `None` 時遲到
  標記改為「約定時間到的時候你們正在對話中」並多一段「不算遲到」。當前活動帶
  `operator_confirmed_shared` 時行程區塊多一行。三者皆無時 prompt 不變。
- **聊天回合注入**：`ChatService._load_due_promises` 在忙碌延後短路**之後**讀已
  到期、`queued`、非媒體、非 honesty-repair 的約定，以 `due_promises` 傳到 prompt
  builder；`sections/schedule.py::_render_due_promises_block` 是 `SECTION_ORDER` 中
  `relationship_anchor` 之後的 `due_promises` 段，最多列 3 筆。聊天回合本身不結案，
  由該回合的 post-turn 判定。
- **回合復原**：journal 快照除了同一 conversation 的開啟列，另加該角色其他
  conversation 上的開啟約定。復原其他 conversation 的列時，只有現況是 `queued`、
  `cancelled`，或帶「在對話中履行」標記的 `resolved` 才寫回；已被 dispatcher 送出
  或處理中的列不動。

**必跑測試：** `tests/unit/test_pending_follow_up_entity.py`、
`test_pending_follow_up_scheduled_promise_entity.py`、
`test_pending_follow_up_dispatcher_promise.py`、
`test_llm_pending_follow_up_composer.py`、`test_llm_scheduled_promise_composer.py`、
`test_post_turn_promise_updates.py`、`test_promise_hold_and_compose.py`、
`test_chat_due_promises.py`、`test_turn_undo_follow_ups.py`。

---

## 7. Story arc 與 story event

**層：** `application` + `infrastructure/story`

**檔案：**
- `application/services/story_arc_service.py`（5 次）
- `application/services/story_event_service.py`（4 次）
- `infrastructure/story/`（18 個模組：arc / beat 適配、日期脈絡、YAML 模板庫）
- feature keys：`FEATURE_ARC_PLAN`、`FEATURE_ARC_ADAPT`、`FEATURE_ARC_SCENE_WRITE`、
  `FEATURE_ARC_BEAT_RECHECK`、`FEATURE_ARC_SEASON_DECIDE`、`FEATURE_ARC_COMPLETION_MEMORY`

**不可違反：**
- 每角色只能有一個 ACTIVE arc。
- 每 `(character, date, seed)` 與 `(character, date, arc_beat)` 各一個 story event。
- story realisation **不得**從 beat 文本或曆日推斷時間錨點（`story_event_service.py:572`）。
- 首次見面的 beat 在每個無人值守路徑中都是玩家必要項，即使
  `operator_position` 為 NULL，且維持 pending 直到連結的即時排程開始時間過去
  （`FIRST_MEETING_PREMATURE_COMPLETION_FIX_REFERENCE.md:18-21`）。

**必跑測試：** `tests/unit/test_story_arc_service.py`（28）、`_planner_context`(16)、
`_series`(6)、`_template`(6)，加上 `test_story_arc_routes.py`、
`test_story_arc_persistence_mapping.py`、`test_story_arc_retire_concurrency.py`、
`test_story_arc_beat_retry_budget.py`、`test_story_arc_cross_replica.py`。

相關參考：`CROSS_CHANNEL_ARC_PLANNER_REFERENCE.md`。

---

## 8. Feed 貼文／留言／反應

**層：** `application` + `infrastructure/feed`

**檔案：**
- `application/services/feed_composer_service.py`（5 次）
- `infrastructure/feed/llm_composer.py`、`llm_comment_reply.py`
- feature keys：`FEATURE_FEED_COMPOSE`、`FEATURE_FEED_COMMENT_REPLY`、
  `FEATURE_IMAGE_FEED`、`FEATURE_VIDEO_FEED`

**不可違反：**
- feed 貼文身分是 `(character_id, source)`；重播不得覆寫（`models.py:1673-1677`）。
- `audience=private` 的記憶永不成為公開貼文（`memory_item.py:153-158`）。
- 每個 feed slot 只有一個影片任務可以發布；CAS 就是去重機制。
- 失敗的非同步影片任務永不產出 artifact；`failed`/`dead` 是終態。

**配圖判定與生圖失敗降級（查證於 `fd18a9f`，2026-12-13，by Antigravity）：**
- `FeedCandidateCollector`（`application/services/feed_candidates.py`）建立候選時預設 `image_required=True`（`schedule`、`beat`、`memory`、`silence`、`birthday` 皆需配圖）；唯獨 `_collect_world_event` 明確設 `image_required=False`（純文字）。
- `FeedComposerService._maybe_generate_image`（`application/services/feed_composer_service.py`）採 fail-soft：呼叫 `_render_feed_image` 遇到 `ImageGenerationError`、未預期例外或空輸出時，寫入一筆 `status=failed`、`artifact_count=0` 的 `generation_usage_events`，記 warning 並**降級為純文字貼文**（`FeedPost.image_url=None`，但仍保留已套用風格的 `image_prompt`）。
- `OpenAIImageProvider.generate`（`infrastructure/image/openai_provider.py`）單次 `httpx.AsyncClient.post`（預設 `timeout_seconds=180.0`），遇非 200（含 5xx / 504）**不重試**，直接拋出 `ImageGenerationError`。

**`FeedCandidateCollector._collect_schedule` 共用 `last_active_at` 證據盲區（查證於 7f4a64f，2026-12-19，by Antigravity）：** `PF-22`（區間訊息證據與 `assume_confirmed_shared_occurred`）已於 Phase 1 修正，活動結束後 `ONLY_AFTER` 不再誤降級已驗證共同活動；`PF-26`（活躍 `stage` 期間透過 `_has_recent_stage_activity` 抑制沉默與單人睡眠／日常候選）已於 Phase 2 修正。

**AI 路人／網民圍觀留言隔離（`I-58`／`F-47`，查證於 `1a2bb90`，2026-12-27，by Antigravity）：** `FeedNetizenService` 僅存寫 KV `feed_netizens:{character_id}`（滾動 40 篇）與 `feed_netizen_settings:{character_id}`（預設關閉），與 `feed_comments`／`memory_items` 嚴格隔離；`FeedComposerService._publish` 以 fail-soft hook 觸發，依 `world_awareness_enabled` 自動切換現代網民或異世界傳聞語境。

**必跑測試：** `tests/unit/test_feed_composer_service.py`（55）、
`test_llm_feed_composer_parse_robustness.py`（9）、`test_llm_feed_composer_video.py`（18）、
`test_feed_output_quality_gate.py`、`test_feed_routes.py`。

---

## 9. 對話檢查點與記憶整合

**層：** `application` + `infrastructure`

**檔案：**
- `application/services/dialogue_checkpoint/`（含 `updater.py`）
- `infrastructure/post_turn/llm_processor.py` — `LLMPostTurnProcessor` :101，`process()` :124
- `domain/entities/memory_item.py`
- `application/services/material_digest_precompute.py`

**重要結構事實：** `LLMPostTurnProcessor` 是**純 LLM→DTO 適配器**，
**不做持久化、不呼叫 repository**。副作用全部在上一層的
`ChatService._do_post_turn`（`chat_service.py:7379`，呼叫點 :7521），
那裡才跑 `ScheduleService`、`StoryArcService`、`GoalService`、
`MemoryRepositoryPort`。

**互動熱度截斷、里程碑迴圈與記憶近因權重（查證於 7f4a64f，2026-12-19，by Antigravity）：** `PF-25`（`InteractionStrengthCalculator` 改查 `MessageRow`、`RelationshipMilestoneService._latest_band` 掃描含 `band:` tag 之列）已於 Phase 1 修正；`PF-27`（`_MEMORY_PROMPT_TOP_K` 擴至 `10`＝原 8 格語意贏家＋`rank_hybrid` `reserved_recent_slots=2` 近 24h 高顯著度保底）已於 Phase 3 修正（見 [flows/chat-turn.md](flows/chat-turn.md)）。

**起始關係種子寫入邊界與 Dream 管線（查證於 a3f98f8，2026-12-19，by Antigravity）：** `character_operator_relationship_seeds` 目前僅於創角（`CharacterService._save_initial_relationship_seed`）、UI 手動編輯（`initial_relationship.py::update_initial_relationship`）與稱呼改名（`RelationshipNamesService`／`TurnUndo` `address_preference`，僅改稱呼欄）寫入；`PersonaDreamService._run_consolidation_inner` 末尾各階段（Milestone → SelfReflection → DispositionDrift → BehavioralPattern → AddressPreference → `RelationshipCoherenceService`）均不回寫該表，且 `RelationshipCoherenceService` 嚴守不改動 `confirmed_by_user` 種子。`render_initial_relationship_seed_lines` 輸出的 `initial_relationship` 區段位於 `sections/order.py` volatile 區（`memory` 與 `relationship_anchor` 之間），不影響前綴快取。

**分離演進中目前關係現況（查證於 I-44，2026-12-19，by Antigravity）：** 新增獨立資料表 `character_operator_relationship_states`（`CharacterOperatorRelationshipStateRow`，migration `r3l4ev0l10066`）專責存放自動演進或手動維護的目前關係現況，而 `character_operator_relationship_seeds` 永久保留不可變相遇起點與玩家授權邊界（`schedule_involvement_policy`、`proactive_permission`、`proactive_cadence_hint`）。`RelationshipEvolutionService` 掛載為 `PersonaDreamService._run_consolidation_inner` 尾段（`RelationshipCoherenceService` 之後，fail-soft；預設 48h 冷卻＋≥15 則新訊息＋成熟舊角首次 bootstrap，`manual_lock=true` 跳過）；UI／API 透過 `api/routes/relationship_state.py` 提供查詢、手動編輯／鎖定／重設與立即重新推演；6 個消費端改經 `render_relationship_context_lines`／`render_arc_planner_relationship_lines` 在既有 volatile `initial_relationship` 區段分層渲染（「目前關係現況」→「最初相遇起點」→「玩家設定的互動邊界」），`current_state` 為空時輸出與舊函式位元組完全相同。

**`post_turn` 記憶防重記與去重盲點（查證於 0b201b4，2026-12-19，by Antigravity）：** `ChatService._do_post_turn` 寫入 `memory_items` 前僅呼叫 `deduplicator.py::deduplicate` 做字元 bigram Jaccard 相似度比對；當 `post_turn` 把前幾輪或剛才主動訊息重提的舊互動換句話重述時會繞過去重，甚至佔滿 Phase 3 近 24h 高顯著度保底槽位。`data/prompts/post_turn/processor.txt` 因此明確加入「只記本輪新事，禁止重寫前情舊互動」，並將「純假設（`<= 0.35`）」、「真實互動中的可愛打趣（`（開玩笑／打趣）`、`salience 0.40–0.55`、`audience="private"`，不擠佔 `>= 0.70` 24h 保底）」與「玩笑語氣夾帶的生活事實（白話記錄、`salience 0.55–0.65`）」分級處理（`F-33`）。

**混合詞法檢索、證據守衛與 NSFW 隔離收藏釘選（`I-51`／`F-45`，查證於 `8515475`，2026-12-27，by Antigravity）：** `ChatService._embed_query` 已加上 `2.5s` 逾時（發 `memory.query_embed_timeout`）與 64 筆 / 120s TTL `OrderedDict` 快取；`_select_memories` 合併有界近 120 筆池至 `rank_hybrid(..., query_text=..., lexical_weight=0.12)`（保留 `F-31` 近 24h 保底），無向量／逾時改走 `rank_lexical_fallback`（`0.45 * lex + 0.35 * salience + 0.20 * recency`）。`llm_processor.py::_verify_hard_fact_evidence` 對 `fact_type == "hard_fact"` 或帶 `evidence_quote` 者檢核當輪原文，未通過壓至 `salience <= 0.45` 並發 `memory.evidence_unverified`。`pinned_memory_store.py` 透過 `app_runtime_settings` 存每角最多 3 則 / 200 字收藏摘錄並寫死 `content_mode`；`ChatService._load_pinned_memory_lines` 要求 `content_tolerance` 與 `routing_content_tolerance` **皆為** `"community"` 才放行 `nsfw` 摘錄。

**不可違反：**
- `content_mode` 不可由內容掃描回填（見 `invariants.md` §A）。
- `safe_summary` 在背景產生，回合不得阻塞。
- 記憶的 `player_knowledge` 在寫入站設定一次，之後不得猜測；`""` 保持 `""`。
- prompt material digest 攜帶產生時的 tolerance，讀取端拒絕在不同 tolerance 下渲染。

**必跑測試：** `tests/unit/dialogue_checkpoint/`（`test_llm_merger.py`、
`test_merge_concurrency.py`、`test_post_turn_hook.py`、
`test_prepare_prompt_dialogue_context.py`、`test_mirrored_window_agreement.py`）、
`tests/unit/test_post_turn_processor.py`、`test_material_digest_precompute.py`、
`test_prompt_material_digests_migration.py`。
eval：`tests/evals/fixtures/nsfw_born_safe_memory_continuity_01.yaml`。

---

## 10. 診斷匯出與可觀測性

**層：** `api` + `infrastructure/observability`

**檔案：**
- `api/routes/observability.py`（90 天內 **16 次，單檔最熱**）
- `infrastructure/observability/` — `diagnostic_buffer.py`、`persistent_diagnostics.py`、
  `diagnostic_export_sources.py`
- 前端：`frontend/src/pages/admin/ObservabilityAdminPage.vue`、
  `frontend/src/utils/api/observability.ts`

**注意：** 不存在 `application/services/observability.py`。這條路徑就是 route +
infrastructure，沒有 application 服務層。找錯地方會浪費時間。

**不可違反：**
- 診斷匯出預設不含 prompt 與訊息本文，除非明確開啟 `include_prompt` /
  `include_messages`。
- 背景任務 payload 不得帶 prompt、token 或聊天內容。
- 診斷 bundle 視為敏感資料，不得寫進 `UPDATE_PROGRESS_LOG.md` 或任何已提交文件。

**必跑測試：** `tests/unit/test_observability_routes.py`（17）、
`test_diagnostic_buffer.py`、`test_diagnostic_export_sources.py`、
`test_persistent_diagnostics.py`、`test_observability_subsystem_health_metrics.py`、
`test_execution_mode_metrics.py`、`test_metered_trace_correlation.py`。

相關參考：`DIAGNOSTIC_COMPLETENESS_IMPLEMENTATION_REFERENCE.md`。

---

## 11. Schema 變更與 migration

**層：** `infrastructure/persistence`

**檔案：**
- `infrastructure/persistence/models.py`（4,104 行，90 天內 11 次）
- `alembic/versions/`

**不可違反：**
- 禁止併發執行 Alembic；migration 只跑一次、在受控環境。
- 生產 migration 前必須讀 OVHcloud runbook、確認服務狀態、取得明確同意、
  建立並驗證 PostgreSQL custom-format 備份（`AGENTS.md`）。
- 新增 unique constraint 前先確認既有資料不會違反。

**測試現況 — 這是缺口：** `models.py` **沒有任何專屬測試檔**。它只被間接涵蓋：
`tests/conftest.py:28` 用 `Base` 建 schema，約 10 個 integration test 直接 import
個別 row class。**改 model 沒有直接的測試要更新**，安全網只有 migration 測試與
PG integration suite。

**必跑：** 相關的 `test_*_repository.py`、`test_*_migration.py`，以及
`tests/integration/` 中對應的 PG 測試。改動 schema 前後都要跑。

---

## 12. 服務接線與 DI 註冊

**層：** `bootstrap`

**檔案：**
- `bootstrap/container.py`（**7,112 行**，90 天內 14 次）
  - `ServiceContainer` :1103
  - `build_container(settings)` :2696
  - 36 個 `_build_*` 輔助函式
- `bootstrap/settings.py`（2,610 行）
- `api/app.py`（90 天內 13 次）— 路由註冊集中在 :756–865

**不可違反：**
- 新服務要加進 `ServiceContainer` 的欄位與 `build_container` 的組裝，
  否則 `getattr(container, "...", None)` 會拿到 `None` 並在 route 層變成 503。
- `CONFIG_ENCRYPTION_KEY` 必須跨部署穩定。
- 路由註冊集中在一處，不要在別的檔案 decorator-time 加入。

**測試現況：** 沒有專屬測試。改 container 之後跑全套 unit suite；
任何 `Depends(get_container)` 相關的 route 測試都會暴露漏接。

---

## 13. 創作專區（短篇小說／分歧劇場／劇情弧場景）（查證於 `1736f24`，2026-12-19，by Antigravity）

**層：** `application` + `data/prompts/{fusion,branching,story}/`

**既有管線與檔案（`I-46`／`F-35` 已實作，2026-12-19，by Antigravity）：**
- 短篇小說（Fusion Story）：`fusion_character_brief.py::FusionCharacterBriefBuilder` → `fusion_story_planner`（`data/prompts/fusion/planner.txt`）→ `fusion_story_writer.py::FusionStoryWriter`（`fusion/writer.txt`，接入 `FICTION_PROSE_LINES`＋文風區塊＋`studio_sampling`）→ `fusion_story_service.py::FusionStoryService._stage_polish`（Critic-first 迴圈，上限 `_MAX_POLISH_ROUNDS = 3`，已修正過時註解）→ `fusion_story_critic.py::FusionStoryCritic`（`fusion/critic.txt`，接入 `voice_summary()`、`fiction_evidence.py` 確定性統計與 AI 腔審稿維度）↔ `fusion_story_polisher.py::FusionStoryPolisher`（`fusion/polisher_whole.txt` / `polisher_spot.txt`，spot 視窗 `_SPOT_CONTEXT_RADIUS = 1`，接入聲線指紋、精簡去 AI 腔、文風區塊與 `studio_sampling`）。
- 分歧劇場（Branching Drama）：`FusionCharacterBriefBuilder.build_persona_only`（**跳過記憶庫，隔離聊天歷史**）→ `branching/planner_root.txt` / `planner_children.txt` → `branching_drama_director.py::_build_narrate_prompt`（接入 `FICTION_PROSE_LINES`＋文風區塊＋`studio_sampling`）→ `branching_drama_critic.py::BranchingDramaCritic`（`branching/critic.txt`，單輪，接入聲線指紋、`fiction_evidence.py` 與 AI 腔審稿維度）→ `branching_drama_polisher.py::BranchingDramaPolisher`（`branching/polisher.txt`，整段重寫，接入精簡去 AI 腔、文風區塊與 `studio_sampling`）。玩家即時互動回合走 `branching_drama_director.py::_build_scene_response_prompt`（已補入精簡去 AI 腔與文風區塊；仍**無 Critic／Polisher 複審且不套用 `studio_sampling`**）。
- 劇情弧場景（Story Arc）：`data/prompts/story/beat_scene_writer.txt`、`expander_scene.txt`（已補入 15–25 字俐落短中句、壓低 `……` 與防 AI 腔紀律，保留絕對日期規則）。
- 文風與採樣（全案零 migration）：`infrastructure/prompt/studio_writing_style.py::StudioWritingStyle`（預設 `web_novel` 明快網文節奏，支援自訂指引與 Few-Shot 樣本）＋ `application/services/studio_writing_style_store.py`（重用 `app_runtime_settings` `studio_style:` 隔離前綴存個人預設與個別作品鎖定快照，`GET/PUT /api/v1/studio/writing-style`）；管理端獨立保守採樣 `site.studio_sampling`（`StudioSamplingRuntimeConfig`、`SITE_SETTINGS_HOT_GROUPS`）經 `infrastructure/prompt/studio_sampling.py::generate_with_studio_sampling` 僅套用散文寫作／潤稿路徑。

**NSFW 路由與本地單槽執行現況（查證於 `1d1027b`，2026-12-25，by Antigravity）：**
- **LLM 路由不吃 NSFW mode**：`active_llm_provider.py::_read_nsfw_target` 在 `character is None` 時一律回 `None`。創作專區全部 8 個 LLM 執行器（`FusionStoryPlanner`／`Writer`／`Critic`／`Polisher`、`BranchingDramaPlanner`／`Director`／`Critic`／`Polisher`）呼叫 `ModelResolver.generate()` 或 `studio_sampling.py::generate_with_studio_sampling()` 時**皆未傳入 `character`**，因此即使開啟全域 NSFW mode，所有創作文字生成仍走正常路由；唯獨 `BranchingDramaService._generate_node_image` 傳入 `character=ctx.characters[0]`，所以生圖會跟隨 NSFW 圖片設定（形成「圖切 NSFW／停圖、文留正常路由」的不一致）。
- **執行位置與鎖**：`FusionStoryService` 與 `BranchingDramaService` 均在 `app` API 進程內以 `asyncio.create_task` 執行，僅以 per-target `StudioExecutionLease`（TTL 120s，防多副本重跑同一作品）保護，**未接入 `NsfwLocalExecutionGate`**，故與聊天前台或多個創作任務間無跨任務單槽排隊。
- **短篇小說（Fusion Story）呼叫與逾時瓶頸**：`plan`（預設 8 幕／6,400 字）＋ `write_all`（串行 8 幕，每幕完即寫 DB checkpoint）＋ `_stage_polish`（Critic-first 最多 3 輪；進 `polish_whole` 會要求單次輸出 6,400–10,000+ 字全文，在非串流 `read=300s` 下極易超時／截斷；進 `polish_spot` 每輪最多 10 段逐一重寫，全流程可達 10–42 次長文本 LLM 呼叫）。
- **分歧劇場（Branching Drama）並發與預抓瓶頸**：建立時 `_generate_layer` 以 `_OUTLINE_CONCURRENCY = 5` 用 `asyncio.gather` 並發打 5 筆 LLM（預抓 `OUTLINE_PREFETCH_DEPTH = 2` 層），並串行預生 `IMAGE_PREFETCH_DEPTH = 2` 層共 4 張場景圖（與本地 LLM 共用 VRAM 易打架）；玩家每次選分支須串行等待 `narrate` → `critic` → `polisher`（3 次阻塞呼叫）並立刻在背景 `_spawn(_run_prefetch)` 預抓往下 2 層子樹大綱與圖片，與 `respond_in_scene`／`classify` 互搶單槽本地模型。

**`I-49` 上線後之自架生圖、優先權 scope 與租約心跳查證（查證於 `fcb7f7d`，2026-12-26，by Antigravity）：**
- **自架場景圖繞過 `ActiveImageProviderPort`**：`container.py::_build_scene_image_port` 目前僅在 `settings.cloud.active=True` 時接線 `ActiveProviderSceneImageAdapter`；自架模式（含 OVHcloud 正式機 `settings.cloud.active=False`）僅檢查舊 `settings.comfyui.enabled` → `ComfySceneImageAdapter`，而後者忽略 `character`、`nsfw_mode_target.image_profile_id` 與後台圖片 profile（也未經 `GatedImageProvider`）。
- **`BranchingDramaService` 優先權 scope**：`I-49` 已於建立／prefetch 掛上 `P3_STUDIO_BATCH`、`interact_session`／`advance_session` 掛上 `P0_INTERACTIVE_CHAT`、`_redraw_node_image` 掛上 `P1_INTERACTIVE_MEDIA`；唯獨 `start_session` 尚未進入 `resource_priority_scope`（目前落回預設 `P4_BACKGROUND_MAINTENANCE`）。
- **`StudioLeaseSession` 心跳行為**：`studio_execution_lease.py::StudioLeaseSession` 開啟期間已具備背景心跳續期（每 `ttl / 3`＝預設 `40s`，`max_lifetime=None`），長幕生成不會無故掉租約。

**創作專區 NSFW 與單槽本地排程實作（`I-48`／`F-41`，含 v2.1 與 v3 PO18 重構，查證於 2026-12-26，by Antigravity）：**
- **作品級 NSFW 快照與 TTL 隔離**：`studio_nsfw_store.py::StudioNsfwConfig` 重用 `app_runtime_settings`（`studio_nsfw:fusion:{id}`、`studio_nsfw:drama:{id}`，零 migration），建立前同步檢核（雲端鎖定 403、未配置目標 400）；建立後走 `configured_target`（不受聊天 30 分鐘 TTL 影響），`normal` 作品維持不吃全域 NSFW 路由。
- **8 執行器全本地 NSFW 路由、五幕 PO18 專屬範本與預設採樣（v2.1 + v3）**：全部 8 個創作執行器接通 `character`／`content_tolerance`／`nsfw_target` runtime overrides（`studio_sampling.py::generate_with_studio_model`，`max_tokens >= 2048` 地板；正文優先 `nsfw_target.sampling`，未填時套用 `STUDIO_NSFW_DEFAULT_SAMPLING` 防重複預設）；v2.1 起 `resolve_studio_execution_plan` 對 NSFW 作品一律固定 `planner_mode = "local"`（相容既有 `"hybrid"` 快照），前端移除玩家端執行模式切換；v3 新增獨立五幕 PO18 範本 `fusion/nsfw_planner.txt`（4–6 幕、預設 5 幕、禁無關水日常換場與報時）與 `fusion/nsfw_writer.txt`（直白露骨不淡出、禁推拿說明書／報時／AI 毒瘤句／水對白／偽文青／英文），並同步升級 3 份 addon 與 `prose_naturalness.py::render_fiction_prose_block(..., nsfw=True)`。
- **自架生圖與 `start_session` `P0` 修正**：`container.py::_build_scene_image_port` 在 `ActiveImageProvider.has_registered_profiles()` 為真時接通 `ActiveProviderSceneImageAdapter`；作品級 `content_mode="nsfw"` 讀取 `configured_target`，`image_profile_id=None` 時預生圖靜默跳過、手動重繪回 `SceneImageUnavailable`（絕不 fallback）。`BranchingDramaService.start_session` 已補掛 `P0_INTERACTIVE_CHAT`。
- **單槽自適應調度與包裝鏈透傳（v2.1）**：`resolve_studio_execution_plan` 依 `is_single_slot or (nsfw and local_friendly)` 判斷（`normal` 作品切到本地單槽亦適用）——短篇小說自動建立改直出（0 輪潤稿）、手動潤飾限 1 輪 `spot_only`；分歧劇場降為 `_OUTLINE_CONCURRENCY=1`、`initial_outline_depth=1`（`initial_node_target` 同步）、`outline_prefetch_depth=1`、開局與推進跳過同步 `_review_and_polish`。`MeteredChatModel` 與 `ScriptNormalizingChatModel` 補齊 `is_single_slot`、`resource_slot_policy`、`with_*_overrides` 透傳；`OpenAICompatibleChatModel` 在 `max_concurrency=1` 且未停用串流時以 `stream_collect_for_generate` 經 SSE 收集 `generate()` 以避開 Cloudflare 100s `524`。
- **SFW／NSFW 獨立文風與雲端／本地分層（`I-50`／`F-42`，查證於 2026-12-26，by Antigravity）**：`studio_writing_style_store.py` 拆分 `studio_style:default:{uid}`（SFW，新增 `jinjiang_portrait`／`literary_sensual`）與 `studio_style:nsfw_default:{uid}`（NSFW，新增 `po18_intense`／`po18_sweet`／`po18_dark_tension` ＋ `StudioNsfwStyleOptions` 3 開關），API `GET/PUT /api/v1/studio/writing-style?mode=sfw|nsfw`（預設 `sfw`）；`StudioExecutionPlan.model_tier` 自動分流 `cloud`／`local` 渲染深度；聊天 SFW `stage` 預設附 `chat/stage_aesthetic_hint.txt`（`messaging` 位元組不變），聊天 NSFW `stage` 依 `nsfw_local_friendly` 分流 `nsfw_intimacy_stage.txt`／`nsfw_intimacy_stage_local.txt`，故事起幕 `llm_scene_opener.py` 補 2 行輕量美型提示。
- **雲端／多槽防截斷自動續寫（`I-54`／`F-43`，查證於 `85adbf5`，2026-12-27，by Antigravity）**：`studio_sampling.py` 提供 `auto_continue_on_truncation`（遇 `length`/`max_tokens` 或未閉合 code fence 補發最多 1 次續寫，經 `stitch_continuation` 接合），僅在 `fusion_story_writer.py` 與 `branching_drama_director.py` 散文呼叫開啟，且於 `is_single_slot=True` 或 `nsfw_target.local_friendly=True` 時自動停用。

**按行選段配圖 Paintbox（`I-56`／`F-49`，查證於 `784d201`，2026-12-27，by Antigravity）：** `paintbox_store.py` 採 KV `paintbox:{scope}:{target_id}`（`scope` ∈ `{"fusion","drama"}`，單錨點上限 5 版、單作品上限 40 張，`excerpt_hash` 偵測原文過期）；`paintbox_service.py::PaintboxService` 以 `ModelResolver.generate`（NSFW 作品強帶 `content_tolerance="community"` 與 `character=characters[0]`）提煉提示詞，排入單作品串行佇列（`concurrency=1`，單張 `P1`／批次 `P3`），並對 `image_profile_id=None` 執行 NSFW fail-closed 硬拒絕。路由為 `api/routes/paintbox.py` 7 支受保護端點（角色擁有權驗證＋圖片 MIME 白名單與 `nosniff`），物件存於 `ObjectStoragePort` 並於刪版／淘汰時同步清除。

**不可違反：**
- `BranchingDrama` 必須維持 `build_persona_only` 隔離聊天記憶（`voice_summary()` 亦僅含人設欄位）。
- `fusion/critic.txt` 與 `branching/critic.txt` 必修項 #7–9（結構外露／語言不符／可見截斷）必須保留 `severity = 2`。
- `site.studio_sampling` 嚴禁套用於任何 JSON 結構化呼叫（`planner`、`critic`、`classify`、`respond_in_scene`）。

---

## 附註：前端聊天面板與 i18n

`frontend/src/components/ChatPanel.vue`（90 天內 11 次）與三個 locale bundle
（各 19 次，全專案最高）。結構單純、沒有專屬測試。改動時注意：

- i18n 三個語系必須同步新增 key，否則 `vue-i18n` 會回退到 key 字串。
- 專案沒有前端測試套件；驗證方式是 `npm run build` 加手動確認。

---

## 選題依據的說明

本頁以最近 90 天（2026-08-23 ~ 2026-11-21）的 commit 熱度選題。熱度只決定
**收了哪些列**，不寫進列內容。未被收錄但可能重要的區域（冷門但危險）：

- `contracts/` 那 4 個反向 import `application` 的檔案（見 `layers.md`）
- `scripts/check_clock_guard.py` 的失效（見 `invariants.md` §E）
- Telegram polling 的全域單一擁有者只存在於文件（見 `invariants.md` §H）

這三項本身就是 atlas 這次盤點出來的缺陷，已記入對應頁面的「已知缺口」。
