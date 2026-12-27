# 角色說話多樣性與自然語感修正設計（I-45）

- **Status:** Phase A–E Deployed（`1736f24`）；Phase F Deployed（`be32ccb`）；Phase G Deployed（`f199db8`）；**Phase G 補丁 Deployed & Verified（`f631bba`，2026-12-20）**；**Phase H Approved（選項 A：`H1`–`H4` 正向優先＋保守門檻，實作中，2026-12-27，by Antigravity）**
- **Backlog ID:** `I-45`
- **Owner Authorization（2026-12-19）：**
  1. 範圍全做（Phase A + B + C + D + E 全部納入本次設計）。
  2. Phase D（採樣參數、重試昇溫與模型對照）納入本次設計。
  3. 已預先授權於 Phase A 部署時清理線上 Jc 重複／泛用之 `phrase_habit` 資料列（仍於執行前再次核對列內容與範圍）。
- **Baseline Commit:** `7b79b10`
- **Data Source:** `C:\Entertainment\yuralume\reviews\2026-12-19-coherence`（唯讀 7 天統計：去重後 353 則角色發言＝60 則主動訊息＋195 則 Telegram 一般聊天＋98 則 Telegram 同場；294 份聊天 Prompt、58 份主動訊息 Prompt）
- **Created:** 2026-12-19 `(by Antigravity)`

> **隱私原則：** 本文件僅記錄彙總統計、抽象語言模式名稱、程式碼位置與設計決策，**不包含**任何原始對話逐字稿、私密訊息內容、資料庫列或憑證。

---

## 1. 問題現況與 7 天量化證據

### 1.1 品質守門整體結果

| 介面 | 樣本數 | 主生成模型 | 守門結果摘要 | 主要命中軸 |
|---|---:|---|---|---|
| 聊天回合（Telegram＋同場） | 294 輪 | `deepseek-v4-pro` | `novelty_gate`（`gpt-6.1-sol`）共 **153/294（52.0%）** 落入 `soft_published_best_effort`（12/19 當日 12/17＝71%）；僅重試 1 次且不複審 | `formulaic` 94、`imagery_relapse` 90、`lacks_novelty` 80 |
| 主動訊息 | 59 則（含重試） | 主動決策模型 | `reply_quality_gate` 有 **19 則** `soft_published_best_effort`、14 則 `soft_recovered`、24 則 `pass` | `lacks_novelty` 20、`formulaic` 19、`register_mismatch` 11 |

### 1.2 三大介面結構性重複摘要

| 介面 | 去重樣本 | 核心重複型態 | 關鍵實測指標 |
|---|---:|---|---|
| **主動訊息** | 60 則 | 固定「稱呼＋剛看到／做完某事＋省略號感想＋二選一問句」填空骨架 | 68.3% 以暱稱起手（81.7% 含暱稱）、76.7% 含省略號 `……`、48.3% 問句收尾（21.7% 為「A 還是 B？」二選一）、40.0%「剛…」起手、字數變異係數 **CV=0.17**（均 61.2 字，std 10.5）、同日同 `story_event` 曾重複發送 2 次 |
| **Telegram 一般聊天** | 195 則 | 固定「兩段報備體＋『啦』尾＋寵物近況」 | **75.9%**（148/195）鎖死剛好 2 段（`I-42` 上線前 78%、後 75%）、32.3% 帶「啦」、25.6% 提及同一個配角（貓）、25.1%「剛…」近況報備、10.3% 反射式接話起手；與主動相反，問句收尾僅 **2.1%**（4/195） |
| **Telegram 同場** | 98 則 | 固定「動作／台詞三明治」與重複身體戲碼 | 90%（88/98）含 `*動作*`、**69%**（68/98）為多段交錯（`D-A-D`／`A-D-A-D` 為主）、重複「撈進懷裡／圈住」「下巴抵頭頂／埋髮頂」「停／頓了一下」、掌控式禁制收尾 10.2%（10/98）、配角出現 23.5%、茶／水壺意象 7.1% |

### 1.3 額外語感與「AI 腔」問題（2026-12-19 owner 補充）

對照 7 天語料，以下問題確實反覆出現，須一併納入設計根治：

1. **反物理的擬人／英譯動詞**：描寫視線、動作、氣體、情緒時套用不符物理常理或英譯感重的動詞（抽象型態：視線「落回／佔住」、熱氣「漫開」、把情緒「接住」等）。
2. **緊張／保護戲的慣用罐頭詞**：每逢緊張、照顧或親密保護情境就反覆撈同一組固定詞彙（如指節、收緊手臂、下意識、發冷、硬扛、撐不住；7 天檢出 11 則）。
3. **遊戲數值說明般的對偶公式句**：慣用「多一次 X，就多一分 Y」「少一點 X 都不行」「越 X 越 Y」「不是 X，而是 Y」等量化／對仗句式，讀起來像系統數值說明而非人話（7 天檢出 4 則＋`不是…而是…` 類對照句）。
4. **八類 AI 腔病症**：
   - **語序怪**：長定語堆積、英譯從句順序、不符合中文自然口語語序。
   - **緊張罐頭詞**：見上第 2 點。
   - **官僚／系統拼裝詞**：把流程／企劃／遊戲系統詞硬套進日常與感情對話（抽象型態：指令、申請、簽收、驗收、歸位、補考、額度、配置、處理方式等；7 天檢出 **22 則**）。
   - **水點評**：替剛說完或剛發生的互動補一句空洞的旁觀價值總結。
   - **裝酷說教**：端架子講道理（「說到底…」）或靠空洞禁制句（「不準…」「別想…」）硬演強勢。
   - **盤點式排比**：動不動湊「A、B、C」三連頓號或工整三連短句（7 天檢出 6 則）。
   - **抽象擠壓**：把具體的感受與畫面壓縮成空殼抽象名詞（如「踏實感」「存在感」「安全感」「儀式感」「留白」「沉澱」「重量」）。
   - **硬抖機靈**：每輪強行塞比喻、雙關或冷幽默包袱，缺少平實自然的接話空間。

---

## 2. 六大根因（結構對照見 Atlas）

詳細呼叫序與程式碼實況已同步至 [chat-turn.md](docs/atlas/flows/chat-turn.md) 與 [proactive-message.md](docs/atlas/flows/proactive-message.md)，此處僅摘要六條根因：

1. **`phrase_habit` 自我強化迴圈＋重複寫入**：`behavioral_pattern_service.py::_observe_phrase_habits` 與 `llm_phrase_habit_extractor.py::LLMPhraseHabitExtractor` 寫入 `behavioral_patterns`，再由 `sections/identity.py::_render_phrase_habit_block` 置於快取前綴內每輪渲染「可自然延續」。因僅作精確字串去重（未正規化 `「」`/`『』` 引號），同一個單字語尾助詞被重複寫入兩條，造成「Prompt 頂部每輪鼓勵重複語助詞與暱稱，底部 `self_repetition` 每輪要求停止」。
2. **`retry_directive` 排序與強制細節尾句，與 `instructions_footer` 左右互搏**：`sections/order.py::SECTION_ORDER` 將 `retry_directive` 排在 `instructions_footer` 之前；`sections/dialogue.py::_render_retry_directive_block` 不分失敗軸固定要求「本輪務必帶出至少一件具體的新事、細節、想法或反應」，誘發模型條件反射在第二段塞入「剛…」報備；同時尾端的 `instructions_footer`（`_render_response_format_instruction`）對 Telegram 舉了「我剛剛在整理相簿」字面範例並建議空白行拆短訊息，對 Stage 要求「數個連續具體動作…台詞與動作交錯…分成數個適中段落」，直接覆蓋重試修正。
3. **22,000 字 Prompt 內重複貼上舊回覆原文與雙份 `self_repetition_hint`**：同一批近期發言同時出現在 `recent_dialogue`、`recent_self_lines`、`material_digest`、`recent_proactive`；`self_repetition_hint` 又在 `self_repetition` 與 `diversity_evidence`（`register_blocks.py::render_diversity_evidence_block`）連印兩遍。超長上下文＋重複負面禁令引發近因模仿與粉紅大象效應；且 `reply_evidence.py::_cadence_evidence_lines` 目前僅觀測連續問句、前 2 字開場與字數 CV `< 0.15`，盲視 2 段式、多段動作交錯、高頻助詞／省略號與重複配角。
4. **主動訊息完全漏接 `I-42`**：`data/prompts/proactive/decider_instructions_style.txt` 僅 1 行；`proactive_dispatcher.py::_proactive_gate_context`（及 L4679）硬編 `self_repetition_hint=""`；主動側 `diversity_evidence` 未計算 embedding 自相似；`decider_instructions.txt` 的 40–80 字窄幅＋「開放鉤子／直接問小問題」把主動訊息壓成 60 字二選一模板；當日已發送的 `story_events` 亦未標記消耗。
5. **角色卡 `speaking_style` 靜態過度泛化**：設定中提及「緊張時會以省略號、停頓…」未嚴格限定情境，被模型泛化為日常與主動訊息的預設標點。
6. **採樣層零多樣性控制且重試不調參、不複審**：`infrastructure/llm/openai_compatible.py::_build_payload` 預設不傳 `temperature`、`top_p`、`presence_penalty`、`frequency_penalty`；`OutputQualityOrchestrator` 於 `OutputQualityPolicy.CHAT_BEST_EFFORT` 下僅重試 1 次且沿用同採樣參數、不複審直接放行。

