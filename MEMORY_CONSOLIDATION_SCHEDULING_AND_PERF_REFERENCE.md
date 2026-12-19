# Memory Consolidation Scheduling & pgvector Incremental Design Reference

**Status:** Implemented (2026-12-20, zero migration) — pending GHCR publication & Coolify deployment
**Date:** 2026-12-20
**Author:** Antigravity
**Migration:** Zero DB migration (reuses existing `ix_memory_items_embedding_hnsw` and `characters.last_consolidated_at`)
**Related:** `PENDING_FIXES.md` `PF-28`、`docs/atlas/flows/chat-turn.md`

---

## 1. Problem & Live Production Evidence (2026-12-19 15:38:19–15:51:31 UTC)

2026-12-19 晚間（UTC+8 23:38:24–23:51:31），線上 `connector` 容器主執行緒完全凍結 **13 分 12 秒**：

- `connector` CPU 飆至 **100%+**（單一主執行緒 `2652358`），記憶體自 ~205 MiB 暴衝至 **926–942 MiB**，自 PostgreSQL 拉出約 **226 MB** 資料。
- Docker `/health` 連續 **16 次逾時（5s）** 被標記為 `unhealthy`，Telegram long-polling 完全停擺，`runtime_process_heartbeats` 停在 `15:38:07 UTC`，一條來自 `connector`（`172.21.0.6`）的 PG 連線停留於 `idle in transaction`（`BEGIN;`）。
- `15:51:31 UTC` 整併結束後自動恢復 `healthy`，`15:52:14 UTC` 下一輪對話完成。

### 根因核對

1. **事件迴圈錯置**：`ChatService._maybe_auto_consolidate`（`src/kokoro_link/application/services/chat_service.py`）在對話完成後以 fire-and-forget `create_task` 觸發 `AutoConsolidationTrigger.maybe_trigger`（`threshold=200`、`cooldown=6h`），直接跑在 `connector` 或 `app` 的 asyncio 事件迴圈上。
2. **全表拉取（含未使用的 `tags_embedding`）＋純 Python $O(N^2)$ 聚類**：`MemoryConsolidationService.consolidate`（`src/kokoro_link/application/services/memory_consolidation_service.py`）呼叫 `list_all_for_character`，把 Jc 全部 **7,184 筆**記憶與兩個 `vector(1024)` 欄位（`embedding` 與整併根本不用的 `tags_embedding`；整表 **226 MB**）全數載入 Python ORM 物件（`episodic` 3,735、`relationship` 2,507、`semantic` 453、`reflection` 224、`relationship_milestone` 213、`hearsay` 52）。接著在事件迴圈主執行緒**同步呼叫** `cluster_by_similarity`（`src/kokoro_link/infrastructure/memory/clustering.py::_cluster_bucket`），執行超過 **1,030 萬次**純 Python `sum(x * y for x, y in zip(a, b))` 內積。
3. **週期性復發**：冷卻為 6 小時，只要記憶數 ≥ 200 且有對話，就會每 6 小時再次凍結，且隨記憶數以 $O(N^2)$ 惡化。
4. **PostgreSQL `pgvector 0.8.7` 實測事實（`EXPLAIN ANALYZE`）**：
   - `memory_items` 已具備 `ix_memory_items_embedding_hnsw`（`hnsw (embedding vector_cosine_ops)`）。
   - Correlated `CROSS JOIN LATERAL` 查詢**無法使用 HNSW 索引**，會退化為 `Seq Scan`（約 `82 ms/row`，`100` 筆耗時 `8.2s`）。
   - 單一 bound-parameter HNSW 查詢（`SET LOCAL hnsw.iterative_scan = relaxed_order` ＋ `ORDER BY embedding <=> :vec LIMIT 15`）實測單次 probe 約 **`47 ms`**，且不需搬運任何未使用向量到 Python。

---

## 2. Agreed Scope & Design Decisions

### 2.1 架構治本：改由 `coordinator → background_jobs → worker` 排程

- 於 `src/kokoro_link/contracts/due_jobs.py` 新增角色週期任務：
  - `MEMORY_CONSOLIDATION_KIND = "memory_consolidation"`
  - `priority = 5`（低優先，不搶佔 `pending_follow_up`、`proactive`、`beat_due`）
  - `capability = JobCapability.LLM`（納入既有的背景 LLM 併發上限與限流）
  - `base_interval_seconds = 21_600.0`（6 小時，對齊 `auto_consolidation.cooldown_hours`）
  - `handler = "memory_consolidation"`
  - `knob_gate = KnobGate.BACKGROUND`
