# Yuralume Ideas Backlog — Archive

**This file is read-only history**, split out from `IDEAS_BACKLOG.md` on
2026-12-13 so the live backlog stays focused on active `idea` / `in-progress`
items.

- For active ideas and `Next ID`, read `IDEAS_BACKLOG.md`.
- Never reuse any ID listed here (`I-05`, `I-07`, `I-09`, `I-15`, `I-17`,
  `I-18`, `I-19`, `I-21`, `I-22`, `I-26`, `I-30`, `I-31`, `I-34`, `I-35`,
  `I-36`, `I-37`, `I-39`, `I-40`, `I-42`, `I-43`, `I-44`, `I-47`, `I-48`,
  `I-49`, `I-50`, `I-51`, `I-52`, `I-53`, `I-54`, `I-55`, `I-58`).

## Archived Items

| ID | Idea | Area | Status | Priority | Ref | Updated |
|---|---|---|---|---|---|---|
| I-05 | Character can proactively talk during co-presence (同場); player must receive a notification | Co-presence / Notifications | done | 8 | `COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md` | 2026-12-27 |
| I-07 | Primary/secondary API rotation: fail over to another API on error, optional per feature | Providers | done | 2 | `PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md` | 2026-12-27 |
| I-09 | Improve character context memory in Telegram chats | Telegram / Memory | done (core) | 1 | `GENDER_AND_ADDRESS_SEPARATION_IMPLEMENTATION_REFERENCE.md`, `PLAYER_IDENTITY_AND_SETTINGS_PLACEMENT_REFERENCE.md` | 2026-10-24 |
| I-15 | Session/scene boundaries inside one continuous chat thread (場次) | Memory / Telegram | merged → I-20 | - | - | 2026-11-22 |
| I-18 | Investigate why chat lacks date/time awareness (weekday, upcoming holidays) | Chat / Prompt | done (folded into I-35 Phase 1) | - | `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` | 2026-12-13 |
| I-19 | Scheduled promise messages still fire during an active co-presence chat, breaking immersion | Co-presence / Scheduling | done | - | `PROMISE_DURING_CONVERSATION_REFERENCE.md` | 2026-12-27 |
| I-21 | Schedule slot changes override an ongoing interaction: shared co-presence activity forgotten, or active conversation abruptly ended ("busy, talk later") | Co-presence / Chat / Schedule | done | - | `ONGOING_INTERACTION_HOLD_REFERENCE.md`, `ONGOING_INTERACTION_WRITEBACK_REFERENCE.md`, `COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md` | 2026-12-27 |
| I-26 | Hypothetical topics drift into being treated as fact within two turns | Chat / Prompt / Memory | done (folded into I-35 Phase 1) | - | `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` | 2026-12-13 |
| I-30 | NSFW mode has no content-direction prompt: output stays restrained because the system prompt never learns the mode is on | NSFW / Prompt | done | - | `NSFW_INTIMACY_DIRECTION_REFERENCE.md` | 2026-11-21 |
| I-31 | NSFW mode reroutes every feature to the target, including structural tasks that do not need the transcript; give those a carve-out back to normal routing | NSFW / Routing | done | - | `NSFW_ROUTING_CARVE_OUT_REFERENCE.md` | 2026-11-22 |
| I-34 | Integrate Vertex AI as a multi-capability provider (LLM chat, image generation, video generation) | Providers / LLM / Media | parked | - | `VERTEX_AI_PROVIDER_IMPLEMENTATION_REFERENCE.md` | 2026-12-03 |
| I-35 | Strengthen lifelikeness, companionship, and de-AI-ness with focus on logical coherence (cross-turn continuity, alignment with prior chats/schedules, holidays, live weather, and recent news) | Chat / Prompt / Memory / Context | done | - | `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`, `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md` | 2026-12-13 |
| I-36 | Extend the existing per-character `world_awareness_enabled` real-world-perception gate (currently news-only) to also cover calendar/holiday and weather context, so isekai/fantasy characters are not told real-world weather or public holidays | Chat / Prompt / Character | done | - | `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md` | 2026-12-12 |
| I-37 | Review whether the chat prompt's overall batching/structure/composition still achieves its intended purpose, given how many sections `I-35`/`I-36` are adding/touching this session | Chat / Prompt / Architecture | done | - | `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md` | 2026-12-13 |
| I-39 | Sync/display Telegram & WhatsApp messages in Web chat UI (unified cross-channel view so jumping between Telegram and Web does not lose visible history) | Web / Messaging / Chat | done | 2 | `WEB_UNIFIED_CHANNEL_HISTORY_REFERENCE.md` | 2026-12-13 |
| I-40 | Dedicated Telegram/WhatsApp channel for co-presence (同場), separate from regular messaging bot, for stability and native push notifications instead of relying on Web chat | Co-presence / Messaging | done | 3 | `DEDICATED_COPRESENCE_CHANNEL_REFERENCE.md` | 2026-12-13 |
| I-42 | Fix repetitive sentence structure & cadence ("重覆語感"): characters vary topics/words yet repeat the same syntactic templates and rhythm | Chat / Prompt / Quality | done (via I-35 Phase 2A) | 1 | `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` | 2026-12-13 |
| I-43 | Image generation resilience & retry/fallback for LumeGram (and image providers): transient 5xx/504 timeouts drop feed post images to text-only with no retry | Media / Feed / Providers | done (folded into I-07) | - | `PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md` | 2026-12-27 |
| I-44 | Separate immutable relationship origin (e.g. started as online friends) from evolving current relationship state (auto-updated by dream/milestones with manual override) | Relationship / Character | done | 1 | `RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE.md` | 2026-12-19 |
| I-47 | NSFW mode optimization: female-oriented proactive pacing without OOC, stage/messaging split, template customization, interference suppression, dedicated sampling, PF-08 summary retry, optional Telegram toggle | NSFW / Prompt / LLM / Messaging | done | - | `NSFW_MODE_OPTIMIZATION_REFERENCE.md` | 2026-12-27 |
| I-48 | Creator Studio (Fusion Story & Branching Drama) NSFW mode support & single-slot local model rescheduling (hybrid + standalone local-only) | Studio / NSFW / LLM / Scheduling | done | - | `STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md` | 2026-12-27 |
| I-49 | Unified provider-scoped resource slot gate (P0–P4 cross-process scheduling) and connector/coordinator/worker schedule consolidation for local models | Infrastructure / Scheduling / LLM / Media | done | 1 | `UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md` | 2026-12-27 |
| I-50 | ChocoChip 1.5 (`mio的生巧克力v1.0`) writing aesthetics fusion across 2×2 matrix (Cloud/Local × SFW/NSFW): separate SFW/NSFW Studio writing styles (2 new SFW presets, 3 PO18 NSFW presets + 3 toggles), auto Cloud/Local tiering, default lightweight SFW stage aesthetics, and Cloud/Local NSFW stage split | Studio / Chat / Prompt / NSFW / Frontend | done | - | `CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md` | 2026-12-27 |
| I-51 | Memory retrieval & factual reliability upgrade: Chinese bigram lexical + vector RRF hybrid recall with timeout fallback, verbatim-evidence guard on extracted facts, source-hash invalidation on edit/undo, and manual favorite excerpt pinning | Memory / Search / Quality | done | - | `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md` | 2026-12-27 |
| I-52 | Per-character Author's Note (depth-injected) & lightweight player reply-preference toggles (e.g., no godmoding, more dialogue/less narration, shorter replies, higher proactivity, listen-first) without editing full prompts | Chat / Prompt / UX | done | - | `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md` | 2026-12-27 |
| I-53 | Last-turn reply regeneration variants (Swipe) with non-destructive preview commit and synced post-turn/memory invalidation (WebUI Swipe + third-party `/retry`) | Chat / UX | parked | - | `docs/archive/REPLY_SWIPE_REGENERATION_I53_REFERENCE.md` | 2026-12-27 |
| I-54 | Cross-provider model parameter compatibility matrix (Claude single-sampler, OpenAI reasoning `max_completion_tokens`, DeepSeek thinking rules, SSE `include_usage` graceful fallback) & auto-continuation on truncated long replies | Providers / LLM / Studio | done | - | `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md` | 2026-12-27 |
| I-55 | In-chat interactive community note card (Xiaohongshu/forum-style shared post with intent router, threaded NPC comments players can reply to, and discussion transcript feedback into main chat) | Chat / Social / Immersion | done | - | `IN_CHAT_COMMUNITY_NOTE_I55_REFERENCE.md` | 2026-12-27 |
| I-58 | LumeGram AI netizen/passerby comments under the character's own `FeedPost` entries with optional character replies and interactive player-to-netizen threads (strictly isolated from `feed_comments` & `memory_items`) | LumeGram / Social / Immersion | done | - | `LUMEGRAM_NPC_NETIZEN_COMMENTS_I58_REFERENCE.md` | 2026-12-27 |

