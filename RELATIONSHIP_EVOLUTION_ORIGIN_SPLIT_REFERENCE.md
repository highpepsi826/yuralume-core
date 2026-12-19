# RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE — 分離不可變相遇起點與自動演進關係現況（I-44）

- **Status:** Deployed & Verified — `7b79b10`（`r3l4ev0l10066`，正式機 6/6 healthy，待 owner 登入 UI 試玩驗收；2026-12-19，by Antigravity）
- **Backlog 對應：** `IDEAS_BACKLOG.md` **`I-44`**（Priority `1`）
- **關聯方案：** [CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md](CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md)（`O1` 長期解）
- **基準 commit：** `a3f98f8`（Phase 1 聊天連貫性修正已部署驗證上線）
- **隱私聲明：** 本文件只記錄程式碼結構事實、資料模型與設計方案，不含任何對話原文、資料庫列內容、記憶文字或憑證。

---

## 1. 問題與現況（已查證於 `a3f98f8`）

目前系統只有一張關係設定表 `character_operator_relationship_seeds`，同時承擔兩種本質不同的語意：
1. **歷史相遇起點（Immutable Origin）：** 「最初怎麼認識的」（例如網友、同學、尚未見面）。
2. **當前關係現況（Current Relationship State）：** 「現在是什麼關係、平時語氣距離如何、熟悉度邊界與居住／留宿狀態」。

經查證目前程式碼（結構事實亦已同步至 [docs/atlas/change-map.md](docs/atlas/change-map.md) §9）：
- 全系統會寫入 `character_operator_relationship_seeds` 的路徑僅有三個：
  1. 創角／匯入角色卡：`src/kokoro_link/application/services/character_service.py::_save_initial_relationship_seed`
  2. 玩家於 UI 手動編輯：`src/kokoro_link/api/routes/initial_relationship.py::update_initial_relationship`
  3. 雙向改稱呼（與撤回改稱呼）：`src/kokoro_link/application/services/relationship_names_service.py::RelationshipNamesService` 及 `src/kokoro_link/application/services/turn_undo/steps/address_preference.py`（**只改稱呼欄**，不改 `relationship_label`、`known_context`、`living_arrangement`、`tone_distance`、`familiarity_boundary`）。
- 夜間 Dream 管線 `src/kokoro_link/application/services/persona_dream_service.py::_run_consolidation_inner` 的六個末尾階段（`RelationshipMilestoneService` → `SelfReflectionService` → `DispositionDriftService` → `BehavioralPatternService` → `AddressPreferenceService` → `RelationshipCoherenceService`）**都不會回寫**該表；且 `RelationshipCoherenceService` 嚴守「不改動 `confirmed_by_user` 種子」的不變式。
- 結果：只要玩家未手動改寫起始設定，聊天、主動訊息、排程、劇情規劃與側寫故事都會持續注入過時的起點前提，與已累積的親密記憶和 `operator_persona` 熟悉度相互打架；但若直接覆蓋起點欄位，角色又會遺失「當初是從網友開始的」這份共同歷史。
- **快取好消息：** `render_initial_relationship_seed_lines` 輸出的 `initial_relationship` 區段在 `src/kokoro_link/infrastructure/prompt/sections/order.py` 位於 volatile 區（`memory` 與 `relationship_anchor` 之間），因此將「目前關係現況」隨互動演進注入同一位置**不會破壞 Anthropic 前綴快取**。

---

## 2. 同意範圍、明確非目標與不可變資料原則

### 同意範圍
- 新增獨立的「目前關係現況」持久化資料表與 domain entity，與不可變的創角起點分離。
- 在夜間 `PersonaDreamService` 新增 fail-soft 尾段 `RelationshipEvolutionService`，以保守 diff-only LLM judge 提煉並演進關係現況（含對成熟舊角色的首次 bootstrap）。
- 統一擴充 6 個消費端的 prompt 渲染與 UI 檢視／手動覆寫／鎖定控制。

