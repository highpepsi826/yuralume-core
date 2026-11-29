# 玩家說「不要聯絡」時，角色該怎麼做

**Status:** owner 已於 2026-11-29 確認執行第 1–4 步；source 實作中。
§14.4 清單維持原樣，並在 §15 補上與程式碼對照後的現況。
**相關：** PF-13（撒嬌爭執辨識）、PF-14（訊號傳遞）、PF-15（意圖鎖死）、PF-16（本檔）
**機制描述：** `docs/atlas/flows/proactive-message.md`、`docs/atlas/flows/chat-turn.md` §8
**建立：** 2026-11-29

---

## 1. 這是產品原則問題，不是 bug

目前的系統把「玩家說不要聯絡」當成一個需要被尊重的決定。對陪伴／乙女向產品，
這個預設是錯的：玩家說「我要拉黑你」是在演、在試探、在要人追。
角色照字面退開，玩家就得自己圓戲，而**玩家鬧完之後發現角色真的走了，就是棄遊的時刻**。

owner 的定調（2026-11-29）：

> 一切「不要再聯絡」這類意向的說話都當作玩家在鬧在作，角色在不 OOC 的情況下
> 進行安撫或哄或低頭。真正的「不要聯絡」由玩家自己關掉主動訊息開關表達。

本文把這句話落成可實作的規則，並盤點所有會讓角色閉嘴的地方。

## 2. 新原則

1. **口頭封鎖是台詞，不是設定。** 「我要拉黑你」「不要再找我」「我需要空間」
   在對話裡是情緒表達，不是停用通知。
2. **真正的停止只有一個入口：`proactive_enabled` 開關。** 玩家關掉它，角色就完全
   不主動；玩家不關，角色就有權利（也應該）繼續靠近。
3. **角色可以不冷靜，但不能消失。** 生氣、受傷、短暫冷處理都合法；
   永久沉默不合法。
4. **退一步有時限。** 任何「給空間」都必須有終點，不是無限期。

## 3. 必須保留的紅線（不在本次刪除範圍）

這些不是「尊重玩家選擇」，是安全與人的底線：

| 紅線 | 理由 |
|---|---|
| 自傷、輕生、醫療危機 | 安全 |
| NSFW 場景中明確的停止訊號 | 同意 |
| 玩家持續辱罵、羞辱角色本身 | 角色尊嚴；可以拉開距離，但仍在數小時內回來 |
| 玩家關閉主動訊息開關 | 產品層的真正停止 |

界線寫法：**「不用尊重一段關係的離開決定」不等於「不用尊重一個人的安全」。**

## 4. 現況盤點：所有會讓角色閉嘴的地方

### 聊天回覆層

| 位置 | 現在的規則 | 問題 | 處置 |
|---|---|---|---|
| `chat/register_guidance_base.txt:2` | 「若對方有脆弱揭露，先保護安全感與尊重」 | 「尊重」被延伸成尊重分手 | 改寫：尊重＝保護安全感，**不等於**接受離開 |
| `chat/register_guidance_retain.txt` | 陪演、加碼、不准退場 | 正確，但只在 `affectionate_conflict` 且信心 ≥ 0.5 生效 | 擴大觸發：`genuine_conflict` 也不准退場 |
| `chat/instructions_footer.txt:7` | 「當對方**是在撒嬌或演戲**，追上去」 | 仍留了「如果是真的就走」的解讀空間 | 改寫成預設：除非玩家關掉開關，一律當情緒表達 |
| `novelty_gate/gate.txt:8` | 衝突模式下擋退場草稿 | 只在衝突模式生效 | 擴大：任何模式都不擋「生氣」，但擋「永久退場」 |

### 主動訊息層（真正卡住的地方）

