# Speaker Attribution & Perspective Alignment Design Reference

**Status:** Approved & Implementing (Workstreams A–D complete, awaiting release/verify; E1/E2 awaiting post-deploy DB confirmation)  
**Date:** 2026-12-20  
**Author:** Antigravity  
**Migration:** Zero DB migration  
**Related:** `docs/atlas/flows/chat-turn.md`（「身分／說話者歸屬與人稱視角結構查證」）、`docs/atlas/change-map.md` §2  

---

## 1. Problem & Verified Structural Causes

使用者在日常與同場（`stage`）對話中反覆遇到角色把說話者與主客體搞反的現象（例如：玩家表達想留私人空間給角色，角色卻解讀成玩家自己想要私人空間；或將玩家做過的事／剛做出的糾正反轉歸屬到角色身上）。

經唯讀查證程式碼與組裝流程，確認由 **4 項結構性成因**疊加造成（不含任何原始對話紀錄、DB 列或機密）：

1. **（P0 Bug）`emotion_events` 缺少說話者歸屬 → `material_digest` 系統性反轉主客體**
   - `EmotionEvent.evidence_quote`（`src/kokoro_link/domain/entities/emotion_event.py`）與 `data/prompts/post_turn/processor.txt` 的 `emotion_events` 規則未要求記錄該句出自玩家或角色。
   - `ChatService._digest_emotion_lines`（`src/kokoro_link/application/services/chat_service.py`）與未啟用摘要時的 `_render_emotion_events_block`（`src/kokoro_link/infrastructure/prompt/sections/state.py`）均直接輸出裸引句。
   - `PromptMaterialDigestContext`（`src/kokoro_link/contracts/prompt_material_digest.py`）未攜帶角色名與玩家名，`data/prompts/prompt/material_digest.txt` 將裸引句與角色第一人稱的 `self_reflections`、`story_events`、`recent_feed_posts` 並列且無歸屬提醒，導致摘要模型常將玩家發言甚至糾正反寫為角色發言，寫入 `prompt_material_digests` 並於下一輪透過「近期素材事實摘要」持續回饋至主 prompt。
   - 同管線副問題：`proactive_dispatcher.py` 會將系統內部稽核遙測（`cause_ref_kind="proactive_attempt"`、`emotion_label="proactive:*"`）鏡像寫入 `emotion_events`，未於讀取端過濾，既佔用 `events[:8]` 名額又將系統閘門狀態滲入角色 prompt。
2. **（P0 近因碰撞）`initial_relationship` 與 `player_persona_note` 缺乏視角標註**
   - `SECTION_ORDER` 將 `initial_relationship`（`src/kokoro_link/infrastructure/prompt/initial_relationship.py::render_relationship_context_lines`）放在緊鄰 `latest_user_message` 之前。玩家撰寫的 `known_context` 與 `user_profile_notes` 原文直出且無任何視角說明；若以乙女遊戲第二人稱（「你」＝玩家、「他」＝角色）撰寫，會在最新訊息前數行直接反轉系統指令的「你＝角色」座標。
   - `src/kokoro_link/infrastructure/prompt/player_persona_note_lines.py` 原文輸出玩家第一人稱自述（「我」＝玩家、「你」＝角色），亦未明示人稱對應。
3. **（P0 旁白缺口）同場（`stage`）缺乏對玩家第二人稱旁白（`*你...他*`）的解讀指引**
   - `src/kokoro_link/infrastructure/prompt/sections/dialogue.py` 的 `_STAGE_PRESENCE_GUIDANCE` 與 `_render_response_format_instruction` 僅規範角色回覆中 `*...*` 動作須用第一人稱「我」。
   - 主聊天、`post_turn/processor.txt`、`register/profiler.txt`、`dialogue/checkpoint_merge.txt` 皆未說明玩家可能在同一則訊息中混用第二人稱旁白（「你」＝玩家自己、「他／她」＝角色）與第一人稱台詞（「我」＝玩家自己、「你」＝角色）。
