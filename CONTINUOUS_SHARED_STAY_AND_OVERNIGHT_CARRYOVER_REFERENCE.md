# 連續共處區間覆蓋與隔日過夜承接 — 設計參考

**Status:** Implemented — ready for commit, GHCR publish & Coolify deploy (zero migration)
**建立：** 2026-12-20 (by Antigravity)
**關聯：** `IDEAS_BACKLOG.md` `I-21` / `FORK_DELTA.md` `F-37`（`COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md`）、`PF-23`（`CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`）
**Atlas 對應：** `docs/atlas/flows/chat-turn.md`、`docs/atlas/change-map.md` #5

---

## 1. 問題摘要

於 `9533e74` 唯讀查證正式庫（Jc `2026-12-20` 與 `2026-12-21` 排程）與程式碼後，確認兩個結構化旗標（`participant_refs.role = "operator_confirmed_shared"`，前端「和我一起」徽章來源）斷裂點：

1. **隔日過夜承接缺少「和我一起」flag**：
   - `2026-12-20 22:00–23:59`（`共同就寢`）已有 `operator_confirmed_shared`。
   - `2026-12-21 00:00–08:30`（`睡眠`）與 `08:30–09:30`（`起床與早餐`）雖然 `description` 明確寫出與玩家過夜並一起醒來，但 `participant_refs_json` 皆為 `[]`。
   - 根因：`ScheduleService._build_overnight_carryover_note` 僅把過夜事實以**純文字**併入 `recent_dialogue_summary`；`planner.txt` 與 `llm_planner.py::_coerce_operator_involvement` 雙重硬性不收錄 `operator_confirmed_shared`（任何 planner 自行輸出的該值都會被洗成 `None`）；前端 `isSharedWithOperator` 又只讀 `participant_refs`，導致隔早不顯示徽章，也影響 `I-05` 同場主動訊息條件 1。
2. **同一趟連續共處／留宿區間中段留空**：
   - 例如 `2026-12-20` 談定「一起吃晚飯並留宿」，`post_turn` 只將起點 `18:45–20:00`（`晚餐與餵貓`）與終點 `22:00–23:59`（`共同就寢`）標成 `operator_confirmed_shared`。
   - 中間 `20:00–21:00`（`盥洗與身體放鬆`）與 `21:00–22:00`（`夜間休閒與獨處`）仍停在獨處／`operator_wish`，甚至殘留「留一則簡短訊息草稿給對方」的獨處描述，出現「一起吃晚飯 → 突然各過各的兩小時 → 又一起睡覺」的斷裂。

---

## 2. 範圍與設計目標

全程**零資料庫 Alembic migration**（完全沿用既有 `participant_refs_json` 中的 `operator_confirmed_shared` 角色值）。

- **Part 1（隔日過夜承接）**：從前一晚經真實對話確認的實體過夜／共同就寢出發，讓隔日 `00:00` 睡眠與緊接的早上共處起手段（起床／早餐）在**排程生成期、手動再生期，以及明日排程已預先生成時的同步期**都能正確帶上 `operator_confirmed_shared`，同時不放寬一般時段禁止 planner 憑空捏造共同約定的防線。
- **Part 2（同日連續共處區間 `start → end` 整段覆蓋）**：結合 **`post_turn` 語意調整（Layer 1）** 與 **`ScheduleService` 保守防漏橋接（Layer 2）**，確保連續見面／約會／留宿從開始點到結束點整段標記「和我一起」，同時絕不誤橋「早上線上聊天 → 晚上吃飯」或「早上約會 → 各自上班 → 晚上吃飯」這類中間確實分開的行程。
- **Part 3（UI 手動勾選「和我一起」）**：在玩家側邊欄行程卡（`PlayerScheduleCard.vue`）與管理者後台行程管理頁（`SchedulePanel.vue`）的新增／編輯表單中加入「和我一起」勾選框，並於後端 `POST`／`PATCH` 行程活動 API 支援勾選寫入 `operator_confirmed_shared` 與取消勾選清除 operator 參與標記（保留其他角色／NPC 參與者，已 `memorialized=True` 活動維持不可編輯）。