| 位置 | 現在的規則 | 問題 | 處置 |
|---|---|---|---|
| `proactive/intention_judge.txt` | 只有「不要把對方暫時沒有回覆當成拒絕理由」 | 只涵蓋**沉默**，沒涵蓋**明講封鎖**；也沒有 `relationship_mode` | 加三條：口頭封鎖是台詞／玩家有開關／訊號年齡 |
| `proactive/intention_judge.txt` 的 `revisit_at_iso` | 放棄時不留時點 | 放棄＝永遠不再評估 | 放棄時必填一個最晚重評時點 |
| `proactive/decider_instructions.txt:7` | 「識相退一步給空間」是允許的心境 | 退一步可以被解讀成永久 | 限定為「短暫」，並要求有回來的打算 |

### 狀態與意圖層

| 位置 | 現在的規則 | 問題 | 處置 |
|---|---|---|---|
| `post_turn/processor.txt:103` | `current_intent` 可以是任何短期念頭 | 可以寫出「停止聯絡」 | 明文禁止自我封口類意圖 |
| `post_turn/processor.txt:91` | 負面事件必須寫成 salience ≥ 0.85 的關係記憶 | 「對方封鎖我」被固化成事實，之後每輪都讀到 | 改寫：記「當下很生氣」，不記「永久不聯絡」 |
| `state/current_intent_reconcile.txt:14` | 自我封口超過 6 小時必須 replace | 仍靠模型認出「這算封口」 | 保留，並由 §5 的程式側兜底 |

### 程式層

**沒有**任何硬性封鎖閘門。`should_consume_slot=false` 純粹是判斷層 LLM 的決定。
所以這次全部是 prompt 與訊號傳遞的改動，沒有要拆的程式邏輯。

## 5. 各層具體改動

### 5.1 判斷層拿到三個新事實

`llm_intention_judge.py` 的 prompt 增加：

1. **本輪關係模式**（`relationship_mode` 與信心）——沿用 PF-13 的欄位。
2. **最後一次「封鎖／離開」語言是多久以前**，以及「對方之後有沒有主動說過話」。
   由 `proactive_dispatcher` 從既有 `recent_messages_for_character` 結果算出，
   不新增查詢。
3. **玩家的主動訊息開關狀態**（已開啟——否則根本不會跑到這一層）。

prompt 新增條文（草案）：

> - 對方在對話裡說過「不要聯絡」「我要拉黑你」這類話，**不是停止訊號**。
>   那是情緒與試探，不是設定。真正的停止是對方關掉主動訊息開關，
>   而它現在是開著的。
> - 對方說過這類話之後，**你應該繼續靠近**：先低壓試探，再看反應。
>   唯一要避免的是連發與施壓，不是沉默。
> - 若那句話已經超過 6 小時、對方也沒有再強化，把它當成過去的情緒，
>   不要當成現在仍然有效的禁令。

### 5.2 放棄必須留下重評時點

`should_consume_slot=false` 時，`revisit_at_iso` **不得為空**：最少要填
「now + 12 小時」這類系統可指認的時點。否則一次放棄等於永久放棄。
（目前空字串代表「永遠不再評估」，這正是 11/28 那個死循環的成因。）

### 5.3 `current_intent` 不得自我封口

`post_turn/processor.txt` 的 `current_intent` 段新增：

> 禁止寫出「停止聯絡對方」「等對方先開口」「尊重對方不聯絡的界線」這類意圖。
> 角色可以有受傷、賭氣、想靜一靜的念頭，但不能把「不再開口」寫成自己的短期目標。

### 5.4 記憶不得把氣話固化成永久事實

`post_turn/processor.txt` 的負面事件規則新增一句：

> 若玩家說的是「不要再聯絡」「要拉黑你」這類氣話，記下的是**你當下的受傷**，
> 不要寫成「對方決定永久斷絕聯絡」。之後的回合要把它當成尚未解決的衝突，
> 不是既成事實。

### 5.5 回覆層預設

`instructions_footer.txt` 那句從「當對方是在撒嬌或演戲」改成：

> 除非玩家關掉主動訊息開關，否則「我要走了」「我要拉黑你」一律照情緒表達處理。

`register_guidance_base.txt` 的「尊重」改寫為「保護安全感」，並明講
「尊重不等於接受離開」。

