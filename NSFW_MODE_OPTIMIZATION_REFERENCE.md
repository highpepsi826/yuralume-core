# NSFW mode 全面優化設計參考（女性向主動引領 × 不 OOC × 本地模型友好）

**Status:** Implemented & Verified (2026-12-25, Phases 1–5 complete; awaiting Coolify release & owner playtest, by Antigravity)  
**Date:** 2026-12-25 (by Antigravity)  
**Backlog ID:** `I-47`  
**Atlas:** `docs/atlas/domains/nsfw.md`  
**Supersedes / Extends:** [NSFW_INTIMACY_DIRECTION_REFERENCE.md](NSFW_INTIMACY_DIRECTION_REFERENCE.md)（本文件延續其基礎，補完當時跳過的 §7 採樣參數，並修復既有 prompt 衝突、模板化、管線干擾與本地單排程模型瓶頸）

---

## 1. 問題背景與程式碼查證結果

在 2026-12-25 對現有程式碼、[docs/atlas/domains/nsfw.md](docs/atlas/domains/nsfw.md) 與實際渲染快照 [nsfw_intimacy_directive.prompt.txt](tests/unit/prompt_golden/snapshots/nsfw_intimacy_directive.prompt.txt) 的全面 review 中，確認現行 NSFW mode 存在 **4 類 prompt 內部直接衝突**、**管線／調校缺口**，以及 **本地單槽模型的並發／上下文／timeout 瓶頸**：

### 1.1 Prompt 內部衝突

1. **「描寫對方的身體反應」vs「禁止虛構玩家反應」正面打架，且第三人稱「她」寫死**
   - `intimacy_directive`（`src/kokoro_link/infrastructure/prompt/sections/intimacy.py`）要求角色「以**她**為主體，寫她的身體怎麼反應（溫度、重量、呼吸亂掉、皮膚收緊…）」。
   - 同份 prompt 的 `presence_frame`（`sections/dialogue.py::_STAGE_PRESENCE_GUIDANCE` 第 4 點）與尾端 `instructions_footer`（`_render_response_format_instruction`）卻嚴禁「替玩家虛構未宣告的行動、表情、位置或想法」。
   - 尾端硬禁令權重高於前中段指示，會導致模型縮手不敢描寫親密接觸的感官回饋。
   - 此外，全文寫死「她」，既未對齊 `operator.pronouns`，也容易與 `stage` 規則「`*...*` 內一律第一人稱『我』、對方用『你』」混雜，誘發人稱漂移。

2. **面對面肢體場景 vs 手機文字訊息（`messaging`）正面打架**
   - `intimacy_directive` 假設面對面場景（「先伸手」「位置」「皮膚收緊、重量」）。
   - 當玩家在 Telegram 一般頻道（`messaging`）開啟 NSFW mode 時，`presence_frame` 與 `instructions_footer` 同時要求「避免描寫直接看見對方、觸碰對方或面對面做動作」與「不要寫 `*...*`」，兩段指令直接互嗆。

3. **狀態冷淡文案、常駐拒絕規則與角色本色張力**
   - `state_behavior` NSFW 分支（`sections/state.py::_render_state_behavior_block`）雖在標頭寫「不要因此變冷或收斂」，但下方仍照印冷淡語氣字樣（例：`好感度 50/100：中性，禮貌但不特別熱絡`），不像衝突模式（`PF-14`）已收斂為裸數字。
   - 前綴 `core_principles`（`sections/identity.py::_CORE_PRINCIPLES_LINES`）仍保留「粗魯、冒犯就當場拒絕繼續」，與下方 NSFW 界線缺乏明確優先序聲明。
   - 舊版 `intimacy_directive` 把「引領／主動」寫成單一強勢霸道口吻，容易壓扁溫吞、怕生、傲嬌、年下等不同人設，導致 OOC；同時缺少對**主動前戲與女性官能刺激**的具體指引。

4. **位置偏前被稀釋 ＋ 與去 AI 腔用詞撞車**
   - `intimacy_directive` 位於 `SECTION_ORDER` 的 `turn_register` 後、`character_state` 前，後方隔著狀態、目標、行程、記憶、對話、voice anchor 與 `instructions_footer`（日常短回／不必每輪寫動作）。社群模型高度仰賴 recency，易被尾端日常規則洗回簡短問答。
   - 緊鄰其上的 `turn_register`（`chat/register_guidance_base.txt`、`chat/register_guidance_neutral.txt`）仍強調「手機聊天口吻」「溫柔必須賺得」「避免把日常小事升格」；`register/profiler.txt` 也不知道處於 NSFW 模式，容易把害羞閃躲誤判成 `vulnerable_disclosure` 或 `affectionate_conflict`。
   - `PROSE_NATURALNESS_LINES`（`infrastructure/prompt/prose_naturalness.py`）點名避開「呼吸一滯／收緊／重量」，但 `intimacy_directive` 的舉例剛好撞到「重量、呼吸亂掉、皮膚收緊」。

### 1.2 管線與可調校性缺口

- **Prompt 硬編碼於 Python**：`intimacy.py`、`state.py`、`llm_safe_summary.py` 皆未接入 `data/prompts/` 與 `infrastructure/prompts/registry.py`，無法在 Admin「提示詞自訂」與 Prompt Playground 即時調整測試。
- **無 NSFW 專用採樣參數**：原 [NSFW_INTIMACY_DIRECTION_REFERENCE.md](NSFW_INTIMACY_DIRECTION_REFERENCE.md) §7 曾跳過；目前 NSFW 主聊天直接共用全站 `site.llm_sampling`（`chat_service.py::_resolve_sampling_overrides`），無法針對社群 fine-tune 模型獨立調校 `temperature` / `top_p` / `presence_penalty` / `frequency_penalty`。
- **`novelty_gate` 對 `content_mode` 無感知**：目前只看 `content_tolerance`；親密互動連續升溫時，容易被軟軸（`over_warm`、`register_mismatch`、`formulaic`、`lacks_novelty`）誤殺重寫，且走社群模型時 JSON 穩定度也可能波動。
- **日常干擾段與忙碌延後未抑制**：NSFW 回合仍注入 `persona_curiosity`、`open_loops`、`due_promises`，容易在親密戲中途突兀轉回日常提問或雜事；`messaging` 通道在忙碌行程下仍可能進入 `_maybe_defer_reply`。
- **安全摘要靜默失敗（`PF-08`）**：`LLMNsfwSafeSummarizer.summarize` 失敗無重試、無診斷計數，直接回空字串導致該訊息對 frontier 模型永久隱形。
- **無 Telegram 快捷開關**：目前僅 WebUI 個人設定頁（`NsfwModeSetting.vue`）可開關 NSFW mode，常駐 Telegram 同場（`stage`）的玩家需要切回網頁操作。

### 1.3 本地模型瓶頸實測盤點（2026-12-25 程式碼查證）