---

## 3. 明確非目標（Non-Goals）

- **零 Alembic migration**：不新增資料表或欄位。
- **不改寫任何已 `memorialized=True` 的歷史活動**（嚴守不可變歷史紅線）。
- **不覆蓋使用者手動編輯（`manual=True` / `manually_adjusted=True`）的排程**。
- **不放寬一般排程時段禁止 planner 憑空自產 `operator_confirmed_shared` 的防線**：只有在前一晚具備真實過夜證據時，隔日 `00:00` 起的連續晨間前綴（`start_local.hour < 12`）才放行。
- **不自動寫改正式庫既有的 `2026-12-21` 資料**：部署後是否由 owner 透過 UI 重新生成、保持現狀，或另行授權一次性補標那兩筆晨間 `participant_refs_json`，交由 owner 決定。
- **不跨兩筆以上各自獨立的外出上班／上課／通勤行程做強制合併**。

---

## 4. 不可變資料與安全守則

- `memorialized=True` 的活動在 Part 1（明日同步）與 Part 2（同日橋接）中**一律略過不動**。
- **撤回一致性**：Part 2 的同日橋接在 `_apply_adjustments_for_date` 持久化前執行，因此完整納入既有 `TurnUndoService`（`ScheduleRestoreStep`）整日快照還原範圍。
- **跨日副作用邊界**：Part 1 的 `_sync_next_day_overnight_carryover` 與既有 `target_date_iso` 同屬跨日寫入，僅觸碰 `is_planned=True` 且 `not manually_adjusted` 的 `target + 1` 晨間未記憶化段落。
- **未來 Story Beat 守門協調**：`llm_planner.py::_drop_unconfirmed_future_operator_events` 須放行 `is_confirmed_shared_with_operator(activity)`（該函式執行時，`operator_confirmed_shared` 只可能來自已驗證的過夜承接或 `pre_committed_activities`），避免有未來 story beat 時把隔早共同睡眠／起床段誤刪。

---

## 5. 詳細設計

### 5.1 共用 Domain 輔助（`src/kokoro_link/domain/entities/schedule.py`）

將判斷邏輯集中到 domain 層，維持單一真相：

- `is_online_only_activity(activity: ScheduleActivity) -> bool`：從 `proactive_dispatcher.py` 抽至 domain 共用（`proactive_dispatcher.py` 改為 import 重用），識別 `location` 為「線上聊天／online」等遠距純聊天段。
- `is_overnight_sleep_or_stay_activity(activity: ScheduleActivity) -> bool`：比對 `category` 與 `description` 是否屬過夜／睡眠／留宿（涵蓋 `睡眠`、`安眠`、`就寢`、`入睡`、`過夜`、`留宿`、`同睡`、`共眠`、`sleep`、`asleep`、`overnight`、`stay over`、`sleepover`、`就寝`、`泊まり`），且排除 `is_online_only_activity(activity)`。
- `is_morning_wakeup_continuation_activity(activity: ScheduleActivity) -> bool`：識別晨間起床承接段（`起床`、`醒來`、`早餐`、`早飯`、`晨間`、`盥洗`、`wake`、`morning`、`breakfast`、`朝食`）。
- `OvernightSharedCarryover`（frozen dataclass）：
  - `display_name: str`（沿用前一晚 `operator_confirmed_shared` ref 的 `display_name`，預設 `"使用者"`）
  - `location: str | None`
  - `source_description: str`

### 5.2 Part 1：隔日過夜承接（`ScheduleService` + `SchedulePlannerPort` + `LLMSchedulePlanner`）

#### A. 真實過夜偵測 `_detect_overnight_shared_carryover(prev_schedule, *, target, local_tz)`

在 `ScheduleService` 新增純輔助（與 `_build_overnight_carryover_note` 共用）：僅當 `prev_schedule` 存在**實體**（`not is_online_only_activity`）且 `is_confirmed_shared_with_operator(activity)` 的活動滿足下列**任一條件**時，回傳 `OvernightSharedCarryover`（否則回傳 `None`）：