---

## 3. 同意範圍與明確非目標

### 3.1 本次範圍（Scope）
- **Phase A**：拆除 `phrase_habit` 自我強化迴圈＋`retry_directive`/`instructions_footer` 優先序與格式指引重整＋消除雙重貼上與縮減逐字模仿＋清理線上 Jc 重複／泛用 `phrase_habit` 資料列。
- **Phase B**：補齊主動訊息反重複鏈路、主動開場形狀正向輪換、同日 `story_events` 防重複消耗。
- **Phase C**：擴充 `cadence_evidence_lines` 實戰觀測指標、`self_repetition/extractor.txt` 改為「禁止＋正向替代形態」並評估快取跨進程共享。
- **Phase D**：新增 `SamplingOverrides` 支援採樣參數與重試自動昇溫、建立模型 A/B 對照方案、提供 Jc 角色卡 `speaking_style` 建議文案。
- **Phase E**：建立涵蓋全部 11 項語感／AI 腔問題的三層寫作紀律（生成側＋偵測側＋守門側）。
- 全部 **零 DB schema migration**。

### 3.2 明確非目標（Non-Goals）
- 不新增 Alembic migration 或更改資料庫表結構。
- 不實作違反 LLM-first 原則的字面黑名單硬攔截或正則替換回覆正文。
- 不改動 NSFW 路由邏輯與安全紅線。
- 不修改既有歷史對話訊息、長期記憶、`schedules` 或 `character_operator_relationship_seeds`。
- 本設計文件階段**不**修改任何 `src/`、`frontend/`、`alembic/` 或生產資料。

---

## 4. 不可變資料與安全規則

1. **KV-cache 前綴邊界**：維持 `sections/order.py::PREFIX_BOUNDARY_SECTION = "presence_frame"`；除非 `Q1` 明確選定方案 B，不得將每輪變動欄位塞回前綴區。
2. **`behavioral_patterns` 清理邊界**：線上資料清理僅針對角色 Jc 之 `kind='phrase_habit'` 的重複／泛用稱呼列，不碰其他 `kind`、其他角色或其他表；執行前先唯讀列出目標列與 `id`，確認後再清理並留存非敏感紀錄。
3. **採樣參數作用範圍隔離**：`SamplingOverrides` **僅**套用於玩家可見之對話生成與主動訊息組稿路徑，嚴禁套用至結構化 JSON 抽取／裁判呼叫（`post_turn`、`novelty_gate`、`register_profile`、`persona_curiosity`、`self_repetition`、`phrase_habit` 等）。
4. **上游相容降級**：仰賴既有 `OpenAICompatibleChatModel._quirks_by_model.dropped_params`，若上游供應商拒收 `presence_penalty`／`frequency_penalty`，自動記下並於後續呼叫剔除，不致造成回合失敗。
5. **黃金快照同步**：所有影響 Chat Prompt 的改動須於實作完成時同步重生並審查 `tests/unit/prompt_golden/` 快照。

---

## 5. 五階段詳細設計（Phase A–E）

### Phase A：拆除自我強化口頭禪與 Prompt 左右互搏

#### A1. `phrase_habit` 去重、淨化與高頻冷卻
- **正規化去重函式**：於 `llm_phrase_habit_extractor.py` 建立 canonical key helper（統一 `「」『』""''` 為一致形式、去除多餘空白與標點變體），用於抽取去重與 `behavioral_pattern_service.py` 寫入前去重。
- **抽取器 Prompt 淨化**（`LLMPhraseHabitExtractor`）：
  - 明文排除「純稱呼對方」（已由 `address_preference` 獨立管理，禁止重複寫入 `phrase_habit`）。
  - 明文排除單一泛用中文語尾助詞（如裸的「啦」「呢」「吧」「喔」），除非是該角色獨有且穩定的複合口頭禪。
- **讀取端淨化與冷卻**（`chat_service.py::_load_phrase_habit_lines`＋`sections/identity.py::_render_phrase_habit_block`）：
  - 讀取時再執行一次 canonical 去重與泛稱呼／單字助詞過濾。
  - **高頻冷卻抑制**（見 §10 `Q1`）：當某條習慣對應字詞在近 8 輪角色發言出現頻率 ≥ 35%，或已被 `self_repetition_hint` 點名時，本輪暫時不鼓勵該習慣（方案 A 維持前綴快取並於 volatile 區追加覆寫提示；方案 B 移至 `presence_frame` 後直接隱藏）。
- **線上既有資料清理（已獲授權）**：
  - Phase A 部署時，針對 Jc 的 `behavioral_patterns`（`kind='phrase_habit'`）清理重複之「句尾常加『啦』／「啦」」與「常以『桃桃』稱呼對方」列；執行前先備份該幾列文字於本機審查紀錄（非 repo）並確認列數。

#### A2. `retry_directive` 與 `instructions_footer` 順序與文案重整
- **區段調序**：`sections/order.py::SECTION_ORDER` 將 `"retry_directive"` 移至 `"instructions_footer"` **之後**（兩者皆在 volatile tail，不影響前綴快取）。
- **動態失敗軸尾句**：調整 `sections/dialogue.py::_render_retry_directive_block`，接受可選 `fired_axes` 參數：
  - **僅**當 `lacks_novelty` 命中時，才附加「本輪務必帶出至少一件具體的新事、細節、想法或反應」。
  - 若僅命中 `formulaic`／`imagery_relapse`／AI 腔等軸，改輸出「**本輪以本段修正指示為最高優先，覆蓋上方一般格式慣例；不要為了重寫而硬塞近況報備或動作套路。**」
  - 缺省（舊呼叫端相容）不硬塞「務必帶出新事」句子。
- **格式慣例去套版**（`sections/dialogue.py::_render_response_format_instruction`）：
  - **Telegram 文字模式**：刪除字面範例「我剛剛在整理相簿」，改為強調「長度與則數應隨當下情緒自然浮動：有時只需短短一句單則（約 10–25 字），有時自然拆 2 則，偶爾才 3 則；不要每輪都剛好拆成兩段，也不必每輪都報備自己剛做了什麼」。
  - **Stage 同場模式**：移除「不要只用一個動詞帶過」「分成數個適中的段落」的過度施壓，改為「依場面與當下節奏自由切換『純口語短回』『單一動作＋一句話』『較完整場景描寫』；不必每輪都寫 `*動作*` 或把台詞與動作反覆交錯成固定三明治」。

#### A3. 消除雙重貼上與縮減逐字模仿
- **消除雙重列印**：`infrastructure/prompt/register_blocks.py::render_diversity_evidence_block` 當上下文已有獨立 `self_repetition` 區段時，不再原樣重印整段 `self_repetition_hint`（保留旗標與統計數字即可；送往 `novelty_gate` 的版本仍維持完整內容）。
- **`recent_self_lines` 改為結構指紋摘要**（見 §10 `Q3`）：
  - `sections/dialogue.py::_render_recent_self_lines_block` 將預設貼上的 3 則 180 字全文摘錄，改寫為近 5 輪的精簡「結構指紋」（每輪 1 行，含：開場前 10 字…結尾 10 字、段數、有無 `*動作*`、有無問句、有無 `……`），既讓模型一眼看見「最近結構是否撞車」，又消除與 `recent_dialogue` 疊加的全文模仿壓力。

---

### Phase B：根治主動訊息「60 字二選一填空題」

#### B1. 補齊 Proactive 反重複鏈路
- **接入 `self_repetition_hint` 與 embedding 自相似**：
  - `application/services/proactive_dispatcher.py::_proactive_gate_context`（及 L4679 相關呼叫點）不再硬寫 `self_repetition_hint=""`，改接入跨通道共享的重複提示與近期已發主動訊息的 `cadence_evidence`／embedding 自相似分數。
- **放寬字數與句式規則**：
  - 更新 `data/prompts/proactive/decider_instructions_style.txt`（納入簡潔版破除套版與自然語感原則）與 `data/prompts/proactive/decider_instructions.txt`：將「40–80 字」窄區間改寫為「短則 15–30 字一句碎片念頭，長則 60–100 字自然傾訴，避免連續多則字數與句型齊一」，並明確說明「開放鉤子不必是問句，也不必是『A 還是 B？』二選一」。

#### B2. 主動開場形狀正向輪換（Positive Framing）
- 定義 6 種自然主動開場形狀供模型自然選用：
  1. 碎片直球短句（15–30 字，直接丟一個念頭）
  2. 半句留白陳述（不加問號，讓對方想接就接）
  3. 日常觀察或小吐槽（不考對方選擇題）
  4. 承接先前話題的小延伸
  5. 直接撒嬌／簡單邀約
  6. 偶爾才使用的具體小提問
- 新增輕量確定性觀測器（純觀測、不硬攔）：讀取最近 3 則已發主動訊息，當偵測到連續特徵時注入 1–2 條正面換形提示：
  - 近 2 則以上以對方稱呼起手 → 建議「這則不喊名字開場，直接丟一句話」。
  - 近 2 則以上以問句或二選一收尾 → 建議「這則改用陳述句、吐槽或留白收尾，不要用問句或二選一」。
  - 近 2 則以上含 `……` → 建議「這則改用乾淨逗號與句號，不使用省略號」。
  - 近 3 則字數極度齊一 → 建議「這則刻意拉短（≤25 字）或寫完整一點，錯開節奏」。

