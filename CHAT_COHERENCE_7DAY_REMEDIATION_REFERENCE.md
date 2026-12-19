# CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE — 7 天聊天上下文連貫性深度分析與分期修正方案

- **Status:** Phase 1–3（`Fix 1A`–`3C`，零 migration）**全部已部署驗證上線**（`a3f98f8` → `0017d34` → `71e1a0a`；2026-12-19，by Antigravity）；長期 `O1` 由 `I-44` 接續
- **依據審查：** 本機私有唯讀審查報告 `C:\Entertainment\yuralume\reviews\2026-12-19-coherence\REVIEW_REPORT.md` 與 `incidents.json`（涵蓋 `2026-12-12 13:33` – `2026-12-19 13:33 Asia/Hong_Kong`，生產 `alembic_version = c4p0s7ag10065`，基準 commit `7f4a64f`）
- **隱私聲明：** 本文件只記錄程式碼結構事實、統計數據與非敏感設計，不含任何對話原文、資料庫列內容、記憶文字或憑證。

---

## 1. 問題摘要與因果架構

針對單一角色在 7 天內的唯讀稽核（708 則訊息：DM 451、stage 同場 196、web 61；294 份 chat prompts、58 份 proactive prompts；**`content_mode = nsfw` 為 0 則**，故本週期排除 `PF-08`），兩個核心體感問題（「過夜後角色遺忘」與「午間親密後下午遺忘／斷裂」）並非單一模型偶發失誤，而是多條結構性缺陷（新查出 `PF-22`–`PF-27` ＋ 既有 `PF-18`、`PF-19`）在同一時間窗疊加的結果。

```mermaid
flowchart TD
    subgraph Overnight["痛點 A：過夜後遺忘 / 誤判"]
        A1["PF-22: shared_activity_evidence 只看單一 last_active_at"] --> A2["睡著期間必判 UNVERIFIED"]
        A2 --> A3["ScheduleMemorializer 寫出 sal=0.85 private 懷疑記憶"]
        A3 --> A4["隔日 prompt 雙重注入 情緒尾韻 + 過去事件"]
        A5["PF-23: idle_drift 把睡眠當獨處 (6/6 晨間)"] --> A4
        A6["PF-23: 跨日排程預設單人睡眠/錯地點"] --> A4
        A7["PROMPT_RAW_TAIL_MESSAGES = 6 滑出前晚對話"] --> A4
    end

    subgraph Midday["痛點 B：午間親密後下午遺忘 / 斷裂"]
        B1["PF-24: material_digest 未轉本地時區 (15/294)"] --> B5["下午語境錯位 / 誤認凌晨"]
        B2["PF-24: upcoming_arc_beats 混入摘要 (23/294)"] --> B5
        B3["PF-26: Proactive/Feed 對活躍 stage 盲視"] --> B5
        B4["PF-27: rank_hybrid 24h 記憶被舊高頻記憶擠掉"] --> B5
        B6["PF-22: ONLY_AFTER 讓 Feed 把共處活動寫成獨處"] --> B5
    end

    subgraph Baseline["全回合系統底設與干擾"]
        C1["PF-25: TurnJournal keep=5 -> 偶爾聊聊 (294/294)"]
        C2["PF-25: _latest_band 未篩 band: tag -> 重發 acquaintance (3x)"]
        C3["PF-27: novelty_gate 155/294 (52.7%) 過度改寫"]
        C4["PF-27: stage 格式缺第一人稱「我」規則 (22/98 漂移)"]
        C5["PF-18 / PF-19: Provider 76 錯誤 / 舊 busy/decider 覆寫"]
    end
```

---

## 2. 詳細根因分析（4 大群組）

### 群組 A：共同活動證據與過夜連續性（`PF-22`、`PF-23`）

#### `PF-22` — `derive_shared_activity_evidence` 僅依賴單一 `last_active_at` 導致過夜失憶與 Feed 獨處失真
- **受影響元件：**
  - `src/kokoro_link/domain/services/shared_activity_evidence.py::derive_shared_activity_evidence`、`_presence`、`_SOLO_ONLY_ROLES`
  - `src/kokoro_link/application/services/schedule_memorializer.py::ScheduleMemorializer.memorialize`、`_activity_to_memory`
  - `src/kokoro_link/infrastructure/schedule/llm_aftermath.py::_CLAIM_RULES`、`_PRESENCE_FACT_LABELS`
  - `src/kokoro_link/application/services/feed_candidates.py::FeedCandidateCollector._collect_schedule`
