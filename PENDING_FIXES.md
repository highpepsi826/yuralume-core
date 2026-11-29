# PENDING_FIXES — 已知缺陷待修清單

**建立：** 2026-11-21
**來源：** Architecture Atlas 首次盤點（commit `812ba78`）
**狀態：** 未修，僅記錄。本檔不是設計文件；每一項要動工前仍需自己的設計
reference 與 owner 確認。

這份清單只收「已經被驗證為事實」的缺陷。猜測性的改進想法屬於
`IDEAS_BACKLOG.md`，不在此列。

---

## 優先序說明

| 級別 | 定義 |
|---|---|
| P1 | 文件聲稱有保護，實際沒有。會讓人誤信安全性。 |
| P2 | 結構性風險，尚未造成事故。 |
| P3 | 維護成本或可測試性缺口。 |

---

## P1

### PF-01 — `check_clock_guard.py` 目前是失敗的

**證據（實測）：**
```
uv run python scripts/check_clock_guard.py  →  exit 1
61 個未列入 scripts/clock_guard_allowlist.txt 的檔案
```

**四層問題：**

1. **守護本身失敗。** 61 個違規未處理，allowlist 停在 74 筆。
2. **不在 CI。** `.github/workflows/publish-images.yml` 不含此檢查，只發布 image。
3. **測試不測真實程式碼。** `tests/unit/test_clock_guard.py` 用 `tmp_path`
   造樣本測 `find_violations`，從不掃描 repo 目錄。所以測試全綠不代表守護有效。
4. **範圍比文件窄。** 只匹配 `datetime.now(`（`check_clock_guard.py:14`）；
   `datetime.utcnow()`、`datetime.today()`、`time.time()`、別名 import 全部漏檢。
   也只掃 `application/` 與 `domain/`，不掃 `infrastructure/` 與 `api/`。

**文件與現實的落差：** `README.md:229` 寫「New domain/application files are
guarded by `scripts/check_clock_guard.py`」。目前不成立。

**建議修法（需設計）：**
- 短期：把 61 個檔案逐一判斷——是真正需要的例外（進 allowlist）還是應該改用
  `ClockPort`（改程式）。不要無腦全部加進 allowlist，那等於永久放棄。
- 中期：加一個測試掃真實目錄，讓失敗在 `make test` 就暴露。
- 長期：擴充 pattern 覆蓋 `utcnow`/`today`/`time.time`，並擴大掃描範圍。
- CI 要不要納入是獨立決定——目前 CI 只發布 image，不跑測試。

**風險：** 時間不可注入會讓測試與時區行為不可控；這是原始規則存在的理由。

---

### PF-02 — 「恰好一個 Telegram polling owner」只存在於文件

**證據：**
- `AGENTS.md` 規定全域「There must be exactly one Telegram polling owner」。
- 程式只實作**每帳號**租約：`sa_messaging_account_repository.py:110-140`
  對 `enabled AND platform=telegram AND delivery_mode=polling` 做條件式 UPDATE；
  由 `telegram_polling_service.py:231-255` 每輪取得／釋放。

**後果：**
- N 個程序可以各自擁有互斥的帳號子集並同時輪詢——這其實符合多 connector
  的設計意圖，但與「全域唯一」的措辭矛盾。
- 交接時租約是**釋放**而非**轉移**，兩個程序可能同時持有連線。
- 沒有任何機制阻止本地開發環境與 hosted 環境同時輪詢同一個 bot token。

**建議修法（需設計）：**
- 先決定語意：要「全域單一程序」還是「每帳號單一 owner」？兩者都合理，
  但目前文件寫 A、程式做 B。
- 若是後者：改 `AGENTS.md` 措辭，並補一個全域 bot token 唯一性檢查。
- 若是前者：需要一個全域 lease（`runtime_process_heartbeats` 目前明確
  **不**帶租約語意，`models.py:3455-3460`，不能拿來當租約用）。

