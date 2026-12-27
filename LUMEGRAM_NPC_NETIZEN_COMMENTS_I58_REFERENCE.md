# LumeGram AI 路人網民留言與樓中樓互動設計參考（`I-58`）

- **Status:** Implemented & Verified（commit `1a2bb90`，`F-47`，§8 `Q1`–`Q4` 全採用 **A**；待正式部署驗證）
- **Author:** Antigravity（2026-12-27）
- **Backlog ID:** `I-58`
- **DB Migration:** **Phase 1 零 DB migration**（重用既有 `app_runtime_settings` KV 表）
- **相關文件：** `docs/atlas/change-map.md` #8、`docs/atlas/invariants.md` §A／§D、`IN_CHAT_COMMUNITY_NOTE_I55_REFERENCE.md`（`I-55`）、`FEATURE_MANUAL.md`

---

## §1 背景、問題與與 `I-55` 的明確分工

目前 Yuralume 的 LumeGram 動態牆（`feed_posts`）僅有角色發文、玩家按讚留言與角色回覆玩家，缺乏「有人在動態底下熱鬧圍觀、起鬨、誇獎」的真實社群感。

與 **`I-55`** 的分工（owner 已拍板兩者都要）：

| 維度 | `I-55`（聊中互動社群貼文卡片） | `I-58`（LumeGram AI 路人網民留言） |
|---|---|---|
| **場域** | 聊天室氣泡內的互動卡片 | LumeGram 動態牆（`FeedCard.vue`） |
| **發帖者** | 虛構第三方路人（角色轉發跟你吃瓜） | **角色自己發的動態（`FeedPost`）** |
| **互動方式** | 兩人在聊天裡一起看帖、回覆路人並回流聊天 | 玩家瀏覽角色動態時看到路人圍觀留言，也能直接下場回覆路人 |

### 已查證的關鍵架構陷阱（必須隔離）

- `src/kokoro_link/application/services/feed_comment_reply_service.py`（lines 1–50）會將 `feed_comments` 表中每一則 `author_id != character.id` 的列都視為**玩家未回覆留言**，不僅會觸發角色回覆排程、還會將其寫入 `memory_items`（`PLAYER_KNOWLEDGE_SHARED`）。
- 若把 AI 路人留言混寫進 `feed_comments`，會立刻造成：(1) 角色誤把路人當玩家並產生大量無謂回覆迴圈，(2) 虛構網民言論嚴重污染長期記憶與關係熱度。
- **解法**：Phase 1 將 AI 路人留言獨立存於零 migration KV（`feed_netizens:{character_id}`，以 `post_id` 索引），完全不碰 `feed_comments`、`FeedCommentReplyService` 與 `FeedReactionMemorializer`。

---

## §2 目標範圍與明確非目標（Scope & Explicit Non-Goals）

### In Scope（Phase 1，零 DB migration）

1. **獨立 KV 儲存（`feed_netizen_store.py`）**：
   - 角色設定鍵：`feed_netizen_settings:{character_id}` → `{"enabled": bool}`。
   - 留言內容鍵：`feed_netizens:{character_id}` → 以 `post_id` 索引的字典，單角色滾動保留最新 **40 篇**貼文的路人留言（超過自動淘汰最舊）。
   - 每篇動態生成 **2–4 則**口吻各異的路人／熟人留言，每則可附 0–1 則角色自己的簡短互動回覆（視 `Q3`），以及玩家與路人的後續樓中樓回覆。
2. **生成與互動服務（`feed_netizen_service.py`）**：
   - 新增 `feature_key = "feed_netizen_comments"`（歸入 `light_observers`）：輸入公開動態本文、`kind` 與角色公開名／簡短人設標籤，批次產出結構化路人留言 JSON。
   - 新增 `feature_key = "feed_netizen_reply"`（歸入 `light_observers`）：玩家回覆特定路人留言時，以**該路人原本的暱稱與口吻**接話 1 則並存回 KV。
   - 觸發時機（視 `Q1`）：自架非計量環境新貼文發佈後可在背景 `P4_BACKGROUND_MAINTENANCE` 非同步產生（fail-soft，絕不阻塞發文）；同時支援「召喚網友圍觀」按鈕對舊貼文或雲端／單槽環境按需生成（冪等，已生成過則直接回傳）。
