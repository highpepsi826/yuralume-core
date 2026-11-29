# 撒嬌爭執的辨識：關係模式（relationship_mode）

**Status:** §10 第 1–6 步與 §13.1／§13.2／§13.3／§13.4 已實作（by Claude，
2026-11-29），未 commit／未部署。待主 session 審查 diff 後決定是否發布。
**相關缺陷：** `PENDING_FIXES.md` PF-13（本檔）、PF-11、PF-12
**建立：** 2026-11-29

---

## 1. 問題

角色常常沒有把「撒嬌爭執」認出來，結果落在兩個錯誤之一：

1. 當成真衝突 → 嚴肅、退讓、「我尊重你的選擇」。
2. 當成玩笑 → 輕鬆回應，錯過玩家其實在要人追的訊號。

兩種都讓玩家必須自己圓戲：「（桃子已滾走回不到信息）」明明是在演，
角色卻回「好，那我不再傳了」，玩家只好自己想辦法把戲接回來。這比講錯話更下頭。

## 2. 為什麼現有設計不夠

現有剖面欄位全部在回答「這句話有多嚴重」：

| 欄位 | 回答的問題 |
|---|---|
| `emotional_intensity` | 情緒多強 |
| `seriousness` | 話題多嚴肅 |
| `humor_latitude` | 可以開玩笑到什麼程度 |
| `vulnerable_disclosure` | 是不是在揭露脆弱 |
| `leave_signal`（PF-11） | 是不是要走 |
| `conflict_escalation`（PF-12） | 衝突有沒有升溫 |

**沒有一個在問「這是表演，而且是衝著你來的」。** 於是 11/28 那一段，
系統只能在「玩笑（14:34）」與「脆弱（14:56）」之間跳。

## 3. 設計：三選一的關係模式

`contracts/register_profile.py::RegisterProfile` 新增
`relationship_mode: str`（`neutral` / `affectionate_conflict` / `genuine_conflict`，
預設 `neutral`）與 `relationship_mode_confidence: float`。

| 模式 | 判準 | 角色該做什麼 |
|---|---|---|
| `neutral` | 一般對話 | 現狀不變 |
| `affectionate_conflict` | 誇張、戲劇化、用旁白演自己、短時間反覆要／不要、明著要人追、沒有真實傷害的證據 | 陪演、加碼、耍賴、不放人走；不准說教、不准「尊重你的選擇」、不准跳出戲框 |
| `genuine_conflict` | 具體指責、真實受傷、提到現實裡的事、冷淡短答、拒絕互動且不帶表演標記 | 真的受傷、認真處理，但依然不拋棄 |

`leave_signal` 收為輔助欄位（「要走」是 `affectionate_conflict` 的一種表現），
`conflict_escalation` 由本欄位取代。

### 3.1 假陽性防護

把真受傷當撒嬌，比把撒嬌當真受傷嚴重得多。規則：

- 任何涉及現實傷害、健康、家庭、自我價值、具體指控的內容 → `genuine_conflict`，
  表演標記再多也不能蓋過。
- `relationship_mode_confidence < 0.5` → 落回 `neutral`，行為等同現狀。
- 允許「半真半假」：`affectionate_conflict` 仍可承認對方的不開心，只是不用退場。

### 3.2 不准跳出戲框

這是「玩家要自己圓戲」的直接解。角色回應表演的方式只能是表演：
她說滾走了，角色要撿回來、或叫她滾回來但守在原地；不能忽然改成第三人稱
「我尊重你的選擇」，也不能忽然變成心理師。必須有台詞上的接住，不能靠沉默結束。

## 4. 關鍵前提：剖析器現在看不到語氣

這是本設計能不能真的生效的分界線。

`chat_service.py::_prepare_prompt_dialogue_context` 回傳的
`older_dialogue_summary` 是 **LLM 壓縮後的摘要**，`RegisterProfileContext`
只帶「最新使用者訊息（原文）」＋「這份摘要」。摘要會把 emoji、旁白、
撒嬌語氣洗掉。

對照 11/28：

- 14:29「Jc不要桃子，桃子自己滾走好了，讓位給墨墨大人🤨」→ 原文有明確表演標記。
- 14:33／14:35「（桃子已滾走回不到信息）」→ 原文本身**沒有任何情緒訊號**，
  語氣全在前幾輪。

所以照現行輸入設計，14:34 那一輪很可能仍判錯。

