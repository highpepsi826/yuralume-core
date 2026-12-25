# 統一供應商資源槽排程器與跨進程排程整理設計參考（I-49）

**Status:** Deployed & Verified (2026-12-25, `bf87f7a`, by Antigravity)  
**Date:** 2026-12-25 (by Antigravity)  
**Backlog ID:** `I-49`  
**Atlas:** [docs/atlas/invariants.md](docs/atlas/invariants.md) §D、[docs/atlas/change-map.md](docs/atlas/change-map.md) §1 / §4 / §13、[docs/atlas/domains/nsfw.md](docs/atlas/domains/nsfw.md)  
**Unlocks / Precedes:** [STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md)（`I-48`，待 `I-49` 落地後依實況調整接上）  
**Supersedes:** `src/kokoro_link/infrastructure/llm/priority_gate.py`（`LLMSerialisationGate`）、`src/kokoro_link/application/services/nsfw_local_gate.py`（排隊層收斂至統一閘門；`I-47` 精簡上下文與呼叫瘦身維持不變）

---

## 1. 問題背景與查證基線（`1d1027b`）

目前正式機（Coolify `lg4wotyohbnhgs5y2mlhwb5z`）透過 `process_roles.py::matrix_for_role` 啟動 4 個獨立容器，且 **4 個容器皆會直接發出 LLM／媒體呼叫**：

| 容器角色 | 執行中呼叫來源 | 現況問題 |
|---|---|---|
| `app` (`api`) | WebUI 聊天、fire-and-forget 輔助、創作專區 `asyncio.create_task` | 只有 NSFW＋`local_friendly=True` 經過 `NsfwLocalExecutionGate` |
| `coordinator` | `WorldEventScheduler`（每 30m RSS embedding、每 60m `EventCuratorService` LLM） | **繞過 `worker` 佇列**直接呼叫 embedder／LLM |
| `worker` | `ShadowDryRunWorker`（預設 `YURALUME_BG_EXEC_CONCURRENCY=2`）＋`DurableChatWorker` | 兩套獨立迴圈互不協調；能力上限管不到 `post_turn` 與 `pending_follow_up` |
| `connector` | `TelegramPollingService`（`max_concurrency=4`） | Coolify compose 中 **`YURALUME_BACKGROUND_BACKEND=embedded`**，Telegram `post_turn` 未進 `worker` 而是留在 connector 本機執行 |

同時存在 **6 套互不相通的並發／排隊機制**（完整盤點見 [docs/atlas/invariants.md](docs/atlas/invariants.md) §D）：

1. `LLMSerialisationGate`（`priority_gate.py`）：僅程序內有效，且 `container.py` **只接給 `persona_dream_service`**。
2. `NsfwLocalExecutionGate`（`nsfw_local_gate.py`）：跨進程短交易 CAS lease，但**只保護 `ChatService` 的 NSFW `local_friendly=True`**。
3. `DEFAULT_CAPABILITY_CAPS`（`llm=3`、`image=1`、`video_poll=8`）：僅作用於 `worker` 佇列；`post_turn`／`pending_follow_up_*` 豁免、`feed_compose` 雖先呼叫 LLM 卻只歸類 `image`。
4. `ShadowDryRunWorker._execution_concurrency=2`。
5. `StudioExecutionLease`：只防同一部作品重複跑（TTL 120s），無跨作品上限也不讓路給聊天。
6. 各服務自帶 `asyncio.gather`／`Semaphore`（Telegram `max_concurrency=4`、分歧劇場 `_OUTLINE_CONCURRENCY=5`、`chat_turn_aux` Wave 1/2）。

**結論**：過去把排隊綁在「特定功能」而非「目標供應商連線」，一旦未來想把一般聊天、主動訊息、記憶、動態貼文、ComfyUI、Embedder 或創作專區任意搬到本地模型測試，就會立即互搶槽位、逾時或卡死前台聊天。

---

## 2. 已確認目標與 Owner 決策（2026-12-25）