Retired IDs (never included as standalone table rows after merge, never reuse):
- `I-17` — merged into `I-10` on 2026-10-24.
- `I-22` — merged into `I-21` on 2026-10-27.

## Archived Idea Notes

### I-05 同場時角色主動對話

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 結論：已於 `9533e74`（`F-37`，zero DB migration）部署驗證：同場閒置 15m–2h 主動訊息優先路由至外部同場通道（無則回退 WebUI），並於 `ChannelBindingsPanel.vue` 提供 `🔔/🔕` 開關。
- 參考：[COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md](../../COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md)。

### I-19 同場聊天時排程訊息照發，打斷臨場感

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 結論：已於 2026-11-22 部署驗證：對話中到期約定改為自然融入回覆，不再於熱聊中重複發送推播打斷臨場感。
- 參考：[PROMISE_DURING_CONVERSATION_REFERENCE.md](../../PROMISE_DURING_CONVERSATION_REFERENCE.md)。

### I-21 行程切換凌駕正在進行的互動

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 結論：第一期（`2aa978a`）、第二期（`a37af30` / `53ab447`）及同場寫回補強（`9533e74`）皆已部署驗證：互動中不硬切行程、同場共同活動寫回行程（並保留 `operator_wish` 護欄）。
- 參考：[ONGOING_INTERACTION_HOLD_REFERENCE.md](../../ONGOING_INTERACTION_HOLD_REFERENCE.md)、[ONGOING_INTERACTION_WRITEBACK_REFERENCE.md](../../ONGOING_INTERACTION_WRITEBACK_REFERENCE.md)、[COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md](../../COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md)。

### I-07 主副 API 輪換

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 結論：已完成 `F-46`（`51efc07`，zero DB migration）及後續管理介面即時模型抓取（`c385468`）與重啟不清空 `model_id` 修復（`3191f7d`）：支援首字 timeout 上限（雲端 25s／本地 90s）、熔斷器（`N=2/60s`）、主副 LLM failover、`nsfw_chain` fail-closed 與 SFW 生圖備援（併入並結案 `I-43`）。
- 參考：[PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md](../../PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md)。

### I-43 生圖穩定性與 LumeGram 掉圖優化（5xx／504 重試與備援）

- Status: `done (folded into I-07)`（2026-12-27 owner 驗收結案，by Antigravity）。
- 結論：已併入 `I-07`（`F-46`，`51efc07`）的 SFW 生圖備援機制，暫時性 5xx／504／逾時不再直接無備援降級為純文字。
- 參考：[PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md](../../PROVIDER_FAILOVER_ROTATION_I07_REFERENCE.md)。

### I-51 記憶檢索與事實可靠性升級（詞法＋向量 RRF、逐字證據校驗與摘錄收藏）

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 來源：參考 `mios-room`（`LongMemory.kt`、`LongMemoryRunner.kt`）。
- 結論：已完成 `F-45`（`8515475` / `1b754ee`，zero DB migration）：中文 2-gram TF-IDF 詞法＋向量餘弦 RRF 混合檢索與逾時降級、高價值事實逐字證據校驗、編輯／撤回來源雜湊失效、與玩家手動收藏摘錄釘選（含 NSFW 雙重排除護欄）。
- 參考：[TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](../../TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md)。

### I-52 角色級「作者註（Author's Note）」深度注入與玩家輕量回覆偏好開關

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 來源：參考 `mios-room`（`WorkshopDraft.kt::ReplyPreference`、`PromptEngine.kt` `depth_prompt`）。
- 結論：已完成 `F-44`（`deef864` / `1b754ee`，zero DB migration）及 `PresenceFrame.surface` 熱修復（`1b71056`）：角色級輕量回覆偏好開關與作者註尾端注入（不破壞 `stable_prefix` KV-cache）。
- 參考：[TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](../../TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md)。

### I-53 末輪回覆多版本重生成與左右切換（Swipe / Variants）

- Status: `parked`（2026-12-27 owner 評估風險高於收益決定擱置，by Antigravity）。
- 來源：參考 `mios-room`（`Models.kt::withGeneratedVariant`/`steppedVariant`、`ReviewActions.kt`）。
- 擱置原因：主力互動在 Telegram／WhatsApp，多條重骰氣泡與延遲提交／靜置定案規則增加使用負擔，且 `TurnUndoService`（20 步）不涵蓋明天以後的跨日 `DailySchedule`、`deferred_intents` 與已產生的 `uploads/` 圖片／外部已發訊息。
- 存檔內容：[REPLY_SWIPE_REGENERATION_I53_REFERENCE.md](REPLY_SWIPE_REGENERATION_I53_REFERENCE.md) 已完整保留修正後的非破壞式 `/retry`＋`/pick N` 設計、靜置／主動發訊／LumeGram 自動 Flush 閉環方案，以及重開前必補的 4 項漏洞盤點清單。

### I-54 跨模型家族參數相容護欄與長回覆防截斷自動續寫

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 來源：參考 `mios-room`（`GenerationControls.kt`、`AiClient.kt` `twintail`）。
- 結論：已完成 `F-43`（`85adbf5` / `1b754ee`，zero DB migration）：模型家族參數相容矩陣、`include_usage` 自動降級、首字前過載單次重試，與長回覆防截斷自動續寫。
- 參考：[TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](../../TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md)。

### I-55 聊中互動社群貼文卡片（共看貼文與樓中樓討論）

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 來源：參考 `mios-room`（`CommunityIntent.kt`、`CommunityNote.kt`）。
- 結論：已完成 `F-48`（`41eda61`，zero DB migration）及 Telegram 派送熱修復（`3191f7d`）：LLM 意圖分流＋`⋯` 手動觸發、KV 滾動 30 篇、`<share_note>` 剝離、樓中樓回覆、500 字虛構回饋與 Telegram 純文字降級。
- 參考：[IN_CHAT_COMMUNITY_NOTE_I55_REFERENCE.md](../../IN_CHAT_COMMUNITY_NOTE_I55_REFERENCE.md)。

### I-58 LumeGram AI 路人網民留言與樓中樓互動

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 結論：已完成 `F-47`（`1a2bb90`，zero DB migration）：KV `feed_netizens:{character_id}` 滾動 40 篇，與 `feed_comments`／`memory_items` 嚴格隔離，支援路人圍觀留言與樓中樓互動。
- 參考：[LUMEGRAM_NPC_NETIZEN_COMMENTS_I58_REFERENCE.md](../../LUMEGRAM_NPC_NETIZEN_COMMENTS_I58_REFERENCE.md)。

### I-47 NSFW mode 全面優化（女性向主動引領 × 不 OOC × 模板化與管線對齊）

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 痛點（2026-12-25 review ＋ owner 反饋）：(1) 角色在 NSFW 情境過於被動，常要女性玩家自行帶節奏、等指導才懂做前戲與愛撫；(2) `intimacy_directive` 寫死「她」與身體反應，與 `presence_frame`/`instructions_footer`「禁虛構玩家反應」及第一人稱 `*...*` 撞車；(3) 同場與 `messaging` 純文字指令互嗆；(4) `state_behavior` 仍印冷淡文字、位置偏前被日常尾端稀釋、`turn_register` 未區分親密語境、與去 AI 腔用詞撞詞；(5) Prompt 硬編碼、缺 NSFW 獨立採樣、`novelty_gate` 與日常干擾段未適配、`PF-08` 摘要靜默失敗、Telegram 無快捷開關；(6) **本地單槽模型瓶頸**：單輪目前發 7–13 次呼叫、實戰上下文達 18k–24k chars、停圖時仍走阻塞 tool 路徑撞 `read=300s`。
- 結論：已完成 Phases 1–5（`F-39`，zero DB migration）並部署驗證（`1d1027b`）；owner 於 2026-12-27 確認結案。
- 參考：[NSFW_MODE_OPTIMIZATION_REFERENCE.md](../../NSFW_MODE_OPTIMIZATION_REFERENCE.md)。

