# 角色狀態數值沒有跟上對話張力

> **已被取代（2026-11-29）：** 本檔的設計已併入
> `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md` §12「合併進來的 PF-12」。
> 實作以該檔為準；本檔保留作為問題描述與成因的歷史記錄，不再更新。

**Status:** superseded，保留備查。未動任何 source。
**相關缺陷：** `PENDING_FIXES.md` PF-12（本檔）、PF-11（離開訊號）
**機制描述：** `docs/atlas/flows/chat-turn.md` §8
**建立：** 2026-11-29

---

## 1. 問題

角色在衝突已經升溫時，仍然拿到「可以主動撒嬌、分享、開玩笑」的語氣授權，
於是說出「自己滾回來喔，我不會去撿」這種在當下顯得輕佻的句子。

證據（診斷包 `yuralume-diagnostic-full-20261128T161714Z.zip`，14:34 UTC）：

| 訊號 | 當時的值 | 問題 |
|---|---|---|
| 語域剖面 | 情緒強度 0.20、嚴肅度 0.10、幽默容許 0.80、脆弱揭露 否 | 玩家已從 14:29 開始鬧 |
| 狀態 | 情緒「開心」、好感度 **100/100**、精力 93/100 | 整場衝突期間幾乎沒動 |
| 狀態對照 | 「好感度 100/100：非常親近，可以主動撒嬌、分享、**開玩笑**」 | 直接授權玩笑 |
| 到 14:56 | 情緒「不安」、好感 95、信任 71 | 五輪後才跟上 |

## 2. 成因

兩個訊號的時鐘不同，而且從未互相校正：

- **狀態數值**（affection / trust / fatigue / energy / emotion）
  只在回合結束後的 post-turn 更新，delta 小、且有上限（好感 100 已是頂）。
  它是**慢變的關係底色**。
- **語域剖面**（`RegisterProfile`）是每輪重算的**快變訊號**，
  但 `register/profiler.txt` 的輸入以「最新使用者訊息」為主；
  14:34 的最新訊息是「（桃子已滾走回不到信息）」這種敘事旁白，
  剖面因此讀成輕鬆俏皮。
- **狀態對照段**（`infrastructure/prompt/sections/state.py::_render_state_behavior_block`）
  只用絕對門檻（`infrastructure/prompt/state_tone.py`），
  **完全看不到本輪的語域剖面**，所以它永遠會把「好感 100」翻譯成「可以開玩笑」。

結果：快訊號讀錯了，慢訊號又沒動，而唯一會影響語氣的那段只認慢訊號。

## 3. 範圍

四項改動，全部是 prompt 與其資料流，不動任何持久化資料。

### 3.1 把本輪語域剖面接進狀態段

`PromptSectionContext` 目前沒有語域剖面欄位（`sections/context.py::PromptSectionContext`）。
在 `RailsContext` 或新增的 `TurnContext` 上帶入 `turn_register_profile`，
讓 `_state_behavior` 拿得到。

### 3.2 狀態對照改為「慢變底色 + 本輪語域」

`_render_state_behavior_block` 新增 `turn_profile` 參數。行為：

- `turn_profile is None`：**完全維持現狀**（回歸不變）。
- 本輪語域偏衝突（見 3.3）：好感度那行不再輸出「可以主動撒嬌、分享、開玩笑」，
  改成中性描述，並加一段：
  「這是情緒升高的回合：好感度高是長期底色，不代表此刻可以開玩笑。
  本輪語氣以上方語域為準。」
- 其餘情況：現狀。

這不是「低好感就冷淡」的硬分支，而是把一個語意訊號（LLM 產出的剖面）
接到語氣描述上，與 `register_blocks.py` 既有的 `warmth_earned` 同一層次。

### 3.3 語域剖析器新增衝突升溫訊號

`contracts/register_profile.py::RegisterProfile` 新增
`conflict_escalation: float`（0.0–1.0，預設 0.0）——與 PF-11 的 `leave_signal`
一起加，一次改動兩個欄位。

`data/prompts/register/profiler.txt` 的規則補兩點：

- 不只看最新一則，要看**近期對話的走向**：玩家連續幾輪表達不滿、要走、
  說討厭你，即使最新一則看起來像打鬧，也屬於升溫。
- `conflict_escalation >= 0.5` 時，`humor_latitude` 不應高於 0.3。

界定「偏衝突」的門檻（沿用既有風格，寫成一個常數）：
`conflict_escalation >= 0.5 or (seriousness >= 0.7 and humor_latitude <= 0.3)`。