4. **（P1 結構弱化）對話歷史扁平化與泛稱標籤**
   - `OpenAICompatibleChatModel._build_payload`（`src/kokoro_link/infrastructure/llm/openai_compatible.py`）將整份動態 prompt 與歷史逐字稿壓在單一 `role="user"` 訊息中，未有 API 層原生 `user`/`assistant` 分輪邊界。
   - `dialogue.py::_ROLE_LABELS` 固定使用泛稱 `使用者：`／`角色：`，缺乏實名說話者錨點。

---

## 2. Agreed Scope & Explicit Non-Goals

### Agreed Scope（P0 + P1 + 授權資料文案改寫）

- **Workstream A（P0-1）：** `emotion_events` 說話者歸屬（寫入端結構欄位＋確定性子字串 fallback＋讀取／摘要端過濾內部遙測與注入雙方實名）。
- **Workstream B（P0-2）：** `initial_relationship` 與 `player_persona_note` 補上視角提醒防撞。
- **Workstream C（P0-3）：** 同場玩家第二人稱 `*你...他*` 旁白解讀指引（主聊天、`post_turn`、`register/profiler`、`dialogue/checkpoint_merge`）。
- **Workstream D（P1）：** `recent_dialogue` 實名說話者錨點與 `LATEST_USER_MESSAGE_MARKER` 上方之不破壞相容提示行。
- **Workstream E（授權線上資料清理，程式碼部署驗證後獨立備份執行）：** 將 Jc `character_operator_relationship_seeds` 的 `known_context` 與 `user_profile_notes` 改寫為實名第三人稱文案，並清除 Jc 單筆已被污染的 `prompt_material_digests` 衍生快取列以觸發重建。

### Explicit Non-Goals

- **零 DB schema migration**（不在 `emotion_events` 新增欄位）。
- **不重構 LLM wire format**（不把單一 `user` 訊息改成多輪 `messages[]`，避免改動 prefix cache、tool-loop 框架與多供應商適配契約）。
- **不停止 `proactive_dispatcher.py` 寫入 `proactive:*` 稽核事件到 `emotion_events`**（可觀測性與儀表板仍仰賴該紀錄；僅於 prompt／`material_digest` 消費端過濾）。
- **不修改或刪除任何 `messages`、`memory_items`、`schedule_activities`、`pending_follow_ups` 或 `dialogue_checkpoints`。**
- **不變更 `LATEST_USER_MESSAGE_MARKER = "最新使用者訊息："` 字串**（`FakeChatModel` 依賴此標記切分訊息）。

---

## 3. Detailed Technical Design

### Workstream A — `emotion_events` 說話者歸屬與 `material_digest` 防反轉（零 migration）

1. **`src/kokoro_link/contracts/post_turn.py` (`EmotionEventCandidate`)**
   - 新增選填欄位 `speaker: str | None = None`（有效值為 `"operator"` | `"character"` | `None`）。
2. **`src/kokoro_link/data/prompts/post_turn/processor.txt`（`emotion_events` 區段）**
   - 補上 `speaker` 欄位規格：`"operator"`＝對方／使用者說的話，`"character"`＝角色本人說的話；`evidence_quote` 維持逐字原句摘錄（≤ 80 字）。
3. **`src/kokoro_link/infrastructure/post_turn/llm_processor.py` (`_parse_emotion_events`)**
   - 解析選填 `speaker`：接受 `"operator"` / `"character"`，並正規化別名 `"user"` → `"operator"`、`"assistant"` → `"character"`，其餘未知值落回 `None`。
