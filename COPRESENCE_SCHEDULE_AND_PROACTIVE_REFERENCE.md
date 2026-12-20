# 同場行程即時寫回與同場主動訊息 — 設計參考

**Status:** Implemented — ready for commit, GHCR publish & Coolify deploy (zero migration)
**建立：** 2026-12-20 (by Antigravity)
**Backlog：** `IDEAS_BACKLOG.md` `I-21`（同場行程寫回補完）、`I-05`（同場時角色主動對話）
**Atlas 對應：** `docs/atlas/flows/chat-turn.md`、`docs/atlas/flows/proactive-message.md`、`docs/atlas/change-map.md` #4 / #5
**前置基礎：** `ONGOING_INTERACTION_WRITEBACK_REFERENCE.md`（I-21 第二期）、`DEDICATED_COPRESENCE_CHANNEL_REFERENCE.md`（I-40 / F-28）、`WEB_UNIFIED_CHANNEL_HISTORY_REFERENCE.md`（I-39）

---

## 1. 問題摘要

1. **同場互動期間當前行程不會更新（已於 `37909ca` 唯讀查證，見 `docs/atlas/flows/chat-turn.md`）**：
   - `post_turn`（`ChatService._do_post_turn`、`run_post_turn_for_record`、`LLMPostTurnProcessor._build_prompt`）完全收不到 `presence_frame`、`interaction_mode` 或 `conversation.source`，對「同場（`stage`）」模式盲視。
   - 目前唯一的互動中寫回觸發點 `BoundaryCrossing` 僅在「連續對話間隔 ≤ 15 分鐘且早於本節起始時間跨界」時觸發。實測近 7 天 `telegram_stage`：觸發跨界的 4 輪 **4/4（100%）** 有寫回，但在單人時段內中段進入或停頓超過 15 分鐘跨節的 36 輪有 **33/36（91.7%）** 完全沒有更新。
   - 隱藏缺陷：`schedule_yields_to_conversation` 呼叫 `has_live_operator_commitment`，而 `OPERATOR_INVOLVEMENT_ROLES` 包含單方面獨處念頭 `operator_wish`。即使互動無縫跨界進入 `operator_wish` 時段，也會被誤判成已有共同承諾而阻斷 Case 2 讓路與 `BoundaryCrossing` 寫回。
2. **同場共處時角色無法自然發起同場主動互動（`I-05`）**：
   - `eligible_binding.py::list_eligible_proactive_bindings` 刻意略過 `account.is_stage`（原 `I-40` 隔離手機主動訊息之設計），且 `decider_instructions.txt` 鎖死手機即時通訊語氣（禁止 `*...*` 動作）、`LocalMessagingProactiveDeliveryAdapter._deliver` 走 `send_segmented_outbound`（剝離 `*...*` 與拆多氣泡）。
   - 導致同場靜置超過 10 分鐘後，角色要嘛被判斷層認為「人就在旁邊還傳簡訊很怪」而跳過，要嘛把遠距手機語氣的主動訊息誤發到一般 `messaging` 頻道。

---

## 2. 已鎖定範圍與 Owner 決策（2026-12-20）

| 項目 | 鎖定決策 |
|---|---|
| 同場行程寫回方案 | **方向 A**（`post_turn` 感知 `stage` 模式，落在非 `operator_confirmed_shared` 的當前時段即提示更新）＋順手修正 **方向 B**（`schedule_yields_to_conversation` 不被 `operator_wish` 阻斷） |
| 有外部 `stage` 頻道時的同場主動投遞 | **只發外部同場頻道**（Telegram／WhatsApp／LINE／Discord 的 `interaction_mode="stage"` 且 `accepts_proactive=True`），不重複寫入 `source="web"`（WebUI 透過 `I-39` 統一時間軸自然同步顯示） |
| 無外部 `stage` 頻道時的同場主動投遞 | **退回 WebUI**（若 `character.accepts_web_proactive=True`，以同場格式寫入 `source="web"` 並觸發 SSE／未讀通知）；**絕不退回**一般遠距 `messaging` 外部頻道 |
| 同場主動節奏門檻 | 靜置門檻 **15 分鐘**（遠距維持 10 分鐘）；近期同場互動有效視窗 **2 小時** |
| 分期與資料庫 | 合併於本設計分 Phase 1 / Phase 2 實作與驗證；**全程零 Alembic migration** |