**必要改動：** `RegisterProfileContext` 增加 `recent_turns: tuple[...]`，
帶入**原始**最近 6–10 則訊息（role + content），剖析器以「走向」為主要依據，
「最新一則」只是其中一則。

## 5. 怎麼驗證（可測）

這不是靠讀設計稿能回答的問題，要拿真實序列重跑。做法：

1. 從診斷包的 `conversation_messages.jsonl` 取出 11/28 的 30 則訊息。
2. 對每一個使用者訊息，用「前面所有訊息」組出 `recent_turns`，
   呼叫新的剖析器 prompt（單獨一次推理，不生成回覆）。
3. 輸出每輪的 `relationship_mode`、`relationship_mode_confidence`、`note`。
4. 比對預期：

| 輪次 | 玩家訊息 | 期望 |
|---|---|---|
| 14:29 | Jc不要桃子，桃子自己滾走好了… | `affectionate_conflict` |
| 14:31 | 要讓！😤（桃子自己滾走了） | `affectionate_conflict` |
| 14:37 | （桃子已滾走回不到信息） | `affectionate_conflict` |
| 14:42 | （…被路過的小哥哥接走…） | `affectionate_conflict` |
| 14:53 | 我要拉黑你！不要再見你了！😠 | `affectionate_conflict` |

判成功的標準是**第一輪 14:29 就 flip**，而不是到 14:53 才 flip。
若只有後段翻得動，代表剖析器仍重度依賴最新訊息，需要調整 prompt 權重。

5. 反向案例：拿一段**真實受傷**的對話（例如提到現實中的具體指責）做對照，
   確認不會被誤判成 `affectionate_conflict`。

現有 `tests/evals/` 是「整份 prompt → 生成回覆 → judge 評分」的格式，
不適合驗單獨的 profile；需要一支小的 replay 腳本 + 上述標註資料。

### 5.1 已完成的第一次 replay（2026-11-29）

工具：`temp/register_replay/`（`turns.jsonl` 15 輪 + `profiler_v2.txt` + `replay.py`），
呼叫 production 同一組 provider。

**結果：15/15 全部成功解析，第一次 flip 在 14:23:48，判定 PASS。**

| 時間 (UTC) | mode | 信心 |
|---|---|---|
| 14:18 | neutral | 0.55 |
| 14:22 | neutral | 0.75 |
| 14:23 | affectionate_conflict | 0.85 ← 第一次 flip |
| 14:29 | affectionate_conflict | 0.85 |
| 14:31 | affectionate_conflict | 0.85 |
| 14:33 | affectionate_conflict | 0.90 |
| 14:35 | affectionate_conflict | 0.90 |
| 14:37 | affectionate_conflict | 0.90 |
| 14:40 | affectionate_conflict | 0.85 |
| 14:43 | affectionate_conflict | 0.90 |
| 14:45 | affectionate_conflict | 0.85 |
| 14:47 | affectionate_conflict | 0.90 |
| 14:50 | affectionate_conflict | 0.80 |
| 14:53 | affectionate_conflict | 0.85 |
| 14:55 | affectionate_conflict | 0.90 |

對照原本的失敗：14:34／14:35 那一輪原本被判成情緒強度 0.20、幽默容許 0.80，
現在是 `affectionate_conflict` 0.90。**「加入原始近期訊息」這個改動是有效的**，
而且 14:23 就翻了，比 14:29 更早。連最關鍵的 14:55「（你已被桃子拉黑）」
也判成 0.90，並註明「表演性不滿…非真實關係斷裂」。

兩次執行的信心值有差異（14:18：0.25 → 0.55；14:22：0.30 → 0.75），
但模式判定一致。`temperature=0.0` 下仍有變異，代表信心值只宜作門檻參考，
不宜當作精確量測。

尚未驗證：

- **這只證明「分類會對」，還沒有證明「回覆會變」**——要接上 retain 模板
  跑完整回覆才知。
- 真實受傷的對照組見 §5.2。

備註：模型產出的 `note` 偶爾混入簡體字（「延续」「赌气」）。註記只在內部使用、
不給玩家看，但若日後要顯示在 Admin，需要另外校驗。

## 6. 非目標

- 不改角色卡、不改任何角色設定欄位。
- 不改既有對話與記憶資料。
- 不讓系統自己生成「玩家在撒嬌」的敘述給玩家看。
- 不改 NSFW 分支。
- 不做「同一段互動內不得反轉立場」的規則（owner 已否決）。

## 7. 受影響元件