- 於 `CharacterTickExecutor`（`src/kokoro_link/application/services/character_tick_executor.py`）新增 `step_memory_consolidation`，並於 `CharacterKindHandler`（`src/kokoro_link/application/services/due_job_handlers.py`）註冊分派。
- 自 `ChatService` post-turn 移除 in-process `self._maybe_auto_consolidate(character.id)`（`connector` 與 `app` 永遠不再跑自動整併）。
- 保留 `AutoConsolidationTrigger.claim_manual` 供 Admin API `POST /characters/{character_id}/memories/consolidate` 使用；單程序 self-host（`ownership_enforced=False`）維持可由 `ProactiveScheduler` 嵌入式 tick 觸發。

### 2.2 演算法治本（方案 A）：PostgreSQL `pgvector` HNSW 增量近鄰查詢

零新增依賴（不加入 `numpy`）、零 DB migration：

1. **Stage 1 — 輕量 Decay（不載入任何向量欄位）**：
   - 新增 SQL repo 方法（例如 `list_decay_candidates`），僅選取 `(id, salience, created_at, access_count, kind, tags)`，**絕對不選取 `embedding` 或 `tags_embedding`**。
   - 在記憶體中套用既有 `plan_decay` 後，僅以 `delete_many(plan.item_ids)` 刪除。
2. **Stage 2 — 增量 HNSW 鄰居查詢 ＋ 稀疏 Union-Find**：
   - 於 `MemoryRepositoryPort` / `SAMemoryRepository` 新增鄰居配對查詢方法（例如 `find_similar_pairs_for_candidates`）。
   - 依候選視窗（單輪最多 `max_candidates_per_run = 100` 筆，依 `cursor_created_at` 推進；首次無游標則從最新開始）逐筆於 PG 執行 bound-parameter HNSW probe：
     ```sql
     SET LOCAL hnsw.iterative_scan = relaxed_order;
     SELECT id, (embedding <=> :vec) AS dist
     FROM memory_items
     WHERE character_id = :character_id
       AND kind = :kind
       AND embedding IS NOT NULL
     ORDER BY embedding <=> :vec
     LIMIT :k;
     ```
     僅保留 `id <> :src_id` 且 `dist <= (1.0 - similarity_threshold)` 的 `(id_a, id_b)` 邊。
   - Python 端對稀疏邊列表執行 Union-Find（微秒級、< 1 MB RAM）。
   - 群組排序採 **跨類型輪詢（round-robin）＋大群組優先**，防止 `episodic` 龐大時餓死 `relationship` / `semantic` / `reflection`。
   - 單輪自動排程最多取前 `max_clusters_per_run = 20` 群。
   - **僅載入該批次要合併之群組成員**（例如 `get_by_ids`，且不載入 `tags_embedding`）。
3. **非 PG Fallback（SQLite / InMemory）**：
   - 保留既有純 Python `cluster_by_similarity` 供測試與非 PG 本機環境使用，但必須透過 `asyncio.to_thread(...)` 執行，確保永不阻塞事件迴圈。

### 2.3 同輪連續消化（Back-to-Back Burst Continuation）

當單輪遇到大量新增記憶或存量需要消化時，不留到 6 小時後的下一輪，而是在同一輪內以短間隔分批排程跑完：

- **觸發條件**：若本輪執行撞到 `max_clusters_per_run = 20` 或 `max_candidates_per_run = 100`（代表仍有未處理群組或未掃描候選記憶），`step_memory_consolidation` 回傳續跑訊號（`has_more=True`、`cursor_created_at`、`continuation_batch + 1`）。
- **排程方式**：沿用 `FEED_COMPOSE_KIND` / `BEAT_DUE_KIND` / `STORY_SCENE_TIMEOUT_KIND` 既有的 `explicit_next_due` 機制，於 `CharacterKindHandler._advance_chain` 排入 **`now + timedelta(seconds=30)`** 的下一個 job，並將 `continuation_batch` 與 `cursor_created_at` 存入 `BackgroundJobSpec.payload`。
- **讓位保護**：每批之間釋放 30 秒的 `JobCapability.LLM` 併發槽，確保高優先級工作（`pending_follow_up`、`proactive`、`beat_due`）不被餓死。
- **安全熔斷（Circuit Breaker）**：
  - 僅在「本批有實際進度」（`clusters_merged > 0` 或候選游標前進）且 `continuation_batch < max_continuation_batches`（預設 `10`，單一爆發週期最多消化 **200 群 / 1,000 筆候選記憶**）時才繼續排下一批；否則回歸 6 小時週期。
  - 續跑批次使用短暫的單飛鎖冷卻（`timedelta(seconds=15)`），在避開手動 Admin API 碰撞的同時繞過 6 小時跨輪冷卻。