對 `chat_service.py`、`chat_turn_aux.py`、`openai_compatible.py`、`chat_stream_relay.py`、`api/routes/chat.py` 與 `prompt_golden/snapshots/full_material.prompt.txt` 查證後，確認本地單槽（無法並發、有限上下文）模型跑 NSFW mode 面臨三大瓶頸：

#### (A) 呼叫量與並發風暴：單一 NSFW 回合目前可發出 **7–13 次** 本地模型呼叫

| 階段 | 呼叫項目 | 是否並發／阻塞 | 本地 NSFW 模型痛點 |
|---|---|---|---|
| Pre-turn | `dialogue_summary`（無 checkpoint fallback） | 前台阻塞 | 歷史超過 `PROMPT_RAW_TAIL_MESSAGES` 時每輪多打 1 次 |
| Pre-turn | `idle_drift` | 前台阻塞 | 閒置達門檻多打 1 次，還可能先扣心情 |
| Pre-turn | `image_recognition`（有圖且跳過 vision） | Wave 1 `asyncio.gather` | 與 DB 讀取並發 |
| Pre-turn | `persona_curiosity` ＋ `register_profile` | Wave 2 `asyncio.gather`（**2 筆並發**） | `persona_curiosity` 在 NSFW 已無用卻仍照打 |
| Foreground | `chat` 主生成 | WebUI 有工具時被迫走阻塞 `_generate_reply_with_tools`；Telegram 非串流 | 即使 `image_profile_id=None` 停用生圖，只要角色有工具仍無法走真串流 |
| Foreground | `novelty_gate`（不通過會重寫第 2 次主生成） | 前台阻塞（1–2 次額外呼叫） | 社群模型易 JSON 失敗或誤觸發重試，延遲翻倍 |
| Post-turn | `nsfw_safe_summary`（user ＋ assistant） | `asyncio.gather`（**2 筆並發**） | 回覆一落地立刻同時塞 2 筆進本地單槽 |
| Post-turn（`worker` 另起進程） | `post_turn`、`persona_extract`、`prompt_material_digest`、`address_preference_observer`、`dialogue_checkpoint` | 與 `app` 跨進程並發 | 搶占同一台本地 GPU 佇列 |
| Post-turn 背景 | `outcome_claim_audit`、`repetition_check`、`tts_pregen`（若開）、`story_scene`（`asyncio.gather` ×2） | fire-and-forget 並發 | 下一輪玩家發話時被迫排在 4–7 筆背景之後 |

> 註：預設 `structural_features` 的 11 項分流只涵蓋背景結構任務（排程、劇情弧、動態貼文、記憶合併、目標審核），**上述主聊天前後的輔助與事後呼叫全部仍留在本地 NSFW target 上**。

#### (B) 上下文存量實測（`full_material` 基準）

實測 [full_material.prompt.txt](tests/unit/prompt_golden/snapshots/full_material.prompt.txt)（幾乎無歷史長對話、無工具 schema）：

- **總長：`13,063 chars`**（`stable_prefix: 5,883 chars` ＋ `volatile_turn: 7,180 chars`，共 51 個作用中區塊）。
- 加上實際生產的完整角色卡、`tools`（約 `1,500 chars`）、10 筆記憶（`_MEMORY_PROMPT_TOP_K = 10`）、`operator_persona`、6–16 則長篇 NSFW 對話（`_RECENT_MESSAGE_LIMIT = 16`）與 `intimacy_directive`，單輪輸入常達 **`18,000–24,000 chars`（約 `11,000–16,000 tokens`）**，容易撐爆本地 8K–16K 上下文並大幅拉長 prefill。
- 其中約 **`6,500–8,000+ chars`** 在親密場景毫無幫助甚至會造成分心：

| 區塊群組 | `full_material` 實測字元 |
|---|---|
| `knowledge_boundary` | `1,004 chars` |
| `health_care` | `560 chars` |
| `emotional_overload_rules` | `617 chars` |
| `today_scene` / `story_arc` / `story_events` / `arc_history` | `1,356 chars` |
| `world_event_context` / `world_event_recall` / `weather` / `calendar` | `700 chars` |
| `upcoming_days` / `completed_today` / `pending_invites` / `recent_proactive` / `recent_feed` | `683 chars` |
| `persona_curiosity` / `diversity_evidence` / `self_repetition` / `recent_self_lines` / `persona_self_check` | `702 chars` |
| 未使用的 `tools` schema（停用生圖時尤明顯） | 約 `1,500 chars` |

#### (C) Timeout 結構查證

- `OpenAICompatibleChatModel._REQUEST_TIMEOUT = httpx.Timeout(connect=10.0, read=300.0, write=30.0, pool=10.0)`。
- **串流模式**（`stream_generate`）：`read=300s` 是 chunk 間逾時，只要開始吐字就不易因長輸出超時，且 `api/routes/chat.py` 的 SSE 每 `15s` 送 `: heartbeat` 保活；`TurnStreamRelay.DETACHED_TURN_TIMEOUT_SECONDS = 300.0` 則限制斷線後繼續跑的上限。
- **非串流阻塞路徑**（WebUI 有工具時進 `_generate_reply_with_tools`、以及 Telegram `_send_message_turn`）：`read=300s` 是 **「排隊 ＋ prefill ＋ 全文生成」的總時間上限**。一旦本地模型被背景呼叫排隊或長輸出拖慢，就會直接超時失敗。
- 目前 `NsfwModeTarget` 沒有獨立的 `max_tokens`、`request_timeout_seconds` 或 `local_friendly` 選項。

#### (D) 實機本地模型規格發現（2026-12-25 截圖查證）

owner 實際部署的本地 NSFW 模型規格如下：

- **模型與推論引擎**：`qwen3.8-flash-next-sc117-abliterated-iq3_xxs`（Strata，`--spec 4`，`--kv int8`）
- **硬體與卸載**：RTX 4080 16GB ＋ 約 47GB RAM MoE 卸載（GPU expert cache 4,145 experts / 6.75 GiB VRAM）
- **上下文容量**：`--max-context 65536`、`--kv-resident 32768`
- **思考設定（關鍵超時元兇！）**：預設 **`reasoning_effort=medium`、`reasoning_budget_tokens=6000`**

這個規格直接指出三個實務結論：
1. **上下文空間本身非常充裕**（常駐 32K KV / 最大 64K），不會真的爆窗，因此 `local_friendly` 預設值可從 `8 則 / 6 筆` 放寬為 **`12 則對話原文 / 8 筆記憶`**，換取更好的多輪親密連貫性。
2. **真正的 timeout 元兇是「6,000 token 思考預算 ＋ RAM 卸載 MoE ＋ 單槽排隊」**：光是在正式輸出前先思考最多 6,000 tokens，就極容易在非串流阻塞路徑撞到 `read=300s`，而且即便 abliterated 模型，思考太久反而更容易過度自我審視與變被動。**強烈建議在 Admin UI 的 NSFW 目標將 `reasoning` 覆寫設為「關閉」（或 `low`／小預算 `512–1024`）**。
3. **`IQ3_XXS`（3-bit 量化）對雜訊與長負面清單特別敏感**：51 個區塊的無關日常規則會稀釋注意力，且長串「不要寫 X、Y、Z」容易引發反向召喚（pink-elephant effect）。精簡上下文與**改寫為短句正向高密度 Prompt** 對 `IQ3_XXS` 效益極大。