3. **世界觀自動適配（依 `Q4`）**：
   - 讀取角色 `world_awareness_enabled`：`True` → 現代 IG／社群路人與粉絲；`False` → 符合角色世界觀的城鎮鄰居、酒館常客、公會同伴或同行熟人。
4. **REST API 端點**：
   - `GET/PUT /api/v1/characters/{character_id}/feed/netizen-settings`
   - `GET /api/v1/feed/posts/{post_id}/netizen-comments`
   - `POST /api/v1/feed/posts/{post_id}/netizen-comments/generate`（冪等手動／延遲觸發，`force=true` 可重骰）
   - `POST /api/v1/feed/posts/{post_id}/netizen-comments/{comment_id}/replies`（玩家回覆路人 → AI 接話 1 則）
   - 全部複用 `_ensure_post_owner_or_404` / `ensure_owned_character_id` 驗證擁有權。
5. **前端 UI（`FeedNetizenComments.vue`）**：
   - 掛載於 `FeedCard.vue` 內，與真實玩家／角色留言區以視覺樣式清楚區隔（淡色標籤標註「圍觀留言」／「網友」）。
   - 每則路人留言附「回覆」輸入按鈕；未生成時提供「召喚網友圍觀」輕量觸發鈕（僅在角色開啟此功能時顯示）。
   - 角色設定頁加入開關；同步補齊 `zh-TW` / `en-US` / `ja-JP` i18n。

### Explicit Non-Goals

- **不**把路人留言寫入 `feed_comments` 表，也**不**更動 `FeedPost.reaction_summary.comments` 計數（維持真實互動統計純淨）。
- **不**把路人留言寫入 `memory_items`，也**不**計入 `InteractionStrengthCalculator` 關係熱度。
- **不**在背景自動對雲端按次計費帳號消耗點數（遵守 `FEATURE_MANUAL.md`「無玩家操作不扣雲端點數」紅線）。
- **不**將 `audience=private` 記憶、聊天歷史或 NSFW 原文送進路人留言生成器。

---

## §3 不可違反的不變式（Hard Invariants）

1. **零隱私外洩**：
   - `feed_netizen_comments` 與 `feed_netizen_reply` 的輸入嚴格限定為**公開貼文本文**（`FeedPost.content_text`）、貼文分類（`FeedPost.kind`）、角色公開名稱與簡短公開個性標籤（不含私密記憶、聊天紀錄、玩家私密資料或任何 NSFW 內容）。
2. **背景資源槽與零未授權扣點（`I-49` / `FEATURE_MANUAL.md`）**：
   - 背景自動生成僅於非計量自架環境且非雲端 action-billed tier 執行，並掛 `P4_BACKGROUND_MAINTENANCE` 範圍（尊重單槽本地忙碌退讓）；若該角色當前處於 NSFW 或單槽忙線，靜默跳過由玩家日後按需觸發。
3. **記憶與回覆迴圈隔離**：
   - 絕不呼叫 `FeedCommentService.add`；所有 AI 路人資料僅存於 `feed_netizens:{character_id}`。
4. **安全與時間紀律**：
   - 嚴格純文字渲染（禁止 `v-html`），防止模型輸出造成 XSS。
   - 所有時間戳使用 `ClockPort` UTC ISO。

---

## §4 資料結構與 Prompt 模板

### 4.1 KV 資料結構（`feed_netizens:{character_id}`）

```json
{
  "posts": {
    "post_uuid": {
      "generated_at": "2026-12-27T10:00:00+00:00",
      "world_mode": "modern",
      "comments": [
        {
          "id": "nc_1",
          "author": "夜貓子阿林",
          "handle_hint": "愛喝咖啡的設計師",
          "text": "這張光線也太絕了吧！",
          "likes": 14,
          "character_reply": "謝啦，剛好看完雨景隨手拍的。",
          "replies": [
            {
              "id": "nr_1",
              "author": "玩家稱呼",
              "is_player": true,
              "to": "夜貓子阿林",
              "text": "其實他今天拍了十幾張才挑出來",
              "created_at": "2026-12-27T10:05:00+00:00"
            },
            {
              "id": "nr_2",
              "author": "夜貓子阿林",
              "is_player": false,
              "to": "玩家稱呼",
              "text": "哈哈原來有幕後花絮，難怪構圖這麼穩！",
              "created_at": "2026-12-27T10:05:03+00:00"
            }
          ]
        }
      ]
    }
  }
}
```

### 4.2 Prompt 模板