### I-48 創作專區（短篇小說／分歧劇場）NSFW 支援與本地單槽重新排程

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 痛點（2026-12-25 程式碼查證）：8 個創作 LLM 執行器皆未傳 `character` 導致 `active_llm_provider._read_nsfw_target` 恆回 `None`（文圖路由不一致）；無作品級 NSFW 標記且受全域 30m TTL 影響；短篇 `polish_whole` 易超時；分歧劇場 `_OUTLINE_CONCURRENCY=5`、預抓 2 層大綱＋4 張圖搶 VRAM 且每次選擇 3 連擊阻塞。
- 結論：已完成 `F-41`（含 v2.1 全本地路由與包裝鏈透傳修正、v3 五幕 PO18 範本 `a758217`、移除殘留浴室範例 `286d90f`，zero DB migration）；owner 於 2026-12-27 確認結案。
- 參考：[STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](../../STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md)。

### I-49 統一供應商資源槽排程器與跨進程排程整理

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 痛點（2026-12-25 盤點）：正式機 4 容器皆直接打 LLM／媒體服務，且背後有 6 套互不相通的鎖／上限（`LLMSerialisationGate`、`NsfwLocalExecutionGate`、`WorldEventScheduler`、`connector` embedded backend、`post_turn` 豁免、`ShadowDryRunWorker` 並發）。
- 結論：已完成 `F-40` Phase 1–2（`bf87f7a`、`240e9e5`、`06346ef`、`fcb7f7d`，zero DB migration）並部署驗證；owner 於 2026-12-27 確認結案。
- 參考：[UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md](../../UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md)。

### I-50 女性向美學／PO18 文風融合（`mio的生巧克力v1.0`）與 SFW／NSFW × 雲端／本地分層

- Status: `done`（2026-12-27 owner 驗收結案，by Antigravity）。
- 來源：owner 提供的 SillyTavern 預設 `mio的生巧克力v1.0.mio.json`（ChocoChip 1.5，64 模組），抽離精華並剔除英文 `Pre-analysis` COT、正則隱藏、Jailbreak／無視年齡條文與 `<Comments>`／`<Theater>`。
- 結論：已完成 `F-42`（`a7b1bf8`，zero DB migration）並部署驗證；owner 於 2026-12-27 確認結案。
- 參考：[CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md](../../CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md)。

### I-09 Telegram 上下文記憶

- 痛點：在 Telegram 多聊幾段後，角色會忘記人設、事件、當前場景、本來在做的事；
  幻覺多（例：玩家稱他「男朋友」，他就一直稱玩家「男朋友」），無視性別。
- 背景：Yuralume 原意是讓玩家可扮演不同角色（他/她/牠/它），但 OOC 和遺忘上下文太嚴重。
- 用戶想法：找機會詳細排查相關 logic。
- 待分析：Telegram 路徑的 context 組裝（歷史長度、摘要、人設/玩家性別注入）；
  可用 diagnostic export 取得實例。

#### 進度（2026-10-21）

- **已定位主因**：`chat_service._RECENT_MESSAGE_LIMIT = 8`，其中最新 3 則保留原文，
  第 4-8 則每輪壓成 ≤600 字摘要，第 9 則以前完全不進 prompt。這是成本控制，
  與模型上下文大小無關（1M 上下文也幫不上）。
- **已啟用 DH3 checkpoint**（2026-10-21，production）：`ENABLED=true`,
  `WINDOW_MESSAGES=30`, `PROMPT_BUDGET_TOKENS=2400`, `BACKLOG_TRIGGER_TOKENS=400`，
  四個 application role 均已生效，六個服務 healthy。無 migration。
  回滾備份：`dh3-enable-backup-20261021.json`。
- **已澄清的誤解**：
  - 記憶本來就是跨平台統一的（網頁 / Telegram / WhatsApp 合併成一條時間線）；
  - DH3 checkpoint 的鍵是 `(character_id, operator_id)`，不是 conversation，
    所以累積摘要是「角色 × 玩家」整體，不是單一平台。
- **待觀察**：`dialogue_checkpoints` 目前 0 行。需 backlog ≥ 400 tokens
  （約 10-20 則）或窗口壓力才會觸發。用戶選擇自然累積，不主動灌訊息。
- **待設計**：是否要在同一條對話線內標記「場次」，見下方 I-15。

#### 進度（2026-10-22）

- **已完成並部署**：
  - **逐行時間錨**（commit `a4951f0`，digest `sha256:7187e024…`）：逐字稿每一行
    超過 30 分鐘就帶 `（約 N 天前）`，用與長期記憶相同的格式化函式。
    解決「昨天的事當成今天的事」「6 小時門檻以下的間隔完全無標記」。
  - **私人 NPC 進入聊天 prompt**（commit `5372ae9`，digest `sha256:22c623fd…`）：
    新增 `companion_roster` 段落，位於 `peer_roster` 之後，渲染
    `Character.companions` 的名稱／關係／描述／性格／關係片段，上限 1200 字。
    之前 companions 只到排程規劃與故事場景，聊天完全看不到。
  - 兩次發佈均驗證：六個服務 healthy、health `status=ok`、schema 未變、
    Telegram 單一 lease 無錯誤、代表性媒體可讀、四個 role log 零錯誤。
- **仍未處理**（下次繼續）：
  1. **玩家稱呼／性別錯亂** — 2026-10-23 已處理主因，見下方 2026-10-23 進度。
  2. **proactive 訊息辨識** — 時間錨已改善感知，但 `_render_recent_proactive_block`
     仍是反重複框架而非「你剛才問過」，且只取最近 3 條 SENT。
     可考慮加上與逐字稿一致的時間錨。
  3. **場次分界（I-15）** — 用戶決定先不做。

#### 進度（2026-10-23）

- **重大發現：Telegram 上玩家的人設被靜默關閉（8 月起至今）**
  - `persona_safe_for_account`（`persona_disclosure_gate.py:29-40`）只在
    `len(allowed_sender_refs) == 1` 時回 True。**空的 allowlist 對收訊是「接受任何人」，
    但在這裡被當成不安全**，於是 Telegram 每一輪都以 `operator_persona_enabled=False`
    送進 chat service（`messaging_dispatcher.py:244`）。
  - 後果（全部無錯誤、無日誌）：`_load_player_persona_note` 回空字串、
    `OperatorPersona` 整段不載入、地址解析不做。玩家的 279 字人設從未進過
    Telegram prompt。
  - 證據：10/19 三份 prompt 對 `157cm`、`杜桃桃`、`IT consultant`、`土生土長`、
    `演出授權`、`對方資料`、`代名詞` 全部 0 命中；只剩 seed 的「稱呼：桃桃」。
  - 人設功能本身 2026-08-23（`ce5bc09`）就上線，用戶已寫了約兩個月。
  - **這是預設設定缺陷**：只補性別欄位（下方 b 項）不會有幫助，因為整份人設被壓掉。
- **已定位並修復的另外三個成因**（用 diagnostic bundle `3fd36fce…`）：
  1. persona layer 1 的欄位字典**根本沒有 gender**，所以講幾次都學不到。
  2. `identity.py` 的「優先使用對方剛剛用的版本」讓模型把句尾的「男朋友」
     讀成玩家自稱，原樣回敬。
  3. 玩家的糾正「我是女的！是女朋友！」被 post-turn 解析成
     `address_changes` 的改名，寫進 seed 與改名記錄（「稱呼：女朋友」）。
