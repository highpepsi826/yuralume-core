# 創作專區 NSFW 模式支援與本地單槽模型重新排程設計參考

**Status:** Draft (2026-12-25, owner 已拍板 `Q1`–`Q4`；暫存待全系統排程與並發架構盤點定案後再排入實作，by Antigravity)  
**Date:** 2026-12-25 (by Antigravity)  
**Backlog ID:** `I-48`  
**Atlas:** [docs/atlas/change-map.md](docs/atlas/change-map.md) §13、[docs/atlas/domains/nsfw.md](docs/atlas/domains/nsfw.md)、[docs/atlas/invariants.md](docs/atlas/invariants.md) §D  
**Related:** [NSFW_MODE_OPTIMIZATION_REFERENCE.md](NSFW_MODE_OPTIMIZATION_REFERENCE.md)（`I-47`）、[STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md](STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md)（`I-46`）

---

## 1. 問題背景與程式碼查證結果（基準 `1d1027b`）

2026-12-25 查證現行創作專區（短篇小說 Fusion Story／分歧劇場 Branching Drama）後，確認存在兩大類斷點，使其目前**無法使用 NSFW mode，也無法穩定跑在單槽本地模型（例如 Strata RTX 4080）上**：

### 1.1 NSFW 路由與語意斷點

1. **全部 8 個創作 LLM 執行器皆未吃到 NSFW 路由**：
   - `active_llm_provider.py::_read_nsfw_target` 在 `character is None` 時一律回傳 `None`。
   - `FusionStoryPlanner`／`Writer`／`Critic`／`Polisher` 與 `BranchingDramaPlanner`／`Director`／`Critic`／`Polisher` 呼叫 `ModelResolver.generate()` 或 `studio_sampling.py::generate_with_studio_sampling()` 時**皆未傳入 `character`**，即使開啟全域 NSFW mode，所有創作文字生成仍走正常路由（通常是 frontier 雲端模型）。
2. **生圖卻有傳 `character`，造成「文圖路由不一致」**：
   - `BranchingDramaService._generate_node_image` 有傳入 `character=ctx.characters[0]`，因此開啟 NSFW mode 時，場景圖會切往 NSFW 圖片設定（或依 `image_profile_id=None` 拒絕出圖），但劇情文字卻仍留在正常模型。
3. **無作品級 NSFW 標記與成人向創作指引**：
   - 全域 NSFW 開關採 30 分鐘閒置 TTL；長篇創作動輒 15–40 分鐘，中途過期即可能切回 frontier 模型。
   - 創作模板（`data/prompts/fusion/*`、`data/prompts/branching/*`）目前無成人向／女性向主動前戲創作指引，且採樣直接共用偏保守的 `site.studio_sampling`。
4. **未隔離 `content_tolerance`**：
   - 若未來引入作品級 NSFW，必須同步確保送往雲端結構化模型（例如混合模式下的 `planner`／`critic`）時不外洩成人原文（`content_tolerance` 依實際路由決定，fail-closed）。

### 1.2 本地單槽模型執行與排程斷點

1. **短篇小說（Fusion Story）**：
   - 預設 `plan`（8 幕／6,400 字）→ `write_all`（串行 8 幕，每幕存 DB checkpoint）→ `_stage_polish`（Critic-first 最多 3 輪）。
   - 全流程可達 **`10–42` 次**長文本 LLM 呼叫（`polish_spot` 每輪最多 10 段逐一重寫 × 3 輪）。
   - `polish_whole` 會要求模型單次輸出 **6,400–10,000+ 字全文**，在非串流 `read=300s`（加上 MoE 卸載＋預設 reasoning）下極容易逾時或截斷。
