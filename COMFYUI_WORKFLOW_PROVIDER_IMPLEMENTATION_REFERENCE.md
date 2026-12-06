# ComfyUI Workflow（自架）Provider 設計與實作參考

- **Status:** Implemented — 發布中（2026-12-06，by Antigravity）。
- **關聯想法：** `IDEAS_BACKLOG.md` I-10（本機模型接駁；待確認後補記狀態與關聯）。

---

## 1. 問題與目標

Yuralume 目前對自架 ComfyUI 有兩條路，但各有痛點：

1. 內建 `ComfyUI（自架）`（`provider="comfyui"`）將節點 ID 寫死為 SDXL / Illustrious 的 `CheckpointLoaderSimple`（節點 `3/4/5/6/7/8/9`），且強制經由 LLM 改寫成 Danbooru tags，無法驅動 `Qwen-Image-2.1`、`FLUX`、`Minimax H3` 等新世代模型（使用 `UNETLoader`、`CLIPLoader`、`VAELoader`、專用編碼節點與自然語言 prompt）。
2. `自訂媒體 Gateway`（`provider="custom_media_gateway"`）要求玩家在本機額外架設並維護一個獨立 FastAPI 轉接服務，對一般玩家門檻過高。

**目標：** 在 **管理後台 → Provider 設定** 新增一個通用的 **`ComfyUI Workflow（自架）`**（`provider="comfyui_workflow"`）類型，把「Workflow 轉接層」直接內建在 Yuralume 核心內。玩家只需把 ComfyUI 匯出的 API 格式 Workflow JSON 貼入後台，不需要在本地另外跑 Gateway，即可直接套用到 Yuralume 全部既有生圖流程。

---

## 2. 確認範圍（第一期）

1. **全新 Provider 類型：`comfyui_workflow`（顯示名稱：`ComfyUI Workflow（自架）`）**
   - 能力：`("image",)`，支援 `connection_slug` 讓同一個 ComfyUI 伺服器同時掛多組不同模型（例如一張卡跑 `Qwen-Image-2.1`、一張卡跑 `Minimax H3`、一張卡跑 `FLUX`）。
2. **全生圖流程自動支援（100% 覆蓋）**
   - 因實作標準 `ImageProviderPort` 並掛入 `ImageProfileRegistry` → `ActiveImageProviderPort`，以下全部既有流程自動生效，不需修改各業務邏輯：
     - 對話生圖（`ComfyImageTool` / `IMAGE_SURFACE_CHAT_TOOL`）
     - LumeGram 貼文配圖（`FeedComposerService` / `IMAGE_SURFACE_FEED`）
     - 角色立繪／頭像生成（`CharacterImageService` / `IMAGE_SURFACE_PORTRAIT`）
     - 場景／世界事件插圖（`ActiveProviderSceneImageAdapter`）
3. **文生圖 + 圖生圖／參考圖（Reference Images）**
   - 自動收集參考圖來源（順序：玩家本輪附圖 `user_attachment_urls` 與角色立繪 `character.image_urls`；參考圖上限依 workflow 綁定的插槽數決定，缺圖不報錯，單張讀檔或上傳失敗採 fail-soft 略過）。
   - 透過 ComfyUI 標準 `POST /upload/image`（multipart `image`、`type=input`、`overwrite=true`）將圖片 bytes 上傳到 ComfyUI，取回檔名填入綁定的 `LoadImage` 節點。
   - **未使用的 `LoadImage` 插槽自動剪枝（Pruning）**：若 workflow 宣告 6 個參考圖插槽（如 `qwen21-rongguang-api.json` 的節點 `10`–`15`），但本輪只有 0～2 張參考圖，自動移除未使用的 `LoadImage` 節點以及下游節點指向它們的輸入連線（如 `images.image_3`～`images.image_6`），讓同一份 workflow 同時支援純文生圖與多圖參考生圖，不會因 `example.png` 不存在而報錯或汙染畫面。
   - 可在 Provider 設定開關 `use_character_reference_images`（預設開啟），讓需要鎖臉的模型自動帶入角色立繪，而純風格／場景模型可選擇關閉。