### 明確非目標
- 本設計**不修改** `character_operator_relationship_seeds` 的既有欄位語意、寫入路徑或任何歷史列。
- 本設計**不取代** `operator_persona` Layer 4 互動熱度或 `RelationshipMilestoneService` 里程碑，而是作為兩者的上層「當前關係摘要投影」。
- 不在聊天回合（foreground turn）同步執行關係推演，維持 **零聊天延遲**。
- 不自動修改 `schedule_involvement_policy`、`proactive_permission` 或 `proactive_cadence_hint`。

### 不可變資料與安全原則
1. **Immutable Origin Rule：** 背景任務永不改寫 `character_operator_relationship_seeds`。創角起點永久保留，確保角色談及往事時仍記得彼此怎麼開始，並維持 `RelationshipCoherenceService`、`PlayerIdentityCard`、`CharacterCard` 既有契約不破。
2. **Consent Boundary Rule：** `proactive_permission`、`proactive_cadence_hint`、`schedule_involvement_policy` 屬於玩家授權邊界，嚴格保留由玩家手動控制，LLM 永不擅自切換。
3. **Zero Chat-Turn Latency：** 自動推演僅於背景 `PersonaDreamService` 執行，且 fail-soft（任何錯誤或解析失敗皆只記 warning，不中斷 dream pass）。
4. **Content-Mode Safety：** 遵循 [docs/atlas/invariants.md](docs/atlas/invariants.md) §A 的 `content_flow` tolerance 規則；交給 frontier LLM 的記憶與反思輸入不得包含 NSFW 訊息原文（僅使用 `safe_summary` 或已過濾片段）。
5. **Clock Injection：** 所有新程式時間戳一律經由 `ClockPort` 與 `ensure_utc` 產生 aware UTC（符合 `scripts/check_clock_guard.py` 規範）。

---

## 3. 資料模型與持久化設計（1 次純新增 Alembic Migration）

新增獨立資料表 `character_operator_relationship_states`（不改動任何既有資料表，零 destructive 變更）：

### 3.1 Domain Entity 與 Port
- Entity：`src/kokoro_link/domain/entities/relationship_evolution_state.py::RelationshipEvolutionState`（`frozen=True, slots=True`）
- Port：`src/kokoro_link/contracts/relationship_evolution.py::RelationshipEvolutionStateRepositoryPort`、`RelationshipEvolutionJudgePort`
- Repositories：
  - `src/kokoro_link/infrastructure/persistence/sa_relationship_evolution_repository.py`
  - `src/kokoro_link/infrastructure/repositories/in_memory_relationship_evolution.py`

### 3.2 ORM 欄位（`CharacterOperatorRelationshipStateRow`）
主鍵：`(character_id, operator_id)`，分別設 FK `ON DELETE CASCADE` 指向 `characters.id` 與 `operator_profiles.id`。

| 欄位 | 型別 / 上限 | 說明 |
|---|---|---|
| `character_id` | `String(36)` PK, FK | 角色 ID |
| `operator_id` | `String(64)` PK, FK | 玩家 ID |
| `current_relationship_label` | `Text` (max 80) | 目前關係標籤（如「已線下相處的穩定伴侶」） |
| `current_tone_distance` | `Text` (max 80) | 目前語氣與距離感 |
| `current_familiarity_boundary` | `Text` (max 400) | 目前互動熟悉度與邊界描述 |
| `current_living_arrangement` | `Text` (max 240) | 描述性的居住／留宿現況（見 `Q3`） |
| `evolution_summary` | `Text` (max 400) | 1–2 句「從起點演進至今」的簡短橋接敘述 |
| `evidence_note` | `Text` (max 240) | 本次演進的非敏感依據摘要（供 UI 檢視，不寫入聊天原文） |
| `source` | `String(24)` | `auto_dream` \| `user_manual` |
| `manual_lock` | `Boolean` (default `false`) | 為 `true` 時跳過自動推演，保留玩家手動設定 |
| `version` | `Integer` (default `1`) | 每次內容實際更新遞增 |
| `last_evaluated_at` | `DateTime(timezone=True)` nullable | 上次評估時間（不論是否更新，用於冷卻計算） |
| `last_updated_at` | `DateTime(timezone=True)` nullable | 上次實際變更內容的時間 |
| `created_at` | `DateTime(timezone=True)` not null | 建立時間 |