2. **分歧劇場（Branching Drama）**：
   - `_generate_layer` 寫死 **`_OUTLINE_CONCURRENCY = 5`**（以 `asyncio.gather` 同時打 5 筆 LLM），預抓 `OUTLINE_PREFETCH_DEPTH = 2` 層。
   - 建立時串行預生 `IMAGE_PREFETCH_DEPTH = 2` 層共 4 張場景圖，若與本地 LLM 共用 RTX 4080 16GB VRAM 易發生爭搶。
   - 玩家每次選分支須串行等待 `narrate` → `critic` → `polisher`（3 次阻塞呼叫），並立刻在背景 `_spawn(_run_prefetch)` 預抓往下 2 層子樹大綱與圖片，與 `respond_in_scene`／`classify` 互搶單槽。
3. **無跨任務／跨進程單槽閘門**：
   - 兩項服務均在 `app`（`api` 角色）進程內以 `asyncio.create_task` 執行，僅以 per-target `StudioExecutionLease`（TTL 120s，防多副本重跑同一作品）保護，**未接入 `NsfwLocalExecutionGate`**，故與聊天前台或另一部創作任務之間沒有任何排隊與搶佔保護。

---

## 2. 已定案決策（2026-12-25 owner 拍板）

- **`Q1`（範圍）**：**短篇小說（Fusion Story）與分歧劇場（Branching Drama）一起改**。
- **`Q2`（模型分工）**：支援 **混合模式**（雲端快模型負責結構化 JSON 大綱／審稿，本地 NSFW 模型負責正文與對話），**同時必須保證「純本地單槽」也能獨立完整跑起來**。
- **`Q3`（短篇本地潤稿策略）**：**直出**（`1` 次大綱規劃 + `N` 次逐幕撰寫，**0 輪潤稿**，停用 `polish_whole`；保留逐幕 DB checkpoint 續寫）。
- **`Q4`（分歧劇場場景圖）**：**保留自動預生圖，但一次嚴格只生 1 張（`concurrency=1`）**；**若 NSFW 目標已設定 `image_profile_id = None`（不出圖），則嚴格不出圖且絕不 fallback 回正常生圖 profile**（直接靜默跳過預生圖，不產生錯誤訊息洗版）。

---

## 3. 目標架構設計（零 DB Migration）

### 3.1 作品級 NSFW 標記與持久化（零 migration）

- 沿用 `I-46` 的 `studio_writing_style_store.py` 模式，重用 `app_runtime_settings` 隔離前綴（例如 `studio_nsfw:fusion:{story_id}`、`studio_nsfw:drama:{drama_id}`）儲存作品建立時鎖定的內容模式快照：
  - `content_mode`: `"normal" | "nsfw"`（寫入時決定，不可事後由文字掃描推斷或回填）
  - `execution_profile`: `"auto" | "hybrid" | "local_serial"`（預設依實際目標 provider 是否為單槽／`local_friendly` 自動推導，也可於建立表單手動覆寫）
- 優點：**零 DB migration**；且一旦作品建立為 `nsfw`，整篇創作與續寫都讀取作品自身的快照，**不受全域 30 分鐘閒置 TTL 中途過期影響**。

### 3.2 統一路由與混合／純本地雙模式

- 全部 8 個創作執行器與 `studio_sampling.py::generate_with_studio_sampling` 補齊 `character=ctx.characters[0]` 與明確的 `content_mode` / `routing_profile` 傳遞：
  - **純本地模式（或無雲端分工設定）**：規劃、撰寫、互動回應、分類全部走 NSFW 目標（fail-closed，套用目標的 `reasoning`、`max_tokens`、`request_timeout_seconds` 與 NSFW 採樣）。
  - **混合模式（當管理端設定了雲端結構化模型或對應 carve-out）**：
    - `fusion_story_planner`、`branching_drama_planner`（以及可選的 `classify`）走雲端快模型，輸出 JSON 更穩且不佔本地 GPU；
    - 凡可能包含成人描寫的正文（`writer`、`narrate`、`polisher`、`respond_in_scene`）一律留在 NSFW 目標（fail-closed）。
    - **安全紅線**：若混合模式下雲端 `planner` 收到包含敏感設定的素材，需遵循既有 `content_tolerance` 規則（`community` vs `frontier`），不在未清洗的情況下把已標記 NSFW 的記憶原文送往 frontier。
  - **生圖一致性（確認 `Q4`）**：`BranchingDramaService._generate_node_image` 在作品為 `nsfw` 且 `nsfw_target.image_profile_id is None` 時直接跳過預生圖與手動繪製（回傳明確「NSFW 已停用產圖」狀態，永不 fallback 正常 image profile）。