**注意：** 這條與「本地開發不得同時跑 Telegram polling」的部署規則直接相關。
誤判會造成重複回覆或 bot API 衝突。

---

## P2

### PF-03 — 沒有機器強制的分層方向

**證據（`docs/atlas/layers.md`）：**

| 方向 | 數量 | 問題 |
|---|---|---|
| `application → infrastructure` | 153 處 / 78 檔 | 雙向耦合 |
| `infrastructure → application` | 97 處 | 同上 |
| `contracts → application` | 4 檔 | 反向依賴，潛在循環 |
| `api → infrastructure` | 53 處 / 約 19 檔 | 繞過 DI |

沒有 `import-linter`、沒有 ruff import 限制、沒有任何測試斷言依賴方向。
`pyproject.toml` 只有 hatch 與 pytest 設定。

**為什麼現在只列 P2：** 沒有造成已知事故，但它是「改了 A 層卻在 B 層壞掉」
這類 bug 的根源，也是新加入者最容易判斷錯的地方。

**建議修法（低風險起步）：**
只鎖**已經零例外**的三條邊，不要一開始就鎖全部：
```
domain → application      (目前 0)
domain → infrastructure   (目前 0)
application → api         (目前 0)
```
用 `import-linter` 的 forbidden contract，先當 warning，穩定後升 error。
不要一次鎖 `application ↔ infrastructure`——那是 250 處的債，不是一次能清的。

**反向依賴的 4 個 contracts 檔：**
`arc_series_continuation.py:8`、`character_card_translator.py:14`、
`drama_to_arc.py:26`、`fusion_to_arc.py:8`
全部指向 `application.services.arc_template_intake_service` /
`application.dto.character_card`。

---

### PF-04 — `api/` 直連 `infrastructure/` 約 19 檔

**證據：** `layers.md` §實際依賴方向。
例：`api/app.py:9-10,103,167,170-171`、`api/routes/chat.py:68`、
`api/routes/public_objects.py:35`、`api/routes/version.py`。

**後果：** API 層無法完全用假物件測試；改 infrastructure 的建構方式會波及 route。

**建議修法：** 逐步收斂到 `bootstrap/container.py` 或 `Depends()` 提供。
不要一次全改。新程式碼不要再走直連。

---

### PF-05 — `container.py` 7,112 行且持續成長

**事實：** 90 天內第三熱的檔案（14 次）。36 個 `_build_*` 輔助函式，
`ServiceContainer` 是扁平屬性集。

**後果：** 每個新服務都要改同一個檔案；合併上游時這裡是必衝區。

**建議修法：** 按能力域拆成多個 `wiring_*.py`，`build_container` 只負責呼叫。
需要設計，不是純機械重構。

**與 FORK_DELTA 的關係：** 這是最容易與上游衝突的檔案之一。見
`FORK_DELTA.md`。

---

## P3

### PF-06 — `persistence/models.py` 沒有專屬測試

**事實：** 4,104 行、90 天內 11 次改動，**沒有任何 `test_persistence_models.py`**。
只被間接涵蓋：`tests/conftest.py:28` 用 `Base` 建 schema，約 10 個 integration
test 直接 import 個別 row class。

**後果：** 改 model 沒有直接的測試要更新，安全網只有 migration 測試與 PG
integration suite。

**建議：** 不一定要為每個 model 寫測試，但至少補一組「所有 model 都能建表、
所有 constraint 名稱唯一」的 sanity test。

---

### PF-07 — 前端沒有測試套件

**事實：** `frontend/` 無測試框架設定。驗證方式是 `npm run build` 加手動確認。
（`.codex-round.md` 曾提到跑過「frontend suite 2136 passed」——那是
frontend 目錄下另一個測試設定，需確認是否仍存在並納入常規。）← **待查證**

**後果：** i18n key 缺漏、型別錯誤只有在 build 或執行時才發現。

**建議：** 至少加一個 i18n key 一致性檢查（三語系 key 集合相同）。

---