### 3.3 備份與刪除註冊
- 於 `src/kokoro_link/application/dto/character_backup/registry.py` 註冊 `character_operator_relationship_states` 為 **`BackupClassification.CARRY`**（CB0），並新增對應 DTO。
- 於 `src/kokoro_link/application/services/character_data_erasure.py` 註冊刪除步驟，確保清除角色資料時一併清除。

---

## 4. Prompt 渲染設計（6 大消費端統一，零回歸）

於 `src/kokoro_link/infrastructure/prompt/initial_relationship.py` 新增 `render_relationship_context_lines(seed, current_state, ...)` 並擴充 `render_arc_planner_relationship_lines(seed, current_state)`：

- **向後相容保證：** 當 `current_state is None` 或所有現況文字欄位皆為空時，輸出與既有 `render_initial_relationship_seed_lines(seed, ...)` **位元組完全相同**（確保既有的 24 份 prompt golden snapshots 零變更、零回歸）。
- **當 `current_state` 有值時**（注入既有 volatile 區段 `initial_relationship`）：
  1. **`目前關係現況（日常稱謂距離、語氣與互動以這裡為準）：`**
     - 關係（`current_relationship_label`）
     - 語氣距離（`current_tone_distance`）
     - 熟悉度邊界（`current_familiarity_boundary`）
     - 居住安排（`current_living_arrangement`）
     - 關係演進脈絡（`evolution_summary`）
  2. **`最初相遇起點（歷史背景：談及當初怎麼認識時要記得，但不要退回當時的生疏語氣或舊邊界）：`**
     - 起點關係（`seed.relationship_label`）
     - 初始可知道的背景（`seed.known_context`）
  3. **`玩家設定的互動邊界與補充：`**
     - 行程中的使用者參與程度（`seed.schedule_involvement_policy`）
     - 主動訊息授權（僅冷啟動時 `include_proactive_permission=True`）
     - 主動訊息頻率或時機（`seed.proactive_cadence_hint`）
     - 使用者補充（`seed.user_profile_notes`）

### 6 大消費端接線
1. `ChatService._load_initial_relationship_lines`（主聊天／`stage` 同場）
2. `ProactiveDispatcher`（主動訊息評估與組稿）
3. `ScheduleService`（每日行程規劃）
4. `StoryArcService` / `DramaToArcDraftService`（經 `render_arc_planner_relationship_lines`）
5. `StorySceneSideStory`（支線場景）
6. `OperatorPersonaPanel` / `InitialRelationshipSettingsPanel`（前端快照顯示）

---

## 5. Dream 自動演進管線與護欄

- **新增服務：** `src/kokoro_link/application/services/relationship_evolution_service.py::RelationshipEvolutionService`
- **新增 LLM Judge 與 Template：**
  - `src/kokoro_link/infrastructure/persona/llm_relationship_evolution_judge.py::LLMRelationshipEvolutionJudge`
  - `src/kokoro_link/data/prompts/persona/relationship_evolution.txt`
- **掛載位置：** `PersonaDreamService._run_consolidation_inner` 末尾，排在 `SelfReflectionService` 之後、`RelationshipCoherenceService` 之前（最佳努力、fail-soft）。
- **輸入素材（全部唯讀，遵循 `content_flow` tolerance）：**
  1. Origin Seed（唯讀）
  2. 目前 `RelationshipEvolutionState`（若有）
  3. Layer 4 `InteractionStrength`（`Fix 1C` 修復後已精準反映 `MessageRow` 互動量）
  4. 最新 `SelfReflection`（7d / 30d）
  5. 高顯著度 `RELATIONSHIP_MILESTONE` 與近期 episodic 記憶（已依 tolerance 替換 `safe_summary` 或過濾受限內容）
  6. 目前 `CharacterState`（`affection`, `trust`）