### 3.3 成人向創作外置範本（零影響 NORMAL 作品）

- 新增 2 份外置範本（`important=True`, `player_editable=False`），註冊至 `infrastructure/prompts/registry.py`：
  - `src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`
  - `src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`
- 內容延續 `I-47` 女性向核心（角色依性格主動推進、主動前戲與身體官能刺激、不 OOC、直白感官詞、明確拒絕即停）並與 `I-46` 聲線指紋（`voice_summary()`）及去 AI 腔紀律（`FICTION_PROSE_LINES`）相容。
- **一般（`normal`）作品完全不注入此段**，輸出與既有行為保持一致。

### 3.4 單槽重新排程（對接統一排程層或既有閘門）

> 註：建議先完成全系統統一資源池／單槽閘門規劃（見本次對話的全系統排程盤點），讓本方案直接掛載至統一的 `ResourceSlotGate`；若選擇先單獨落地 `I-48`，則暫接既有 `NsfwLocalExecutionGate.background(...)`。

- **跨進程優先級**：
  - 創作專區批次任務（大綱、撰寫、預抓）走低優先權背景槽（`background` / `P3 STUDIO_BATCH`），**即時聊天（`foreground` / `P0`）永遠可插隊優先執行**。
  - 玩家當下正在玩的互動選擇（`narrate` / `respond_in_scene`）優先於背景 `prefetch`。
- **租約寬度**：本地單槽執行下，`StudioExecutionLease` TTL 須大於或等於 `request_timeout_seconds`（加上心跳續期），避免單幕生成較久時被誤判失去租約。
- **短篇小說（Fusion Story）本地流程（`Q3`）**：
  - `1` 次 `plan` → `N` 次串行 `write_beat`（每幕完成立刻寫入 DB checkpoint）→ **直接完成（0 輪潤稿，跳過 `_stage_polish` 與禁用 `polish_whole`）**。
  - 全流程從 `10–42` 次呼叫壓至固定 **`N + 1` 次**（預設 `9` 次，若使用者調為 `6` 幕則僅 `7` 次）。
- **分歧劇場（Branching Drama）本地流程（`Q4`）**：
  - `_OUTLINE_CONCURRENCY` 由 `5` 降為 **`1`**（嚴格串行）。
  - `OUTLINE_PREFETCH_DEPTH` 由 `2` 降為 **`1`**（只在需要前預抓 1 層，避免指數爆量）。
  - 玩家選分支改為**單次 `narrate` 直接呈現**（跳過同步 `critic` → `polisher` 3 連擊等待）。
  - 自動預生圖維持開啟（`Q4`），但 **一次嚴格只生 1 張（`concurrency=1`）** 且透過資源池避免與本地 LLM 同時搶佔 RTX 4080 VRAM；當 `nsfw_target.image_profile_id is None` 時**完全跳過不生圖**。

---

## 4. 明確非目標（Non-Goals）

- 不改動 `BranchingDrama` 既有的 `build_persona_only` 記憶隔離不變式。
- 不對既有已建立作品做文字內容掃描或回填 `content_mode`。
- 不修改 `normal` 作品的預設潤稿輪數（維持 `_MAX_POLISH_ROUNDS = 3`）或並發參數（雲端模型仍享原有並行效能）。
- 不新增任何資料庫 schema migration。

---

## 5. 相容性與風險控制