### PF-10 — 約定改期後，舊約定與舊行程不會被收掉

**發現：** 2026-11-22（I-19 調查，by Claude）。只讀程式碼查證，未在執行環境重現。

1. **舊約定訊息照發。** post-turn 看不到開啟中的約定，就地改期只靠
   `commitment_key`，而沒有任何 prompt 要求模型產生它。未帶 key 的改期會留下舊列
   並另建新列，兩個時間各發一則。
2. **未來日子的舊活動收不掉。** `remove`／`modify` 的目標日期在解析時被清掉，
   指向未來日子活動的調整等同沒做；帶 key 的 `modify` 也只能在原日期內改時間，
   不能跨日搬移。

**狀態（2026-11-22）：** 第 1 點已由 I-19 修正（post-turn 的 `promise_updates`，
`rescheduled` 就地改期）。第 2 點部分修正：未來日子的 `remove` 已可用；`modify`
的跨日搬移仍未做，改期目前靠「新的一天 add ＋ 舊的一天 remove」。修正仰賴模型
判斷，真實模型下的表現待試玩確認。

### PF-08 — NSFW 摘要失敗是靜默的

**事實：** `LLMNsfwSafeSummarizer.summarize` 失敗時回傳空字串
（`llm_safe_summary.py`），該訊息之後對 frontier 模型永久隱形。沒有指標、
沒有重試。

**後果：** 長期會讓 frontier 模型對某段關係的記憶出現斷層。
`tests/evals/fixtures/nsfw_born_safe_memory_continuity_01.yaml` 說明這是已知痛點。

**建議：** 記錄失敗計數到 diagnostic export，並考慮有限次重試。
**這是產品行為決定，需要 owner 明確批准後才能改。**

---

### PF-09 — NSFW 模式沒有年齡或同意閘門

**事實：** 唯一守門是「Admin 已先配置 target」。UI 層沒有任何確認步驟。

**這是刻意的設計還是遺漏，需要 owner 判斷。** 若是有意，應寫進
`docs/atlas/domains/nsfw.md`；若是遺漏，需要設計。

---

### PF-11 — 「離開／拉黑」訊號被角色當成要尊重的要求，而不是要挽留的話

**證據（2026-11-28 診斷包 `yuralume-diagnostic-full-20261128T161714Z.zip`）：**
玩家連續鬧著要走、最後說「我要拉黑你」，角色回「好，那我不再傳了……我要去刷牙
睡覺了。妳不用回」。同一段對話的前幾輪本來還有吃醋、挽留。

**成因（prompt 側，已逐條對照當輪組裝出的 prompt）：**

1. 語域基底「若對方有脆弱揭露，先保護安全感與尊重」——`register_guidance_base.txt`。
2. 語域剖析器把「我要拉黑你」判成脆弱揭露（`vulnerable_disclosure=true`、
   嚴肅度 0.80），於是注入 warm 增量「先承認對方的感受」。
3. 上一輪 post-turn 寫下的 `current_intent` 已是「…也尊重她需要空間的選擇」，
   下一輪原樣印進 prompt 的「當下意圖」段。
4. 「情緒過載模式」把「直接離開對話／不再回」列為授權樣式。
5. 全庫 prompt 沒有任何一句把離開／拉黑定義成撒嬌或需要挽留的訊號。

**後果：** 陪伴／乙女向產品的核心體驗失效；所有角色共用同一套 prompt，不是單一
角色卡的設定問題。

**狀態：** 2026-11-29 曾在 `124234c` 於 `instructions_footer.txt` 加了一段「尊重
的澄清」（只擋「我尊重你的選擇」這類句型），但該 commit 只存在於
`origin/local/customizations`，本地 HEAD 已 reset 回 `5a12e33`，且 production
仍跑 `106bf4e`。**該修法未涵蓋上方第 1–4 點**，重開時應從語域與意圖兩側處理。
2026-11-29 owner 決定丟棄該 commit（遠端已 force-push 回 `5a12e33`）。
設計稿：`CHARACTER_LEAVE_SIGNAL_RESISTANCE_REFERENCE.md`（等待確認）。