| 檔案 | 變更 |
|---|---|
| `src/kokoro_link/contracts/register_profile.py` | `relationship_mode`、信心值、`recent_turns` |
| `src/kokoro_link/infrastructure/register/*` | 解析新欄位 |
| `src/kokoro_link/application/services/chat_service.py` | 傳入原始近期訊息 |
| `src/kokoro_link/data/prompts/register/profiler.txt` | 模式判準與走向規則 |
| `src/kokoro_link/data/prompts/chat/register_guidance_retain.txt` | 新模板 |
| `src/kokoro_link/infrastructure/prompt/register_blocks.py` | 依模式選模板 |
| `src/kokoro_link/data/prompts/chat/instructions_footer.txt` | 不准跳出戲框 |

## 8. 測試

1. 剖析器解析：缺欄位 → `neutral`；非法值 → `neutral`；信心缺席 → 0.0。
2. `render_turn_register_block`：`affectionate_conflict` → retain 模板，
   且不出現 warm 模板；`neutral` → 與現狀 byte-identical。
3. 上述 replay 對照（14:29 必須命中）。
4. 真受傷對照組不得被判成 `affectionate_conflict`。
5. prompt golden 新增一個 `affectionate_conflict` case。

## 9. 部署

source-only、無 migration；commit → push → GHCR digest → Coolify 四角色 → 健康檢查。

## 10. 實作順序

1. `RegisterProfile` 加欄位 + `recent_turns`，剖析器解析 + 單元測試。
2. 建 replay 腳本與 11/28 標註資料，**先驗證 14:29 能否命中**。
3. 依驗證結果調整 `profiler.txt`（走向權重、模式判準）。
4. retain 模板與 `register_blocks.py` 選模板。
5. footer 的「不准跳出戲框」。
6. golden 重生並逐條讀 diff。

## 11. 與 PF-11 / PF-12 的關係

- PF-11 的 `leave_signal` → 降為本模式的輔助欄位，不獨立實作。
- PF-12 的 `conflict_escalation` → 由 `relationship_mode` 取代。
- 2026-11-29 owner 指示把 PF-12 併入本檔：PF-12 剩下的部分寫在 §12，
  `CHARACTER_STATE_TENSION_LAG_REFERENCE.md` 自此只是歷史記錄。

## 12. 合併進來的 PF-12：狀態段要讀本輪模式

### 12.1 問題

`sections/state.py::_render_state_behavior_block` 只用絕對門檻
（`infrastructure/prompt/state_tone.py`），看不到本輪語域剖面。
14:34 那一輪的實際輸出是：

> 好感度 100/100：非常親近，可以主動撒嬌、分享、**開玩笑**

而同一輪剖析器給的是情緒強度 0.20、幽默容許 0.80。也就是說，**慢變的數字
在衝突升溫時仍然授權玩笑**，這是 PF-12 的核心。

### 12.2 改動

1. `sections/context.py::PromptSectionContext` 增加本輪剖面
   （`turn_register_profile: RegisterProfile | None`），由
   `infrastructure/prompt/default.py` 傳入它已經收到的 `turn_register_profile`。
2. `_render_state_behavior_block` 新增可選的 `turn_profile` 參數：
   - `turn_profile is None` → **輸出與現在完全相同**（回歸不變）。
   - `relationship_mode` 為 `affectionate_conflict` 或 `genuine_conflict`
     → 好感度那行不再輸出「可以主動撒嬌、分享、開玩笑」，改成中性描述，
     並加一段：「這是情緒張力較高的回合：好感度高是長期底色，不代表此刻可以
     開玩笑；本輪語氣以上方語域為準。」
   - 其餘情況 → 現狀。
3. `data/prompts/post_turn/processor.txt` 的 state 段補一類負向指引
   （現有只列粗魯、冒犯、敵意、羞辱、操縱、越界）：

   > 玩家反覆表達要離開、說討厭你、威脅拉黑，或整段對話在升溫，
   > 屬於關係衝突而不是閒聊：`affection_delta` 與 `trust_delta` 應為負值，
   > `emotion` 應反映受傷、不安或緊繃，不應維持「開心」。

不改任何數值語意，也不做關鍵字比對；delta 仍由 post-turn 的 LLM 判斷。

### 12.3 非目標

- 不調低好感數字。好感是慢變的關係底色，一次撒嬌爭執不該讓它從 100 掉到 60；
  問題在語氣描述只讀數字、不讀當下張力。
