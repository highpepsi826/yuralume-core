# 創作專區 NSFW 模式支援與本地單槽模型重新排程設計參考

**Status:** v3 PO18 五幕肉文專屬重構實作中（2026-12-26，Owner 已拍板 5 幕並切換 `sc117 Qwen3.8`，零 DB migration；v2.1 `eec14ae` 已部署，by Antigravity）  
**Date:** 2026-12-26 (revised from 2026-12-25, by Antigravity)  
**Backlog ID:** `I-48`  
**Depends on:** [UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md](UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md)（`I-49`，已於 `fcb7f7d` 上線驗證）  
**Atlas:** [docs/atlas/change-map.md](docs/atlas/change-map.md) §13、[docs/atlas/domains/nsfw.md](docs/atlas/domains/nsfw.md)、[docs/atlas/invariants.md](docs/atlas/invariants.md) §D  
**Related:** [NSFW_MODE_OPTIMIZATION_REFERENCE.md](NSFW_MODE_OPTIMIZATION_REFERENCE.md)（`I-47`）、[STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md](STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md)（`I-46`）

---

## 1. 查證基線與 `I-49` 上線後的新現況（基準 `fcb7f7d`）

### 1.1 `I-49` 已經解決的基礎設施（本案直接重用，不重複造輪子）

`I-49`（`bf87f7a` → `fcb7f7d`）已在正式機上線並驗證：

- **統一跨進程 `ResourceSlotGate`**：重用 `background_runtime_leases` 原子租約＋心跳續期（`ttl / 3`），搭配 `P0`–`P4` `resource_priority_scope`。
- **Adapter 出口包裹**：`GatedChatModel`（對外暴露 `is_single_slot` / `resource_pool_key`，克隆保留閘門）、`GatedImageProvider`、`GatedEmbedder`；未設 `max_concurrency` / `resource_pool` 的雲端連線零開銷直通。
- **創作專區已接上的優先權 scope**：
  - `FusionStoryService._run_scoped` → `P3_STUDIO_BATCH`
  - `BranchingDramaService` 建立 / prefetch → `P3_STUDIO_BATCH`
  - `BranchingDramaService.interact_session` / `advance_session` → `P0_INTERACTIVE_CHAT`
  - `BranchingDramaService._redraw_node_image` → `P1_INTERACTIVE_MEDIA`
- **`StudioLeaseSession` 心跳已就緒**：`src/kokoro_link/application/services/studio_execution_lease.py::StudioLeaseSession` 開啟期間每 `ttl / 3`（預設 `40s`）背景續期，且 `max_lifetime=None`，長幕生成不會無故掉租約。
- **隱含單槽保護**：`NsfwLocalExecutionGate` 已收斂委派至 `ResourceSlotGate`（若 `nsfw_target.local_friendly=True` 且 provider 尚未設定 `max_concurrency`，自動隱含 `max_concurrency=1`）。

### 1.2 仍待 `I-48` 修補的 4 個真實斷點（`fcb7f7d` 程式碼查證）

1. **全部 8 個創作 LLM 執行器仍未吃到 NSFW 路由**：
   - `active_llm_provider.py::_read_nsfw_target` 在 `character is None` 時一律回傳 `None`。
   - `FusionStoryPlanner`／`Writer`／`Critic`／`Polisher` 與 `BranchingDramaPlanner`／`Director`／`Critic`／`Polisher` 呼叫 `ModelResolver.generate()` 或 `studio_sampling.py::generate_with_studio_sampling()` 時**仍皆未傳入 `character` 或 `content_tolerance`**，無法觸發 NSFW 路由。
2. **自架環境的場景圖完全繞過 `ActiveImageProviderPort`（本次新增查證）**：
   - `container.py::_build_scene_image_port` 僅在 `settings.cloud.active=True` 時接線 `ActiveProviderSceneImageAdapter`；**自架部署（包含目前 OVHcloud 正式機，`settings.cloud.active=False`）只檢查舊 `settings.comfyui.enabled` → `ComfySceneImageAdapter`**，而後者完全丟棄 `character`、不讀後台圖片 profile、不讀 `nsfw_mode_target.image_profile_id`，也不經 `GatedImageProvider`。
   - 此外，`PreferenceBackedActiveImageProvider` 目前只讀 `active_target`（隨全域 30 分鐘聊天 TTL 過期），不讀 `configured_target`；若直接接上而不區分作品級 `content_mode="nsfw"`，NSFW 分歧劇場會在 30 分鐘後悄悄退回正常圖片 profile。