1. **施作順序**：先設計並實作 **`I-49`（統一 Provider 出口排程器＋清理 `connector`／`coordinator`／`worker` 旁路）**，完成後再檢視實況調整並接上 **`I-48`（創作專區 NSFW）**。
2. **全功能可試驗本地化**：任何部件未來都可能指到本地模型測試；雲端連線（未設並發上限）**必須維持零延遲、零排隊開銷直通**。
3. **獨立連線預設＋選填共用池**：本地 LLM（例如 Strata）與生圖（例如 Colab ComfyUI）不一定共用同一張卡，因此 `max_concurrency` 預設**依每條連線獨立計算**；`resource_pool` 為純選填進階欄，只有兩條連線真的擠在同一張 GPU 時才填同名池子綁一起互斥。
4. **收斂範圍**：一次涵蓋 LLM ＋ Image（＋ Embedder）連線設定、收斂 `NsfwLocalExecutionGate` 與孤兒 `LLMSerialisationGate`、對齊 `connector` `YURALUME_BACKGROUND_BACKEND=postgres`、並將 `coordinator` 的 `WorldEventScheduler` 納入 `P4` 資源槽。

---

## 3. 明確非目標與不變式

- **零 DB migration**（`alembic_version` 維持 `r3l4ev0l10066`）：
  - 槽位租約直接重用既有 `background_runtime_leases` 表（`SABackgroundCoordinatorLease`，PostgreSQL 原子 `SELECT ... FOR UPDATE`，`name` 上限 `String(64)`）。
  - 跨進程優先級等待提示重用既有 `app_runtime_settings` KV。
  - 連線層資源欄位直接存入既有 `provider_connections.config_json`（缺鍵＝`None`，100% 向後相容）。
- **不引入 Redis 或外部 Queue Broker**。
- **不改動任何 NORMAL／雲端 prompt 文字**：23 個 NORMAL `prompt_golden/` 快照必須維持零 diff。
- **不削弱既有安全與內容流不變式**：`content_mode`、`content_tolerance` 與 `image_profile_id=None` 絕不 fallback 規則全部維持不變。
- **完全相容 `I-47`**：保留 `NsfwModeTarget.local_friendly` 的上下文瘦身、呼叫精簡與採樣／上限覆寫；若某 NSFW 目標開了 `local_friendly=True` 但管理者還沒在 provider 連線填 `max_concurrency`，排程器會**自動隱含 `max_concurrency=1`**（避免舊設定失效）。

---

## 4. 三層架構設計

```mermaid
flowchart LR
    P0["P0 即時聊天<br/>(WebUI / Telegram / DurableChat)"] --> GATE
    P1["P1 即時媒體<br/>(手動生圖 / 互動 TTS)"] --> GATE
    P2["P2 回合收尾<br/>(post_turn / safe_summary / follow_up)"] --> GATE
    P3["P3 創作批次<br/>(Fusion / Branching 預抓)"] --> GATE
    P4["P4 背景維護<br/>(schedule / proactive / feed / dream / memory / world_events)"] --> GATE

    GATE{"ResourceSlotGate<br/>(Adapter 出口統一排程)"}
    GATE -->|"雲端連線<br/>(max_concurrency=None)"| CLOUD["直接放行，零延遲"]
    GATE -->|"本地連線<br/>(max_concurrency=1..N)"| LOCAL["PG 原子租約 + 心跳續期<br/>高優先級插隊 → Provider"]
```

### 第 1 層｜供應商連線宣告資源屬性

在 `provider_settings/catalog.py`、`adapter_builders.py`、`api/routes/admin_providers.py` 與 `ProviderSettingsAdminPage.vue`（含三語 i18n）為 **LLM**（`custom_openai_compatible`、`local_openai_compatible`）、**Image**（`comfyui_workflow`、`external_api` 等）與 **Embedding**（`custom_openai_compatible`、`local_openai_compatible`）連線新增 3 個選填欄位（皆可留空）：

