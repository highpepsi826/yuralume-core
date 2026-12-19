# 創作專區（Studio）去 AI 腔與敘事品質優化設計（I-46）

- **Status:** Draft — 已完成正式庫成品抽樣診斷與 `Q1`–`Q5` 收斂，待 Owner 最終確認開工（零程式碼／前端／DB 改動）
- **Owner Decisions（2026-12-19）：**
  - `Q1`: Phase 1–4 全部納入（且全案零 Alembic migration）。
  - `Q2`: 預設文風採 **`web_novel`（明快網文節奏）**，另附 `balanced`／`plain_literary`／`visual_novel` 與**玩家可自訂文風＋Few-Shot 文風樣本**。
  - `Q3`: `story/`（`beat_scene_writer.txt`、`expander_scene.txt`）併入 Phase 1。
  - `Q4`: 管理端新增獨立保守的 **`site.studio_sampling`**（與聊天 `site.llm_sampling` 隔離）。
  - `Q5`: 已完成正式庫唯讀成品抽樣診斷（見 §1.1，報告資料存本機非 repo）。
- **Backlog ID:** `I-46`
- **Baseline Commit:** `1736f24`
- **Related:** `I-45`（[SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md](SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md)）、[docs/atlas/change-map.md](docs/atlas/change-map.md) §13
- **Created:** 2026-12-19 `(by Antigravity)`

> **隱私原則：** 本文件僅記錄程式碼結構查證、外部公開方法論整理與設計提案，**不包含**任何私密對話逐字稿、正式庫故事內容或憑證。

---

## 1. 問題現況與創作專區程式碼實測盤點

創作專區（Studio）目前包含三條會產出敘事散文的管線：**短篇小說（Fusion Story）**、**分歧劇場（Branching Drama）**與**劇情弧場景（Story Arc Scene）**。它天生具備「大綱 → 初稿 → 編審（Critic）→ 潤稿（Polisher）」的分層架構，但實測程式碼後發現 **6 項明確缺口**：

| # | 缺口 | 實測證據（`file::Symbol`） | 影響 |
|---|---|---|---|
| 1 | **Critic／Polisher 角色聲線盲區** | `fusion_story_critic.py::_build_prompt`、`fusion_story_polisher.py::_build_whole_prompt`、`_build_spot_prompt`、`branching_drama_critic.py::_build_prompt` 全都只傳入 `cast = "、".join(b.short_label() for b in briefs)`（角色名字字串），**未傳 `speaking_style` 或性格聲線**。 | 即使 `data/prompts/branching/critic.txt` 第 5 項明確要求檢查「對白是否貼合角色說話風格」，Critic 實際上完全看不到說話風格，無法抓出聲線漂移（voice drift）。 |
| 2 | **三條管線全面欠缺中文去 AI 腔紀律** | `fusion/writer.txt`、`fusion/critic.txt`、`fusion/polisher_whole.txt`、`fusion/polisher_spot.txt`、`branching_drama_director.py`、`branching/critic.txt`、`branching/polisher.txt`、`story/beat_scene_writer.txt`、`story/expander_scene.txt` 皆**未接入** `infrastructure/prompt/prose_naturalness.py::PROSE_NATURALNESS_LINES`。 | 小說／劇場只寫籠統的「具體感官、別用抽象詞」，對反物理英譯動詞、言情／緊張生理罐頭詞、對偶數值公式、段尾偽哲理昇華、動作後翻譯情緒等典型 AI 腔毫無防線。 |
| 3 | **分歧劇場初稿與互動回合無描寫紀律** | `branching_drama_director.py::_build_narrate_prompt` 僅寫「以小說敘事風格寫出這個段落」；`_build_scene_response_prompt`（玩家即時互動回合）不僅無描寫紀律，且**無 Critic／Polisher 複審**。 | 分歧劇場比短篇小說更容易掉回平鋪直敘、統一書面腔與罐頭表情描寫。 |
| 4 | **缺乏跨幕節奏與重複觀測證據** | `fusion_story_service.py::_stage_polish` 已是 Critic-first 迴圈（上限 `_MAX_POLISH_ROUNDS=3`；註：L162–163 註解仍誤寫「Round 1 is always a blind polish」）。但 Critic 僅靠純文本盲看 5,000–8,500 字全文，無確定性節奏統計。 | 模型在長文裡不容易自行察覺「連續多段句長齊一」「連續同主詞起段」「破折號／省略號過密」「跨幕重複同類生理反應」。 |
| 5 | **缺乏文風預設與 Few-Shot 文風錨點** | 全站創作只依賴操作者單句 `prompt_text`，無敘事文風選項（例如克制白描／細膩情感／明快網文節奏），也無文風樣本欄位。 | 不同玩家對「好讀」的審美不同；只靠負面禁令容易把所有文章洗成同一種乾巴巴的腔調。 |
| 6 | **無獨立創作採樣策略** | 創作管線未接入採樣覆寫；且**不可直接共用**聊天 `site.llm_sampling`（`planner`／`critic`／`classify` 屬結構化 JSON 絕不可昇溫；5,000–8,500 字長文若吃高 `frequency_penalty`，容易懲罰重複出現的角色名與關鍵道具）。 | 無法針對長篇寫作與潤稿單獨校準溫度與多樣性。 |