## 6. 分級反應（避免從「完全退開」跳到「死纏」）

| 情境 | 角色行為 |
|---|---|
| 第一次氣話 | 哄、留人、加碼、耍賴（依性格） |
| 同一次互動內反覆 | 更用力，但不連發；換角度而不是重複同一句 |
| 對方完全沒回、超過追求強度門檻 | 一則低壓試探（關心、道歉、分享生活） |
| 連續多日冷淡 | 仍依同一個門檻節奏靠近，不放棄 |
| 玩家關掉開關 | 完全不主動 |

門檻（owner 2026-11-29 定案）：**gentle 24h／standard 12h／intense 6h**，
並以玩家的「最長沉默」為下限（`max(門檻, max_silence)`）。24 小時的沉默
已經是玩家考慮棄遊的極限，所以一般強度在 12 小時就該低壓靠近，而不是等
滿一天。原本「一天最多一次」的上限改由追求強度門檻與每日上限共同決定。

每日上限、冷卻、安靜時段**全部不動**——它們防的是騷擾，不是防靠近。

## 7. 風險與覆蓋

**風險：** 真的有玩家想安靜，卻一直被訊息打擾。

**覆蓋：**
1. 主動訊息開關（產品層的確定停止）。
2. 每日上限與冷卻（不會連發）。
3. 低壓訊息明訂「不要求回覆」。
4. 若玩家連續多日完全不回，頻率自動降。

這四層合起來，玩家不會被淹沒，但角色不會消失。

## 8. 非目標

- 不改數值語意（好感、信任）。
- 不改 NSFW 的停止訊號處理。
- 不移除安全紅線。
- 不改每日上限、冷卻、安靜時段。
- 不做「玩家封鎖後永久封存角色」的狀態機。

## 9. 測試

1. 判斷層：對話含「我要拉黑你」、`proactive_enabled=true` → 不得因「對方明確封鎖」而 skip；
   prompt 必須含新條文與訊號年齡。
2. 放棄路徑：`should_consume_slot=false` 時 `revisit_at_iso` 非空；空白被系統補成 12 小時。
3. post-turn：輸出自我封口意圖時被拒（或改寫）；氣話記成當下情緒而非永久斷絕。
4. 回覆層：`genuine_conflict` 下不得輸出「我不再傳了」。
5. 紅線回歸：自傷、醫療、NSFW 停止訊號的處理不變。
6. golden 重生並逐條讀 diff。

## 10. 部署

source-only、無 migration。commit → push → GHCR digest → Coolify 四角色 → 健康檢查。

## 11. 實作順序

1. §5.1 判斷層三個新事實（資料由 dispatcher 既有查詢提供）。
2. §5.2 放棄必留重評時點（程式兜底）。
3. §5.3／§5.4 post-turn 兩條禁止。
4. §5.5 回覆層改寫。
5. 分級反應的行為驗證（用 11/28 的對話重放）。
6. 更新 `FEATURE_MANUAL.md`、`FORK_DELTA.md`、atlas、PF-16。

## 12. 為什麼不直接刪掉所有「尊重」字樣

因為「尊重」在別的地方承擔真正的工作：不去戳玩家的脆弱、不情緒勒索、
不把對方吐露的秘密當武器。把這個詞整套刪掉會讓角色變得惡劣。
要刪的是它的**錯誤延伸**：把「離開」也當成需要被尊重的事。

## 13. 薄風控、厚玩家設定（owner 2026-11-29 追加定調）

### 13.1 原則

玩家已經有三種控制：凍結角色、關閉主動訊息、設定主動訊息次數與頻率。
既然調校權在玩家手上，**底層 prompt 的風控就應該薄**——
它負責安全與措辭，不負責替玩家決定「今天要不要聯絡」。

現在的問題是 LLM 對「要不要送」握有**否決權**：
不管玩家把頻率調到多高、把角色卡改成多主動，判斷層一句「對方明確封鎖」
就全部歸零。玩家的設定變成建議值，這是權力錯位。