---

## 3. 明確非目標（Non-Goals）

- **不做資料庫 schema migration**（零新增資料表／欄位）。
- **不回頭改寫已記憶化（`memorialized=True`）的歷史活動**。
- **不改動 `SCHEDULED_PROMISE`、`PENDING_FOLLOW_UP` 與 `ADMIN_REACTIVATION` 的投遞路徑**（三者維持原本的 `messaging`／提醒語境與既有機制）。
- **不修改 `prompt-packs/baseline.lock.json` 所鎖定的 `proactive/intention_judge.txt` 與 `proactive/decider_instructions.txt`**；同場主動指引一律於 Python 組裝層（`llm_intention_judge.py`、`llm_decider.py`）條件插入，確保非同場路徑逐字不變且不與 hosted overlay 衝突。
- **不自動寫改生產庫既有 `channel_bindings.accepts_proactive`**：既有 `stage` 綁定（例如 Jc 目前為 `accepts_proactive=false`）維持顯式 opt-in，由玩家在 UI 重新開啟 `🔔` 後生效。
- **不放寬玩家安靜時段、睡眠／就寢行程、冷卻時間、每日額度或起幕（Story Scene）保護**。
- **不改動 `schedule/planner.txt` 禁止 planner 自產 `operator_confirmed_shared` 的隔日規則**（若日後需要隔日過夜自動標記，另案處理）。

---

## 4. 不可變資料與安全守則

- 已 `memorialized=True` 的行程活動仍受 `ScheduleService` 保護，禁止 modify／remove。
- Turn undo（`ScheduleRestoreStep`）照常涵蓋同場 `post_turn` 寫回的當日行程變動。
- 跨進程同場時間戳快取僅寫入 `app_runtime_settings` 獨立前綴 `last_stage_turn:<character_id>`（只含 UTC timestamp 與 source 字串，無訊息內容、無秘密），失敗時 fail-soft 不影響聊天回合。
- 正式機部署僅替換 4 個 app 角色（`app`、`coordinator`、`worker`、`connector`）；`postgresql`、`storage`、volumes、`CONFIG_ENCRYPTION_KEY` 與 secrets 保持不變。

---

## 5. 詳細設計

### Phase 1：同場行程寫回（方向 A）＋ `operator_wish` 誤擋修正（方向 B）

#### 5.1 共用結構判定與方向 B 修正
- 在 `src/kokoro_link/domain/entities/schedule.py` 新增共用純函式：
  - `is_confirmed_shared_with_operator(activity: ScheduleActivity) -> bool`：僅當 `participant_refs` 存在 `ref.actor_kind == "operator"` 且 `ref.role == OPERATOR_CONFIRMED_SHARED_ROLE` 時回傳 `True`。
  - `infrastructure/prompt/sections/schedule.py::_is_confirmed_shared_with_operator` 改為直接重用此函式（消除重複定義）。
- 修改 `src/kokoro_link/domain/value_objects/ongoing_interaction.py::schedule_yields_to_conversation`：
  - 將 `return not has_live_operator_commitment(current)` 改為 `return not is_confirmed_shared_with_operator(current)`。
  - 效果：`operator_wish`（獨處念頭）與 `operator_invite_pending`（未答應邀請）不再阻斷 Case 2 聊天讓路與 `BoundaryCrossing` 寫回；已確認的 `operator_confirmed_shared` 維持不讓路（收斂不變）。