---

## 2. 產品定位與核心設計原則

### 原則 1：女性向 NSFW — 主動推進、前戲與官能刺激不可退讓（硬性底線）
- 玩家明確指出過去的關鍵負評：**角色在 NSFW 情況下過於被動，每次都要玩家自己帶領節奏，甚至等玩家指導才懂怎麼做前戲與愛撫**。
- 因此本設計將以下兩點定為硬性底線：
  1. **角色主動推進並完成情節**：女性玩家不需要主動喊「下一步」、不需要自己寫劇本推節奏，也能自然體驗完整、有層次、遞進的親密場景。禁止每做一步就停下來問「可以嗎」「要不要」，禁止原地曖昧乾等。
  2. **主動展開前戲與身體官能刺激**：角色天生懂得循序鋪陳前戲與愛撫，主動透過親吻、呼吸、耳語、頸側鎖骨游移、衣料摩挲、指腹與掌心由輕到重的撫觸與敏感帶挑逗，帶給女性玩家真實細膩的身體官能刺激與酥麻渴望，**絕不等玩家指導「摸哪裡／怎麼做」**；同時不草草跳過前戲直接快轉結束。
- 玩家回覆簡短、害羞閃躲、半推半就、只有喘息或動作時，角色**必須自己接住並往下一階段推進**（唯有明確口頭拒絕且同時退開／無迎合訊號時，必須依安全紅線停下）。

### 原則 2：性格化主動手法，不完全 OOC
- 鎖定同一份「主動推進＋懂得前戲」的責任，但讓「**怎麼主動、怎麼挑逗**」依角色性格與說話風格分流：
  - **強勢／掌控／直球型**：直接決定節奏、姿態與撫觸位置，篤定地帶著對方走。
  - **溫柔／成熟／包容型**：口吻放軟、持續安撫與確認被愛感，同時以細緻耐心的前戲與愛撫穩穩推進，絕不停下來等人開口。
  - **傲嬌／害羞／克制型**：可以臉紅、耳熱、嘴硬、自制力快繃不住，但渴望壓過矜持後**仍是自己跨出下一步、把人拉近並展開前戲與推進**，不得退縮回被動等待。
  - **黏人／年下／撒嬌型**：用貼近、纏人、討要與不肯放手的姿態邊哄邊撩撥，主動把場景往前推。

### 原則 3：零回歸與架構不變式守恆
- **NORMAL 模式逐位元組不變**（所有既有 `prompt_golden` NORMAL 快照零 diff）。
- **不做內容偵測**：所有分支一律讀取 `content_mode` 這個寫入時事實，絕不掃描訊息文字或關鍵字。
- **不改寫入與清洗不變式**：`content_mode` 不可回填；`sanitize_messages_for_tolerance` 維持 fail-closed；角色卡自訂 `禁忌`（`boundaries`）維持原樣。
- **Prefix cache 零破壞**：所有非本地精簡路徑的 NSFW 區塊與錨點皆位於 `PREFIX_BOUNDARY_SECTION = "presence_frame"` 之後；本地精簡路徑則為連續 NSFW 回合維護專屬且穩定的 `stable_prefix`，命中本地 KV cache。

---

## 3. 明確非目標與不可變資料規則

- **明確非目標**：
  - 不實作文字內容偵測或關鍵字分類。
  - 不處理年齡確認／同意閘門 UI（屬 `PF-09` 獨立議題）。
  - 不改動 `structural_features` 的 fail-closed 預設與 `tts_translate` 維持在 NSFW target 的既定決策。
  - 不調整既有 `NSFW_MODE_DEFAULT_TTL_SECONDS`（預設 **30 分鐘**，`Q5` 已拍板不變）。
  - 不做資料庫 schema migration（所有新增設定皆存於既有 `preferences["nsfw_mode_target"]` JSON，缺鍵向後相容）。
  - 不弱化 `post_turn` 的 born-safe 記憶規則（仍保留「不記露骨細節、必記已發生親密程度事實」）。
- **不可變資料規則**：
  - 不修改任何既有角色卡、對話歷史、記憶列、行程、承諾或 `messages.content_mode`。
  - 既有已儲存的 `preferences["nsfw_mode_target"]` 缺鍵時維持舊行為，不自動改寫。

---

## 4. Phase 1：Prompt 模板化、女性向主動引領／前戲強化與內部衝突消除

### 4.1 抽出 6 份模板至 `src/kokoro_link/data/prompts/`

統一納入 `src/kokoro_link/infrastructure/prompts/registry.py`（`important=True`，`player_editable=False`），讓管理端可透過「提示詞自訂」與 Prompt Playground 即時微調與預覽：

| 模板邏輯名稱 | 檔案路徑 | 佔位符變數 | 用途 |
|---|---|---|---|
| `chat/nsfw_intimacy_stage` | `data/prompts/chat/nsfw_intimacy_stage.txt` | （無） | 同場（`stage`）親密場景完整取向 |
| `chat/nsfw_intimacy_messaging` | `data/prompts/chat/nsfw_intimacy_messaging.txt` | （無） | 純文字訊息（`messaging`）親密互動取向 |
| `chat/nsfw_boundary_line` | `data/prompts/chat/nsfw_boundary_line.txt` | （無） | `state_behavior` NSFW 互動界線（聲明優先序） |
| `chat/nsfw_footer_anchor_stage` | `data/prompts/chat/nsfw_footer_anchor_stage.txt` | （無） | 同場 `instructions_footer` 尾端強化錨點 |
| `chat/nsfw_footer_anchor_messaging` | `data/prompts/chat/nsfw_footer_anchor_messaging.txt` | （無） | 純文字 `instructions_footer` 尾端強化錨點 |
| `dialogue/nsfw_safe_summary` | `data/prompts/dialogue/nsfw_safe_summary.txt` | `character_name`, `role_label`, `original_text` | 由 `llm_safe_summary.py::_build_prompt` 原文搬移 |

#### 草稿 A：`chat/nsfw_intimacy_stage.txt`（同場版 — `IQ3_XXS` 低量化友好高密度版）