1. `end_local.date() >= target`（已跨午夜），或
2. `end_local.date() == prev_date and (end_local.hour > 23 or (end_local.hour == 23 and end_local.minute >= 30))`（持續到 `23:30–23:59`），或
3. `end_local.date() == prev_date and end_local.hour >= 21 and is_overnight_sleep_or_stay_activity(activity)`（`21:00` 後進入共同就寢／留宿）。

> 邊界保證：若昨晚只是 `18:45–20:00` 一起吃晚飯、之後各自回家獨自就寢，三條件皆不成立，回傳 `None`（零誤判）。

#### B. 排程生成與手動再生（`_plan_and_store` / `regenerate` → `plan_day`）

- `SchedulePlannerPort.plan_day` 與 `LLMSchedulePlanner.plan_day` 新增可選參數 `overnight_shared_carryover: OvernightSharedCarryover | None = None`（呼叫端以 `_accepts_keyword` 守衛相容舊 stub／測試替身）。
- `_build_overnight_carryover_note` 同步補上明確指示：當前一晚已有 `OvernightSharedCarryover` 時，隔日 `00:00` 睡眠與緊接的共同起床／早餐段請設 `operator_involvement = "operator_confirmed_shared"`，各自離開／開始獨自工作後改回 `null`。
- **嚴守既有防造假守門**：
  - `_coerce_operator_involvement` **不放寬**，一般時段輸出 `operator_confirmed_shared` 仍會被洗成 `None`。
  - 在 `_build_activities` 內另行紀錄模型原始輸出是否標了 `raw_confirmed_shared: bool`。
  - 新增 `_apply_overnight_carryover_involvement(activities, *, carryover, day_start, local_tz, operator_reference_names)`，僅在 `carryover is not None` 時掃描從 `00:00` 開始的**連續晨間前綴（`start_local.hour < 12`）**：
    - **第 0 段（`start_at == day_start`）**：若屬 `is_overnight_sleep_or_stay_activity` 或模型標記了 `raw_confirmed_shared`，確定性寫入 `operator_confirmed_shared`（使用 `carryover.display_name`）。
    - **後續緊鄰區塊（`act.start_at <= prev_end` 且 `start_local.hour < 12`）**：若模型標記了 `raw_confirmed_shared`，或屬 `is_morning_wakeup_continuation_activity` 且 `description` 明確提及與對方共處（重用既有 `_claims_direct_operator_presence`），寫入 `operator_confirmed_shared`。
    - **遇到第一個非共處區塊立即 `break`**：當日其餘所有時段維持嚴格防造假規則，絕不受影響。
- `_drop_unconfirmed_future_operator_events` 放行 `is_confirmed_shared_with_operator(activity)`，避免目標日前有未來 story beat 時誤刪已確認的隔早共同睡眠／起床段。

#### C. 明日已預先生成時的同步（`ScheduleService._sync_next_day_overnight_carryover`）

當 `apply_adjustments`（`not manual`）在 `target` 新增或修改出符合 `_detect_overnight_shared_carryover` 的實體過夜段時，檢查 `target + 1 天`：

- 僅當該日排程已存在、`is_planned=True` 且 `not manually_adjusted` 時執行。
- 從 `00:00`（本地民曆日起點）開始掃描未記憶化前綴（`end_local.hour <= 12`）：
  - 第 0 段若為 `is_overnight_sleep_or_stay_activity` 且尚未 `operator_confirmed_shared`，補上 `operator_confirmed_shared`。
  - 緊接第 0 段的區塊若為 `is_morning_wakeup_continuation_activity`（且位於同地點／非外出且非 `is_online_only_activity`），同步補上 `operator_confirmed_shared`。
  - 遇到已 `memorialized=True` 或第一個不符條件之區塊即停止並儲存（有變動才 `save`）。

### 5.3 Part 2：同日連續共處區間 `start → end` 整段覆蓋

#### Layer 1：`post_turn` Prompt 規則與調整上限