- **手動觸發與 CLI**：Admin API 與 CLI 預設 `max_clusters=None`（不設上限，或支援呼叫端自訂），並同步受益於輕量 SQL decay 與 `pgvector` 鄰居查詢，不再拉取 226 MB 全表。

---

## 3. Explicit Non-Goals & Immutable-Data Rules

- **零 DB migration**：重用既有 `ix_memory_items_embedding_hnsw` 與 `characters.last_consolidated_at`，不新增欄位、表或索引。
- **不改變既有記憶語意與資料**：不修改 `DecayPolicy` 判定門檻、`MemoryConsolidatorPort` LLM prompt、以及 `audience` / `player_knowledge` 單調繼承規則。
- **不新增依賴**：不將 `numpy` 加入 `pyproject.toml`。
- **不碰觸無關背景任務**：不修改 `feed_compose`、`goal_review`、`memorialize` 等既有排程邏輯，僅新增並接線 `memory_consolidation`。
- **不修改既有正式庫資料**：本案為純程式碼與排程架構修復。

---

## 4. Affected Components

- `src/kokoro_link/contracts/due_jobs.py` — 註冊 `MEMORY_CONSOLIDATION_KIND`
- `src/kokoro_link/contracts/memory.py` — 新增 `list_decay_candidates`、`find_similar_pairs_for_candidates`、`get_by_ids`（或等效 Port 方法）
- `src/kokoro_link/infrastructure/persistence/sa_memory_repository.py` — PG `pgvector` bound-parameter HNSW 實作＋不載入 `tags_embedding` 的輕量查詢
- `src/kokoro_link/infrastructure/persistence/in_memory_memory_repository.py`（若存在）— 對應 fallback 實作
- `src/kokoro_link/application/services/memory_consolidation_service.py` — 整合輕量 decay、鄰居邊 Union-Find、跨類型輪詢排序、`max_clusters`/`max_candidates` 批次與 `cursor_created_at`、以及 SQLite/InMemory 的 `asyncio.to_thread` fallback
- `src/kokoro_link/application/services/auto_consolidation_trigger.py` — 支援排程呼叫（短鎖續跑）與保留 `claim_manual`
- `src/kokoro_link/application/services/character_tick_executor.py` — 新增 `step_memory_consolidation`
- `src/kokoro_link/application/services/due_job_handlers.py` — 派發 `MEMORY_CONSOLIDATION_KIND` 與 30s burst continuation `explicit_next_due`／payload 傳遞
- `src/kokoro_link/application/services/chat_service.py` — 移除 post-turn `_maybe_auto_consolidate` 呼叫
- `src/kokoro_link/bootstrap/container.py` — 接線 `memory_consolidation` 相關依賴至 worker / executor（並視情況移除 chat_service 上的自動觸發依賴）
- `src/kokoro_link/api/routes/memory_consolidation.py` — 確認手動 API 繼續沿用 `claim_manual` 且預設不設上限

---

## 5. Compatibility & Rollback Plan

- **向後相容**：
  - 零 migration，前後版映像可無縫切換；既有的 `POST /characters/{character_id}/memories/consolidate` request/response schema 維持相容（新增上限欄位皆為選填）。
  - 單程序 self-host（`ownership_enforced=False`）仍可透過 `ProactiveScheduler` 執行自動整併。
  - SQLite / InMemory 測試套件與無 PG 環境走 `asyncio.to_thread(cluster_by_similarity)` fallback，不破壞既有單元測試。
- **回滾方案**：因零 migration，若上線後觀察到 `worker` 異常或續跑異常，只需將 Coolify 四個 app 角色映像退回前一不可變 digest 即可（或透過 `KOKORO_AUTO_CONSOLIDATION_ENABLED=false` 緊急停用自動整併）。