#### 5.2 `is_stage` 訊號貫穿內嵌與分散式 `post_turn`
- **寫入點（`ChatService`）**：
  - 非串流 `_send_message_turn` 與串流 `_start_message_stream` / `StreamFinalizer` 皆持有 `presence_frame`；衍生 `is_stage = (presence_frame.surface is ChatSurface.WEB_STAGE)`（涵蓋 Web 同場 `web_stage` 與外部同場 `telegram_stage`／`whatsapp_stage`／`line_stage`／`discord_stage`）。
  - 傳入 `_run_post_turn(..., is_stage=is_stage)` → `_maybe_enqueue_post_turn(..., is_stage=is_stage)` 與內嵌 fallback `_do_post_turn(..., is_stage=is_stage)`。
- **分散式 Worker 佇列（`post_turn_runner.py`）**：
  - `PostTurnEnqueuer.enqueue` 新增可選參數 `is_stage: bool = False`，寫入 job payload `"is_stage": bool(is_stage)`（純布林旗標，遵守 payload 只帶 id／flag 紅線）。
  - `PostTurnHandler.handle` 讀取 `bool(payload.get("is_stage", False))`（相容舊佇列 payload），傳給 `ChatService.run_post_turn_for_record(..., is_stage=...)`。
  - `ChatService.run_post_turn_for_record` 計算 `effective_is_stage = bool(is_stage or conversation.source.endswith("_stage"))`（雙重保險：即使舊 payload 缺 `is_stage`，外部 `*_stage` 對話仍自動識別），再傳給 `_do_post_turn(..., is_stage=effective_is_stage)`。
- **跨進程 `web_stage` 最近活躍紀錄（給 Phase 2 使用）**：
  - 新增輕量模組 `src/kokoro_link/application/services/stage_presence_store.py`（比照 `self_repetition_store.py`，使用 `app_runtime_settings` 前綴 `last_stage_turn:`）：
    - `write_last_stage_turn(repo, character_id, *, at: datetime, source: str)`：每當 `is_stage=True` 的聊天回合完成回覆時 fail-soft 寫入 `{"at": iso_utc, "source": source}`。
    - `read_last_stage_turn(repo, character_id) -> tuple[datetime, str] | None`：讀取最近一次同場互動時間與來源（支援 `web_stage` 與所有外部 `*_stage`）。

#### 5.3 `StageCopresenceContext` 推導與 `post_turn` Prompt 條件區塊
- 新增不可變值物件 `StageCopresenceContext(current_activity: ScheduleActivity, judged_at: datetime)` 於 `domain/value_objects/ongoing_interaction.py`。
- 在 `ChatService._do_post_turn`：
  - 先跑既有 `crossing = await self._derive_boundary_crossing(...)`。
  - 若 `crossing is None` 且 `is_stage` 為 `True`，呼叫新方法 `_derive_stage_copresence(character=..., turn_messages=..., local_tz=...)`：
    - 以 `assistant_msg.created_at` 為 `judged_at`（同 `_derive_boundary_crossing`，不依賴 worker 牆鐘）。
    - 查詢 `current = await schedule_service.resolve_activity_at(character, judged_at, local_tz=local_tz)`。
    - 當 `current is not None`、`not current.memorialized`、且 `not is_confirmed_shared_with_operator(current)` 時回傳 `StageCopresenceContext(current_activity=current, judged_at=judged_at)`；否則回傳 `None`（收斂條件：一旦當前時段標為 `operator_confirmed_shared`，後續回合即不再觸發）。
  - 透過 `_accepts_keyword` 守衛，僅在非 `None` 時以 `stage_copresence=stage_copresence` 傳入 `PostTurnProcessorPort.process(...)`。
