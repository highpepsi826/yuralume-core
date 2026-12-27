# 主／副 API 輪換與首字逾時故障轉移設計參考（`I-07`）

- **Status:** Implemented & Verified（commit `51efc07`，`F-46`，§9 `Q1`–`Q4` 全採用 **A**；待正式部署驗證）
- **Author:** Antigravity（2026-12-27）
- **Backlog ID:** `I-07`（同步覆蓋 `I-10` 本地離線轉雲端與可選 `I-43` 生圖 5xx/504 備援協同）
- **DB Migration:** **零 DB migration**（重用既有 `app_runtime_settings` KV 表）
- **相關文件：** `docs/atlas/invariants.md` §A／§B／§D、`docs/atlas/change-map.md` #1／#8、`TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md`（`I-54`）

---

## §1 背景與問題（Problem Statement）

已查證的程式碼基線（2026-12-27）：

1. **無首字逾時上限（TTFT deadline）與長掛起風險**：
   - `src/kokoro_link/infrastructure/llm/openai_compatible.py:46` 與 `src/kokoro_link/infrastructure/llm/anthropic.py:51` 皆使用固定 `_REQUEST_TIMEOUT = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)`。
   - 中繼站一旦接受連線後遲遲不吐首字（或 DNS／TLS 半開掛起，如歷史 `hezubus.cc` 實測曾掛起 **762.8s**），系統會白等數分鐘直到失敗，沒有任何備援切換。
2. **已有 `I-54` 同供應商單次重試，但缺跨供應商輪換**：
   - `I-54` 已補齊 `OpenAICompatibleChatModel` 的首字前（`chars == 0`）SSE 過載單次重試與 `AnthropicChatModel` 單一採樣器退回，但當**整個供應商／中繼站故障、限流耗盡、或本地筆電離線（`I-10`）**時，沒有跨供應商的有序備援鏈（fallback chain）。
3. **生圖供應商零重試零備援（`I-43`）**：
   - `src/kokoro_link/infrastructure/image/openai_provider.py` 對非 200（含 Cloudflare `504`）與逾時直接拋出 `ImageGenerationError`／`ImageTimeoutError`，導致 LumeGram 貼文與聊天 `/pic` 遇到單次上游波動就掉成純文字。
4. **現有路由層已具集中注入點**：
   - `PreferenceBackedActiveLLMProvider.resolve()`（`src/kokoro_link/application/services/active_llm_provider.py:102`）統一負責所有功能與角色的 LLM 解析與包裝。
   - `PreferenceBackedActiveImageProvider.resolve()`（`src/kokoro_link/application/services/active_image_provider.py:66`）統一負責所有圖片路由解析。

---

## §2 目標範圍與明確非目標（Scope & Explicit Non-Goals）

### In Scope（Phase 1，零 DB migration）

1. **LLM 主／副供應商故障轉移鏈（`FailoverChatModel`）**：
   - 支援「全域預設鏈」＋「依 `feature_key`（或功能群組）覆寫鏈」，明確宣告有序候選清單：`[{provider_id, model_id, enabled}]`。
   - 嚴格保留 `I-54` 已上線的單次同供應商重試作為第一道緩衝；若仍失敗（HTTP `{429, 500, 502, 503, 504, 529}`、連線／首字逾時、或 `OpenAICompatibleStreamError(retryable=True)`），自動切換下一個候選。
2. **首字逾時護欄（`first_token_timeout_seconds`）**：
   - 在串流與 `generate()` 路徑上以明確的 TTFT 上限包住「建立請求 → 收到第一個非空文字 chunk」（預設可調，建議 `25s`；本地單槽 `is_single_slot=True` 預設放寬或獨立設定如 `90s`）。
3. **進程內短時熔斷冷卻（Circuit Breaker）**：
   - 連續失敗達門檻（`N = 2`）後，暫時跳過該 `(provider_id, model_id)` `60s`（避免後續每輪都白等 timeout），到期自動進入半開探測（half-open）。
4. **圖片供應商備援鏈（`FailoverImageProvider`，選配，見 `Q3`）**：
   - 支援 SFW 圖片 profile 遇暫時性 `5xx`/`504`/timeout 時切換下一個相容 profile，並可附帶同供應商最多 1 次退避重試（與 `I-43` 對接）。
5. **管理後台設定 API 與 UI**：
   - `GET/PUT /api/v1/system/failover-policy`（Admin 權限）。
   - 於管理後台 **LLM 路由／供應商設定** 新增「主／副備援輪換（Failover）」區塊與三語系 i18n，預設關閉（opt-in，零破壞現有行為）。