| 欄位 | 型別／範圍 | 預設 | 說明 |
|---|---|---|---|
| `max_concurrency` | `int \| None`（`1..32`） | `None`（無上限） | 本地單槽模型填 `1`；雲端留空即不包裹閘門、零額外開銷 |
| `resource_pool` | `str \| None`（slug `a-z0-9-_`，≤32 字） | `None` | 留空時池鍵為 `provider:{runtime_id}`（各連線獨立）；填同名池（如 `local-4080`）則共用同組 `max_concurrency` 槽位互斥 |
| `timeout_seconds`（原稿稱 `request_timeout_seconds`） | `int \| None`（`10..1800`） | `None`（沿用 adapter 預設 `300s`） | 沿用既有 `timeout_seconds` 規範鍵（已接線於 image／embedding／video／tts／search／cloud 與 `frontend/src/utils/providerFields.ts`），新開放於 `custom_openai_compatible` 與 `local_openai_compatible` 並接入 `OpenAICompatibleChatModel` |

> 若 `resource_pool` 非空，該池鍵為 `pool:{slug}`，並經 SHA-256 截短確保租約名稱恆 ≤ `String(64)`（`rslot:{h16}:{slot_idx}`）。

### 第 2 層｜跨進程 `ResourceSlotGate` 與 `contextvars` 優先級

1. **優先級定義（`src/kokoro_link/contracts/resource_gate.py`）**：
   - `ResourcePriority`（數值越小優先度越高）：
     - `P0_INTERACTIVE_CHAT = 0`（WebUI／Telegram／Discord／WhatsApp 即時回覆、`DurableChatWorker`、分歧劇場玩家當輪互動）
     - `P1_INTERACTIVE_MEDIA = 1`（玩家 `/pic`、手動重繪、互動 TTS）
     - `P2_TURN_FOLLOWUP = 2`（`post_turn`、`nsfw_safe_summary`、`pending_follow_up_release`、背景重複檢查；剛跑完 `P0` 時預設短暫讓路 `3s`）
     - `P3_STUDIO_BATCH = 3`（短篇撰寫、分歧劇場大綱／預生圖——供後續 `I-48` 直接掛接）
     - `P4_BACKGROUND_MAINTENANCE = 4`（排程、主動訊息、動態貼文、記憶整併、夢境、encounter、memorialize、目標審核、`WorldEventScheduler` RSS embedding／策展；**未設 scope 時的預設值**）
   - 提供 `resource_priority_scope(priority)`（`contextvars` async/sync context manager），呼叫端不必逐層改函式簽章即可傳遞優先級。

2. **原子多槽租約 ＋ 心跳續期（`src/kokoro_link/application/services/resource_slot_gate.py`）**：
   - 重用 `BackgroundCoordinatorLeasePort`（PG 實作為 `SABackgroundCoordinatorLease`，`SELECT ... FOR UPDATE` 原子取得；無 DB 時退回程序內 `asyncio.Semaphore`＋heap）。
   - 依序嘗試 `rslot:{h16}:{0..max_concurrency-1}`，預設 `ttl_seconds = 90`；**持有期間每 `30s`（`ttl / 3`）背景心跳續期**。好處：
     - 即使單次生成跑 6 分鐘也不會失去租約；
     - 即使容器 OOM／重啟崩潰，≤ 90 秒內自動釋放不死鎖。
   - **跨進程高優先級插隊信號**：`app_runtime_settings` 寫入 `rwait:{h16}`（`{min_priority, until}`，同時搭配程序內 waiter 計數）；低優先級等待者輪詢時，只要偵測到有更高優先級在等就持續禮讓。
   - 釋放一律在 `finally:` 內透過 `asyncio.shield` 執行（正常完成、例外、取消都必放槽）。

3. **Adapter 出口包裹（雲端零開銷）**：
   - `GatedChatModel`：包住 `generate`、`generate_with_metadata`、`generate_stream`、`generate_with_tools`，並在 `with_sampling_overrides`／`with_reasoning_overrides`／`with_runtime_overrides` 克隆後**保留閘門**，對外暴露 `is_single_slot: bool` 與 `resource_pool_key: str | None`。
     - **串流關鍵不變式（沿用 `I-47` 修正經驗）**：`generate_stream` 必須在**開啟上游 HTTP 連線／prefill 之前**取得槽位，直到串流讀完、拋錯或 `aclose()` 才釋放。
   - `GatedImageProvider`：包住 `ImageProfile`／`ComfyUIWorkflowImageProvider` 的 `generate_image`。
   - `GatedEmbedder`：包住本地 embedding adapter 的 `embed`／`embed_many`。
   - **零開銷條件**：當 `max_concurrency is None` 且 `resource_pool is None` 時，`adapter_builders.py` 直接回傳原始未包裹的 adapter。