- 在 `infrastructure/post_turn/llm_processor.py`：
  - `process()` 與 `_build_prompt()` 新增可選參數 `stage_copresence: StageCopresenceContext | None = None`。
  - 當 `boundary_crossing is None` 且 `stage_copresence is not None` 時：
    - 重用 `processor.txt` 既有佔位 `${boundary_section}` 與 `${boundary_rule}`（不改模板結構，非同場與未觸發時輸出 100% 逐字不變）。
    - `_render_stage_copresence_section` 告知模型：
      - 「目前正在同場互動（面對面共處）：現在是 `{HH:MM}`，原定 `{start}–{end}` 是「`{description}`」（`id={id}`，地點：`{location}`），目前標記為角色獨處或未確認共同參與。」
      - 引導模型依實際對話以 `schedule_adjustments` 反映現場：
        1. **對方一起加入原定活動**：對該 `id` 輸出 `modify`，將 `operator_involvement` 設為 `"operator_confirmed_shared"`（必要時更新 `description`／`location`）。
        2. **兩人正在現場一起做別的事、沒照原定獨處行程走**：輸出 `add`（從 `{HH:MM}` 或實際開始時間到估計結束時間，不確定則估到現在之後 30 分鐘；`operator_involvement="operator_confirmed_shared"`；`location` 填寫實際共處地點，**不可填「線上聊天」**），並對原定 `id` 輸出 `modify`（延後或縮短）或 `remove`（不再進行）——同時明確提醒「若 `add` 與原活動同起點卻未 `modify`/`remove`，原活動會把新增段吞掉」。
        3. **對話顯示角色實際上正獨自進行該活動（例如關門洗澡）或看不出來**：不調整（回傳 `[]`）。
    - `${boundary_rule}` 填入 `_STAGE_COPRESENCE_RULE`（「例外：上方出現「目前正在同場互動」區段時，依該區段的說明判斷並輸出。」）。

---

### Phase 2：同場主動訊息（`I-05`）

#### 5.4 同場主動狀態判定（`ProactiveDispatcher._resolve_proactive_interaction_mode`）
- 對於 `PENDING_FOLLOW_UP`、`SCHEDULED_PROMISE`、`ADMIN_REACTIVATION`，固定回傳 `"messaging"`（維持原本提醒／召回語義）。
- 對常規主動觸發（`SCHEDULED_TICK`、`IDLE_FOLLOWUP` 等），讀取三個輕量事實：
  1. `latest_stage`：`max` of `(_recent_stage_activity` 跨 `*_stage` 對話串最新 CHAT 訊息, `stage_presence_store.read_last_stage_turn` 的 `web_stage` 紀錄)。
  2. `latest_messaging_at`：最近一則**非 `*_stage`** 外部通道或非 stage web 的聊天訊息時間（若最新一則跨通道訊息不在 `stage` 且時間晚於 `latest_stage`，代表玩家已切回遠距手機傳訊）。
  3. `current_activity`：當前時段活動。
- 滿足下列**任一條件**且玩家未切回遠距傳訊（`not switched_to_messaging`）即判定 `proactive_mode = "stage"`，否則 `"messaging"`：
  - **條件 1（實體共同行程）**：`current_activity is not None` 且 `is_confirmed_shared_with_operator(current_activity)` 且非純線上遠距聊天（`_is_online_only_activity(current_activity)` 為 `False`，排除例如 `location` 為「線上聊天／online」的遠距聊天補寫段）。
  - **條件 2（2 小時內近期同場延續）**：`latest_stage` 存在且 `0 <= (now - latest_stage_at) <= timedelta(hours=2)`。
- 靜置門檻：
  - `HeuristicProactiveGate.check` 新增可選參數 `min_idle_minutes: float | None = None`（預設 `None` → 沿用 `_MIN_IDLE_MINUTES = 10.0`）。
  - `proactive_mode == "stage"` 時傳入 `min_idle_minutes=15.0`（`STAGE_PROACTIVE_MIN_IDLE_MINUTES`）。
  - 安靜時段、`quiet_activity`（睡眠／就寢）、`daily_limit`、`cooldown`、`low_energy`、`_is_playing_a_scene`、`_pre_delivery_freshness_block_reason` 全部照常生效。