### Explicit Non-Goals

- **不**做跨請求的自動負載平衡／隨機分流（僅於故障／熔斷時切換）。
- **不**在已對呼叫端輸出任何首字（`yielded_chars > 0`）之後切換供應商，避免文字重複拼接或雙重計費。
- **不**做資料庫 migration 或持久化熔斷狀態表（熔斷狀態屬短時進程內快取，重啟歸零反而安全）。
- **不**在 NSFW 路徑自動 fallback 到任何 frontier／一般供應商。

---

## §3 不可違反的不變式（Hard Invariants）

1. **NSFW Fail-Closed（`docs/atlas/invariants.md` §A HARD）**：
   - 當 `content_tolerance == "community"`、`routing_source in {"nsfw_mode", "nsfw_content"}`、或 `content_mode == "nsfw"` 時，**嚴禁跨入任何非 NSFW／frontier 備援目標**。
   - 若啟用 NSFW 專屬備援鏈（見 `Q2`），只能包含操作者明確標記於 NSFW 鏈內的社區／無審查目標；未設定即維持「失敗就報錯，絕不 fallback」。
   - 圖片 `image_profile_id = None` 代表「運營者停圖」，任何情形皆不得觸發備援生圖。
2. **首字前切換唯一性（No Duplicate / Spliced Output）**：
   - `FailoverChatModel.generate_stream` 僅在 `yielded_chars == 0` 時允許切換至下一個候選；一旦送出第一個非空字元，任何後續中斷皆直接拋錯交給前端復原機制。
3. **包裝鏈與單槽資源槽透傳（`I-49` / `invariants.md` §D）**：
   - `FailoverChatModel` 置於 `ScriptNormalizingChatModel`／`MeteredChatModel` 內層，每個候選目標保留自己的 `GatedChatModel`、`model_id`、reasoning 與 vision 綁定。
   - 每次切換目標皆須釋放前一個候選的槽位再取得下一個候選的槽位（`try/finally` 保證絕不巢狀持鎖死鎖）。
   - 必須正確透傳 `is_single_slot`、`resource_slot_policy`、`with_sampling_overrides`、`with_runtime_overrides`、`with_supports_vision`、`generate_with_finish()`。
4. **能力相容檢查**：
   - 若本輪帶圖片（`image_urls` 非空），僅考慮 `supports_vision=True` 的備援候選；否則跳過並記診斷欄位 `skip_reason="no_vision"`。
   - 若主模型明確宣告 `supports_tool_calling=False` 或呼叫端指定特定 tool-use 參數，不得靜默切到明顯不相容的模型（依 `provider_probe` 宣告與既有欄位判斷，不猜模型名稱）。
5. **時間注入紀律**：
   - 熔斷冷卻計時統一使用 `time.monotonic()`（單調時鐘），絕不使用牆鐘判斷 TTL。
6. **零秘密外洩**：
   - 診斷事件 `routing.failover` 僅記錄 `feature_key`、`from_provider`、`from_model`、`to_provider`、`to_model`、`reason_code`、`elapsed_ms`、`attempt_index`，絕不帶 prompt、回應內容或 API Key。

---

## §4 架構設計

### 4.1 策略儲存（`FailoverPolicyStore`，零 migration）

- 儲存於 `app_runtime_settings`：
  - `failover_policy:llm`
  - `failover_policy:image`
- JSON 結構（LLM）：
  ```json
  {
    "enabled": false,
    "first_token_timeout_seconds": 25,
    "local_first_token_timeout_seconds": 90,
    "breaker_failure_threshold": 2,
    "breaker_cooldown_seconds": 60,
    "max_fallbacks": 2,
    "global_chain": [
      {"provider_id": "openrouter", "model_id": "anthropic/claude-sonnet-4.5"}
    ],
    "feature_chains": {
      "chat": [],
      "post_turn": []
    },
    "nsfw_chain": []
  }
  ```
- JSON 結構（Image）：
  ```json
  {
    "enabled": false,
    "retry_same_once": true,
    "timeout_seconds": 90,
    "global_chain": [],
    "feature_chains": {}
  }
  ```

### 4.2 熔斷器（`ProviderCircuitBreaker`）