4. **LoRA 支援（靜態 + 動態雙軌）**
   - **靜態 LoRA**：原本就寫在 Workflow JSON 裡的 `LoraLoader` / `LoraLoaderModelOnly`（如 `qwen_image_2.1_turbo_lora_avg_rank_178_bf16.safetensors`）完整保留。
   - **動態角色 LoRA**：若 bindings 設定了 `loraTarget`（指定模型來源節點輸出，例如 `{"modelNodeId": "1", "modelOutputIndex": 0, "clipNodeId": "2", "clipOutputIndex": 0}`，其中 `clipNodeId` 可省略），當 `character.loras` 非空時自動串接：
     - 有 `clipNodeId` → 插入 `LoraLoader` 並重接下游 `model` 與 `clip`。
     - 無 `clipNodeId`（如 Qwen 2.1 / FLUX / Minimax H3 類 `UNETLoader` 管線）→ 插入 `LoraLoaderModelOnly` 並重接下游 `model`。
     - 若 bindings 未設定 `loraTarget`，安全略過動態注入，不影響靜態 LoRA。
5. **公網驗證與安全 Gateway 相容性（加密儲存於 `secret`）**
   - `api_key`（選填，加密）：填入時自動送出 `Authorization: Bearer <api_key>`（與本機 `C:\Entertainment\comfy-gateway\comfy_gateway.py` 完全相容）。
   - `extra_headers`（選填，加密 JSON 物件，例如 `{"X-Comfy-Key": "...", "CF-Access-Client-Id": "...", "CF-Access-Client-Secret": "..."}`）：合併進所有 ComfyUI HTTP 請求，相容 Cloudflare Access 或其他反向代理。
   - **`/history/{id}` 與 `/api/jobs/{id}` 雙輪詢相容**：本機 `comfy-gateway` 基於安全白名單封鎖了 `/history`（回 403）而只開放 ComfyUI 新版 `GET /api/jobs/{prompt_id}`。`AsyncComfyUiClient.wait_for_completion` 需支援雙路徑（當 `/history/{id}` 回 `403` 時自動切換輪詢 `GET /api/jobs/{id}`，並同時相容原版 ComfyUI 直連）。
   - **`429` 排隊退避重試**：本機 `comfy-gateway` 預設 `COMFY_MAX_ACTIVE_JOBS=1`（已有任務執行中會回 `429`）。`queue_prompt` 遇到 `429` 時在逾時預算內自動短暫等待重試，避免 LumeGram 與對話生圖同時觸發時直接失敗。
6. **Prompt 模式可切換**
   - `natural`（預設）：沿用與 `ExternalImageApiProvider` 相同的自然語言多行描述（角色外觀、視覺性別呈現、情緒、場景、近期對話脈絡），適合 Qwen-Image-2.1 / FLUX / Minimax H3。
   - `danbooru_tags`：走既有 LLM `PromptRewriterPort` 轉成英文 Danbooru tags，適合把自訂 SDXL / Pony workflow 貼進來使用。
7. **後台友善設定與連線測試**
   - 支援在 Provider 卡片貼上或匯入 `.json` 檔（Workflow JSON 與 Bindings JSON）。
   - 提供「自動偵測 Bindings」輔助：掃描貼入的 API Workflow JSON，自動推測常見的 `prompt`、`negativePrompt`、`seed`、`width`/`height`、`referenceImages`、`loraTarget`，玩家只需微調或直接儲存。
   - 支援既有「測試」按鈕（probe）：呼叫 `GET /system_stats` 驗證連線與驗證 Header，並檢查 Workflow JSON 與 Bindings 節點是否存在。

---

## 3. 明確非目標（Non-Goals）

- 不改動、不移除既有的 `ComfyUI（自架）`（`provider="comfyui"`）與 `自訂媒體 Gateway`（`provider="custom_media_gateway"`）。
- 第一期不支援影片 Workflow（Wan2.2 影片另屬 `video` capability）。
- 不做 ComfyUI 視覺化節點編輯器（節點編輯仍在 ComfyUI 本體完成，匯出 API JSON 貼入 Yuralume）。
- 不修改資料庫 schema（零 Alembic migration）。
- 不修改現有角色記錄、聊天紀錄、相簿或排程資料。

---

## 4. 不可變資料與安全規則

- `api_key` 與 `extra_headers` 屬 `auth_fields`（`secret=True`），僅透過 `CONFIG_ENCRYPTION_KEY` 加密存於 `ProviderConnection.secret`，絕不寫入 log、診斷預設輸出或前端回傳明文。
- Workflow JSON 內容於執行時必做 `copy.deepcopy`，避免並發生圖互相汙染。
- 參考圖讀取自 `object_storage`（與 `CloudGatewayImageProvider` 相同機制），單張圖套用 `fit_reference_image` 大小保護，避免過大原圖塞爆 ComfyUI 上傳。
- 不得動用其他 assistant 尚未提交的工作區檔案變更；實作時若 `ProviderSettingsAdminPage.vue` 仍有他人未提交修改，先與 owner 確認歸屬或明確分段整合。

