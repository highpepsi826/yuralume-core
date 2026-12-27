# 聊中互動社群貼文卡片設計參考（`I-55`）

- **Status:** Implemented & Verified（commit `41eda61`，`F-48`，§9 `Q1`–`Q4` 全採用 **A**；待正式部署驗證）
- **Author:** Antigravity（2026-12-27）
- **Backlog ID:** `I-55`
- **來源參考：** [`xfish987/mios-room`](https://github.com/xfish987/mios-room)（`CommunityIntent.kt`、`CommunityNote.kt`、`CommunityNoteUi.kt`）
- **DB Migration:** **Phase 1 零 DB migration**（重用既有 `app_runtime_settings` KV 與 `Message.attachments_json`）
- **相關文件：** `docs/atlas/invariants.md` §A／§G、`docs/atlas/change-map.md` #2／#9、`FEATURE_MANUAL.md`

---

## §1 背景與問題（Problem Statement）

Yuralume 目前已有 **LumeGram（動態牆，`feed_posts`）**——讓角色自己發貼文與回覆留言——以及 RSS 外部新聞（`world_event`）。但日常陪伴聊天中還缺少一個很有新鮮感的互動橋樑：**「角色順手轉發一篇模擬社群／小紅書風格趣帖，兩人一起在留言區吃瓜、玩家也能親自回覆虛構網友並讓話題回流主聊天」**。

參考 `mios-room` 的設計優點與須調整處：
- **可借鏡**：輕量三分類意圖路由（`CHAT` / `CHAT_AND_POST` / `POST`）、結構化貼文卡片（作者、標題、封面短句、正文、地點、標籤、多層評論）、樓中樓網友接話、以及將討論摘要回流主聊天脈絡。
- **必須調整以符合 Yuralume 紅線**：
  - 不可照抄 `mios-room` 的關鍵字 regex 作為主邏輯——Yuralume 設計紅線規定**語意判斷走 LLM，不寫關鍵字補丁**。
  - 必須遵守 `stable_prefix` 快取邊界、24/24 `prompt_golden/` 不變、以及虛構網友言論**不可污染角色真實記憶**（尤其 `I-51` 硬事實守衛）。
  - 須考慮異世界／奇幻角色（依 `world_awareness_enabled` 調整世界觀語氣，避免強塞現代小紅書）。

---

## §2 目標範圍與明確非目標（Scope & Explicit Non-Goals）

### In Scope（Phase 1，零 DB migration）

1. **角色級啟用開關（opt-in）**：於角色設定頁提供「聊中社群趣帖互動」開關（預設關閉或依 `Q1` 決定），不干擾不想要此玩法的角色。
2. **輕量意圖分流（`CommunityIntentRouter`）**：
   - 新增 `feature_key = "community_note_intent"`（歸入 `light_observers`）。
   - 僅在該角色已啟用且非 NSFW 且非 `is_single_slot` 本地模式時執行（單槽／想省呼叫時仍可由玩家從 `⋯` 選單手動觸發「找一篇趣帖一起聊」）。
   - 輸出單一標籤：`CHAT`（預設／含糊時退回）／`CHAT_AND_POST`（自然聊一句＋附卡）／`POST`（明確討原帖／換一篇）。
3. **結構化貼文生成與持久化（零 migration）**：
   - 於 volatile 區段注入 `community_note_directive` 指令（不影響 `stable_prefix`；未觸發時輸出空字串，24/24 `prompt_golden/` 位元組不變）。
   - 模型在回覆末尾輸出 `<share_note>{...}</share_note>`，後端於儲存與回傳前**剝離原始標籤**、嚴格驗證 JSON 欄位（缺作者／標題／正文則忽略不顯示破圖）、寫入 `app_runtime_settings` KV `community_notes:{character_id}`（滾動上限 30 篇，見 §4.2）。
   - 以既有 `MessageAttachment(kind="community_note", url="/api/v1/characters/{cid}/community-notes/{note_id}", mime_type="application/json", caption=title)` 附掛於訊息的 `attachments_json`（零 DB migration、自動跨重整保留）。
4. **互動樓中樓回覆網友**：
   - 玩家點開貼文卡片，可對任一樓層或原 PO 留言回覆；呼叫 `POST /api/v1/characters/{cid}/community-notes/{note_id}/replies`。
   - 透過 `feature_key = "community_note_reply"` 讓 AI 以**被點名網友／原 PO 本人口吻**接話一則，同步存回 KV。
5. **討論摘要回流主聊天**：
   - 主聊天下一輪組裝時，若近期訊息帶有 `community_note` 附件且玩家曾在卡片內回覆過，於 volatile 區附上精簡摘要（上限 500 字，標註「這是先前轉發的虛構社群貼文與留言紀錄，非真實事件」）。
6. **外部通道純文字優雅降級**：
   - `messaging_dispatcher.py` 送往 Telegram／WhatsApp／LINE／Discord 時，將 `community_note` 轉為乾淨的純文字摘要（標題＋作者＋正文節錄＋精選評論），絕不外露 `<share_note>` JSON 標籤。
7. **網頁前端 UI**：
   - `CommunityNoteCard.vue`（仿社群筆記縮略卡：封面短句、標題、作者、地點、標籤、留言數）＋點擊展開的樓中樓抽屜／彈窗（可回覆網友）。
   - `ChatBubble.vue` 的 `otherAttachments` 過濾掉 `kind === 'community_note'`，改渲染 `<CommunityNoteCard>`。

### Explicit Non-Goals

- **不**與 `LumeGram`（`feed_posts`）混表或讓虛構網友出現在角色公開動態牆。
- **不**在 NSFW 模式下自動觸發社群趣帖（避免打斷親密氛圍）。
- **不**自動產生貼文配圖（Phase 1 純文字美型排版封面短句；配圖屬未來可選擴充）。
- **不**在 `post_turn` 將虛構原 PO／網友的話抽取為角色記憶事實。

---

## §3 不可違反的不變式（Hard Invariants）

1. **Prefix Cache 與 Golden 穩定性**：
   - `community_note_directive` 與討論回流摘要皆位於 `presence_frame` 之後（volatile 區）。
   - 未啟用或未觸發時輸出為空字串，既有 **24/24 `prompt_golden/` 快照逐位元組不變**。
2. **記憶純淨與防幻覺**：
   - 貼文內容與樓中樓留言屬於「聊天室裡看到的虛構娛樂素材」，**不寫入 `memory_items`**；回流主聊天時明確加上 `【虛構社群貼文素材，非角色或玩家經歷】` 標記，搭配 `I-51` 的 `hard_fact` 證據守衛防止誤記。
3. **NSFW 與內容邊界**：
   - `content_mode == "nsfw"` 時自動跳過意圖分類與自動出卡。
   - 每則 KV 貼文記錄寫入時 `content_mode`，讀取端驗證角色擁有權與 `content_tolerance`。
4. **紅線：語意判斷走 LLM**：
   - 禁止用關鍵字正則決定是否發帖；若分類 LLM 逾時或回傳無效值，一律 fail-safe 回退 `CHAT`。
5. **單槽本地模型友善（`I-49`）**：
   - `is_single_slot=True` 時預設跳過自動意圖分類（避免每輪多打一次 LLM）；玩家仍可透過聊天室 `⋯` 選單的「分享一篇趣帖」手動強制觸發一次（零額外分類呼叫）。
6. **時間與安全**：
   - 寫入時間統一用 `ClockPort` UTC ISO。
   - 貼文與留言一律以純文字渲染（無 `v-html`），嚴防 XSS。

---

## §4 架構設計

### 4.1 意圖分流（`CommunityIntentRouter`）

- 新增 `src/kokoro_link/application/services/community_note_service.py`。
- 輸入：最近 10 則已完成對話（每則截斷至 400 字）。
- `feature_key = "community_note_intent"`（`light_observers` 群組），`max_tokens=16`、`temperature=0.0`，逾時 `4s` 失敗即回 `CHAT`。
- 角色 `world_awareness_enabled=False`（異世界／奇幻角色）時，指示生成器改以該角色世界觀內的「城鎮佈告欄／酒館傳聞／商會手記／論壇捲軸」語境創作（依 `Q3`）。

### 4.2 KV 儲存結構（`community_note_store.py`，零 migration）

- 鍵：`community_notes:{character_id}`（`app_runtime_settings`），單角色滾動保留最新 **30 篇**（超過依 `created_at` 淘汰最舊，避免 KV 膨脹）。
- 角色開關鍵：`community_note_settings:{character_id}` → `{"enabled": bool, "style": "modern_social" | "world_adapted"}`。
- 單篇結構：
  ```json
  {
    "id": "cn_...",
    "author": "虛構暱稱",
    "title": "具體標題",
    "cover": "封面短句",
    "body": "正文（<= 800 字）",
    "location": "城市／地點",
    "tags": ["話題1", "話題2"],
    "shares": 12,
    "content_mode": "normal",
    "created_at": "2026-12-27T...",
    "comments": [
      {
        "id": "c1",
        "author": "網友A",
        "text": "評論",
        "likes": 3,
        "responses": [{"id": "c1r1", "author": "網友B", "text": "接話", "likes": 1}]
      }
    ],
    "player_replies": [
      {"id": "r1", "floor_id": "c1", "author": "玩家稱呼", "to": "網友A", "text": "...", "is_player": true, "created_at": "..."}
    ]
  }
  ```

### 4.3 標籤解析與外部通道降級

- `parse_and_strip_share_note(raw_text: str) -> tuple[str, CommunityNote | None]`：
  - 安全抽取 `<share_note>...</share_note>`，並剝離標籤讓聊天泡泡文字保持乾淨。
  - 若 JSON 壞掉或缺少必填 `author` / `title` / `body`，只剝離標籤並記 warning，不讓原始 JSON 炸到前端。
- 串流處理：偵測到 `<share_note>` 開頭時，前端串流顯示先暫停吐出標籤之後的原始 JSON，待回合結束完成解析即渲染漂亮卡片。
- `messaging_dispatcher.py`：若回覆帶 `community_note` 附件，於純文字訊息末尾附加精簡排版區塊（標題、作者、正文前 300 字與前 2 則留言）。

### 4.4 API 端點

| Method | Path | 說明 |
|---|---|---|
| `GET` | `/api/v1/characters/{character_id}/community-notes/settings` | 讀取角色開關設定 |
| `PUT` | `/api/v1/characters/{character_id}/community-notes/settings` | 更新開關與風格 |
| `GET` | `/api/v1/characters/{character_id}/community-notes/{note_id}` | 取得單篇貼文完整內容與樓中樓 |
| `POST` | `/api/v1/characters/{character_id}/community-notes/{note_id}/replies` | 玩家回覆指定樓層，觸發 AI 以該網友／原 PO 接話 1 則 |

所有端點皆透過 `ensure_character_id_owned_by_user` 驗證角色擁有權。

### 4.5 前端元件

- `frontend/src/utils/api/communityNotes.ts`
- `frontend/src/components/CommunityNoteCard.vue`（縮略卡片 + 展開樓中樓 Modal/Drawer + 回覆輸入框）
- 修改 `ChatBubble.vue`：將 `attachments.filter(a => a.kind === 'community_note')` 從 `otherAttachments` 分流，改繪製 `<CommunityNoteCard>`。
- 修改 `ChatPanel.vue`：`⋯` 選單加入「分享一篇趣帖」（手動觸發 `force_community_note: true`）。
- 修改 `CharacterSettingsSection.vue`：新增開關設定列。
- 同步更新 `zh-TW` / `en-US` / `ja-JP` i18n。

---

## §5 受影響檔案總表

| 類型 | 檔案 |
|---|---|
| 新增 | `src/kokoro_link/application/services/community_note_store.py` |
| 新增 | `src/kokoro_link/application/services/community_note_service.py` |
| 新增 | `src/kokoro_link/api/routes/community_notes.py` |
| 新增 | `src/kokoro_link/data/prompts/chat/community_note_directive.txt`、`src/kokoro_link/data/prompts/chat/community_note_reply.txt` |
| 修改 | `src/kokoro_link/application/services/feature_keys.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/infrastructure/prompt/sections/{order,context,dialogue}.py`、`src/kokoro_link/infrastructure/prompt/default.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/application/services/messaging_dispatcher.py`、`src/kokoro_link/api/app.py` |
| 新增前端 | `frontend/src/utils/api/communityNotes.ts`、`frontend/src/components/CommunityNoteCard.vue` |
| 修改前端 | `frontend/src/components/ChatBubble.vue`、`frontend/src/components/ChatPanel.vue`、`frontend/src/components/CharacterSettingsSection.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| 新增測試 | `tests/unit/test_community_notes_i55.py` |

---

## §6 測試案例

1. 意圖分類：`CHAT` / `CHAT_AND_POST` / `POST` 與逾時／異常 fail-safe 回退 `CHAT`；`nsfw` 與 `is_single_slot` 自動跳過。
2. `<share_note>` 標籤解析：合法 JSON 正確剝離標籤並產生附件；損壞 JSON 安全剝離不外露原始文字。
3. 零影響保證：功能關閉或未觸發時，`prompt_golden/` 24/24 位元組一致。
4. 樓中樓 API 擁有權驗證與網友接話持久化（含淘汰上限 30 篇）。
5. 討論回流主聊天摘要上限 500 字並標明「虛構社群貼文素材」。
6. Telegram 純文字降級不含 `<share_note>` 標籤。

---

## §7 實作清單（核准後執行）

- [ ] Owner 確認 §8 `Q1`–`Q4`
- [ ] Phase 1A：KV 儲存、Prompt 模板與 `CommunityIntentRouter` / `parse_and_strip_share_note`
- [ ] Phase 1B：`chat_service.py`、`messaging_dispatcher.py` 與 REST API 路由
- [ ] Phase 1C：`CommunityNoteCard.vue`、`ChatBubble.vue`、`ChatPanel.vue`、`CharacterSettingsSection.vue`、三語系 i18n
- [ ] 單元測試、`prompt_golden/`、`npm run build`、`atlas-check`、`fork-delta-check`
- [ ] 部署驗證並更新 `FORK_DELTA.md`、`FEATURE_MANUAL.md`、`docs/atlas/`

---

## §8 待確認設計決策（`Q1`–`Q4`）

- **`Q1`（預設開啟狀態）**
  - **A（建議）**：角色級 opt-in，預設**關閉**；玩家在角色設定開啟後才啟用自動意圖判斷，或隨時從聊天室 `⋯` 選單手動觸發「分享一篇趣帖」。
  - **B**：現代角色預設開啟，異世界角色預設關閉。

- **`Q2`（觸發方式）**
  - **A（建議）**：同時支援「輕量 LLM 自動意圖分流（僅雲端／多槽非 NSFW）」＋「`⋯` 選單手動觸發按鈕（單槽本地也可用，零額外分類呼叫）」。
  - **B**：只做手動觸發按鈕（零每輪分類額外延遲與 token 成本）。

- **`Q3`（異世界／奇幻角色風格適配）**
  - **A（建議）**：自動讀取角色既有 `world_awareness_enabled` 旗標——`True` 用現代社群／小紅書風格，`False` 改生成符合該角色世界觀的「城鎮佈告欄／酒館傳聞／手記」。
  - **B**：統一用現代社群／小紅書風格。

- **`Q4`（單篇貼文討論回流與記憶邊界）**
  - **A（建議）**：只在下一輪 volatile 區附上精簡討論摘要（<= 500 字，標註虛構素材），**不**主動寫入 `memory_items`。
  - **B**：允許角色覺得特別有趣時，由玩家手動用 `I-51` 的 ★ 按鈕決定是否收藏。
