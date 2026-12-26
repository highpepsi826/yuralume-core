# 女性向美學／PO18 文風融合（`mio的生巧克力v1.0`）與 SFW／NSFW × 雲端／本地分層設計參考

**Status:** Implementing（2026-12-26，Owner 已核准開始實作；零 DB migration，by Antigravity）  
**Date:** 2026-12-26  
**Backlog ID:** `I-50`  
**Source Material:** `mio的生巧克力v1.0.mio.json`（ChocoChip ST 1.5，64 模組）  
**Related:** [STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md)（`I-48` v3）、[NSFW_MODE_OPTIMIZATION_REFERENCE.md](NSFW_MODE_OPTIMIZATION_REFERENCE.md)（`I-47`）、[STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md](STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md)（`I-46`）  
**Atlas:** [docs/atlas/domains/nsfw.md](docs/atlas/domains/nsfw.md)、[docs/atlas/change-map.md](docs/atlas/change-map.md) §13

---

## 1. 問題與目標

將 `mio的生巧克力v1.0.mio.json`（原為 SillyTavern 給雲端 Gemini 用的女性向 AIRP 預設）中的有效寫作資產，**剔除不適合的 SillyTavern／Gemini 外殼與文青毒瘤後**，以 **2 × 2 架構「（雲端 LLM vs 本地單槽模型）×（SFW vs NSFW）」** 融合進 Yuralume 的 **創作專區** 與 **日常聊天同場／起幕**。

### 1.1 Owner 已拍板決策（2026-12-26）

- **`D1`（範圍）**：**創作專區（短篇小說／分歧劇場）與聊天（同場 `stage`／故事起幕）兩邊一起做**。
- **`D2`（SFW 聊天同場 `stage`）**：**預設就輕量融入女性向美型與感官細節**（純文字 `messaging` 模式 100% 不動，維持真人傳訊口氣）。
- **`D3`（創作專區 NSFW 風格調整方式）**：**選項 1（細調手感）**——提供 **3 個 NSFW 文風預設** ＋ **3 個獨立勾選小開關**（`直白詞庫強化`、`擬聲詞自然融入`、`色氣粗口與內心獨白`）。

---

## 2. 精華保留 vs 明確剔除（來自 ChocoChip 1.5 稽核）

| 類別 | 來源 Entry | 處置 | 原因 |
|---|---|---|---|
| 高密度 NSFW 感官與動詞詞庫 | Entry 50 | **保留（繁體去醫學化）** | 補齊本地量化模型詞窮問題；去掉「academic」語氣，轉為 PO18 色氣動詞與肉感名詞錨點 |
| 魚骨寫作法（Fishbone Writing） | Entry 24、32 | **保留精髓** | 把當下瞬間的感官與張力寫厚，不靠拉長無關時間軸水字數 |
| 女性向美型肖像與材質光影 | Entry 24 | **保留（雲端完整／本地精簡）** | 眉眼、髮絲、體態、布料與光線層次；雲端 LLM 發揮極佳，本地只留關鍵錨點避免堆砌 |
| 擬聲詞詞庫 | Entry 54 | **僅收詞彙，去 `# / ##` 排版** | 吸收 `啪啪／噗嗤／咕唧／啾噗／滋滋／嗯啊／唔` 融入正文，避免大標題破版 |
| 色氣粗口與角色內心反差 | Entry 46、47 | **做為可勾選開關（預設關）** | 依角色性格在失控時帶出情慾粗口與簡短內心獨白，不 OOC |
| 女性向防雷標準（反崩人設） | Entry 55 | **蒸餾為 2 行規則** | 拒絕生理結構錯誤、拒絕男主崩人設成木偶／油膩粗糙、拒絕重複套路與侮辱女主 |
| 古典名家文青堆砌／通感長句 | Entry 25 | **僅限雲端 SFW `literary_sensual`** | 本地模型會寫成裝酷偽文青怪話；系統在本地自動降維為白描具體細節 |
| 英文 `### Pre-analysis` 思考鏈＋正則隱藏 | Entry 27–30、`regexScripts` | **剔除** | 單幕多吐 500–800 token 拖慢本地 1.5–2 倍，且 Yuralume 串流會直接外露 |
| Gemini Jailbreak 與 `regardless of age` | Entry 0–23、63 | **剔除** | 僅支援明確成年角色；Yuralume 以乾淨路由與無審查目標解決 |
| `<Comments>` 評論區／`<Theater>` 小劇場 | Entry 53、55 | **剔除** | 不浪費 token、不干擾正文 |
| SillyTavern 巨集與固定簡中第二人稱 | Entry 36、61 | **剔除** | 全數繁體化並依 Yuralume 視角規則（短篇第三人稱、聊天同場第一人稱） |