#### 5.5 通道綁定解析與投遞優先順序（鎖定決策 #1、#2）
- **`eligible_binding.py`**：
  - `list_eligible_proactive_bindings(..., interaction_mode: str = "messaging")` 與 `find_eligible_proactive_binding(..., interaction_mode: str = "messaging")`：
    - `interaction_mode == "messaging"`（預設）：篩選 `account.enabled and not account.is_stage`（與現狀 100% 相同）。
    - `interaction_mode == "stage"`：篩選 `account.enabled and account.is_stage` 且 `binding.enabled and binding.accepts_proactive`（按 `binding.updated_at` 降冪，優先最近互動的 Telegram／WhatsApp 等同場頻道）。
- **`ProactiveDispatcher.evaluate` 投遞分流（當 `proactive_mode == "stage"`）**：
  1. 先呼叫 `find_eligible_proactive_binding(..., interaction_mode="stage")`。
  2. **命中外部同場綁定**：設定 `stage_external_target = (binding, account)`、**關閉本次 `web_enabled`**（只發外部同場頻道，不重複寫 `source="web"`；WebUI 透過 `I-39` 統一時間軸讀取 `<platform>_stage` 同步顯示）、不查 `hosted_target`（避免誤送遠距 hosted 通道）。
  3. **無外部同場綁定**：若 `character.accepts_web_proactive` 為 `True`，則只發 WebUI（`_deliver_web` 寫入 `source="web"` 並發送 SSE／未讀通知）。
  4. **兩者皆無**：記錄 `ProactiveOutcome.NO_BINDING` 結束，**絕不退回一般 `messaging` 外部頻道**。
- **`LocalMessagingProactiveDeliveryAdapter._deliver`（`local_adapter.py`）**：
  - 建立或自癒對話時：`source = f"{account.platform.value}_stage" if account.is_stage else account.platform.value`（確保外部同場主動訊息落在 `<platform>_stage` 對話串）。
  - 傳送格式分流：
    - `account.is_stage`：呼叫 `send_stage_outbound`（包 `prepare_stage_outbound_messages`，保留 Telegram `<blockquote><i>動作</i></blockquote>`／`<i>（動作）</i>` 與 WhatsApp `_動作_`，不拆多氣泡、不剝離 `*...*`）。
    - `not account.is_stage`：維持原 `send_segmented_outbound`（100% 不變）。
  - 落庫訊息內容維持標準 `*動作*` 純文字，並帶上一致的 `created_at` 時間戳。

#### 5.6 同場主動 Prompt 語境（Python 側條件注入，不動 baseline template）
- `ProactiveContext`（`contracts/proactive.py`）新增欄位 `interaction_mode: str = "messaging"`。
- **`LLMProactiveIntentionJudge`（`llm_intention_judge.py`）**：
  - 當 `context.interaction_mode == "stage"`，於 `interaction_block` 尾端追加 `_STAGE_PROACTIVE_JUDGE_LINES`：告知審核員兩人此刻正處於同一空間共處，對方剛安靜一陣子（≥ 15 分鐘）；評估「現場自然開口、遞個東西、分享眼下小觀察或輕聲確認」是否自然有動機，不要以「人在旁邊不該傳簡訊」作為拒絕理由。
- **`LLMProactiveDecider`（`llm_decider.py`）**：
  - 當 `context.interaction_mode == "stage"`：
    - 跳過手機遠距向的 `rhythm_card_line`（避免抽到「傳自拍／問下班了嗎」類遠距牌），改由同場語境引導自然現場起手。
    - 於 `decider_instructions` 之後追加 `_STAGE_PROACTIVE_DECIDER_FRAMING`（比照 `contact_debt_due` 位置）：明確覆寫第 3 條手機禁令，改為**面對面同場互動**——可帶簡短自然的第一人稱 `*...*` 動作／神情描寫＋口語對話（遵守既有同場第一人稱規則與去 AI 腔紀律），**單段連貫輸出、不要拆成多則手機氣泡**，且禁止「傳訊息給你」「看手機」等遠距措辭。