- **已部署**（commit `e9339a7`，digest `sha256:7575f048…1769`，四個 app role）：
  - `gender` 成為可學習的 layer-1 欄位，要求 `operator_self` 歸屬
    （「我朋友是女的」不會誤記），同步鏡射到 consolidator 的第二份白名單，
    並渲染進 prompt 與玩家畫像投影；面板與三份 locale 加標籤。
  - 改名要求逐字引文：`source_text` 空白或不在玩家訊息中即丟棄。
  - prompt 新增規則 (f)：陳述／糾正身分屬於身分事實，不算改名。
  - **注意**：以上對 Telegram 的效果取決於 allowlist 修好沒有；allowlist 為空時
    學到的 gender 一樣進不了 prompt。
- **設計與已知限制**：`GENDER_AND_ADDRESS_SEPARATION_IMPLEMENTATION_REFERENCE.md`。
  採 B-lite：逐字引文無法擋住「引用真話但誤判意圖」的情況，靠學到的性別
  事實修正；若日後再發生，才考慮加窄範圍判斷器。
- **待辦（新 session）**：
  - **(0)** ✅ 已完成 2026-10-24：唯讀 SQL 確認 allowlist 為空；提出「讀取被擋、寫入
    未擋」的不對稱才是 10/19 改名真正成因（既非 (A) allowlist 曾填過，也非
    (B) 網頁那一輪）。使用者補上 `allowed_sender_refs=["7434175332"]`，
    `persona_safe_for_account` 恢復 True。
  - **(a)** ✅ 已完成（`32090f1`）：`PromptCustomizationSetting` 移到群組最後。
  - **(b)** ✅ 已完成（`32090f1`）：代名詞輸入寫入 `OperatorProfile.pronouns`。
  - **(c)** ⏸ 使用者決定延後：先看 (b) 上線後是否還需要全域
    `player_persona_note`。目前仍為 `(character_id, operator_id)`。
  - **(d2)** ✅ 已完成（`32090f1`）：`_apply_observed_address_changes` 接上
    `persona_enabled`，讀寫採用同一條規則。
  - **(d1)** ✅ 已完成（`32090f1` + `968a1bd`）：allowlist 單一 sender 提示與
    警告，且折疊卡片上就看得見。

#### I-09 結案（2026-10-24）

- 使用者實測確認：Telegram 上角色未經提示即知道偏好（熱檸檬茶），證明人設
  已進入 prompt，核心症狀解除。
- 剩餘非阻擋項已移至下方「I-09 遺留」。

- **觀察項**：`dialogue_checkpoints` 於 2026-10-23 唯讀查詢已見 1 行（先前為 0），
  鏈路確認接通，維持觀察即可。
- **NPC 上限**：`_MAX_COMPANIONS = 12`，Jc 已有 12 位（含墨墨）已滿。
  用戶將自行整理名單，之後再決定是否放寬上限。

### I-09 遺留（非阻擋，未排程）

1. **(c) 全域 `player_persona_note`** — 使用者決定延後。目前每個角色一份
   （`(character_id, operator_id)`，上限 500 字），已有一個「玩家身分卡」可
   快照複製，所以重打的成本比想像中低。若日後仍覺麻煩再開設計。
2. **proactive 訊息辨識** — `_render_recent_proactive_block` 仍是反重複框架，
   不是「你剛才問過」，且只取最近 3 條 SENT。時間錨已改善感知，但語意仍未
   對齊逐字稿。這是本來的第 2 項，與人設修復無關。
3. **`dialogue_checkpoints` 觀察** — 2026-10-23 唯讀查詢已見 1 行（先前為 0），
   確認鏈路接通，觀察即可。
4. **B-lite 殘留風險** — 逐字引文守衛擋不住「引用真話但誤判意圖」。目前靠
   學到的性別事實修正；若再發生才考慮加窄範圍判斷器。
5. **`PromptCustomizationSetting` 硬編碼中文字串** — 全檔零 `t()`，不跟隨語系。
   與 I-09 無關但同次發現，需獨立設計檔。
6. **`persona_safe_for_account` 不 trim 空白** — `["  "]` 會被當成一個 sender。
   玩家 UI 產不出這種值（`splitLines` 會 trim），但其他呼叫端可能可以。
7. **Telegram 上下文抽取現況與改善空間**（2026-11-01 調查）——先確認現況：
   - 同場與 Telegram 走同一個 `ChatService`，歷史都由
     `dialogue_window_loader.load_unified_recent_window` 從 DB（conversation
     repository）抽取，跨來源合併成一條時間線並先合併 fan-out 重複行；
     `messaging_dispatcher` 只負責綁定 conversation 與建立 `presence_frame`。
     所以不是由前端傳上下文，也沒有「手機一份、同場另一份」的分叉。
   - `_RECENT_MESSAGE_LIMIT = 8`（`chat_service.py:421`）：預設窗口只有 8 則；
     只有 DH3 checkpoint 啟用時才改用較寬的 `dialogue_checkpoint.window_limit`。
   - `PROMPT_RAW_TAIL_MESSAGES = 3`（`dialogue_checkpoint/window.py:36`）：prompt
     只保留最後 3 則原文，更早的會被壓成摘要。
   - 待分析：8 則對「每天聊」是否太窄；3 則原文是否讓話題在兩三回合內失去細節；
     window_limit 的實測值與 token 成本；是否要按對話密度自適應。

### I-15 場次（session / scene）分界

- **2026-11-22 併入 I-20 一起設計**（模式前綴即最輕量的場次標記）。現象 1、3 已由逐行時間錨與私人 NPC 注入緩解；剩餘的現象 2（proactive 訊息框架）隨 I-20 處理。

- 背景：Telegram 每個 chat 只有一條 conversation，永久接續，沒有 `/new`。
  這是刻意的設計（`messaging_dispatcher._ensure_conversation` 綁定後永久重用），
  不是 Telegram 限制。
- 用戶觀察：偶爾早上說一句「早」，下次聊別的話題時角色仍「接著」聊，分不出斷點。
- 已澄清：跨平台跳躍（Telegram → 網頁 → Telegram）本來就是同一條統一時間線，
  不會斷開、不會重複。這是設計本意。
- 待討論的核心權衡：
  - 「場次」是**標記**還是**真的開新對話**？開新對話會讓歷史被切斷，風險高。
  - 是否需要前端入口（例：/new、或 UI 按鈕）讓玩家主動標記？
  - 是否可自動判斷（時間間隔、話題轉換）還是必須玩家手動？
  - 與時間停滯感設計的關係：現有 idle-drift（2 小時）只改情緒，不推劇情。
- 相關：I-09（DH3 checkpoint 已啟用，可能已緩解一部分）。

#### 已定位的三個具體現象（2026-10-21）

1. **昨天的事當成今天的事**
   - `sections/dialogue.py::_format_history_line` 只輸出 `角色：內容`，**逐字稿每一行都沒有時間**。
   - 只有超過 6 小時才插入 `——（中間隔了X）——` 標記。4-5 小時的間隔完全無標記。
   - 對比：長期記憶行有 `memory_time_tag`（「約 2 天前」），但對話逐字稿沒有。

2. **每日小事件隔 4-5 小時回覆就「有這事嗎」**
   - proactive 訊息會寫進 `source="web"` 的 conversation，理論上在統一窗口內。
   - 但 `_render_recent_proactive_block` 的框架是**反重複**（「這些已經送出，不要重問」），
     不是「提醒你剛才說過什麼」。
   - `_load_recent_proactive_messages` 只取最近 3 條 SENT；超過就被擠掉。
   - 待確認：4-5 小時後該訊息是否仍在 30 則窗口內。

3. **伙伴角色（例：甜品店的糰子）被完全忘記**
   - `character_social_knowledge_service._eligible_roster_rows` 會**靜默跳過**：
     - `peer_profile is None` → 跳過
     - `not profile.has_prompt_material()` → 跳過（summary / occupation / haunts /
       habits / relationship_note 全空）
   - 名冊上限 `_ROSTER_TOP_N = 6`、`_ROSTER_MAX_CHARS = 1400`，
     排序 = (最後互動時間, 好感+信任平均)。
   - profile 由 `LLMPeerKnowledgeConsolidator` 從「關係記憶」生成；沒有相關記憶
     就沒有 profile，該伙伴**永遠不會出現在 prompt**。
   - 沒有「玩家在訊息中提到某伙伴 → 按名稱檢索」的機制。