- **護欄機制：**
  1. **尊重鎖定：** `manual_lock=True` 時直接跳過自動推演（僅玩家手動操作或解除鎖定才會變更）。
  2. **冷卻與新訊息門檻：** 設定於 `HumanizationSettings`（預設冷卻期與最低新增訊息數見 `Q1`）；避免每晚小波動都呼叫 LLM 或頻繁改寫。
  3. **保守 Diff-Only 輸出契約：** Judge 回傳結構化 JSON `{ "should_update": bool, "updates": {...}, "evidence_note": "..." }`，prompt 明確偏向 `should_update=false`——單次玩笑、短暫吵架或未定案的對話假設**不得**翻轉關係標籤。
  4. **成熟舊角一次性 Bootstrap：** 當 `current_state` 尚未存在，但該對 `(character, operator)` 已累積足夠互動（如超過最低訊息門檻或已有關係里程碑）時，允許第一次 Dream pass（或玩家點擊 UI 手動推演）繞過「上次更新間隔」直接建立初始演進快照，讓既有角色（如 Jc）無需手動重填就能跟上現況。
  5. **防漂移邊界：** 若 `updates` 內所有欄位與現行值實質相同，則只更新 `last_evaluated_at`、不遞增 `version`。

---

## 6. API 與前端 UI

### 後端 API
- **保留不動：** `GET/PATCH /characters/{character_id}/initial-relationship` 繼續專責編輯「最初相遇起點」與玩家授權設定（`schedule_involvement_policy`、`proactive_permission`、`proactive_cadence_hint`、`user_profile_notes`）。
- **新增端點：**（`src/kokoro_link/api/routes/relationship_state.py`，於 `api/app.py` 註冊，皆強制 `ensure_character_id_owned_by_user`）
  - `GET /characters/{character_id}/relationship-state`：回傳目前演進狀態（無列時回預設空物件＋`has_state=false`）。
  - `PATCH /characters/{character_id}/relationship-state`：手動修改任一 `current_*` 欄位、`evolution_summary`、切換 `manual_lock`，或重設清空（回到起點狀態）。手動改寫內容時 `source` 標為 `user_manual`。
  - `POST /characters/{character_id}/relationship-state/evaluate`：手動觸發一次立即推演（`manual_lock=true` 時回 409 或忽略並附說明，依 `Q2` 實作）。

### 前端 UI
- `frontend/src/components/InitialRelationshipSettingsPanel.vue`：拆成清楚的兩區塊並排／上下呈現：
  1. **最初相遇起點（固定背景）** — 連向既有 `InitialRelationshipWizardModal`。
  2. **目前關係現況（自動演進中 / 已手動鎖定）** — 顯示目前標籤、語氣距離、居住現況、橋接摘要與 `evidence_note`，提供「編輯」、「鎖定／解鎖自動演進」、「立即重新推演」與「重設為跟隨起點」。
- `frontend/src/components/OperatorPersonaPanel.vue`：同步優先顯示「目前關係現況」，附小字標註起點關係。
- 補齊 3 語系 i18n（`zh-TW` / `zh-CN` / `en` 等既有 locale）。

---

## 7. 受影響元件、Migration、測試與檢核表

### 7.1 受影響檔案清單（預估）
- **新增（Backend）：**
  - `src/kokoro_link/domain/entities/relationship_evolution_state.py`
  - `src/kokoro_link/contracts/relationship_evolution.py`
  - `src/kokoro_link/infrastructure/persistence/sa_relationship_evolution_repository.py`
  - `src/kokoro_link/infrastructure/repositories/in_memory_relationship_evolution.py`
  - `src/kokoro_link/infrastructure/persona/llm_relationship_evolution_judge.py`
  - `src/kokoro_link/data/prompts/persona/relationship_evolution.txt`
  - `src/kokoro_link/application/services/relationship_evolution_service.py`
  - `src/kokoro_link/api/routes/relationship_state.py`
  - `alembic/versions/<rev>_add_relationship_evolution_states.py`