4. **既有閘門收斂**：
   - `NsfwLocalExecutionGate` 轉接／委派至 `ResourceSlotGate`（若 `nsfw_target.local_friendly=True` 且目標 provider 未顯式設定 `max_concurrency`，隱含 `max_concurrency=1` 保護不退化）。
   - 移除 `container.py` 中僅接給 `persona_dream_service` 的孤兒 `LLMSerialisationGate` 接線，將 `infrastructure/llm/priority_gate.py` 標註 superseded。

5. **可觀測性（不含 prompt 或訊息本文）**：
   - 記錄結構化事件：`resource_gate.acquired`、`resource_gate.released`、`resource_gate.deferred`（欄位：`pool_key`、`priority`、`wait_ms`、`hold_ms`、`outcome`）。

### 第 3 層｜上游排程整理與單槽自適應

1. **`worker` 遇本地忙線智能退讓（不死佔槽、不扣重試次數）**：
   - 新增/擴充 `ShadowDryRunWorker` 執行前檢查：對 `P4` 背景鏈任務（`kind_spec.priority >= 3` 且非 `post_turn`／`pending_follow_up`），若其目標連線屬受限池且當下已有 `P0`／`P1` 持有或等待，透過 `BackgroundJobQueuePort` **延後 `+30s` 放回佇列且不增加 `attempt_count`**，避免卡死 `YURALUME_BG_EXEC_CONCURRENCY` 槽位。
2. **`coordinator` 的 `WorldEventScheduler` 納入 `P4`**：
   - 在 RSS embedding 與 `EventCuratorService` 呼叫外包上 `resource_priority_scope(ResourcePriority.P4_BACKGROUND_MAINTENANCE)`；若未來接了本地 embedder／LLM，自動排在聊天與互動媒體之後。
3. **`connector` 環境對齊（部署配置變更，上線前確認）**：
   - 經查證 `process_roles.py` 與 `container.py:2669,6032`，`connector` 角色即使設為 `YURALUME_BACKGROUND_BACKEND=postgres` 也**不會**啟動任何 coordinator 或 worker 迴圈；唯一變化是啟用 `PostTurnEnqueuer`，讓 Telegram 入站回合的 `post_turn` 統一派送進 `background_jobs` → `worker` 執行，不再留在 `connector` 本機與 polling 並行。
4. **單槽自適應降速（`is_single_slot`）**：
   - `chat_turn_aux.py` 的 Wave 2（`persona_curiosity`＋`register_profile`）在解析出的目標模型 `is_single_slot=True` 時改為**串行**而非 `asyncio.gather`（即使在 NORMAL 模式下把一般聊天指到本地模型也自動生效）。
   - 暴露統一屬性給後續 `I-48` 創作專區直接讀取（不需各服務重複猜測 provider 是不是本地單槽）。

---

## 5. 預計受影響檔案