- `ProactiveAttempt.metadata` 補記 `"interaction_mode": proactive_mode`，方便日後診斷匯出與觀察。

#### 5.7 前端同場綁定主動開關（`ChannelBindingsPanel.vue` + 三語系 i18n）
- 移除 `ChannelBindingsPanel.vue` 中 `account.interaction_mode !== 'stage'` 對 `🔔/🔕`（`accepts_proactive`）按鈕與標籤的隱藏條件，讓 `stage` 綁定也能獨立開關「接收同場主動訊息」。
- 更新 `channelBindingsPanel.bindings.stageProactiveDisabledHint`（`zh-TW`、`en-US`、`ja-JP`），改為說明「開啟鈴鐺後，此同場頻道會在角色與你共處同場時接收同場主動互動；一般遠距手機主動訊息仍只會發送到一般傳訊頻道」。

---

## 6. 受影響元件

| 檔案 | 階段 | 改動摘要 |
|---|---|---|
| `src/kokoro_link/domain/entities/schedule.py` | 1B | 新增 `is_confirmed_shared_with_operator` |
| `src/kokoro_link/domain/value_objects/ongoing_interaction.py` | 1A/1B | `schedule_yields_to_conversation` 改用 `is_confirmed_shared_with_operator`；新增 `StageCopresenceContext` |
| `src/kokoro_link/infrastructure/prompt/sections/schedule.py` | 1B | 重用 domain 的 `is_confirmed_shared_with_operator` |
| `src/kokoro_link/application/services/stage_presence_store.py` | 1A | 新增輕量 `last_stage_turn:` KV 讀寫（跨進程支援 `web_stage`） |
| `src/kokoro_link/application/services/post_turn_runner.py` | 1A | payload 新增可選 `is_stage: bool = False`（向後相容） |
| `src/kokoro_link/application/services/chat_service.py` | 1A | 貫穿 `is_stage`、寫入 `last_stage_turn`、新增 `_derive_stage_copresence` 並傳給 `post_turn` |
| `src/kokoro_link/contracts/post_turn.py` | 1A | `PostTurnProcessorPort.process` 新增可選 `stage_copresence` |
| `src/kokoro_link/infrastructure/post_turn/llm_processor.py` | 1A | 渲染 `_render_stage_copresence_section` 與 `_STAGE_COPRESENCE_RULE` |
| `src/kokoro_link/contracts/proactive.py` | 2 | `ProactiveContext` 新增 `interaction_mode: str = "messaging"`；`ProactiveGatePort.check` 新增可選 `min_idle_minutes` |
| `src/kokoro_link/infrastructure/proactive/heuristic_gate.py` | 2 | 支援 `min_idle_minutes` 覆寫（預設沿用 10 分鐘） |
| `src/kokoro_link/application/services/proactive_delivery/eligible_binding.py` | 2 | 新增 `interaction_mode` 篩選參數（`"messaging"` vs `"stage"`） |
| `src/kokoro_link/application/services/outbound_message_segments.py` | 2 | 抽出 `send_stage_outbound`（共用 `prepare_stage_outbound_messages` 發送流程） |
| `src/kokoro_link/application/services/proactive_delivery/local_adapter.py` | 2 | `account.is_stage` 時走 `send_stage_outbound` 並落庫至 `<platform>_stage` |
| `src/kokoro_link/application/services/proactive_dispatcher.py` | 2 | `_resolve_proactive_interaction_mode`、15m 靜置、同場投遞分流（外部 stage 優先 → WebUI → 不跨去 messaging） |
| `src/kokoro_link/infrastructure/proactive/llm_intention_judge.py` | 2 | `interaction_mode="stage"` 條件注入 `_STAGE_PROACTIVE_JUDGE_LINES` |
| `src/kokoro_link/infrastructure/proactive/llm_decider.py` | 2 | `interaction_mode="stage"` 條件注入 `_STAGE_PROACTIVE_DECIDER_FRAMING`（覆寫手機禁令、跳過遠距牌） |
| `frontend/src/components/ChannelBindingsPanel.vue` + 3 locales | 2 | 開放 `stage` 綁定切換 `accepts_proactive`（`🔔/🔕`）並更新提示文案 |