---

## 5. Bindings JSON 格式規格

直接相容你現有的 `qwen21-rongguang-bindings.json` 結構，並向後相容擴充 `negativePrompt`、`resolution` 與 `loraTarget`：

```json
{
  "prompt": [
    { "nodeId": "5", "inputName": "prompt", "valueType": "string" }
  ],
  "negativePrompt": [
    { "nodeId": "5", "inputName": "negative_prompt", "valueType": "string" }
  ],
  "seed": [
    { "nodeId": "7", "inputName": "seed", "valueType": "integer" }
  ],
  "width": [
    { "nodeId": "6", "inputName": "width", "valueType": "integer" }
  ],
  "height": [
    { "nodeId": "6", "inputName": "height", "valueType": "integer" }
  ],
  "referenceImages": [
    { "nodeId": "10", "inputName": "image", "valueType": "uploaded_image_slot", "index": 0 },
    { "nodeId": "11", "inputName": "image", "valueType": "uploaded_image_slot", "index": 1 }
  ],
  "loraTarget": {
    "modelNodeId": "1",
    "modelOutputIndex": 0,
    "clipNodeId": null,
    "clipOutputIndex": 0
  }
}
```

- 除 `prompt` 外，其餘欄位皆為**選填**。
- `aspect`（`portrait` / `landscape` / `square`）對應預設尺寸（`832×1216`、`1216×832`、`1024×1024`，或可在 config 覆寫），只有在 `width`/`height` 有綁定時才覆寫。
- `batch > 1` 時：若 workflow 有 `batchSize` 綁定就一次送出；若無（如部分 Qwen/FLUX 節點一次僅產 1 張），由 generator 依序以不同隨機 seed 執行 `batch` 次並彙整結果，確保「多張候選抽卡」正常運作。

---

## 6. 受影響元件清單

### Backend
- `src/kokoro_link/contracts/image_profile.py`：新增 `ComfyWorkflowProfileConfig` 與 `ImageProfileKind` 的 `"comfyui_workflow"`。
- `src/kokoro_link/infrastructure/tools/comfyui/client.py`：`AsyncComfyUiClient` 支援選填 `headers: dict[str, str]`、新增 `upload_image(data, filename, content_type)` 與 `check_system_stats()`。
- `src/kokoro_link/infrastructure/tools/comfyui/workflow_runner.py`（新增）：通用 API Workflow 綁定引擎（欄位替換、未使用 `LoadImage` 節點剪枝、靜態保留 + 動態 `LoraLoader`/`LoraLoaderModelOnly` 串接、自動偵測 Bindings 函式）。
- `src/kokoro_link/infrastructure/tools/comfyui/workflow_generator.py`（新增）：實作 `ImageProviderPort`（自然語言 / Danbooru 雙模式 prompt、參考圖讀取與上傳、批次生圖、`probe()` 連線驗證）。
- `src/kokoro_link/infrastructure/provider_settings/catalog.py`：新增 `ProviderCatalogEntry(id="comfyui_workflow", display_name="ComfyUI Workflow (self-hosted)", ...)` 與 `textarea` 類型欄位規格。
- `src/kokoro_link/infrastructure/provider_settings/adapter_builders.py`：新增 `build_comfyui_workflow_profile(row, secret)` 與 `build_image_provider` probe 支援。
- `src/kokoro_link/infrastructure/provider_settings/runtime_sync.py`：`_sync_image_profiles` 支援 `row.provider == "comfyui_workflow"`。
- `src/kokoro_link/infrastructure/image/profile_registry.py`：`ImageProfileRegistry` 接收選填 `object_storage`，並於 `_build()` 支援 `kind == "comfyui_workflow"`。
- `src/kokoro_link/bootstrap/container.py`：建構 `ImageProfileRegistry` 時傳入 `object_storage`。
- `src/kokoro_link/api/routes/system.py`：更新 `ImageProfileSummary`（帶 `kind="comfyui_workflow"`）並可新增 `POST /api/v1/system/comfyui/detect-bindings` 供前端一鍵自動偵測。