### 1.1 正式庫成品抽樣實證診斷（2026-12-19，唯讀抽樣）

樣本來源（本機私有非 repo）：`C:\Entertainment\yuralume\reviews\2026-12-19-studio\studio_samples.json`（涵蓋全部 `4` 篇 `ready` `fusion_stories`：3 篇完整短篇 `6f6b6019` 12.5k / `606beb1a` 10.3k / `86c741dd` 9.9k 字＋1 篇多數 fallback 的 `1ddc0b6d` 2.6k 字；`0` 筆 `branching_dramas`；以及 `161` 筆 `story_events` 中最新 `20` 筆）。僅記錄彙總指標與抽象模式：

| 指標 | 完整短篇 3 篇（`6f6b6019` / `606beb1a` / `86c741dd`） | 最新 `story_events`（n=20） | 關鍵診斷 |
|---|---|---|---|
| **比喻 `「像」` 過載** | **`83` / `76` / `67` 次**（旁白佔 `81`/`70`/`66`；`像是在／像是要／像某種` 達 `11`/`5`/`3`） | `1` 次 | 約每 **130–150 字**就出現 1 個「像」——比喻過度密集是短篇最大 AI 味來源。 |
| **身體微部位罐頭詞**（`指尖／掌心／指節／指腹／鎖骨／喉結／眉心／耳尖／下顎／肩線`） | **`38` / `33` / `38` 次**（單篇 `指尖` 15、`掌心` 10、`指節` 8） | `0` 次 | 每 **250–300 字** 1 次微部位特寫，呈現極強的言情／網文套動作慣性。 |
| **Critic／Polisher 實質放行（未改動段數）** | **`200/215 (93.0%)`** / **`146/154 (94.8%)`** / **`136/136 (100%)`** | — | 現行 Critic 缺乏 AI 腔判準、角色聲線與統計證據時，幾乎全數直接放行。 |
| **天色／光影／環境空轉起幕** | `2/8` / **`6/8`** / `3/8`（合計 **`11/24` 幕＝45.8%**） | — | 近半數幕次以天氣、光線、窗外或杯具等環境描寫起手。 |
| **盤點排比與對偶公式** | 三連頓號合計 **14 次**（單篇最高 7）；`不是…(而)是…` 合計 **11 次** | `0` 次 | `不是 X，而是 Y` 與三連頓號穩定反覆出現。 |
| **限定副詞／延遲動作拐杖** | `只(是/剩/有/見/把/往/在/能)` **`21`/`21`/`30`** 次；`停了半秒／沒急著／沒立刻` **`8`/`5`/`10`** 次 | — | 敘述語氣偏「刻意克制／慢動作延遲」的單一模板。 |
| **每幕與全篇字數超標** | raw beats 合計 `12,302` / `10,200` / `9,915` 字（單幕最高 `2,524` 字） | 均 `99.5` 字 | 超出 `planner` 上限（`8,500` 字、每幕 `700–1,000` 字），Polisher 亦未收斂。 |
| **句長結構與 `……` 密度** | 均句長 `19.6–21.7` 字（`CV=0.54–0.65`）、`……` `0.9–1.0/1k` 字 | 均句長 **`37.2` 字**（`≥45` 字佔 **`26.9%`**、`≤12` 字僅 **`1.9%`**、`CV=0.46`）、**`50%` 含 `……`**（**`4.9/1k` 字**） | `story_events` 明顯偏長句壓縮摘要腔，省略號密度是短篇的 **5 倍**。 |

> **實證結論：** 短篇小說最大元兇依序為 **(1) Critic／Polisher 近 95–100% 放行、(2) `「像」` 比喻過載（~75 次/篇）、(3) 身體微部位罐頭詞（~36 次/篇）、(4) 環境空轉起幕（45.8%）與字數超標**；劇情弧 `story_events` 則主病在 **37.2 字長句＋`50%` 含 `……`**。這些實測證據已直接校準 §5 Phase 1 與 Phase 3 的規則與觀測閾值。

---

## 2. 2025–2026 AI 小說／長篇創作實務參考整理

綜合 2025–2026 年公開的 AI 輔助長篇小說實務、中文網文／小說去 AI 味經驗，以及多代理敘事架構（如 *StoryWriter*、*WRitEer* 的 Reader-Editor-Writer 迴圈與 Role-Playing Simulation 研究）：

### 2.1 可直接吸納的高槓桿作法