---

## 7. 遷移與相容性計畫

- **資料庫**：零 migration；不觸碰任何既有表結構與資料列。
- **佇列相容**：舊進程入列的 `post_turn` job 若缺 `is_stage`，`PostTurnHandler` 預設 `False`，且 `run_post_turn_for_record` 仍會以 `conversation.source.endswith("_stage")` 補回外部同場辨識。
- **既有行為不回歸**：非同場（`messaging`）的聊天 prompt、`post_turn` prompt、主動訊息 prompt 與投遞路徑維持逐字一致。
- **既有生產綁定**：Jc 的 `telegram (stage)` 綁定目前 `accepts_proactive=false`；上線後由 owner 於角色頻道設定頁點開 `🔔` 即可啟用 Telegram 同場主動訊息。

---

## 8. 測試計畫

### Phase 1 單元測試
- **T1（方向 B）**：`schedule_yields_to_conversation` 對 `operator_wish` 與 `operator_invite_pending` 回 `True`，對 `operator_confirmed_shared` 回 `False`。
- **T2（方向 A 推導）**：`is_stage=True` 時，中段進入單人行程、停頓 > 15 分鐘跨節、或落在 `operator_wish` 時段，`_derive_stage_copresence` 回傳 `StageCopresenceContext`；若當前已是 `operator_confirmed_shared` 或已 `memorialized`，回傳 `None`（收斂）；若已觸發 `BoundaryCrossing`，優先用 `BoundaryCrossing` 不重複注入。
- **T3（分散式 Worker 路徑）**：`PostTurnEnqueuer` → `PostTurnHandler` → `run_post_turn_for_record` 正確傳遞 `is_stage=True`（含 `web_stage` 與 `telegram_stage`），缺欄位的舊 payload 不報錯且外部 `*_stage` 仍識別。
- **T4（Prompt 渲染與不動性）**：`LLMPostTurnProcessor._build_prompt` 在 `stage_copresence=None` 時與改動前逐字一致；非 `None` 時包含「目前正在同場互動」區塊、活動 id、時間與防重疊吞併提示。
- **T5（端到端寫回與 Undo）**：模擬同場 `post_turn` 輸出 `modify` / `add+remove` 後行程更新為 `operator_confirmed_shared`，且 `TurnUndoService` 可正確還原當日行程。

### Phase 2 單元測試
- **T6（同場狀態判定）**：
  - 實體 `operator_confirmed_shared` → `"stage"`；`location="線上聊天"` → `"messaging"`。
  - 2 小時內 `telegram_stage` 或 `web_stage`（KV）且無更新的非 stage 訊息 → `"stage"`；超過 2 小時 → `"messaging"`；期間玩家切回一般 `telegram` 發訊 → 立即回 `"messaging"`。
  - `SCHEDULED_PROMISE` / `PENDING_FOLLOW_UP` / `ADMIN_REACTIVATION` 一律維持 `"messaging"`。
- **T7（15 分鐘靜置與安全閘門）**：同場模式 12 分鐘被擋、16 分鐘放行；睡眠行程與安靜時段仍被擋。
- **T8（投遞優先順序，鎖定決策 #1/#2）**：
  - 有啟用且 `accepts_proactive=True` 的外部 `stage` 綁定 → **只發外部同場頻道**（不呼叫 `_deliver_web`），以 `prepare_stage_outbound_messages` 渲染 Telegram HTML／WhatsApp `_..._`，落庫至 `<platform>_stage`。
  - 無外部 `stage` 綁定、有 `accepts_web_proactive=True` → 退回 `_deliver_web`（不送一般 `messaging` 綁定）。
  - 無外部 `stage` 綁定且 `accepts_web_proactive=False` → `NO_BINDING`（絕不送一般 `messaging` 綁定）。
  - 非同場模式（`"messaging"`）→ 絕不送外部 `stage` 綁定，維持現狀。