4. **`src/kokoro_link/application/services/chat_service.py`**
   - 新增純函式 `_format_attributed_evidence_quote(quote: str, *, speaker: str | None, user_text: str, assistant_text: str, operator_label: str, character_name: str) -> str`：
     1. 若 `quote` 為空，回傳 `""`。若已帶有前綴（`f"{operator_label}說："`、`f"{character_name}說："`、`"使用者說："` 或 `"角色說："`），直接原樣保留（冪等，避免雙重前綴）。
     2. 解析說話者：優先採用明確的 `speaker`（`"operator"` 或 `"character"`）；若為 `None`（例如模型漏填），對正規化後的 `user_text` 與 `assistant_text` 做確定性子字串比對——**僅出現於 `user_text`** → `"operator"`，**僅出現於 `assistant_text`** → `"character"`，兩者皆有或皆無則保持無前綴。
     3. 格式化為 `f"{operator_label}說：「{quote}」"` 或 `f"{character_name}說：「{quote}」"`，並截斷至上限 `200` 字（對齊 `_MAX_EVIDENCE_CHARS`）。
   - 更新 `_record_emotion_event_candidates` 接收 `user_text`、`assistant_text`、`operator_label`（優先取解析後實名／`operator.display_name`，無則回退 `"使用者"`），套用 `_format_attributed_evidence_quote`。
   - 更新 `_record_emotion_event_from_state_suggestion`（來源固定為 `assistant_text[:120]`），加上 `f"{character.name}說：「{assistant_text[:120]}」"` 前綴。
   - 新增純函式 `_is_prompt_visible_emotion_event(event: EmotionEvent) -> bool`：
     - 當 `event.cause_ref_kind == CAUSE_PROACTIVE_ATTEMPT` 且 `(event.emotion_label or "").strip().startswith("proactive:")` 時回傳 `False`（過濾 `proactive:gate_blocked`、`proactive:skipped`、`proactive:disabled` 等系統內部遙測事件；保留 DB 寫入與儀表板統計）。
   - 於 `_digest_emotion_lines`（**在 `events[:8]` 切片之前**）與 `sections/state.py::_render_emotion_events_block` 同時套用 `_is_prompt_visible_emotion_event`。
5. **`src/kokoro_link/contracts/prompt_material_digest.py` (`PromptMaterialDigestContext`)**
   - 新增選填欄位 `character_name: str = ""` 與 `operator_name: str = ""`。
6. **`src/kokoro_link/application/services/chat_service.py` (`_load_prompt_material_digest`)**
   - 傳入 `character_name=character.name` 與 `operator_name`（已解析玩家實名或 `"使用者"`）。
7. **`src/kokoro_link/infrastructure/prompt/llm_material_digester.py` (`_build_prompt`) 與 `src/kokoro_link/data/prompts/prompt/material_digest.txt`**
   - 模板新增變數 `character_name`（預設 `"角色"`）與 `operator_name`（預設 `"使用者"`）。註：`prompt/material_digest` 不在 `prompt_customization_service.py` 的管理端可覆寫清單中，不觸發 `PF-19` 舊覆寫失效。
   - 模板加入明確的說話者歸屬紀律：
     - 標明 `角色名稱：${character_name}`、`對方（使用者）名稱：${operator_name}`；
     - 嚴格依據引述前綴與主語分辨誰說／誰做，絕不可將 `${operator_name}` 的發言、提議或感受改寫為 `${character_name}`；
     - 歷史舊事件若無前綴且無法確定說話者，僅保留情緒事實或略過該引述，禁止猜測歸屬；
     - 明示 `內在反思`／`故事事件`／`動態牆貼文` 中的「我」固定指 `${character_name}`。

### Workstream B — `initial_relationship` 與 `player_persona_note` 視角防撞（零 migration）

1. **`src/kokoro_link/infrastructure/prompt/initial_relationship.py`**
   - 於 `render_relationship_context_lines` 的 `最初相遇起點（...）：` 與 `玩家設定的互動邊界與補充：` 底下（當 `known_context` 或 `user_profile_notes` 有內容時），加上單行視角提醒：
     > `- 視角提醒：以下文字由玩家撰寫，若出現「你／我／他」，請對照角色設定與雙方稱呼分辨誰是玩家、誰是你自己，不要把對方的設定或行動套到自己身上。`
   - 於 `render_initial_relationship_seed_lines` 當 `known_context` 或 `user_profile_notes` 非空時，加上相同單行視角提醒。
2. **`src/kokoro_link/infrastructure/prompt/player_persona_note_lines.py`**
   - 收緊 `_PLAYER_PERSONA_NOTE_RAIL` 明示第一人稱座標：
     > `- 這是玩家以第一人稱（「我」＝玩家、「你」＝你這個角色）為這段關係設定的身分與世界觀約定，請把它當成對方的既定事實接住演出；不要照稿念出、不要質疑真偽、不要把設定文字複述給玩家聽。`
   - 此段位於可快取前綴，靜態字面僅全域變更一次，之後維持前綴快取穩定。

### Workstream C — 同場（`stage`）玩家第二人稱旁白（`*你...他*`）解讀指引（零 migration）