1. **零 DB migration**：舊作品無 `studio_nsfw:*` 紀錄時一律視為 `normal`，完全向後相容。
2. **中斷續寫安全**：短篇小說保留每幕 checkpoint、分歧劇場保留已持久化節點，重啟後由 `StudioJobRecoveryService` 接續未完成部分。
3. **VRAM 安全**：若本地 Strata 與 ComfyUI 共享同一張 RTX 4080 16GB，必須透過共享資源池互斥（一次只跑 LLM 或一次只跑生圖），否則 `Q4` 的自動預生圖仍可能觸發 OOM 或極端變慢。
4. **`PF-19` 安全**：新增範本皆為全新邏輯名稱，不更動既有 `fusion/writer.txt`、`branching/planner_*.txt` 等範本佔位符。

---

## 6. 預計受影響檔案

- `src/kokoro_link/application/services/studio_nsfw_store.py`（新，或併入 `studio_writing_style_store.py`）
- `src/kokoro_link/application/services/fusion_story_service.py`、`fusion_story_planner.py`、`fusion_story_writer.py`、`fusion_story_critic.py`、`fusion_story_polisher.py`
- `src/kokoro_link/application/services/branching_drama_service.py`、`branching_drama_planner.py`、`branching_drama_director.py`、`branching_drama_critic.py`、`branching_drama_polisher.py`
- `src/kokoro_link/infrastructure/prompt/studio_sampling.py`
- `src/kokoro_link/infrastructure/prompts/registry.py`
- `src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`（新）、`src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`（新）
- `src/kokoro_link/api/routes/fusion_story.py`、`src/kokoro_link/api/routes/branching_drama.py`
- `frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、對應 API 與三語 locales
- `tests/unit/`：新增創作專區 NSFW 路由／單槽串行／停圖絕不 fallback／混合與純本地雙模式測試

---

## 7. 測試案例計畫

- [ ] **路由與一致性**：8 個執行器在 `nsfw` 作品上皆正確路由至 NSFW target（不再因 `character=None` 退回正常路由），且不受全域 30m TTL 過期影響。
- [ ] **混合模式 vs 純本地模式**：混合模式下 `planner` 走雲端、`writer`/`narrate` 走 NSFW；純本地模式下所有步驟皆可完成且維持 0 並發。
- [ ] **短篇直出（`Q3`）**：本地模式固定執行 `1` 次規劃 + `N` 次撰寫、`0` 輪潤稿、不進入 `polish_whole`，且中途失敗可從 checkpoint 續寫。
- [ ] **分歧劇場單槽與停圖（`Q4`）**：本地模式 `_OUTLINE_CONCURRENCY=1`、`OUTLINE_PREFETCH_DEPTH=1`、單次 `narrate`、預生圖一次 1 張；`image_profile_id=None` 時零生圖呼叫且無 fallback。
- [ ] **優先級搶佔**：創作進行中收到聊天請求，聊天可插隊先取得單槽。
- [ ] **正常模式回歸**：`normal` 作品與 `BranchingDrama` `build_persona_only` 隔離行為零回歸。

---

## 8. 實作順序清單（暫緩，待全系統排程架構拍板）

1. [ ] 確認是否先落地全系統統一資源池／排程層（候選 `I-49`），再在其上實作 `I-48`
2. [ ] 新增作品級 `content_mode` / `execution_profile` 持久化與 API 欄位（零 migration）
3. [ ] 新增 2 份外置成人向創作範本並註冊至 `registry.py`
4. [ ] 接通 8 個創作執行器之 `character`、`content_mode`、混合／純本地路由與 runtime overrides（`max_tokens`／`timeout`／`reasoning`）
5. [ ] 實作短篇直出（0 輪潤稿＋checkpoint）與分歧劇場單槽重排程（`concurrency=1`、`prefetch=1`、單次 `narrate`、停圖嚴格跳過）
6. [ ] 接通跨進程資源槽閘門（聊天優先搶佔）與 `StudioExecutionLease` TTL 對齊
7. [ ] 更新前端建立表單（NSFW 開關與模式顯示）與三語 i18n
8. [ ] 補齊單元測試、更新 Atlas / `FORK_DELTA.md` / `FEATURE_MANUAL.md` / `IDEAS_BACKLOG.md`
9. [ ] 執行測試、建置、commit/push、Coolify 部署與驗證