| 層 | 檔案 |
|---|---|
| contracts | `src/kokoro_link/contracts/resource_gate.py`（新）、`src/kokoro_link/contracts/background_jobs.py`（選填 `defer` 介面，或重用 `release_claim`＋`due_at`） |
| application | `src/kokoro_link/application/services/resource_slot_gate.py`（新）、`nsfw_local_gate.py`（收斂委派）、`chat_service.py`、`chat_turn_aux.py`、`messaging_dispatcher.py`、`durable_chat_executor.py`、`background_shadow_worker.py`、`world_event_scheduler.py`、`post_turn_runner.py`、`persona_dream_service.py`（移除舊 gate） |
| infrastructure | `src/kokoro_link/infrastructure/provider_settings/catalog.py`、`adapter_builders.py`、`runtime_sync.py`；`src/kokoro_link/infrastructure/llm/gated_model.py`（新）、`openai_compatible.py`、`priority_gate.py`（標註 superseded）；`src/kokoro_link/infrastructure/image/`（`GatedImageProvider` wrapper）；`src/kokoro_link/infrastructure/embedder/`（`GatedEmbedder` wrapper）；`src/kokoro_link/infrastructure/persistence/sa_background_jobs.py` |
| api / bootstrap | `src/kokoro_link/api/routes/admin_providers.py`、`src/kokoro_link/bootstrap/container.py` |
| frontend / i18n | `frontend/src/pages/admin/ProviderSettingsAdminPage.vue`、對應 API 型別與三語系 locales（`zh-TW.ts`、`en-US.ts`、`ja-JP.ts`） |
| deployment | Coolify `connector` 服務 `YURALUME_BACKGROUND_BACKEND: embedded → postgres`（與本 release 同步套用，1 行可回滾） |
| tests / docs | `tests/unit/test_resource_slot_gate.py`（新）、`tests/unit/test_provider_resource_overrides.py`（新）、相關回歸測試；`docs/atlas/invariants.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md` |

---

## 6. 遷移、相容性與回滾計畫

1. **零 DB migration**：全部重用既有表結構與 JSON 鍵，舊連線缺鍵一律視為無上限直通。
2. **雲端零影響**：只要連線未填 `max_concurrency`／`resource_pool`，不包 wrapper、不查 PG 租約、不寫診斷等待事件。
3. **回滾簡單**：
   - App 映像可退回上一組 immutable GHCR digest（`1d1027b`）；
   - `connector` 環境變數退回 `embedded` 只需改回 1 行並重啟；
   - 連線新欄位可直接清空恢復直通。

---

## 7. 驗證與測試計畫

- [ ] **多槽與單槽互斥（PG / In-Memory）**：`max_concurrency=1` 最多 1 持有者；`max_concurrency=2` 允許 2 持有者並阻擋第 3 個；同 `resource_pool` 跨 LLM＋Image 連線共用槽位互斥；未設 `resource_pool` 的兩條獨立連線互不阻塞。
- [ ] **優先級搶佔**：`P0` 在 `P2`/`P3`/`P4` 等待中插隊先取得槽位；無 `contextvars` scope 時預設 `P4`。
- [ ] **心跳續期與崩潰復原**：模擬長耗時生成超過 TTL，心跳續期維持租約不丟失；模擬過期死鎖（未續期）後新請求自動接管。
- [ ] **串流閘門時序**：`GatedChatModel.generate_stream` 在上游開啟連線／prefill **前**即持有槽位；正常讀完、開啟報錯、中途報錯與取消皆釋放槽位。
- [ ] **雲端零開銷**：未設 `max_concurrency`／`resource_pool` 時回傳原始未包裹 adapter。
- [ ] **`worker` 智能退讓**：`P4` 任務偵測到目標池忙於 `P0`/`P1` 時延後 `+30s` 且不增加 `attempt_count`。
- [ ] **單槽自適應**：`chat_turn_aux` Wave 2 在 `is_single_slot=True` 時串行執行（含 NORMAL 模式）。
- [ ] **`I-47` 向後相容**：NSFW `local_friendly=True` 且 provider 未填 `max_concurrency` 時仍隱含單槽保護。
- [ ] **回歸**：`prompt_golden/` 26/26 全過（23 NORMAL 零 diff）、`frontend npm run build` exit 0、`atlas_check.py` 0 errors、`fork_delta_check.py` OK。
- [ ] **部署後線上驗證**：`connector` 切換為 `postgres` 後，確認 Telegram 回合的 `post_turn` 正確寫入 `background_jobs` 並由 `worker` 領取完成；6/6 容器 `(healthy)`、`alembic=r3l4ev0l10066`、單一 Telegram lock owner、四容器無 error/traceback。

---

## 8. 實作前確認事項與順序清單