3. **`BranchingDramaService.start_session` 漏掛 `P0` 優先權**：
   - `interact_session`、`advance_session` 已進入 `P0_INTERACTIVE_CHAT`，但 `start_session` 尚未進入 `resource_priority_scope`（目前會落回預設 `P4_BACKGROUND_MAINTENANCE`），本地單槽排隊時會輸給背景維護任務。
4. **無作品級 NSFW 標記、無成人向創作範本、無單槽串行調度**：
   - 無作品級 `content_mode` / `execution_profile` 快照（創作中途受全域 30 分鐘聊天 TTL 過期影響）。
   - `data/prompts/fusion/*`、`data/prompts/branching/*`（含 `respond_in_scene`）尚無成人向／女性向主動前戲創作指引，且正文仍共用保守 `site.studio_sampling`。
   - **短篇小說（Fusion Story）**：預設 `plan`（8 幕 / 6,400 字）→ 串行 `write_all` → `_stage_polish`（最多 3 輪，含 `polish_whole` 單次 6,400–10,000+ 字易逾時）。
   - **分歧劇場（Branching Drama）**：`_generate_layer` 寫死 `_OUTLINE_CONCURRENCY = 5`、預抓 `OUTLINE_PREFETCH_DEPTH = 2`、建立時預生 `IMAGE_PREFETCH_DEPTH = 2` 層共 4 張圖，且 `start_session`／`advance_session` 每次同步跑 `narrate` → `critic` → `polisher`（3 連擊阻塞）。

---

## 2. 已定案決策（`Q1`–`Q4` 延續）與本次調整確認項（`A`、`B`）

### 2.1 已拍板決策（2026-12-25，延續不變）

- **`Q1`（範圍）**：**短篇小說（Fusion Story）與分歧劇場（Branching Drama）一起改**。
- **`Q2`（模型分工）**：支援 **混合模式**（雲端快模型負責結構化 JSON 大綱／分類，本地 NSFW 模型負責正文與對話），**同時保證「純本地單槽」也能獨立完整跑起來**。
- **`Q3`（短篇本地潤稿策略）**：**直出**（`1` 次大綱規劃 + `N` 次逐幕撰寫，**0 輪潤稿**，禁用 `polish_whole`；保留逐幕 DB checkpoint 續寫）。
- **`Q4`（分歧劇場場景圖）**：**保留自動預生圖，但一次嚴格只生 1 張（`concurrency=1`）**；**若 NSFW 目標已設定 `image_profile_id = None`（不出圖），則嚴格不出圖且絕不 fallback 回正常生圖 profile**（自動預生圖靜默跳過，不產生錯誤訊息洗版）。

### 2.2 本次對齊 `I-49` 後新增確認項（請 owner 拍板）

- **`A`（建立表單預設執行模式）**：NSFW 作品預設 **`auto`**——若正常路由是獨立雲端快模型則自動走 **`hybrid`**（雲端拒絕時自動退回一次本地 NSFW 重規劃）；若正常路由本身也是本地單槽模型則自動切 **`local_serial`**；並在建立表單提供 **「自動（混合優先）／強制純本地單槽」** 選項。
- **`B`（分歧劇場本地開局預建層數）**：本地單槽模式下採用 **`initial_outline_depth = 1`**（建樹只生 **1 個 root 節點 ＋ 1 張開場圖**，約 20–40 秒即可開玩；進入第 0 幕後由 `start_session` 觸發背景 `P3` 預抓第 1 層 3 分支與逐張配圖），同步修正 `initial_node_target` 進度條分母避免卡在低百分比。

---

## 3. 目標架構設計（零 DB Migration，直接掛載 `I-49`）