- 在 `src/kokoro_link/data/prompts/post_turn/processor.txt` 的 `schedule_adjustments` 區段新增「**連續共處／留宿區間**」指示：
  - 當雙方談定同一趟連續見面／約會／留宿（例：「吃晚飯並留宿」「下午見面一路待到晚上」），須將起迄點之間未記憶化的獨處時段**一併** `modify` 為 `operator_confirmed_shared`（並視需要改寫成兩人共處內容、移除獨處傳訊草稿），或以連續共處活動覆蓋該區間；不得只在頭尾兩段標記而留中段獨處。
  - 若對話明確說好中間會分開、各自外出或各自回家再會合，則維持獨處。
- 在 `src/kokoro_link/infrastructure/post_turn/llm_processor.py` 將 `_MAX_ADJUSTMENTS` 由 `4` 調升至 `6`，確保起點＋中段＋終點可在同一輪一次完整寫回。

#### Layer 2：`ScheduleService._bridge_continuous_shared_stay`（保守防漏橋接）

於 `_apply_adjustments_for_date` 的 `_resolve_overlaps` 之後執行，僅在 `not manual` 且**本批調整至少有一個實體（`not is_online_only_activity`）的 `operator_confirmed_shared` 新增或修改**時觸發：

- 找出當日所有實體 `operator_confirmed_shared` 活動，依時間排序，檢查相鄰一對 `(A, B)`（要求 `A` 或 `B` 至少一筆為本批異動之活動 ID，避免重跑無關舊段）：
  - **間隔上限**：`0 < (B.start_at - A.end_at) <= 4 小時`（`MAX_CONTINUOUS_STAY_BRIDGE_GAP = timedelta(hours=4)`）。
  - **連續性條件（至少符合一項）**：
    1. **同一地點**：`A.location` 與 `B.location` 正規化後皆非空且相同或具包含關係（例：`秀茂坪短租套房` 與 `秀茂坪短租套房浴室`），**或**
    2. **同晚延伸至過夜／就寢**：`A.end_at` 在本地 `>= 17:00`，且 `B` 符合 `is_overnight_sleep_or_stay_activity(B)` 或 `B.end_at` 在本地 `>= 23:00`。
  - **安全排除條件（整組 `(A, B)` 不橋接）**：
    - `A` 或 `B` 任一為 `is_online_only_activity`（例如 `線上聊天`）。
    - 中間任一區塊 `M` 的 `category` 顯示外出獨自上班／上課／通勤／開會（比對 `通勤`、`上班`、`辦公`、`上課`、`開會`、`出差`、`commute`、`work`、`office`、`class`、`meeting`、`出勤`、`授業`、`会議`）。
    - 注意：**不以 `companion_names` 排除**（因為同住寵物如貓狗常列在 `companion_names` 中）。
  - **橋接動作**：
    - 對所有落在 `A.end_at <= M.start_at` 且 `M.end_at <= B.start_at`（或嚴格夾於 `A`、`B` 之間）的區塊 `M`：若 `not M.memorialized` 且尚未 `is_confirmed_shared_with_operator(M)`，透過 `_with_operator_involvement` 升級為 `operator_confirmed_shared`（沿用 `A`/`B` 的 operator `display_name`，覆蓋舊 `operator_wish`／`operator_invite_pending`）。
    - 已 `memorialized=True` 的區塊一律跳過不動。

### 5.4 Part 3：行程新增／編輯手動勾選「和我一起」

- **後端 DTO（`src/kokoro_link/application/dto/schedule.py`）**：
  - `CreateScheduleActivityRequest` 新增 `shared_with_operator: bool = False`。
  - `UpdateScheduleActivityRequest` 新增 `shared_with_operator: bool | None = None`（`None` 維持原狀、`True` 設為 `operator_confirmed_shared`、`False` 清除 operator 參與 ref）。
