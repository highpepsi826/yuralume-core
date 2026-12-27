# 創作專區「按行選段配圖」與歷史圖庫設計參考（`I-56`）

- **Status:** Implemented & Verified（commit `784d201`，`F-49`，§8 `Q1`–`Q4` 全採用 **A**；待正式部署驗證）
- **Author:** Antigravity（2026-12-27）
- **Backlog ID:** `I-56`
- **來源參考：** [`xfish987/mios-room`](https://github.com/xfish987/mios-room)（`Paintbox.kt`、`PaintboxScreen.kt`、`DrawingQueue.kt`）
- **DB Migration:** **Phase 1 零 DB migration**（重用既有 `app_runtime_settings` KV 與 `ObjectStoragePort`）
- **相關文件：** `docs/atlas/invariants.md` §A／§D、`docs/atlas/change-map.md` #13、`STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md`（`I-48`）、`UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md`（`I-49`）

---

## §1 背景與問題（Problem Statement）

目前 Yuralume 的配圖能力：
- **分歧劇場（Branching Drama）**：每個節點最多 1 張固定場景圖（重新繪製會覆蓋刪除舊圖）。
- **短篇小說（Fusion Story）**：只有純文字幕章，完全無法為某個精彩段落補畫插圖。
- **聊天 `/pic`**：即時單張生圖，無法針對長故事或精采片段事後批次補圖與挑版。

參考 `mios-room` 的 **Paintbox（按行選段配圖）**，可以非常乾淨地補齊這個空白：玩家勾選故事中的 1 個或多個段落，由 AI 先提煉畫面描述（可手動微調），排入背景佇列依序生圖並錨定在段落下方，同時保留同位置多版候選圖自由切換。

---

## §2 目標範圍與明確非目標（Scope & Explicit Non-Goals）

### In Scope（Phase 1，零 DB migration）

1. **支援範圍**：創作專區 **短篇小說（Fusion Story）** 各幕段落與 **分歧劇場（Branching Drama）** 節點內文（長回覆支援見 `Q1`）。
2. **段落錨定與防錯掛雜湊**：
   - 前端將幕／節點正文依空行切為穩定段落（`0..N`），每張圖記錄 `anchor_key`（如 `beat:{beat_id}:p:{idx}` 或 `node:{node_id}:p:{idx}`）與 **`excerpt_hash = sha256(normalized_excerpt)[:12]`**。
   - 若該幕日後被重寫／潤稿導致 `excerpt_hash` 不符，圖片會標記為「原文已更新（可選擇保留或重新配圖）」，不會靜默錯掛在無關段落下方。
3. **AI 畫面描述提煉（可編輯預覽）**：
   - 新增 `feature_key = "studio_paintbox_prompt"`。
   - 輸入：所選段落＋前後各 1 段語境＋角色外觀視覺錨點（重用 `FusionCharacterBriefBuilder` / `render_character_visual_identity_lines`）。
   - 依目標圖片 profile 類型自動調整輸出格式：GPT Image／自然語言模型輸出精煉中文／英文畫面描述；ComfyUI Workflow 等偏 tag 的後端輸出英文視覺標籤。
   - 玩家可在真正排隊生圖前**直接編輯提示詞**，也能指定長寬比（`portrait` / `landscape` / `square`）。
4. **複用 `I-49` 資源槽的背景佇列（`PaintboxJobManager`）**：
   - 批次任務逐張串行送入 `ActiveImageProviderPort`（經過既有 `GatedImageProvider`），絕不與本地 LLM 互搶 VRAM。
   - 優先權：單張手動配圖用 `P1_INTERACTIVE_MEDIA`；批次（>= 2 張）用 `P3_STUDIO_BATCH`。
   - 支援前端輪詢進度（等待中／生圖中／完成／失敗）、取消等待中任務、單筆重試失敗任務。
5. **同位置歷史圖庫與儲存清理**：
   - 每個段落錨點最多保留 **5 版**歷史候選圖（可設定），提供 `1/N` 左右切換「設為顯示」、`UiLightbox` 放大、與刪除單版（同步呼叫 `ObjectStoragePort.delete` 釋放空間）。
   - 圖片位元組存於既有 `ObjectStoragePort`：`studio-paintbox/{scope}/{target_id}/{anchor_key_hash}/{version_id}.png`（透過受保護 API 供應，嚴格套用 `media_content_types` 白名單）。
6. **前端 UI**：
   - 於 `FusionStoryPage.vue` 與 `BranchingDramaPage.vue` 提供「配圖模式」切換鈕，開啟後各段落旁出現選取框／一鍵畫此段按鈕。
   - 抽屜面板：`PaintboxDrawer.vue`（已選段落清單、AI 一鍵提煉＋編輯提示詞、長寬比、佇列進度與停止等待）。
   - 內嵌展示：`PaintboxInlineImage.vue`（錨定於段落下方，含 `1/N` 版本切換與過期雜湊徽章）。

### Explicit Non-Goals（Phase 1 不做）

- **不**在 Phase 1 實作 **NovelAI 原生適配器**（`v4_prompt` / ZIP 解包）——列入 Phase 2 評估（見 `Q4`），目前先複用已接通的 `ActiveImageProviderPort`（GPT Image、ComfyUI、ComfyUI Workflow 等）。
- **不**在主聊天串對每則訊息開放批次配圖（`Q1` 可確認是否先限創作專區）。
- **不**改寫既有 `BranchingDramaNode.scene_image_url`（主場景圖獨立保留，與段落插圖並存）。

---

## §3 不可違反的不變式（Hard Invariants）

1. **NSFW Fail-Closed（`I-48` / `invariants.md` §A HARD）**：
   - 若該作品在 `studio_nsfw_store` 被標記為 `content_mode == "nsfw"`：
     - `studio_paintbox_prompt` 提煉呼叫**必須**帶入 `content_tolerance="community"`（走本地／無審查 NSFW LLM，絕不把成人段落送給雲端審核模型提煉畫面）。
     - 生圖呼叫**必須**傳入 `content_mode="nsfw"` 與作品主角色 `character=characters[0]`，讀取 `configured_target.image_profile_id`（不受聊天 30m TTL 影響）。
     - 若運營者設定 `image_profile_id = None`（停圖）或未配置 NSFW 目標：**直接拒絕請求（回 `400/503` 清楚提示）**，嚴禁 fallback 至任何正常圖片 profile。
2. **單槽資源槽保護（`I-49` / `invariants.md` §D）**：
   - 一律走 `ActiveImageProviderPort` → `GatedImageProvider`；`PaintboxJobManager` 自身強制 `concurrency=1` 逐張送出，保護本地 VRAM 與雲端限流。
3. **作品擁有權與媒體安全**：
   - 所有讀寫／刪除／供應圖片端點皆驗證目前登入者擁有該作品的角色（跨使用者回 `404`）。
   - 刪除版本同步呼叫 `ObjectStoragePort.delete`；圖片供應嚴禁 `text/html`，僅允許白名單圖片 MIME。
4. **時間注入紀律**：
   - 所有 `created_at` 欄位使用 `ClockPort` UTC ISO。

---

## §4 架構設計

### 4.1 KV 儲存結構（`paintbox_store.py`，零 migration）

- 鍵：`paintbox:{scope}:{target_id}`（`scope` 為 `"fusion"` 或 `"drama"`），存放該作品所有錨點與版本清單：
  ```json
  {
    "anchors": {
      "beat:abc123:p:2": {
        "excerpt_hash": "9f81c2ab34de",
        "excerpt_preview": "前 60 字...",
        "active_version_id": "v_02",
        "versions": [
          {
            "id": "v_01",
            "object_key": "studio-paintbox/fusion/s1/h/v_01.png",
            "prompt": "...",
            "aspect": "portrait",
            "profile_id": "openai_polished",
            "created_at": "2026-12-27T..."
          }
        ]
      }
    }
  }
  ```
- 單錨點上限 `5` 版（超過可拒新增或依 `Q3` 自動淘汰最舊非啟用版）；單作品上限 `40` 張防 KV 膨脹。

### 4.2 畫面提煉器（`PaintboxPromptExtractor`）

- 呼叫 `ModelResolver(provider=active_llm, feature_key="studio_paintbox_prompt")`。
- Prompt 模板：`src/kokoro_link/data/prompts/studio/paintbox_prompt.txt`（註冊於 `registry.py`）。
- 攜帶角色外觀錨點（`appearance`／`physical_notes`）與 `content_mode`，要求只輸出純畫面描述（禁止文字泡泡、禁止 UI 元素、單一鏡頭聚焦該段落動作與氛圍）。

### 4.3 REST API 端點（`src/kokoro_link/api/routes/paintbox.py`）

| Method | Path | 說明 |
|---|---|---|
| `GET` | `/api/v1/studio/paintbox/{scope}/{target_id}` | 取得作品所有錨點、版本與當前佇列任務狀態 |
| `POST` | `/api/v1/studio/paintbox/{scope}/{target_id}/extract-prompt` | 為所選段落呼叫 AI 提煉可編輯畫面描述（支援多段批次） |
| `POST` | `/api/v1/studio/paintbox/{scope}/{target_id}/tasks` | 排入 1..N 筆生圖任務（回 `202 Accepted` 與 task ids） |
| `POST` | `/api/v1/studio/paintbox/{scope}/{target_id}/tasks/cancel-waiting` | 取消尚未開始的等待中任務 |
| `PATCH` | `/api/v1/studio/paintbox/{scope}/{target_id}/anchors/{anchor_key}` | 切換 `active_version_id` |
| `DELETE` | `/api/v1/studio/paintbox/{scope}/{target_id}/anchors/{anchor_key}/versions/{version_id}` | 刪除單版圖片並同步清 `ObjectStoragePort` |
| `GET` | `/api/v1/studio/paintbox/{scope}/{target_id}/objects/{version_id}` | 受保護圖片串流回應（驗證擁有權＋MIME 白名單） |

### 4.4 Phase 2 預留：NovelAI 原生適配器（`NovelAIImageProvider`）

- 參考 `mios-room` `Paintbox.kt`：若未來 owner 想接 NovelAI（`nai-diffusion-4` / `nai-diffusion-5-full`），只需獨立新增 `src/kokoro_link/infrastructure/image/novelai_provider.py`（實作 `ImageProviderPort`，含 `v4_prompt` / `v4_negative_prompt` JSON 構造、`ZipInputStream` 對應 Python `zipfile` 安全解包與 32MB 上限），即可無痛註冊進 `ImageProfileRegistry` 並自動被 `I-56`、聊天 `/pic` 與 `LumeGram` 共用。

---

## §5 受影響檔案總表

| 類型 | 檔案 |
|---|---|
| 新增 | `src/kokoro_link/application/services/paintbox_store.py` |
| 新增 | `src/kokoro_link/application/services/paintbox_service.py` |
| 新增 | `src/kokoro_link/api/routes/paintbox.py` |
| 新增 | `src/kokoro_link/data/prompts/studio/paintbox_prompt.txt` |
| 修改 | `src/kokoro_link/application/services/feature_keys.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/bootstrap/container.py`、`src/kokoro_link/api/app.py` |
| 新增前端 | `frontend/src/utils/api/paintbox.ts`、`frontend/src/components/studio/PaintboxDrawer.vue`、`frontend/src/components/studio/PaintboxInlineImage.vue` |
| 修改前端 | `frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| 新增測試 | `tests/unit/test_studio_paintbox_i56.py` |

---

## §6 測試案例

1. 段落雜湊防錯掛：正文變更後 `excerpt_hash` 不符標記 `stale=True`。
2. **NSFW Fail-Closed**：NSFW 作品提煉畫面必帶 `content_tolerance="community"`；`image_profile_id=None` 時 `POST /tasks` 明確拒絕且絕不 fallback。
3. 批次佇列串行執行（`concurrency=1`）、取消等待中任務不中斷執行中任務、單張優先權 `P1`／批次 `P3`。
4. 版本切換與刪除：刪除版本同步移除 `ObjectStoragePort` 物件；跨使用者存取回 `404`。
5. 圖片供應回應強制檢查白名單 MIME（拒絕非圖片格式）。

---

## §7 實作清單（核准後執行）

- [ ] Owner 確認 §8 `Q1`–`Q4`
- [ ] Phase 1A：`paintbox_store.py`、`PaintboxPromptExtractor`、`PaintboxJobManager` 與 prompt 模板
- [ ] Phase 1B：`api/routes/paintbox.py`、容器接線與物件儲存權限檢查
- [ ] Phase 1C：`PaintboxDrawer.vue`、`PaintboxInlineImage.vue`、掛載 `FusionStoryPage.vue` & `BranchingDramaPage.vue`、三語系 i18n
- [ ] 單元測試、`npm run build`、`atlas-check`、`fork-delta-check`
- [ ] 部署驗證並更新 `FORK_DELTA.md`、`FEATURE_MANUAL.md`、`docs/atlas/`

---

## §8 待確認設計決策（`Q1`–`Q4`）

- **`Q1`（首期支援範圍）**
  - **A（建議）**：Phase 1 僅開放 **創作專區（短篇小說＋分歧劇場）**，最符合閱讀配圖體驗且不干擾主聊天效能；未來 `I-57` 獨立小說式 AIRP 模式成型後可直接共用同一套 Paintbox。
  - **B**：連同主聊天長回覆一起開放。

- **`Q2`（提示詞提煉流程）**
  - **A（建議）**：支援「先 AI 提煉 → 玩家預覽／微調提示詞 → 確認排隊生圖」（避免浪費本地算力或雲端生圖額度畫錯畫面）。
  - **B**：一鍵自動提煉並立刻生圖。

- **`Q3`（單段歷史版本上限）**
  - **A（建議）**：每段落最多 **5 版**（滿額時需手動刪舊版，或提供勾選自動淘汰最舊非啟用版）；每作品總上限 **40 張**。
  - **B**：每段落最多 **3 版**，滿額直接拒絕新增。

- **`Q4`（NovelAI 原生適配器）**
  - **A（建議）**：列為 **Phase 2**（待你真的有購買 NovelAI API 需求時再獨立加 `NovelAIImageProvider`），Phase 1 直接複用現有 GPT Image／ComfyUI／ComfyUI Workflow。
  - **B**：本次連同 NovelAI 適配器一起設計實作。