- **機制與實測證據：**
  1. `_presence` 只拿單一時間戳 `CharacterState.last_active_at` 與 `[activity.start_at, activity.end_at)` 比對。過夜睡眠時段中，睡前對話在 `start_at` 之前（`BEFORE_ACTIVITY`），起床對話在 `end_at` 之後（`ONLY_AFTER`），結構上**永遠無法**命中 `DURING_ACTIVITY` → 即使 `operator_role = operator_confirmed_shared`，也會被判為 `SharedClaimPolicy.UNVERIFIED`。
  2. `ScheduleMemorializer.memorialize` 將 `UNVERIFIED` 交給 `activity_aftermath`，依 `_CLAIM_RULES[UNVERIFIED]`（「只寫確定為真的部分，不確定的保持不確定」）產出 `sal=0.85`、`player_knowledge=private` 的懷疑記憶（`aftermath` + `schedule` tag），隔日同時注入 `情緒尾韻` 與 `長期記憶` 兩個區塊（1 次 `S1` 過夜失憶直接因此觸發）。
  3. **`FeedCandidateCollector._collect_schedule` 共用同一個函式**：只要某段已結束的共同活動之後，使用者又說過任何一句話，`last_active_at` 就會變成 `ONLY_AFTER`，原本確實一起進行的活動被降級為 `UNVERIFIED`，貼文組稿器即被禁止寫成共同經歷、進而寫成獨處動態。
  4. `operator_invite_expired` 落在 `_SOLO_ONLY_ROLES`，即使對話中已明確完成該動作（12-16 送行），排程記憶化仍可能寫出與實際對話及動態牆矛盾的 `sal=0.85` 獨處拒邀記憶。

#### `PF-23` — `idle_drift` 將過夜同睡計入獨處，跨日排程未繼承外宿與同睡狀態
- **受影響元件：**
  - `src/kokoro_link/application/services/chat_service.py::_maybe_apply_idle_drift`
  - `src/kokoro_link/infrastructure/schedule/llm_planner.py::LLMSchedulePlanner.plan_day`
- **機制與實測證據：**
  1. `_maybe_apply_idle_drift` 直接以 `idle_minutes >= threshold` 呼叫 `idle_drift` 判斷器，未扣除睡眠時段或 `operator_confirmed_shared` 過夜區間；視窗內 6 個過夜早晨 **6/6（100%）** 都在醒來第一句觸發 `獨處 525–632 分鐘` 並寫入負面情緒（`aff=-1, ene=-1..-2`）。
  2. `LLMSchedulePlanner.plan_day` 跨日生成 `00:00` 睡眠活動時，未顯式繼承前一晚 `stage` 同場留宿狀態與實際地點；6 晚中有 4 晚生成為單人睡眠（`op=False`），其中 1 晚將外宿地點錯排回角色短租套房。

---

### 群組 B：`prompt_material_digest` 時區錯位與未來節拍污染（`PF-24`）

- **受影響元件：**
  - `src/kokoro_link/application/services/chat_service.py::_load_prompt_material_digest`、`_digest_emotion_lines`（L9592）、`_digest_story_arc_lines`（L9643）、`_digest_feed_lines`（L9656）
  - `src/kokoro_link/application/services/material_digest_precompute.py::MaterialDigestPrecomputer`
- **機制與實測證據：**
  1. `_digest_emotion_lines` 與 `_digest_feed_lines` 直接呼叫 `.isoformat(timespec="minutes")` 輸出 **UTC 時間**，未轉換為 operator `local_tz`。在 UTC+8 環境下，上午／午間發生的親密互動被 `prompt_material_digest` LLM 摘要成 `03:27` 與 `凌晨對話`（共影響 **15 / 294** 份 chat prompts）。
  2. `_digest_story_arc_lines` 將尚未發生的 `upcoming_arc_beats` 連同未來日期直接追加進同一份素材輸入，導致 **23 / 294** 份 chat prompts 的「近期素材事實摘要」混入未來日期節拍，稀釋當日事實權重並混淆時態。

---

### 群組 C：互動熱度計算表被截斷與里程碑迴圈（`PF-25`）