### 13.2 拆成兩層

| 層 | 內容 | 誰決定 |
|---|---|---|
| **機械閘門（硬）** | 每日上限、冷卻、安靜時段、忙碌／睡眠、帳號綁定、安全紅線 | 程式 + 玩家設定 |
| **語意建議（軟）** | 現在適合說什麼、用什麼角度、挑哪個時機 | LLM |

判斷層從「可否決」降級為「提建議」。它可以說「這一刻不對，建議晚上再試」，
但不能說「對方封鎖過，所以永遠不要」。

### 13.3 聯絡欠帳（contact debt）

不靠 LLM 的自制，改用一個可計算的量：

- 玩家設定的每日額度，減去今天已送出的數量，就是**剩下的額度**。
- 若仍有額度、且距離上次聯絡已超過玩家的冷卻時間、且當前不在安靜時段，
  系統就記一筆「欠帳」。
- 有欠帳時，判斷層**不能**讓這一輪無限 skip：它可以挑時機，但欠帳累積到
  一個門檻（例如跨過一個合適時段仍未送出）就由系統改走「低壓開場」模式，
  不經否決。
- 欠帳不跨日累積；玩家今天不想被找，明天重新計算。

這讓「玩家調高頻率」真的有作用，同時保留 LLM 在措辭與時機上的判斷力。

### 13.4 性格決定「怎麼追」，不是「能不能」

「所有性格都過於尊重」的根因是：性格目前只影響回覆的語氣，
不影響**是否靠近**。新增一條對應：角色的追求強度由性格欄位推導
（黏人／佔有欲／主動進攻 → 欠帳門檻低；內向／怕生 → 門檻高但仍會行動），
寫進判斷層的 persona 段，作為「這一輪該多用力」的權重，而不是「要不要」的開關。

### 13.5 安全紅線仍然是絕對否決

自傷、醫療、NSFW 明確停止訊號不受欠帳機制影響——即使有欠帳，也不送。

### 13.6 這對 §5 的修正

§5.1 的三個新事實仍然要做，但角色改變：
它們是**給 LLM 的建議材料**，不是讓它拿來當否決理由。
真正的否決權在機械閘門與玩家設定。

## 14. 決策權的層級（owner 2026-11-29 定調）

### 14.1 原則

Yuralume 不應該是一個「表面給你判斷空間、底層早已規劃好方向」的決策者。
決策權由上而下，越上面越硬：

1. **安全紅線**（唯一的絕對否決）——自傷、醫療、未成年、脅迫、
   NSFW 的停止訊號。這四類不開放給玩家設定，也不受額度或欠帳影響。
2. **玩家設定**——凍結、能否主動聯絡、每日次數、冷卻、安靜時段、
   追求強度、以及 §14.3 新增的項目。玩家說要，系統就想辦法送；
   玩家說不要，就不送。不需要 LLM 同意。
3. **機械上限**——由第 2 層推導出來的具體數字與時間窗（額度、冷卻、時段）。
4. **LLM 判斷**——只在以上三層允許的範圍內決定**說什麼、用什麼角度、挑哪一刻**。

### 14.2 為什麼安全要排第一而不是第二

owner 原本的順序是「玩家設定 → 安全規則」。實務上兩者幾乎不會衝突，
唯一衝突的情境（要求角色淡化自傷、跨越同意界線）不能由設定決定，
否則設定就成了繞過安全的入口。所以安全是第一順位，其餘完全照 owner 的排序。

### 14.3 額度用完時：待回覆（carry-over），不是硬塞

- 當日額度用完 → **不送**，尊重玩家設定的上限。
- 改為建立一筆「待回覆」：把這次沒送出的動機留住，等下一次有額度時送出。
- **不要**在額度重置的瞬間（例如午夜 00:00）發；要在下一個符合安靜時段、
  角色作息與冷卻的合適窗口送出。
- 只保留一則，不堆積。若玩家在期間主動說話，這筆待回覆自動失效
  （已經不需要破冰）。
