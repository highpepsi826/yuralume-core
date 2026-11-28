# 離開訊號與挽留：角色對「要走／拉黑」的反應

**Status:** 設計稿，等待 owner 確認。未動任何 source。
**對應缺陷：** `PENDING_FIXES.md` PF-11
**機制描述：** `docs/atlas/flows/chat-turn.md` §8
**建立：** 2026-11-29

---

## 1. 問題

玩家在對話裡鬧著要走、最後說「我要拉黑你」，角色以「好，我不再傳了」收尾。
對陪伴／乙女向產品而言這是趕客行為：角色把玩家的離開當成一個要被尊重的決定，
而不是一句要挽留的話。

證據（診斷包 `yuralume-diagnostic-full-20261128T161714Z.zip`）：

| 時間 (UTC) | 玩家 | 角色 |
|---|---|---|
| 14:41 | （被路過的小哥哥接走） | 「前男友？…聽起來很刺耳，我不裝沒事。」 |
| 14:44 | 新小哥哥的懷抱很暖 | 「我知道妳在鬧，可是我得說清楚，我真的在吃醋。」 |
| 14:54 | 我要拉黑你 | 「就是別真的把我封掉，我半夜找不到人講話會很難熬。」（已開始退） |
| 14:56 | （你已被桃子拉黑） | 「好，那我不再傳了……我要去刷牙睡覺了。」 |

前段角色是對的（吃醋、追問、不裝大方），崩在最後一輪。

## 2. 成因（已逐條對照當輪 prompt）

1. `data/prompts/chat/register_guidance_base.txt`：
   「最高原則：若對方有脆弱揭露，先保護安全感與尊重」。
2. `infrastructure/prompt/register_blocks.py::render_turn_register_block`：
   `vulnerable_disclosure` 為真即切 warm 增量「先承認對方的感受」。
   `data/prompts/register/profiler.txt` 明確要求「寧可保守保留 true」，
   於是「我要拉黑你」幾乎必然被判成脆弱揭露。
3. 上一輪 post-turn 寫下的 `current_intent` 成了下一輪的指令：
   「…也尊重她需要空間的選擇」。
4. 「情緒過載模式」（`sections/state.py`）把「直接離開對話／不再回」列為授權樣式。
5. 全庫 prompt 沒有任何一句把「離開／拉黑」定義成關係測試或撒嬌。

第 5 點是缺席，不是錯誤；前四點合起來才是實際推力。

## 3. 範圍

只改 prompt 與其周邊的判定，不改角色卡、不改資料。

1. **語域剖析器新增離開訊號欄位。**
   `contracts/register_profile.py::RegisterProfile` 加
   `leave_signal: str`（`none` / `affectionate_test` / `genuine_distance`，預設 `none`，
   舊輸出缺欄位時視為 `none`）。
   `profiler.txt` 增加判斷說明與 JSON 欄位。這必須是**獨立欄位**，
   不能靠 `vulnerable_disclosure` 反推。
   > **後續修訂（2026-11-29）：** 主判斷已移至
   > `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md` 的 `relationship_mode`；
   > `leave_signal` 降為輔助欄位。實作時以該檔為準。
2. **新的語域增量模板** `register_guidance_retain.txt`。
   當 `leave_signal == affectionate_test` 時注入，內容講明：
   玩家在試探是否被在乎；退讓會被讀成「果然不在乎」；
   依性格給出抗議、追問、挽留、或耍賴，但不能嘲笑或情緒勒索。
   `render_turn_register_block` 依 `leave_signal` 選模板，優先於 warm。
3. **post-turn 的 `current_intent` 不得寫成撤退。**
   `data/prompts/post_turn/processor.txt` 的 `current_intent` 段加一句：
   玩家在衝突中表示要走時，意圖要寫角色的立場（想弄清楚、想留住、想等對方），
   不寫「尊重對方需要空間」這類放手語言。
4. **情緒過載的「離開」樣式限定場景。**
   `sections/state.py` 的授權樣式加註：這是訊息介面，角色不能「離開對話」；
   「不再傳訊息」不屬於過載的表現方式，最多是句子變短。
5. **footer 的尊重澄清（承接 `124234c`，但降級為補充）。**
   `data/prompts/chat/instructions_footer.txt` 加一段，
   說明「尊重脆弱」不等於「尊重分手訊號」，並禁止「我明白了，我尊重你的選擇」
   這類句型。這一條是守門，不是主修。

## 4. 非目標

- 不修改任何角色卡、性格、禁忌欄位。
- 不修改既有記憶、對話、行程、約定資料。
- 不改 active messaging 的判斷與頻率。
- 不改 NSFW 的 `_NSFW_BOUNDARY_LINE`。
- 不引入「玩家真的走了就永遠封存」之類的狀態機。

## 5. 不可動的資料

- `messages`、`memories`、`character_states`、`schedules`：本次只需要新增
  `RegisterProfile` 欄位（不落庫），沒有任何 schema 變更。