### 待 owner 拍板（確認後立即動工）
1. **設計確認**：是否核准依本文件架構開始實作 `I-49`？
2. **`connector` 部署調整**：確認同意於 `I-49` 上線時同步將 Coolify `connector` 的 `YURALUME_BACKGROUND_BACKEND` 由 `embedded` 改為 `postgres`（讓 Telegram `post_turn` 統一進 `worker`，不啟動新迴圈）？
3. **`worker` 退讓參數**：`P4` 背景任務遇 `P0`/`P1` 佔用本地池時，預設延後 **`30 秒`**重排（不扣重試次數），是否 OK？

### 實作順序清單
1. [x] Owner 確認上述 3 點，更新本文件 `Status: Approved`
2. [x] 新增 `contracts/resource_gate.py` 與 `application/services/resource_slot_gate.py`（含心跳續期、優先級 waiter、PG/in-memory 雙後端）
3. [x] 新增 `GatedChatModel`、`GatedImageProvider`、`GatedEmbedder`（含串流開啟前持鎖與克隆保留 wrapper）
4. [x] 擴充 `provider_settings`（`catalog.py`、`adapter_builders.py`、`runtime_sync.py`、`provider_connection_service.py`）與 `frontend/src/i18n/locales/*.ts` 三語 UI（共用 `timeout_seconds` 規範鍵）
5. [x] 接線 `container.py`、各服務 `resource_priority_scope`（`chat`、`media`、`post_turn`、`pending_follow_up_release`、`world_event_scheduler`、`durable_chat_executor`、`worker`、`studio`）
6. [x] 收斂 `NsfwLocalExecutionGate`（保留 `local_friendly` 隱含單槽保護）並移除孤兒 `LLMSerialisationGate` 接線
7. [x] 實作 `ShadowDryRunWorker` `P4` 智能退讓（`+30s` 不扣 `attempt_count`）與 `chat_turn_aux` `is_single_slot` 串行自適應
8. [x] 補齊單元測試、更新 `docs/atlas/invariants.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md`
9. [x] 執行全部測試、`frontend npm run build`、`atlas_check.py`、`fork_delta_check.py`
10. [x] Commit／push `local/customizations` → GHCR → Coolify 部署（同步調整 `connector` env `YURALUME_BACKGROUND_BACKEND=postgres`）→ 完整正式機驗證
11. [ ] 回頭檢視並調整 [STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md)（`I-48`），接上 `I-49` 的統一資源閘門

---

## 9. Phase 2：Observability「排程與資源槽」監控分頁（2026-12-25，by Antigravity）

為讓管理者直接在 `/admin/observability` 檢視 `I-49` 排程器運作狀態、`background_jobs` 佇列與四容器心跳（零 DB migration）：

- **只讀彙整 API**：`GET /api/v1/admin/observability/scheduling-status`（router 級 `require_admin`、`Cache-Control: no-store`、經 `redact(...)`、不含 prompt／聊天內容），回傳：
  - `resource_pools`：從已啟用供應商連線（`extract_resource_slot_policy` 非空）與 `ResourceSlotGate.registered_policies()`／`known_pool_keys()` 彙整受限池，呼叫 `ResourceSlotGate.snapshot_pool()` 讀取各槽 `rslot:{h16}:{idx}` 租約與 `rwait:{h16}` 優先級壓力信號。
  - `recent_gate_events`：讀取近期 `resource_gate.acquired`／`resource_gate.released`／`resource_gate.deferred` 診斷事件（DB 不可用時退回程序內 ring buffer）。
  - `heartbeats`：讀取 `runtime_process_heartbeats`（標記 `fresh <= 120s`）。
- **重用既有佇列 API**：`GET /api/v1/admin/background-jobs/stats`、`GET /api/v1/admin/background-jobs/dead`、`POST /api/v1/admin/background-jobs/{job_id}/redrive`。
- **前端分頁**：新增 lazy-load `frontend/src/components/observability/SchedulingMonitorPanel.vue`，掛入 `ObservabilityPanel.vue` 的 `scheduling` 分頁（含選填 5 秒自動刷新開關、手動刷新、Dead-letter 重送確認與三語系 i18n）。