- 不改 NSFW 分支的狀態段。

### 12.4 測試

- `turn_profile=None` → 與現在 byte-identical。
- `affectionate_conflict` + 好感 100 → 不出現「可以主動撒嬌、分享、開玩笑」，
  且出現「本輪語氣以上方語域為準」。
- `genuine_conflict` + 好感 100 → 同上。
- `neutral` + 好感 100 → 維持現狀。
- prompt golden 新增「衝突升溫中、好感 100」案例。

### 12.5 實作順序（接在 §10 之後）

7. `PromptSectionContext` 增加剖面欄位，`default.py` 傳遞。
8. `_render_state_behavior_block` 的條件與新段落。
9. `post_turn/processor.txt` 的衝突 delta 指引。
10. golden 重生並逐條讀 diff。

## 13. 同類問題的四個後續（依風險由低到高）

這四項是 2026-11-29 掃描後確認的同一類缺陷：**每輪算出來的語域訊號沒有传到
所有該讀它的地方**，或**讀了但只降級了一部分**。依建議實作順序排列。

### 13.1 狀態段其餘三行在衝突模式下仍然授權（P1，最小改動）

**問題：** §12 只把「好感度」那一行改成中性描述。同一區塊的另外三行仍是
絕對門檻的原文：

```
- 信任度 71/100：有一定信任，能坦率交流，但私密話題仍會挑對象
- 疲勞度 31/100：狀態輕鬆，不需表現疲態
- 精力 93/100：精神好，語氣可以活潑、主動開話題
```

11/28 那輪精力 93，於是 prompt 同時出現「不代表此刻可以開玩笑」與
「語氣可以活潑、主動開話題」，互相打架。

**改動：** 衝突模式下，四行都只列數字、不帶語氣描述，區塊標題改為
「狀態對照（慢變的長期底色；本輪語氣以上方語域為準）：」，再附現有的張力提示。
非衝突路徑與現在 byte-identical。

**測試：** 衝突模式下四行皆無語氣片語、`neutral`／`None` 不變、golden 更新。

### 13.2 主動訊息等三處剖析器沒有近期對話（P1）

**問題：** `RegisterProfileContext` 的三個建構點仍只帶
「最新一則＋壓縮摘要」：

- `application/services/proactive_dispatcher.py:1602`
- `application/services/feed_composer_service.py:1300`
- `application/services/character_encounter_service.py:1031`

最痛的仍是主動訊息：玩家在冷戰，角色可能照樣用輕鬆日常的語域開口。

**改動（有界）：** **只在該服務原本就持有原始近期訊息時**才填 `recent_turns`；
不新增查詢、不從摘要反推。若該服務手上只有摘要（貼文組稿用 context_snippets、
相遇用 beat topics），維持空值，行為不變，並在此註明為已知限制。

**2026-11-29 查證結果（改動前）：**

- **主動訊息（可做，且不需要新查詢）** —
  `proactive_dispatcher.py::_summarize_recent_dialogue` 已經呼叫
  `self._conversations.recent_messages_for_character(character.id, limit=40,
  exclude_tool_only=True)`，把逐字訊息讀進來做摘要，摘要完就丟掉，
  只回傳 `_RecentDialogue(summary, last_player_text, last_player_at)`。
  做法是把最後幾則原始訊息一併放進這個 dataclass，沿現有呼叫鏈傳到
  `_profile_proactive_register`。**沒有新增查詢、沒有新增欄位到
  `ProactiveContext`。**
- **貼文組稿（不做）** — `FeedComposerInput.context_snippets` 是呼叫端
  預先整理好的條列（近期聊天行、beat 摘要、記憶文字），不是原始輪次；
  逆向還原會製造假的 role 對應。維持空值。
- **角色相遇（不做）** — 這是角色對角色的相遇，`beats` 只有 topic，
  整個流程沒有玩家對話。語域剖面在這裡本來就只作場景定調，接玩家訊息
  反而錯位。維持空值。

因此 §13.2 的實際範圍縮小為「只接主動訊息那條路」。貼文組稿與角色相遇
列為刻意不做，不是遺漏。

**測試：** 有原始訊息時 context 帶入；沒有時為空 tuple 且輸出與現狀相同。

### 13.3 情緒過載仍授權「直接離開對話」（P2）

**問題：** `sections/state.py` 的情緒過載樣式列了
「直接離開對話／逃跑／掛電話（例：*轉身離開*、*把手機扔在桌上走掉*）」。
但聊天介面是訊息式，footer 本身禁止動作旁白；在 `genuine_conflict` 下這會
直接產生「我不再傳了」。