1. **以結構化機械約束取代空泛形容詞（Anti-Slop Constraints）**
   - 空泛的「寫得自然一點／像真人作家」幾乎無效；真正有效的規則是**可觀察、可驗證的結構約束**：
     - **禁段尾／幕尾偽哲理昇華（Ban Epiphanic Endings）**：禁止每幕結尾硬補「那一刻他忽然明白……」「有些東西不需要說出口……」，改收在動作、對白或未解的具體畫面。
     - **禁寫完動作又替讀者翻譯情緒**：已經演出動作後，不再補一句「那是一種近乎……的溫柔／焦躁」。
     - **句長錯落（Bit-Stream Cadence）**：打破均勻的中等長句（主語＋動詞＋受詞），刻意穿插極短句（3–5 字）與節奏流暢的中長句。
     - **兩段克制原則（Two-Paragraph Anti-Wryness）**：避免連續每段都硬抖機靈、下旁觀金句或反諷註解；連續兩段有修飾／點評感後，下一段必須回到樸素平實的直述。
     - **標點節制**：嚴控 `……` 與 `——`（破折號）的戲劇化濫用，特別是避免用冒號／破折號製造假懸念。
     - **禁每幕天色光影空轉起手**：開頭優先切入動作、對白或具體衝突物件，不固定先寫一段天氣、窗外光線或冷掉的飲料。
2. **規劃與散文解耦（Multi-Step Decoupling）**
   - 共識是不要讓模型邊發明劇情邊寫好文筆（Blueprint → Beats/Skeleton → Flesh → Audit/Polish）。Yuralume 的 `planner → writer → critic → polisher` **已經具備這個骨架**，真正的短板不在管線缺環，而在「編審／潤稿資訊不足（沒角色聲線）」與「審稿軸沒對準中文 AI 腔」。
3. **多代理角色聲線指紋（Dynamic Voice Fingerprint）**
   - 解決長篇最常見的「所有角色越寫越像同一個人、旁白腔吞噬對白腔」：給 Critic 和 Polisher 一份精簡的角色聲線卡（`speaking_style`、句長傾向、口癖邊界、性格基調），專門核對**對白是否像這個角色說的話**，而不是像作者在幫他唸旁白。
4. **中文長篇／網文去 AI 味重點**
   - **加強白描與物理動詞權重**：用符合現實物理與中文日常習慣的強動詞，取代翻譯腔、心理諮商語氣與「彷彿在訴說著」。
   - **對話帶潛台詞、停頓與立場**：避免角色像在辯論或輪流做資訊解說（on-the-nose exposition）；容許答非所問、打斷與偏見。
   - **五感錨定進劇情**：寫景必須服務角色當下行動與情緒，不為了寫景而堆疊辭藻。
5. **Few-Shot 文風樣本投喂（Style Anchor）**
   - 2025–2026 最受推崇的去味手段不再只是加長禁詞表，而是投喂 **1–3 段（約 300–1,000 字）目標文風樣本**，讓模型直接校準句長分佈、留白克制度、標點習慣與敘述距離——這是負面禁令難以單獨達到的效果。

### 2.2 明確取捨（不直接照搬到 Yuralume 的作法）

- **不做死板字面禁詞黑名單硬攔**：遵循 Yuralume 既有 LLM-first 原則，以「語意判準＋少數代表性反例」引導寫手與 Critic，不寫正則替換或硬擋詞表（避免誤殺合理語境與粉紅大象效應）。
- **不把聊天的「純日常短口語」套到小說旁白**：短句口語僅用於角色對白；敘事旁白仍須保留文學節奏與畫面承載力。
- **不對長文套用高 `frequency_penalty`**：短篇 5,000–8,500 字必須自然重複角色名、地點與核心意象錨點；過高懲罰會造成代名詞混亂與劇情漂移。
- **不強制改寫為單一網文「每章爽點鉤子」模板**：Yuralume 創作涵蓋療癒、日常、情感與懸疑多種類型，節奏偏好應交由文風預設或玩家提示決定，而非寫死在底層。

---

## 3. 設計目標與明確非目標（Non-Goals）

### 3.1 目標
1. 讓 **短篇小說（Fusion Story）**、**分歧劇場（Branching Drama）** 與（視 `Q3`）**劇情弧場景（Story Arc Scene）** 共用 `I-45` 已驗證的核心去 AI 腔紀律，並加上創作專用的敘事與防昇華規則。
2. 徹底修補 `FusionStoryCritic`、`FusionStoryPolisher`、`BranchingDramaCritic` 看不到角色 `speaking_style` 的聲線盲區。
3. 在不引入死板關鍵字黑名單的前提下，以輕量確定性節奏統計輔助 Critic 發現長文統計慣性。
4. 保持模組化與可擴充性，預留文風預設（Style Preset）、Few-Shot 文風樣本（Style Anchor）與獨立創作採樣參數的落點（Phase 4）。

### 3.2 明確非目標（Non-Goals）
- Phase 1–3 **不**新增 Alembic migration 或更改資料庫表結構。
- **不**修改 `fusion`／`branching` 的記憶隔離契約（`build_persona_only` 維持隔離聊天記憶）。
- **不**移除或弱化既有 Critic 必修項 #7–9（結構外露／語言不符／可見截斷）。
- **不**更動既有聊天／主動訊息已上線的 `I-45` 行為或 `site.llm_sampling` 聊天設定。
- **不**實作硬式字面禁詞正則替換或自動重寫既有已定稿作品。
- 本設計文件階段**不**修改任何 `src/`、`frontend/`、`alembic/` 或生產資料。