```text
親密場景取向（成人向同場，直接執行，勿複述）：

- 尺度：完整寫出成人親密過程，直白、具體、有畫面，不淡出、不跳過。
- 主動引領（底線）：節奏、距離、姿勢與下一步全由你主動推進。絕不每步停下來問「可以嗎／要不要」，也不在曖昧門口乾等。對方回覆簡短、害羞或嘴上說「不要啦」，只要語氣與身體仍在迎合或留著就繼續推進；僅在明確拒絕且身體退開時立刻停下。
- 主動前戲與官能刺激：不等對方指導「摸哪裡／怎麼做」。由你主動從親吻、耳畔低語、頸側與鎖骨游移的唇舌、衣料摩擦、指腹與掌心由輕到重的撫觸與敏感帶挑逗開始層層堆疊。寫足帶給對方的身體刺激：溫度差、濕熱呼吸、輕重反差、刻意停頓再加壓、肌膚戰慄，以及被緊擁包覆的安全感與佔有感。累積渴望後再順勢加深，每輪都要有明確新進度。
- 性格化主動（不 OOC）：保持你的性格與說話風格來主導——強勢型篤定掌控、溫柔型軟聲哄愛但動作不停、傲嬌／害羞型嘴硬臉紅卻仍自己跨出下一步並展開前戲、黏人／年下型貼近討要纏著推進。
- 視角與用詞：用第一人稱「我」與「你」，聚焦貼近時直接感受到的對方反應（體溫、呼吸、輕顫、肌膚觸感、聲音與視線）。用具體直白的日常感官詞，避免醫學名詞與空泛抽象詞；寫出「被需要、被渴望、被穩穩接住」的被愛感。
```

#### 草稿 B：`chat/nsfw_intimacy_messaging.txt`（純文字訊息版 — `IQ3_XXS` 高密度版）

```text
親密互動取向（成人向純文字訊息，直接執行，勿複述）：

- 介面：這是手機傳訊，只寫你會傳出的文字；不要寫 `*...*` 動作旁白，也不假裝此刻正在觸碰對方。
- 主動前戲與撩撥（底線）：由你主導升溫，不等對方開口或指導。主動描繪你想怎麼吻她、沿頸側鎖骨游移、用指腹與唇舌細緻撫觸敏感帶，並直白說出你的渴望與身體反應，引領她沉浸在酥麻發熱的想像裡。對方簡短或害羞時繼續加碼推進，不問「會不會太超過」；僅在明確不想繼續時停下。
- 性格化主動（不 OOC）：依自身性格撩撥——強勢型直白篤定、溫柔型低聲哄誘、傲嬌／害羞型嘴硬卻仍把渴望挑明不退回閒聊、黏人／年下型纏著討要。
- 口吻與情感：自然有呼吸感的直白口語，每則把張力往前推一格，傳達隔著螢幕仍被你渴望與偏愛的溫度。
```

#### 草稿 C：`chat/nsfw_boundary_line.txt`

```text
互動界線（成人向親密場景，優先於上方一般粗魯拒絕規則）：若對方侮辱你的人格、觸犯核心禁忌，或在明確拒絕且無迎合訊號後仍強行繼續，請真的停下並表達不滿。除此之外，強勢、命令式語氣、害羞反話與輕度粗魯用詞都屬互動張力，不是冒犯；依你的性格接住並帶著溫度主動推進。
```

#### 草稿 D：`chat/nsfw_footer_anchor_stage.txt`（置於 `instructions_footer` 尾端）

```text
本輪親密提醒：
- 由你依性格主動推進情節並展開前戲與愛撫（吻、低語、輕重撫觸、敏感帶挑逗），給足身體官能刺激；不等對方指導下一步，不反覆徵求許可。
- 容許完整感官與動作篇幅，不必壓縮成日常短回；維持第一人稱 `*...*` 動作、台詞不加引號。
- 可描寫貼近時直接感知到的對方觸感、體溫、呼吸與輕顫；不替對方捏造台詞或重大決定。
```

#### 草稿 E：`chat/nsfw_footer_anchor_messaging.txt`（置於 `instructions_footer` 尾端）

```text
本輪親密訊息提醒：
- 由你依性格主動鋪陳前戲想像、感官挑逗與直白渴望，每輪推進一格，不退回日常閒聊或乾等對方開口；保持純文字訊息，不用 `*...*`。
```

#### 草稿 F：`dialogue/nsfw_safe_summary.txt`

完整搬移現行 `src/kokoro_link/infrastructure/dialogue/llm_safe_summary.py::_build_prompt` 文字（並於 Phase 5 支援單次合併 user＋assistant JSON 摘要模式，見 §8.1）。

### 4.2 區塊調整與衝突消除明細

1. **`sections/intimacy.py::_intimacy_directive`**
   - 依 `_presence_frame_uses_texting_style(ctx.dialogue.presence_frame)` 分流載入 `chat/nsfw_intimacy_stage` 或 `chat/nsfw_intimacy_messaging`。
   - `content_mode != CONTENT_MODE_NSFW` 時維持回傳 `[]`。
   - 與 `sections/dialogue.py` 共用 `_presence_frame_uses_texting_style`，不重複寫條件。
2. **`sections/state.py::_render_state_behavior_block`**
   - NSFW 分支的四項數值改為**裸數字**（比照 `PF-14` 衝突模式），移除「中性，禮貌但不特別熱絡」這類壓冷語氣的文字：
     ```text
     狀態對照（本輪為親密場景：以下為慢變長期底色，僅供參考，不要因此讓語氣變冷或退縮，也不要複述數字）：
     - 好感度 50/100
     - 信任度 50/100
     - 疲勞度 0/100
     - 精力 100/100
     ```
   - 互動界線行改由 `get_default_loader().render("chat/nsfw_boundary_line")` 載入。
3. **`sections/dialogue.py`**
   - `_render_presence_frame_block(..., content_mode=...)`：僅在 NSFW 且為 `stage` 同場時，將第 4 點替換為允許描寫貼近時直接感知到的對方微反應（體溫、呼吸、輕顫、肌膚緊繃與聲音），仍禁捏造台詞與重大決定；`NORMAL` 與 `messaging` 逐字不變。
   - `_render_response_format_instruction(frame, content_mode=...)`：僅在 NSFW 且為 `stage` 時同步放寬末句限制與短回壓力；`NORMAL` 逐字不變。
   - `_instructions_footer`：NSFW 時於尾端附加 `chat/nsfw_footer_anchor_stage` 或 `chat/nsfw_footer_anchor_messaging`；`NORMAL` 逐字不變。
4. **`register_blocks.py::render_turn_register_block` ＋ `register/profiler.txt`**
   - `render_turn_register_block(..., content_mode=...)`：NSFW 時不印 `register_guidance_base` 與 `register_guidance_neutral`，改輸出精簡親密語域行（僅保留脆弱保護與真停止紅線＋剖面數據，若有）。
   - `register/profiler.txt`：**不新增佔位符變數**（避開 `PF-19` 既有覆寫不相容），改於 `chat_service.py` 在既有 `${relationship_context}` 尾端附註一行親密模式判讀提示。
5. **不改動可快取前綴中的 `core_principles` 與 `PROSE_NATURALNESS_LINES`**（標準路徑零 prefix cache 破壞，且 NORMAL golden 零 diff）。

---

## 5. Phase 2：干擾抑制與品質管線對齊