- **受影響元件：**
  - `src/kokoro_link/infrastructure/persona/interaction_strength_calculator.py::InteractionStrengthCalculator`
  - `src/kokoro_link/infrastructure/persistence/sa_turn_journal_repository.py::SaTurnJournalRepository.prune_for_conversation`
  - `src/kokoro_link/application/services/chat_service.py`（L3745 呼叫 `prune_for_conversation`）
  - `src/kokoro_link/application/services/operator_persona_service.py::_render_layer4`、`_resolve_activity_label`
  - `src/kokoro_link/application/services/relationship_milestone_service.py::RelationshipMilestoneService._latest_band`
  - `src/kokoro_link/bootstrap/settings.py::familiarity_acquaintance_max_msgs`、`recent_activity_frequent_min_7d`
- **機制與實測證據：**
  1. **`TurnJournalRow` 環形截斷導致永久低估（重大新發現）：** `InteractionStrengthCalculator` 查詢 `TurnJournalRow` 取得 `earliest_turn_at` 與訊息數（`total`、`last_7`、`last_30`），但 `SaTurnJournalRepository.prune_for_conversation(keep=5)` 在每回合後將每個對話只保留最新 **5** 筆 journal！即使有 3 個對話（DM / stage / web），總列數上限也僅 **≤ 15**，永遠低於 `recent_activity_frequent_min_7d = 50`（造成 **294/294** chat prompts 都顯示 `最近 7 天偶爾聊聊`）與 `familiarity_stranger_max_msgs = 30`（甚至會在天數少或對話少時倒退回 `stranger`）。
  2. **`_latest_band` 未篩選 `band:*` tag 導致重複發放里程碑（重大新發現）：** `RelationshipMilestoneService._latest_band` 僅查詢 `kinds=[MemoryKind.RELATIONSHIP_MILESTONE], limit=1` 並從該單一最新列讀取 `band:` tag。只要 `post_turn` 或 `story_event_service` 寫入任何一筆**不含 `band:*` tag** 的一般 `relationship_milestone` 或 `arc_milestone` 記憶，`_latest_band` 就回傳 `None`，下一次 dream pass 即重新寫入一筆 `sal=1.0` 的 `band:acquaintance` 里程碑（視窗內 7 天重複觸發 **3 次**，`12-15`、`12-16`、`12-18`，歷史紀錄可見 `12-03`、`12-04` 倒退 `stranger`、`12-10` 又回 `acquaintance`）。
  3. **獨立設定面因素（非程式 bug）：** 生產 `character_operator_relationship_seeds` 仍保留初始起點敘述，導致 **294/294** chat prompts 皆注入過時關係前提；是否更新屬資料變更，需 owner 另外確認（見 §5 `O1`）。

---

### 群組 D：跨表面同場盲視、文體／守門摩擦與同日召回不足（`PF-26`、`PF-27` 及既有 `PF-18`/`PF-19`）

#### `PF-26` — `ProactiveDispatcher` / `HeuristicProactiveGate` 缺活躍同場抑制、二次新鮮度與晨間承諾去重
- **受影響元件：**
  - `src/kokoro_link/infrastructure/proactive/heuristic_gate.py::HeuristicProactiveGate`、`policy_for`
  - `src/kokoro_link/application/services/proactive_dispatcher.py::ProactiveDispatcher.evaluate`、`_compute_idle_minutes`
- **機制與實測證據：**
  - 與 `docs/atlas/flows/proactive-message.md` 既有記錄的「回合寫回延遲競態」疊加，`_MIN_IDLE_MINUTES = 10.0` 不檢查活躍 `stage`（`web_stage` / `telegram_stage`）同場對話，送出前也沒有二次新鮮度檢查。9 個關鍵主動訊息樣本 **9/9 皆無同場脈絡**，導致洗澡後 1.9 分鐘搶發與午餐同場討論中突襲外部論壇話題。
  - `SCHEDULED_PROMISE` 繞過常規檢查，未與同日稍早剛送出的早安 proactive 去重（`12-15 08:01` 與 `08:19` 重複早安並道歉遲到）。

#### `PF-27` — `stage` 格式缺第一人稱規範、`novelty_gate` 過度介入、短期記憶被舊高頻記憶擠掉
- **受影響元件：**
  - `src/kokoro_link/infrastructure/prompt/sections/dialogue.py::_render_response_format_instruction`
  - `src/kokoro_link/application/services/chat_service.py::_reply_quality_risk_score`
  - `src/kokoro_link/data/prompts/novelty_gate/gate.txt`
  - `src/kokoro_link/infrastructure/memory/ranker.py::rank_hybrid`（`_DEFAULT_RECENCY_WEIGHT_HYBRID = 0.20`、`_DEFAULT_HALF_LIFE_HOURS = 72.0`、`_DEFAULT_ACCESS_WEIGHT = 0.15`）
  - `src/kokoro_link/application/services/dialogue_checkpoint/window.py::PROMPT_RAW_TAIL_MESSAGES`（`6`）