---

## 6. Test Cases

1. **事件迴圈非阻塞與隔離**：
   - `ChatService` post-turn 不再呼叫 `AutoConsolidationTrigger.maybe_trigger`。
   - SQLite / InMemory fallback 路徑透過 `asyncio.to_thread` 執行聚類，不阻塞事件迴圈。
2. **輕量查詢**：
   - Decay 查詢 SQL column list 不包含 `embedding` 與 `tags_embedding`。
   - `get_by_ids` 不載入 `tags_embedding`。
3. **PG `pgvector` 鄰居查詢與稀疏 Union-Find**：
   - Bound-parameter HNSW probe 正確回傳同 `character_id`、同 `kind`、`dist <= 1 - threshold` 且排除自身之 `(id_a, id_b)` 邊。
   - Union-Find 結果與全量對比在測試資料集一致，且跨 `kind` 不混群。
4. **跨類型輪詢排序**：
   - 當 `episodic` 群數遠大於 `relationship` / `semantic` 且設有 `max_clusters_per_run=20` 時，三類皆能被優先輪詢覆蓋，不會飢餓。
5. **同輪連續消化（Burst Continuation）與熔斷**：
   - 命中 `max_clusters_per_run` 或 `max_candidates_per_run` 且有實際進度時，回傳 `has_more=True`、`cursor_created_at` 與 `continuation_batch + 1`，`CharacterKindHandler._advance_chain` 排入 `+30s` 續跑 job 並攜帶 payload。
   - 續跑跳過 6 小時冷卻但仍執行 `15s` 單飛鎖防撞。
   - 達 `max_continuation_batches=10` 或無進度時停止續跑並回歸 6 小時週期。
6. **Admin 手動 API**：
   - 預設 `max_clusters=None`（不設上限），仍執行 `claim_manual` 防止與 worker 碰撞。

---

## 7. Deployment Status

- **Status:** Implemented（88 passed），待 commit/push/GHCR/Coolify 部署驗證。
- **Next gate:** 推送 `local/customizations` 並部署 Coolify 四個 app 角色，驗證 6/6 healthy 與 worker `memory_consolidation` 排程。

---

## 8. Ordered Implementation Checklist

- [x] 1. 在 `contracts/memory.py` 新增輕量 decay、HNSW 鄰居邊與 `get_by_ids` Port 方法，並確認所有現存 repository 實作清單。
- [x] 2. 在 `sa_memory_repository.py` 實作不載入向量之 decay 查詢、bound-parameter `pgvector` HNSW probe（含 `SET LOCAL hnsw.iterative_scan = relaxed_order`）、與不載入 `tags_embedding` 之 `get_by_ids`。
- [x] 3. 在 `memory_consolidation_service.py` 實作稀疏 Union-Find、跨類型 round-robin＋大群組優先排序、批次上限與 `cursor_created_at`、回傳續跑資訊，以及非 PG `asyncio.to_thread` fallback。
- [x] 4. 在 `auto_consolidation_trigger.py` 支援排程短鎖續跑模式，保留 `claim_manual`。
- [x] 5. 在 `contracts/due_jobs.py`、`character_tick_executor.py`、`due_job_handlers.py` 註冊 `MEMORY_CONSOLIDATION_KIND` 並實作 30 秒 burst continuation 與熔斷（`max_continuation_batches=10`）。
- [x] 6. 在 `chat_service.py` 移除 post-turn `_maybe_auto_consolidate` 呼叫，並更新 `bootstrap/container.py` 接線（含確認 `ProactiveScheduler` embedded fallback）。
- [x] 7. 補齊 §6 所有單元測試，執行相關回歸測試（88 passed）、`atlas_check.py` 與 `fork_delta_check.py`。
- [x] 8. 更新 `docs/atlas/flows/chat-turn.md`、`docs/atlas/INDEX.md`、`PENDING_FIXES.md`（移除 `PF-28`）、`UPDATE_PROGRESS_LOG.md` 與 `.codex-round.md`。
- [ ] 9. 提交 scoped `local:` commit、push `local/customizations`、等待 GHCR 不可變 digest、部署 Coolify 四個 app 角色並驗證 6/6 healthy 與 worker 排程行為。