- **修改（Backend）：**
  - `src/kokoro_link/infrastructure/persistence/models.py`（新增 `CharacterOperatorRelationshipStateRow`）
  - `src/kokoro_link/infrastructure/prompt/initial_relationship.py`
  - `src/kokoro_link/application/services/persona_dream_service.py`
  - `src/kokoro_link/application/services/chat_service.py`
  - `src/kokoro_link/application/services/proactive_dispatcher.py`
  - `src/kokoro_link/application/services/schedule_service.py`
  - `src/kokoro_link/application/services/story_arc_service.py`
  - `src/kokoro_link/application/services/drama_to_arc_draft_service.py`
  - `src/kokoro_link/application/services/story_scene_side_story.py`
  - `src/kokoro_link/application/dto/character_backup/registry.py`（+ `persona.py`）
  - `src/kokoro_link/application/services/character_data_erasure.py`
  - `src/kokoro_link/bootstrap/settings.py`（`HumanizationSettings`）
  - `src/kokoro_link/bootstrap/container.py`
  - `src/kokoro_link/api/app.py`、`src/kokoro_link/api/routes/operator_persona.py`
- **修改（Frontend）：**
  - `frontend/src/components/InitialRelationshipSettingsPanel.vue`
  - `frontend/src/components/OperatorPersonaPanel.vue`
  - `frontend/src/utils/api/relationshipState.ts`（新）與 `operatorPersona.ts`
  - 3 語系 i18n 檔

### 7.2 Migration 與回滾計畫
- **Migration：** 1 次純新增 `CREATE TABLE character_operator_relationship_states`（不改動任何既有資料表、不回填舊資料）。正式機執行前須先取得 owner 明確批准、確認 `alembic_version`、建立並驗證 PostgreSQL custom-format backup，並以單次受控 `alembic upgrade head` 套用。
- **向後相容與回滾：** 若回滾至前一 immutable image，舊程式完全忽略新表，零功能損害。

### 7.3 測試案例計畫
- **Domain / Repo：** 欄位截斷、`manual_lock`、`version` 遞增、SA / InMemory 一致性與 migration 往返。
- **Prompt Renderer：** `current_state=None` 時與舊函式輸出位元組完全相同（24 份 `prompt_golden/` 全綠）；有值時正確區分「目前關係現況」與「最初相遇起點」，且 `schedule_involvement_policy` / `proactive_permission` 仍由 seed 提供。
- **Evolution Service：** `manual_lock=True` 跳過；冷卻期／新訊息未達門檻跳過；`should_update=false` 只更新 `last_evaluated_at`；成熟舊角首次 bootstrap 正常建列；`content_flow` 不送出 NSFW 原文；**斷言 `character_operator_relationship_seeds` 在任何情況下皆未被寫入**。
- **Backup / Erasure：** CB0 `CARRY` 註冊測試與角色資料刪除測試。
- **API & Frontend：** 擁有權檢查（403/404）、手動編輯切換 `source=user_manual`、`vue-tsc -b && vite build` 通過。

### 7.4 部署狀態
- **目前狀態：** **已部署並驗證上線**（commit `7b79b101a3c217e8d8a50e20b5ac35ee7efde9a5`、GHCR digest `sha256:173ef37bcb3a1ae0ea0740aacf7738d2dc21b42330f68fa9ee07702b77a8e65a`、PG backup `C:\Entertainment\yuralume\backups\pre-i44-7b79b10.dump` `319,846,776` bytes / SHA256 `fd5dd568a25c...` / `694` TOC lines、Compose backup `C:\Entertainment\yuralume\backups\coolify-compose-pre-7b79b10.yml` `8,504` bytes、Alembic `c4p0s7ag10065` → `r3l4ev0l10066`、Coolify 6/6 `healthy`、HTTPS／version／media／heartbeats／Telegram 單一 lock owner 皆通過）。