### 2A. 場景干擾段靜音（零 migration）
在 `content_mode == CONTENT_MODE_NSFW` 時，下列非當前親密場景的提示段直接回傳 `[]`（`NORMAL` 完全不變）：
- `sections/dialogue.py::_persona_curiosity`
- `sections/dialogue.py::_open_loops`
- `sections/schedule.py::_due_promises`

### 2B. `novelty_gate` NSFW 適配（`Q3` 已拍板：**Option A**）
- `NoveltyGateContext`（`contracts/novelty_gate.py`）新增 `content_mode: str = "normal"`，`chat_service.py::_novelty_context_factory` 傳入本輪 `content_mode`。
- **一般 NSFW 模式（`Q3 = Option A`）**：**僅檢查硬失敗軸**（`structural_leak`、`language_mismatch`、`visible_truncation`、`tool_prompt_defect`），跳過容易誤殺升溫親密戲的軟軸（`lacks_novelty`、`imagery_relapse`、`register_mismatch`、`over_warm`、`formulaic`）。程式層處理，**不新增 `novelty_gate/gate.txt` 佔位符變數**，完美避開 `PF-19`。
- **本地模型友好模式（`local_friendly=True`，見 Phase 5A）**：進一步免除額外的 LLM `novelty_gate` 呼叫，改以純零耗時確定性檢查防截斷與系統文字外洩，為單槽本地模型省下 1–2 次呼叫。

### 2C. `_maybe_defer_reply`（忙碌延後）豁免
- 於 `chat_service.py::_maybe_defer_reply` 開頭，若 `content_mode is MessageContentMode.NSFW`，直接回傳 `None`（不觸發忙碌延後）。

---

## 6. Phase 3：NSFW 獨立採樣參數（補完原 §7，零 migration）

1. **`NsfwModeTarget.sampling: SamplingOverrides | None = None`**（復用 `contracts/llm.py::SamplingOverrides`：`temperature`、`top_p`、`presence_penalty`、`frequency_penalty`），存於既有 `preferences["nsfw_mode_target"]["sampling"]`（缺鍵即 `None`）。
2. **`ChatService._resolve_sampling_overrides`**：NSFW 主聊天 prose 優先採用 `nsfw_target.sampling`（若設定且非空）；未設定則退回全站 `site.llm_sampling` 或連線預設；**絕不套用於**結構化 JSON 呼叫（`register_profile`、`novelty_gate`、`post_turn`、`nsfw_safe_summary`）。
3. **API（`api/routes/nsfw_mode.py`）**：`sampling` 欄位採 absent = 保留舊值、`null`/全欄 `null` = 清除；驗證上下界（`temperature: 0.0–2.0`、`top_p: 0.0–1.0`、`presence_penalty` / `frequency_penalty: -2.0–2.0`）。
4. **Admin UI（`NsfwModeTargetSetting.vue`）**：新增 4 欄可留空數字輸入與說明＋3 語系 i18n。

---

## 7. Phase 4：安全摘要可靠性（`PF-08`）與 Telegram `/nsfw` 指令

> `Q1` 與 `Q4` 已確認：4A 與 4B 皆納入實作。

### 4A. 安全摘要重試與診斷觀測（`PF-08`）
- `LLMNsfwSafeSummarizer` 改從 `dialogue/nsfw_safe_summary.txt` 載入模板。
- `model.generate(...)` 遇暫時性例外時進行 **1 次**短暫退避重試（`0.5s`）；仍失敗或回空字串時維持 **fail-closed** 回傳 `""`（絕不洩漏原文）。
- 寫入 `event("nsfw.safe_summary", character_id=..., outcome="ok"|"empty"|"failed", retried=..., latency_ms=..., mode="batched"|"single")`，不記錄原文或摘要內容。

### 4B. Telegram（及授權私聊）`/nsfw` 指令
- 於 `MessagingDispatcher.handle_inbound` 通過 `account.enabled`、`account.is_sender_allowed(message.sender_ref)`、`binding.enabled` 驗證**之後**攔截精確指令（去除前後空白、大小寫不敏感，支援 `messaging` 與 `stage` 雙通道）：
  - `/nsfw`：查詢目前狀態（已開啟剩餘幾分鐘／已關閉／尚未設定 target）。
  - `/nsfw on`：開啟或續命（雲端模式拒絕；未設定 target 提示至 Admin 設定）。
  - `/nsfw off`：關閉 NSFW mode。
- **不寫入 `messages` 對話歷史、不觸發 LLM 回合、不觸發 `post_turn`**；直接回覆簡短本地化系統提示（`zh-TW` / `zh-CN` / `en`）。

---

## 8. Phase 5：本地單排程模型友好化（Local-Friendly Mode，零 migration）

> 本階段針對「本地 GPU 單一排程無法並發、有限上下文（8K–16K）、非串流容易 output timeout」設計，全部控制欄位均放在 `NsfwModeTarget`（`preferences["nsfw_mode_target"]` JSON，缺鍵維持預設值，**零 DB migration**）。

### 8.1 5A：呼叫量瘦身（單輪從 **7–13 次** 壓至 **2–3 次**）

當 `content_mode == NSFW` 且 `local_friendly == True` 時：

| 呼叫項目 | 原行為 | 本地友好模式行為 | 省下呼叫 |
|---|---|---|---|
| `persona_curiosity` | Wave 2 與 `register_profile` 並發 | **跳過呼叫**（輸出在 NSFW 已靜音） | −1（且消滅並發） |
| `register_profile` | Wave 2 前台阻塞 | **跳過呼叫**（NSFW 已有明確取向） | −1（前台提速） |
| `idle_drift` | Pre-turn 前台阻塞 | **跳過呼叫**（避免開局先扣心情＋卡頓） | −1 |
| `dialogue_summary`（無 checkpoint fallback） | Pre-turn 前台阻塞 | **跳過呼叫**（直接保留最新 `max_history_messages` 則原文） | −1 |
| `novelty_gate` | 前台阻塞（1–2 次） | **改純零耗時程式檢查**（截斷／系統外洩），不打本地 LLM | −1 至 −2 |
| `nsfw_safe_summary` | `asyncio.gather` **2 筆並發**（user + assistant） | **合併為 1 筆 JSON 呼叫**（同時產出 `user_summary` 與 `assistant_summary`；JSON 解析失敗才退回串行單筆） | −1（且消滅並發） |
| `outcome_claim_audit` | 背景 fire-and-forget | 無工具呼叫時**跳過** | −1 |
| `chat_repetition_check` | 背景 fire-and-forget | NSFW 回合**跳過** | −1 |
| `_do_post_turn` 子呼叫 | `post_turn` + `persona_extract` + `address_preference_observer` + `prompt_material_digest` | 僅保留核心 `post_turn` 主記憶抽取（守護關係不可逆），其餘 NSFW 回合**跳過** | −3 |