---

### PF-12 — 狀態數值沒有跟上對話張力，反而授權角色開玩笑

**證據（同一份診斷包，14:34 UTC）：** 玩家已從 14:29 起在鬧，該輪 prompt 卻是
語域剖面「情緒強度 0.20、幽默容許 0.80」、狀態「情緒 開心、好感 100」，
狀態對照因而輸出「好感度 100/100：非常親近，可以主動撒嬌、分享、開玩笑」。

**成因：** 兩個訊號時鐘不同且從不互相校正。

- 狀態數值只在 post-turn 更新，慢變、有上限。
- 語域剖面每輪重算，但只看最新一則訊息；敘事旁白會讓它讀成輕鬆。
- `sections/state.py::_render_state_behavior_block` 只用絕對門檻
  （`prompt/state_tone.py`），看不到本輪語域剖面。

**後果：** 角色在衝突升溫時仍拿到玩笑授權，說出輕佻台詞。

**設計稿：** 已併入 `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md` §12
（PF-13 那份的後半）；`CHARACTER_STATE_TENSION_LAG_REFERENCE.md` 保留為歷史記錄。

**進度（by Claude，2026-11-29）：** source 已完成。
`PromptSectionContext` 新增頂層 `turn_register_profile`（預設 `None`），
`infrastructure/prompt/default.py` 傳遞；`sections/state.py` 的
`_render_state_behavior_block` 在 `affectionate_conflict` /
`genuine_conflict` 時把好感度行改為中性描述並加情緒張力提示，
`None`／`neutral` 與 NSFW 分支維持原輸出；`post_turn/processor.txt` 補一類
關係衝突的負向 delta 指引。新增單元測試與 golden `conflict_state_tension`。
**未 commit／未部署**，待主 session 審查與發布。

---

### PF-13 — 撒嬌爭執沒有被辨識，角色在「當真」與「當玩笑」之間亂跳

**證據（同一份診斷包）：** 14:34 的語域剖面把玩家的旁白讀成情緒強度 0.20、
幽默容許 0.80（當玩笑）；14:56 又讀成脆弱揭露（當真）。兩次都不是「撒嬌爭執」，
中間沒有第三個選項，玩家只能自己圓戲。

**成因：** `RegisterProfile` 的所有欄位都在回答「這句話有多嚴重」，
沒有任何一個在問「這是不是表演、而且是衝著你來的」。
更關鍵的是 `RegisterProfileContext` 只帶原文的最新一則＋LLM 壓縮摘要；
`（桃子已滾走回不到信息）` 這種旁白本身沒有情緒訊號，摘要又把語氣洗掉。

**後果：** 角色認不出撒嬌，回覆落在「尊重地退場」或「輕鬆帶過」，
玩家必須自己補戲。

**設計稿：** `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md`（等待確認）。
含 replay 驗證計畫：14:29 那一輪就必須判成 `affectionate_conflict`。

**進度：** 資料層（契約欄位、`recent_turns`、剖析器 prompt／解析、單元測試）
已於 2026-11-29 實作（by Claude）。接線與行為層（同日晚間）：`chat_service.py`
把原始近期訊息傳進剖析器；`register_blocks.py` 依
`affectionate_conflict`（信心 ≥ 0.5）選用新模板
`chat/register_guidance_retain.txt`；`instructions_footer.txt` 追加
「不准跳出戲框」與「尊重脆弱 ≠ 尊重分手訊號」；prompt golden 新增
`affectionate_conflict_register` case 並重生。目標測試 62 passed、
golden 97 passed、`atlas_check` 0 error。**已於 2026-11-29 部署**
（commit `bdff13b`、image `sha256:b42c02ba…`），PF-12 同日以 `749a58d` 部署
（image `sha256:a9ebd494…`）。

---