1. **`src/kokoro_link/infrastructure/prompt/sections/dialogue.py` (`_STAGE_PRESENCE_GUIDANCE`)**
   - 追加為 **第 5 個元素（index 4）**——嚴格置於 `_STAGE_PRESENCE_PRIVATE_SLOT_INDEX = 2` 之後，避免破壞 `I-21` 跳過私密時段的索引不變式：
     > `- 玩家在同場動作旁白（*...*）裡，有時會以第二人稱描寫自己（例如「*你靠在他懷裡*」裡的「你」＝玩家本人、「他／她」＝你這個角色），但對話台詞裡的「我／你」仍維持玩家對你說話的第一人稱視角；判讀時請依語境區分，不要把旁白裡的「你」誤認成你自己，也不要把台詞裡對你說的「你」反解成玩家自己。`
2. **`src/kokoro_link/data/prompts/post_turn/processor.txt`**
   - 於頂部情境說明區（約第 7–9 行附近）補上 1 條簡短規則，說明玩家 `*你...他*` 同場旁白與台詞的人稱區分，避免 `memories`、`emotion_events`、`current_intent` 主客體反轉。
3. **`src/kokoro_link/data/prompts/register/profiler.txt`**
   - 於 `規則：` 底下補上 1 條對應的簡短解讀規則。
4. **`src/kokoro_link/data/prompts/dialogue/checkpoint_merge.txt`**
   - 於 `其他要求：` 底下補上 1 條規則：說明玩家 `*你...他*` 旁白中「你」＝玩家、「他／她」＝角色，且整併摘要應優先使用雙方實名／具體稱呼而非含糊代名詞。

### Workstream D（P1）— 對話逐字稿與最新訊息實名說話者錨點（零 migration）

1. **`src/kokoro_link/infrastructure/prompt/sections/dialogue.py`**
   - 新增輔助函式 `_resolve_dialogue_speaker_labels(ctx: PromptSectionContext) -> tuple[str, str, bool]`：
     - 玩家實名優先取 `ctx.identity.resolved_player_address.primary`（當存在且 `not is_fallback`），其次取 `ctx.identity.operator.display_name`（當 `operator is not None and operator.has_real_name()`），否則 `None`。
     - 角色名稱取 `(ctx.identity.character.name or "").strip()`。
     - 雙方皆有實名時回傳 `(player_name, f"{character_name}（你）", True)`。
     - 任一缺席（匿名／冷啟動／極簡測試 fixture）時回傳 `("使用者", "角色", False)`（與舊版逐字一致）。
   - `_format_history_line` 與 `_render_history_lines` 新增可選參數 `user_label: str = "使用者"`、`assistant_label: str = "角色"`（保持既有呼叫簽章 100% 向後相容）。
   - `_recent_dialogue`：
     - `has_real_names=True` 時輸出標頭 `f"近期對話（說話者對照：{user_label}＝對方／使用者；{assistant_label}＝角色本人）："`，並傳入實名標籤至 `_render_history_lines`。
     - `has_real_names=False` 時維持原標頭 `"近期對話："`。
   - `_latest_user_message`：
     - **完整保留 `LATEST_USER_MESSAGE_MARKER = "最新使用者訊息："` 字串不變**，確保 `FakeChatModel`（`src/kokoro_link/infrastructure/llm/fake.py`）正常切分。
     - 非靜默回合且 `has_real_names=True` 時，於 `LATEST_USER_MESSAGE_MARKER` 正上方插入 1 行短錨點：
       ```text
       以下為「{user_label}」剛傳給「{assistant_label}」的最新訊息：
       最新使用者訊息：{prefix}{message}
       ```
2. **Golden 快照：** 依規定執行 `ALLOW_PROMPT_GOLDEN_UPDATE=1 uv run python scripts/regen_prompt_goldens.py` 重生 `tests/unit/prompt_golden/` 快照並逐項審閱 diff。

### Workstream E — 授權線上資料清理（部署新映像並驗證後獨立執行）

> [!IMPORTANT]
> 本區段僅於程式碼部署驗證完成、並取得 owner 對線上資料寫入的明確確認後執行。