### 3.1 作品級 NSFW 快照（`studio_nsfw_store.py`，零 migration）

- 沿用 `I-46` 的 `studio_writing_style_store.py` 模式，重用 `app_runtime_settings` 隔離前綴（不在 `site.*` 內，不觸發 site-settings hot reload）：
  - `studio_nsfw:fusion:{story_id}`
  - `studio_nsfw:drama:{drama_id}`
- 儲存快照（寫入時決定，不可事後掃描文字推斷或回填）：
  - `content_mode`: `"normal" | "nsfw"`
  - `execution_profile`: `"auto" | "hybrid" | "local_serial"`
- **建立前同步檢核**（皆在計費與建列之前完成，避免殘留半成品或扣點退款）：
  - 若請求 `content_mode == "nsfw"`：雲端鎖定模式回傳 **403**；未配置 `nsfw_mode_service.configured_target` 回傳 **400**。
- **TTL 隔離**：一旦作品建立為 `nsfw`，所有後續生成、續寫、互動、場景圖皆讀取作品自身快照並走 `configured_target`，**不受全域 30 分鐘聊天 TTL 中途過期影響**。
- **`normal` 作品零改變**：維持 `character=None`，即使玩家在聊天視窗中途開啟全域 NSFW mode，也不會劫持進行中的正常作品。

### 3.2 統一路由、混合防拒絕退回與安全參數

- **NSFW 正文階段**（`FusionStoryWriter`、`FusionStoryPolisher`、`BranchingDramaDirector.narrate`、`BranchingDramaDirector.respond_in_scene`）與 **`local_serial` 全部階段**：
  - 傳入 `character=ctx.characters[0]` 與 `content_tolerance=CONTENT_TOLERANCE_COMMUNITY` → 經 `PreferenceBackedActiveLLMProvider` 穩定路由至 `configured_nsfw_target`（fail-closed，自動綁定 `nsfw_target.reasoning`，不繼承正常路由 reasoning）。
- **混合模式（`hybrid`）**：
  - `FusionStoryPlanner`、`BranchingDramaPlanner` 與 `BranchingDramaDirector.classify_tone` 走正常雲端路由（`character=None`）。
  - **防外洩紅線**：`FusionCharacterBriefBuilder` 為混合模式雲端規劃器建構 brief 時，必須過濾掉帶有 `content_mode:nsfw` 標籤的記憶，避免成人原文送往 frontier。
  - **防拒絕退回**：若雲端 `planner` 拋錯、被拒絕或輸出無法解析成合法 JSON 大綱，**自動改打一次本地 NSFW 目標重規劃**（並附上簡短親密節奏指引），不直接退化為靜態假大綱。
- **`NsfwModeTarget` 參數套用（保留 `GatedChatModel` 包裹）**：
  - 正文階段於 `studio_sampling.py::generate_with_studio_sampling` 優先套用 `nsfw_target.sampling`（取代偏保守的 `site.studio_sampling`）。
  - 所有 NSFW 創作呼叫套用 `with_runtime_overrides(read_timeout_seconds=nsfw_target.request_timeout_seconds, max_tokens=max(nsfw_target.max_tokens, 2048) if nsfw_target.max_tokens else None)`（`GatedChatModel` 克隆會保留閘門；`>= 2048` 地板避免聊天短回覆 `max_tokens` 截斷小說幕或大綱 JSON）。

### 3.3 自架生圖接通 `ActiveImageProviderPort` 與 `Q4` 停圖絕不 Fallback

1. **`container.py::_build_scene_image_port` 升級**：
   - 自架模式（`settings.cloud.active=False`）下，只要 `ImageProfileRegistry` **有任何已註冊 profile**，即使用 `ActiveProviderSceneImageAdapter`（自動吃進 `I-49` 的 `GatedImageProvider` 與選填 `resource_pool` 互斥）。
   - 僅當 `ImageProfileRegistry` 無任何 profile 且舊 `settings.comfyui.enabled=True` 時，才退回舊 `ComfySceneImageAdapter`。
