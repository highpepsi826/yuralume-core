# Open-Loop Tracking Implementation Reference (`I-35 Phase 2B` / `A2`)

**Status:** **Implemented (`a2o9p3n10064`) — awaiting owner confirmation for production DB backup, migration, and Coolify deploy** (by Antigravity, 2026-12-13; Q1=Option 1, Q2=Option 1, Q3=Option 1).
**Backlog & Parent:** `IDEAS_BACKLOG.md` `I-35` (`Phase 2B` / `A2`), `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` §4 & §11

---

## 1. Problem Statement & Motivation

In real companionship, a player casually mentions events that have a natural upcoming outcome: *"I have a tough interview tomorrow afternoon"*, *"Going to the dentist on Friday"*, *"I think I'm catching a cold"*, or *"Flying to Osaka this weekend"*. Today, Yuralume handles none of these cleanly as bounded follow-ups:

1. **`memory_items` (`MemoryItem`)** records static facts with no `follow_up_after` trigger or `expires_at` lifecycle — it either stays cold unless semantically matched, or lingers indefinitely after the event passes.
2. **`pending_follow_ups` (`MessagePromise`)** models *explicit commitments where the player is waiting on the character* (`errand` / `rendezvous` / `completion`) and bypasses proactive quiet hours / daily caps (`docs/atlas/invariants.md` §D). Using it for unsolicited *"how did your interview go?"* follow-ups would violate `pending_follow_ups` invariants and spam players.
3. **`persona_curiosity_attempts` (`PersonaCuriosityAttempt`)** tracks the character asking biographical/personality questions (`target_layer`, `target_topic`, `question_intent`) about *who the player is*, not time-bound player events with a pending outcome.

**Goal (`A2`):** Give the character a lightweight, bounded **open-loop ledger** (`conversation_open_loops`) that piggybacks on the existing `post_turn` LLM pass (zero extra per-turn LLM call), surfaces due items softly into chat and optional proactive context, asks at most **once**, and cleanly closes or expires them.

---

## 2. Agreed Scope & Explicit Non-Goals

### In Scope
- Dedicated small table `conversation_open_loops` with additive Alembic migration off current repo head `p16c0n7act10063`.
- Domain entity `OpenLoop` (`domain/entities/open_loop.py`), repository port (`contracts/open_loop.py`), SQLAlchemy repository (`sa_open_loop_repository.py`), and in-memory twin (`in_memory_open_loops.py`).
- Mandatory `CB0` registration in `application/dto/character_backup/registry.py` (`BackupClassification.CARRY`) + backup DTO mirroring schema columns 1:1.
- Zero-extra-LLM-call extraction and lifecycle transition inside `post_turn` (`processor.txt` + `llm_processor.py` + `ChatService._apply_open_loops`), inheriting `I-35 Phase 1` hypothetical/joke discipline (`B1`) and absolute-date conversion rules.
- Volatile chat prompt section `"open_loops"` placed strictly in the volatile zone of `SECTION_ORDER` (next to `"persona_curiosity"`), emitting `[]` when no loop is due (preserving all 24 existing golden snapshots byte-for-byte).
- Soft, non-mandatory surfacing in `ProactiveDispatcher` / `llm_decider.py` (always respecting quiet hours, contact boundaries, and daily limits).
- Automatic lazy + periodic expiry and `turn_undo` rollback via `source_turn_id`.

### Explicit Non-Goals
- No player/admin CRUD UI in the initial cut unless explicitly requested in Q2.
- No bypass of proactive quiet hours, contact policy (`PF-16`), or daily send caps (open loops are caring conversation material, never forced `scheduled_promise` deliveries).
- **No extraction on `content_mode == "nsfw"` turns**: prevents NSFW turn topics from leaking into normal-mode chat prompts or frontier proactive/post-turn contexts (`docs/atlas/invariants.md` §A).
- No modification to existing production character records, chat history, schedules, or promises.
- No keyword-matching fallback rules in Python for semantic detection or resolution (`docs/atlas/invariants.md` §F).

---

## 3. Immutable-Data & Architecture Invariants