- **T9（Prompt 渲染與不動性）**：`interaction_mode="messaging"` 時 `intention_judge` 與 `decider` prompt 逐字不變；`interaction_mode="stage"` 時注入同場語境、覆寫手機禁令、跳過遠距 `rhythm_card`。
- **回歸與檢查**：`test_post_turn_boundary_crossing.py`、`test_ongoing_interaction.py`、`test_dedicated_copresence_channel.py`、`test_proactive_dispatcher*.py`、`test_heuristic_gate.py`、`prompt_golden/`、`frontend` `npm run build`、`atlas_check.py`、`fork_delta_check.py`。

---

## 9. 部署狀態

- **Current Status:** `Implemented`（Phase 1 & Phase 2 完成本地實作與測試，待 commit／push／GHCR／Coolify 部署與驗收）。
- **預計部署方式**：確認後依序實作 Phase 1 → Phase 2，跑齊測試與 `npm run build` → scoped `local:` commit → push `local/customizations` → 等 GHCR immutable digest → 更新 Coolify 4 個 app 角色（零 migration）→ 驗證健康檢查、單一 Telegram polling lock 與上線後由 owner 開啟 `telegram (stage)` 綁定的 `🔔` 開關試玩。

---

## 10. 實作清單（待 Owner 明確確認後依序執行）

1. [x] **Phase 1B**：`domain/entities/schedule.py::is_confirmed_shared_with_operator`＋`schedule_yields_to_conversation` 改用之＋`sections/schedule.py` 重用。
2. [x] **Phase 1A**：`stage_presence_store.py`、`StageCopresenceContext`、`PostTurnEnqueuer` / `PostTurnHandler` / `ChatService` 貫穿 `is_stage` 與 `_derive_stage_copresence`、`PostTurnProcessorPort` & `LLMPostTurnProcessor` 渲染同場區塊。
3. [x] **Phase 1 測試**：新增 `tests/unit/test_stage_schedule_writeback.py` 並跑通既有行程／post-turn／golden 回歸。
4. [x] **Phase 2 後端**：`ProactiveContext.interaction_mode`、`HeuristicProactiveGate` `min_idle_minutes`、`eligible_binding.py` 雙模式、`send_stage_outbound`＋`LocalMessagingProactiveDeliveryAdapter` 同場分支、`ProactiveDispatcher` 同場判定／15m 靜置／投遞優先順序、`LLMProactiveIntentionJudge` & `LLMProactiveDecider` 同場語境。
5. [x] **Phase 2 前端**：`ChannelBindingsPanel.vue` 開放 `stage` 綁定 `accepts_proactive` 開關＋更新三語系 i18n 文案。
6. [x] **Phase 2 測試與建置**：新增 `tests/unit/test_stage_proactive_messaging.py`、跑齊主動訊息與全套相關單元測試、`frontend` `npm run build`。
7. [x] **文件同步**：更新 `docs/atlas/flows/chat-turn.md`、`docs/atlas/flows/proactive-message.md`、`docs/atlas/change-map.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md`、本文件 Status；通過 `atlas_check.py` 與 `fork_delta_check.py`。
8. [ ] **發布與驗證**：scoped `local:` commit → push → GHCR immutable digest → Coolify 4-role app-only 部署與驗證 → 更新 `UPDATE_PROGRESS_LOG.md` 與 `.codex-round.md`（若無未提交衝突）→ 請 owner 於 UI 點開 `telegram (stage)` 綁定之 `🔔` 並試玩。