### PF-14 — 語域訊號沒有傳到所有該讀它的地方（PF-13 的四個後續）

2026-11-29 掃描後確認，同一類缺陷還有四處，依風險由低到高：

1. **狀態段其餘三行未降級。** §12 只改了「好感度」；「精力 93/100：語氣可以
   活潑、主動開話題」在衝突模式下仍會授權，與新加的張力提示互相打架。
2. **三處剖析器沒有近期對話。** `proactive_dispatcher.py:1602`、
   `feed_composer_service.py:1300`、`character_encounter_service.py:1031`
   仍只帶最新一則＋摘要；主動訊息最痛——冷戰中角色可能照樣輕鬆開口。
3. **情緒過載仍授權「直接離開對話／逃跑／掛電話」**（`sections/state.py`），
   在訊息介面等於「我不再傳了」。
4. **Novelty gate 看不到 `relationship_mode`**，`register_mismatch`
   抓不到「衝突中過度溫柔或直接退場」。

**設計稿：** `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md` §13（含實作順序與
非目標）。**狀態：** §13.1（狀態段四行在衝突模式下改為裸數字）、§13.2
（主動訊息那條剖析器改讀同一次載入的原始近期對話；貼文組稿與角色相遇依
設計稿維持空值）、§13.3（情緒過載樣式改為訊息介面版）與 §13.4（Novelty gate
的語域剖面帶上 `relationship_mode`，`register_mismatch` 說明補上衝突模式下的
過暖／說教／退場判準）source 與測試完成，未 commit／未部署。

---

### PF-15 — 舊的「停止聯絡」意圖把角色鎖在冷戰裡

**證據（2026-11-29）：** 角色面板顯示「當下意圖：我想先停止傳訊息，尊重桃桃
暫時不聯絡的界線，刷牙後休息。」，最後更新 11/28 22:56，狀態「仍有效」。

**成因：** `current_intent` 會進主動訊息的兩層判斷；重審 prompt 寫「不確定時
keep」，而「尊重對方不聯絡」永遠是可能的，所以每次重審都保留。玩家不說話
就沒有 post-turn 去覆寫它。後台編輯面板也沒有可改的欄位。

**後果：** 角色自己封口，不會主動破冰；前面的語域修正完全發揮不了作用。

**改動：** `data/prompts/state/current_intent_reconcile.txt` 加一條——自我封口類
意圖年齡超過 12 小時必須 replace。

**設計稿：** `AFFECTIONATE_CONFLICT_REGISTER_REFERENCE.md` §14。

**進度（2026-11-29）：** 重審 prompt 規則已上線（`7d187ef`）；Admin 可直接編輯
當下意圖（伺服器端蓋章 `source=manual`），重審門檻 12→6 小時。

**進度（工作區，待 commit）：**
- 程式端確定性過期已實作：重審模型回 keep 但判定 `self_silencing=True` 且年齡 ≥ 6h 時，強制改為 `expired`，不採用模型結果。
- Reviewer 輸出新增 `自我封口：是｜否` 行（`CurrentIntentReview.self_silencing: bool`）；`_parse` 解析；缺此行時預設 `False`。
- Reconciler 在送審前取最近 8 則對話（`recent_messages_for_character`，`sanitize_messages_for_tolerance` 過濾），渲染為 `使用者：…／角色：…` 純文字，上限 1500 字，傳入 prompt `${recent_dialogue}`。
- Prompt 新增「近期對話（較早 → 較新）：」區段與第四輸出行 `自我封口：是｜否`。
- Container 注入 `conversation_repository`。
- 玩家側邊欄 `PlayerGoalsPanel.vue` 的當下意圖區塊現可直接點 ✎ 編輯；意圖為空時顯示「點擊新增」入口。
- 測試：`tests/unit/test_current_intent_self_silencing.py`。

---

### PF-16 — 玩家說「不要聯絡」，角色就真的永久不聯絡