1. **Prompt Prefix Cache Boundary (`I-37 Phase B`)**:
   - `"open_loops"` MUST sit **below** `PREFIX_BOUNDARY_SECTION = "presence_frame"` inside `SECTION_ORDER` (adjacent to `"persona_curiosity"` at ~#140).
   - Never hoist open loops into `stable_prefix` (`system_prompt`).
2. **`CB0` Character Backup Registry Parity (`tests/unit/test_character_backup_registry.py`)**:
   - `conversation_open_loops` carries a `character_id` FK (`ON DELETE CASCADE`) and MUST be registered in `CHARACTER_BACKUP_TABLE_RULES` as `BackupClassification.CARRY` with a Pydantic backup record whose fields match `(table columns - excluded columns)` identically.
   - Check `consumer_policies.py` (`character_data_erasure.py` / reset policy if applicable) so deletion/backup lifecycle stays explicit and tested.
3. **`ClockPort` Injection (`docs/atlas/invariants.md` §E)**:
   - Every timestamp read (`created_at`, `updated_at`, `asked_at`, `closed_at`, due/expiry queries) in `domain/` and `application/` uses caller-supplied `now` / `ClockPort`, never `datetime.now(...)`.
4. **Content-Mode Safety Guard (`docs/atlas/invariants.md` §A)**:
   - Both `post_turn` open-loop extraction and writeback skip creation when `content_mode == "nsfw"`. Existing open-loop prompt lines must use born-safe phrasing only.
5. **Anti-Spam Hard Caps (Bounded Attention)**:
   - Maximum **5** active (`status IN ('open', 'asked')`) open loops per `(character_id, operator_id)`. When full, drop new low-urgency inserts rather than evicting silently or hoarding a backlog.
   - Maximum **2** due open loops surfaced into any single chat prompt or proactive context (oldest-due first).
   - **Ask-once semantics**: surfacing marks/tracks via `asked` status (`asked_at`, `asked_surface`) only when the character's reply actually asked about it (reported by `post_turn` or proactive decider consumption) — and any `asked` loop auto-expires **48 hours** after `asked_at` if unanswered, while un-asked `open` loops expire at `expires_at` (default `follow_up_after + 7 days`, clamped `<= now + 14 days`).

---

## 4. Schema & Domain Design (`conversation_open_loops`)

### Database Table (`alembic/versions/<new>_conversation_open_loops.py`)
Parent revision: repo head `p16c0n7act10063` *(see §6 for production `alembic_version` check before running)*.

| Column | Type | Nullable | Default / Constraint | Purpose |
|---|---|---|---|---|
| `id` | `String` / UUID str | NO | PK | Unique open-loop identifier |
| `character_id` | `String` | NO | FK `characters.id` (`ON DELETE CASCADE`) | Owning character |
| `operator_id` | `String` | NO | — | Target player (`operator`) |
| `conversation_id` | `String` | YES | — | Originating conversation ID (traceability) |
| `source_turn_id` | `String` | YES | — | Originating `TurnRecord.id` / user turn anchor for `turn_undo` rollback |
| `topic` | `String(80)` | NO | — | Short normalised label (e.g. `"外商公司面試"`, `"重感冒看醫生"`) |
| `context_note` | `String(280)` | NO | — | Concise neutral summary of what was pending + local date reference |
| `follow_up_after` | `DateTime(timezone=True)` | NO | UTC | Earliest wall-clock instant it makes sense to check in |
| `expires_at` | `DateTime(timezone=True)` | NO | UTC | Hard expiry deadline (`<= created_at + 14d`) |
| `status` | `String(24)` | NO | `"open"` | One of `open`, `asked`, `resolved`, `expired`, `dismissed` |
| `asked_at` | `DateTime(timezone=True)` | YES | `None` | Timestamp when character checked in (`asked`) |
| `asked_surface` | `String(24)` | YES | `None` | `"chat"` or `"proactive"` |
| `closed_at` | `DateTime(timezone=True)` | YES | `None` | When status entered `resolved` / `expired` / `dismissed` |
| `close_reason` | `String(120)` | YES | `None` | Optional short reason (e.g. `"player_shared_outcome"`, `"cancelled"`, `"ttl_expired"`) |
| `created_at` | `DateTime(timezone=True)` | NO | UTC | Creation time |
| `updated_at` | `DateTime(timezone=True)` | NO | UTC | Last state transition time |

**Indexes:**
- `ix_open_loops_due_lookup` on `(character_id, operator_id, status, follow_up_after)`
- `ix_open_loops_source_turn` on `(source_turn_id)` (fast undo cleanup)

### Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> open: post_turn extracts pending player event
    open --> asked: character asks once (post_turn / proactive)
    open --> resolved: player volunteers outcome unprompted
    open --> dismissed: event cancelled / hypothetical / irrelevant
    open --> expired: now >= expires_at (lazy / periodic GC)
    asked --> resolved: player answers / shares outcome
    asked --> dismissed: player deflects or tells character to drop it
    asked --> expired: now >= asked_at + 48h or now >= expires_at
```

### Deduplication & Update Semantics
- Before inserting a new `open` loop, `OpenLoopService` checks existing active (`open` / `asked`) loops for `(character_id, operator_id)` and rejects obvious same-topic duplicates (normalized topic equality / LLM update target matching via open-loop IDs shown in `post_turn` prompt).
- Because `post_turn` is shown the character's currently active (`open` / `asked`) loops (with short IDs, just like `open_promises` / `disclosure_candidates`), the *same single* `post_turn` LLM call handles:
  1. Extracting new pending events (`new_open_loops`);
  2. Marking an `open` loop as `asked` if the character's just-sent reply checked in on it;
  3. Closing `open` / `asked` loops (`resolved` / `dismissed`) when the player reported the outcome or cancelled the plan.
  Only validated IDs returned from the active set passed into that turn are acted on (preventing hallucinated IDs).

---

## 5. Affected Components & Integration Seams

1. **Domain & Contracts**:
   - `src/kokoro_link/domain/entities/open_loop.py` (`OpenLoop` frozen dataclass + validation + transition helpers).
   - `src/kokoro_link/contracts/open_loop.py` (`OpenLoopRepositoryPort`).
   - `src/kokoro_link/contracts/post_turn.py` (`OpenLoopCandidate`, `OpenLoopUpdate`, `PostTurnResult.new_open_loops`, `PostTurnResult.open_loop_updates`, `PostTurnProcessorPort.process(..., active_open_loops=...)`).
2. **Persistence, Migration & Backup (`CB0`)**:
   - `src/kokoro_link/infrastructure/persistence/models.py` (`ConversationOpenLoopRow` ORM model with `Base.metadata`).
   - `alembic/versions/<rev>_conversation_open_loops.py` (additive `op.create_table` + 2 indexes; full `downgrade()`).
   - `src/kokoro_link/infrastructure/persistence/sa_open_loop_repository.py` & `src/kokoro_link/infrastructure/repositories/in_memory_open_loops.py`.
   - `src/kokoro_link/application/dto/character_backup/registry.py` + backup record DTO (+ `character_data_erasure.py` if needed for reset).
3. **Application Service & Turn Lifecycle**:
   - `src/kokoro_link/application/services/open_loop_service.py`: due retrieval (with lazy expiry sweep first), active listing for `post_turn`, apply candidates/updates, proactive mark-asked, undo cleanup by `source_turn_id`, periodic GC expiry.
   - `src/kokoro_link/application/services/chat_service.py`: load due open loops for prompt assembly (`build_parts`), pass active open loops into `PostTurnProcessor.process`, apply `PostTurnResult` open-loop mutations (guarded when `content_mode == "nsfw"` and wired into `turn_undo` anchor cleanup).
   - `src/kokoro_link/application/services/turn_undo/`: register undo cleanup step removing loops created by the undone `source_turn_id` (`TurnUndoService`).
4. **Prompts (`post_turn`, `chat`, `proactive`)**:
   - `src/kokoro_link/data/prompts/post_turn/processor.txt` & `src/kokoro_link/infrastructure/post_turn/llm_processor.py`: conditional `${open_loop_section}` + JSON output fields `new_open_loops` / `open_loop_updates` (enforcing Phase 1 hypothetical/joke guard + absolute ISO `follow_up_after_iso` & `expires_at_iso`).
   - `src/kokoro_link/infrastructure/prompt/sections/order.py`, `context.py`, `dialogue.py` (or dedicated `open_loops.py`): add `"open_loops"` to `SECTION_ORDER` right after `"persona_curiosity"` inside volatile zone; renders soft, non-pushy context lines only when due loops exist (`[]` otherwise).
   - `src/kokoro_link/application/services/proactive_dispatcher.py` & `src/kokoro_link/infrastructure/proactive/llm_decider.py` (subject to **Q1**): optionally surface up to 1–2 due open loops as soft proactive topic material alongside `active_goals` / `persona_curiosity_plan`, marking `status="asked"` (`asked_surface="proactive"`) upon actual send.
5. **DI & Tick Expiry**:
   - `src/kokoro_link/bootstrap/container.py`: wire `OpenLoopRepository` + `OpenLoopService` across `ChatService`, `TurnUndoService`, `ProactiveDispatcher` (if included in Q1), and `CharacterTickExecutor` / background maintenance expiry.

---

## 6. Migration & Production Rollout Safety Plan

> [!WARNING]
> **Production Alembic Boundary Check Required Before Deployment!**
> Repository Alembic head is currently `p16c0n7act10063` (including PF-16 `p16c0n7act10062` & `p16c0n7act10063`), and `FORK_DELTA.md` notes earlier un-deployed migration items in working tree / branch history.

Before executing ANY production migration or deployment:
1. Read `C:\Users\high_\Documents\ChatGPT\ai_livelife\deployment\ovh-yuralume\PLAN.md` (`OVHcloud` runbook).
2. Run read-only inspection on the OVH host (`postgresql` container) to check exact current live `alembic_version` and schema state.
3. Obtain **explicit user confirmation** at the point of migration action after showing the exact pending revision chain (`<live_head> -> ... -> <new_open_loops_rev>`).
4. Create and verify a PostgreSQL custom-format dump (`pg_dump -Fc`) in `C:\Entertainment\yuralume\backups` and snapshot current Coolify compose before applying `alembic upgrade head` once cleanly (never concurrently from local and cloud).

---

## 7. Verification Plan

1. **Domain & Service Unit Tests**:
   - `OpenLoop` invariants (empty topic, invalid status, clamping `expires_at <= 14d`).
   - `OpenLoopService`: cap of 5 active loops, same-topic dedup, lazy expiry (`open` past `expires_at`, `asked` past 48h), due query ordering (`follow_up_after <= now`), ask-once status transition (`open -> asked`), validated ID intersection on updates, `content_mode == "nsfw"` skip guard.
2. **Backup Registry Gate (`CB0`)**:
   - `tests/unit/test_character_backup_registry.py` passes with 0 unregistered tables and exact DTO-to-column match for `conversation_open_loops`.
3. **Migration Roundtrip Test**:
   - Isolated SQLite / Alembic upgrade (`p16c0n7act10063 -> <new_head>`) -> downgrade (`<new_head> -> p16c0n7act10063`) -> re-upgrade roundtrip passes cleanly and preserves existing tables.
4. **`post_turn` & Prompt Golden Integrity**:
   - `LLMPosTurnProcessor` parses `new_open_loops` and `open_loop_updates`, omits active list prompt block when empty, and respects hypothetical-discussion exclusions (`B1`).
   - `tests/unit/prompt_golden/` passes **without altering any of the 24 existing golden snapshots** (when `due_open_loops == ()`).
   - `PromptParts` placement test asserts `"open_loops"` renders strictly inside `volatile_turn` (never `stable_prefix`).
5. **`turn_undo` & Proactive Integration**:
   - Undoing a turn deletes open loops whose `source_turn_id` matches the undone turn.
   - `ProactiveDispatcher` / `llm_decider` (if Q1 includes proactive) treats due loops as optional soft material (never bypasses quiet hours/daily cap) and marks `asked` only when actually sent.
6. **Repository Checkers**:
   - `scripts/atlas_check.py` (0 errors) and `scripts/fork_delta_check.py` (OK).

---

## 8. Open Questions for Owner Confirmation

1. **Q1 — Proactive 觸達範圍（僅聊天順便提 vs. 聊天＋主動訊息）**：
   - **Option 1 (Recommended)**: **聊天 (`chat`) ＋ 主動訊息 (`proactive`) 雙入口都接入**。主動訊息只把它當「今天若本來就要傳訊息的話題靈感（遵守安靜時段與每日上限，絕不硬發）」，角色會在隔天適當空檔自然關心一次；沒觸發時也在下次開聊自然問起，問過即標記 `asked`（不會重複問）。
   - **Option 2**: 僅在玩家主動開口聊天（`chat` prompt）時注入，主動訊息暫不讀取。
2. **Q2 — 是否需要前端檢視介面**：
   - **Option 1 (Recommended)**: **先不加玩家/後台 UI**（純背景機制，`post_turn` 自動記、問一次自動結案／過期，可從既有的 diagnostic export 或 API 觀察），避免多開前端工程與介面干擾；等試玩穩定後若需要看「角色目前記掛哪些事」再補卡片。
   - **Option 2**: 同步在角色資訊／狀態面板新增只讀顯示目前進行中的開放話題。
3. **Q3 — 多久可問 & 最多留幾天（預設參數）**：
   - **Option 1 (Recommended)**: 預設每組 `(角色, 玩家)` 最多同時保留 **5 個**進行中開放話題、單輪 prompt 最多帶入 **2 個**到期項目；若當事沒提具體時間，預設 `follow_up_after = +18 小時`、到期後保留窗口 `+7 天`（上限 14 天），問過一次後若 **48 小時**內沒接到回應自動過期結案（寧可少問不煩人）。
   - **Option 2**: 希望更積極／更少打擾的參數調整（請告知理想上限）。

---

## 9. Deployment Status & Ordered Implementation Checklist

**Deployment Status:** **Implemented locally & ready for owner-confirmed production rollout (`a2o9p3n10064`, parent `p16c0n7act10063`).** Live `UPDATE_PROGRESS_LOG.md` confirms production PostgreSQL applied `p16c0n7act10063` on 2026-11-29 (`a57babe`), and live `ae7d601` introduced zero migrations; direct Windows SSH verification hit `ovh_deploy_ed25519` ACL `bad permissions` (`Toto\CodexSandboxOnline:(M)`) so live `alembic_version` must be re-checked on the host immediately before running backup + `alembic upgrade head`.

- [x] 1. Owner reviews `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md` and resolves Q1, Q2, Q3 (all Option 1 approved 2026-12-13).
- [x] 2. Check Alembic head chain & live baseline (`p16c0n7act10063` logged live in `UPDATE_PROGRESS_LOG.md`; re-verify `alembic_version` during owner-confirmed backup/migration window since Windows SSH hit deploy-key ACL).
- [x] 3. Implement `OpenLoop` entity, `OpenLoopRepositoryPort`, ORM row, additive Alembic migration (`a2o9p3n10064_conversation_open_loops.py`), SA/InMemory repos, and `CB0` `BackupTableRule` + DTO.
- [x] 4. Implement `OpenLoopService`, `post_turn` schema/prompt integration, and `turn_undo` step (`OpenLoopDeleteStep`).
- [x] 5. Wire volatile `"open_loops"` prompt section + `ChatService` + `ProactiveDispatcher` / `LLMProactiveDecider` + `bootstrap/container.py`.
- [x] 6. Add comprehensive unit + SQLite migration roundtrip + `CB0` + golden tests (`test_open_loop_tracking.py`); run `atlas_check.py` and `fork_delta_check.py`.
- [ ] 7. Scoped commit, push, GHCR build, **owner-confirmed DB backup + `alembic upgrade head`**, Coolify deploy, and production verification.
