# CHAT_SSE_HEARTBEAT_DETACH_FIX_REFERENCE — SSE 心跳誤殺串流與 Detached Watchdog 調整設計

- **建立日期**：2026-12-06（by Antigravity）
- **對應缺陷**：`PENDING_FIXES.md` PF-21
- **機制紀錄**：`docs/atlas/flows/chat-turn.md`「串流路徑的差異 → SSE 心跳與 `TurnStreamRelay` detach 機制」
- **狀態**：**已獲 owner 確認（方案 B）；source 與單元測試已完成，準備提交與部署**

---

## 1. 問題與實測證據

網頁同場（`web_stage`）聊天目前走 `POST /api/v1/chat/messages/stream`（[chat.py](src/kokoro_link/api/routes/chat.py)）。當單輪包含生圖（`generate_image`）時，約有一半機率會出現「生圖已完成並入相簿，但聊天畫面完全沒有對話回覆、回合失敗」。

### 根因（已於正式環境與原始碼雙重查證）

1. **SSE 心跳在 15 秒時誤殺 async generator**（`src/kokoro_link/api/routes/chat.py`）：
   - `event_generator()` 內使用 `await asyncio.wait_for(anext(frame_iterator), timeout=_CHAT_SSE_HEARTBEAT_SECONDS)`（`15.0s`）。
   - `frame_iterator` 是 `TurnStreamRelay.frames()` 的 async generator。只要 15 秒內未收到新 frame（在 `deepseek-v4-pro` 的前置與首包階段幾乎每輪都會發生），`asyncio.wait_for` 會取消 `anext(frame_iterator)`，將 `CancelledError` 拋進 `relay.frames()`，導致 generator **永久關閉**（並伴隨 `asyncio: Task was destroyed but it is pending! coro=<Queue.get()>`）。
   - 送出一次 `: heartbeat` 後下一輪再 `anext` 立刻得到 `StopAsyncIteration` → 跳出迴圈 → `finally` 呼叫 `relay.detach()` → SSE 連線在 **T = 15s** 就以 200 OK 提前關閉（無 `done` 幀），同時啟動 `TurnStreamRelay._watch` 的 **180s** 硬殺計時器。
2. **生圖回合總耗時跨過 15s + 180s = 195s 門檻**：
   - 生圖回合需串行經過前置輔助呼叫、第 1 次 LLM（觸發工具）、`chat_image_tool`（26–75s）、第 2 次 LLM（配圖回覆）、`novelty_gate`（15–60s），總計約 150–250s。
   - 超過 195s 時 watchdog 強制 `task.cancel()`，將 `turn_records` 標為 `failed / stream_cancelled`，丟棄該輪回覆與附件（圖片本身已先存入相簿）。
3. **正式環境證據（2026-12-06，香港時間）**：
   - `3a21b5ac`（09:16:13 → 生圖 75.5s → 09:19:28 被殺，精確 195s）
   - `2134f093`（10:55:15 → 10:58:30 被殺，精確 195s）
   - `30a9ec94`（12:08:49 → 生圖 26.3s → 12:12:04 被殺於 `novelty_gate`，精確 195s）

---

## 2. 核准範圍（方案 B）

1. **修正 SSE 心跳讀取方式（根因）**：
   - 在 `TurnStreamRelay`（`src/kokoro_link/application/services/chat_stream_relay.py`）新增 `async def next_frame(self, *, timeout: float | None = None) -> TurnStreamEvent | None`：
     - 先檢查 `if self._queue.empty() and self._turn_is_over(): return None`。
     - 對 `self._queue.get()` 直接呼叫 `asyncio.wait_for(..., timeout=timeout)`（無 timeout 時直接 `await self._queue.get()`）。取消 `asyncio.Queue.get()` 不會破壞佇列、不會掉幀，也不會留下 pending task 警告。
     - 收到 `_SENTINEL` 回傳 `None`，其餘回傳事件物件。
   - 保留既有的 `frames()` async generator（改為委派 `next_frame()` 或維持相容），確保既有測試與呼叫端不受影響。
   - 更新 `src/kokoro_link/api/routes/chat.py` 的 `event_generator()`：改為迴圈呼叫 `await relay.next_frame(timeout=_CHAT_SSE_HEARTBEAT_SECONDS)`；逾時時送出 `: heartbeat\n\n` 後繼續，收到 `None` 時才 `break`。
2. **拆分並放寬 `DETACHED_TURN_TIMEOUT_SECONDS`**：
   - 在 `src/kokoro_link/application/services/chat_stream_relay.py` 將 `DETACHED_TURN_TIMEOUT_SECONDS` 與 `DEFAULT_TURN_LEASE_TTL_SECONDS` 脫鉤：
     - `DETACHED_TURN_TIMEOUT_SECONDS: float = 300.0`（對齊 LLM 單次 HTTP read timeout `300s`，降低玩家手機切 App／鎖屏等生圖時被誤殺的機率）。
     - `DEFAULT_TURN_LEASE_TTL_SECONDS`（`src/kokoro_link/application/services/chat_turn_lease.py`）**維持 `180` 不變**，確保後台進程真的 crash / `kill -9` 時對話鎖仍在 180s 內自動過期釋放。
   - 更新相關註解／docstring 說明兩個數字的職責區分（`180s` = crash 租約過期上限；`300s` = 真斷線後仍存活回合的 watchdog 上限）。