#### 可考慮的修法（未定案）

- **逐字稿加逐行時間錨**：在 `_format_history_line` 前綴相對時間（重用
  `timing_utils.format_relative_past_label`），一次解決現象 1 和 2。
  成本：30 則 × 約 5-8 字。風險：既有 prompt 文字測試需更新。
- **把 6 小時門檻降低**（3-4 小時），只在間隔標記層面。
- **proactive 改為中性框架**：保留反重複，但加上「這是 X 前你主動說的」時間錨。
- **伙伴角色按需檢索**：玩家訊息提到名冊外的名字時，用模糊/語意比對拉出對應
  profile；或取消 `has_prompt_material` 的硬性跳過，改為列出名字 + 關係標籤。
- **取消名冊 6 人上限**（或提高），配合 `_ROSTER_MAX_CHARS` 控制 token。

### I-18 對話缺乏日期時間感

- 目標：查清楚聊天中角色為什麼沒有日期時間感。
- 原因：雖然已設定玩家時區，每日行程也會按當地假日/公眾假期/節日生成，但聊天中
  角色好像連今天星期幾、明天是不是假期都不知道。
- 待分析：聊天 prompt 是否注入當地日期/星期/時間；行程生成用的假期資料是否有傳入
  聊天 context；相關：I-15 現象 1（逐字稿沒有時間錨）。

### I-26 假設性話題兩回合內被當成事實

- 問題：談論「假設」的話題很容易帶偏，聊到第二回合就已經偏成事實的走向，要使用者
  每回合都提醒這是「假設性話題」。
- 初步判讀：兩層都可能有關——對話層沒有標記「這是假設」，記憶抽取層
  （`LLMMemoryConsolidator` 的「融合事實」）也會把假設句寫成事實。
- 待分析：是否在對話中偵測假設語氣並加註；記憶寫入前是否要排除假設句；可參考
  I-09 的逐字引文守衛做法。
- 相關：I-09。

### I-37 Prompt 整體分批／結構／合成檢視

- 稽核結果（2026-12-13 唯讀稽核，結構事實見 `docs/atlas/change-map.md` §2「I-37 結構與傳輸稽核事實」）：
  - **傳輸與前綴快取**：組裝器只產出單一純文字字串，所有正式 LLM 適配器（`OpenAICompatibleChatModel`、`AnthropicChatModel`、`CloudGatewayChatModel`）均將它塞進單一 `user` 訊息、`system` 僅留固定 6 字；`AnthropicChatModel` 無 `cache_control` 斷點。且 `tools`（#17）位於 `honesty_discipline`（#18）與 `health_care`（#19）之前，多跳最後一跳清空工具或強制工具時會一併使後方靜態規則失配；大量固定規則則留在 volatile 區（如 `instructions_footer` 2,368 chars、`emotional_overload` 609 chars、`upcoming_days` 空日程 101 chars），使前綴在無工具時僅佔全 prompt 的 **28%–34%**。
  - **重複與參照漂移**：圖片交付／生活場景免工具規則連出 3 次；「保護脆弱 ≠ 接受離開／不准跳出戲框」於 `turn_register` 與 `instructions_footer` 重複 3–4 次；`character_state` 與 `state_behavior` 相鄰重複印同一組 0–100 數值；共有 4 處 `上方`／`下方` 方位參照失效或孤兒參數 `suppress_location`；`PromptSectionContext` 雙槽位存放 `turn_register_profile`。
  - **`material_digest` 與 I-35 Phase 1 交互**：啟用摘要時於 `full_material` 案例僅縮減 7.3%（862 chars）；I-35 Phase 1 若直接繼續往 `instructions_footer.txt` 第 5 行（已 1,073 字單牆）疊加 B2/C2 規則，將進一步稀釋注意力。
- 待決範圍選項（等待 owner 確認後再開專屬 `*_REFERENCE.md` 設計檔）：
  - **Track A（高槓桿低風險整理，零 migration）**：去重 3 處重複規則、修失效 `上方/下方` 參照與雙槽位、精簡 `instructions_footer` 並合併相鄰重複狀態數字、修剪空 `upcoming_days` 輸出與死碼 `suppress_location`。
  - **Track B（前綴快取與傳輸架構升級，需獨立設計檔）**：拆分靜態規則 vs. 動態轉折、`tools` 移至固定規則後方、`AnthropicChatModel` 補 `cache_control` 與評估真正 `system`/`user` 邊界拆分。
  - **Track C（與 I-35 Phase 1 連動順序）**：決定先做 Track A 再落地 I-35 Phase 1（避免重做兩次 golden），或把 Track A 併入 I-35 Phase 1 同批改寫。

### I-39 網頁版同步顯示 Telegram／WhatsApp 訊息

- 痛點：雖然 LLM 記憶與 prompt 視窗已跨平台統一，但網頁聊天面板只顯示 `source="web"` 的對話串，在 Telegram 聊過的內容不會出現在網頁版，跨裝置／跨平台切換時看不到脈絡。
- 技術基線（已查證）：`ChatService.get_latest_conversation` → `SAConversationRepository.latest_for_character` / `latest_page_for_character` 預設只撈 `source="web"`；而模型側早已透過 `dialogue_window_loader.load_unified_recent_window` 跨來源合併。
- 設計要點：零 DB migration，重點在統一分頁游標（跨 `Conversation` 訊息的時間／ID 排序）、主動訊息 fan-out 重複列去重（避免網頁與 Telegram 同一則主動訊息顯示兩次）、UI 來源標記，以及確保發送與 undo 仍安全鎖定正確的 web 對話。
- 相關：I-09、I-40。

### I-40 同場聊天獨立 Telegram／WhatsApp 通道

- 痛點：網頁版同場介面隱藏不少穩定性問題且缺乏原生訊息提醒；Telegram／WhatsApp 更穩定且能即時推播新訊息。
- 技術基線（已查證）：`MessagingAccountRow` 有 `uq_messaging_accounts_platform_character`（`UNIQUE(platform, character_id)`），目前每個角色在每個通訊平台最多只能綁定一組帳號；且 `MessagingDispatcher.handle_inbound` 固定建立 `PresenceFrame.messaging(...)`，並為外部通道綁定獨立 `Conversation(source=account.platform.value)`。
- 設計要點：需受控 DB migration 放寬每角色每平台僅能有一組 bot 的限制（區分一般通訊 vs. 同場通道角色）、映射 `web_stage`／同場 `PresenceFrame`、釐清主動訊息與約定訊息的 fan-out 規則，並嚴格維持單一 Telegram polling lease 邊界。
- 相關：I-05、I-06、I-20、I-39。

### I-42 修復角色重複句構與語感（重覆語感）

- 現象（2026-12-13）：角色已經能換不同話題與用詞聊天，但「句子結構」和整體「語感／節奏」仍反覆重複。
- 已查證程式層三大盲點（`e095082`）：
  1. `ChatService._maybe_schedule_repetition_check` 預設每 5 輪（`_DEFAULT_SELF_REPETITION_INTERVAL = 5`）只抽單一 `conversation_id` 的最近 10 則助理回覆，結果僅放進行程記憶體 `_self_repetition_cache`（重啟即清、不跨 Telegram／Web 通道）；且 `data/prompts/self_repetition/extractor.txt` 側重話題／比喻／開場字眼，未針對句型骨架、段落節奏與收尾架構檢查。
  2. `infrastructure/diversity/reply_evidence.py::build_reply_diversity_evidence` 只計算近期助理回覆的 embedding cosine 相似度；當角色用相同句構換不同話題與字詞聊天時，cosine 分數偏低，無法拉高 `ChatService._reply_quality_risk_score` 來觸發 `novelty_gate`。
  3. `data/prompts/chat/instructions_footer_style.txt` 與 `sections/dialogue.py::_render_recent_self_lines_block` 缺乏對「句構骨架、段落節奏、收尾形式」的顯式變化要求，與 `I-35` Phase 2 的 `E1`（非對稱主動性／語氣破框）高度重疊，建議併入 `I-35 Phase 2A` 設計。