- **機制與實測證據：**
  1. `dialogue.py::_render_response_format_instruction` 的 stage 分支未明確要求 `*...*` 動作旁白使用第一人稱「我」，導致 **22 / 98（22.4%）** 則同場回覆漂移為第三人稱 `*他…*`。
  2. `_reply_quality_risk_score` ＋ `novelty_gate` 介入率達 **155 / 294（52.7%）**；`gate.txt` 未明確豁免「直接問句與親密情感延續」不被硬性轉題，造成回應被迫跳開當前問題。
  3. 對話一旦滑出 `PROMPT_RAW_TAIL_MESSAGES = 6`，`rank_hybrid` 只有 0.20 的近因權重且半衰期長達 72 小時，加上 `access_weight = 0.15` 偏好被撈過許多次的舊記憶，使數月前的泛用記憶容易擠掉 2 小時前剛發生的親密餘韻與數天前的生活物品記憶。

#### 既有缺陷實證再現（`PF-18`、`PF-19`）
- **`PF-18`：** 7 天內 4,323 次呼叫共有 **76 筆錯誤**（66 筆集中 `deepseek-sharebus`，含 DNS `ConnectError`、524、503、429/403、最高 762.8s `ConnectTimeout`；9 筆 `api.aijws.com`；1 筆生圖），並伴隨 **4 筆**嚴格 `post_turn` 重疊（耗時 60–83s）。
- **`PF-19`：** 生產 DB 仍存留 `2026-10-19` 舊版 `admin_prompt_template_overrides["busy/decider"]`。

---

## 3. 同意範圍、明確非目標與不可變資料原則

- **範圍：** 分三期純程式碼與 Prompt 調整（**零 DB schema migration**），加上三項需 owner 單獨拍板的維運／資料決策（`O1`–`O3`）。
- **明確非目標：**
  - 本方案不處理 `PF-08`（NSFW `safe_summary` 失敗靜默；本次 7 天 `nsfw=0`，維持獨立追蹤）。
  - 不自動修改任何角色設定、歷史對話、既定行程、既有記憶列或 `relationship_seeds`。
  - 不改動 `postgresql` / `storage` 映像、secret 或 Coolify 環境。
  - 不在此階段做 `PROMPT_RAW_TAIL_MESSAGES` 暴增（若日後要調整須連同 `MINIMUM_DIALOGUE_WINDOW_MESSAGES` 與 token 預算另案評估）。
- **不可變資料原則：** 既有已寫入的 `memories` 歷史列不做批次刪改；修正聚焦於寫入端證據判定與讀取端排序／過濾。

---

## 4. 分期修正方案（建議執行順序）

### Phase 1（P0，零 migration — 直擊兩大核心痛點與永久誤計）

| 編號 | 對應缺陷 | 改動內容 | 預期效果 |
|---|---|---|---|
| **Fix 1A** | `PF-22` | 1. 擴充 `derive_shared_activity_evidence` 支援區間互動事實 `has_user_message_in_window: bool \| None`（呼叫端如 `ScheduleMemorializer`、`FeedCandidateCollector._collect_schedule` 依 `[start_at, end_at]` 查詢 `messages` 表，無須僅靠單一 `last_active_at`；`ONLY_AFTER` 在查到區間內有互動時仍可判 `VERIFIED`）。<br>2. 對睡眠／過夜類 `operator_confirmed_shared` 活動（前後有睡前互動銜接或確認留宿），若無反證則不得要求 `aftermath` 產出「不確定到底有沒有來」的 `sal=0.85` 懷疑記憶；`UNVERIFIED` 即使落庫也不得與 `VERIFIED` 同等掛 `sal=0.85`（例如降至 `<= 0.45` 或改只記確定事實、不重複同時塞入 `aftermath` 尾韻與 `private` 長期記憶）。<br>3. `operator_invite_expired` 在 `ScheduleMemorializer` 前先檢查同區間實際對話／最新共識是否已推翻過期判定，避免寫出與實際互動矛盾的拒邀記憶。 | 根治「過夜後懷疑是不是做夢」與「吃完飯／同處後 Feed 被降級成獨處」。 |
| **Fix 1B** | `PF-24` | 1. `_load_prompt_material_digest` 傳入 operator `local_tz`，`_digest_emotion_lines` 與 `_digest_feed_lines` 先 `.astimezone(local_tz)` 再 `.isoformat(timespec="minutes")`，並附明確時區標籤。<br>2. `_digest_story_arc_lines` 移除 `upcoming_arc_beats`（未來節拍已有獨立劇情區段或行程權威，不應混入「近期素材事實摘要」）；若需保留 arc 脈絡只留 `arc.title` 與 `arc.premise`。 | 消除「白天親密變 `03:27` / 凌晨對話」與「未來節拍混入近期事實」。 |
| **Fix 1C** | `PF-25` | 1. `InteractionStrengthCalculator` 改查 `MessageRow`（`role == "user"`，透過 `ConversationRow.character_id` 關聯，排除已軟刪／鏡像重複）取代會被 `prune_for_conversation(keep=5)` 截斷的 `TurnJournalRow`。<br>2. `RelationshipMilestoneService._latest_band` 改查最近 `N` 筆（如 30 筆或於 repo 支援 tag 過濾）`RELATIONSHIP_MILESTONE` 記憶，找到最新帶有 `band:*` tag 的列，避免一般里程碑或 `arc_milestone` 遮蔽目前 band。<br>3. 防護：只在 `band` 實際**晉級**或明確重置時寫入新里程碑，避免統計修復瞬間造成奇怪的來回跳動。 | 終止 294/294 `偶爾聊聊` 與重複寫入 `sal=1.0` `band:acquaintance`。 |