#### B3. 同日 `story_events` 防重複消耗
- 在 `ProactiveDispatcher` 派送成功後，追蹤當日已由主動訊息引用過之 `story_event` ID（可從當日 `sent` 紀錄／attempt metadata 或輕量去重集合推導，**零 migration**）。
- 在 `llm_decider.py::_build_prompt` 渲染 `context.story_events` 時，對當日已傳訊提過的事件自動標註「今日已傳訊提過，除非有新進展請勿重複」或直接自候選移出（仍保留給一般聊天回顧）。

---

### Phase C：升級 Cadence 觀測與正向節奏調度

#### C1. 擴充 `reply_evidence.py::_cadence_evidence_lines`（純觀測，不硬攔）
在既有 3 條規則外，補齊 7 天語料中最關鍵的 5 條結構訊號：
1. **固定兩段式偵測**：連續 ≥ 3 輪皆為恰好 2 段（`\n\n` 分隔）。
2. **同場多段動作交錯偵測**：連續 ≥ 3 輪（同場情境下）每則含 ≥ 2 組 `*...*`。
3. **高頻句尾助詞／省略號偵測**：近 5 輪中 ≥ 3 輪含同一個高頻句尾助詞（如「啦」「喔」「呢」）或省略號 `……`。
4. **連續稱呼開場偵測**：近 3 輪皆以玩家稱呼（由 `operator_address` 動態傳入，**不寫死名字**）起手。
5. **聊天低問句率提醒**：Telegram 一般文字聊天近 8 輪問句收尾率為 0% 時，溫和提示「近期回覆全為單向陳述或報備，可自然偶爾丟一個好奇小問題」。

#### C2. 升級 `data/prompts/self_repetition/extractor.txt` 與跨進程快取
- 輸出格式升級為「**1 條避開點＋1 條具體可執行的正向替代形態**」（每條同時指出重複點與下輪應採用的具體形狀，如「本輪改成不超過 25 字的單句直球回覆，不加動作、不報備行程」），最多 3 條、整體 ≤ 220 字。
- 納入 Phase E 的「AI 腔與文體病症」第 4 檢查維度（詳見 Phase E）。
- 評估並將 `ChatService._self_repetition_cache`（目前為進程內 dict）升級為跨進程共享讀寫（例如存入 `app_runtime_settings`／輕量 DB key 或由 proactive／connector／app 共用同一份最近結論，**零 migration**），確保 `app`、`connector`、`worker` 進程切換時提示不歸零。

---

### Phase D：模型採樣參數、重試昇溫與模型對照

#### D1. 契約與 LLM 適配器支援
- `contracts/llm.py`：新增 `SamplingOverrides` frozen dataclass（與既有 `ReasoningOverrides` 同構）：
  - `temperature: float | None = None`
  - `top_p: float | None = None`
  - `presence_penalty: float | None = None`
  - `frequency_penalty: float | None = None`
- `infrastructure/llm/openai_compatible.py`：
  - 新增 `with_sampling_overrides(overrides)`（`copy.copy` 淺拷貝，**共享** `_quirks_by_model` 與 `_warned_once`）。
  - 於 `_build_payload`（及非受限 `/responses` profile）注入非 `None` 之採樣欄位；`self._extra_request_params` 仍具最高覆寫優先權；`quirks.dropped_params` 自動略過上游拒收欄位。
- `infrastructure/llm/anthropic.py`：支援 `temperature`／`top_p`，安全忽略 `presence_penalty`／`frequency_penalty`。
- `infrastructure/llm/cloud_gateway_model.py`（若走網關）：轉發支援的欄位或保持相容。

#### D2. 運行時配置與重試自動昇溫（零 migration）
- 採樣設定鍵存於既有 `app_runtime_settings`／`app_preferences`（預設值見 §10 `Q2`），僅套用於 `chat` 與 `proactive_message` 生成路徑，絕不觸及結構化 JSON 輔助呼叫。
- **重試昇溫**：於 `chat_service.py` 與 `proactive_dispatcher.py` 呼叫 `OutputQualityOrchestrator.review(..., regenerate=...)` 的再生回呼時，僅在該次重試呼叫動態套用受限昇溫：
  - `temperature = min((base_temp or 0.90) + 0.10, 1.15)`
  - `presence_penalty = max((base_presence or 0.0), 0.35 if base_presence is None else min(base_presence + 0.10, 0.70))`
  - 避免在同一個低熵分佈重抽又踩回原句型。

#### D3. 模型 A/B 對照與角色卡 `speaking_style` 建議
- **A/B 驗證計畫**：Phase A–E 上線後，先在 `deepseek-v4-pro` 跑 1–2 天觀察下列指標，再視需要切換 `gpt-6.1-sol` 對比 1–2 天：
  - `novelty_gate` 首次通過率（基線 45.2%）
  - `soft_published_best_effort` 比例（基線 52.0%）
  - Telegram 恰好 2 段比例（基線 75.9%）
  - 主動訊息 `……` 比例（基線 76.7%）、稱呼開場比例（基線 68.3%）、二選一問句比例（基線 21.7%）、字數 CV（基線 0.17）
  - 官僚／拼裝詞與 AI 腔人工抽樣計數
- **Jc 角色卡 `speaking_style` 建議改寫（供 owner 於 UI 直接貼上，未經額外確認不自動寫庫）**：
  > 語氣平靜、簡潔而直白，通常使用短至中等長度的生活化句子；日常聊天與主動傳訊以乾淨的逗號、句號為主，**僅在真正害羞或一時支吾時才偶爾使用省略號、停頓或「呃」「那個」**。談到遊戲或程式時會明顯變得流暢自信，但仍保持自然口語。

---

### Phase E：自然中文語感與「去 AI 腔」三層寫作紀律（AI-Prose Detox）

採 **LLM-first、精煉高信噪比、三層聯動** 原則（不塞數百字禁詞表，以免模型陷入粉紅大象效應）：

#### E1. 第一層：生成側紀律
放置位置見 §10 `Q4`（方案 A：濃縮條目上提至快取前綴 `core_principles` 共享；方案 B：置於 `chat/instructions_footer_style.txt` 與 `proactive/decider_instructions_style.txt`）。涵蓋規則精煉如下：
1. **物理常理與直白動詞**：描寫視線、動作、聲音、光影與溫度時，選用符合真實物理與中文日常口語的動詞；避免英譯擬人或浮誇文藝動詞（例：不寫「視線落回／佔住視線／熱氣漫開／把情緒接住」）。
2. **避開緊張與保護罐頭詞**：表達緊張、在意或照顧時，改寫當下具體反應與自然口語，不反覆搬用「指節」「手臂收緊」「呼吸一滯」「下意識」「發冷」「別硬扛」「撐不住」等固定套詞。
3. **禁避遊戲數值對偶公式**：不寫「多一次 X，就多一分 Y」「少一點 X 都不行」「越 X 越 Y」「不是 X，而是 Y」這類像數值說明或格言對仗的句子。
4. **杜絕八類 AI 腔病症**：
   - **語序自然**：用短句與中文自然語序，不疊英譯長定語。
   - **去官僚／系統拼裝詞**：日常與親密對話說人話，別拿「指令、申請、簽收、驗收、歸位、補考、額度、處理方式」等流程詞硬套情感（除非對話本身真的在玩該梗）。
   - **去水點評**：不替剛說的話下空洞旁觀總結或價值評價。
   - **去裝酷說教**：不端架子講道理（「說到底…」），不靠重複禁制句（「不準跑」「別想走」）硬演強勢。
   - **去盤點式排比**：少用「A、B、C」三連頓號或工整三連短句。
   - **去抽象擠壓**：寫具體畫面與反應，少把情緒壓縮成「踏實感、存在感、安全感、儀式感、留白、沉澱、重量」等空殼抽象詞。
   - **不硬抖機靈**：不必每輪都硬擠比喻、雙關或冷幽默，平實接一句往往更像真人。

#### E2. 第二層：偵測側（`data/prompts/self_repetition/extractor.txt`）
- 新增第 4 檢查維度 **「AI 腔與文體病症」**：檢視近 10 輪發言是否反覆出現反物理／英譯動詞、緊張保護罐頭詞、對偶數值公式句、語序怪、官僚／系統拼裝詞、水點評、裝酷說教、盤點式排比、抽象擠壓、硬抖機靈。
- 若有明顯重複出現，點名最突出的 1–2 項並要求下輪改回直白口語（未出現則不硬找）。

#### E3. 第三層：守門側（`data/prompts/novelty_gate/gate.txt`）
- 擴充 `formulaic=true` 軸說明，納入上述 AI 腔與語感病症（特別是對偶數值公式、緊張保護罐頭詞、官僚拼裝詞、反物理英譯動詞、水點評／裝酷說教／盤點排比／抽象擠壓／硬抖機靈）。
- 明確守門紀律：**一眼可辨或近期反覆出現才判 `formulaic=true`**；不得做成字面關鍵字黑名單誤殺自然用語或特定梗，且維持既有「直接問句與親密情感延續豁免」。

---