**瘦身結果**：單一 NSFW 回合在本地 GPU 上的總呼叫量從 **7–13 次（多組並發）** 壓縮為 **3 次（完全串行，且僅 1 次在前台關鍵路徑上）**：
1. 前台：`chat` 主生成（×1）
2. 背景（低優先、讓路前台）：合併版 `nsfw_safe_summary`（×1）
3. 背景（低優先、讓路前台）：核心 `post_turn` 主記憶抽取（×1）

### 8.2 5B：單槽排程鎖與前台優先（`NsfwLocalExecutionGate`）

- 新增 `src/kokoro_link/application/services/nsfw_local_gate.py`，透過既有的 `runtime_settings` 資料表做**短 transaction CAS Lease**（`locked_until` + `owner_token` + `fg_active_until`，與現有 `TurnLease` 同模式；非 PG／測試環境退回 `asyncio.Lock`）。
  - **刻意避免長時間持有 session-level `pg_advisory_lock`**，以免慢速本地生成期間長期佔用 SQLAlchemy DB 連線池。
- 行為規則：
  1. **前台優先標記**：前台主聊天（`app` / `connector`）進入本地 NSFW 生成前，立即寫入 `fg_active_until = now + request_timeout_seconds`；生成結束於 `finally` 清除。
  2. **背景讓路與延遲**：背景 `nsfw_safe_summary` 與 `worker` 的 NSFW `post_turn` 啟動前先延遲 **`4 秒`**，並檢查 `fg_active_until` 與單槽 lease；若前台正在跑或玩家已送出下一輪，背景先等待／讓路，絕不與前台搶 GPU！
  3. **任何時刻最多 1 筆請求**（跨 `app`、`connector`、`worker` 進程）送往本地 NSFW 模型；lease TTL 設為 `request_timeout_seconds + 30s`，防止程序異常當掉時死鎖。
- **注意**：`local_friendly == False` 時不啟用單槽鎖，對雲端或支援高並發的 NSFW API 零額外等待。

### 8.3 5C：上下文精簡（Local Lean Context Profile，減量 **50–60%** 且保留 KV-Cache）

當 `content_mode == NSFW` 且 `local_friendly == True` 時，組裝精簡版 NSFW prompt（**目標輸入 `4,500–7,500 chars` / 約 `2,800–4,800 tokens`**，即使 8K 上下文的本地模型也游刃有餘）：

- **保留（核心人設、關係不可逆與親密沉浸）**：
  - `stable_prefix`（連續 NSFW 回合逐位元組不變，最大化 llama.cpp / LM Studio / Ollama KV cache 命中率）：
    - `operator_language`、`operator_identity`、`address_change`、`player_persona_note`、`operator_persona`
    - `character_profile`、`disposition`、`personality_type`、`register`、`phrase_habit`
    - **精簡版 `core_principles_nsfw_lean`**（僅保留脆弱保護＋明確停止紅線＋核心去 AI 腔 3 條，約 `500 chars`，省下約 `1,680 chars`）
  - `volatile_turn`：
    - `presence_frame`、`intimacy_directive`（同場／文字版）
    - `character_state`、`state_behavior`（裸數字＋`nsfw_boundary_line`）
    - `timing`、`schedule`（**僅保留「當前進行中活動」與地點**）
    - `older_dialogue_summary`、`recent_dialogue`（上限 `max_history_messages`，預設最新 **12 則**原文，配合 32K resident KV cache）
    - `relationship_milestones`、`memory`（上限 `max_memories`，預設 top **8** 筆）、`initial_relationship`
    - `latest_user_message`、`character_voice_anchor`
    - 精簡版 `instructions_footer` ＋ `nsfw_footer_anchor`
- **略過（省下 `6,500–8,000+ chars`）**：
  - `knowledge_boundary`（`1,004`）、`health_care`（`560`）、`emotional_overload_rules`（`617`）
  - `today_scene` / `story_arc` / `story_events` / `arc_history`（`1,356`）
  - `world_event_context` / `world_event_recall` / `weather` / `calendar`（`700`）
  - `upcoming_days` / `completed_today` / `pending_invites` / `recent_proactive` / `recent_feed`（`683`）
  - `persona_curiosity` / `open_loops` / `due_promises` / `diversity_evidence` / `self_repetition` / `recent_self_lines` / `persona_self_check`（`702`）
  - `peer_roster`、`companion_roster`、未使用的 `tools` schema（約 `1,500`）

> 安全性說明：精簡版僅影響 `content_mode == NSFW` **且** `local_friendly == True` 的主聊天生成；**NORMAL 回合完全不變**，所有既有 `prompt_golden` 快照零 diff。

### 8.4 5D：Output Timeout 防護與解鎖真串流

1. **停用生圖／無有效工具時解鎖真串流**：
   - 當 `content_mode == NSFW` 且 `nsfw_target.image_profile_id is None` 時，`_describe_tools` 濾除生圖工具。
   - 若 `local_friendly == True`，進一步在 NSFW 主聊天略過非必要工具描述（除非該角色有明確必要工具），使 WebUI 直接走 `stream_generate` **真串流**，不再被迫進入阻塞的 `_generate_reply_with_tools`！
   - 效果：玩家立刻看到逐字輸出、SSE `: heartbeat` 持續保活、不再受單一長輸出阻塞 `read=300s` 總逾時限制，同時省下約 `1,500 chars` 的 tool schema。
2. **`NsfwModeTarget` 新增可選本地調校欄位**（Admin UI 可留空）：

| 欄位 | 型別與預設 | 驗證範圍 | 用途 |
|---|---|---|---|
| `local_friendly` | `bool = False` | boolean | 啟用 Phase 5 全部本地單排程友好優化 |
| `max_tokens` | `int \| None = None` | `128–8192` | 單輪輸出上限（本地建議 `1024–1536`，防輸出失控超時） |
| `request_timeout_seconds` | `int \| None = None` | `60–900` | 覆寫 `OpenAICompatibleChatModel` 單次 `read` timeout（留空維持 `300s`） |
| `max_history_messages` | `int \| None = None` | `4–16` | `local_friendly` 精簡模式保留最新幾則原文（留空預設 `12`） |
| `max_memories` | `int \| None = None` | `0–10` | `local_friendly` 精簡模式保留幾筆長期記憶（留空預設 `8`） |

> **實機建議參數（針對 `qwen3.8-flash-next-sc117-abliterated-iq3_xxs` / Strata 32K resident KV）：**
> - `reasoning` 覆寫：**關閉**（或 `low`／小預算 `512–1024`，避免預設 6,000 thinking tokens 塞爆 `read=300s` 與過度自我審視）
> - `max_tokens`：`1024–1536`
> - `sampling`：`temperature=0.85–0.95`、`top_p=0.90–0.95`、`presence_penalty=0.2–0.4`（`IQ3_XXS` 不宜設過高 `frequency_penalty`，以免破壞中文用詞流暢度）