- 相關：`I-35`（`E1`）、`LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`。

## Archived Change Log (2026-10-21 — 2026-12-13)

- 2026-10-21 Created backlog with I-01 to I-14. (by Claude)
- 2026-10-21 Added user's detailed notes for I-01 to I-14. (by Claude)
- 2026-10-21 Ranked I-01 to I-14 by priority; added I-15 (session boundaries)
  and recorded I-09 progress, the DH3 enable, and three located symptoms.
  (by Claude)
- 2026-10-23 I-09: main cause located from the 10/19 diagnostic bundle and
  fixed/deployed (`e9339a7`): learned `gender` layer-1 field, verbatim-evidence
  guard on address changes, prompt rule (f). Status set to in progress. Two
  follow-ups recorded for a new session: Playground placement in 設定 and the
  missing gender/pronoun input. (by Claude)
- 2026-10-23 I-09 part 2: found the larger cause — an EMPTY Telegram sender
  allowlist makes `persona_safe_for_account` false, so the whole player persona
  block (declared note + learned facts + address resolution) has been silently
  suppressed on Telegram since the feature shipped 2026-08-23. Fix order
  recorded: resolve the allowlist gate first, then (a) Playground placement,
  (b) gender/pronoun input, (c) persona-note scope. (by Claude)
- 2026-10-23 Added I-16 (improve image-generation prompt rules: wrong body
  features, extra objects). (by Claude)
- 2026-10-24 Added I-17 (assist local model setup/connection for language,
  voice, video; analyse where local models fit). (by Claude)
- 2026-10-24 Merged I-17 into I-10; I-17 removed. (by Claude)
- 2026-10-24 Added I-18 (investigate missing date/time and holiday
  awareness in chat). I-17 is retired (merged into I-10). (by Claude)
- 2026-10-24 Added I-19 (scheduled promise messages fire during an active
  co-presence chat). (by Claude)
- 2026-10-25 Added I-20 (maximise Telegram/WhatsApp with mode flags before
  building an APP). (by Claude)
- 2026-10-27 Added I-21 (co-presence activity forgotten on schedule switch)
  and I-22 (busy schedule slot abruptly ends an active conversation).
  (by Claude)
- 2026-10-27 Merged I-22 into I-21 (shared root cause: schedule switch
  overrides ongoing interaction). I-22 is retired and will not be reused.
  (by Claude)
- 2026-11-01 Added I-23 (interaction degrades despite daily chat), I-24
  (hidden status bar), I-25 (menstrual cycle tracking), I-26 (hypothetical
  topics drift into fact). Recorded the Telegram context-loading findings as
  I-09 legacy item 7 (DB-sourced unified window; 8-message window; 3 raw
  tail messages). (by Claude)
- 2026-11-07 Added I-27 (opt-in player co-living simulation), I-28 (full
  roleplay mode), I-29 (character travel with temporary timezone). Recorded
  that schedule timezone currently resolves from the player profile only.
  (by Claude)
- 2026-11-21 Added I-30 (NSFW mode has no content-direction prompt; output
  stays restrained because the system prompt never learns the mode is on).
  Design written to `NSFW_INTIMACY_DIRECTION_REFERENCE.md`, awaiting owner
  approval. (by Claude)
- 2026-11-21 Added I-31 (NSFW routing carve-out for structural features).
  Design written to `NSFW_ROUTING_CARVE_OUT_REFERENCE.md`, awaiting owner
  approval. Records that `content_tolerance_for_llm_provider` returns
  community whenever content_mode is NSFW regardless of provider, so the
  carve-out must fix tolerance derivation first. (by Claude)
- 2026-11-21 I-30 → `in-progress`: implemented `intimacy_directive`, the
  NSFW `互動界線` variant and the post-turn intimacy fact, plus the NSFW /
  NORMAL golden twins. NORMAL prompt verified byte-identical. Not deployed;
  `done` is decided by the main session after release. (by Claude)
- 2026-11-22 I-31 → `in-progress`: implemented the `structural_features`
  carve-out (11 allowlisted keys), `content_tolerance_for_route`, the shared
  `_nsfw_target_for` helper at all four NSFW branch points, the chat-turn
  tolerance by reached provider, the admin checkbox group + "apply
  recommended set", and the three locale bundles. Tests T1–T5, T7 green.
  Not deployed; `done` is decided by the main session after release.
  (by Claude)
- 2026-11-22 I-21 → `designing`: owner restated the problem (added the
  date-continuation case) and agreed on a derived, self-expiring "ongoing
  interaction" state instead of a player-facing mode. Investigation findings
  recorded in the I-21 note. Phase 1 design written to
  `ONGOING_INTERACTION_HOLD_REFERENCE.md`, awaiting owner approval.
  (by Claude)
- 2026-11-22 I-21 → `in-progress`: phase 1 implemented in source (derived
  15-minute ongoing-interaction state; stage turns skip busy-defer; decider
  receives conversation-state lines; schedule prompt yields to the
  conversation). Not committed, not deployed. Phase 2 (schedule write-back)
  not started. (by Claude)
- 2026-11-22 I-21 phase 1 released (`2aa978a`); awaiting owner playtest.
  Phase 2 design written to `ONGOING_INTERACTION_WRITEBACK_REFERENCE.md`,
  awaiting owner approval. New findings recorded in
  `docs/atlas/flows/chat-turn.md` §4–§6 (memorializer ignores the
  conversation; post-turn is rebuilt from the turn record; the chat prompt
  never shows that an activity is shared with the player). (by Claude)
- 2026-11-22 I-21 phase 2 Part B implemented in source (chat prompt shows
  one line when the current activity carries `operator_confirmed_shared`,
  two wordings by ongoing state). Not committed, not deployed; Part A not
  started. (by Claude)
- 2026-11-22 I-21 phase 2 Part A (post-turn re-derives the boundary crossing
  and asks for a schedule write-back) and Part C (schedule UI shows 和你一起)
  implemented in source. Not committed, not deployed. (by Claude)
- 2026-11-22 Added I-32 (other NPCs present in a co-presence chat never speak,
  even when addressed; improve without affecting memory). (by Claude)
- 2026-11-22 I-19 → `designing`: investigated the scheduled-promise release
  path; design written to `PROMISE_DURING_CONVERSATION_REFERENCE.md`, awaiting
  owner approval. (by Claude)
- 2026-11-22 I-19 design rewritten (v2): post-turn sees open promises and can
  mark them fulfilled / cancelled / rescheduled; covers early arrival and
  rescheduling; PF-10 recorded. Still awaiting owner approval. (by Claude)
- 2026-11-22 I-19 → `in-progress`: owner approved design v2 including Part 2.
  (by Claude)
- 2026-11-22 I-19 implemented and released (`106bf4e`); awaiting owner playtest.
  (by Claude)
- 2026-11-22 I-15 merged into I-20 (scene marker designed together with mode
  flags); I-15 phenomenon 2 carried over. (by Claude)
- 2026-11-22 Added I-33 (freeze vs. wall-clock gap; unfreeze back-fill choice),
  linked to I-27. (by Claude)
- 2026-11-22 I-33 scope decided: only back-fill or go-silent; no pause option.
  A failed back-fill keeps the character frozen. (by Claude)
- 2026-11-22 I-33: frozen characters unfreeze only by an explicit player action;
  channels reply with a frozen notice meanwhile. Auto-freeze scope open. (by Claude)
- 2026-11-22 I-33: the manual-unfreeze rule also covers reaper auto-freezes.
  (by Claude)