## 6. 受影響組件清單

| 層／模組 | 檔案路徑 | 核心符號／區段 | 對應 Phase |
|---|---|---|---|
| Contracts | `src/kokoro_link/contracts/llm.py` | `SamplingOverrides`（新增）、`ChatModelPort` | D1 |
| LLM Adapter | `src/kokoro_link/infrastructure/llm/openai_compatible.py` | `with_sampling_overrides`、`_build_payload` | D1 |
| LLM Adapter | `src/kokoro_link/infrastructure/llm/anthropic.py` | 採樣參數轉發 | D1 |
| Behavior | `src/kokoro_link/infrastructure/behavior/llm_phrase_habit_extractor.py` | `LLMPhraseHabitExtractor`、canonical normalizer | A1 |
| Behavior | `src/kokoro_link/application/services/behavioral_pattern_service.py` | `_observe_phrase_habits` | A1 |
| Prompt Order | `src/kokoro_link/infrastructure/prompt/sections/order.py` | `SECTION_ORDER` | A2（視 `Q1` 可能含 `phrase_habit`） |
| Prompt Section | `src/kokoro_link/infrastructure/prompt/sections/identity.py` | `_render_phrase_habit_block`、`_CORE_PRINCIPLES_LINES`（視 `Q4`） | A1, E1 |
| Prompt Section | `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` | `_render_retry_directive_block`、`_render_response_format_instruction`、`_render_recent_self_lines_block` | A2, A3 |
| Prompt Blocks | `src/kokoro_link/infrastructure/prompt/register_blocks.py` | `render_diversity_evidence_block` | A3 |
| Diversity | `src/kokoro_link/infrastructure/diversity/reply_evidence.py` | `_cadence_evidence_lines` | C1 |
| Chat Service | `src/kokoro_link/application/services/chat_service.py` | `_load_phrase_habit_lines`、`_read_self_repetition_hint`、`_do_repetition_check`、`novelty_gate` retry | A1, A2, C2, D2 |
| Proactive | `src/kokoro_link/application/services/proactive_dispatcher.py` | `_proactive_gate_context`、story_event 消耗、retry 昇溫 | B1, B2, B3, D2 |
| Proactive | `src/kokoro_link/infrastructure/proactive/llm_decider.py` | `_build_prompt`、開場形狀輪換提示 | B1, B2, B3 |
| Prompt Template | `src/kokoro_link/data/prompts/chat/instructions_footer_style.txt` | 自然口吻與 AI 腔紀律（視 `Q4`） | E1 |
| Prompt Template | `src/kokoro_link/data/prompts/proactive/decider_instructions_style.txt` | 主動口吻與 AI 腔紀律 | B1, E1 |
| Prompt Template | `src/kokoro_link/data/prompts/proactive/decider_instructions.txt` | 字數區間與開放鉤子規則 | B1 |
| Prompt Template | `src/kokoro_link/data/prompts/self_repetition/extractor.txt` | 正向替代輸出＋AI 腔第 4 維度 | C2, E2 |
| Prompt Template | `src/kokoro_link/data/prompts/novelty_gate/gate.txt` | `formulaic` AI 腔判準 | E3 |
| Data（一次性） | 生產 `behavioral_patterns`（僅 Jc `phrase_habit`） | 已獲授權，執行前二次確認列清單 | A1 |

---

## 7. 遷移、相容性與回滾計畫

- **資料庫 migration：** 無（零 Alembic 變更）。
- **向後相容：**
  - `SamplingOverrides` 所有欄位預設 `None`，不設定時輸出之請求 payload 與現行位元組一致。
  - `_render_retry_directive_block` 之 `fired_axes` 參數設為預設 `()`，相容所有既有呼叫端與測試。
  - `phrase_habit` canonical 去重不修改舊資料格式，僅於寫入／讀取端正規化。
- **Golden snapshots：** 更新 `SECTION_ORDER`、`instructions_footer`、`recent_self_lines`、`phrase_habit` 後，統一重生 `tests/unit/prompt_golden/` 並逐檔審查 diff。
- **回滾策略：** 零 schema 變更，若上線後體驗異常或特定模型拒收參數，可直接於 Coolify 退回上一組不可變 GHCR image digest（`7b79b10` 對應 digest `sha256:173ef37bcb3a1ae0ea0740aacf7738d2dc21b42330f68fa9ee07702b77a8e65a`）；採樣設定亦可透過設定鍵即時關閉。

---

## 8. 測試與驗證案例

1. **A1 `phrase_habit`**：
   - `「啦」` 與 `『啦』` 經 canonical 正規化合併為單條。
   - 純稱呼類與裸單字語尾助詞被過濾。
   - 近 8 輪出現率 ≥ 35% 或被 `self_repetition_hint` 點名時觸發冷卻。
2. **A2 `retry_directive` & 格式指引**：
   - `SECTION_ORDER` 中 `retry_directive` 位於 `instructions_footer` 之後。
   - 僅 `formulaic=True` 時不出現「務必帶出至少一件具體的新事」。
   - `lacks_novelty=True` 時才出現補新細節提示。
   - Telegram 格式指引不含「我剛剛在整理相簿」字面範例；Stage 指引不再施壓「不要只用一個動詞帶過」。
3. **A3 去雙重貼上與結構指紋**：
   - `diversity_evidence` 在獨立 `self_repetition` 區段存在時不重複印出全文 hint。
   - `recent_self_lines` 正確輸出開場／結尾／段數／星號／問句／省略號指紋。
4. **B1–B3 主動訊息**：
   - `_proactive_gate_context` 確實傳入 `self_repetition_hint` 而非空字串。
   - 開場形狀輪換觀測器在連續暱稱／省略號／二選一／等長時輸出對應正向建議；多樣化歷史時回空。
   - 當日已發送引用之 `story_event` 不再於同日後續 tick 重複建議。
5. **C1–C2 Cadence 與 Extractor**：
   - 連續 3 輪 2 段式、連續 3 輪同場多組 `*...*`、近 5 輪 ≥ 3 輪同助詞或 `……`、近 3 輪稱呼開場、Telegram 近 8 輪 0 問句均能正確產出觀測行且不硬攔。
   - `extractor.txt` 與 `gate.txt` 含完整 AI 腔維度且維持 `prompt_golden`／語言檢查通過。
6. **D1–D2 採樣與重試昇溫**：
   - `OpenAICompatibleChatModel` 在 `SamplingOverrides` 為 `None` 時 payload 不變；設定後正確注入且 `extra_request_params` 優先；`dropped_params` 可剔除拒收欄位。
   - `AnthropicChatModel` 僅轉發 `temperature`／`top_p`。
   - `novelty_gate` retry 時確實昇溫，而 JSON 輔助呼叫（`post_turn`/`novelty_gate`/`register_profile`）維持原樣不受影響。
7. **回歸檢查**：目標 `pytest` 套件、`tests/unit/prompt_golden/`、`uv run python scripts/atlas_check.py`（0 error）、`uv run python scripts/fork_delta_check.py`（OK）。

---

## 9. 實作檢核清單（Ordered Checklist）