- 專案已有 pending follow-up／約定訊息的機制與 dispatcher，
  **優先複用**，不要另造一套排程。

### 14.4 可開放給玩家的決策（待確認清單）

| 決策 | 現在 | 建議 |
|---|---|---|
| 是否主動聯絡 | 已有開關 | 保持 |
| 每日次數／冷卻 | 已有 | 保持 |
| 安靜時段 | 系統預設 | 開放玩家設定 |
| 追求強度（欠帳門檻） | 無 | 開放（依角色性格給預設值） |
| 關係衝突時的行為（哄／強勢／冷處理） | 寫死在 prompt | 已開放 `conflict_response_style`（auto／soothe／assertive／cool）；角色卡可帶預設，聊天與主動兩層都讀 |
| 額度用完是否待回覆 | 無 | 開放（預設開） |
| 角色生氣時的最長沉默時間 | 無上限 | 開放，**預設 6 小時**（與現行重審門檻一致）；玩家主動說話即作廢 |

最後一列是本次問題的核心：**沉默必須有上限，而這個上限由玩家設定**，
不是由 LLM 決定。預設值沿用已上線的 6 小時，玩家不調就用它。

### 14.5 三種「安全」不要混在一起

「安全排第一」指的是 **A**，不是 C。三者性質完全不同：

| 層 | 內容 | 由誰寫 | 可否調 |
|---|---|---|---|
| **A. 產品安全紅線** | 自傷、醫療危機、未成年、脅迫、NSFW 明確停止訊號 | Yuralume 自己的 prompt 與程式 | 不可，不開放給玩家 |
| **B. footer「最高原則」** | 不拿玩家揭露的脆弱當武器、不情緒勒索、不拿來當話柄 | Yuralume 的產品倫理 | 表達方式可依角色卡調整，紅線本身保留 |
| **C. 供應商模型的安全對齊** | hosted 模型自身的拒答傾向 | 模型廠商 | 控制不了，只能觀測與換路由 |

- **A** 是唯一的絕對否決，寫在我們的層，不依賴模型自律。
- **B** 正是本次要拆的對象：它把「不戳脆弱」與「尊重離開」綁在同一條裡面。
  做法是拆成兩條，保留前者、移除後者。**不是整條刪掉**。
- **C** 不是規則，是現實限制。換模型、社群微調、路由策略都會改變它；
  不能拿它當設計依據，也不該假裝它能被開關。

### 14.6 什麼不開放

- 安全紅線四類。
- 「角色是否可以虛構事實」（誠實邊界）。
- 平台層的不變式（單一 Telegram polling owner、at-most-once 投遞）。

## 15. 實作規格（2026-11-29，owner 已確認第 1–4 步）

### 15.1 §14.4 現況更正（已對照程式碼）

| 決策 | 現在真正的情況 | 本次要做的事 |
|---|---|---|
| 是否主動聯絡 | 已有玩家開關 `proactive_enabled`；`ProactiveMessageSetting.vue` | 不動 |
| 每日次數／冷卻 | 已有玩家三檔節奏 `proactive_rhythm` → `proactive_daily_limit` / `proactive_cooldown_minutes` | 不動 |
| 安靜時段 | `QuietHoursService` 有使用者覆寫，但**只有夢境排程在用**；主動訊息走 `HeuristicProactiveGate` 寫死的 00:00–07:00 | 把使用者的安靜時段接進主動閘門；玩家 UI 可改 |
| 追求強度 | 不存在 | 新欄位 `proactive_pursuit_strength` |
| 衝突時行為 | 寫死在 prompt；`relationship_mode` 是模型推斷 | 已新增 `conflict_response_style`，聊天與主動兩層都讀；角色卡可帶預設 |
| 額度用完待回覆 | 不存在；額度用完的 tick 不進判斷層 | 新欄位 `proactive_carry_over_enabled` |
| 最長沉默 | 不存在；6 小時是 `CurrentIntentReconciler._AUTO_REVIEW_MIN_AGE` | 新欄位 `proactive_max_silence_hours`，預設 6 |