---

## 3. 2 × 2 融合架構設計（零 DB Migration）

### 3.1 創作專區：SFW / NSFW 獨立文風設定

重用既有 `app_runtime_settings`（`studio_style:` 前綴，零 migration，不觸發 `site.*` hot reload）：

- **SFW 預設鍵**（向後相容既有資料）：`studio_style:default:{user_id}`（預設維持 `web_novel`）
- **NSFW 預設鍵**（新增）：`studio_style:nsfw_default:{user_id}`（預設 `po18_intense`）
- **單篇作品快照**：沿用 `studio_style:fusion:{story_id}` 與 `studio_style:drama:{drama_id}` JSON，新增選填欄位 `mode` 與 `nsfw_options`（舊快照無此鍵時自動回退預設值）。

#### SFW 文風預設（既有 4 + 新增 2 + `custom`）
- 既有保留：`web_novel`（明快網文節奏）、`balanced`（中性均衡）、`plain_literary`（克制白描）、`visual_novel`（細膩視覺小說）、`custom`（自訂文風）。
- 新增 2 個女性向預設：
  - `jinjiang_portrait`（**晉江美型・魚骨細描**）：重視五官神態、髮絲、體態與衣料光影的女性向審美描寫，以魚骨寫法深化當下互動張力而不拖戲水時間軸，維持角色魅力與拉扯感。
  - `literary_sensual`（**東方細膩文學感**）：雲端給精緻的色彩、材質與句式節奏感（排除裝酷偽文青怪話）；**本地單槽模型自動降維成具體白描版本**，防止小模型寫出怪異修辭。

#### NSFW 文風預設（獨立 3 組 + `custom`）與 3 個獨立開關（`D3` 選項 1）
- 3 個預設：
  - `po18_intense`（**PO18 濃烈肉文**，NSFW 預設）：節奏緊湊、直白露骨、感官撞擊感與高潮張力拉滿。
  - `po18_sweet`（**PO18 甜蜜哄寵**）：邊哄邊愛、軟聲低語與濃情纏綿，保留完整前戲與實質高潮。
  - `po18_dark_tension`（**強佔拉扯・斯文敗類**）：強勢篤定掌控、克制與失控反差、佔有慾對白（仍嚴守角色性格不 OOC 與明確拒絕且退開即停底線）。
- 3 個獨立勾選開關（`StudioNsfwStyleOptions`）：
  - `explicit_lexicon: bool = True`（**直白色氣詞庫強化**）：注入繁體去醫學化精選感官與交合動詞／名詞錨點（`裹、絞、含、嘬、擠、嵌、剮蹭、撐、頂、撞、吮、吸嘬、顫抖、痙攣、緊致溫軟、濕漉漉、滾燙、軟白、臀瓣、肉壁、穴口、花穴、乳頭、淫水、精液`）。
  - `onomatopoeia: bool = True`（**擬聲詞自然融入**）：允許自然融入 `啪啪、噗嗤、咕唧、啾噗、滋滋、嗯啊、唔`，**嚴禁使用 `# / ##` Markdown 標題格式**。
  - `dirty_talk_and_inner: bool = False`（**色氣粗口與內心獨白**）：依角色性格在情動失控時帶出情慾粗口，並偶爾穿插簡短內心反差（不 OOC、不長篇大論）。

#### API 與前端
- 擴充 `GET /api/v1/studio/writing-style?mode=sfw|nsfw` 與 `PUT /api/v1/studio/writing-style?mode=sfw|nsfw`（省略 `mode` 預設為 `sfw`，完全相容舊呼叫端）。
- `StudioWritingStylePicker.vue`、`FusionStoryPage.vue`、`BranchingDramaPage.vue` 接收 `contentMode`：
  - `contentMode === 'normal'`：顯示 SFW 文風組（既有 4 + 新增 2 + `custom`），載入／儲存 `mode=sfw` 預設。
  - `contentMode === 'nsfw'`：自動切換為 NSFW 文風組（3 個 PO18 預設 + `custom`）＋ 3 個獨立勾選開關，載入／儲存 `mode=nsfw` 預設。

---

### 3.2 雲端 LLM vs 本地模型自動分層（無須玩家手動切換）

重用 `I-48` v2.1 已修復的 `MeteredChatModel` → `ScriptNormalizingChatModel` → `GatedChatModel` 透傳鏈路：

```python
model_tier = (
    "local"
    if (is_single_slot or (content_mode == "nsfw" and bool(getattr(nsfw_target, "local_friendly", False))))
    else "cloud"
)
```