> **後續修訂（2026-11-29）：** 本節的 `conflict_escalation` 已由
> `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md` 的 `relationship_mode` 取代。
> 實作時以該檔為準；本檔只保留 3.1／3.2「狀態段要接本輪剖面」與 3.4
> 「post-turn 的衝突 delta 指引」。

### 3.4 post-turn 的 delta 指引補上「衝突」這一類

`data/prompts/post_turn/processor.txt` 的 state 段，現有的負向指引只列
「粗魯、冒犯、敵意、羞辱、操縱、越過禁忌」。補一類：

> 玩家反覆表達要離開、說討厭你、威脅拉黑，或整段對話在升溫，
> 屬於關係衝突而不是閒聊：`affection_delta` 與 `trust_delta` 應為負值，
> `emotion` 應反映受傷、不安或緊繃，不應維持「開心」。

這只改指引，不改任何數值語意，也不引入關鍵字比對。

## 4. 非目標

- 不改好感／信任的數值範圍或儲存方式。
- 不自動把好感調低；delta 仍由 post-turn 的 LLM 判斷。
- 不做「同一段互動內不得反轉立場」的規則（owner 已否決）。
- 不改 NSFW 分支。
- 不新增記憶或對話欄位。

## 5. 不可動的資料

- 所有既有角色狀態值保持不變；本次不改寫資料庫。
- `RegisterProfile` 是每輪建立的暫時物件，不落庫。
- 舊的剖析器輸出缺少新欄位時，一律視為預設值。

## 6. 受影響元件

| 檔案 | 變更 |
|---|---|
| `src/kokoro_link/contracts/register_profile.py` | `conflict_escalation` 欄位 |
| `src/kokoro_link/infrastructure/register/*`（剖析器） | 解析新欄位 |
| `src/kokoro_link/infrastructure/prompt/sections/context.py` | 帶入 `turn_profile` |
| `src/kokoro_link/infrastructure/prompt/sections/state.py` | `_state_behavior` / `_render_state_behavior_block` |
| `src/kokoro_link/infrastructure/prompt/default.py` | 傳遞剖面 |
| `src/kokoro_link/data/prompts/register/profiler.txt` | 走向判斷 + 上限規則 |
| `src/kokoro_link/data/prompts/post_turn/processor.txt` | 衝突 delta 指引 |

## 7. 相容性

- 無 migration；`RegisterProfile` 不持久化。
- `turn_profile is None`（剖析失敗、fall-forward）時輸出不變。
- prompt golden 快照會變：只有含語域剖面的 case 受影響，需逐條讀 diff。

## 8. 測試

1. `_render_state_behavior_block`：
   - `turn_profile=None` → 與現狀 byte-identical；
   - `conflict_escalation=0.8`、好感 100 → 不出現「可以主動撒嬌、分享、開玩笑」，
     且出現「本輪語氣以上方語域為準」；
   - `conflict_escalation=0.0`、好感 100 → 維持現狀。
2. 剖析器解析：缺欄位 → 0.0；越界值 → clamp。
3. prompt golden：新增「衝突升溫中、好感 100」案例。
4. 既有 `tests/unit/prompt_sections/test_section_registry.py` 與
   `tests/unit/prompt_golden/` 全綠。

## 9. 部署

source-only、無 migration；commit → push → GHCR digest → Coolify 四角色 → 健康檢查。

## 10. 實作順序

1. `RegisterProfile` 加 `conflict_escalation`＋剖析器解析＋單元測試。
2. `PromptSectionContext` 帶入 `turn_profile`，`default.py` 傳遞。
3. `_render_state_behavior_block` 的條件與新段落。
4. `profiler.txt` 的走向判斷與 `humor_latitude` 上限。
5. `post_turn/processor.txt` 的衝突 delta 指引。
6. golden 重生並逐條讀 diff。
7. 更新 PF-12 與 atlas §8。

## 11. 與 PF-11 的關係

兩者共用 `RegisterProfile` 的新欄位，建議**同一個 commit 系列**實作，
但可以分開部署（PF-11 管「離開訊號」，本檔管「狀態與語域的時鐘差」）。

---

## 附：為什麼不直接把好感度調低

好感度是慢變的關係底色，在正常遊戲裡不應該因為一次撒嬌爭執就從 100 掉到 60。
問題不是數字錯，是**同一輪的語氣描述只讀數字、不讀當下的張力**。
把張力接進語氣層，比讓數字反應更快更符合產品語意。