2. **作品級 `content_mode="nsfw"` 生圖路由（不受 30m TTL 影響）**：
   - 擴充 `ActiveImageProviderPort` / `ActiveProviderSceneImageAdapter` / `BranchingDramaService` 支援明確的 `content_mode`（或 `require_nsfw_target`）參數：
     - 作品為 `nsfw` 時讀取 `nsfw_mode_service.configured_target`（而非僅看 `active_target`）。
     - 若 `configured_target.image_profile_id is None`：
       - **自動預生圖**：靜默跳過（0 次生圖呼叫、零 error log 洗版、絕不 fallback 正常 profile）。
       - **手動重繪（`regenerate_node_image`）**：回傳明確 `SceneImageUnavailable`（「NSFW 模式已停用產圖」），在計費前拒絕。
     - 若有設定 `image_profile_id`：嚴格走該 profile（未註冊即拒絕，絕不 fallback），並維持每層依序 1 張接 1 張生成。

### 3.4 三份外置成人向創作範本（`PF-19` 安全，零影響 `normal`）

新增 3 份外置範本（`important=True`, `player_editable=False`），註冊至 `infrastructure/prompts/registry.py`：

- `src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`
- `src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`
- `src/kokoro_link/data/prompts/branching/nsfw_interact_addon.txt`（補齊場景內即時互動 `respond_in_scene`）

內容延續 `I-47` 女性向核心（角色依性格主動推進、主動前戲與身體官能刺激、不 OOC、直白感官詞、明確拒絕即停），與 `I-46` 聲線指紋（`voice_summary()`）及去 AI 腔紀律（`FICTION_PROSE_LINES`）相容。

- 純本地／退回規劃時另附 2 行親密節奏指引（不更動既有 JSON schema）。
- **`normal` 作品完全不注入**，輸出與既有行為保持一致。

### 3.5 對接 `I-49` 單槽排程與自適應降速

- **統一單槽偵測**：
  ```python
  is_single_slot = (
      bool(getattr(prose_model, "is_single_slot", False))
      or (content_mode == "nsfw" and bool(nsfw_target and nsfw_target.local_friendly))
  )
  ```
  好處：**即使 `normal` 作品把模型切到設了 `max_concurrency=1` 的本地模型，也自動享有單槽串行保護**。
- **補齊 `P0` 優先權**：`BranchingDramaService.start_session` 補上 `with resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT):`（與 `interact_session` / `advance_session` 對齊）。
- **未填 `max_concurrency` 兜底**：若 `nsfw_target.local_friendly=True` 且管理者尚未在 provider 連線設定 `max_concurrency`，透過已收斂至 `ResourceSlotGate` 的 `NsfwLocalExecutionGate`（隱含 `max_concurrency=1`）兜底保護，避免舊設定失效。
- **短篇小說（Fusion Story）單槽／本地流程（`Q3`）**：
  - 自動建立走直出：**`1` 次 `plan` → `N` 次串行 `write_beat`（每幕寫完立即落 DB checkpoint）→ 直接完成（0 輪潤稿）**。
  - 若玩家事後手動點擊「潤飾」，單槽模式下強制上限 **`1` 輪**且僅走 **`polish_spots`**（停用 `polish_whole`）。
- **分歧劇場（Branching Drama）單槽／本地流程（`Q4` + `B`）**：
  - `_OUTLINE_CONCURRENCY` 動態降為 **`1`**（嚴格串行）。
  - `initial_outline_depth` 與 `outline_prefetch_depth` 降為 **`1`**（建樹只生 1 個 root 節點＋1 張開場圖；進入第 0 幕後背景 `P3` 預抓第 1 層 3 分支與逐張配圖），同步調整 `initial_node_target` 與前端進度條。
  - `start_session` / `advance_session` 跳過同步 `_review_and_polish`（單次 `narrate` 直出）。
  - 自動預生圖維持每層依序 1 張接 1 張；`image_profile_id is None` 時完全跳過不出圖。

---

## 4. 明確非目標（Non-Goals）

