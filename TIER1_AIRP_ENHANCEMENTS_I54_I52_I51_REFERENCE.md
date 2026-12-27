# Tier 1 AIRP 強化設計參考（`I-54` / `I-52` / `I-51`）

- **Status:** Implemented & Verified（commits `85adbf5`, `deef864`, `8515475`；locked `Q1`–`Q5` = all `A`；pending doc commit + Coolify 4-role deployment）
- **Author:** Antigravity（2026-12-26）
- **Backlog IDs:** `I-54`（Track A）、`I-52`（Track B）、`I-51`（Track C）
- **DB Migration:** **Phase 1 三軌全部零 DB migration**（沿用 `alembic_version = r3l4ev0l10066` 與既有 `app_runtime_settings` KV 表；`I-51` Phase 2 的 `pg_trgm`／`is_pinned` 僅作未來預留）
- **來源參考：** [`xfish987/mios-room`](https://github.com/xfish987/mios-room)（2026-12-26 原始碼盤點與風險評估）

---

## §1 背景與問題（Problem Statement）

2026-12-26 完成 `mios-room` 與 Yuralume 的架構風險評估後，確認 `I-53`（末輪 Swipe 多版本）因與 `post_turn` 17 步副作用、外部通道同步及 Durable Chat 冪等契約衝突，不適合直接塞進主陪伴聊天；真正低風險、高報酬且零 schema 破壞的第一梯隊應為 **`I-54` → `I-52` → `I-51`**。

已查證的程式碼基線（2026-12-26）：

1. **Track A（`I-54`：跨模型參數護欄、SSE 容錯與創作專區可選防截斷續寫）**
   - `src/kokoro_link/infrastructure/llm/anthropic.py::AnthropicChatModel._build_payload`（lines 254–262）：未開 extended thinking 時，若 `SamplingOverrides` 同時帶有 `temperature` 與 `top_p`，會**同時送出兩者**（Claude 4.x 系列會直接回 `400`），且未將 `temperature` 夾限至 `[0.0, 1.0]`；若遇到固定採樣的新模型（如 Opus 4.7/4.8）也無訊號驅動退回。
   - `src/kokoro_link/infrastructure/llm/openai_compatible.py::_iter_openai_stream`（lines 2125–2139）：遇到 SSE 頂層含 `error` 欄位時，會因缺少 `choices` 而觸發 `KeyError -> continue` **靜默吞掉錯誤**，無法區分中繼站健康 chunk 的 `"error": null` 與真正的可重試過載錯誤（`overloaded` / `capacity_saturated` / `server_error` / `service_unavailable` / `rate_limit`）。
   - **既有優點須保留**：`OpenAICompatibleChatModel` 已經實作訊號驅動的 `_LearnedQuirks` 與 `_max_tokens_param` 自學習（遇 `400` 自動切 `max_completion_tokens`、丟棄不支援參數、合併 system role），絕不能用硬編碼模型名稱前綴表覆蓋。
   - 創作專區長篇寫手（`fusion_story_writer.py`、`branching_drama_director.py`）目前沒有對 `finish_reason="length"`／`stop_reason="max_tokens"` 或未閉合區塊的可選自動續寫保護。

2. **Track B（`I-52`：角色級作者註與玩家輕量回覆偏好開關）**
   - 現有 Prompt Studio（`F-01`）面向管理員／進階模板覆寫。玩家在日常聊天或同場互動中若只想臨時調整手感（例如「這幾輪多說話少旁白」「回覆短一點」「不搶話」「加強主動性」「先聽我說」「男角色近景強化」），缺少一鍵開關與簡短的角色級「作者註（Author's Note）」。

3. **Track C（`I-51`：記憶檢索與事實可靠性升級，Phase 1 零 Migration）**
   - `src/kokoro_link/application/services/chat_service.py::_embed_query`（lines 6788–6796）：呼叫 `self._embedder.embed(query_text)` 時沒有 `asyncio.wait_for` 逾時護欄，也無短時查詢向量快取。
   - `chat_service.py::_select_memories`（lines 5077–5146）與 `src/kokoro_link/infrastructure/memory/ranker.py`：Embedder 失敗／逾時會直接退化為純 `salience + recency`，完全缺少中文詞法通道；面對精確專有名詞、暗號、數字或忌口名詞容易漏召回。
   - `post_turn`（`src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`）：尚未對高風險硬事實（密碼／數字／過敏／明確禁忌）做原文逐字證據校驗，也未明分 `statement`（人物自述）與客觀 `event`。
   - 玩家目前無法直接從對話氣泡手動「收藏摘錄並釘選」重要回憶片段。

---

## §2 目標範圍與明確非目標（Scope & Explicit Non-Goals）

### In Scope（Phase 1，三軌皆零 DB migration、可獨立上線）

- **Track A（`I-54`）**：`AnthropicChatModel` 單一採樣器夾限與 400 訊號退回、`OpenAICompatibleChatModel` SSE 錯誤解析與首字前過載單次重試、創作專區雲端／多槽可選防截斷自動續寫。
- **Track B（`I-52`）**：零 migration KV 儲存（`char_reply_style:{character_id}`）、`SECTION_ORDER` volatile 區注入、GET/PUT API、角色設定頁與聊天室「⋯」快捷面板 UI、三語系 i18n。
- **Track C（`I-51` Phase 1）**：`_embed_query` 逾時護欄＋短時 LRU 快取、中文 2-gram TF-IDF＋同義詞群＋RRF 混合排序（限縮 PG 索引視窗，零全表掃描）、`hard_fact` 原文逐字證據校驗、零 migration 玩家手動摘錄收藏釘選（嚴守 NSFW 隔離）。

### Explicit Non-Goals（明確不做）

- **不**用硬編碼模型名稱前綴表取代 `OpenAICompatibleChatModel._LearnedQuirks` 訊號驅動自學習。
- **不**在一般聊天回合或單槽本地模型（`is_single_slot=True`）啟用自動續寫。
- **不**為了詞法搜尋呼叫 `list_all_for_character` 把整張 `memory_items` 表撈回 Python。
- **不**對普通歸納式情節記憶（非 `hard_fact`）套用硬性逐字子字串拒絕，避免誤殺自然摘要記憶。
- **不**允許 `content_mode="nsfw"` 的收藏摘錄出現在 NORMAL／frontier 模型的 prompt 中（`docs/atlas/invariants.md` §A HARD）。
- **不**在本案實作 `I-53`（Swipe）、`I-57`（獨立小說式 AIRP 模式）、或任何 SillyTavern/Tavern Helper JS/EJS 執行環境。

---

## §3 不可違反的不變式與資料邊界（Invariants & Immutable-Data Rules）

1. **Prefix Cache 與 Prompt Golden 穩定性**：
   - `I-52` 新增的 section 必須位於 `PREFIX_BOUNDARY_SECTION = "presence_frame"` 之後（`latest_user_message` 與 `character_voice_anchor` 之間），絕不污染 `stable_prefix`。
   - 當 `I-52` 設定為空、且無 `pinned_excerpts` 時，渲染結果必須為空陣列，既有 **24/24 `prompt_golden/` 快照須維持逐位元組不變**。
2. **NSFW Fail-Closed 資料流（`invariants.md` §A HARD）**：
   - `content_mode` 是寫入時事實，絕不由文字關鍵字推斷。
   - 手動收藏摘錄（`pinned_excerpts`）必須複製來源 `Message.content_mode`；當本輪 `routing_content_tolerance != COMMUNITY`（即 NORMAL／frontier 路徑）時，嚴格過濾所有 `content_mode == "nsfw"` 的摘錄。
   - 嚴禁將 NSFW 原文寫入任何會送往 frontier 模型的欄位或診斷日誌。
3. **單槽本地排程透傳（`I-49`、`invariants.md` §D）**：
   - 保留 `MeteredChatModel` → `ScriptNormalizingChatModel` → `GatedChatModel` → adapter 完整透傳鏈。
   - Track A 的重試／續寫不可造成同池雙重搶鎖死鎖，且 `is_single_slot=True` 時自動略過防截斷續寫。
4. **Prompt 自訂安全邊界（`invariants.md` §G）**：
   - `I-52` 的作者註與回覆偏好開關僅屬風格／互動傾向提示，不得覆寫身分、事實優先序、安全邊界、誠實邊界、工具指令或排程規則。
5. **時間注入紀律**：
   - 新增於 `application/` 與 `domain/` 的邏輯一律使用 `ClockPort` 或傳入之 `now`（`ensure_utc`），不新增裸 `datetime.now(`。

---

## §4 Track A（`I-54`）詳細設計

### A1. `AnthropicChatModel` 單一採樣器護欄與參數自適應

**檔案：** `src/kokoro_link/infrastructure/llm/anthropic.py`

- 在 `_build_payload()` 中（`self._thinking_budget_tokens is None` 且 `max_tokens_override is None` 且 `self._sampling_overrides` 非空時）：
  - 若 `temperature` 存在，先夾限至 `max(0.0, min(1.0, float(temperature)))`。
  - **單一採樣器互斥**：若 `temperature` 與 `top_p` 同時設定，**僅送出 `temperature`（省略 `top_p`）**，避免 Claude 4.x 回 `400`；僅設定 `top_p` 時才送 `top_p`。
- 新增實例共享（可跨 `copy.copy` 共享的 dict/set）`self._sampling_unsupported_models: set[str]`：
  - 若某次請求實際送出了採樣參數且上游回 HTTP `400`，記錄該 `resolved_model` 並以移除採樣參數的 payload **重試一次**；後續呼叫同一 `model` 自動跳過採樣參數，不靠硬編碼模型名白名單（兼容 Opus 4.7/4.8 等固定採樣模型與中轉站別名）。

### A2. `OpenAICompatibleChatModel` SSE 錯誤解析與首字前過載單次重試

**檔案：** `src/kokoro_link/infrastructure/llm/openai_compatible.py`

- **完整保留**既有 `_LearnedQuirks` 與 `_max_tokens_param` 自學習邏輯。
- 若未來或中轉請求攜帶 `stream_options` 且回 `400`/`422`，比照既有 `_LearnedQuirks.dropped_params` 自動移除並記憶。
- 新增 `OpenAICompatibleStreamError(RuntimeError)`，攜帶 `code: str`、`retryable: bool`、`retry_after_seconds: float | None`。
- 更新 `_iter_openai_stream` 與 `_iter_responses_stream`：
  - 解析 JSON 後先檢查頂層 `chunk.get("error")`。
  - 若 `"error": null`（部分中繼站健康 chunk 常見），**直接忽略繼續串流**。
  - 若為非空 `dict` 或 `str`，拋出 `OpenAICompatibleStreamError`；依結構化 `code`/`type`/`retryable` 欄位（`overloaded`、`capacity_saturated`、`server_error`、`service_unavailable`、`rate_limit`、`rate_limit_exceeded`）判定 `retryable`。
- **首字前過載單次重試（`max_retries = 1`）**：
  - 觸發條件（兩者皆須成立）：(1) 尚未對呼叫端 `yield` 任何字元（`chars == 0`），(2) HTTP 狀態碼屬於 `{429, 502, 503, 529}` 或攔截到 `retryable=True` 的 `OpenAICompatibleStreamError`。
  - 退避時間：`min(retry_after_seconds or 1.5, 3.0)` 秒。
  - 一旦已對呼叫端輸出任何首字（`chars > 0`），**絕不重試**，避免內容重複或雙重計費。

### A3. 創作專區可選防截斷自動續寫（Opt-in）

**檔案：** `src/kokoro_link/infrastructure/prompt/studio_sampling.py`、`src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/application/services/branching_drama_director.py`（以及 adapter 內部輕量輔助方法，**不**破壞既有 `ChatModelPort.generate() -> str` 簽名）

- 提供內部可選結果物件 `GenerationWithFinish(text: str, finish_reason: str | None)`（透過 `generate_with_finish` 選配 hook 支援；不支援的 fake/mock 自動退回普通 `generate()`，零測試破壞）。
- 截斷判定：
  - `finish_reason` 屬 `{"length", "max_tokens"}`；或
  - 正常結束但含未閉合的 Markdown 代碼圍欄（```` ``` ```` / `~~~` 數量為奇數）。
- 硬性閘門：
  - **僅限**創作專區長篇／劇本撰寫路徑（`fusion_story_writer.py`、`branching_drama_director.py`）；**絕不**掛在一般即時聊天或主動訊息上。
  - 若 `getattr(model, "is_single_slot", False)` 為 `True`，預設跳過（避免佔住 `ResourceSlotGate` 單槽兩倍時間）。
  - 可由 `studio_auto_continue_on_truncation` 控制（`Q1` 預設：雲端／多槽開、本地單槽關）。
  - 最多續寫 **1 次**（`max_continuations = 1`）。
- 續寫拼接：將草稿尾端約 800 字帶入續寫提示，要求「從截斷處直接接寫剩餘內容，勿重複前文」；拼接前做簡單重疊前綴去重，並記錄診斷事件 `studio.truncation_continued`。

---

## §5 Track B（`I-52`）詳細設計：角色級作者註與輕量回覆偏好開關

### B1. 零 Migration KV 儲存

**新增檔案：** `src/kokoro_link/application/services/character_reply_style_store.py`

- 重用 `app_runtime_settings` 表，前綴 `char_reply_style:{character_id}`（位於 `site.*` 之外，寫入不觸發熱重載，鏡像 `studio_writing_style_store.py`）。
- 資料結構（frozen dataclass）：
  ```python
  @dataclass(frozen=True, slots=True)
  class CharacterReplyStyleConfig:
      author_note: str = ""
      preferences: tuple[str, ...] = ()
      applies_to_nsfw: bool = False
  ```
- 驗證與上限：
  - `author_note` 去除頭尾空白，上限 **300 字**。
  - `preferences` 僅接受白名單 `REPLY_PREFERENCE_CATALOG` 內的 ID，依規範順序去重：
    1. `no_godmoding` — 不搶話（只寫角色自己言行與反應，不替玩家做決定）
    2. `more_dialogue` — 多說話少旁白（**僅 `stage` 同場生效**；`messaging` 自動忽略）
    3. `shorter_replies` — 回覆精簡（先回眼前最重要的事）
    4. `more_proactive` — 加強主動性（主動拋話題或推進動作，決定權留給玩家）
    5. `listen_first` — 先聽我說（傾訴時先接情緒，不急著給建議）
    6. `male_focus_otome` — 男角色近景強化（來自 `mios-room` `mio-focus-male`，以領口、尾音停頓等具體細節取代空泛形容詞）
    7. `anti_cliche_bias` — 創作偏誤提醒（精簡版，避免機械排比、空泛升華與公式反應）
- Read/Write 全 fail-soft：讀取失敗或 JSON 損壞時退回空 `CharacterReplyStyleConfig()`。

### B2. Prompt 渲染與組裝落點

**新增檔案：** `src/kokoro_link/infrastructure/prompt/character_reply_style.py`
**修改檔案：** `src/kokoro_link/infrastructure/prompt/sections/order.py`、`context.py`、`dialogue.py`、`registry.py`、`default.py`、`src/kokoro_link/application/services/chat_service.py`

- 在 `SECTION_ORDER` 的 `latest_user_message` 與 `character_voice_anchor` 之間插入 `"author_note_and_preferences"`（位於 volatile recency tail，不影響 `stable_prefix` 快取）。
- 在 `DialogueContext`（`sections/context.py`）新增 `reply_style_lines: tuple[str, ...] = ()`。
- 渲染規則（`render_character_reply_style_lines`）：
  - 當 `preferences` 與 `author_note` 皆為空 → 回傳 `[]`（確保 24/24 `prompt_golden/` 逐位元組不變）。
  - 當 `content_mode == "nsfw"` 且 `not config.applies_to_nsfw` → 回傳 `[]`。
  - 當 `content_mode == "nsfw"` 且 `config.applies_to_nsfw` 且 `local_friendly=True` → `author_note` 截斷至 120 字、偏好最多保留前 2 項，維持精簡 KV-cache。
  - 當介面為 `messaging` 時自動略過 `more_dialogue`。
  - 頂行附註明確邊界：`【本角色回覆風格偏好（僅調整表達方式，不覆寫身分、事實與安全邊界）】`。
- 接線在 `ChatService`，一次涵蓋 Web 同場、Web 手機、Telegram 一般、Telegram 同場及 WhatsApp／LINE／Discord。

### B3. API 與前端 UI

- **新增後端路由：** `src/kokoro_link/api/routes/character_reply_style.py`（註冊於 `src/kokoro_link/api/app.py`）
  - `GET /api/v1/characters/{character_id}/reply-style` → 回傳目前設定與 `REPLY_PREFERENCE_CATALOG`（含 label/description/stage_only）。
  - `PUT /api/v1/characters/{character_id}/reply-style` → 驗證角色歸屬權與欄位上限後寫入 KV。
- **新增前端：**
  - `frontend/src/utils/api/characterReplyStyle.ts`
  - `frontend/src/components/CharacterReplyStylePanel.vue`（7 顆可勾選偏好晶片、`more_dialogue` 標註僅同場、300 字作者註 textarea 附字數計數、「套用至成人模式」開關、重設清空鈕）
- **掛載位置**（依 `Q2` 預設兩處皆掛）：
  1. `frontend/src/components/CharacterSettingsSection.vue`（新增折疊區塊「對話偏好與作者註」）
  2. `frontend/src/components/ChatPanel.vue`（「⋯」選單內快捷彈窗，聊到一半可即時調整）
- 同步更新三語系 i18n：`zh-TW.ts`、`en-US.ts`、`ja-JP.ts`。

---

## §6 Track C（`I-51`）詳細設計：記憶檢索與事實可靠性升級（Phase 1 零 Migration）

### C1. Query Embedding 逾時防護與短時 LRU 快取

**修改檔案：** `src/kokoro_link/application/services/chat_service.py::_embed_query`

- 以 `asyncio.wait_for(self._embedder.embed(query_text), timeout=timeout_seconds)` 包裝（預設 `2.5s`，可調）；逾時記錄結構化事件 `memory.query_embed_timeout` 並立即回傳 `None`，讓下層平滑降級至詞法＋salience＋recency 排序，不再卡死整個聊天回合。
- 新增進程內有界 `OrderedDict` LRU 快取（`max_size = 64`、`ttl_seconds = 120.0`），key 為 `(embedder_key, normalized_query[-512:])`，避免連續重試或短間隔同查詢重複呼叫 Embedder。

### C2. 中文 2-gram TF-IDF 詞法檢索 ＋ RRF 混合排序（零全表掃描）

**新增檔案：** `src/kokoro_link/infrastructure/memory/lexical_ranker.py`（純函式、無 I/O）
**修改檔案：** `src/kokoro_link/infrastructure/memory/ranker.py`、`src/kokoro_link/application/services/chat_service.py::_select_memories`

- **詞法切詞與同義詞群**（`extract_terms`）：
  - 漢字 2-gram（過濾常見停用詞：`我們/你們/什麼/現在/之前/那個/這個/記得/一下` 等）；單字漢字僅在無 2-gram 時保留。
  - 小寫英數與底線詞（`[a-z0-9_]{2,}`），保留密碼／編號／英文專名精確命中。
  - 輕量同義詞群展開（`暗號/口令/密語/密碼`、`過敏/忌口/不能吃`、`約定/說好/碰面/見面`、`號碼/編號`、`偏好/喜歡/最愛`）。
- **TF-IDF ＋ 長度阻尼評分**（`score_lexical_candidates`）：回傳 `(score_by_id, rank_by_id)`；僅對命中的候選給正分。
- **有界候選池（絕不掃全表）**：
  - 語意檢索成功時：保留既有 `query_semantic(limit=80)`＋近 24h 高顯著度 12 筆，再補抓 `query(character_id, limit=120)`（直接命中既有 `(character_id, created_at DESC)` 索引），依 `id` 去重合併（最多約 200 筆在記憶體內做詞法加分）。
  - 在 `rank_hybrid(..., query_text=None, lexical_weight=0.12)` 中，僅於 `query_text` 非空時加上 RRF boost `lexical_weight * (31.0 / (31 + lex_rank))`（`query_text=None` 時與既有呼叫端位元組相同），並完整保留 `F-31` 的 **2 格近 24h 高顯著度保底槽位**。
  - Embedder 失敗／逾時／未配置時：拉取 `query(character_id, limit=120)`，改走 **`lexical_tfidf (0.45) + salience (0.35) + recency (0.20)`**（取代原本純 `salience + recency`），確保沒向量時仍能精準召回關鍵字記憶。

### C3. 高風險硬事實逐字證據守衛與事實分類

**修改檔案：** `src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`

- Prompt 規則細化：在 `memories` 區段明訂 4 類標註語意（**維持 `F-33`「只記本輪新事」與玩笑分級規則不變**）：
  - `event`：本輪實際發生的客觀事件。
  - `statement`：人物自述／說法（內容以「某人提到／說…」記載，不當成客觀定論）。
  - `state`：當時狀態（須註明時點語境）。
  - `hard_fact`：密碼／數字／編號／過敏／忌口／明確禁忌／關鍵個人屬性——**須附 `evidence_quote` 原文片段**。
- `MemoryCandidate`（純記憶體契約，零 DB schema 異動）新增選填欄位：`fact_type: str = ""`、`evidence_quote: str = ""`。
- 驗證器（`llm_processor.py::_verify_memory_evidence`）：
  - 做標點與連續空白正規化後，**僅針對 `fact_type == "hard_fact"`**（或明確填有 `evidence_quote` 者）檢查 `evidence_quote` 是否為**當輪** `user_message + assistant_message` 的子字串（刻意排除更早歷史，強化 `F-33` 防重記）。
  - 未通過驗證時的處置（依 `Q4` 選項決定，預設 **Option A**）：
    - **Option A（建議）**：不直接丟棄，將 `salience` 壓低至 `min(salience, 0.45)` 並發出診斷事件 `memory.evidence_unverified`（降低誤殺風險，同時避免未證實的硬事實搶佔高顯著度保底槽）。
    - **Option B**：直接丟棄該候選列並記錄 `memory.evidence_rejected`。
  - 未標 `hard_fact` 的普通情節／歸納記憶完全不受影響。

### C4. 玩家手動摘錄收藏釘選（Phase 1 Zero-Migration）

**新增檔案：** `src/kokoro_link/application/services/pinned_memory_store.py`、`src/kokoro_link/api/routes/pinned_excerpts.py`
**修改檔案：** `src/kokoro_link/api/app.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/infrastructure/prompt/sections/state.py`（或 `memory` 渲染處）、`frontend/src/components/ChatBubble.vue`、回憶錄面板

- 使用 `app_runtime_settings` 鍵 `pinned_excerpts:{character_id}` 儲存 JSON 清單：
  - 每角色上限 **3 則**、每則上限 **200 字**。
  - 欄位：`{id, content, source_message_id, content_mode, created_at}`（`created_at` 以 `ClockPort` UTC ISO 寫入）。
- **NSFW 硬性隔離**：
  - 建立時直接讀取來源 `Message.content_mode` 並寫死（絕不掃文字猜測；手動無來源訊息時預設 `"normal"`，若當前處於 NSFW 回合則寫 `"nsfw"`）。
  - 渲染前檢查：若本輪 `routing_content_tolerance != COMMUNITY`（NORMAL 或 frontier 模型），強制過濾掉所有 `content_mode == "nsfw"` 的收藏摘錄。
- 呈現位置：於 `memory` section 末端以 `【玩家收藏的重要回憶】` 呈現（最多 3 則，**不佔用 `F-31` 的 2 格近 24h 保底槽位**；為空時完全不輸出任何字元，維持 24/24 golden 不變）。
- UI：網頁聊天氣泡選單新增「收藏這段記憶」（可編輯裁切文字後存檔），並於回憶錄／角色記憶面板提供清單檢視與刪除。

### C5. Phase 2 預留（本次不做，需 Migration）

- 當單角色記憶超過數千筆、近 120 筆詞法視窗不足以覆蓋遠古暗號／編號時，另開設計案執行：PostgreSQL `pg_trgm` GIN 索引（或 `tsvector`）全庫詞法補搜 ＋ `memory_items.is_pinned` 正式欄位。

---

## §7 受影響檔案與符號總表（Affected Components）

| 軌跡 | 類型 | 檔案 |
|---|---|---|
| A (`I-54`) | 修改 | `src/kokoro_link/infrastructure/llm/anthropic.py` |
| A (`I-54`) | 修改 | `src/kokoro_link/infrastructure/llm/openai_compatible.py` |
| A (`I-54`) | 修改 | `src/kokoro_link/infrastructure/prompt/studio_sampling.py` |
| A (`I-54`) | 修改 | `src/kokoro_link/application/services/fusion_story_writer.py` |
| A (`I-54`) | 修改 | `src/kokoro_link/application/services/branching_drama_director.py` |
| A (`I-54`) | 新增測試 | `tests/unit/test_llm_param_compat_and_stream_i54.py` |
| B (`I-52`) | 新增 | `src/kokoro_link/application/services/character_reply_style_store.py` |
| B (`I-52`) | 新增 | `src/kokoro_link/infrastructure/prompt/character_reply_style.py` |
| B (`I-52`) | 新增 | `src/kokoro_link/api/routes/character_reply_style.py` |
| B (`I-52`) | 修改 | `src/kokoro_link/infrastructure/prompt/sections/order.py`、`context.py`、`dialogue.py`、`registry.py`、`default.py` |
| B (`I-52`) | 修改 | `src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/api/app.py` |
| B (`I-52`) | 新增前端 | `frontend/src/utils/api/characterReplyStyle.ts`、`frontend/src/components/CharacterReplyStylePanel.vue` |
| B (`I-52`) | 修改前端 | `frontend/src/components/CharacterSettingsSection.vue`、`frontend/src/components/ChatPanel.vue`、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| B (`I-52`) | 新增測試 | `tests/unit/test_character_reply_style_i52.py` |
| C (`I-51`) | 新增 | `src/kokoro_link/infrastructure/memory/lexical_ranker.py` |
| C (`I-51`) | 新增 | `src/kokoro_link/application/services/pinned_memory_store.py` |
| C (`I-51`) | 新增 | `src/kokoro_link/api/routes/pinned_excerpts.py` |
| C (`I-51`) | 修改 | `src/kokoro_link/infrastructure/memory/ranker.py`、`src/kokoro_link/application/services/chat_service.py`、`src/kokoro_link/contracts/post_turn.py`、`src/kokoro_link/infrastructure/post_turn/llm_processor.py`、`src/kokoro_link/data/prompts/post_turn/processor.txt`、`src/kokoro_link/api/app.py` |
| C (`I-51`) | 修改前端 | `frontend/src/components/ChatBubble.vue`、回憶錄面板、`frontend/src/i18n/locales/{zh-TW,en-US,ja-JP}.ts` |
| C (`I-51`) | 新增測試 | `tests/unit/test_memory_hybrid_and_evidence_i51.py` |
| 文件 | 同步 | 實作完成時更新 `docs/atlas/`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md`、`UPDATE_PROGRESS_LOG.md` |

---

## §8 Migration、相容性與回滾計畫（Migration & Compatibility）

- **Alembic Migration：** 無（三軌 Phase 1 皆零 schema 變更，維持 `r3l4ev0l10066`）。
- **向後相容：**
  - `rank_hybrid` 新增的 `query_text`、`lexical_weight` 皆為選填預設值，不影響既有呼叫端。
  - `MemoryCandidate` 新增的 `fact_type`、`evidence_quote` 皆預設空字串，不影響既有資料庫與舊測試。
  - `CharacterReplyStyleConfig` 與 `pinned_excerpts` 在未設定時渲染 `[]`，**24/24 `prompt_golden/` 維持逐位元組不變**。
- **回滾方式：** 三軌各自使用獨立 `local:` commit；回滾任一軌只需還原該 commit 並重部前一個 GHCR digest，`app_runtime_settings` 內既有 KV 鍵會被靜默忽略，零資料損壞。

---

## §9 測試案例清單（Test Plan）

### Track A（`test_llm_param_compat_and_stream_i54.py`）
1. `AnthropicChatModel`：`temperature=1.4` 夾限至 `1.0`；同時有 `temperature` 與 `top_p` 時僅送 `temperature`；僅有 `top_p` 時送 `top_p`；thinking 開啟時兩者皆不送。
2. `AnthropicChatModel`：HTTP 400 後移除採樣參數重試 1 次，且同 model id 下一次請求直接略過採樣參數。
3. `OpenAICompatibleChatModel`：SSE 含 `"error": null` 正常繼續不拋錯；含真實 `overloaded` error 拋出 `OpenAICompatibleStreamError(retryable=True)`。
4. `OpenAICompatibleChatModel`：首字前（`chars == 0`）遇 503／retryable stream error 自動退避重試 1 次並成功；首字後（`chars > 0`）遇錯誤絕不重試。
5. 創作專區防截斷續寫：`finish_reason="length"` 或未閉合 ``` 圍欄時，雲端／多槽續寫 1 次並無縫去重拼接；`is_single_slot=True` 時跳過不續寫。

### Track B（`test_character_reply_style_i52.py`）
1. KV store 讀寫、JSON 損壞 fail-soft、300 字截斷、偏好白名單驗證與去重排序。
2. `more_dialogue` 在 `stage` 輸出、在 `messaging` 自動忽略。
3. `content_mode="nsfw"` 時：`applies_to_nsfw=False` 渲染 `[]`；`applies_to_nsfw=True` 且 `local_friendly=True` 時截斷為 120 字／最多 2 項。
4. 空設定時 `SECTION_ORDER` 位置正確、24/24 `prompt_golden/` 逐位元組不變。
5. API 認證、跨用戶拒絕存取與重設清空。

### Track C（`test_memory_hybrid_and_evidence_i51.py`）
1. `_embed_query` 超過 2.5s 自動 timeout 回 `None` 不卡回合；同查詢 120s 內命中 LRU 快取不重複呼叫 Embedder。
2. `lexical_ranker`：中文 2-gram、英數暗號／編號、同義詞群命中、停用詞過濾。
3. `rank_hybrid`：有向量時詞法命中加分且保留 `F-31` 2 格近 24h 高顯著度保底；無向量／逾時時改走詞法（0.45）＋salience（0.35）＋recency（0.20）。
4. `post_turn` 硬事實證據守衛：`hard_fact` 附當輪原文子字串通過；偽造／引用舊輪次時依 `Q4` 壓低 salience（或丟棄）並記錄診斷事件；普通 `event` 歸納句完全不受影響。
5. `pinned_excerpts` CRUD（上限 3 則／200 字）、**NORMAL／frontier 回合嚴格排除 `content_mode="nsfw"` 摘錄**、NSFW 社群路由正常可見、不消耗 `F-31` 24h 保底槽位。

### 共用檢核
- `frontend npm run build` exit 0
- `make atlas-check`（0 errors）
- `make fork-delta-check`（anchors OK）

---

## §10 分階段實作清單與部署狀態（Implementation Checklist）

- [x] **Owner 拍板 §11 `Q1`–`Q5`**（2026-12-26：「照建議全批」→ `Q1=A, Q2=A, Q3=A, Q4=A, Q5=A`）
- [x] **Stage 1 — Track A（`I-54` / `F-43`）**：實作 A1–A3 → 144/144 pytest → commit `85adbf5`
- [x] **Stage 2 — Track B（`I-52` / `F-44`）**：實作 B1–B3（後端＋前端＋i18n）→ 4/4 + 22/22 + 109/109 pytest + `npm run build` exit 0 → commit `deef864`
- [x] **Stage 3 — Track C（`I-51` Phase 1 / `F-45`）**：實作 C1–C4（含雙重 `content_tolerance` / `routing_content_tolerance` NSFW 隔離閘門）→ 9/9 + 19/19 + 6/6 + 109/109 pytest + `npm run build` exit 0 → commit `8515475`
- [ ] **Stage 4 — 文件同步與上線驗證**：更新 `docs/atlas/`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md` → push → GHCR → Coolify 4 角色驗證 → 寫入 `UPDATE_PROGRESS_LOG.md` 與 `.codex-round.md`

---

## §11 已鎖定設計決策（`Q1`–`Q5`，2026-12-26 Owner「照建議全批」）

- **`Q1=A`（`I-54`）**：雲端／多槽創作專區預設開啟防截斷自動續寫（最多 1 次），本地單槽（`is_single_slot=True` 或 `local_friendly=True`）關閉，一般聊天永不自動續寫。
- **`Q2=A`（`I-52`）**：同時掛於「角色設定頁（折疊區）」與「聊天室 `⋯` 選單快捷彈窗」。
- **`Q3=A`（`I-52`）**：`applies_to_nsfw` 預設 `False`；若勾選且 `nsfw_local_friendly=True` 自動精簡為最多 2 項 / 120 字。
- **`Q4=A`（`I-51`）**：`hard_fact` 未通過當輪原文逐字證據校驗時，降權至 `salience <= 0.45` 並發 `memory.evidence_unverified` 事件（不直接丟棄）。
- **`Q5=A`（`I-51`）**：使用既有 `app_runtime_settings` KV（`pinned_excerpts:{character_id}`，每角上限 3 則／200 字，零 DB migration、寫死來源 `content_mode` 嚴守 NSFW 隔離）。