---

## 4. 不可變資料與安全規則

1. **記憶隔離不變式**：`BranchingDrama` 必須持續使用 `FusionCharacterBriefBuilder.build_persona_only`；新增給 Critic 的聲線摘要**只能**取自角色人設欄位（`name`、`speaking_style`、`personality` 摘要），絕不可夾帶聊天記憶。
2. **Critic 必修項守門不變式**：`fusion/critic.txt` 與 `branching/critic.txt` 的第 7–9 類必修項（結構外露／語言不符／可見截斷）必須完整保留且維持 `severity = 2`。
3. **JSON 結構化階段零採樣覆寫**：`fusion/planner`、`fusion/critic`、`branching/planner_*`、`branching/critic`、`branching_drama_director::_build_classify_prompt`、`branching_drama_director::_build_scene_response_prompt`（若需 JSON）等結構化輸出階段，絕不可套用昇溫或高 penalty。
4. **Fail-soft 與向後相容**：新增至 `CharacterBrief` 的輔助方法與節奏觀測器必須在資料缺漏（無 `speaking_style`、短文本）時靜默回空或退回預設，絕不中斷生成任務；所有提示模板佔位符須有預設值並通過既有解析強健性測試。
5. **語系遵循不變式**：所有玩家可見散文與新增寫作指引須持續尊重 `render_operator_language_hint(operator_primary_language)`，不硬寫死語言覆蓋。

---

## 5. 分階段詳細設計（Phase 1–4）

### Phase 1：去 AI 腔分層模組＋創作寫手／編審／潤稿全線接軌（零 migration）

#### 1.1 拆分 `infrastructure/prompt/prose_naturalness.py`
保持 `PROSE_NATURALNESS_LINES` 對既有聊天／主動呼叫端的**完全向後相容**，將規則重構為三層：
- **`SHARED_PROSE_CORE_LINES`**：聊天與創作真正共通的高信噪比底層
  - 物理常理與直白動詞（避開反物理擬人與英譯動詞，如「視線落回／佔住視線／熱氣漫開／把情緒接住」）。
  - 避開緊張／保護罐頭詞（如「指節／手臂收緊／呼吸一滯／下意識／發冷／別硬扛／撐不住」）。
  - 禁避遊戲數值對偶公式句（「多一次 X，就多一分 Y」「越 X 越 Y」「不是 X，而是 Y」）。
  - 共通 AI 腔病症：中文自然語序（不堆英譯長定語）、去官僚／系統拼裝詞、去盤點式「A、B、C」排比、去抽象空殼擠壓（「踏實感／存在感／儀式感／重量／沉澱」）。
- **`PROSE_NATURALNESS_LINES`**（既有聊天／主動用）：`SHARED_PROSE_CORE_LINES` ＋ 聊天專用句（去水點評、不裝酷說教、不必每輪硬抖機靈）。
- **`FICTION_PROSE_LINES`**（創作專用敘事層）：`SHARED_PROSE_CORE_LINES` ＋ 依 §1.1 實證校準的小說／視覺小說專屬 7 條紀律：
  1. **比喻「像…」嚴格節制（實證頭號元兇）**：每幕只保留 1–2 個最精準、新鮮的比喻，避開「像是在／像是要／像某種」的模糊湊數比喻；能直接白描動作或畫面就不用「像」。
  2. **身體微部位動作輪換（實證二號元兇）**：表達情緒或親密時用多元動作、視角、物件與站位變化，不要反覆盯著「指尖／掌心／指節／指腹／鎖骨／喉結／瞳孔微縮／唇角勾起／空氣彷彿凝固／時間像被按下暫停」。
  3. **禁段尾／幕尾偽哲理昇華與動作後翻譯情緒**：結尾收在動作、對白或未解的具體畫面，不硬補「那一刻他忽然明白……」「有些東西不必說出口……」；動作演完就留白，不再補「那是一種近乎……的溫柔／焦慮」。
  4. **旁白與對白聲線分離**：旁白克制且具畫面感；對白須符合各角色 `speaking_style`，允許口語、停頓、答非所問與潛台詞，不要讓所有角色都講統一書面語。
  5. **句長錯落與兩段克制原則**：交替短句與中長句，減少「只(是/剩/有)／停了半秒／沒急著」拐杖詞；若連續兩段有修飾金句或反諷點評，下一段須回到樸素直述；節制 `……` 與 `——`。
  6. **開場不空轉**：非必要不以天色、光線斜照、窗外景物、杯中飲品變涼起手，優先從動作、物件或對白切入。
  7. **貼合字數預算**：控制每幕與全篇篇幅接近 `target_chars`，避免注水膨脹。