- 不改動 `BranchingDrama` 既有的 `build_persona_only` 記憶隔離不變式。
- 不對既有已建立作品做文字內容掃描或回填 `content_mode`。
- 不修改 `normal` 作品在雲端模型上的預設潤稿輪數（`_MAX_POLISH_ROUNDS = 3`）或並發參數（`_OUTLINE_CONCURRENCY = 5`）。
- 不新增任何資料庫 schema migration。
- 不重造 `ResourceSlotGate` 或重複修改 `I-49` 的 `worker`/`connector`/`coordinator` 排程層。

---

## 5. 相容性與風險控制

1. **零 DB migration**：舊作品無 `studio_nsfw:*` 紀錄時一律視為 `normal`；`StudioLeaseSession` 已有 `ttl / 3` 心跳續期，長幕生成安全。
2. **中斷續寫與跨進程保護**：短篇保留每幕 checkpoint、分歧劇場保留已持久化節點，並受 `I-49` `ResourceSlotGate` 跨進程優先級保護（前台聊天 `P0` 永遠可插隊於創作批次 `P3` 之前）。
3. **VRAM 安全**：若未來同時啟用本地 Strata 與本地 ComfyUI 共享同一張 RTX 4080 16GB，透過 `I-49` 的同名 `resource_pool` 即可跨 LLM＋Image 互斥；若 ComfyUI 在 Colab 或走雲端生圖則各自獨立不阻塞。
4. **防內容外洩與誤退化**：`hybrid` 雲端 `planner` 過濾 `content_mode:nsfw` 記憶；雲端拒絕時自動改走本地重規劃；`max_tokens` 套用 `>= 2048` 地板避免截斷。
5. **`PF-19` 安全**：3 份新增範本皆為全新邏輯名稱，不更動既有 `fusion/writer.txt`、`branching/planner_*.txt` 等範本佔位符。

---

## 6. 預計受影響檔案