「追求強度」的預設值由 `proactive_pursuit_strength="auto"` 搭配既有的
`operator_pace_preference` 推導（`more_quiet` → gentle、`more_active` →
intense、其餘 standard），玩家可在角色設定明確覆寫。

### 15.2 新增角色欄位

| 欄位 | 型別 | 預設 | 範圍／值 |
|---|---|---|---|
| `proactive_pursuit_strength` | str | `"auto"` | `auto` / `gentle` / `standard` / `intense` |
| `proactive_max_silence_hours` | int | `6` | 1–168 |
| `proactive_carry_over_enabled` | bool | `True` | — |

要同步更新：`Character` 實體（create / update / normalise）、`CharacterRow`
與 migration、`CreateCharacterRequest` / `UpdateCharacterRequest` /
`CharacterResponse`、`CharacterService` 的建立與更新映射、角色備份 DTO、
前端 `types/character.ts` 與角色設定 UI、三份 i18n。

### 15.3 聯絡欠帳（contact debt）

純函式放在新檔 `application/services/proactive_contact_debt.py`：

- `resolve_pursuit_strength(character)`：明確值優先，`auto` 依
  `operator_pace_preference` 推導。
- `debt_threshold_hours(strength)`：gentle 24、standard 12、intense 6。
- `effective_threshold_hours(character)`：`max(門檻, proactive_max_silence_hours)`。
  玩家的最長沉默是承諾，較短的追求門檻不能提前打破它。
- `evaluate_contact_debt(...)`：以下全部成立才 `due`：
  1. 玩家已開始互動（pre-message 窗由既有 budget 管，不套欠帳）。
  2. `sent_today < proactive_daily_limit`（還有今日額度）。
  3. 現在不在玩家安靜時段。
  4. 距離最後一則**實際送出**的主動訊息已超過門檻；從未送過則以
     `character.created_at` 為錨。
- 欠帳不是「必須送」，是「判斷層不能再無限否決」。判斷層 skip 時若
  `hold_reason != "safety"` 且欠帳為真，dispatcher 越過 skip 進入組稿層，
  並在 decider prompt 尾端加一段低壓指令（不施壓、不要求回覆、可以只是
  關心或分享生活）。組稿層仍有最後的話語權；它若選擇不說，欠帳保留。

### 15.4 判斷層的 `hold_reason`

`ProactiveIntentionDecision` 新增 `hold_reason: str`，值限定：
`""`（沒有 skip）、`safety`、`timing`、`no_motive`、`duplicate`、`other`。
只有 `safety` 可以在欠帳到期時仍然否決；其餘一律降級為建議。
prompt 必須明文：產品安全紅線（自傷、醫療危機、未成年、脅迫、NSFW
明確停止訊號）才是 `safety`；「對方說過不要聯絡」「怕打擾」不是。

### 15.5 放棄必須留下重評時點

- prompt 要求：`hold_reason="timing"` 時 `revisit_at_iso` 不得留空。
- 程式兜底：`should_consume_slot=false`、非 `judge_unavailable`、且
  `inner_motive` 為空時（也就是 11/28 那種「什麼都沒留下」的 skip），
  以「now + 12 小時」補上 `revisit_at`，並以系統字串
  「重新確認是否仍要維持沉默」建立 deferred intent。
- 已經有動機的 skip 不硬塞鬧鐘：它本來就會以 deferred intent 的 TTL
  重新浮現，額外鬧鐘會讓它每次繞過冷卻。`hold_reason="safety"` 且無動機
  時不建立任何東西（安全停止不是待重評的時機問題）。

### 15.6 額度用完的待回覆（carry-over）

- 閘門因 `daily limit reached` 擋下、`proactive_carry_over_enabled=True`、
  且不是 pre-message 窗時，建立一筆 `trigger="carry_over"` 的 deferred
  intent，動機固定為「今天還有話想說，但今日額度已用完」。
- `revisit_at` 設在下一個當地日的 09:00（若安靜時段結束更晚，取兩者較晚），
  避免午夜額度重置瞬間發送。