#### 1.2 接入三條創作管線（含 `story/`）
- **短篇小說（Fusion Story）**：
  - `fusion_story_writer.py::_build_prompt` ＋ `data/prompts/fusion/writer.txt`：注入 `FICTION_PROSE_LINES` ＋ `${style_block}`（Phase 4 文風預設／自訂指引／Few-Shot 樣本），保留既有「每個比喻只用一次、第三人稱錨點切換」。
  - `fusion_story_critic.py::_build_prompt` ＋ `data/prompts/fusion/critic.txt`：新增審稿維度「**AI 腔與文體病症**」（比喻 `像…` 過載、微部位動作重複、對偶公式、盤點排比、段尾偽哲理昇華、動作後翻譯情緒、旁白吞噬對白聲線、天色空轉起手、字數明顯超標），並明示「若存在顯著語感慣性或統計異常必須開 findings，不得無理由全數放行」；保留必修項 #7–9。
  - `fusion_story_polisher.py::_build_whole_prompt`、`_build_spot_prompt` ＋ `polisher_whole.txt`、`polisher_spot.txt`：注入精簡版 `FICTION_PROSE_LINES` ＋ `${style_block}` 改寫準則，防止潤稿器把好句子又洗回 AI 腔。
- **分歧劇場（Branching Drama）**：
  - `branching_drama_director.py::_build_narrate_prompt`：補入 `FICTION_PROSE_LINES` ＋ `${style_block}` 與「避免重複生理反應與空轉開場」。
  - `branching_drama_director.py::_build_scene_response_prompt`：補入精簡版創作去 AI 腔、聲線分離條目與 `${style_block}`（因互動回合無 Critic／Polisher 複審，生成側約束尤其關鍵）。
  - `branching_drama_critic.py::_build_prompt` ＋ `data/prompts/branching/critic.txt`：同步新增「AI 腔與文體病症」審稿維度（與 `fusion/critic.txt` 同口徑）。
  - `branching_drama_polisher.py::_build_prompt` ＋ `data/prompts/branching/polisher.txt`：補入精簡版去 AI 腔改寫準則＋`${style_block}`。
- **劇情弧場景（已拍板 `Q3` 併入 Phase 1）**：
  - `story/beat_scene_writer.txt`、`story/expander_scene.txt`：注入精簡第一人稱版去 AI 腔規則，並**針對 §1.1 實測痛點加強節奏約束**：以 **15–25 字俐落短中句**為主（避免 35+ 字壓縮長句），以乾淨的逗號、句號收尾（除非真正遲疑，否則不使用 `……`），避免回顧總結腔與偽哲理收尾，並完整保留絕對日期紀律。

---

### Phase 2：修復 Critic／Polisher 角色聲線盲區（零 migration）

- 在 `application/services/fusion_character_brief.py::CharacterBrief` 新增：
  - `speaking_style: str = ""`（預設空字串，完全相容既有測試與呼叫端）
  - `personality_summary: str = ""`（可選精簡性格標籤，如 `"冷靜、務實、帶點傲嬌"`）
  - `voice_summary() -> str`：輸出精簡 1–2 行角色聲線卡（不含記憶庫，守住 `branching` 隔離原則）
- 由 `FusionCharacterBriefBuilder.build` 與 `build_persona_only` 填入上述兩欄（`character.speaking_style`、`character.personality`）。
- 新增共用渲染 helper `render_voice_fingerprints_block(briefs)`：
  - **注入 `FusionStoryCritic._build_prompt`**（`fusion/critic.txt` 新增 `${voice_block}` 區段）：讓 Critic 逐角色核對「對白語氣／句長／用詞是否貼合聲線，有沒有全部講成同一個旁白腔」。
  - **注入 `FusionStoryPolisher._build_whole_prompt` 與 `_build_spot_prompt`**（`polisher_whole.txt`、`polisher_spot.txt`）：確保潤稿時不會把角色原本獨特的口吻抹平。
  - **注入 `BranchingDramaCritic._build_prompt`**（`branching/critic.txt` 新增 `${voice_block}` 區段）：補齊它原本第 5 項就要求檢查、但實際上卻看不到的資料。
  - （註：`branching_drama_polisher.py` 已傳入完整 `brief_block`，保留不變。）

---

### Phase 3：長文節奏與慣性輕量觀測器＋工程細節整理（零 migration）

#### 3.1 新增 `infrastructure/diversity/fiction_evidence.py`（純觀測、不硬攔）
針對待審草稿計算輕量確定性統計（門檻依 §1.1 實測校準），輸出 0–6 行高信噪比提示餵給 `FusionStoryCritic`（全文）與 `BranchingDramaCritic`（300–500 字＋前情）：
1. **比喻 `「像」` 密度**：敘事旁白 `像` ≥ **4.5 次/千字**（或 `像是在／像是要／像某種` ≥ 3 次）時列出具體次數，提醒 Critic 抽檢刪除湊數比喻。
2. **身體微部位套詞統計**：`指尖／掌心／指節／指腹／鎖骨／喉結／眉心／耳尖／下顎／肩線` 合計 ≥ **10 次**或單一部位 ≥ **4 次**時，列出最高頻前 3 項與次數（純觀測，交由 Critic 語意判斷是否替換）。
3. **盤點式三連頓號與對偶公式次數**：三連頓號 `A、B、C` 與 `不是…(而)是…` 出現次數偏高時標註數量。
4. **句長變異係數（CV）與連續同開頭起段**：CV 偏低或連續 ≥ 3 段以相同開頭（如「他／她／角色名」）起段。
5. **標點密度過高**：`……` 或 `——` 出現次數超過篇幅比例（例：每千字超過門檻）時標註具體次數，供 Critic 核實是否戲劇化濫用。
6. **高頻重複三字／四字片語提示（排除角色名與專有名詞）**：幫助 Critic 在 6,000–12,000 字長文裡不漏抓重複的動作片語或慣用形容。