- 進程內單例（掛在 `ServiceContainer`），以 `(kind, provider_id, model_id)` 為鍵。
- 狀態機：`closed` → 連續可故障轉移錯誤 `>= threshold` → `open`（`open_until = monotonic() + cooldown`）→ 到期後 `half_open`（允許 1 個探測請求；成功歸零為 `closed`，失敗直接再 `open`）。
- 絕不因 `400` 參數錯誤／`401`／`403`（非暫時性設定錯誤）熔斷？**例外**：若單一目標連續 `401/403` 或明確 `model_not_found`，可標記為「短期跳過」避免整晚浪費延遲（但記錄 `reason_code="auth_or_config"` 提醒運營者修正）。
- 若所有候選都被熔斷，自動強制嘗試主目標（fail-open to primary attempt），絕不因全體冷卻就永久拒絕服務。

### 4.3 `FailoverChatModel` 與路由接線

**新增檔案：**
- `src/kokoro_link/application/services/failover_policy_store.py`
- `src/kokoro_link/infrastructure/llm/circuit_breaker.py`
- `src/kokoro_link/infrastructure/llm/failover_model.py`
- `src/kokoro_link/infrastructure/image/failover_provider.py`
- `src/kokoro_link/api/routes/failover_policy.py`

**接線點：**
- `PreferenceBackedActiveLLMProvider.resolve()`：
  1. 解析主模型與主 `model_id`（維持現行 7 層優先序完全不變）。
  2. 若 `failover_policy:llm.enabled == False` 或本輪候選備援清單為空：**直接回傳原始模型（零包裹、零額外開銷）**。
  3. 否則將每個備援目標透過 `registry.resolve(pid)` 解析並補齊各自 `model_id`／`reasoning`／`vision`（注意：依 `invariants.md` §A，NSFW 路徑絕不繼承正常 reasoning posture），包入 `FailoverChatModel(targets=(primary, *fallbacks), ...)`，再照舊套上最外層的 `ScriptNormalizingChatModel`。
- **TTFT 逾時實作細節**：
  - 在 `FailoverChatModel.generate_stream()` 內對「取得第一個非空 chunk」使用 `asyncio.wait_for(aiter.__anext__(), timeout=ttft_timeout)`。
  - 一旦收到第一個非空 chunk，`yielded_chars > 0`，之後不再套用 TTFT 逾時，改由底層 `httpx` read timeout 保護。
  - `generate()` 與 `generate_with_finish()` 依同樣原則處理：逾時或可轉移錯誤時才切下一個候選。
- **能力降級過濾**：呼叫當下若 `image_urls` 非空，過濾掉 `not target.model.supports_vision` 的候選。
- **計費與觀測**：`routing.failover` 結構化診斷事件＋在 `LLMCallMetadata`／`MeteredChatModel` 紀錄實際成功的 `provider_id` 與 `model_id`，確保用量報表對帳正確。

### 4.4 `FailoverImageProvider`（與 `I-43` 協同）

- 接線於 `PreferenceBackedActiveImageProvider.resolve()`：
  - `profile_id is None`（含 NSFW 停圖）立即回傳 `None`，絕不觸發備援。
  - `content_mode == "nsfw"` 僅讀取明確配置的 NSFW 備援（預設空＝絕不 fallback）。
  - SFW 遇 `ImageTimeoutError` 或 `ImageGenerationError`（HTTP `429/500/502/503/504`）：若 `retry_same_once=True` 先短退避重試一次（最多 1 次，避免重複計費風險），仍失敗則切換 `global_chain`／`feature_chains[feature_key]` 中下一個已註冊 profile。

### 4.5 Admin API 與前端 UI

- `GET /api/v1/system/failover-policy` / `PUT /api/v1/system/failover-policy`（限 Admin，`require_admin`）。
- 驗證所有填入的 `provider_id`／`profile_id` 存在於 registry，且 `nsfw_chain` 不得與預設 SFW 鏈自動合併。
- 前端新增 `frontend/src/components/FailoverPolicySetting.vue`（掛於 `ModelsAdminPage.vue` 或 `ProviderSettingsAdminPage.vue`），支援：總開關、TTFT 逾時秒數、熔斷門檻與冷卻時間、全域與 `feature_key` 有序備援清單、獨立 NSFW 備援清單、以及生圖備援開關。補齊 `zh-TW` / `en-US` / `ja-JP` i18n。

---

## §5 受影響檔案總表