| 維度 | `model_tier = "cloud"`（雲端大模型） | `model_tier = "local"`（本地單槽模型，如 `sc117`） |
|---|---|---|
| **Studio SFW** | 完整版美型肖像＋魚骨深化當下＋材質光影層次（`literary_sensual` 發揮完整修辭）＋防崩人設 | 精簡具體版（魚骨不水劇情＋關鍵視覺焦點＋去 AI 腔；自動關閉重度古典通感修辭） |
| **Studio NSFW** | 完整 PO18 版（五幕緊湊結構＋美型肖像＋魚骨感官深化＋所選詞庫／擬聲詞／粗口內心開關＋防崩人設） | 高密度精簡 PO18 版（五幕結構＋濃縮繁體動詞詞庫＋所選開關＋嚴打推拿說明書／報時／偽文青＋`STUDIO_NSFW_DEFAULT_SAMPLING`） |
| **Chat SFW `stage`** | 輕量美型與當下感官魚骨提示（`chat/stage_aesthetic_hint.txt`，2–3 行） | 同一精簡模板（token 開銷極低） |
| **Chat NSFW `stage`** | 升級版 `chat/nsfw_intimacy_stage.txt`（美型肖像＋魚骨深化＋完整繁體詞庫＋主動前戲與推進＋防崩人設） | 新增 `chat/nsfw_intimacy_stage_local.txt`（高密度精簡 PO18 詞庫＋主動推進＋嚴打推拿 AI 腔，保住 −61% 瘦身） |
| **Chat `messaging`** | SFW 100% 不變；NSFW 維持純文字無 `*...*` | 同左 |

---

### 3.3 聊天與故事起幕整合（`PF-19` 安全）

1. **新增 `src/kokoro_link/data/prompts/chat/stage_aesthetic_hint.txt`**（`important=True`, `player_editable=False`, `variables=()`）：
   - 僅在 `content_mode == "normal"` 且**非純文字 `messaging`**（即同場 `stage`）時，由 `dialogue.py` 的 `_render_response_format_instruction` 區段渲染（2–3 行精煉指引）：帶出女性向視覺美型焦點、以魚骨寫法深化當下觸感與光影（不水字數、不發明新設定／劇情、不油膩崩人設）。
   - SFW `messaging` 輸出 **100% 位元組不變**。
2. **新增 `src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage_local.txt`**（`important=True`, `player_editable=False`, `variables=()`）：
   - `intimacy.py::_intimacy_directive` 在 `content_mode == "nsfw"` 且非 `messaging` 時：
     - `ctx.rails.nsfw_local_friendly` 為真 → 載入 `chat/nsfw_intimacy_stage_local`（高密度精簡版）。
     - 否則（雲端／非 `local_friendly`）→ 載入升級後的 `chat/nsfw_intimacy_stage`（完整美型＋魚骨＋詞庫版）。
3. **故事起幕 `llm_scene_opener.py`**：
   - 於程式碼端附加 2 行輕量女性向美型／魚骨感官引導（不修改既有 `story/scene_opener.txt` 佔位符，維持 `PF-19` 安全）。

---

## 4. 明確非目標（Non-Goals）

- 不加入 SillyTavern `## Approved` / `### Pre-analysis` 思考鏈與正則隱藏。
- 不加入任何 Gemini Jailbreak 或無視年齡之條文（僅支援明確成年角色）。
- 不加入 `<Comments>` 評論區或 `<Theater>` 小劇場輸出。
- 不使用 `# / ##` 標題格式渲染擬聲詞。
- 不新增資料庫 migration（全部重用 `app_runtime_settings`）。
- 不變更 SFW `messaging` 聊天輸出與相關 `prompt_golden/` 快照。
- 不修改既有範本佔位符（`PF-19` 安全）。

---

## 5. `prompt_golden/` 與相容性影響

- **受影響快照**：因 `D2` 預設在 SFW `stage` 加入 2–3 行 `stage_aesthetic_hint`，且升級 `nsfw_intimacy_stage.txt` 並新增 `nsfw_intimacy_stage_local.txt`，實作時會同步重生並逐一檢視 **`stage` 與 `nsfw_*` 相關的 `prompt_golden/` 快照**。
- **零變動快照**：所有 **SFW `messaging`** 與 `normal` 8 幕創作範本（既有 4 預設）維持不變。
- **向後相容**：舊作品無 `nsfw_options`／`mode` 時正常反序列化；`GET/PUT /api/v1/studio/writing-style` 不帶 `mode` 參數預設讀寫 `sfw`；既有 `nsfw_target` 欄位完全相容。

---

## 6. 預計受影響檔案