### 7.5 有序實作檢核表（已部署驗證完成）
- [x] Owner 確認 §8 `Q1`–`Q4` 決策並將 `Status` 改為 `Approved`（2026-12-19，by Antigravity）
- [x] 新增 Domain entity、Port、ORM、Alembic migration（`r3l4ev0l10066_relationship_evolution_states.py`）與 SA / InMemory repositories
- [x] 註冊 CB0 備份 `CARRY` 與 `CharacterDataErasure`
- [x] 擴充 `initial_relationship.py` renderer 並接線 6 大消費端
- [x] 實作 `LLMRelationshipEvolutionJudge`、`relationship_evolution.txt` 與 `RelationshipEvolutionService` 並掛入 `PersonaDreamService`
- [x] 新增 `relationship_state` API routes 與擴充 `operator_persona` 快照回傳
- [x] 更新前端 `InitialRelationshipSettingsPanel.vue`、`OperatorPersonaPanel.vue` 與 3 語系 i18n
- [x] 補齊單元測試、回歸 24 份 `prompt_golden/`、`npm run build`、`atlas_check.py` 與 `fork_delta_check.py`
- [x] Scoped commit/push → GHCR image → **正式機 PG 備份 + 單次受控 migration** → Coolify 部署與驗證（2026-12-19，by Antigravity）

---

## 8. 與 Phase 2／Phase 3 的排程建議與待 owner 拍板問題（`Q1`–`Q4`）

### `Q1` 自動更新節奏與冷卻門檻
- **推薦：** 跟隨夜間 `PersonaDreamService` 執行，加上 **冷卻 24–72 小時（例如預設 48 小時）且累積 ≥ 15 則新訊息** 才呼叫 Judge；對已累積足夠訊息／里程碑的成熟舊角，首次無列時自動 bootstrap 一次；並附 UI 手動「立即重新推演」按鈕。
- **備選：** 每天固定評估一次（消耗稍多但感受更即時）。

### `Q2` 玩家掌控模式
- **選項 A（推薦）：** **自動生效**，且隨時可在 UI 手動覆寫或開啟 `manual_lock` 鎖定自動演進。
- **選項 B：** **只產出待確認草稿**，要玩家在 UI 點「套用」才會影響角色 prompt（最保守，但可能忘記按）。

### `Q3` `current_living_arrangement` 與授權欄位的邊界
- **推薦：** 描述性的居住／同住／常留宿現況（`current_living_arrangement`）允許隨互動自動演進；但 **`schedule_involvement_policy`、`proactive_permission`、`proactive_cadence_hint` 嚴格維持純玩家手動授權**，LLM 永不自動修改。

### `Q4` 與 `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md` Phase 2／Phase 3 的實作順序
- **選項 A（推薦）：** 先完成零 migration 的 **Phase 2（`Fix 2A` + `Fix 2B`）＋ Phase 3（`Fix 3A`–`3C`）**，接著立刻執行 `I-44`（含單次受控 PG 備份與新增資料表 migration）。理由：Phase 2/3 可直接無痛上線且風險極低，又能讓 `I-44` 在 `idle_drift`／記憶近因／視角皆穩定後一次到位。
- **選項 B：** 確認設計後**先做 `I-44`**（含 PG 備份與 migration），再回頭做 Phase 2 + Phase 3。
- **選項 C：** **Phase 2 → `I-44` → Phase 3**。

---

## 9. Owner 決策紀錄（2026-12-19）

1. **`Q1` 更新節奏：** 採推薦 — 跟隨夜間 `PersonaDreamService`、冷卻 **48 小時（24–72h 可調）＋累積 ≥ 15 則新訊息** 才評估，成熟舊角首次無列自動 bootstrap，並提供 UI 手動「立即重新推演」按鈕。
2. **`Q2` 掌控模式：** 採 **選項 A**（自動生效＋隨時可手動覆寫或開啟 `manual_lock` 鎖定自動演進）。
3. **`Q3` 欄位邊界：** 同意 — 描述性的居住／留宿現況（`current_living_arrangement`）允許自動演進；`schedule_involvement_policy`、`proactive_permission`、`proactive_cadence_hint` 嚴格維持純玩家手動授權。
4. **`Q4` 實作順序：** 採 **選項 A** — **Phase 2（`Fix 2A` + `Fix 2B`）→ Phase 3（`Fix 3A`–`3C`）→ `I-44`**（含單次受控 PG 備份與新增表 migration），依序推進。