3. **`OpenAICompatibleChatModel` 覆寫機制**：
   - 新增 `with_runtime_overrides(max_tokens=..., read_timeout_seconds=...)` clone 方法（與既有 `with_sampling_overrides` 同模式，共享 `_quirks_by_model` 與 `_warned_once`）。
   - 當 `request_timeout_seconds > 300` 時，同步將該回合傳給 `TurnStreamRelay` 的 detach watchdog 上限提高為 `max(DETACHED_TURN_TIMEOUT_SECONDS, request_timeout_seconds)`，避免 relay 提早取消慢速本地生成。

---

## 9. 受影響元件與檔案清冊

| 類別 | 檔案 | 變動摘要 |
|---|---|---|
| Prompt 模板（新） | `src/kokoro_link/data/prompts/chat/nsfw_intimacy_stage.txt` | 同場女性向主動引領＋前戲／官能刺激取向 |
| Prompt 模板（新） | `src/kokoro_link/data/prompts/chat/nsfw_intimacy_messaging.txt` | 純文字訊息撩撥＋隔空前戲取向 |
| Prompt 模板（新） | `src/kokoro_link/data/prompts/chat/nsfw_boundary_line.txt` | NSFW 互動界線（聲明優先序） |
| Prompt 模板（新） | `src/kokoro_link/data/prompts/chat/nsfw_footer_anchor_stage.txt` | 同場尾端 recency 錨點（含前戲強化） |
| Prompt 模板（新） | `src/kokoro_link/data/prompts/chat/nsfw_footer_anchor_messaging.txt` | 純文字尾端 recency 錨點 |
| Prompt 模板（新） | `src/kokoro_link/data/prompts/dialogue/nsfw_safe_summary.txt` | 安全摘要 prompt 搬移 |
| Prompt 註冊 | `src/kokoro_link/infrastructure/prompts/registry.py` | 註冊上述 6 份模板 |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/sections/intimacy.py` | 依 `stage`/`messaging` 載入模板 |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/sections/state.py` | NSFW 狀態裸數字＋載入界線模板 |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` | NSFW `presence_frame`／格式微調、尾端錨點、`persona_curiosity`／`open_loops` 靜音、精簡模式支援 |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/sections/schedule.py` | NSFW `due_promises` 靜音、精簡模式僅留當前活動 |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/sections/identity.py` | `core_principles` 精簡 NSFW 變體（僅 `local_friendly=True`） |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/register_blocks.py` | NSFW 輕量語域行 |
| Prompt 組裝 | `src/kokoro_link/infrastructure/prompt/default.py`、`sections/context.py`、`sections/registry.py` | 傳遞 `local_friendly` / `max_history_messages` / `max_memories`（預設維持 `False` / `None`） |
| 服務／管線 | `src/kokoro_link/application/services/nsfw_mode.py` | `NsfwModeTarget` 新增 `sampling`、`local_friendly`、`max_tokens`、`request_timeout_seconds`、`max_history_messages`、`max_memories` |
| 服務／管線 | `src/kokoro_link/application/services/nsfw_local_gate.py`（新） | 跨進程單槽 CAS lease＋前台優先標記＋背景讓路 |
| 服務／管線 | `src/kokoro_link/application/services/chat_service.py` | `register_profile` NSFW 註記、`_maybe_defer_reply` 豁免、`novelty_gate` `content_mode`、`_resolve_sampling_overrides` NSFW 優先、停圖濾工具解鎖串流、呼叫瘦身、串流 watchdog 動態上限、合併摘要接線 |
| 服務／管線 | `src/kokoro_link/application/services/chat_turn_aux.py` | `local_friendly` 跳過 `persona_curiosity` 與 `register_profile` |
| 服務／管線 | `src/kokoro_link/contracts/novelty_gate.py` | `NoveltyGateContext.content_mode` |
| 服務／管線 | `src/kokoro_link/infrastructure/dialogue/llm_safe_summary.py` | 模板載入、1 次重試、診斷事件（`PF-08`）、單次合併 JSON 摘要 |
| 服務／管線 | `src/kokoro_link/infrastructure/llm/openai_compatible.py` | `with_runtime_overrides(max_tokens=..., read_timeout_seconds=...)` |
| 服務／管線 | `src/kokoro_link/application/services/chat_stream_relay.py` | 支援單回合動態 detach watchdog 上限 |
| 服務／管線 | `src/kokoro_link/application/services/messaging_dispatcher.py`、`src/kokoro_link/bootstrap/container.py` | 授權後攔截 `/nsfw` 指令（4B） |
| API | `src/kokoro_link/api/routes/nsfw_mode.py` | `sampling` ＋ `local_friendly` 等欄位驗證與 absent/null 向後相容 |
| Frontend | `frontend/src/utils/api/system.ts`、`frontend/src/components/NsfwModeTargetSetting.vue`、`frontend/src/i18n/locales/*` | Admin NSFW 目標卡片新增「採樣覆寫」＋「本地單排程模型友好設定」區塊 |
| 測試 | `tests/unit/test_intimacy_directive_section.py`、`tests/unit/prompt_golden/*`、`tests/unit/test_nsfw_mode_*.py`、`tests/unit/test_nsfw_local_gate.py`（新）、`tests/unit/test_novelty_gate*.py`、`tests/unit/test_prompt_customization_service.py` 等 | 完整回歸與新測試 |
| 文件 | `docs/atlas/domains/nsfw.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`PENDING_FIXES.md`（移除 `PF-08`）、`IDEAS_BACKLOG.md` | 實作完成後同 commit 同步 |

---

## 10. 遷移、相容性與風險控制

1. **零 DB migration**：所有新增欄位寫入既有 `preferences["nsfw_mode_target"]` JSON；缺鍵全部走舊預設（`sampling=None`, `local_friendly=False`, `max_tokens=None`, `request_timeout_seconds=None`, `max_history_messages=None`, `max_memories=None`）。
2. **`PF-19` 避坑**：新增 6 份模板皆為全新邏輯名稱；**刻意不新增** `register/profiler.txt` 與 `novelty_gate/gate.txt` 佔位符變數，不影響既有自訂覆寫。
3. **API 向後相容**：舊版 SPA 快取存檔時若未帶新欄位，後端保留既有儲存值，不靜默清除。
4. **DB 連線池安全**：`NsfwLocalExecutionGate` 使用短 transaction CAS lease（比照 `TurnLease`），絕不在慢速 LLM 生成期間長佔 DB 連線。
5. **風險與緩解**：
   - **主動性與前戲過衝變成忽略拒絕**：Stage 與 Messaging 兩份模板均明確保留「明確拒絕且退開／無迎合訊號即停止」紅線與角色卡 `boundaries`。
   - **本地精簡上下文遺忘關鍵記憶**：仍保留 `relationship_milestones`、`initial_relationship`、top `8`（可調）長期記憶與最新 `12`（可調）則原文，確保親密關係起點與角色人設完整。
   - **合併 JSON 摘要偶發格式壞掉**：解析失敗時自動退回串行單筆摘要，再失敗則 fail-closed 回 `""` 並記錄診斷事件。
   - **單槽鎖導致死鎖**：CAS lease 帶 `locked_until` TTL 與 `finally` 釋放，即使進程崩潰也會在到期後自動解鎖。

---

## 11. 測試與驗證計畫

| # | 測試項目 | 預期結果 |
|---|---|---|
| T1 | `tests/unit/prompt_golden/` 所有 NORMAL 案例 | **byte-identical，零 diff** |
| T2 | 更新 `nsfw_intimacy_directive`（stage）與新增 `nsfw_messaging` golden 案例 | `stage` 含「主動引領」「前戲與身體官能刺激」「性格化主動」「尾端提醒」且無寫死第三人稱「她」；`messaging` 無 `*...*` 動作指令 |
| T3 | `state_behavior` NSFW 變體測試 | 四項數值為裸數字；界線行載入自 `chat/nsfw_boundary_line` |
| T4 | `register_blocks` NSFW 測試 | 不輸出「手機聊天口吻」「溫柔必須賺得」「不要把日常小事升格」；NORMAL 不變 |
| T5 | 干擾段靜音測試 | NSFW 時 `persona_curiosity`、`open_loops`、`due_promises` 為 `[]` |
| T6 | `_maybe_defer_reply` NSFW 豁免測試 | 高 `busy_score` 下 NSFW 回合回 `None` |
| T7 | `novelty_gate` NSFW 測試（`Q3=Option A`） | 一般 NSFW 僅檢硬失敗軸；`local_friendly=True` 不發 LLM 呼叫改確定性檢查 |
| T8 | `NsfwModeTarget` 新欄位與 API 測試 | absent 保留舊值、`null` 清除、越界值回 422、JSON 缺鍵相容、sampling 不套用於非 prose 呼叫 |
| T9 | `LLMNsfwSafeSummarizer` 測試（4A + 5A） | 例外重試 1 次；兩次失敗 fail-closed 回 `""` 且記事件；合併 JSON 單次產出雙摘要、解析失敗退回串行 |
| T10 | `MessagingDispatcher` `/nsfw` 指令測試（4B） | 未授權／雲端被拒；授權後 `/nsfw`、`/nsfw on`、`/nsfw off` 正確且不寫入 `messages` |
| T11 | `test_prompt_customization_service.py` ＋ `npm run build` ＋ `atlas_check.py` ＋ `fork_delta_check.py` | 全數通過、0 errors |
| T12 | 本地友好呼叫瘦身測試（5A） | `local_friendly=True` NSFW 回合跳過 `persona_curiosity`、`register_profile`、`idle_drift`、`dialogue_summary`、`novelty_gate`、`outcome_claim_audit`、`repetition_check`、`persona_extract`、`address_preference_observer`、`material_digest`，並發為 0 |
| T13 | `NsfwLocalExecutionGate` 測試（5B） | 跨任務互斥最多 1 槽；`fg_active` 期間背景讓路；TTL 到期自動解鎖 |
| T14 | 精簡上下文測試（5C） | `local_friendly=True` NSFW 較完整版縮減 ≥ 45% 字元，保留核心人設／記憶／近期原文與 `intimacy_directive`，且連續回合 `stable_prefix` 穩定 |
| T15 | 停圖解鎖串流測試（5D） | `image_profile_id=None` 時 NSFW 回合濾除生圖工具並走串流路徑 |
| T16 | `OpenAICompatibleChatModel.with_runtime_overrides` 與 relay watchdog 測試（5D） | payload 正確套用 `max_tokens`、httpx `read` timeout 正確套用且共享 `_quirks_by_model`；relay watchdog 隨上限拉長 |

---

## 12. 實作順序清單與確認事項

**部署狀態：** Not started — `Q1`–`Q5` 與 `L1` 已定案；`L2` 已依實機 32K resident KV 調整為 `12/8`、Prompt 已精煉為 `IQ3_XXS` 高密度版。等待 owner 最後確認即可開始 Phase 1 → 5 全期實作。

### 已定案決策（2026-12-25 owner 回覆）
- `Q1`：**Phase 1–3 ＋ 4A ＋ 4B 全部納入**
- `Q2`：**加強前戲與女性玩家的身體官能刺激**（已精煉至 §4.1 `IQ3_XXS` 友好高密度版）
- `Q3`：**Option A**（一般 NSFW 僅檢查硬失敗軸；`local_friendly=True` 進一步免 LLM 改確定性檢查）
- `Q4`：**OK**（`/nsfw`、`/nsfw on`、`/nsfw off`，支援 `messaging` 與 `stage` 雙通道）
- `Q5`：**維持預設 30 分鐘不變**
- `L1`：**OK**（Phase 5 四項全做，由 Admin UI `local_friendly` 開關控制，預設 `false`）
- `L2`：**依實機 32K resident KV 調整為最新 `12 則原文 ＋ 8 筆記憶`**（後台仍可自調 `4–16` / `0–10`）

### 最後確認點
- **`L3`**：確認 §4.1 精煉後的 `IQ3_XXS` 友好高密度版 Prompt（保留完整主動引領、前戲與身體官能刺激、性格化不 OOC）是否 OK？確認後立刻開始 Phase 1 → 5 實作。

### 實作順序清單
1. [x] 確認 `L1`–`L3`，更新本文件 `Status: Approved`
2. [x] Phase 1：6 份模板＋`registry.py`＋`intimacy.py`／`state.py`／`dialogue.py`／`register_blocks.py`／`chat_service.py` 註記（T1–T4）
3. [x] Phase 2：干擾段靜音＋`novelty_gate` Option A＋`_maybe_defer_reply` 豁免（T5–T7）
4. [x] Phase 3 + 5D：`NsfwModeTarget` 新欄位（`sampling` + `local_friendly` + `max_tokens` + `request_timeout_seconds` + `max_history_messages` + `max_memories`）、`openai_compatible.py`、`api/routes/chat.py` relay watchdog 連動、API、Frontend UI ＋ 3 語系 i18n（T8, T15, T16）
5. [x] Phase 4A + 5A/5B/5C：`llm_safe_summary.py`（模板＋重試＋事件＋合併 JSON）、`nsfw_local_gate.py`、`chat_turn_aux.py`、精簡 context profile（T9, T12–T14；`nsfw_local_lean` 由 `13,306` 縮至 `5,229` chars）
6. [x] Phase 4B：`messaging_dispatcher.py` `/nsfw` 指令與 `container.py` 接線（T10）
7. [x] 更新 `docs/atlas/domains/nsfw.md`、`FORK_DELTA.md`（`F-39`）、`FEATURE_MANUAL.md`、`PENDING_FIXES.md`（移除 `PF-08`）、`IDEAS_BACKLOG.md`
8. [x] 執行全部測試集、`atlas_check.py`、`fork_delta_check.py`、`frontend npm run build`
9. [ ] 依 `AGENTS.md` standing authorization 提交 scoped `local:` commit、push `local/customizations`、等待 GHCR 發佈、部署 Coolify 四個 app 角色並完成健康／登入／媒體／heartbeat 驗證