| 層 | 檔案 |
|---|---|
| application（新） | `src/kokoro_link/application/services/studio_nsfw_store.py` |
| application | `fusion_story_service.py`、`fusion_story_planner.py`、`fusion_story_writer.py`、`fusion_story_critic.py`、`fusion_story_polisher.py`、`fusion_character_brief.py`、`branching_drama_service.py`、`branching_drama_planner.py`、`branching_drama_director.py`、`branching_drama_critic.py`、`branching_drama_polisher.py`、`active_image_provider.py`、`nsfw_mode.py`（視需要補 helper） |
| contracts | `src/kokoro_link/contracts/active_image.py`、`src/kokoro_link/contracts/scene_image.py`（選填 `content_mode`） |
| infrastructure | `src/kokoro_link/infrastructure/prompt/studio_sampling.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/infrastructure/image/active_provider_scene_image.py` |
| data（新範本） | `src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_interact_addon.txt` |
| bootstrap / api / dto | `src/kokoro_link/bootstrap/container.py`（`_build_scene_image_port` 升級）、`src/kokoro_link/api/routes/fusion_story.py`、`src/kokoro_link/api/routes/branching_drama.py`、`src/kokoro_link/application/dto/fusion_story.py`、`src/kokoro_link/application/dto/branching_drama.py`、`src/kokoro_link/domain/entities/branching_drama.py`（`initial_node_target` 支援 depth 參數） |
| frontend / i18n | `frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、對應 types/api 與三語 locales（`zh-TW.ts`、`en-US.ts`、`ja-JP.ts`） |
| tests | `tests/unit/`：創作專區 NSFW 路由／TTL 隔離／自架生圖接通／停圖絕不 fallback／混合退回／單槽串行／`start_session` `P0` scope／`normal` 回歸測試 |

---

## 7. 測試案例計畫

- [x] **路由與 TTL 隔離**：8 個創作執行器在 `nsfw` 作品上依模式正確路由至 `configured_nsfw_target`（不再因 `character=None` 退回正常路由），且全域聊天 30m TTL 過期後仍維持 NSFW 路由。
- [x] **建立前檢核**：雲端鎖定模式建 `nsfw` 作品回 403；未配置目標回 400（且無扣款／無殘留作品列）。
- [x] **混合模式防外洩與自動退回**：`hybrid` 下 `planner`/`classify_tone` 走雲端且過濾 `content_mode:nsfw` 記憶；模擬雲端拒絕或壞 JSON 時自動改打一次本地 NSFW 重規劃。
- [x] **`max_tokens` 地板與採樣覆寫**：正文優先套用 `nsfw_target.sampling`；`nsfw_target.max_tokens` 小於 `2048` 時自動抬升至 `2048` 且克隆保留 `GatedChatModel`。
- [x] **自架生圖接通與停圖絕不 fallback（`Q4`）**：`_build_scene_image_port` 在自架有註冊 profile 時走 `ActiveProviderSceneImageAdapter`；`image_profile_id=None` 時預生圖 0 呼叫且靜默跳過、手動重繪回 `SceneImageUnavailable`、絕不 fallback 正常 profile；有設定 profile 時依序 1 張接 1 張生成。
- [x] **短篇直出（`Q3`）**：單槽模式自動建立為 `1` 次規劃 + `N` 次撰寫、`0` 輪潤稿；手動潤飾強制上限 `1` 輪且僅走 `polish_spots`（不進 `polish_whole`）。
- [x] **分歧劇場單槽與開局（`Q4` + `B`）**：單槽模式 `_OUTLINE_CONCURRENCY=1`、`initial_outline_depth=1`、`outline_prefetch_depth=1`、`initial_node_target` 分母正確、`start_session` 進入 `P0_INTERACTIVE_CHAT` 且跳過同步 `_review_and_polish`。
- [x] **單槽對 `normal` 作品也生效**：`normal` 作品若解析到 `is_single_slot=True` 的模型，仍啟用串行降速保護但不注入 NSFW addon。
- [x] **既有回歸**：`normal` 作品在雲端模型行為零變更、`BranchingDrama` `build_persona_only` 隔離零回歸、`prompt_golden/` 26/26 全過。

---

## 8. 實作順序清單

1. [x] Owner 確認 **`A`**（預設 `auto`：混合優先／可切強制純本地單槽）、**`B`**（本地分歧劇場開局只建 1 root + 1 圖），並批准開始實作
2. [x] 新增 `studio_nsfw_store.py` 與建立前檢核／API／DTO 欄位（零 migration）
3. [x] 新增 3 份外置成人向創作範本（含 `nsfw_interact_addon.txt`）並註冊至 `registry.py`
4. [x] 升級 `container.py::_build_scene_image_port` 接通自架 `ActiveProviderSceneImageAdapter`，並補齊作品級 `content_mode="nsfw"` 圖片路由（讀 `configured_target`，`None` 靜默跳過／手動拒絕，絕不 fallback）
5. [x] 接通 8 個創作執行器之 `character`、`content_tolerance`、`hybrid`（含過濾 `content_mode:nsfw` 記憶與拒絕退回本地重規劃）／`local_serial` 雙模式、`nsfw_target.sampling` 與 `max_tokens >= 2048` runtime overrides
6. [x] 接通單槽自適應偵測（`is_single_slot or local_friendly`）、`BranchingDramaService.start_session` `P0` scope、短篇直出（手動潤飾限 1 輪 `polish_spots`）與分歧劇場單槽重排程（`concurrency=1`、`initial_outline_depth=1`、`prefetch=1`、單次 `narrate`、進度條分母）
7. [x] 更新前端 `FusionStoryPage.vue` / `BranchingDramaPage.vue` 建立表單（NSFW 開關與執行模式選項）與三語 i18n
8. [x] 補齊單元測試、更新 Atlas / `FORK_DELTA.md` / `FEATURE_MANUAL.md` / `IDEAS_BACKLOG.md`
9. [x] 執行測試、`frontend npm run build`、`atlas_check.py`、`fork_delta_check.py`，commit/push、Coolify 部署與驗證（`5a40df2`）

---

## 9. v2.1 線上實測修正（2026-12-26，Owner 已拍板）

於 `5a40df2` 線上實測短篇小說（`6e711bc9…`）後查獲 3 個程式／Prompt 缺陷與 1 個代理逾時限制，Owner 拍板以下 4 項修正（**零 DB migration；Admin `structural_features` 含 `memory_consolidate` 維持原樣不變**）：

1. **修復 LLM 包裝層透傳（同步修好 `I-48` 與 `I-49`）**：
   - `MeteredChatModel` 原本未透傳 `is_single_slot`、`resource_slot_policy`、`resource_pool_key`、`with_sampling_overrides`、`with_runtime_overrides`、`with_reasoning_overrides`、`with_supports_vision` 與 `__getattr__`，導致線上 `max_concurrency=1` 時 `getattr(model, "is_single_slot", False)` 永遠回 `False`（誤進 3 輪 `polish_whole` 連吃 3 次 `HTTP 524`），且 NSFW 採樣／逾時覆寫被靜默吞掉。
   - `ScriptNormalizingChatModel` 同步補齊 `with_runtime_overrides`、`with_reasoning_overrides`、`with_supports_vision`，克隆後保留繁體轉換包裝。
2. **創作專區 NSFW 全面改走純本地目標模型，移除玩家端執行模式切換**：
   - `hybrid` 將大綱交給雲端安全模型時，雲端不會報錯拒寫而是把整套 8 幕大綱默默洗白成清水劇本；`classify_tone` 也會將成人場景對話外送。
   - `resolve_studio_execution_plan` 在 `content_mode == "nsfw"` 時一律固定 `planner_mode = "local"`（`use_hybrid_planner = False`，相容既有 DB 快照中的 `"hybrid"`／`"auto"`）；強化 `fusion_story_planner` 與 `branching_drama_planner` 的成人向大綱指引（要求升溫、主動前戲與親密高潮，不得洗白）。
   - 前端 `StudioNsfwOptions.vue` 與 `FusionStoryPage.vue`／`BranchingDramaPage.vue` 移除玩家端「自動（混合優先）／強制純本地單槽」按鈕，僅保留乾淨的「成人向（NSFW 模式）」勾選；單槽減載一律由系統自動偵測。
3. **拆分 NSFW 專用小說去 AI 腔規則並雙重錨定成人向寫作**：
   - 既有 `FICTION_PROSE_LINES` 明寫「旁白克制」「兩段克制」並禁止於親密描寫聚焦「指尖／掌心／指腹／鎖骨／耳尖」，與 `nsfw_writer_addon.txt` 正面衝突。
   - `render_fiction_prose_block(*, compact=False, nsfw=False)` 新增 NSFW 變體（`normal` 逐字不變）：保留自然中文、禁官僚詞／對偶公式／偽哲理收尾等去 AI 腔核心，移除「克制」與親密身體部位禁令。
   - 在 `FusionStoryWriter`、`BranchingDramaDirector.narrate`／`respond_in_scene` 與兩邊 `Polisher` 的 NSFW prompt 開頭與結尾雙重錨定成人向定位。
4. **單槽本地模型非串流 `generate()` 內部改走 SSE 串流收集（防 Cloudflare 100s `524`）**：
   - `OpenAICompatibleChatModel` 新增 `stream_collect_for_generate: bool = False`，`adapter_builders.build_chat_model` 僅在 `max_concurrency == 1` 且 `disable_streaming == False` 時啟用。
   - `generate()` 改為消費 `_raw_generate_stream()` 收齊全文（維持 `<think>` 過濾與雲端零變更），以 SSE 首字回應徹底繞開 Cloudflare 100 秒無首字 `524` 斷線。

### v2.1 驗證清單

- [x] 包裝鏈透傳測試：`MeteredChatModel(ScriptNormalizingChatModel(GatedChatModel(OpenAICompatibleChatModel)))`
- [x] Studio NSFW 全階段固定走本地 NSFW 目標（含 `auto` / `hybrid` 舊快照）與強化大綱指引測試
- [x] `render_fiction_prose_block(nsfw=False/True)` 與 Writer / Narrator / Interact / Polisher 雙錨定測試
- [x] `stream_collect_for_generate=True` SSE 收集與 `build_chat_model` 啟用條件測試
- [x] `prompt_golden/` 26/26 全過、`frontend npm run build`、`atlas_check.py`、`fork_delta_check.py`、Coolify 部署與線上驗證（`eec14ae`，GHCR run `51900976271`，digest `sha256:c6f4625bc214f624c2c7df16f90d40ea214f64fee49385601e5b3b2e796bf3d2`）

---

## 10. v3 PO18 女性向五幕肉文專屬重構（2026-12-26，Owner 已拍板）

於 `eec14ae` 實測《熱水裡的掌心》（`7830cdb8…`）確認排程與防斷線完全生效（9/9 成功、0 輪潤稿、0 次 `524`、9.5 分鐘），但共用一般文學 `8` 幕範本導致前 5 幕水日常跳地點、報時開場、隔著衣服搓背推拿無實質交合高潮；另確認 `hy4-flash-sq-64` 內建審查，Owner 已切換為 `qwen-custom-sc117-abliterated-iq3-xxs` 並開啟 `local_friendly: true`。Owner 拍板 **5 幕 PO18 女性向肉文專屬重構**（零 DB migration；`normal` 作品與 `prompt_golden/` 26/26 逐字不變）：

1. **獨立 `src/kokoro_link/data/prompts/fusion/nsfw_planner.txt`（五幕 PO18 肉文結構）**：
   - 預設 **5 幕**（允許 `4–6` 幕，總字數 `3,800–5,800` 字，預設 `4,800` 字，每幕至少 `500` 字），`normal` 維持 `6–10` 幕。
   - 固定五幕遞進：`opening`（快速入戲貼近）→ `rising`（褪衣與上身敏感帶前戲）→ `rising`（下身私處愛撫與失守）→ `turn`（實質交合與濃烈肉慾高潮）→ `resolution`（高潮餘韻與親密溫存）。
   - 允許五幕全程在同一私密空間連貫推進，嚴禁無關水日常換場；`entry_state`／`exit_state` 只寫姿勢與場景狀態，禁止精確時間戳；禁止偽文青怪異標題與鉤子。
2. **獨立 `src/kokoro_link/data/prompts/fusion/nsfw_writer.txt`（PO18 R18 直白肉文筆法）**：
   - 直白露骨不閃躲、該脫衣就脫衣、該進入抽插高潮就寫透，禁止隔衣敷衍或「推到最深處就結束」。
   - 禁止段首報時（如「九點二十二分，浴室蓮蓬下…」）、禁止推拿說明書式報備、禁止 AI 毒瘤句（`停了一下／慢半拍／喉結動了一下／指節彎了彎／沒急著／沒退／沒躲／先是 A 接著 B 再是 C`）、禁止水對白與裝酷偽文青怪話、禁止夾雜英文單字。
3. **既有 NSFW addon、分歧劇場與去 AI 腔規則同步升級**：
   - 升級 `fusion/nsfw_writer_addon.txt`、`branching/nsfw_narrate_addon.txt`、`branching/nsfw_interact_addon.txt`、`branching_drama_planner.py::_NSFW_BRANCHING_PACING_NOTE` 與 `prose_naturalness.py::FICTION_PROSE_NSFW_*` 對齊 PO18 標準。
4. **創作專區 NSFW 正文預設防重複採樣參數**：
   - `studio_sampling.py::STUDIO_NSFW_DEFAULT_SAMPLING = SamplingOverrides(temperature=0.90, top_p=0.92, presence_penalty=0.35, frequency_penalty=0.25)`；僅在 `nsfw_target` 存在且未手動填寫 `nsfw_target.sampling` 時生效（後台手動設定永遠優先；`normal` 作品零影響）。

### v3 驗證清單

- [ ] `fusion/nsfw_planner` 與 `fusion/nsfw_writer` 已註冊於 `registry.py`，變數契約通過驗證
- [ ] 5 幕 NSFW 大綱正確解析（`len(beats) == 5` 不退回 8 幕模板）；`normal` 仍維持 `6–10` 幕與既有範本
- [ ] `STUDIO_NSFW_DEFAULT_SAMPLING` 預設生效、後台手動設定優先、`normal` 零影響
- [ ] `prompt_golden/` 26/26 全過、`atlas_check.py`、`fork_delta_check.py`、Coolify 部署與線上驗證