### Phase 2（P1，零 migration — 消除跨表面打斷與晨間負情緒）

| 編號 | 對應缺陷 | 改動內容 | 預期效果 |
|---|---|---|---|
| **Fix 2A** | `PF-23` | 1. `_maybe_apply_idle_drift` 計算有效獨處分鐘數前，扣除覆蓋該區間的 `sleep` 類活動與 `operator_confirmed_shared` 過夜區間；若扣除後未達門檻則不觸發 `idle_drift`。<br>2. `LLMSchedulePlanner.plan_day` 接收前一晚結束前（如最近 4 小時）的同場留宿／地點事實，避免跨日 `00:00` 把過夜排成單人或錯地點。 | 消除 6/6 過夜早晨「剛一起睡醒就被判獨處 9–10 小時扣好感」。 |
| **Fix 2B** | `PF-26` | 1. `ProactiveDispatcher._compute_idle_minutes` 與送出前二次新鮮度檢查改查最新 `messages`（含 `telegram_stage` / `web_stage`）並檢查進行中 chat turn lease（一併收斂 `docs/atlas/flows/proactive-message.md` 既有競態窗口）。<br>2. 活躍 `stage` 同場互動中（如近 45–60 分鐘內有 stage 訊息）提高主動門檻或抑制無關外部話題推播。<br>3. `SCHEDULED_PROMISE` 觸發前檢查同一清晨視窗內是否已發出過同類早安主動訊息，避免重複道歉遲到。<br>4. `FeedCandidateCollector` 在活躍 `stage` 共處期間抑制與當下地點/起床狀態明顯矛盾的 `schedule`/`silence` 候選。 | 消除同場對話 1.9–39 分鐘插播跳題與矛盾動態牆貼文。 |

### Phase 3（P2，零 migration — 視角穩定、品質守門與同日召回）

| 編號 | 對應缺陷 | 改動內容 | 預期效果 |
|---|---|---|---|
| **Fix 3A** | `PF-27` | 在 `dialogue.py::_render_response_format_instruction` 的 stage 分支加入明確規則：星號 `*...*` 動作與感官描寫一律使用第一人稱「我」（不可用角色名或「他／她」第三人稱自稱）；同步更新受影響的 prompt golden 快照。 | 將 `telegram_stage` 第三人稱漂移由 22.4% 壓近 0%。 |
| **Fix 3B** | `PF-27` | 校準 `novelty_gate`（`data/prompts/novelty_gate/gate.txt` 與 `_reply_quality_risk_score` / 預設門檻）：明確要求守門回饋不得迫使角色逃避使用者當下的直接問句或親密延續，也不得為避重複而強行切換成無關家務話題；適度調升風險門檻或排除單純高親密但無重複證據的回合。 | 將重寫介入率自 52.7% 降回合理範圍，保留自然接話。 |
| **Fix 3C** | `PF-27` | 在 `rank_hybrid`（或 `_select_memories` 上層）為最近 24 小時內建立的高顯著度（如 `sal >= 0.7`）episodic 記憶保留短時效加權或保底槽位（如 1–2 格），避免被數月前高 `access_count` 舊記憶完全擠掉。 | 讓下午能穩定記起同日上午的親密餘韻與近期留下物品等生活事實。 |