- **E1 — 重寫 Jc `character_operator_relationship_seeds` 的兩段人稱反轉文案**
  - 對象：`character_id = '8b491064-97af-43b1-9124-c89977406120'`, `operator_id = 'default'`
  - 先匯出唯讀 JSON 備份至 `C:\Entertainment\yuralume\backups\jc-relationship-seed-backup-2026-12-20.json`
  - 以單一交易 `BEGIN; UPDATE ...; COMMIT;` 更新兩欄（僅將代名詞統一改寫為實名第三人稱 `Jc` / `桃桃`，保留全部原始設定事實），並立即讀回驗證：
    - **`known_context` 新版文案：**
      > Jc 和桃桃在網上認識了一年多，只要有空就會一起打一款「MMORPG」。Jc 是遊戲大神，主玩輸出類角色；桃桃是菜鳥划水玩家，玩輔助類角色。自從 Jc 第一次意外跟桃桃組隊帶飛之後，桃桃便緊抱大腿不放，一上線就找 Jc 聊天求帶飛，Jc 也慢慢習慣了桃桃的存在。兩人當時還沒說破關係，一直保持著「友達以上、戀人未滿」的曖昧。
    - **`user_profile_notes` 新版文案：**
      > Jc 知道自己比桃桃年紀小，但不知道差多少，只能從桃桃的作息猜到桃桃比自己大；實際上桃桃比 Jc 大 7 歲。
- **E2 — 清除 Jc 單筆已污染的 `prompt_material_digests` 衍生快取列**
  - `prompt_material_digests` 為 `EXCLUDE_RUNTIME` 可重建衍生表。
  - 先匯出備份 JSON，再執行：
    ```sql
    DELETE FROM prompt_material_digests
    WHERE character_id = '8b491064-97af-43b1-9124-c89977406120'
      AND operator_id = 'default';
    ```
  - 部署後首輪對話會自動退回已過濾的來源區塊，並於 post-turn 重新產出無反轉的新摘要。

---

## 4. Immutable-Data Rules & Compatibility / Pitfalls

- **`LATEST_USER_MESSAGE_MARKER` 不可更動：** `FakeChatModel` 依賴 `"最新使用者訊息："` 定位玩家輸入；提示行只能加在它**上方**，不得改寫該標記本身。
- **`_STAGE_PRESENCE_PRIVATE_SLOT_INDEX = 2` 不可錯位：** 新條目必須追加於 `_STAGE_PRESENCE_GUIDANCE` 尾端（index 4）。
- **前綴快取穩定性：** `SECTION_ORDER` 不變動；`player_persona_note` 為靜態字串微調，穩定後持續命中快取；實名錨點與 `initial_relationship` 皆位於 volatile 區。
- **`proactive:*` 稽核列保持寫入：** 僅在 prompt／`material_digest` 消費端過濾，不改 `proactive_dispatcher.py` 的寫入邏輯。
- **零 DB migration：** 不觸及 Alembic、`postgresql`/`storage` 映像、volumes、`CONFIG_ENCRYPTION_KEY` 或 secrets。
- **保護其他 assistant 未提交變更：** 只顯式 `git add` 本次任務涉及檔案，不動 `PENDING_FIXES.md`、`docs/atlas/INDEX.md` 等既有髒檔。

---

## 5. Test & Verification Plan

### 新增單元測試：`tests/unit/test_speaker_attribution_and_perspective.py`

1. `_parse_emotion_events` 正確解析 `speaker`（`"operator"` / `"character"` / `"user"` / `"assistant"` / 缺省 / 未知值）。
2. `_format_attributed_evidence_quote`：
   - 依明確 `speaker` 加上實名前綴；
   - `speaker=None` 時依 `user_text` vs `assistant_text` 唯一子字串決定前綴（兩者皆中或皆不中時保持裸句）；
   - 冪等性：已有前綴者不重複疊加。