#### 3.2 註解修正與幕間接縫優化
- 修正 `fusion_story_service.py` L162–163 過時 docstring（實際程式碼 `_stage_polish` 已是 Critic-first，不是「Round 1 is always a blind polish」）。
- 評估 `fusion_story_polisher.py::polish_spots` 視窗：當 finding 的 `kind` 屬 `銜接`／轉場類時，確認前後文脈絡（`_SPOT_CONTEXT_RADIUS`）是否足夠（可維持預設 1，僅針對銜接類放寬或交由 whole polish 處理，避免 token 暴增）。

---

### Phase 4：預設「明快網文節奏」＋玩家自訂文風／Few-Shot 樣本＋獨立保守 `site.studio_sampling`（全案零 migration！）

#### 4.1 文風預設與玩家自訂文風（`studio_writing_style.py`＋`app_preferences` 零 migration 持久化）
- **新增模組 `src/kokoro_link/infrastructure/prompt/studio_writing_style.py`**：
  - 定義 `StudioWritingStyle` frozen dataclass：
    - `preset: Literal["web_novel", "balanced", "plain_literary", "visual_novel", "custom"] = "web_novel"`
    - `custom_instructions: str = ""`（≤ `500` 字，玩家自由填寫語氣、節奏、敘述距離、偏好／忌諱）
    - `style_sample: str = ""`（≤ `800` 字，Few-Shot 文風參考段落；Prompt 明文要求**只學習句長節奏、用詞克制度與標點風格，嚴禁抄襲情節與角色**）
  - **預設採 `web_novel`（明快網文節奏）**：段落輕快俐落、動作與對話推進迅速、強動詞白描、減少空轉鋪陳、節奏張弛明確（小節尾可自然留懸念鉤子，但不硬塞偽哲理總結）。
  - 另內建 `balanced`（中性均衡）、`plain_literary`（克制白描）、`visual_novel`（細膩視覺小說）、`custom`（完全以玩家自訂指引／參考樣本為主）。
  - 提供 `render_studio_writing_style_block(style)`，統一注入 `fusion/writer`、`fusion/polisher_whole`、`fusion/polisher_spot`、`branching_drama_director`（`narrate` 與 `scene_response`）、`branching/polisher`。
- **零 migration 持久化（重用既有 `app_preferences` JSON KV 表）**：
  - 玩家預設鍵：`studio_writing_style:{user_id}`（或缺 `user_id` 時 `studio_writing_style`），由輕量 service 讀寫。
  - 個別作品建立時鎖定快照：`studio_style:fusion:{story_id[:24]}` / `studio_style:drama:{drama_id[:24]}`，確保 `iterate_outline`／`iterate_beat`／`iterate_polish` 與分歧劇場後續每一幕互動都維持同一文風，不受之後改預設影響。
  - 注意：`app_preferences.key` 為 `String(64)`，上述鍵長最多 `44` 字元，完全在限制內。
- **REST API 與建立端點擴充**：
  - 新增 `GET /api/v1/studio/writing-style`、`PUT /api/v1/studio/writing-style`（讀寫玩家預設文風）。
  - `POST /api/v1/fusion-stories`（`CreateFusionStoryRequest`）與 `POST /api/v1/branching-dramas`（`CreateBranchingDramaRequest`）新增可選 `writing_style: StudioWritingStylePayload | None = None`（未帶時自動套用玩家預設，再退回 `web_novel`）。
- **前端 UI（共用元件 `StudioWritingStylePicker.vue`）**：
  - 內嵌於 `FusionStoryPage.vue` 與 `BranchingDramaPage.vue` 建立表單（可收合區塊，避免干擾簡潔操作）：
    - 文風預設選擇（預設選中 **`明快網文節奏`**）
    - **自訂文風指引**文字框（選填，≤ 500 字，切到 `custom` 或疊加補充皆可）
    - **文風參考樣本**文字框（選填，≤ 800 字，提示「僅學習句長、節奏與克制度，不抄內容」）
    - 「儲存為我的預設文風」按鈕（同步三語系 `zh-TW` / `en-US` / `ja-JP` i18n）