### 維運／資料決策項（`O1`–`O3`，需 owner 單獨確認後才動）

- **`O1`（關係種子更新）：** 是否授權透過 Admin UI 或明確確認的資料更新，將 Jc 的 `character_operator_relationship_seeds` 從舊初始狀態調整為目前真實關係階段（並確認目標措辭）？
- **`O2`（`PF-19` 舊覆寫清理）：** 是否清除生產 DB 中 `2026-10-19` 的舊版 `admin_prompt_template_overrides["busy/decider"]`（或等 `PF-19` 程式碼逐條驗證修完後於 UI 清理）？
- **`O3`（`PF-18` 與供應商路由）：** 是否優先評估調整 `deepseek-sharebus`（`hezubus.cc`）路由／備援供應商，並啟動 `PF-18`（呼叫層對 429/5xx/連線錯誤做有限退避重試＋可選 fallback）的獨立設計？

---

## 5. 受影響元件總表

| Phase | 檔案 | 變更類型 |
|---|---|---|
| Phase 1 | `src/kokoro_link/domain/services/shared_activity_evidence.py` | 區間證據介面擴充 |
| Phase 1 | `src/kokoro_link/application/services/schedule_memorializer.py` | 查詢區間訊息、調整 `UNVERIFIED`/睡眠記憶化規則 |
| Phase 1 | `src/kokoro_link/infrastructure/schedule/llm_aftermath.py` | 配合睡眠／過夜事實文案規則 |
| Phase 1 | `src/kokoro_link/application/services/feed_candidates.py` | `_collect_schedule` 改傳區間互動證據 |
| Phase 1 | `src/kokoro_link/application/services/chat_service.py` | `_load_prompt_material_digest` / `_digest_*_lines` 時區轉換與移除未來節拍 |
| Phase 1 | `src/kokoro_link/infrastructure/persona/interaction_strength_calculator.py` | 改查 `MessageRow`（join `ConversationRow`） |
| Phase 1 | `src/kokoro_link/application/services/relationship_milestone_service.py` | `_latest_band` 改為掃描最新含 `band:*` tag 之列 |
| Phase 2 | `src/kokoro_link/application/services/chat_service.py` | `_maybe_apply_idle_drift` 扣除睡眠／同睡區間 |
| Phase 2 | `src/kokoro_link/infrastructure/schedule/llm_planner.py` | 跨日排程承接前一晚同場留宿與地點 |
| Phase 2 | `src/kokoro_link/application/services/proactive_dispatcher.py` | `_compute_idle_minutes`、二次新鮮度檢查、stage 冷卻與早安去重 |
| Phase 2 | `src/kokoro_link/infrastructure/proactive/heuristic_gate.py` | stage 同場抑制配合 |
| Phase 2 | `src/kokoro_link/application/services/feed_candidates.py` | 活躍 stage 抑制矛盾候選 |
| Phase 3 | `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` | stage 第一人稱「我」格式規則＋golden 更新 |
| Phase 3 | `src/kokoro_link/data/prompts/novelty_gate/gate.txt` | 保護直接問句與親密延續 |
| Phase 3 | `src/kokoro_link/application/services/chat_service.py` | `_reply_quality_risk_score` 校準 |
| Phase 3 | `src/kokoro_link/infrastructure/memory/ranker.py` | 24h 高顯著度記憶短時效加權／保底槽 |

---

## 6. Migration 與相容性計畫

- **Migration：** Phases 1–3 **全部零 migration**（不新增／修改資料表或欄位）。
- **向後相容：**
  - `derive_shared_activity_evidence` 新增參數設為預設 `None`，未傳入時退回既有 `last_active_at` 行為，確保既有呼叫點與測試不破。
  - `_digest_emotion_lines` / `_digest_feed_lines` 的 `local_tz` 預設 `timezone.utc`，保留純函式相容性。
  - `InteractionStrengthCalculator` 改讀 `MessageRow` 前需確認 `tests/unit` / `integration` 中的 SQLite 測試資料皆透過 `ConversationRow` + `MessageRow` 建立（否則補齊測試 fixture）。
  - `Fix 3A` 修改 prompt section 文字後，需確認刻意差異再跑 `ALLOW_PROMPT_GOLDEN_UPDATE=1 python scripts/regen_prompt_goldens.py`。