3. `_record_emotion_event_from_state_suggestion` 自動加上角色名稱前綴。
4. `_is_prompt_visible_emotion_event` 在 `_digest_emotion_lines`（切片前）與 `_render_emotion_events_block` 中過濾 `proactive:gate_blocked` / `proactive:skipped`，同時保留 `turn` / `idle_drift` / `rest_recovery` 事件。
5. `LLMPromptMaterialDigester` / `_build_prompt` 正確輸出 `character_name`、`operator_name` 與防反轉規則。
6. `render_relationship_context_lines`、`render_initial_relationship_seed_lines`、`render_player_persona_note_lines` 輸出視角提醒行。
7. `dialogue.py::_STAGE_PRESENCE_GUIDANCE` 含玩家 `*你...他*` 旁白規則，且 `schedule_yields=True` 仍正確略過 index 2 私密時段。
8. `dialogue.py` 實名對話標籤（`桃桃：` / `Jc（你）：`）與匿名回退（`使用者：` / `角色：`），且 `FakeChatModel` 透過 `LATEST_USER_MESSAGE_MARKER` 仍精準擷取玩家最新訊息。

### 回歸測試與檢查

- `tests/unit/prompt_sections/`
- `tests/unit/prompt_golden/`（重生並逐項檢視 diff 後）
- `tests/unit/test_prompt_*.py`
- `tests/unit/test_post_turn*.py`
- `tests/unit/test_material_digest*.py`
- `tests/unit/test_fake_chat_model*.py`
- `uv run python scripts/check_clock_guard.py`
- `uv run python scripts/atlas_check.py`
- `uv run python scripts/fork_delta_check.py`

---

## 6. Deployment Status & Ordered Implementation Checklist

**Deployment Status:** Not started (awaiting owner confirmation on this reference).

1. [x] 取得 owner 對本設計文件與 §7 兩項確認點的明確核准。
2. [x] 實作 Workstream A（`post_turn.py`、`processor.txt`、`llm_processor.py`、`chat_service.py`、`state.py`、`prompt_material_digest.py`、`llm_material_digester.py`、`material_digest.txt`）。
3. [x] 實作 Workstream B（`initial_relationship.py`、`player_persona_note_lines.py`）。
4. [x] 實作 Workstream C（`dialogue.py`、`processor.txt`、`profiler.txt`、`checkpoint_merge.txt`）。
5. [x] 實作 Workstream D（`dialogue.py` 實名標籤與 `LATEST_USER_MESSAGE_MARKER` 上方提示行）。
6. [x] 新增 `tests/unit/test_speaker_attribution_and_perspective.py`、重生並審閱 `prompt_golden/` 快照，執行 §5 全部回歸測試與檢查腳本（`test_speaker_attribution_and_perspective.py` + `prompt_golden/` `111 passed`，`test_material_digest_precompute.py` 等目標套件全綠）。
7. [x] 同步更新相關文件：`docs/atlas/flows/chat-turn.md`、`docs/atlas/change-map.md`、`FORK_DELTA.md`（新增 `F-36` 紀錄）。
8. [ ] 顯式 staging 本次範圍檔案，建立 `local:` commit 並 push 至 `local/customizations`。
9. [ ] 等待 GitHub Actions `Publish container images` 完成並解析新的不可變 GHCR digest。
10. [ ] 備份目前 Coolify compose 後，僅將 `app`、`coordinator`、`worker`、`connector` 四個應用角色切換至新 digest 並 deploy，完成 6/6 healthy、`/health`、version、代表性媒體、admin login 與單一 Telegram lock owner 驗證。
11. [ ] 取得確認後執行 Workstream E（E1 備份並更新 Jc 種子文案＋讀回驗證；E2 備份並刪除 Jc 單筆已污染 `prompt_material_digests` 列）。
12. [ ] 更新 `UPDATE_PROGRESS_LOG.md` 與 `.codex-round.md`（標記 `(by Antigravity)`），請 owner 進行實聊驗收。

---

## 7. Confirmation Points for Owner

在開始實作前，請確認以下兩項：

1. **Jc 起始設定文案改寫（Workstream E1）：** 上述 §3 E1 擬定的 `known_context` 與 `user_profile_notes` 實名第三人稱版本是否符合原意、可授權執行？
2. **P1 對話行首標籤與開工授權（Workstream D & 整體設計）：** 逐字稿行首採 `桃桃：`／`Jc（你）：` 並在 `最新使用者訊息：` 上方加一行短錨點（匿名時退回 `使用者：`／`角色：`），是否同意依本設計文件開始實作、測試、push 並部署 Coolify？
