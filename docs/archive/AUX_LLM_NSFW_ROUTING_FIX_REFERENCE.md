# AUX_LLM_NSFW_ROUTING_FIX_REFERENCE — 修正社群主聊天模型導致三個輔助呼叫誤走 NSFW Target（PF-20）

- **建立日期**：2026-12-06（by Antigravity）
- **對應缺陷**：`PENDING_FIXES.md` PF-20
- **機制紀錄**：`docs/atlas/domains/nsfw.md`「社群 provider 會讓三個輔助呼叫改走 NSFW target」
- **狀態**：**已獲 owner 確認；source 與單元測試已完成，準備提交與部署**

---

## 1. 問題與實測證據

當主聊天（`chat`）設定在自訂中轉連線（`custom_openai_compatible*`，如 `custom_openai_compatible__deepseek-sharebus`）時，因該 provider ID 不在 `content_tolerance_for_llm_provider` 的 6 個內建 frontier 白名單內，即使是**完全普通的非 NSFW（`NORMAL`）回合**，主聊天算出的 `content_tolerance` 也是 `community`。

聊天路徑中有三個輔助呼叫把這份「主模型的 `content_tolerance`」原樣傳進 `active_llm_provider.resolve()`：

1. `register_profile`（`ChatService._load_register_profile`，經 `chat_turn_aux.py`）
2. `novelty_gate`（`ChatService._novelty_context_factory`，三處呼叫點）
3. `prompt_material_digest`（`ChatService._precompute_material_digest` 透過 `_resolve_digest_content_tolerance` 寫入，與 `chat_turn_aux.py` 的 `_load_cached_prompt_material_digest` 讀取）

`active_llm_provider._read_preferred_provider` 看到 `content_tolerance == community` 就直接命中 `nsfw_content` 分支（排在全域／角色 `feature_models` 與 `structural_features` 之前），導致**非 NSFW 模式**下這三個功能全部被劫持去跑 NSFW target（目前為 `deepseek-sharebus / deepseek-v4-pro`），無視管理端為它們指定的模型（例如 `register_profile` 的 `deepseek-v4.1-flash`、`novelty_gate` 的 `gpt-6.1-sol`）。

### 正式環境實測證據（2026-12-06 近 48h `generation_usage_events`）

- `register_profile`：主動訊息（`tol=frontier`）26 次正確走 `deepseek-v4.1-flash`；一般聊天（`tol=community`）89 次誤走 NSFW target `deepseek-v4-pro`。
- `novelty_gate`：主動訊息／動態（`tol=frontier`）32 次正確走 `gpt-6.1-sol`；一般聊天（`tol=community`）87 次誤走 NSFW target `deepseek-v4-pro`（單次耗時 15–60s）。
- `prompt_material_digest`：84 次全部 `tol=community` 誤走 NSFW target `deepseek-v4-pro`。
- 對照組：`image_recognition` 已使用 `routing_content_tolerance`（依 `content_mode` 決定），15 次全為 `tol=frontier`，正確走 `gpt-6.1-sol`。

---

## 2. 設計方案

將這三個輔助呼叫對齊 `image_recognition` 的既有機制——**依本輪內容模式（`routing_content_tolerance = _content_tolerance_for_content_mode(content_mode)`）決定輔助路由與清洗容忍度，而非借用主聊天 provider 的 `content_tolerance`**：

| 本輪 `content_mode` | `routing_content_tolerance` | 三個輔助呼叫的路由 | 歷史訊息送入輔助呼叫前 |
|---|---|---|---|
| `NORMAL` | `frontier` | 依管理端正常設定（角色／全域 `feature_models` → 群組 → `active_model`），**不觸發 `nsfw_content`** | 經 `sanitize_messages_for_tolerance(..., "frontier")` 清洗（歷史 NSFW 訊息換為 `safe_summary` 或丟棄，fail-closed） |
| `NSFW` | `community` | 命中 `nsfw_mode`／`nsfw_content`，照舊走 NSFW target | 保留原文（`community`） |

### 具體改動點

1. **`src/kokoro_link/application/services/chat_service.py`**：
   - 兩處 `load_turn_aux_context(...)` 呼叫點（串流路徑約 L3181、工具／非串流路徑約 L4756）：改傳 `content_tolerance=routing_content_tolerance`（串流路徑同樣先計算 `routing_content_tolerance = _content_tolerance_for_content_mode(content_mode)`）。
   - 三處 `_novelty_context_factory(...)` 呼叫點（串流路徑約 L3375、工具路徑無工具分支約 L4935、工具循環後約 L5551）：改傳 `content_tolerance=routing_content_tolerance`。
   - `_resolve_digest_content_tolerance(...)`（約 L6944–6986）：改直接回傳 `_content_tolerance_for_content_mode(mode)`，使寫入端（`_precompute_material_digest`）與讀取端（`_load_cached_prompt_material_digest`）的 tolerance 完全一致，避免快取 key 錯位造成 miss。
   - **Fail-closed 安全防護**：
     - `_load_register_profile`：將 `recent_messages` 餵給 `_register_recent_turns` 前先經 `sanitize_messages_for_tolerance(recent_messages, content_tolerance)`。
     - `_novelty_context_factory`：將 `recent_messages` 餵給 `_recent_assistant_lines` 前先經 `sanitize_messages_for_tolerance(recent_messages, content_tolerance)`。