#### 4.2 管理端獨立保守採樣 `site.studio_sampling`（零 migration，熱更新）
- 完全比照 `I-45` 的 `site.llm_sampling` 架構，獨立新增群組 **`studio_sampling`**（與聊天 `site.llm_sampling` 互不干擾）：
  - `bootstrap/settings.py`：`StudioSamplingSettings`
  - `infrastructure/app_runtime_settings/schemas.py`：`StudioSamplingRuntimeConfig`（納入 `APP_SETTINGS_GROUPS`、`SITE_SETTINGS_HOT_GROUPS`）
  - `bootstrap/site_settings_holder.py`、`bootstrap/app_runtime_settings_seed.py`
  - 保守預設與上限：
    - `enabled: bool = True`
    - `temperature: float | None = 0.85`（滑桿 `0.50–1.05`）
    - `top_p: float | None = None`（選填，`0.50–1.00`）
    - `presence_penalty: float | None = 0.15`（滑桿 `0.00–0.40`）
    - `frequency_penalty: float | None = 0.05`（滑桿 `0.00–0.20`，刻意低上限避免長篇懲罰角色名與核心道具）
  - 前端：`frontend/src/utils/api/appSettings.ts`、`frontend/src/pages/admin/SiteSettingsAdminPage.vue`（獨立區塊「創作專區採樣參數」滑桿＋即時數值＋恢復預設值＋儲存）＋三語系 i18n。
- **嚴格隔離作用點**（透過既有 `bind_sampling_overrides(...)` context manager，**絕不觸及 JSON 結構化呼叫**）：
  - **套用**：`FusionStoryWriter.write_beat`、`FusionStoryPolisher.polish_whole` / `polish_spots`、`BranchingDramaDirector.narrate`、`BranchingDramaPolisher.polish`。
  - **禁止套用**：`fusion_story_planner`、`fusion_story_critic`、`branching_drama_planner`、`branching_drama_critic`、`branching_drama_director::_build_classify_prompt`、`branching_drama_director::_build_scene_response_prompt`（JSON）、`story/beat_scene_writer`（JSON）。

---

## 6. 受影響組件清單

| 層／模組 | 檔案路徑 | 核心符號／區段 | 對應 Phase |
|---|---|---|---|
| Prompt Prose | `src/kokoro_link/infrastructure/prompt/prose_naturalness.py` | `SHARED_PROSE_CORE_LINES`、`PROSE_NATURALNESS_LINES`、`FICTION_PROSE_LINES` | Phase 1 |
| Character Brief | `src/kokoro_link/application/services/fusion_character_brief.py` | `CharacterBrief`、`voice_summary()`、`render_voice_fingerprints_block()` | Phase 2 |
| Fusion Writer | `src/kokoro_link/application/services/fusion_story_writer.py`、`src/kokoro_link/data/prompts/fusion/writer.txt` | `_build_prompt` | Phase 1 |
| Fusion Critic | `src/kokoro_link/application/services/fusion_story_critic.py`、`src/kokoro_link/data/prompts/fusion/critic.txt` | `_build_prompt` | Phase 1, 2, 3 |
| Fusion Polisher | `src/kokoro_link/application/services/fusion_story_polisher.py`、`src/kokoro_link/data/prompts/fusion/polisher_whole.txt`、`polisher_spot.txt` | `_build_whole_prompt`、`_build_spot_prompt` | Phase 1, 2 |
| Fusion Orchestrator | `src/kokoro_link/application/services/fusion_story_service.py` | `_stage_polish`、L162 過時 docstring | Phase 3 |
| Drama Director | `src/kokoro_link/application/services/branching_drama_director.py` | `_build_narrate_prompt`、`_build_scene_response_prompt` | Phase 1 |
| Drama Critic | `src/kokoro_link/application/services/branching_drama_critic.py`、`src/kokoro_link/data/prompts/branching/critic.txt` | `_build_prompt` | Phase 1, 2, 3 |
| Drama Polisher | `src/kokoro_link/application/services/branching_drama_polisher.py`、`src/kokoro_link/data/prompts/branching/polisher.txt` | `_build_prompt` | Phase 1 |
| Story Arc（已納入 Q3） | `src/kokoro_link/data/prompts/story/beat_scene_writer.txt`、`expander_scene.txt` | narrative constraints（15–25 字俐落短中句、壓低 `……`） | Phase 1 |
| Fiction Evidence | `src/kokoro_link/infrastructure/diversity/fiction_evidence.py`（新增） | `build_fiction_cadence_evidence` | Phase 3 |
| Writing Style | `src/kokoro_link/infrastructure/prompt/studio_writing_style.py`（新增）、`application/services/studio_writing_style_store.py`（新增）、`api/routes/studio_jobs.py`（或 `studio_writing_style.py`） | `StudioWritingStyle`、`GET/PUT /api/v1/studio/writing-style`、`app_preferences` 快照 | Phase 4 |
| Studio Sampling | `bootstrap/settings.py`、`infrastructure/app_runtime_settings/schemas.py`、`bootstrap/site_settings_holder.py`、`bootstrap/app_runtime_settings_seed.py`、`bootstrap/container.py` | `StudioSamplingSettings`、`StudioSamplingRuntimeConfig`、`site.studio_sampling` | Phase 4 |
| Frontend UI & i18n | `frontend/src/components/studio/StudioWritingStylePicker.vue`（新增）、`FusionStoryPage.vue`、`BranchingDramaPage.vue`、`SiteSettingsAdminPage.vue`、`utils/api/appSettings.ts`、`i18n/locales/{zh-TW,en-US,ja-JP}.ts` | 自訂文風＋Few-Shot 樣本＋創作採樣滑桿 | Phase 4 |