- **Contract、Service 與 Routes（`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/application/services/schedule_service.py`、`src/kokoro_link/api/routes/schedule.py`）**：
  - `ScheduleAdjustment` 新增 `clear_operator_involvement: bool = False`，明確區分「省略不動」與「顯式取消勾選」。
  - `_apply_modify` 支援 `clear_operator_involvement=True`：移除 `actor_kind == "operator"` 且 `role in OPERATOR_ANY_INVOLVEMENT_ROLES` 的 ref，完整保留 `character`／`npc` 參與者。
  - `add_schedule_activity` 與 `update_schedule_activity` 依 `payload.shared_with_operator` 帶入 `operator_involvement="operator_confirmed_shared"`（搭配 operator `display_name`，無則退回 `"使用者"`）或 `clear_operator_involvement=True`。
  - `manual=True` 維持既有行為（不觸發自動橋接／自動跨日同步、標記 `manually_adjusted=True`、拒絕修改已 `memorialized=True` 活動）。
- **前端（`frontend/src/utils/api/schedule.ts`、`PlayerScheduleCard.vue`、`SchedulePanel.vue`、`zh-TW.ts`／`en-US.ts`／`ja-JP.ts`）**：
  - `AddScheduleActivityPayload` 與 `UpdateScheduleActivityPayload` 新增 `shared_with_operator?: boolean`。
  - `PlayerScheduleCard.vue` 與 `SchedulePanel.vue` 的新增與編輯表單都加上「和我一起」checkbox；開啟編輯時以 `isSharedWithOperator(activity)` 初始化勾選狀態，送出時隨 payload 傳給後端並即時刷新徽章。

---

## 6. 受影響元件

| 檔案 | 改動摘要 |
|---|---|
| `src/kokoro_link/domain/entities/schedule.py` | 新增 `is_online_only_activity`、`is_overnight_sleep_or_stay_activity`、`is_morning_wakeup_continuation_activity`、`OvernightSharedCarryover` |
| `src/kokoro_link/application/services/proactive_dispatcher.py` | 改為 import 重用 domain `is_online_only_activity`（消除重複定義） |
| `src/kokoro_link/contracts/schedule_planner.py` | `SchedulePlannerPort.plan_day` 新增可選參數 `overnight_shared_carryover: OvernightSharedCarryover \| None = None` |
| `src/kokoro_link/infrastructure/schedule/llm_planner.py` | `plan_day` 接收 `overnight_shared_carryover`；新增 `_apply_overnight_carryover_involvement`（僅限 `00:00` 起連續晨間前綴）；`_drop_unconfirmed_future_operator_events` 放行 `is_confirmed_shared_with_operator` |
| `src/kokoro_link/application/services/schedule_service.py` | 新增 `_detect_overnight_shared_carryover`、`_sync_next_day_overnight_carryover`、`_bridge_continuous_shared_stay`；`_plan_and_store`／`regenerate` 傳入 `overnight_shared_carryover`（含 `_accepts_keyword` 守衛）；`_build_overnight_carryover_note` 補上欄位指示 |
| `src/kokoro_link/data/prompts/post_turn/processor.txt` | `schedule_adjustments` 新增連續共處／留宿區間語意指示 |
| `src/kokoro_link/infrastructure/post_turn/llm_processor.py` | `_MAX_ADJUSTMENTS` 從 `4` 調升至 `6` |
| `src/kokoro_link/contracts/post_turn.py` | `ScheduleAdjustment` 新增 `clear_operator_involvement: bool = False` |
| `src/kokoro_link/application/dto/schedule.py` | `CreateScheduleActivityRequest` / `UpdateScheduleActivityRequest` 新增 `shared_with_operator` |
| `src/kokoro_link/api/routes/schedule.py` | `POST` / `PATCH` 活動端點將 `shared_with_operator` 轉譯為 `operator_confirmed_shared` 或 `clear_operator_involvement=True` |
| `frontend/src/utils/api/schedule.ts` | `AddScheduleActivityPayload` / `UpdateScheduleActivityPayload` 新增 `shared_with_operator?: boolean` |
| `frontend/src/components/PlayerScheduleCard.vue` | 玩家側邊欄新增／編輯表單加入「和我一起」checkbox |
| `frontend/src/components/SchedulePanel.vue` | 管理者後台新增／編輯表單加入「和我一起」checkbox |
| `frontend/src/i18n/locales/zh-TW.ts`、`en-US.ts`、`ja-JP.ts` | 新增「和我一起」表單勾選框標籤文案 |
| `tests/unit/test_continuous_shared_stay_and_carryover.py` | 新增完整單元測試覆蓋 Part 1、Part 2 與 Part 3 |