2. **`src/kokoro_link/application/services/chat_turn_aux.py`**：
   - 更新 `load_turn_aux_context` docstring 註明 `content_tolerance` 為 content-mode-driven（與 `recognition_content_tolerance` 一致），保留既有參數簽名以維持現有單元測試向後相容。

---

## 3. 明確非目標（Non-goals）

- **不動**主聊天本身的 `content_tolerance`（`_content_tolerance_for_model` 與 `DefaultPromptContextBuilder.build(content_tolerance=...)` 維持原狀：自訂中轉主模型仍可看到自己的歷史脈絡）。
- **不動** `content_tolerance_for_llm_provider` 的 6 個 frontier 白名單，也不新增 provider 連線 schema／UI 欄位（最小風險、無 migration）。
- **不動** `active_llm_provider.py` 的路由優先序與 Rule B（`requires_community_routing_for_unreplaceable_nsfw`）fail-closed 語意。
- **不動**前端程式碼、資料庫 schema 或任何歷史資料／快取列（既有 `community` 的 digest 列在 NORMAL 回合會自然 miss 一次，並於該輪 post-turn 自動補寫為 `frontier`）。

---

## 4. 不變式與安全檢查

- **NSFW 內容不得送往 frontier**：因 `_load_register_profile` 與 `_novelty_context_factory` 都會先對 `recent_messages` 執行 `sanitize_messages_for_tolerance(..., routing_content_tolerance)`，一般回合即使歷史裡殘留前幾分鐘的 NSFW 訊息，也會替換成 `safe_summary` 或丟棄，絕不洩漏原文到 frontier 供應商；NSFW 回合則 `routing_content_tolerance == "community"`，繼續強制走 NSFW target。
- **Digest 讀寫一致**：`_precompute_material_digest` 與 `_load_cached_prompt_material_digest` 同用 `_content_tolerance_for_content_mode(content_mode)`，不產生系統性 cache miss。

---

## 5. 測試案例

1. **社群主模型 + NORMAL 回合**：主聊天設為 `custom_openai_compatible__custom`，配置獨立的 NSFW target，並為 `register_profile`、`novelty_gate`、`prompt_material_digest` 各自指定不同模型／provider；驗證三者收到 `content_tolerance == "frontier"`，且**走各自設定的 provider，不走 NSFW target**。
2. **社群主模型 + NSFW 回合**：`content_mode == NSFW` 時，驗證三者仍收到 `content_tolerance == "community"`，且**正確走 NSFW target**。
3. **Fail-closed 清洗驗證**：NORMAL 回合中 `recent_messages` 含一則 `content_mode=NSFW` 訊息（有 `safe_summary` 與無 `safe_summary` 各一），驗證 `_load_register_profile` 與 `_novelty_context_factory` 傳出的文本不含原始 NSFW 字串（有摘要者換成摘要、無摘要者被丟棄）。
4. **Digest 讀寫一致性**：驗證 `_resolve_digest_content_tolerance` 在 NORMAL 回 `frontier`、NSFW 回 `community`，與 `_load_cached_prompt_material_digest` 匹配命中。
5. **回歸測試**：
   - `tests/unit/test_active_llm_provider.py`
   - `tests/unit/test_material_digest_precompute.py`
   - `tests/unit/test_chat_reply_quality_gate.py`
   - `tests/unit/test_turn_aux_context.py`（或既有 aux / register 相關單元測試）
   - `scripts/atlas_check.py`、`scripts/fork_delta_check.py`

---

## 6. 實作與部署檢查清單

- [x] 取得 owner 明確確認本設計檔。
- [x] 修改 `chat_service.py` 與 `chat_turn_aux.py`。
- [x] 新增並執行 §5 單元測試與回歸測試。
- [ ] 更新 `docs/atlas/domains/nsfw.md`、`docs/atlas/change-map.md`、`PENDING_FIXES.md`（移除 PF-20）、`.codex-round.md`，並通過 `atlas_check.py`／`fork_delta_check.py`。
- [ ] 建立僅含本案檔案的 scoped `local:` commit，推送 `local/customizations`，等待 GHCR immutable digest。
- [ ] 更新 Coolify 四個 app 角色並驗證六服務 healthy、`/health` 連續 `ok`、版本與媒體讀取，並更新 `UPDATE_PROGRESS_LOG.md`。