- `src/kokoro_link/data/prompts/feed/netizen_comments.txt`：要求產生 2–4 則自然口語、長度有短有長、口吻互異（不可全員同一個誇誇機器人腔）的留言；若啟用 `character_reply`（`Q3=A`），最多對其中 1 則附一句符合角色 `speaking_style` 的簡短回覆。輸出嚴格 JSON。
- `src/kokoro_link/data/prompts/feed/netizen_reply.txt`：只扮演被點名的那位路人／熟人，結合原動態與該樓對話，自然接一句話（純文字，禁系統腔）。

---

## §5 受影響檔案總表

| 類型 | 檔案 |
|---|---|
| 新增 | `src/kokoro_link/application/services/feed_netizen_store.py` |
| 新增 | `src/kokoro_link/application/services/feed_netizen_service.py` |
| 新增 | `src/kokoro_link/data/prompts/feed/netizen_comments.txt`、`src/kokoro_link/data/prompts/feed/netizen_reply.txt` |
| 修改 | `src/kokoro_link/application/services/feature_keys.py`、`src/kokoro_link/infrastructure/prompts/registry.py`、`src/kokoro_link/application/services/feed_composer_service.py`（可選 fail-soft hook）、`src/kokoro_link/api/routes/feed.py`、`src/kokoro_link/bootstrap/container.py` |
| 新增前端 | `frontend/src/utils/api/feedNetizens.ts`、`frontend/src/components/FeedNetizenComments.vue` |
| 修改前端 | `frontend/src/components/FeedCard.vue`、`frontend/src/components/CharacterSettingsSection.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| 新增測試 | `tests/unit/test_feed_netizen_comments_i58.py` |

---

## §6 測試案例

1. 隔離驗證：生成路人留言與玩家回覆路人後，`feed_comments` 列數、`FeedPost.reactions.comments` 與 `memory_items` 均完全不變。
2. 零隱私外洩：傳入 `FeedNetizenService` 的 prompt 不包含任何私密記憶、聊天歷史或 NSFW 欄位。
3. 世界觀適配：`world_awareness_enabled=False` 時切換至異世界熟人／城鎮佈告欄語境。
4. 滾動上限：超過 40 篇貼文時自動淘汰最舊資料。
5. 冪等與權限：重複呼叫 `/generate`（`force=false`）回傳既有留言；跨使用者存取回 `404`。
6. 雲端防偷扣點：雲端計費模式不會在背景自動產生路人留言。

---

## §7 實作清單（核准後執行）

- [ ] Owner 確認 §8 `Q1`–`Q4`
- [ ] Phase 1A：`feed_netizen_store.py`、`feed_netizen_service.py` 與 2 份 prompt 模板
- [ ] Phase 1B：API 端點、`FeedComposerService` 可選 fail-soft hook 與容器接線
- [ ] Phase 1C：`FeedNetizenComments.vue`、`FeedCard.vue`、`CharacterSettingsSection.vue` 與三語系 i18n
- [ ] 單元測試、`npm run build`、`atlas-check`、`fork-delta-check`
- [ ] 部署驗證並更新 `FORK_DELTA.md`、`FEATURE_MANUAL.md`、`docs/atlas/`

---

## §8 待確認設計決策（`Q1`–`Q4`）

- **`Q1`（觸發時機）**
  - **A（建議）**：自架非計量環境新貼文發佈後於背景 `P4` 自動生成（fail-soft，不擋發文、單槽忙線跳過），舊貼文或雲端環境則提供「召喚網友圍觀」按鈕按需生成。
  - **B**：全部改為玩家點開 LumeGram／按按鈕時才延遲生成（零背景算力消耗）。

- **`Q2`（預設開啟狀態）**
  - **A（建議）**：角色級 opt-in，預設關閉（避免不想被打擾的角色自動多長出一排路人留言）。
  - **B**：所有角色預設開啟。

- **`Q3`（角色本人是否會回 1 則路人留言）**
  - **A（建議）**：允許在生成的該批留言中，附帶 **0–1 則角色自己對路人的簡短回覆**，讓動態牆更有真實人味（不干擾真實玩家留言區）。
  - **B**：純路人圍觀留言，角色只回覆玩家。

- **`Q4`（異世界／奇幻角色適配）**
  - **A（建議）**：依 `world_awareness_enabled` 自動切換——現代角為 IG／社群路人與粉絲；異世界角為城鎮熟人、酒館常客或公會同伴。
  - **B**：統一使用現代社群路人語氣。