---

## 7. 遷移與相容性計畫

- **資料庫**：零 Alembic migration；完全沿用 `participant_refs_json`。
- **介面相容**：`SchedulePlannerPort.plan_day` 新參數具預設值 `None`，呼叫端以 `_accepts_keyword` 守衛相容既有測試／外部 stub。
- **既有防線不回歸**：`overnight_shared_carryover=None` 時 `LLMSchedulePlanner` 輸出規則與先前完全相同；`manual=True` 時不觸發橋接也不觸發跨日同步。
- **正式庫既有 `2026-12-21` 資料**：本改動不自動改寫既有列；部署後可選擇：
  1. **直接透過 Part 3 UI**：在玩家側邊欄對 `2026-12-21` 早上兩段點「編輯 → 勾選『和我一起』→ 儲存」（免碰 DB 也免整天重新生成），或
  2. 在管理者後台對 `2026-12-21` 執行一次重新生成（會套用新版承接規則），或
  3. 維持現狀（待你早上在同場頻道開口時由 `F-37` Phase 1A 補標），或
  4. 另行明確授權一次性修補那兩筆晨間 `participant_refs_json`。

---

## 8. 測試計畫

新增 `tests/unit/test_continuous_shared_stay_and_carryover.py`，並跑齊既有排程／`post_turn`／`prompt_golden` 回歸：

1. **Part 1 — 過夜偵測**：
   - `22:00–23:59` 實體 `operator_confirmed_shared` 共同就寢 → 成立。
   - 跨午夜至隔日 `01:00` 的實體 `operator_confirmed_shared` 活動 → 成立。
   - `18:45–20:00` 一起吃晚飯（後接獨自就寢）→ 回傳 `None`。
   - `location="線上聊天"` 至 `23:59` → 回傳 `None`。
2. **Part 1 — Planner 生成期與防造假邊界**：
   - `overnight_shared_carryover=None` 時，LLM 輸出 `operator_confirmed_shared` 仍被洗成 `None`（防造假不回歸）。
   - `overnight_shared_carryover` 有值時：`00:00–08:30` 睡眠確定性標記 `operator_confirmed_shared`；緊鄰 `08:30–09:30` 起床與早餐且描述提及共處 → 標記 `operator_confirmed_shared`；`09:30` 後第一個非共處工作段及更晚時段即使 LLM 亂吐 `operator_confirmed_shared` 也被洗成 `None`（前綴中止）。
   - 同時存在未來 `StoryArcBeat` 時，`_drop_unconfirmed_future_operator_events` 不會誤刪已標記 `operator_confirmed_shared` 的隔早共同睡眠／起床段。
3. **Part 1 — 明日已預先生成之同步**：
   - `apply_adjustments` 在 `target` 新增/修改實體過夜段 → `target + 1`（`is_planned=True`、`manually_adjusted=False`）的 `00:00` 睡眠與緊鄰室內起床／早餐段自動補上 `operator_confirmed_shared`。
   - `target + 1` 若 `manually_adjusted=True` 或該段已 `memorialized=True` → 不動。
4. **Part 2 — 同日連續共處橋接**：
   - 同地點「晚餐（`18:45–20:00`）」＋「共同就寢（`22:00–23:59`）」中間夾 `20:00–21:00` 盥洗與 `21:00–22:00` `operator_wish` 休閒 → 兩段中段皆自動升級為 `operator_confirmed_shared`（保留既有 `display_name`）。
   - 跨兩輪分次確認（第一輪確認晚餐，第二輪確認留宿）→ 第二輪觸發時仍能正確回頭橋接中段。
   - **反例（絕不誤橋）**：
     - 其中一端為 `線上聊天` → 不橋接。
     - 中間夾 `上班`／`通勤`／`上課`／`開會` → 不橋接。
     - 間隔 `> 4 小時` → 不橋接。
     - `companion_names=["墨墨"]`（寵物）→ **不阻擋**正常橋接。
     - 中段 `memorialized=True` → 該筆不動（其他未記憶化中段照常橋接）。
     - `manual=True` → 不觸發橋接。
