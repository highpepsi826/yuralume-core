# 撒嬌爭執的辨識：關係模式（relationship_mode）

**Status:** §10 第 1–6 步已實作（by Claude，2026-11-29），未 commit／未部署；
待主 session 審查 diff 後決定是否發布。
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

- PF-11 的 `leave_signal` → 降為本模式的輔助欄位。
- PF-12 的 `conflict_escalation` → 由 `relationship_mode` 取代；
  PF-12 只保留「狀態段要接本輪剖面」那一項。
- 三者共用同一個 `RegisterProfile` 擴充，建議一次實作。