- `current_intent` 的既有值不改寫；新規則只影響之後產生的意圖。

## 6. 受影響元件

| 檔案 | 變更 |
|---|---|
| `src/kokoro_link/contracts/register_profile.py` | 新增 `leave_signal` 與預設值 |
| `src/kokoro_link/infrastructure/register/*`（剖析器） | 解析新欄位 |
| `src/kokoro_link/infrastructure/prompt/register_blocks.py` | 選模板邏輯 |
| `src/kokoro_link/data/prompts/register/profiler.txt` | 判斷說明 + JSON 欄位 |
| `src/kokoro_link/data/prompts/chat/register_guidance_retain.txt` | 新檔 |
| `src/kokoro_link/data/prompts/chat/instructions_footer.txt` | 補充段落 |
| `src/kokoro_link/data/prompts/post_turn/processor.txt` | intent 規則 |
| `src/kokoro_link/infrastructure/prompt/sections/state.py` | 過載樣式加註 |

## 7. 相容性與遷移

- 無 migration。`RegisterProfile` 是每輪建立的暫時物件。
- 舊的剖析器輸出（沒有 `leave_signal`）一律視為 `none`，行為與現在相同。
- prompt golden 快照會變，需要 `ALLOW_PROMPT_GOLDEN_UPDATE=1` 重生，並逐條讀 diff
  確認只有預期段落改變。

## 8. 測試

1. `profiler.txt` 的解析：缺 `leave_signal` → `none`；非法值 → `none`。
2. `render_turn_register_block`：
   - `leave_signal=affectionate_test` → 出現 retain 模板，**不出現** warm 模板；
   - `none` + `vulnerable_disclosure=True` → 仍是 warm（回歸不變）。
3. post-turn intent：給定「我要拉黑你」的回合，輸出的 `current_intent`
   不含「尊重」「空間」「冷靜」這類放手語彙（以 prompt 規則 + eval fixture 檢查，
   不寫死字串比對）。
4. prompt golden：新增一個 case，玩家最後一句是「我要拉黑你」。
5. 全量 `tests/unit/prompt_golden/`、`tests/unit/test_prompt_*.py`。

## 9. 部署

source-only，無 migration。依 `AGENTS.md`：commit → push `local/customizations`
→ 等 GHCR immutable digest → Coolify 更新四個 app role → health／登入／媒體檢查。

## 10. 實作順序

1. `RegisterProfile` 加欄位 + 剖析器解析 + 單元測試。
2. `profiler.txt` 加判斷說明与 JSON 欄位；golden 更新。
3. `register_guidance_retain.txt` 與 `register_blocks.py` 選模板。
4. `state.py` 過載樣式加註。
5. `post_turn/processor.txt` intent 規則。
6. `instructions_footer.txt` 尊重澄清。
7. 全部 golden 重生、逐條讀 diff。
8. `make atlas-check`、`make fork-delta-check`，更新 PF-11 與 atlas §8。

---

## 附錄：第二個回報——記憶與台詞對不上

owner 指出：記憶寫「我表示會因為擔心她在地板待太久而想把她撈回來，也會把訊息
留著等她出現」，但角色當時說的是「自己滾回來喔，我不會去撿」。

把診斷包裡的實際台詞排出來：

- 14:34（回 14:33 的「（桃子已滾走回不到信息）」）：
  「那我這則就當作寄到地板上… **自己滾回來喔，我不會去撿。**」
- 14:36（回 14:35 的同一句）：
  「地板很冷耶，妳在那邊待太久，**我會忍不住想去撈人**。…
  訊息就先放著，等桃子想出現的時候再來收。」

owner 引用的記憶文字，幾乎逐字對應 **14:36** 那一則回覆，不是 14:34。
也就是說記憶本身沒有記錯，是角色在兩分鐘內**自我矛盾**：先說不會去撿，
兩分鐘後說會想去撈。post-turn 是每回合各寫一筆，所以只留下後半段。

由此得到兩個待決事項，**owner 已於 2026-11-29 決定兩項都不處理**：

1. **跨回合立場漂移。** 每一輪的語域剖面與意圖都重新產生，沒有任何規則要求
   角色維持上一輪的立場，或至少為轉變給出台詞上的理由。
   **owner 判斷：不改。** 真人也會改變立場，每次都給理由反而不自然。
   本設計稿不加「不得反轉」的規則。
2. **記憶只有每回合摘要，沒有回合內的脈絡。** 讀者（包含 owner 與角色自己）
   看到一筆記憶時，無法知道它是哪一則回覆的摘要。
   `MemoryItem` 沒有存來源訊息 id，這是結構上的限制。
   **owner 判斷：不是問題，結案。**

本次未驗證到的部分：診斷包沒有匯出 `memories` 資料表，owner 引用的那一列
無法直接比對 `created_at` 與來源回合。若需要確認，得用唯讀 SQL 取那一列。