**證據（2026-11-29 主動訊息評估記錄）：** `intention_skipped`，
理由「對方已明確封鎖且 Jc 承諾不再傳訊，目前沒有重新開放聯絡的訊號，
應放棄這次主動破冰」，`best_timing=待對方明確重新開放聯絡後再評估，沒有預定時點`。
每個 tick 都重讀同一段逐字稿，每次得到同一結論。

**成因（已在程式碼逐條核對）：**
- 判斷層 prompt 沒有 `relationship_mode`，認不出那是演戲。
- 規則只涵蓋「對方暫時沒有回覆」，沒涵蓋「明講封鎖」。
- 放棄時 `revisit_at_iso` 留空＝永不重評。
- `post_turn` 把氣話寫成 salience 0.85 的關係記憶，之後每輪都讀到。
- `decider_instructions` 容許「識相退一步給空間」，沒有時限。
- `current_intent` 可以寫出「停止聯絡」。

**產品原則（owner 定調）：** 口頭封鎖一律視為演出，真正的停止是玩家自己關掉
主動訊息開關；角色可以生氣、短暫冷處理，但不能消失。

**狀態（2026-11-29）：** 第 1–4 步與 §14.4 全部 source 完成，測試綠（除既有
cold-start ×2、footer 變數既有失敗）。新增 migrations `p16c0n7act10062`
（主動訊息聯絡政策）與 `p16c0n7act10063`（衝突姿態），**尚未部署**：
部署前需先做 PostgreSQL 備份並取得 owner 確認。

已落地：
- footer 最高原則拆成兩條（保留不戳脆弱、移除尊重離開），
  `register_guidance_base` 的「尊重」改寫為保護安全感。
- post-turn 禁止自我封口意圖；氣話記成當下受傷，不記成永久斷絕。
- 判斷層新增 `hold_reason`（只有 `safety` 可否決欠帳）、口頭封鎖與訊號年齡規則；
  無動機的 skip 由程式補 12 小時重評。
- 玩家設定：追求強度、最長沉默（預設 6h）、待回覆開關；安靜時段接進主動閘門。
- 關係衝突姿態 `conflict_response_style`（依性格／先哄／強勢／先冷靜）；
  角色卡可帶預設，聊天與主動兩層 prompt 都讀。
- 聯絡欠帳讓非安全理由的 skip 降級為建議；每日額度用完留一筆下一個早晨的
  待回覆，玩家先開口即作廢。

**設計稿：** `CHARACTER_CONTACT_BOUNDARY_POLICY_REFERENCE.md`（owner 已確認執行）。

---

## 與 Atlas 的關係

上述每一項在 atlas 對應頁面的「已知缺口」章節都有一份描述：

| 項目 | Atlas 位置 |
|---|---|
| PF-01 | `docs/atlas/invariants.md` §E |
| PF-02 | `docs/atlas/invariants.md` §H |
| PF-03, PF-04, PF-05 | `docs/atlas/layers.md` §已知缺口 |
| PF-06, PF-07 | `docs/atlas/layers.md` §已知缺口 |
| PF-08, PF-09 | `docs/atlas/domains/nsfw.md` §已知缺口 |
| PF-10 | `docs/atlas/change-map.md` #6「約定改期與提早履行時，哪些東西會動」 |
| PF-11 | `docs/atlas/flows/chat-turn.md` §8「離開／拉黑訊號在 prompt 裡被怎麼對待」 |
| PF-12 | `docs/atlas/flows/chat-turn.md` §8「兩個時鐘：狀態數值與語域剖面」 |
| PF-13 | `docs/atlas/flows/chat-turn.md` §8「表演性的不滿 vs 真實受傷」 |

本檔是**可執行**的版本（有優先序、有建議修法）；atlas 是**描述**的版本
（說明現況）。兩邊都要在同一個 commit 更新。

## 修完之後

- 從本檔移除該項。
- 更新對應 atlas 頁面的「已知缺口」與 `verified_at_commit`。
- 在 `UPDATE_PROGRESS_LOG.md` 補一筆。