- **回滾策略：** 全部屬 app-only 變更，可透過回復至前一 immutable GHCR digest 快速回滾，不影響 DB 資料。

---

## 7. 驗證與測試案例計畫

- **Phase 1：**
  - `shared_activity_evidence`：覆蓋「睡前發訊 `23:30`、睡眠 `00:00–07:30`、隔早 `08:15` 發訊」情境、`ONLY_AFTER` 但區間內有訊息應判 `VERIFIED`、`operator_confirmed_shared` 睡眠不得產生高顯著度懷疑記憶。
  - `FeedCandidateCollector._collect_schedule`：活動結束後若使用者有發訊（`last_active_at > end_at`），但活動期間內確實有互動，應維持 `VERIFIED` 而非降級 `UNVERIFIED`。
  - `_digest_emotion_lines` / `_digest_feed_lines`：傳入 `Asia/Hong_Kong`，斷言 UTC `03:27Z` 輸出 `11:27`；斷言 `_digest_story_arc_lines` 不含未來日期 `upcoming_arc_beats`。
  - `InteractionStrengthCalculator`：建立 > 60 則 `MessageRow`、但 `TurnJournalRow` 僅留 5 筆，斷言 `messages_last_7_days >= 60` 且不退回 `stranger`。
  - `RelationshipMilestoneService._latest_band`：在 `band:acquaintance` 後新增一筆無 `band:*` tag 的 `arc_milestone`，斷言仍回傳 `"acquaintance"` 且不重發里程碑。
- **Phase 2：**
  - `_maybe_apply_idle_drift`：跨越 `operator_confirmed_shared` 睡眠時段後早晨第一句不得觸發負情緒獨處 drift。
  - `ProactiveDispatcher`：在 `stage` 剛對話後 2–30 分鐘內、或生成期間使用者剛回覆時，應抑制／中止送出；同日已發過早安 proactive 時，晨間 `SCHEDULED_PROMISE` 應適當抑制或去重。
- **Phase 3：**
  - Prompt golden / section 測試驗證 stage 分支包含第一人稱「我」規則，messaging 分支位元組不變。
  - `rank_hybrid` 測試驗證 2 小時前 `sal=0.78` 記憶面對數月前高 `access_count` 記憶時可正確進入 top-K。
  - 回歸：`make atlas-check`、`make fork-delta-check`、相關 unit suites 與 `tests/unit/prompt_golden/`。

---

## 8. 部署狀態

- **Phase 1（`a3f98f8`，零 migration）：** **已部署驗證上線**（2026-12-19，by Antigravity）。
  - GHCR 不可變 digest：`ghcr.io/highpepsi826/yuralume-core/app@sha256:57bf4f2be631525528a655245a54ac872cde91b0efe00b6cb4fd1583b3c0784a`（因 `gh` Actions API 403 rate limit，直接於主機透過 `docker buildx imagetools inspect` 查證 `:sha-a3f98f8` 與 `:local` 皆為此 digest）。
  - Coolify compose 備份：`C:\Entertainment\yuralume\backups\coolify-compose-pre-a3f98f8.yml`（`8,288` bytes）；6/6 容器 `(healthy)`、`alembic_version=c4p0s7ag10065`、`/health` 3× 200 `ok`、`/api/v1/system/version` `a3f98f8c9ab69fc9121b8f5b75a4483506664183`、代表性媒體 `1,886,388` bytes、4 個 runtime heartbeats 皆 `healthy`、雙 Telegram 帳號單一 lock owner 正常無誤。
- **Phase 2（`0017d34`，零 migration）：** **已部署驗證上線**（2026-12-19，by Antigravity）。
  - GHCR 不可變 digest：`ghcr.io/highpepsi826/yuralume-core/app@sha256:9578247011291442cc7ad0f2f0f57b7ec022f6ee842272730f7ff17c7e3436e3`。
  - Coolify compose 備份：`C:\Entertainment\yuralume\backups\coolify-compose-pre-0017d34.yml`（`8,285` bytes）；6/6 容器 `(healthy)`、`alembic_version=c4p0s7ag10065`、`/health` 3× 200 `ok`、`/api/v1/system/version` `0017d34cbb7e20cfe83b0a69452c31b10f23e88b`、代表性媒體 `1,886,388` bytes、4 個 runtime heartbeats 皆 `healthy`、雙 Telegram 帳號正常無誤。