---

## 3. 明確非目標（Non-goals）

- **不動** `DEFAULT_TURN_LEASE_TTL_SECONDS`（維持 `180`）與 `DEFAULT_TURN_LEASE_MAX_LIFETIME_SECONDS`（維持 `900`）。
- **不動**前端程式碼（`ChatPanel.vue`、`api/chat.ts`、`durableChatClient.ts`）。
- **不啟用** `VITE_DURABLE_CHAT_ENABLED` 或變更 OVHcloud 服務拓撲／環境變數。
- **不調整** LLM 路由、`novelty_gate` 模型或 PF-20（DeepSeek 隱藏路由問題另開獨立排查）。
- **無**資料庫 schema 變更、無 Alembic migration、無資料修復。

---

## 4. 不可變資料與相容性規則

- 不改動任何既有 `messages`、`turn_records`、`chat_turn_commands`、相簿項目或計費紀錄。
- 純後端應用程式變更（no-migration app release），支援既有 SSE 協定（`: heartbeat\n\n`、`data: ...`、`[DONE]`）完全向後相容。

---

## 5. 受影響元件

| 檔案 | 變動 |
|---|---|
| `src/kokoro_link/application/services/chat_stream_relay.py` | 新增 `TurnStreamRelay.next_frame(timeout=...)`；`DETACHED_TURN_TIMEOUT_SECONDS` 脫鉤改為 `300.0` |
| `src/kokoro_link/api/routes/chat.py` | `event_generator()` 改用 `relay.next_frame(timeout=_CHAT_SSE_HEARTBEAT_SECONDS)`，不再對 `anext(async_gen)` 做 `wait_for` |
| `tests/unit/test_chat_stream_detached_completion.py` | 新增單元測試（見 §6） |
| `docs/atlas/flows/chat-turn.md` | 更新為已修復狀態並補齊 `next_frame` symbol |
| `PENDING_FIXES.md` | 修復完成並部署驗證後移除 PF-21 |
| `UPDATE_PROGRESS_LOG.md` | 部署驗證後補記（by Antigravity） |

---

## 6. 測試案例

1. **連續多次心跳逾時不誤殺串流**：將 `_CHAT_SSE_HEARTBEAT_SECONDS` monkeypatch 為極短值（如 `0.02s`），讓模擬回合延遲 `0.10s` 後才送出 tool activity 與 token，驗證：
   - SSE 收到多個 `: heartbeat\n\n`；
   - `relay.detached` 在整個生成期間仍為 `False`；
   - 最終完整收到 token、`done` 與 `[DONE]`，且 `turn_records` 為 `completed`；
   - 無 `StopAsyncIteration` 提早結束、無殘留 pending `Queue.get()` 任務。
2. **心跳期間客戶端真正斷線仍正確 detach**：在收到心跳後取消 SSE 消費者，驗證 `relay.detached` 轉為 `True` 且背景回合仍繼續完成並寫入對話。
3. **心跳期間遭遇工具活動與超長延遲（模擬生圖）**：延遲超過多個 heartbeat 週期，穿插 `TurnFrame({"tool_activity": ...})`，驗證前端依序收到 tool frame、token 與 `done`。
4. **常數邊界驗證**：斷言 `DETACHED_TURN_TIMEOUT_SECONDS == 300.0` 且 `DEFAULT_TURN_LEASE_TTL_SECONDS == 180`（兩者獨立，不動 lease TTL）。
5. **既有回歸測試**：
   - `uv run python -m pytest tests/unit/test_chat_stream_detached_completion.py tests/unit/test_chat_tool_activity_stream.py tests/unit/test_chat_turn_lease.py -q`
   - `uv run python scripts/atlas_check.py`
   - `uv run python scripts/fork_delta_check.py`

---

## 7. 實作與部署檢查清單

- [x] 取得 owner 明確確認本設計檔。
- [x] 修改 `chat_stream_relay.py` 與 `chat.py`。
- [x] 補齊並執行 §6 單元測試與回歸測試。
- [ ] 更新 `docs/atlas/flows/chat-turn.md`、`PENDING_FIXES.md`、`.codex-round.md` 並通過 `atlas_check.py`／`fork_delta_check.py`。
- [ ] 建立僅含本案檔案的 scoped `local:` commit（不納入工作區其他未提交檔案），推送 `local/customizations`。
- [ ] 等待 GHCR immutable image 發布並取得 digest。
- [ ] 更新 Coolify 四個 app 角色（`app`、`coordinator`、`worker`、`connector`）並驗證六服務 healthy、`/health` 連續 `ok`、代表性媒體與 Telegram polling 狀態。
- [ ] 更新 `UPDATE_PROGRESS_LOG.md` 與 `.codex-round.md`，隨後展開 DeepSeek 隱藏路由排查。