### Frontend
- `frontend/src/pages/admin/ProviderSettingsAdminPage.vue`：支援 `field.kind === 'textarea'`（含 `.json` 檔載入按鈕）及 `comfyui_workflow` 的「自動偵測 Bindings」按鈕。
- `frontend/src/components/ImageProfilesPicker.vue`：正確標示 `kind === 'comfyui_workflow'` 的顯示標籤。
- `frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts`：補齊新 provider 與欄位標籤。

### Documentation / Atlas
- `FEATURE_MANUAL.md`：記錄新 provider 與使用方式（標記 fork-only）。
- `FORK_DELTA.md`：新增對應 `F-xx` 項目。
- `IDEAS_BACKLOG.md`：更新 I-10 關聯與變更紀錄。
- `docs/atlas/INDEX.md`（若需補記 reference 歸屬）。

---

## 7. 遷移與相容性計畫

- **資料庫遷移：** 無需 migration。
- **向後相容：** 現有 `comfyui`（SDXL）、`custom_media_gateway`、`openai`、`google_gemini`、`xai`、`openrouter` 皆維持原樣。
- **回滾：** 僅停用該 `ProviderConnection` 即可即時切回其他圖片 provider，不影響資料。

---

## 8. 測試計畫

1. **Workflow 引擎單元測試（`tests/unit/test_comfyui_workflow_runner.py`）**：
   - 使用 `qwen21-rongguang-api.json` 同構範例驗證 `prompt` / `negativePrompt` / `seed` / `width` / `height` 替換。
   - 0 張參考圖時，`LoadImage` 節點與下游 `images.image_*` 連線被乾淨剪枝。
   - 2 張參考圖時，前 2 個插槽填入上傳檔名，後 4 個插槽被剪枝。
   - 動態 LoRA 注入：有 `clipNodeId` 時插入 `LoraLoader`，無 `clipNodeId` 時插入 `LoraLoaderModelOnly`，且不破壞原有靜態 LoRA。
   - 自動偵測 Bindings 準確找出 Qwen 2.1 / FLUX / Minimax H3 / SDXL 常見節點。
2. **Client 與 Generator 單元測試（`tests/unit/test_comfyui_workflow_generator.py`）**：
   - `api_key`（Bearer）與 `extra_headers` 正確帶入 `/upload/image`、`/prompt`、`/history/{id}`、`/view`。
   - 參考圖讀檔失敗時 fail-soft，仍可完成文生圖。
   - `batch > 1` 且無 `batchSize` 綁定時，自動分批執行不同 seed 並回傳 `batch` 張圖片。
   - `natural` 與 `danbooru_tags` 兩種 prompt 模式皆正確運作。
3. **Provider Settings 與 Registry 整合測試**：
   - `catalog` → `adapter_builders` → `runtime_sync` → `ImageProfileRegistry.resolve()` 完整串通。
   - `probe()` 驗證錯誤 JSON、缺節點、連線逾時與正常回應。
4. **前端檢查**：`npx vue-tsc -b`、`npx vite build`、`npx vitest run`。
5. **專案檢查**：`uv run python scripts/atlas_check.py`、`uv run python scripts/fork_delta_check.py`。

---

## 9. 實作順序清單

1. 擴充 `AsyncComfyUiClient`（自訂 Headers、`upload_image`、`check_system_stats`）。
2. 建立 `workflow_runner.py`（Bindings 替換、未使用 `LoadImage` 剪枝、動態 LoRA 注入、自動偵測）與單元測試。
3. 建立 `workflow_generator.py`（`ImageProviderPort` 實作、參考圖載入與上傳、雙 prompt 模式、`probe`）與單元測試。
4. 串接 `image_profile.py`、`profile_registry.py`、`container.py`、`catalog.py`、`adapter_builders.py`、`runtime_sync.py`、`api/routes/system.py`。
5. 更新前端 `ProviderSettingsAdminPage.vue`、`ImageProfilesPicker.vue` 與三語 i18n，跑前端建置與型別檢查。
6. 更新 `FEATURE_MANUAL.md`、`FORK_DELTA.md`、`IDEAS_BACKLOG.md`，跑 `atlas_check.py` 與 `fork_delta_check.py`。
7. 依 `AGENTS.md` 流程建立 scoped `local:` commit、push、等待 GHCR 映像建置、部署 Coolify 四個 app 角色並完成健康與驗證檢查。
8. 實際以你的 `qwen21-rongguang-api.json` / `minimax H3` 與 `https://comfy.tototoproject.com` 協助完成設定與實測。