- **Phase 3（`71e1a0a`，零 migration）：** **已部署驗證上線**（2026-12-19，by Antigravity）。
  - GHCR 不可變 digest：`ghcr.io/highpepsi826/yuralume-core/app@sha256:b15c6354b9c8193d74fa42012f379c2830fdf8e53dd92175c799b15e9c2a7f20`。
  - Coolify compose 備份：`C:\Entertainment\yuralume\backups\coolify-compose-pre-71e1a0a.yml`（`8,285` bytes）；6/6 容器 `(healthy)`、`alembic_version=c4p0s7ag10065`、`/health` 3× 200 `ok`、`/api/v1/system/version` `71e1a0a24d3b5dadb470b06588c63ee9cac3a7de`、代表性媒體 `1,886,388` bytes、4 個 runtime heartbeats 皆 `healthy`、雙 Telegram 帳號單一 lock owner 正常無誤。

---

## 9. 有序實作檢核表（核准後才打勾）

- [x] **Owner Review 確認**（選定先執行之 Phases 與 `O1`–`O3` 決策）
- [x] Phase 1 — `Fix 1A`（`PF-22` 區間互動證據＋`operator_confirmed_shared` 無反證判 `VERIFIED`＋Feed `ONLY_AFTER`）
- [x] Phase 1 — `Fix 1B`（`PF-24` `prompt_material_digest` 本地時區＋移除未來節拍）
- [x] Phase 1 — `Fix 1C`（`PF-25` `InteractionStrengthCalculator` 改讀 `MessageRow`＋`_latest_band` 篩 `band:*` tag）
- [x] Phase 1 — 測試、checker、提交與部署驗證（unit tests `235 passed`，`a3f98f8` 部署驗證完成，2026-12-19，by Antigravity）
- [x] Phase 2 — `Fix 2A`（`PF-23` `idle_drift` 扣除睡眠同睡＋跨日排程繼承）
- [x] Phase 2 — `Fix 2B`（`PF-26` proactive 二次新鮮度／stage 抑制／早安去重＋Feed 矛盾抑制）
- [x] Phase 2 — 測試、checker、提交與部署驗證（`244 passed`，`0017d34` 部署驗證完成，2026-12-19，by Antigravity）
- [x] Phase 3 — `Fix 3A`（`PF-27` stage 第一人稱「我」＋golden 更新）
- [x] Phase 3 — `Fix 3B`（`PF-27` `novelty_gate` 校準保護直接問句與親密延續）
- [x] Phase 3 — `Fix 3C`（`PF-27` `rank_hybrid` 24h 高顯著度保底／短時效加權）
- [x] Phase 3 — 測試、checker、提交與部署驗證（`260 passed`，`71e1a0a` 部署驗證完成，2026-12-19，by Antigravity）

---

## 10. Owner 決策紀錄（2026-12-19）

1. **分期順序：** 核准 **Phase 1（P0：`Fix 1A` / `1B` / `1C`，零 migration）→ 部署驗證 → 再接 Phase 2、Phase 3**。
2. **`Fix 1A`（`PF-22`）：** owner 明確偏好「半自動 AI 角色生活」（呼應 `I-27`）——`operator_confirmed_shared` 活動無反證即視為 `VERIFIED`（即使期間未傳文字訊息，如過夜同睡）；`pending` / `expired` / `wish` 仍嚴格維持 `SOLO_ONLY`。
3. **`Fix 2B`（`PF-26`）：** 維持現有 10 分鐘冷卻不加長，改以送出前二次新鮮度檢查＋活躍 `stage` 同場脈絡補強；同晨早安已發過時，`SCHEDULED_PROMISE` 直接略過重複早安。
4. **`Fix 3C`（`PF-27`）：** 總記憶名額小幅從 **8 → 10 格**（既有 8 格語意不動，新增 2 格近 24h 高顯著度保底），確保老記憶不縮水。
5. **`O1`：** 短期由 owner 手動更新一次種子文案同時保留起點與現況；長期拆分「不可變起點」與「隨互動演進現況」已新增 `IDEAS_BACKLOG.md` `I-44`。
6. **`O2`：** 採選項 A（清掉過期 `2026-10-19` `busy/decider` 覆寫；**不在**本次 Phase 1 程式碼發布內自動寫生產 DB，待 owner 於 Admin UI 重設或另行備份清理）。
7. **`O3`：** 歸入 `IDEAS_BACKLOG.md` **`I-07`**（已補充「合理單次請求／首字 timeout 上限」需求），不併入本次 Phase 1–3。