---

## 7. 遷移、相容性與回滾計畫

- **資料庫 migration：** **全案 Phase 1–4 完全零 migration**（玩家預設文風、作品文風快照與 `site.studio_sampling` 皆重用既有 `app_preferences`／`app_runtime_settings` JSON KV 鍵值表）。
- **向後相容：**
  - `PROSE_NATURALNESS_LINES` 維持相同名稱與語意，不破壞 `I-45` 聊天與主動訊息測試及 golden snapshots。
  - `CharacterBrief.speaking_style` 與 `personality_summary` 皆設預設值 `""`，所有舊單元測試構造式無須強制修改。
  - 模板新佔位符（如 `${prose_rules}`、`${voice_block}`、`${evidence_block}`）皆允許空字串退化，不影響既有自訂覆寫或舊呼叫端。
- **回滾策略：** 零 schema 變更，直接退回前一個 GHCR 不可變 digest 即可（無資料遷移風險）。

---

## 8. 測試與驗證案例

1. **分層模組相容性**：`PROSE_NATURALNESS_LINES` 內容與 `I-45` 基線相容，不破壞 `tests/unit/prompt_golden/`；`FICTION_PROSE_LINES` 含小說專用 6 條且不含「碎片短回／不拆兩段」等聊天規則。
2. **聲線盲區修復**：`FusionStoryCritic`、`FusionStoryPolisher`（whole & spot）、`BranchingDramaCritic` 之組裝 Prompt 確實包含角色 `speaking_style`，且 `BranchingDrama` 仍維持零聊天記憶洩漏。
3. **Critic 必修項保留**：`fusion/critic.txt` 與 `branching/critic.txt` 仍包含必修項 #7–9 且 JSON schema／解析強健性測試全過。
4. **節奏觀測器**：對人工合成的「句長極齊一／連續同主詞起段／大量 `……` 與 `——`／重複四字片語」文本正確產出統計提醒，且對正常錯落文本與短文本回空；不排除合理角色名重複。
5. **既有回歸套件**：`tests/unit/test_fusion_*.py`、`tests/unit/test_branching_*.py`、`tests/unit/test_speech_diversity_and_prose_i45.py`、`tests/unit/prompt_golden/`、`atlas_check.py`、`fork_delta_check.py`。

---

## 9. 實作檢核清單（Ordered Checklist）

- [x] 與 owner 討論並拍板 §10 `Q1`–`Q5`（`Q1=Phase 1–4 全做`、`Q2=web_novel 預設＋自訂文風／樣本`、`Q3=story/ 併入 Phase 1`、`Q4=管理端獨立 site.studio_sampling`、`Q5=先做成品抽樣診斷`）
- [x] 唯讀抽樣正式庫全部 4 篇 `fusion_stories` 與最新 20 筆 `story_events` 完成 AI 腔與結構實證診斷（見 §1.1）
- [x] Owner 確認 §1.1 診斷結果與 Phase 4 零 migration 設計並將 `Status` 改為 `Approved`
- [x] Phase 1：拆分 `prose_naturalness.py`，接入 `fusion`、`branching`、`story` 模板與服務
- [x] Phase 2：`CharacterBrief` 新增 `speaking_style`／`personality_summary`／`voice_summary()`，注入 Critic／Polisher
- [x] Phase 3：新增 `fiction_evidence.py` 確定性節奏觀測器並接入 Critic；修正 `fusion_story_service.py` 過時 docstring
- [x] Phase 4：`studio_writing_style.py` + `app_runtime_settings`（`studio_style:` 前綴）持久化 + `GET/PUT /api/v1/studio/writing-style` + `StudioWritingStylePicker.vue` + 獨立保守 `site.studio_sampling` 後端／管理端 UI 滑桿＋三語系 i18n
- [x] 補齊單元測試、執行目標回歸套件、前端 `vue-tsc` + `vite build`、`atlas_check.py`、`fork_delta_check.py`
- [x] 同步更新 `docs/atlas/change-map.md` §13、`FORK_DELTA.md`、`FEATURE_MANUAL.md`、`IDEAS_BACKLOG.md`
- [ ] Commit、push `local/customizations`、確認 GHCR digest、部署 Coolify 四應用角色並驗證 6/6 healthy

---

## 10. 最終開工確認

`Q1`–`Q5` 已全數拍板並完成成品抽樣診斷（見 §1.1）。開工前僅請確認兩項細節（確認無誤即可直接執行 Phase 1–4 實作、測試、push 與部署）：

1. 接受 **Phase 4 全案零 migration**（以既有 `app_preferences` JSON KV 儲存「玩家預設文風」與「個別作品文風快照」，並以 `site.studio_sampling` 儲存獨立保守採樣參數）？
2. 接受 §5 Phase 4.2 `site.studio_sampling` 的保守預設（`temperature=0.85`、`presence_penalty=0.15`、`frequency_penalty=0.05`）與作用點隔離（絕不觸及 JSON 結構化階段）？