5. **Undo 與 Prompt**：
   - 橋接後的同日行程可經 `TurnUndoService`（`ScheduleRestoreStep`）完整還原。
   - `processor.txt` 包含連續共處區間指示且 `_MAX_ADJUSTMENTS == 6`（並確認 `prompt_golden/` 回歸零影響）。
6. **Part 3 — 手動勾選「和我一起」API 與 UI**：
   - `POST` 活動：`shared_with_operator=True` 寫入 `operator_confirmed_shared`；`shared_with_operator=False` 不帶 operator ref。
   - `PATCH` 活動：`True` 寫入／升級為 `operator_confirmed_shared`；`False` 清除 operator ref 並保留 NPC／character `participant_refs`；省略（`None`）維持原狀。
   - `memorialized=True` 活動仍拒絕修改。
   - `frontend` `npm run build` 通過。
7. **Checkers**：
   - `uv run python scripts/atlas_check.py` 與 `uv run python scripts/fork_delta_check.py`。

---

## 9. 部署狀態

- **Current Status:** `Implemented`（Part 1、Part 2、Part 3 已完成本地實作、單元測試、`frontend` build 與文件檢查，待 scoped commit／push／GHCR／Coolify 部署與驗收）。
- **預計部署方式**：scoped `local:` commit → push `local/customizations` → 等 GHCR immutable digest → 更新 Coolify 4 個 app 角色（零 migration）→ 唯讀驗證。

---

## 10. 實作清單（待 Owner 明確確認後依序執行）

1. [x] 在 `domain/entities/schedule.py` 新增 `is_online_only_activity`、`is_overnight_sleep_or_stay_activity`、`is_morning_wakeup_continuation_activity`、`OvernightSharedCarryover`，並讓 `proactive_dispatcher.py` 重用 `is_online_only_activity`。
2. [x] 更新 `contracts/schedule_planner.py` 與 `infrastructure/schedule/llm_planner.py`（`overnight_shared_carryover` 參數、`_apply_overnight_carryover_involvement` 連續晨間前綴、`_drop_unconfirmed_future_operator_events` 放行已確認共同段）。
3. [x] 更新 `application/services/schedule_service.py`（`_detect_overnight_shared_carryover`、`_build_overnight_carryover_note` 欄位指示、`_plan_and_store`／`regenerate` 傳入、`_sync_next_day_overnight_carryover`、`_bridge_continuous_shared_stay`）。
4. [x] 更新 `data/prompts/post_turn/processor.txt`（連續共處區間指示）與 `infrastructure/post_turn/llm_processor.py`（`_MAX_ADJUSTMENTS = 6`）。
5. [x] Part 3 後端：`contracts/post_turn.py`、`application/dto/schedule.py`、`schedule_service.py::_apply_modify`、`api/routes/schedule.py` 支援 `shared_with_operator` / `clear_operator_involvement`。
6. [x] Part 3 前端：`frontend/src/utils/api/schedule.ts`、`PlayerScheduleCard.vue`、`SchedulePanel.vue` 與三語系 i18n 加入「和我一起」checkbox，並通過 `npm run build`。
7. [x] 新增 `tests/unit/test_continuous_shared_stay_and_carryover.py`（覆蓋 Part 1、Part 2、Part 3）並跑通相關回歸套件（`202 passed`）。
8. [x] 更新 `docs/atlas/flows/chat-turn.md`、`docs/atlas/change-map.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、本文件 Status；通過 `atlas_check.py` 與 `fork_delta_check.py`。
9. [ ] Scoped `local:` commit → push → GHCR immutable digest → Coolify 4-role app-only 部署與唯讀驗證 → 更新 `UPDATE_PROGRESS_LOG.md`。