| 類型 | 檔案 |
|---|---|
| 新增 | `src/kokoro_link/application/services/failover_policy_store.py` |
| 新增 | `src/kokoro_link/infrastructure/llm/circuit_breaker.py` |
| 新增 | `src/kokoro_link/infrastructure/llm/failover_model.py` |
| 新增 | `src/kokoro_link/infrastructure/image/failover_provider.py` |
| 新增 | `src/kokoro_link/api/routes/failover_policy.py` |
| 修改 | `src/kokoro_link/application/services/active_llm_provider.py`、`src/kokoro_link/application/services/active_image_provider.py`、`src/kokoro_link/bootstrap/container.py`、`src/kokoro_link/api/app.py` |
| 新增前端 | `frontend/src/utils/api/failoverPolicy.ts`、`frontend/src/components/FailoverPolicySetting.vue` |
| 修改前端 | `frontend/src/pages/admin/ModelsAdminPage.vue`（或 `ProviderSettingsAdminPage.vue`）、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| 新增測試 | `tests/unit/test_provider_failover_i07.py` |

---

## §6 遷移與相容性計畫

- **零 DB migration**：預設 `enabled=False`，上線後未開啟時行為與現在 100% 一致（零包裹、零額外延遲）。
- 回滾方式：關閉 UI 總開關即可即時停用，無需還原資料。

---

## §7 測試案例

1. 首字逾時（`first_token_timeout_seconds`）觸發時，於 `yielded_chars == 0` 切換至下一個候選並回傳完整內容。
2. 主模型已吐出首字後斷線：**絕不**切換至副模型（直接拋錯，避免內容重複）。
3. 熔斷器連續 2 次失敗後 `60s` 內跳過主模型、到期進入 `half_open` 成功即復原；全體皆熔斷時強制嘗試主模型。
4. **NSFW Fail-Closed**：`content_tolerance="community"` 時即使主目標逾時，**絕不**切換至 `global_chain` 的 frontier 模型。
5. 帶圖片請求自動跳過 `supports_vision=False` 的備援候選。
6. 單槽目標切換前後正確釋放／取得資源槽且不死鎖；`with_*_overrides` 與 `generate_with_finish()` 正常透傳。
7. 圖片備援：`image_profile_id=None` 絕不觸發備援；SFW `504` 重試一次後切備援 profile 成功。
8. `routing.failover` 診斷事件不含 prompt、訊息內文或 secret。

---

## §8 實作清單（核准後執行）

- [ ] Owner 確認 §9 `Q1`–`Q4`
- [ ] Phase 1A：實作 `ProviderCircuitBreaker`、`FailoverPolicyStore`、`FailoverChatModel` 與 `active_llm_provider.py` 接線
- [ ] Phase 1B（依 `Q3`）：實作 `FailoverImageProvider` 與 `active_image_provider.py` 接線
- [ ] Phase 1C：API 路由、Admin UI 與三語系 i18n
- [ ] 單元測試、回歸、`npm run build`、`atlas-check`、`fork-delta-check`
- [ ] 部署驗證並更新 `FORK_DELTA.md`、`FEATURE_MANUAL.md`、`docs/atlas/`

---

## §9 待確認設計決策（`Q1`–`Q4`）

- **`Q1`（首字逾時預設值）**
  - **A（建議）**：雲端／多槽預設 `25s`，本地單槽（`is_single_slot=True`）預設 `90s`（均可於 Admin UI 調整）。
  - **B**：統一 `30s`。
  - **C**：統一 `60s`。

- **`Q2`（NSFW 路徑是否支援獨立備援鏈）**
  - **A（建議）**：提供獨立 `nsfw_chain` 欄位（預設空＝絕不 fallback）；僅允許運營者手動填入其他社區／無審查目標，**程式硬阻擋**自動落回 `global_chain` 或任何 frontier 模型。
  - **B**：NSFW 路徑完全不開放任何備援鏈。

- **`Q3`（是否一併納入生圖備援 `I-43`）**
  - **A（建議）**：是，Phase 1B 同步支援 SFW 生圖「同供應商最多 1 次退避重試＋備援 image profile」。
  - **B**：Phase 1 先只做 LLM 輪換，生圖留待後續單獨處理。

- **`Q4`（哪些錯誤觸發切換與熔斷）**
  - **A（建議）**：連線／首字逾時、`429/500/502/503/504/529` 與 `retryable=True` SSE error 觸發切換並計入熔斷（門檻 2 次／冷卻 60s）；`400` 參數錯誤不熔斷直接報錯（已由 `I-54` 處理）。
  - **B**：連同 `401/403`（金鑰／額度失效）也觸發立即切換與短期跳過。