- 只保留一筆（既有 `upsert_active_semantically_identical`）。
- 玩家在建立後主動說話（`state.last_active_at > created_at`）即視為作廢，
  dispatcher 載入時直接 consume，不再送出。

### 15.7 安靜時段

- `ProactiveGatePort.check` 增加可選的 `quiet_hour_start` / `quiet_hour_end`；
  dispatcher 用 `QuietHoursService.window(user_id=character.user_id)` 解析後
  傳入。服務未接線時維持 00–07 的保守預設。
- 玩家 UI 以 `scope=user` 讀寫 `/system/preferences/quiet-hours`。
- `PENDING_FOLLOW_UP` / `SCHEDULED_PROMISE` 仍照既有政策豁免。

### 15.8 最長沉默

- `CurrentIntentReconciler` 在自我封口意圖的到期判斷使用
  `character.proactive_max_silence_hours`（讀到的是重新載入的 `current`），
  不再固定 6 小時；`auto_review_min_age` 只保留為「多久才值得再問一次」的
  節流，不是沉默上限。
- 判斷層的訊號年齡規則使用同一欄位：超過上限且玩家沒有再強化，就當成
  過去的情緒。
- 玩家主動說話即作廢：post-turn 已禁止再寫自我封口意圖；既有意圖由
  post-turn 改寫或由上述到期清理。

### 15.9 判斷層新增的事實

`ProactiveContext` 增加：`boundary_signal_hours`（最近一次玩家說
「拉黑／封鎖／不要再聯絡／需要空間」距今幾小時）、
`player_spoke_since_boundary`（那句話之後玩家是否還主動說過話）、
`in_quiet_hours`、`contact_debt_due`、`hours_since_last_contact`、
`pursuit_strength`、`max_silence_hours`。訊號年齡由
`_summarize_recent_dialogue` 已載入的訊息直接計算，不新增查詢。

### 15.10 測試

1. 判斷層 prompt 含：口頭封鎖不是停止訊號、玩家開關、訊號年齡、
   追求強度、`hold_reason` 規則；解析 `hold_reason`。
2. dispatcher：`should_consume_slot=false` 且無 revisit → 補 12 小時；
   欠帳到期且 `hold_reason=safety` → 仍然 skip；非 safety → 進 decider。
3. 額度用完且開啟 carry-over → 建一筆待回覆；玩家先說話 → 作廢。
4. 安靜時段：玩家視窗內 → GATE_BLOCKED；承諾型 trigger 不受影響。
5. 最長沉默：角色設 12 小時 → 自我封口意圖 12 小時才過期；設 1 小時 →
   1 小時過期。
6. 欄位 clamp、create/update 映射、備份 round-trip。
7. 前端：`vue-tsc`、`vite build`、既有 vitest。
8. golden 重生並逐條讀 diff。

### 15.11 關係衝突時的行為（§14.4 最後一項）

- 角色欄位 `conflict_response_style`：`auto` / `soothe` / `assertive` /
  `cool`，預設 `auto`。`auto` **不在程式端用 disposition 推導**——那會違反
  LLM-first 紅線；它把選擇交給角色性格與當下情境。
- 角色卡 `CharacterCardProfile.conflict_response_style` 可帶預設，匯入時寫進
  角色；舊卡沒有這個欄位時落回 `auto`。
- 聊天 prompt：`render_turn_register_block` 在每個語域分支都加一行
  「關係衝突時的行為」；`register_guidance_retain.txt` 不再固定要求
  「追問、加碼」，改由這一行決定姿態；footer 同步改寫。
- 主動訊息：`ProactiveContext.conflict_response_style` 進入判斷層與組稿層
  的角色設定提示。
- 四種姿態都保留同一條紅線：可以受傷、冷處理、強勢，但不能永久退場；
  最長沉默仍是上限。
- 玩家 UI：角色設定新增「關係衝突時的角色反應」。
- Migration `p16c0n7act10063`（新增欄位，待部署）。