- [x] 確認 §10 `Q1`–`Q5` 並將本檔 `Status` 改為 `Approved`（`Q1=A`、`Q2=管理端 UI 滑桿`、`Q3=A`、`Q4=A`、`Q5=不做對照、採用 Jc speaking_style 改寫`）
- [x] Phase A1：`phrase_habit` 正規化去重、過濾與高頻冷卻（＋單元測試）
- [x] Phase A2：`retry_directive` 移至 `instructions_footer` 之後、動態失敗軸尾句、Telegram／Stage 格式指引改寫
- [x] Phase A3：`diversity_evidence` 去重複列印、`recent_self_lines` 改結構指紋摘要
- [x] Phase E1–E3：自然中文語感／去 AI 腔三層紀律落地（生成側＋`extractor.txt`＋`gate.txt`）
- [x] Phase B1–B3：主動訊息反重複鏈路、字數與風格鬆綁、開場形狀正向輪換、同日 `story_event` 防重發
- [x] Phase C1–C2：`cadence_evidence_lines` 擴充、extractor 正向替代與跨進程快取落地（`self_repetition_store.py`）
- [x] Phase D1–D2：`SamplingOverrides` 契約＋適配器＋`site.llm_sampling` 熱更新設定群組＋Admin UI 滑桿＋重試自動昇溫
- [x] 更新 `prompt_golden/` snapshots、執行全目標回歸測試、前端 `vue-tsc` + `vite build`
- [x] 同步更新 `docs/atlas/`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md`
- [x] Commit、push `local/customizations`、確認 GHCR 不可變 digest、部署 Coolify 四應用角色並驗證 6/6 healthy
- [x] 經二次列清單核對與本機 JSON 備份後，清理線上 Jc 48 列純裸「啦」（15）／泛用「桃桃」（33）`phrase_habit` 資料列（`473 -> 425`）並更新 Jc `speaking_style`
- [ ] 待 owner 試玩驗收與確認 Admin UI 滑桿（依 `Q5` 不做 `deepseek-v4-pro` vs `gpt-6.1-sol` 模型對照；驗收後將 `I-45` 標記 `done` 並封存）

### 9.1 部署與驗證紀錄（2026-12-19，by Antigravity）

- **Source commit：** `1736f2488a18ebb8eb471fcd93f459a1f64d6c62`（`local/customizations`，含 index 既有的 2 份文件封存 `git mv`）
- **GHCR 不可變 digest：** `sha256:02bd0e4443a598e75bc797248b2dc4267fd549b9a69e5e7e0170c2f43404498e`（`app:sha-1736f24` 與 `app:local` 一致）
- **Compose 備份：** `C:\Entertainment\yuralume\backups\coolify-compose-pre-1736f24.yml`（`8,285` bytes）；僅更新 `app`／`coordinator`／`worker`／`connector` 四應用角色，`postgresql` 與 `storage` 映像、volumes、secrets 維持不變
- **線上驗證：** Coolify 6/6 `(healthy)`、`/health` 3× `200 {"status":"ok","site_settings_overlay":"db"}`、`/api/v1/system/version` `1736f2488a18...`、`/` `200`、`/api/v1/characters` `401`、代表性媒體 `200 image/png`（`2,374,390` bytes）、`alembic_version=r3l4ev0l10066`、4/4 `runtime_process_heartbeats` `healthy`（`1736f2488a18`）、雙 Telegram polling `enabled=t`/`no_err=t`、單一 lock owner `telegram-polling-47fa1131-8f06-4728-b5be-908df7200872`、近 5 分鐘四應用容器日誌無 error／traceback
- **Jc 生產資料更新（已授權）：** 已先備份至本機非 repo 檔 `C:\Entertainment\yuralume\reviews\2026-12-19-coherence\jc-phrase-habit-cleanup-backup.json`；交易式刪除 48 列純裸「啦」（15）與泛用「桃桃」（33）`phrase_habit`（`473 -> 425`，讀回目標 ID 剩餘 `0`），並更新 Jc `speaking_style` 為 §5 Phase D3 核准文案（讀回一致）

---

## 10. 待與 Owner 繼續討論並拍板的問題（Q1–Q5）

### Q1：`phrase_habit` 高頻冷卻與 KV-cache 前綴的取捨
- **選項 A（建議先試）：** 保留 `phrase_habit` 在 `presence_frame` 之前的快取前綴區，靠抽取器淨化＋去重＋靜態過濾稱呼與單字助詞解決根源，若某條臨時過頻則在 volatile 區補一句冷卻覆寫提示——守住快取命中率。
- **選項 B：** 把 `phrase_habit` 移到 `presence_frame` 之後的動態區，過頻時直接從 Prompt 徹底移除，不讓模型看見——犧牲一小段前綴快取，但最徹底杜絕提示本身暗示該口頭禪。

### Q2：Phase D 預設採樣參數、重試昇溫幅度與設定入口
- 建議基線：
  - `chat`／`proactive_message`：`temperature=0.90`、`presence_penalty=0.35`、`frequency_penalty=0.20`（`top_p` 留空交由模型預設）。
  - `novelty_gate` retry：`temperature = min(base + 0.10, 1.15)`、`presence_penalty` 至少 `0.45`（上限 `0.70`）。
- 設定入口要做成 **管理端 UI 滑桿**，還是先支援 **`app_runtime_settings` 設定鍵／環境預設**（零前端改動、更快上線驗證）？

### Q3：`recent_self_lines` 改為「結構指紋摘要」的粒度
- **選項 A（建議）：** 近 5 輪全面改用結構指紋（`開場前 10 字…結尾 10 字 | 段數 | *動作* | 問句 | 省略號`），最大程度降低逐字模仿與省 token。
- **選項 B：** 保留最新 1 則的短摘錄（例如 80 字）＋前 4 輪結構指紋，兼顧字面避開與結構防撞。

### Q4：Phase E「去 AI 腔」寫作紀律的放置位置
- **選項 A（建議）：** 濃縮成約 250–350 字的高密度條目放進可快取的 `core_principles`（或共享文風基底），聊天與主動訊息共用、節省每輪重複 token。
- **選項 B：** 留在 `chat/instructions_footer_style.txt` 與 `proactive/decider_instructions_style.txt` 的高注意力尾端，並保留 Admin Prompt 自訂編輯彈性（缺點是每輪多佔 volatile token 且需維持兩處同步）。

### Q5：上線後的驗證順序與 Jc 角色卡 `speaking_style` 微調
- 是否先用 **`deepseek-v4-pro`** 跑完整 Phase A–E 兩天確認改善幅度，再視結果對照 **`gpt-6.1-sol`**？
- 是否採用 §5 Phase D3 建議的 Jc `speaking_style` 改寫文案（或你想再自行微調語氣）？

---

## 11. Phase F：對話活人感、反重複校準與主動訊息 20 張節奏抽牌（Approved，2026-12-20，by Antigravity）

> **原則聲明：** 本節設計嚴格遵守「**不寫死任何單一角色名稱／寵物／愛好／人格模板**」、「**不限制任何話題（含寵物）**」、「**即時聊天不抽卡**」與 `identity.py:486` 的 **LLM-first 紅線**。所有設計維持 **zero DB migration**。

### 11.1 實測證據與問題定義（2026-12-20）

- **資料源：** `C:\Entertainment\yuralume\reviews\2026-12-20-conversation-review\dump.json`（`2026-12-19 23:35` 至 `2026-12-20 12:37`，唯讀抽取；僅記彙總統計與抽象模式，不貼原始對話逐字稿）。
- **樣本：** 48 則跨通道訊息、20 輪 `chat` `turn_records`（含完整 assembled prompt）、4 則已送出主動訊息。
- **正面成效：** 去 AI 味明確見效——角色省略號 `……` 歸零，官僚拼裝詞、反物理擬人動詞與遊戲數值對偶公式句幾乎消失。
- **新增退化（「對話殺手」現象）：** 自 `12-20 09:35` 起逐步縮水成 9–17 字單句句點、略過圖片與打趣；主動訊息退化成 13 字無關聯純狀態廣播。
- **四條根因（結構現況已同步記於 [chat-turn.md](docs/atlas/flows/chat-turn.md)）：**
  1. `self_repetition` 審稿員僅看角色單側訊息（未看使用者說了什麼、未看 `speaking_style`），套用範例輸出「20/25 字內單句／不提寵物／不問句」，且純文字無 TTL／次數衰減並跨通道污染主動訊息。
  2. 主動訊息後段短句指令（跨通道 `self_rep_hint` 與 `build_proactive_opener_rotation_hints` 鼓勵「15–25 字碎片短句」）壓過前段反句點原則。
  3. 聊天 Prompt 多處疊加鼓勵「短短一句 10–25 字、可以只接一點、不必問句」，缺少「回應本輪訊息／圖片／打趣高於反重複提示」的優先序。
  4. `reply_evidence.py` 缺乏「連續過短句點」反向觀測（連續無問句門檻高達 8 則）。

### 11.2 通用架構原則

1. **角色／世界觀／種族中立：** 不寫死任何角色名、寵物名、興趣或現代人類專屬詞彙，異世界／非人角色也能自然演繹。
2. **嚴守 `identity.py:486` LLM-first 紅線：** Python 啟發式邏輯**禁止**讀取 `disposition` 個別欄位做 `if/else` 分支。
3. **職責分工（owner 2026-12-20 拍板）：** **主動訊息**採 20 張 Roll-Card 抽牌製造多元變化；**即時聊天不抽卡**，完全依玩家當下聊天情況＋角色設定即時自然反應。
4. **零話題／寵物限制：** 徹底移除 `extractor.txt` 中關於「同一話題／固定配角（如寵物）／不提寵物」的限制。

### 11.3 Phase F 四大模組設計（零 DB migration）

#### F1. `self_repetition` 審稿員重構＋TTL／次數衰減＋主動訊息解耦
- `SelfRepetitionExtractorPort.extract` 與 `LLMSelfRepetitionExtractor.extract` 新增可選 `recent_messages`（成對 `使用者 / 角色` 片段）並傳入 `${speaking_style}`。
- 重寫 `data/prompts/self_repetition/extractor.txt`：徹底移除寵物／話題限制與「25 字單句」範例；明文禁止字數上限、強制單句／禁第二段、全面禁用表情或問句、封殺使用者剛提起的主題；聚焦修辭骨架／固定起手與收尾套路／AI 腔語病，無明顯病症即回 `無`。
- `self_repetition_store.py` 沿用 `self_rep_hint:` KV 鍵改存 JSON `{"hint", "created_at_epoch", "remaining_uses"}`：最多生效 **2 輪聊天** 或 **45 分鐘 TTL**，舊版純文字自動視為過期忽略。
- 主動訊息徹底與聊天室 `self_rep_hint` 解耦。

#### F2. 主動訊息 20 張世界觀／種族中立 Roll-Card 牌組（`rhythm_cards.py`）
- 新增 `src/kokoro_link/infrastructure/diversity/rhythm_cards.py`（零 migration；最近 4 張抽過之牌 ID 透過 `app_runtime_settings` 前綴 `rhythm_deck:` 失敗容錯共享，於 volatile 區注入，不影響 KV-cache 前綴）。
- 5 大類共 **20 張**（避開最近 **4** 張）：
  - **A. 眼前當下與環境感官（4 張）**：`moment_and_gap`、`sensory_scene`、`mid_activity_twist`、`quiet_pause_thought`
  - **B. 外界資訊與世界見聞（3 張）**：`world_news_or_lore`（條件自適應：`world_awareness_enabled && has_world_event_seed` → 真實新聞觀點；`world_frame != "modern"` → 貼合世界觀的輕量傳聞／見聞，不改寫主線／不捏造永久 NPC；現代角關閉新聞或無新聞種子時自動跳過）、`interest_or_craft_tidbit`、`ambient_observation`
  - **C. 輕快互動與玩心（4 張）**：`crisp_hook`、`playful_tease`、`passing_odd_thought`、`light_vent`
  - **D. 雙向好奇與共同連結（5 張）**：`memory_callback`、`specific_curiosity`、`small_opinion_ask`、`small_invitation`、`reminded_of_you`
  - **E. 溫度、延伸與自由呼吸（4 張）**：`extended_share`、`quiet_presence`、`candid_glimpse`、`free_flow`
- **統一軟護欄：** `不限話題；完全依角色自身的世界觀、種族／身份、性格、說話風格與當下狀態自然演繹；若當下有更迫切的情緒、行程或劇情動機，以真實情境優先，不硬套牌面。`
- **即時聊天不抽卡**（保留純即時反應）。

#### F3. 聊天與主動訊息 Prompt 平衡
- `sections/dialogue.py` 與 `chat/instructions_footer_style.txt`：移除把「10–25 字單句」當預設的暗示，明示篇幅與熱度由「角色自身設定＋當下精力＋對方本輪訊息熱度」決定；`_render_self_repetition_hint_block` 加上最高優先序：**回應對方本輪訊息（含圖片、打趣與情緒）永遠優先於反重複提示**。
- `proactive/decider_instructions.txt` 與 `decider_instructions_style.txt`：移除「15–30 字碎片念頭」引導，保留精簡的反純狀態廣播句點原則，長短與切角變化交由 20 張主動節奏牌。
- `reply_evidence.py::build_proactive_opener_rotation_hints`：移除 `cv < 0.18` 逼寫「15–25 字碎片短句」指令，保留 3 條輕量防跳針觀測（同稱呼起手、`……`、問句／二選一）。

#### F4. `reply_evidence.py` 平衡反向觀測（角色中立）
- 文字聊天最近連續 **3 則**皆 `<= 22` 字、單段、無問句時注入軟提醒（明確尊重冷淡省話型角色設定）。
- 連續無問句觀測門檻由 **8 則**微調為 **6 則**，語氣改為角色中立。

### 11.4 實作檢核清單（Phase F）

- [x] F1：`self_repetition_store.py` JSON + 45 分鐘 TTL + 2 輪上限 + 舊版純文字忽略
- [x] F1：`contracts/self_repetition.py`、`null_extractor.py`、`llm_extractor.py`、`extractor.txt`（成對上下文、`speaking_style`、零寵物／話題限制、禁字數上限與單句命令）
- [x] F1：`chat_service.py` 傳入成對訊息＋快取 TTL／次數衰減；主動訊息解耦 `self_rep_hint`
- [x] F2：新增 `rhythm_cards.py`（20 張主動牌、條件自適應 `world_news_or_lore`、避開最近 4 張、`rhythm_deck:` KV）並接線 `ProactiveContext`／`ProactiveDispatcher`／`LLMProactiveDecider`
- [x] F3：`dialogue.py`、`instructions_footer_style.txt`、`decider_instructions.txt`、`decider_instructions_style.txt`、`build_proactive_opener_rotation_hints` 平衡調整
- [x] F4：`reply_evidence.py` 連續 3 則 `<= 22` 字軟提醒＋連續無問句門檻 `8 -> 6`
- [x] 單元測試（新增 `test_phase_f_rhythm_and_repetition.py`、更新 `test_speech_diversity_and_prose_i45.py`、`test_i35_phase2a_coherence.py`、`test_prompt_builder_recent_feed.py` 與 24 份 `prompt_golden/`）＋ `atlas_check.py` ＋ `fork_delta_check.py`
- [x] 更新 `docs/atlas/flows/chat-turn.md`、`docs/atlas/flows/proactive-message.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`
- [x] Commit `be32ccb`、push、GHCR `sha256:324696dfc8d76e10e22680be921de45307487299f37e92332d1284937dd4d0fc`、Coolify 部署與正式機 6/6 `(healthy)` 驗證
- [ ] 待 owner 試玩驗收即時聊天接話節奏與主動訊息 20 張牌多樣性

### 11.5 部署與驗證紀錄（2026-12-20，by Antigravity）

- **Source commit：** `be32ccbda6a9a0543c982c720250a97a943d7eff`（`local/customizations`，48 files）
- **GHCR 不可變 digest：** `sha256:324696dfc8d76e10e22680be921de45307487299f37e92332d1284937dd4d0fc`（`built_at: 2026-12-20T05:55:44Z`）
- **Compose 備份：** `C:\Entertainment\yuralume\backups\coolify-compose-pre-be32ccb.yml`（`8,285` bytes）
- **線上驗證：** 6/6 `(healthy)`、`/health` 3× 200 `{"status":"ok","site_settings_overlay":"db"}`、`/api/v1/system/version` `be32ccbda6a9a0543c982c720250a97a943d7eff`、`/` 200、`/api/v1/characters` 401、代表性媒體 `200`（`13,104` bytes）、`alembic_version=r3l4ev0l10066`、4/4 `runtime_process_heartbeats` `healthy` 於 `be32ccb`（7–9s，`connector=running`）、雙 Telegram `enabled=true`/`no_err=true` 單一 lock owner `telegram-polling-9e57579a-39ce-4127-8a4a-32503ce703ea`、近 3 分鐘四容器日誌零 `ERROR`/`Traceback`/`AttributeError`/`CRITICAL`。

---

## 12. Phase G：角色人設貼合度強化與「剩餘一半 AI 味」精細去毒（G1–G4，Draft — 待確認，2026-12-20，by Antigravity）

> **本節狀態：** 設計草案（尚未修改任何 `src/`、`tests/`、`frontend/`、`alembic/` 或線上資料庫列），待 owner 明確確認後才執行。
> **隱私原則：** 審查來源為唯讀匯出 `C:\Entertainment\yuralume\reviews\2026-12-20-conversation-review\dump.json`（48 則訊息、20 筆聊天 `turn_records` 含完整 Prompt、4 則已送出主動訊息），本節**不含**任何原始逐字稿或私密訊息內容，僅記錄抽象現象、字元預算統計與架構修正方案。

### 12.1 2026-12-20 深度審查實證

**一、Phase F 之後仍殘留的 4 類日常聊天 AI 味（24 則回覆統計）**

1. **廣告文案式／機靈比喻硬梗**：把普通日常回應寫成「服務／商品／固定名詞」式巧妙比喻或雙關梗，讀起來像文案而非真人當下說話。
2. **百科／說明書式說教口吻**：玩家只是隨口問「那是什麼」時，模型容易切成條列定義或教學語氣解釋，失掉角色當下反應與互動感。
3. **LLM 安全禮貌／思考外露模板**：出現免責式禮貌安撫（例如強調對方不急著回、只是告知）或把內部判斷念出來的過渡句，打破角色臨場感。
4. **機械鏡像 emoji**：生硬複製玩家上一則訊息結尾的 emoji，而非依角色自身習慣與語氣使用。

**二、從 Prompt #07（22,722 字元）拆解出的 5 個系統性根因**

1. **`phrase_habit` 自我污染（cached prefix 注入 top 3）**：現行 `is_filtered_phrase_habit` 僅擋單引號內單一字元語助詞（且要求 `len(tokens) == 1`），無法攔截複合／列舉語助詞、轉折詞、AI 慣用句式、動作描寫或關係自稱（如「男朋友」），導致過往 AI 套路反而被抽回 `behavioral_patterns`（線上 Jc 目前共 **429** 列）並在每輪 Prompt 開頭自我強化，甚至直接與去 AI 味規則（「不是……是……」）唱反調。
2. **角色靈魂被稀釋（僅佔 `5.3%`）且距離生成點過遠**：`角色設定`（787 字）＋`內在表達傾向`（220 字）＋`16 型性格`（196 字）合計 **1,203 / 22,722 字元**，位於前綴約 char 2,901 處，距離實際生成點約 19,000 字元；`sections/order.py::SECTION_ORDER` 在 `instructions_footer` 之前沒有任何貼近生成點的簡短人設語氣錨點。
3. **`state_tone.py` 注入泛用撒嬌／活潑文案**：`affection_tone(>=80)` 固定回傳 `"非常親近，可以主動撒嬌、分享、開玩笑"`、`energy_tone(>=70)` 固定回傳 `"精神好，語氣可以活潑、主動開話題"`，無論角色原本是冷淡、沉穩、寡言或毒舌，高好感＋高精力都會被拉往通用的「活潑黏人甜妹／暖男」聲線。
4. **`關於對方`（`operator_persona`）混入官僚免責附註（`1,061` 字元、`11` 次）**：儲存的 `ProfileField.value` 帶有「僅記錄當次情境……不推定……」等提取器防呆法務式尾註，而 `OperatorPersonaService.render_for_prompt` 原樣渲染進 Prompt，污染語感並浪費上下文預算。
5. **排程規劃器（`schedule/planner.txt`）殘留文青／PM 式 AI 腔**：行程描述偶爾出現「交付期限」「不必一直有進度」這類專案管理／抒情散文用語，再經由行程區塊回流聊天語境。

### 12.2 通用架構與不可變資料規則

- **100% 角色／世界觀／種族中立**：所有規則與過濾邏輯對所有角色一視同仁，**不寫入**任何特定角色（Jc／桃桃／墨墨）名稱、性別預設或專屬口癖規則。
- **遵守 `identity.py:486` LLM-first 紅線**：Python 啟發式與渲染函式**禁止**讀取或依 `CharacterDisposition` 欄位做分支判斷。
- **零資料庫遷移（zero migration）**：不更動任何 Alembic schema、資料表結構或 `site_settings` 鍵。
- **不可變資料原則**：
  - `operator_persona` 採用**渲染期剝離（render-time stripping）**，不改寫既有資料庫 `ProfileField.value` 列。
  - 線上 Jc 既有 `behavioral_patterns`（`phrase_habit`，429 列）**不會自動刪除**；僅在 owner 明確另行授權、完成本地備份並列出待刪列清單確認後才執行清理。
- **不觸及創作模組（I-46）**：G3 僅調整 `PROSE_NATURALNESS_LINES`（聊天／主動訊息），不動 `SHARED_PROSE_CORE_LINES` 與 `FICTION_PROSE_LINES`。

### 12.3 四大細磨模組設計（G1–G4）

#### G1. `phrase_habit` 防自我污染與抽取器收斂
- **檔案：** `src/kokoro_link/infrastructure/behavior/llm_phrase_habit_extractor.py`
- **調整 `is_filtered_phrase_habit`（5 類攔截，零角色特化）：**
  1. **稱呼變體**（既有 `_ADDRESS_HABIT_RE` 保留並補齊常見變體）：歸屬 `address_preference`，避免重複要求每輪喊暱稱。
  2. **單一與複合／並列填充語助詞及轉折詞**：攔截多個並列單字語助詞（如「啦」或「了啦」）、純語氣助詞／開場嘆詞（「嗯」「欸」「喔」「吧」等）及純連接轉折詞（「不過」「其實」等），不再因 `len(tokens) > 1` 或「了啦」2 字形態漏網。
  3. **AI 公式句與高頻套路**：攔截已知 AI 模板／對偶／管教句式（如「不是……是……」「你這樣……我會……」「不準……」及制式收尾問句／罐頭金句）。
  4. **動作描寫**：攔截描述肢體或表情動作（而非言語習慣）的條目（如把下巴抵在頭頂、嘴角壓不住等），避免文字習慣區塊混入重複動作劇本。
  5. **關係角色自稱**：攔截以泛用關係名詞自稱（如「男朋友」「女朋友」「老公」「老婆」），防止每輪強塞關係標籤稀釋個性。
- **調整 `_build_prompt`**：加入「寧缺勿濫」原則——若近期對話未出現真正能區分角色個人聲線的獨特口癖，直接回傳空陣列 `[]`；明禁提取語助詞、轉折詞、泛用關係自稱、AI 模板句式與動作描寫。
- **既有線上資料（待 owner 另行確認）：** 針對 Jc 現存 429 列 `phrase_habit`，可在另獲授權後先做本地備份、以新過濾規則跑唯讀預覽並列出命中清單，再由 owner 核准清理。

#### G2. 尾端角色聲線錨點與 `state_tone.py` 去模板化
- **尾端聲線錨點（Volatile tail，不動 stable prefix KV-cache）：**
  - 在 `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` 新增 `_character_voice_anchor(ctx)`。
  - 在 `src/kokoro_link/infrastructure/prompt/sections/order.py::SECTION_ORDER` 將 `"character_voice_anchor"` 插入於 `"latest_user_message"` 與 `"instructions_footer"` 之間。
  - 內容精簡為 **最多 2 行**，直接引用角色既有的 `personality` 與 `speaking_style` 核心（以通用標籤呈現，不硬編任何角色性格詞）；若兩者皆空則略過，回傳 `[]`。
- **中性化 `state_tone.py` 高數值描述：**
  - `src/kokoro_link/infrastructure/prompt/state_tone.py`
  - `affection_tone(>=80)`：移除強推 `"可以主動撒嬌、分享、開玩笑"` 之固定演繹指令，改為中性關係深度描述（如「非常親近、彼此放心，親近的表現方式依角色自身性格與說話風格而定」）。
  - `energy_tone(>=70)`：移除強推 `"語氣可以活潑、主動開話題"`，改為中性精力描述（如「精神充足、狀態清醒，外顯的熱度與話量仍依角色本身性格決定」）。

#### G3. `PROSE_NATURALNESS_LINES` 新增第 5 條（僅聊天／主動訊息）
- **檔案：** `src/kokoro_link/infrastructure/prompt/prose_naturalness.py`
- **範圍嚴格限定：** 僅於 `PROSE_NATURALNESS_LINES` 新增第 5 條，**不動** `SHARED_PROSE_CORE_LINES` 與 `FICTION_PROSE_LINES`（不影響創作功能）。
- **內容重點（對應 12.1 剩餘 4 類日常聊天 AI 味）：**
  1. 避開把日常互動包裝成商品／服務雙關或硬湊文案比喻；
  2. 對方隨口發問時保持當下對話口氣，不要切換成百科定義或規則說明書；
  3. 省略 AI 制式安全安撫與思考過程外露（「不用急著回，只是讓妳知道」「先確認免得亂猜」等）；
  4. 不機械複製對方上一則訊息結尾的 emoji，是否使用與用哪一個依角色自身習慣決定。

#### G4. `operator_persona` 免責附註剝離與 `schedule/planner.txt` 去 PM 腔
- **Persona 提取／整合 Prompt 源頭收斂：**
  - `src/kokoro_link/data/prompts/persona/extractor.txt` 與 `src/kokoro_link/data/prompts/persona/consolidator.txt`：明確要求每筆事實精簡至 **15–40 字**，只記錄已確認的核心事實，**禁止**附加「僅記錄當次情境／不推定／尚無後續證據」等免責／法務式尾註。
- **渲染期防禦性剝離（零 DB 變更）：**
  - 在 `src/kokoro_link/application/services/operator_persona_service.py` 新增 `_clean_persona_value_for_prompt(value: str) -> str`，剝除尾端免責／不推定附註子句；若剝除後為空字串則**回退保留原值**（確保不遺失資訊）。
  - 套用於 `_render_layer1`、`_render_layer2`、`_render_layer3`，不改寫資料庫內容。
- **排程規劃器去 PM／文青 AI 腔：**
  - 在 `src/kokoro_link/data/prompts/schedule/planner.txt` rule 10 補充一句平實動作描述指示：以日常具體動作與狀態書寫，避開「交付期限」「進度壓力」「留白給自己」等專案管理或抒情散文腔。

### 12.4 預期影響檔案、驗證計畫與待確認事項

#### 實作檢核清單（待確認後執行）
- [x] **G1：** 擴充 `llm_phrase_habit_extractor.py::is_filtered_phrase_habit` 與 `_build_prompt`
- [x] **G2：** 新增 `sections/dialogue.py::_character_voice_anchor` 並接入 `sections/order.py::SECTION_ORDER`；中性化 `state_tone.py::affection_tone` 與 `energy_tone`
- [x] **G3：** 於 `prose_naturalness.py::PROSE_NATURALNESS_LINES` 新增第 5 條（保留 `SHARED_PROSE_CORE_LINES` 與 `FICTION_PROSE_LINES` 不變）
- [x] **G4：** 更新 `data/prompts/persona/extractor.txt`、`consolidator.txt`、`data/prompts/schedule/planner.txt` rule 10；於 `operator_persona_service.py` 新增並套用 `_clean_persona_value_for_prompt`
- [x] **測試與黃金檔：** 新增 Phase G 單元測試覆蓋 G1（5 類過濾與合法口癖保留）、G2（聲線錨點位置／空值略過／`state_tone` 中性文案）、G3（僅聊天／主動生效且不改創作常數）、G4（免責尾註剝離與空值回退）；視需要更新 `prompt_golden/` 與 `prompt_sections/` 測試
- [x] **文件同步與檢查：** 更新 `docs/atlas/flows/chat-turn.md`、`FORK_DELTA.md`、`FEATURE_MANUAL.md`；執行 `atlas_check.py` 與 `fork_delta_check.py` 確認零錯誤
- [x] **發布：** 範圍化 `local:` commit、push `local/customizations`、等待 GHCR 不可變 digest、部署 Coolify 四個 app 角色並完成 6/6 healthy／`/health`／版本／媒體／單一 Telegram lock 驗證
- [x] **（已完成）** Jc 線上 `behavioral_patterns`（`phrase_habit`，429 列）已本地備份並交易式刪除 `110` 列（`429 -> 319`）

### 12.5 部署與驗證紀錄（2026-12-20，by Antigravity）

- **Source commit：** `f199db827c5554cc05d0ae8d6b5708e6205f2ce2`（`local/customizations`，41 files，`+666 / -86`）
- **GHCR 不可變 digest：** `sha256:825cb24a95ed47adff05d6d9300830cab7dacb601cd0c68ffc804cafebe8f920`（`built_at: 2026-12-20T06:21:55Z`）
- **Compose 備份：** `C:\Entertainment\yuralume\backups\coolify-compose-pre-f199db8.yml`（`8,285` bytes）
- **線上驗證：** 6/6 `(healthy)`（`postgresql` `2358fcba361e` 與 `storage` `e92cd8b28e48` 未更動）；`/health` 3× 200 `{"status":"ok","site_settings_overlay":"db"}`；`/api/v1/system/version` `f199db827c5554cc05d0ae8d6b5708e6205f2ce2`；`/` 200（`2,512` bytes）；`/api/v1/characters` 401；公開資源 `/favicon.png` 200（`37,883` bytes）；`alembic_version=r3l4ev0l10066`；4/4 `runtime_process_heartbeats` `healthy` 於 `f199db8`（9–12s，`connector=running`）；雙 Telegram `enabled=true`/`mode=polling`/`no_err=true`、單一 lock owner `telegram-polling-451f1d6e-05ee-460f-9296-f8a453abe91f`（`until_s=85`）；近 3 分鐘四個 app 容器日誌零 `ERROR`/`Traceback`/`AttributeError`/`CRITICAL`。
- **Jc `phrase_habit` 交易式清理完成：** `429 -> 319`（`DELETE 110` 單一交易 `COMMIT`，保留本地備份 `C:\Entertainment\yuralume\backups\jc-phrase-habits-backup-2026-12-20.json`）。
- **Phase G 補丁部署（`f631bba`，2026-12-20，by Antigravity）：** 抽共用 `character_identity.py::render_character_voice_anchor_lines` 接入主動訊息 `llm_decider.py::_build_prompt` 尾端（`decider_instructions` 之前），並於 `PROSE_NATURALNESS_LINES` 第 5 條補上文青「卻像／彷彿」反差比喻與「感嘆＋比喻＋你會不會…」三段式約束（不動創作層）；GHCR `sha256:38ea2637a046a914b444cf24882ad08dead567fc7b4c8999af1459f7495cb112`（`built_at: 2026-12-20T06:31:59Z`），compose 備份 `C:\Entertainment\yuralume\backups\coolify-compose-pre-f631bba.yml`（`8,285` bytes）；6/6 `(healthy)`、`/health` 3× 200、version `f631bbaee86db5c1c62b51cb5740cb685f7255b3`、`/` 200、`/api/v1/characters` 401、`/favicon.png` 200（`37,883` bytes）、`alembic=r3l4ev0l10066`、`jc_phrase_habits=319`、4/4 heartbeats `healthy` 於 `f631bba`（`connector=running`）、雙 Telegram `enabled=true`/`no_err=true`、四容器零錯誤。

#### 啟動前待 owner 確認的 2 個問題
1. 是否確認上述 **Phase G（G1–G4）** 設計，並授權開始實作、測試、push 與部署 Coolify？（本輪零 DB migration、零自動刪改線上資料。）
2. 是否同步授權對線上 Jc 既有 `behavioral_patterns`（`phrase_habit`，目前 **429** 列）先做本地備份並列出符合 G1 新過濾規則的重複／AI 套路列清單，經您目視確認後再執行清理？

---

## 13. Phase H：反鏡像／反鸚鵡學舌（止住照抄玩家開場、句型骨架與 emoji）（2026-12-27，by Antigravity）

- **Status:** `Approved — implementing Option A (H1–H4, 正向優先＋保守門檻)`（**零 DB migration**、不動創作層 `FICTION_PROSE_LINES`）

### 13.0 防收縮三項護欄（Owner 核准選項 A，2026-12-27）
1. **正向引導優先（H1/H2）**：明講「用角色自己的反應、吐槽、反虧或延伸接話，維持原本的篇幅與熱度」，避免寫成負面禁令牆導致 LLM 「不做不錯」而縮成省話短句。
2. **保守門檻（H3）**：單次偶發絕不觸發，須在最近 4 組 `(USER, ASSISTANT)` 對話對中至少 `2` 組命中鏡像才送出中性提醒，並跳過玩家 `<= 6` 字的極短句（如「早安」「好喔」）。
3. **作用域隔離**：`render_character_voice_anchor_lines(..., include_anti_mirroring=True)` 僅於聊天路徑（`sections/dialogue.py`）開啟，主動訊息維持 `False` 不變。

### 13.1 問題描述（owner 實測回饋）
- 整體 AI 腔與語感已明顯改善，但近期聊天中角色會明顯**複製玩家的說話模式與 emoji**。
- 典型形態（非全句照抄，但呈現強烈鏡像複讀感）：
  - 玩家說：`「哈哈哈，你這樣 xxxxx <emoji>」`
  - 角色回：`「哈哈哈，我這樣就 xxxx <同一個 emoji>」`

### 13.2 程式碼根因（4 個結構盲區）
1. **`prose_naturalness.py::PROSE_NATURALNESS_LINES` 第 5 條位置太前且範圍太窄**：位於早期 `stable_prefix`（近因權重低），且目前只寫「不機械照抄對方上一則**結尾的** emoji」，完全沒涵蓋開場笑聲／語助詞、換主詞式對稱句構改寫與句中 emoji。
2. **`data/prompts/chat/instructions_footer_style.txt` 只防「跟自己重複」**：目前只寫「主動與**自己**上一輪錯開開場方式與收尾形態」，沒有提醒避開複製**對方本輪**的開場詞、句型骨架與 emoji。
3. **`infrastructure/diversity/reply_evidence.py::build_reply_diversity_evidence` 丢棄了所有 `USER` 訊息**：只抽 `MessageRole.ASSISTANT` 互比，對跨輪 `(USER, ASSISTANT)` 的成對鏡像（照搬開頭、同 emoji、高 bigram 重疊）完全零偵測。
4. **`data/prompts/self_repetition/extractor.txt` 未檢查鏡像覆誦**：現有 3 類檢查只抓角色自身文體套路與 AI 腔，未將「模仿／複讀對方本輪開場、句型與 emoji」納入審稿項目。

### 13.3 修復方案（H1–H4，維持 LLM-first、零硬式黑名單）

| 編號 | 檔案與變更 | 目的 |
|---|---|---|
| **H1** | `src/kokoro_link/infrastructure/prompt/character_identity.py::render_character_voice_anchor_lines`（緊鄰 `latest_user_message` 之後）＋ `src/kokoro_link/data/prompts/chat/instructions_footer_style.txt` | 在最高近因區補上精準反鏡像提醒：以角色自己的口吻與句式接話，不照搬對方本輪的開場笑聲／語助詞（如「哈哈哈」「笑死」「欸」）、不做換主詞式句型照抄（如對方「你這樣…」→ 自己「我這樣就…」）、不機械複製對方剛用的 emoji（是否使用依角色自身習慣）。 |
| **H2** | `src/kokoro_link/infrastructure/prompt/prose_naturalness.py::PROSE_NATURALNESS_LINES` 第 5 條 | 由僅限「結尾的 emoji」擴充至「開場語助詞／笑聲、換主詞對稱句構改寫與句中／句尾 emoji 鏡像」；嚴格保留 `SHARED_PROSE_CORE_LINES` 與 `FICTION_PROSE_LINES` 不變。 |
| **H3** | `src/kokoro_link/infrastructure/diversity/reply_evidence.py`（新增 `_user_mirroring_evidence_lines(recent_messages)`） | 掃描最近最多 4 組相鄰 `(USER, ASSISTANT)` 對話對（去除 `*動作*` 前綴後比對），偵測三類鏡像訊號：(a) 照搬玩家開頭笑聲／語助詞或相同 2–4 字開頭；(b) 連續 ≥2 輪複製玩家同一輪用過的 Unicode emoji；(c) 主詞互換對稱句構或高 bigram 鏡像重疊（如「你這樣…」→「我這樣…」）。命中時輸出中性、非封殺式文體證據線（不硬攔、不建詞彙黑名單，容許自然引用／玩梗）。 |
| **H4** | `src/kokoro_link/data/prompts/self_repetition/extractor.txt` | 新增第 4 類檢查「鏡像覆誦／模仿對方說話模式（照搬對方開場、對稱換主詞骨架或同款 emoji）」，保留原有「順著話題回答不算重複、禁封殺話題、禁全面禁用 emoji」護欄。 |

### 13.4 測試與驗證計畫
- 單元測試覆蓋：
  - **H1/H2**：驗證 `character_voice_anchor`、`instructions_footer_style.txt`、`PROSE_NATURALNESS_LINES` 均含反鏡像指引，且 `SHARED_PROSE_CORE_LINES` / `FICTION_PROSE_LINES` 未受影響；
  - **H3**：驗證 `_user_mirroring_evidence_lines` 對鏡像開場（「哈哈哈」／相同前綴）、連續同 emoji、主詞對稱高 bigram 重疊皆正確產出提示，而對正常順話題回答、偶發單次引用或玩梗不誤報；
  - **H4**：驗證 `self_repetition/extractor.txt` 含第 4 類與既有護欄；
  - 視需要同步更新 `tests/unit/prompt_golden/`，並執行 `atlas_check.py` / `fork_delta_check.py` 與目標回歸套件。

### 13.5 待 owner 確認
- 是否確認上述 **Phase H（H1–H4）** 設計，並授權開始實作、測試、push 與部署 Coolify？（零 DB migration、零線上資料修改。）