- 2026-12-02 Added I-34 (Vertex AI provider integration for LLM/image/video). Design written to `VERTEX_AI_PROVIDER_IMPLEMENTATION_REFERENCE.md`, awaiting owner approval and answers to open questions. (by Claude)
- 2026-12-03 I-34 parked by the owner ("暫時不做"); design kept unimplemented. (by Antigravity)
- 2026-12-04 Added I-35 (strengthen lifelikeness/companionship/de-AI-ness with emphasis on logical coherence across chat history, schedules, holidays, live weather, and recent news; relates to I-18, I-23, I-26). Draft design written to `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` for owner + Claude/Codex review; not approved. (by Antigravity)
- 2026-12-04 Claude reviewed `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`: resolved Open Questions 3 and 4 against source, ran a read-only production query confirming both of the owner's characters are `world_frame=modern` (one `world_awareness_enabled=true`, one explicitly `false`), and added a Verification Plan with concrete per-workstream test cases. Owner approved folding I-18 and I-26 into I-35's Phase 1 batch (B1/B2 covers I-26, C1/C2 covers I-18) specifically *because* their source-file overlap with I-35 (same `post_turn/processor.txt`, same `describe_calendar`) makes an unsynchronized separate PR a collision risk, not merely a convenience — both backlog rows now point `Ref` at the I-35 reference. (by Claude)
- 2026-12-04 Added I-36 (owner's idea, raised while reviewing I-35 workstream D: extend the existing `world_awareness_enabled` gate — currently news-only — to also cover calendar/holiday and weather injection, so isekai/fantasy characters aren't told real-world weather or holidays). Verified against source that `_describe_calendar`/`_describe_weather` currently have no character parameter at all and fire unconditionally for every character regardless of `world_frame`, unlike `_load_world_event_context`/`_load_world_event_recall` which already check the flag — recorded in `docs/atlas/flows/chat-turn.md`. Not yet designed or approved; `I-35` Phase 1 does not depend on it. (by Claude)
- 2026-12-04 I-36 design note (by Claude): the open design choice is whether calendar/weather reuse the *same* `world_awareness_enabled` flag (zero migration — just add `character` to `_describe_calendar`/`_describe_weather`'s signature and check the existing flag at both call sites, same as the world-event methods already do) or get their own separate flag (one more migration + UI field, but lets a modern-frame character opt out of news clutter while keeping weather/calendar continuity, or vice versa). Leaning toward reusing the existing flag for a cheap first cut, and only splitting into a second flag later if playtesting surfaces a character that actually wants one without the other — but this is the owner's call, not decided here.
- 2026-12-04 Owner chose the reuse-the-existing-flag approach for I-36 (no second flag). Design file written: `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md`. Found and recorded a third call site needing the same fix: `character_life_context.py::_ambient_lines` also calls weather/calendar unconditionally, inconsistent with its sibling `_world_event_lines` in the same file which already checks the flag — now in `docs/atlas/flows/chat-turn.md`. Design file awaits owner confirmation before implementation; independent of I-35 Phase 1 (no shared files, no blocking either way). (by Claude)
- 2026-12-04 Owner approved I-35 Phase 1 scope: A1 + B1/B2 + C1 (the recommended first batch), with `I-18`/`I-26` folded in. `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` updated: checklist item 1 ticked, Status/Deployment Status sections reflect approval. Also added a Phase-2-only storage-shape comparison for A2 (new table vs. reusing `persona_curiosity`/`pending_follow_up`/`MemoryItem`) to workstream A, explicitly deferred — not decided, for Phase 2 reference only. (by Claude)
- 2026-12-04 C1 diagnosis done (by Claude): read the full `describe_calendar` pipeline. Finding — the mechanism is already comprehensive (weekday, holiday name, consecutive-run detection, 14-day forward/backward lookahead/lookback, season, rendered in full, not truncated) and region resolution already uses each operator's own `country_code` (confirmed `HK` for both of the owner's production operators, read-only query). Also found `FEATURE_MANUAL.md` self-contradicts: §4.4 documents this as a working feature while its own known-issues list still carries `I-18` as unresolved. Recorded in `docs/atlas/flows/chat-turn.md`; `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` workstream C updated. C2's scope narrowed to prompt-guidance wording only, since the fact layer already has what C2 asked for.
- 2026-12-04 C1 correction, same day (by Claude): the first pass wrongly concluded the calendar toggle had no admin UI and no hot-reload — it searched the wrong frontend file (`ProviderSettingsAdminPage.vue` instead of `SiteSettingsAdminPage.vue`, which has a working "啟用行事曆" checkbox) and queried the DB with the wrong key (`calendar` instead of the actual `site.calendar` prefix), so the "0 rows" read as "never configured" when it was actually "wrong key, row exists." Owner caught this. Re-verified: `ReloadableCalendarProvider` exists and hot-reloads from `SiteSettingsHolder`, and production's `site.calendar` is `{"enabled":true,"region":"HK"}`, set 2026-08-09. **C1 is now fully closed — mechanism, toggle, and production state all confirmed correct**; no open thread remains on this workstream. `docs/atlas/flows/chat-turn.md` and `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` corrected accordingly.
- 2026-12-04 Owner requested a separate review (to resume 2026-12-05): with I-35's prompt-section changes accumulating this session (calendar/weather/world-event sections in `sections/schedule.py`, `order.py::SECTION_ORDER`), check whether the prompt's batching/structure/composition as a whole still achieves its intended purpose, not just the pieces touched so far. Recorded as a new idea below (`I-37`); not yet scoped or designed — owner wants to discuss before any audit work starts. `.codex-round.md` checkpoint updated with this as the next action.
- 2026-12-12 Triaged owner feedback and new items (`I-38`–`I-41`): recorded F-20 local ComfyUI Workflow cluttered-image issue as low-priority `I-38` (rank 14, GPT image handles SFW), and added `I-39` (Web UI sync of Telegram/WhatsApp history, rank 2), `I-40` (dedicated Telegram/WhatsApp channel for co-presence, rank 3), and `I-41` (optional player schedule with autonomous character coordination, rank 7); verified baseline constraints in `SAConversationRepository`, `MessagingAccountRow`, and `MessagingDispatcher` into `docs/atlas/flows/chat-turn.md`. (by Antigravity)
- 2026-12-12 I-36 → `done`: owner approved `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md`; gated `ChatService._describe_calendar`, `ChatService._describe_weather`, and `CharacterLifeContextBuilder._ambient_lines` on `character.world_awareness_enabled` (zero migration). Deployed (`c23c8a7`, GHCR digest `sha256:8f9afd61fbccf68a4893d1def8f01aa046f3be6d782f7953e791ee252fe2d11c`, `FORK_DELTA.md` F-21) and verified all 6 Coolify services `running:healthy`, `/health` 3× 200 `ok`, and `/api/v1/system/version` `c23c8a70...`. (by Antigravity)
- 2026-12-12 I-39 → `designed`: wrote `WEB_UNIFIED_CHANNEL_HISTORY_REFERENCE.md` (`Status: Draft`), recording cross-channel pagination, display-level fan-out dedup, web-conversation ID preservation, external-tail undo safety guard, and tab-focus/manual refresh design; awaiting owner confirmation before implementation. (by Antigravity)
- 2026-12-13 I-39 → `done`: owner confirmed Phase 1 recommended options; implemented unified cross-channel read (`unified=true`, `(created_at, id)` `before_cursor`, web-preferred display fan-out dedup, nullable `web` conversation ID, external-channel badges, tab-focus silent refresh, manual refresh button, external-tail Undo guard) with zero migration. Deployed (`58502e5`, GHCR digest `sha256:a3c88f3abf748ef1be298605241d9252cc8e9d06a707821e3fb6171b2f16c053`, `FORK_DELTA.md` F-22) and verified all 6 Coolify services `running:healthy`, `/health` 3× 200 `ok`, `/api/v1/system/version` `58502e56...`, `/` 200, and `/api/v1/characters` 401. (by Antigravity)
- 2026-12-13 I-37 → `discussing`: completed full read-only chat prompt architecture, wire-payload, and golden-budget audit (`58502e5`). Recorded verified structural facts in `docs/atlas/change-map.md` §2 (65 sections, single `user`-message wire framing with 6-word system prompt and no Anthropic `cache_control`, 28–34% cacheable-prefix ratio without tools, 3x image-rule & protection-rule duplication, 4 stale directional refs, and 7.3% `material_digest` char reduction on `full_material`), and presented Track A/B/C scope options for owner decision. (by Antigravity)
- 2026-12-13 I-37 → `designed`: drafted `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md` (`Status: Draft`) covering Track A (deduplication, broken directional ref repair, footer splitting, adjacent state merge) and Track B (`SECTION_ORDER` re-stratification, `PromptParts`/`build_parts`, wire-level `system_prompt` split + Anthropic `cache_control: ephemeral`), plus full workstream-by-workstream impact check on `I-35` (`LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` `B2` schedule-header coordination). Awaiting owner confirmation before implementation. (by Antigravity)
- 2026-12-13 I-37 → `in-progress`: owner approved Stage 0 Rollback Plan + Q1/Q2/Q3 Option 1 (`Phase A → Phase B → I-35 Phase 1`). Executed and verified Phase A (removed duplicate `honesty_discipline` section, structured `instructions_footer.txt`, tightened `register_guidance_base.txt`, merged duplicate `character_state` numbers, fixed 4 broken directional refs + `suppress_location` + empty `upcoming_days` + duplicate `turn_register_profile`, regenerated 24 golden snapshots, added `F-23`). Ready to commit/deploy Stage 1 before Phase B. (by Antigravity)
- 2026-12-13 I-37 → `done`: Phase A deployed (`0bc80a4`, digest `sha256:2a794f34...`); Phase B implemented (re-stratified `SECTION_ORDER` with `emotional_overload_rules`, override-guarded `core_principles`, volatile `residue`, tail `birthday`/`tools`; added `PromptParts`/`assemble_parts()`/`build_parts()`; wired `system_prompt` across `ChatModelPort`, decorators with combined token accounting, `ChatService`, `AnthropicChatModel` `cache_control: ephemeral`, `OpenAICompatibleChatModel`, `CloudGatewayChatModel`, `F-24`). Next: Stage 2 deploy & Stage 3 (`I-35` Phase 1). (by Antigravity)
- 2026-12-13 I-35 → `Phase 1 done` (`I-18`／`I-26` → `done`): verified Stage 2 live (`bef71ac`, GHCR digest `sha256:74b97dff...`), then implemented Stage 3 `I-35` Phase 1 (`A1` raised `_RECENT_MESSAGE_LIMIT` 8→16, `PROMPT_RAW_TAIL_MESSAGES` 3→6, `MINIMUM_DIALOGUE_WINDOW_MESSAGES` 8→16; `B1` added `事實與假設區分紀律` to `post_turn/processor.txt`; `B2` added cached-prefix `事實衝突優先序` + `假設與玩笑區分` in `sections/identity.py` and softened `sections/schedule.py` header; `C1` removed stale `I-18` known-issue from `FEATURE_MANUAL.md`; added `F-25`). (by Antigravity)
- 2026-12-13 Added `I-42` (fix repetitive sentence structure & cadence / 重覆語感, folded for discussion alongside `I-35` Phase 2 `E1`), audited `EventCuratorService` (`D1`), `ScheduleWeatherDriftService` (`B3`), and `self_repetition`/`reply_evidence`/`novelty_gate` blind spots into `docs/atlas/flows/chat-turn.md`, and drafted `I-35 Phase 2` (`Phase 2A` zero-migration vs `Phase 2B` `A2` persistence) in `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` awaiting owner confirmation. (by Antigravity)
- 2026-12-13 I-42 → `done`, I-35 → `Phase 2A done`: owner approved Phase 2A zero-migration (`Q1`) + 3-layer anti-monotony (`Q2`) + `B3` weather-drift gate & transition note (`Q3`). Implemented, tested (730 passed), added `F-26`, committed as `ae7d601`, built (`49071512941`, digest `sha256:5d0bb1d2...`), and verified live on Coolify (6/6 healthy, `/health` 3× 200 `ok`). Phase 2B (`A2`) deferred. (by Antigravity)
- 2026-12-13 I-35 → `Phase 2B (A2) designed`: owner requested `I-35 Phase 2B` next; verified Alembic head (`p16c0n7act10063`), `CB0` backup registry (`test_character_backup_registry.py`), `SECTION_ORDER`, `post_turn`, and `ProactiveDispatcher` seams, and drafted `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md` (`Status: Draft`, `conversation_open_loops` dedicated table, awaiting owner confirmation on Q1–Q3; no code or migration written). (by Antigravity)
- 2026-12-13 I-35 → `done` (`Phase 2B (A2)` deployed & verified): owner approved production backup, migration, and Coolify deploy. Verified live `alembic_version=p16c0n7act10063`, took and hash-verified PG custom dump `C:\Entertainment\yuralume\backups\pre-i35-2b-71b0461.dump` (`306,196,209 bytes`, SHA256 `6b8ebfc9...`, 688 TOC entries), ran single-shot `alembic upgrade head` (`p16c0n7act10063` → `a2o9p3n10064`), updated 4 Coolify app roles (`71b0461`, GH Actions `49075168919`, digest `sha256:32574607...`, compose backup `C:\Entertainment\yuralume\backups\coolify-compose-pre-71b0461.yml`), and verified 6/6 `running:healthy`, `/health` 3× 200 `ok`, `/api/v1/system/version` `71b04615...`, representative media `get_bytes` `80,557` bytes, 4x runtime heartbeats on `71b0461`, and 1 enabled Telegram connector with 0 poll conflicts. (by Antigravity)
- 2026-12-13 I-40 → `designed`: audited `MessagingAccountRow` (`uq_messaging_accounts_platform_character`), `MessagingAccountService`, `TelegramPollingService` per-account lease isolation, `MessagingDispatcher` (`PresenceFrame.messaging`), `outbound_message_segments.py::strip_action_narration`, `proactive_delivery/eligible_binding.py`, and `sections/dialogue.py::_presence_frame_uses_texting_style`; recorded structural facts into `docs/atlas/flows/chat-turn.md` and drafted `DEDICATED_COPRESENCE_CHANNEL_REFERENCE.md` (`Status: Draft`, `interaction_mode` `'messaging'|'stage'`, awaiting owner confirmation on Q1–Q3; zero source/frontend/migration changes written). (by Antigravity)
- 2026-12-13 I-40 → `implemented (awaiting prod migration)`: owner locked Q1 (symmetric native platform italic output+input + single cohesive message), Q2 Option 1 (exclude `stage` from proactive/follow-up pushes), and Q3 Option 2 (all 4 platforms). Implemented `interaction_mode`, `c4p0s7ag10065` Alembic migration (`a2o9p3n10064` → `c4p0s7ag10065`), `PresenceFrame.external_stage`, Telegram UTF-16 `entities.italic` reconstruction + HTML `<i>` outbound with HTTP 400 plain-text fallback, WhatsApp `_action_` bidirectional conversion, `list_eligible_proactive_bindings` `stage` exclusion, REST API/DTO, frontend `ChannelBindingsPanel.vue` + `ChatBubble.vue` `*_stage` labels + 3-locale i18n, and `F-28`. Verified 12/12 new unit & SQLite migration roundtrip tests + `npm run build`; awaiting owner approval for PG backup, `alembic upgrade head`, and Coolify deploy. (by Antigravity)
- 2026-12-13 I-40 → `done`: owner authorized PG backup (`pre-i40-76ff24c.dump`, `306,461,096 bytes`, SHA256 `bf9c2fcd...`, 679 TOC entries), single-shot `alembic upgrade head` (`a2o9p3n10064` → `c4p0s7ag10065`), and Coolify 4-role deployment (`76ff24c`, GH Actions `49083703664`, digest `sha256:3ec91295...`); verified 6/6 `running:healthy`, `/health` 3× 200 `ok`, `/api/v1/system/version` `76ff24c5...`, media read `2,560,862` bytes, 4x heartbeats healthy, and 1 Telegram polling owner with 0 errors. (by Antigravity)
- 2026-12-19 I-44 → `done`: separated immutable `character_operator_relationship_seeds` from auto-evolving `character_operator_relationship_states` (`F-32`, Alembic `r3l4ev0l10066`, `7b79b10` + hotfix `0b201b4` fixing `outcome.value` and 3 loader adapter mismatches); verified live by owner via «立即重新推演». (by Antigravity)