| 層 | 檔案 |
|---|---|
| data（新範本） | `src/kokoro_link/data/prompts/chat/stage_aesthetic_hint.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage_local.txt` |
| data（升級） | `src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage.txt`、`src/kokoro_link/data/prompts/chat/nsfw_intimacy_messaging.txt`（微調去 AI 腔，純文字無 `*...*`）、`src/kokoro_link/data/prompts/fusion/nsfw_writer.txt`、`src/kokoro_link/data/prompts/fusion/nsfw_writer_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_narrate_addon.txt`、`src/kokoro_link/data/prompts/branching/nsfw_interact_addon.txt` |
| infrastructure | `src/kokoro_link/infrastructure/prompt/studio_writing_style.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/infrastructure/prompt/sections/intimacy.py`、`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`、`src/kokoro_link/infrastructure/story/llm_scene_opener.py` |
| application / api | `src/kokoro_link/application/services/studio_writing_style_store.py`、`src/kokoro_link/application/dto/studio_writing_style.py`、`src/kokoro_link/api/routes/studio_jobs.py`、`src/kokoro_link/application/services/fusion_story_service.py`、`src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/application/services/fusion_story_polisher.py`、`src/kokoro_link/application/services/branching_drama_service.py`、`src/kokoro_link/application/services/branching_drama_director.py`、`src/kokoro_link/application/services/branching_drama_polisher.py` |
| frontend / i18n | `frontend/src/utils/api/studioWritingStyle.ts`、`frontend/src/components/studio/StudioWritingStylePicker.vue`、`frontend/src/pages/FusionStoryPage.vue`、`frontend/src/pages/BranchingDramaPage.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| tests / docs | `tests/unit/test_chocolate_style_split_i50.py`（新）、`tests/unit/prompt_golden/`（僅 `stage` / `nsfw_*`）、`docs/atlas/domains/nsfw.md`、`docs/atlas/change-map.md`、`FORK_DELTA.md`（`F-42`）、`FEATURE_MANUAL.md` |

---

## 7. 測試計畫

- [ ] **SFW / NSFW 文風儲存隔離**：`studio_style:default:{uid}` 與 `studio_style:nsfw_default:{uid}` 互不覆蓋；舊 JSON 反序列化相容。
- [ ] **API `mode=sfw|nsfw`**：省略 `mode` 預設 `sfw`；`mode=nsfw` 讀寫獨立預設與 3 個布林開關。
- [ ] **雲端 vs 本地自動分層**：`literary_sensual` 與 `jinjiang_portrait` 在 `cloud` 渲染完整美型／修辭、在 `local` 自動降維；NSFW 3 預設 + 3 開關依 `tier` 正確組合且絕不出現 `# / ##` 擬聲詞標題。
- [ ] **Chat SFW `stage` vs `messaging`**：SFW `stage` 含 `stage_aesthetic_hint`；SFW `messaging` 位元組完全不變。
- [ ] **Chat NSFW `stage` 雙層分流**：`nsfw_local_friendly=True` 載入 `chat/nsfw_intimacy_stage_local`；否則載入 `chat/nsfw_intimacy_stage`；驗證 `prompt_template_catalog` 登錄與佔位符契約。
- [ ] **回歸與建置**：`prompt_golden/` 全過、`frontend npm run build` exit 0、`atlas_check.py` 0 error、`fork_delta_check.py` OK。

---

## 8. 實作順序清單

1. [ ] Owner 審閱並批准本設計文件
2. [ ] 新增 2 份外置範本（`chat/stage_aesthetic_hint.txt`、`chat/nsfw_intimacy_stage_local.txt`）並升級既有 NSFW 範本與 `registry.py`
3. [ ] 擴充 `studio_writing_style.py`（SFW 2 新預設 + NSFW 3 預設 + 3 開關 + `model_tier` 雙層渲染）與 `studio_writing_style_store.py` / DTO / API `mode=sfw|nsfw`
4. [ ] 接通創作專區 `FusionStory` 與 `BranchingDrama` 之 `model_tier`（重用 `is_single_slot` / `local_friendly`）與獨立 SFW/NSFW 文風快照
5. [ ] 接通 Chat `dialogue.py`（SFW `stage`）、`intimacy.py`（NSFW `stage` 雲端／本地分流）與 `llm_scene_opener.py`
6. [ ] 更新前端 `StudioWritingStylePicker.vue`、`FusionStoryPage.vue`、`BranchingDramaPage.vue` 與三語 i18n
7. [ ] 補齊單元測試、檢視並重生 `stage` / `nsfw_*` `prompt_golden/`、更新 Atlas / `FORK_DELTA.md` / `FEATURE_MANUAL.md`
8. [ ] 依序驗證、commit / push、Coolify 部署與線上驗證