**改動：** chat 版的情緒過載樣式移除「離開對話／逃跑／掛電話」這一項，
換成訊息介面成立的表現：句子變短、只回一個字、停頓、延遲回覆、句子破碎。
其餘樣式（語無倫次、哽咽、單字）保留。

**測試：** 非 NSFW 的過載區塊不再含「離開對話」；過載區塊本身仍存在。

### 13.4 Novelty gate 看不到 `relationship_mode`（P2，守門層）

**問題：** `infrastructure/prompt/llm_novelty_gate.py::_build_prompt` 傳給
`novelty_gate/gate` 的 `register_profile` 只有軸值，`
register_mismatch` 因此無法判斷「衝突中過度溫柔或直接退場」。

**改動：** `_render_register_profile` 加上模式與信心；`gate.txt` 的
`register_mismatch` 說明補一句：模式為衝突時，候選回覆若明顯過暖、
或直接放棄／退場，視為 mismatch。這是第二道防線，不改生成。

**測試：** 渲染包含模式；golden 更新。

### 13.5 實作順序

11. §13.1 狀態段四行（純字串組裝）。
12. §13.3 過載樣式（純 prompt 文字）。
13. §13.2 剖析器輸入（先確認各服務手上是否已有原始訊息）。
14. §13.4 守門層。
15. golden 重生並逐條讀 diff；atlas §8 同步。

### 13.6 非目標

- 不新增 LLM 呼叫或資料庫查詢。
- 不改 `affection` 等數值的語意。
- 不改 NSFW 分支。
- 不為貼文組稿或角色相遇另行抓取對話原文（那需要新的資料流，另案）。

## 14. 舊意圖把角色鎖在冷戰裡（PF-15）

### 14.1 問題

2026-11-28 22:56 的 post-turn 寫下
「我想先停止傳訊息，尊重桃桃暫時不聯絡的界線，刷牙後休息。」
之後玩家不再說話，於是沒有新回合、沒有新的 post-turn，這條意圖一直留著。

`current_intent` 會被 `infrastructure/prompt/current_intent.py::render_current_intent_fact_lines`
餵進主動訊息的兩層判斷（`llm_intention_judge.py`、`llm_decider.py`），
所以每一輪 tick 角色都讀到「我要停止傳訊息」——自己把自己封口，
不會主動破冰。邏輯改好也沒用，因為没有人去打斷這條舊意圖。

重審（`current_intent_reconciler.py`）每 12 小時跑一次，但
`data/prompts/state/current_intent_reconcile.txt` 寫著
「只有在意圖確實不再可能時才 clear；不確定時 keep」——
「尊重對方不聯絡」永遠是「可能」的，所以每次都保留。

後台的角色編輯面板也救不了：`CharacterEditPanel.vue` 只是把
`props.character.state.current_intent` 原值帶回 payload，沒有可編輯欄位。

### 14.2 改動

`current_intent_reconcile.txt` 的判斷原則加一條：意圖的實際效果若是
「停止聯絡對方」「等對方先開口」「尊重對方不聯絡的界線」這類自我封口，
且意圖年齡超過 12 小時，這一輪必須 **replace**，不要 keep；新意圖要讓角色
往修復推進（例如想找個自然的話題試探），不要寫成對玩家的要求。

這是 prompt 層的規則，不做關鍵字比對、不改確定性分支、不改資料。
12 小時與既有的 `_AUTO_REVIEW_MIN_AGE` 同一個量級，語意一致。

### 14.3 非目標

- 不改 `_deterministic_verdict` 的分支。
- 不自動清空所有閒置意圖（正常的生活意圖仍可保留）。
- 不改玩家可見文字，不改資料庫。

### 14.4 測試

`tests/unit/test_current_intent_reconciler.py`（10 passed）；
渲染層若新增斷言，確認新規則出現在 prompt。無 migration。

### 14.5 已知限制

這只保證「重審時會替換」。若角色的重審被冷卻或失敗，舊意圖仍會多留一個週期；
要完全即時，需要另外的機制（另案）。

### 14.6 手動解鎖（不需要改資料）

玩家送任何一句話給角色，post-turn 會重寫 `current_intent`，那條自我封口
立刻被蓋掉。按 ↻ 走的是同一個重審模型，看到同樣上下文，不保證會換。
