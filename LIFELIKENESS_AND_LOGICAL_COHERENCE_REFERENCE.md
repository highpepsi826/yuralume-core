# Lifelikeness, Companionship, and Logical Coherence Optimization Plan (I-35)

**Status:** **Phase 1 (`e095082`) and Phase 2A (`ae7d601`, `I-42` + `E1` + `C2` + `D1` + `D2` + `B3` + `E2`, zero migration) deployed and verified live on 2026-12-13** — Phase 2B (`A2` persistence migration) deferred for later review.

**Backlog:** `IDEAS_BACKLOG.md` `I-35` (overlaps/coordinates with `I-18`, `I-23`, `I-26`, and `I-09` follow-up #7)

---

## 1. Problem Statement

Yuralume already suppresses generic "AI-isms" effectively through layered prompt structure (`instructions_footer_style.txt`, LINE/IG DM style in `sections/dialogue.py`, per-turn `register_profile`, anti-repetition framing, and `novelty_gate`). However, immersion still breaks on **logical coherence and lived-in continuity**:

1. **Short verbatim memory in active chat**: nuances, jokes, and specific details from a few turns ago soften quickly once compressed.
2. **Cross-source contradictions**: chat history, daily schedule, live weather, open promises, and memories are generated/loaded independently and can contradict each other in the same afternoon, or promote casual hypotheticals into stored facts (`I-26`).
3. **Flat time & holiday rhythm**: calendar facts exist in the prompt, yet characters rarely show natural pre-holiday anticipation or post-event reflection, and sometimes still miss weekday/upcoming holiday cues (`I-18`).
4. **Static news & weather injection**: raw weather/news lines are either ignored or recited like a weather/news anchor instead of filtered through the character's personality and interests.
5. **Over-accommodating / daily-reset feel**: characters can still feel too eager to answer every point symmetrically or reset emotionally across days (`I-23`).

---

## 2. Verified Current Baseline (Facts live in Atlas)

All structural facts below are recorded in `docs/atlas/flows/chat-turn.md` (verified at `fdd5630`, 2026-12-04) and `docs/atlas/invariants.md`:

- **Dialogue window**: `chat_service.py::_RECENT_MESSAGE_LIMIT = 8`; verbatim raw tail width is `dialogue_checkpoint/window.py::PROMPT_RAW_TAIL_MESSAGES = 3` (shared across prompt reader, checkpoint updater, and turn-undo guard).
- **World context plumbing already exists in chat**:
  - `calendar` (`ChatService._describe_calendar`) and `weather` (`ChatService._describe_weather`, Open-Meteo) are injected in the per-turn logistics zone (`order.py::SECTION_ORDER`, between `timing` and `schedule`), fail-soft to empty.
  - `world_event_context` (up to 3 unclaimed seeds) and `world_event_recall` (up to 3 already-mentioned events within 3 days) are injected right after `weather`, **gated by `character.world_awareness_enabled`**.
  - `character_life_context.py` builds a separate copy of ambient/news context for proactive/encounter paths.
- **Window-sizing safety invariant** (verified during this review; now recorded in `docs/atlas/flows/chat-turn.md`): `MINIMUM_DIALOGUE_WINDOW_MESSAGES == chat_service.py::_RECENT_MESSAGE_LIMIT`, and that floor must be `> PROMPT_RAW_TAIL_MESSAGES + WINDOW_PRESSURE_SAFETY_MARGIN` (`window.py::WINDOW_PRESSURE_SAFETY_MARGIN = 3`). This is test-enforced (`tests/unit/test_dialogue_checkpoint_settings.py::test_the_floor_is_pinned_to_the_constants_it_is_derived_from`), so **A1 cannot raise `PROMPT_RAW_TAIL_MESSAGES` in isolation** — `_RECENT_MESSAGE_LIMIT` must move in lockstep, at least `new_raw_tail + 4`. This directly answers Open Question 3 below.
- **`world_awareness_enabled` creation-time default** (verified during this review; now recorded in `docs/atlas/flows/chat-turn.md`): the DTO field defaults to `None` ("let the service decide"), resolved by `domain/value_objects/world_frame.py::default_world_awareness_enabled(frame)` — `modern`/`any` world frames default **on**, `fantasy`/`school`/`custom`/unrecognized default **off**; an explicit value at creation (including explicit `false`) always wins. So D1's premise ("news is injected for every character") only holds for modern-frame characters whose owner never overrode the default — this directly answers Open Question 4 below.
- **Hard invariants to preserve** (`docs/atlas/invariants.md`):
  - Calendar and weather ports return **facts only** — they must not tell the LLM what conclusion to draw (`contracts/calendar_context.py`).
  - `order.py::SECTION_ORDER` maintains a strict **cacheable prefix vs. per-turn volatile zone** boundary; volatile data must not be hoisted above `presence_frame`.
  - LLM-first rail: no brittle keyword-matching hacks to fake semantic understanding.

---

## 3. Agreed Scope & Explicit Non-Goals

### In Scope (Modular — owner may approve a subset)
- Context-window tuning and lightweight **open-loop (unfinished topic)** continuity.
- Separating **confirmed facts vs. hypotheticals** in `post_turn` and enforcing cross-source consistency across schedule, weather, and recent chat decisions.
- Auditing and upgrading **holiday / weekday / pre-event anticipation** (`I-18`).
- **Character-filtered news & salient-weather** presentation so world context feels organic rather than recited.
- Prompt-level **asymmetric initiative & cross-day emotional carry-over** (`I-23` overlap).

### Explicit Non-Goals
- No new paid external news/weather APIs unless explicitly approved later.
- No rewriting `ChatService` or breaking existing `dialogue_checkpoint` / `turn_undo` contracts.
- No modifying existing production character records, chat history, schedules, or promises.
- No adding keyword-triggered special cases in Python code.

### Immutable-Data & Hard-Rule Boundaries (from `docs/atlas/invariants.md`)

Every workstream below must stay inside these; a workstream that cannot is out of scope for Phase 1, not a license to break the rule:

- **Fact-only ports (§G, CONVENTION)**: `contracts/calendar_context.py` and the weather/world-event ports return facts only — never a conclusion for the LLM to adopt verbatim. D2's "salience framing" and C2's "anticipation cadence" must stay in *prompt guidance* telling the LLM how to use the facts, not in the port computing a pre-chewed verdict.
- **`SECTION_ORDER` cache-prefix boundary (§already verified in `flows/chat-turn.md`, HARD by convention)**: `calendar`/`weather`/`world_event_*` already sit in the per-turn volatile zone (after `timing`, before `schedule`); no workstream may hoist new volatile content above `presence_frame`, and no workstream may add a new field to the cacheable prefix that varies per turn.
- **Dialogue-window floor coupling (§E / newly added, HARD, test-enforced)**: see the Window-sizing safety invariant above — A1 must keep `_RECENT_MESSAGE_LIMIT > PROMPT_RAW_TAIL_MESSAGES + 3` or `test_the_floor_is_pinned_to_the_constants_it_is_derived_from` fails before anything else does.
- **No `datetime.now()` in `application/`/`domain/`** (§E, nominally HARD, actually **BROKEN** — `check_clock_guard.py` already fails on 61 pre-existing files and is not wired into CI). Any new code this plan adds (open-loop expiry timers in A2, holiday lookahead in C2, idle/drift carry-over in E2) must still go through `ClockPort` — do not use the existing breakage as cover for a new violation.
- **`content_mode` / `safe_summary` tolerance rules (§A, HARD)**: out of this plan's surface area (no workstream touches NSFW routing), called out only so a future reader confirms it was considered, not silently crossed.
- **No production character/chat/schedule/promise data edits** (restates the Non-Goal above as a hard boundary, not just a preference): Phase 1 is source + prompt + golden files only; nothing in `src/` here writes a migration or a backfill.

---

## 4. Proposed Workstreams (For Claude / Codex / Owner Discussion)

### Workstream A — Verbatim Window & Open-Loop Continuity
- **A1. Window sizing audit**: Measure actual token/cache impact of raising `_RECENT_MESSAGE_LIMIT` (e.g., 8 → 16–20) and `PROMPT_RAW_TAIL_MESSAGES` (e.g., 3 → 6–8, keeping reader / updater / undo-guard in lockstep). *(Implemented 2026-12-13: raised `_RECENT_MESSAGE_LIMIT` 8 → 16, `MINIMUM_DIALOGUE_WINDOW_MESSAGES` 8 → 16, and `PROMPT_RAW_TAIL_MESSAGES` 3 → 6 (~3 complete player/character exchanges). Measured on representative zh-TW message sample (44 est. tokens/msg): raw tail delta is +132 tokens/turn (132 → 264) and un-checkpointed window is 352 → 704 tokens; paired with I-37 Phase B prefix caching, golden `stable_prefix` shares stand at `64.4%` (`minimal`), `56.5%` (`schedule_and_world`), `71.7%` (`tools_and_outcomes`), and `44.3%`–`47.9%` (`full_material` / `material_digest_hit`).)*
- **A2. Lightweight Open-Loop tracking**: Extend `post_turn` (or reuse memory/curiosity metadata rather than inventing a heavy new table) to capture short-lived **open loops** — things the player mentioned that have an upcoming outcome (e.g., tomorrow's interview, catching a cold, weekend plan) with an expiry window, so either chat or proactive messaging can naturally ask "how did that go?" once, then close it.

  **Storage-shape comparison (Phase 2 reference material only — not decided, not in scope for Phase 1; recorded here per Open Question 2 so Phase 2 does not re-derive it):**

  | Option | What it reuses | Fit | Cost |
  |---|---|---|---|
  | New dedicated small table | Nothing — new entity + repository | Cleanest semantic fit: the table exists only for "player mentioned something with a pending outcome," no borrowed meaning to misread later | Full character-data-table lifecycle, verified against this project's own `CB0` registry (`character_backup/registry.py`): new domain entity + repository + Alembic migration + a mandatory `BackupTableRule` registration in `consumer_policies.py` (classification `CARRY`, delete policy typically `PURGE` — "the character's own data, gone when the character is") + the `test_character_backup_registry.py` pin test (fails red the moment a new character-referencing table lands unregistered) + a periodic GC/expiry job, the same shape `persona_curiosity_attempts` already has. Not a light lift, but every piece of it is mechanical and precedented. |
  | Reuse `persona_curiosity.py`'s ledger | Its `planned/asked/answered/ignored/deflected/expired` status machine | Shape matches (ask → wait → resolve-or-expire), but semantics don't: that ledger exists for the character to learn *facts about the player* (`target_layer`, `target_topic`, `question_intent`); A2 is tracking *player-stated events with a pending outcome*. Stretching `target_topic` to mean "the open loop's subject" creates one column doing two jobs that a future reader has to re-disambiguate from the surrounding code, not the schema. | Zero new migration — but the ambiguity compounds every time either feature is touched again. |
  | Reuse `pending_follow_up.py` | Its `scheduled_for` release-queue shape | Weakest fit of the three: that entity exists to hold a *deferred reply* while the character is busy — it solves reply latency, not topic continuity. Nothing about "the player already got a reply; we're tracking whether to ask about it later" maps onto `brief_reply`/`defer_reason`/`activity_id`. | Zero new migration, but borrowing it would require bending its invariants (`docs/atlas/invariants.md` §D: `delivery_slot_key` is a dedup key, "not to be treated as a commitment itself") around a use case they weren't written for. |
  | Reuse `MemoryItem` (`domain/entities/memory_item.py`) | The existing `CARRY`-classified `memory_items` table | Already has `kind`/`salience`/`tags`/`audience`/`player_knowledge` — but **no expiry timestamp field at all**, so "close this loop after N days" still needs a new column, i.e. still a migration. Mixing "things the character remembers" with "things pending a timed check-in" in one table reintroduces the same two-different-lifecycles problem as the `persona_curiosity` option. | Not actually zero-migration once the expiry field is added, and inherits the semantic-mixing risk. |

  **Leaning (not a decision)**: the new-table option is the only one of the four that doesn't create a semantic-mixing debt for a future reader, even though it's the most mechanical work up front. Final call is explicitly deferred to Phase 2, after Phase 1 ships and playtesting shows how often "open loops" actually come up in practice — scoping persistence before that data exists risks over- or under-building it.

### Workstream B — Fact vs. Hypothetical Separation & Cross-Source Coherence (`I-26`)
- **B1. Epistemic framing in `post_turn`**: Explicitly instruct `post_turn/processor.txt` to distinguish *confirmed fact/plan* vs *hypothetical/joking/brainstorming*, preventing hypotheticals from entering high-salience memories, schedules, or promises.
- **B2. Explicit conflict-resolution hierarchy in chat prompt**: Document a single clear precedence order in the logistics/dialogue prompt when signals conflict:
  `latest explicit chat decision > live weather / physical reality > scheduled plan > older memory / story beat`. *(Coordinated with I-37 Phase B on 2026-12-13: placed `事實衝突優先序` and `假設與玩笑區分` inside `sections/identity.py::_CORE_PRINCIPLES_LINES` in the cached `system_prompt` prefix so zero uncached per-turn tokens are added, and softened `sections/schedule.py::_render_schedule_block`'s non-yielding header from "唯一真實來源…一律以本段為準" to defer to `事實衝突優先序`.)*
- **B3. Weather–schedule alignment check**: Verify whether `schedule_weather_drift` already catches outdoor plans when weather shifts abruptly, and surface any drift note cleanly into chat so the character acknowledges "it started pouring so I changed plans" instead of ignoring rain.

### Workstream C — Three-Phase Time & Holiday Awareness (`I-18`)
- **C1. Diagnose `I-18` first — done, 2026-12-04, by Claude; corrected same day**: Read the full pipeline (`ScheduleService.describe_calendar` → `_calendar_context_port.describe` → `build_calendar_facts`). **Finding: the mechanism is already comprehensive and correctly wired, contrary to I-18's original premise.** `build_calendar_facts` already produces weekday label, holiday name, consecutive-run detection ("連假第 N 天"/"連假最後一天", capped at 10 days), a 14-day forward *and* backward holiday lookahead/lookback, and a season label — and `sections/schedule.py::_render_calendar_block` splices the full block into the prompt verbatim, not truncated. Region resolution already uses each character's own operator (`country_code`, confirmed `HK` for both of the owner's production operator profiles). **The toggle has a working admin UI and hot-reloads** — `SiteSettingsAdminPage.vue`'s "啟用行事曆" checkbox PUTs to `/api/v1/admin/app-settings/calendar`, persisted under DB key `site.calendar`, and `ReloadableCalendarProvider` rebuilds the adapter on every settings change without a restart (first pass of this review missed both the admin page — it searched the wrong Vue file — and the correct DB key, and wrongly concluded there was no admin UI or hot-reload; corrected after the owner pointed out the toggle exists). **Re-verified production state**: `site.calendar` = `{"enabled":true,"region":"HK"}` (saved 2026-08-09) — the feature is on, region matches both operators. **Conclusion: C1 is fully closed.** The mechanism is correct, the toggle exists and is on, region is right. If I-18's original symptom is still occurring, it is not caused by the calendar feature being off or misconfigured — the cause, if the symptom still holds at all, is elsewhere (another part of prompt assembly, or the symptom report itself predates a fix). Also surfaced: `FEATURE_MANUAL.md` §4.4 already documents this as a live feature while its own known-issues list (item 7) still calls `I-18` unresolved — that known-issues line is now confirmed stale and should be corrected (not done in this pass; flagged for whoever next touches that file).
- **C2. Pre / During / Post holiday cadence**: While keeping the calendar port fact-only, ensure the calendar fact block includes upcoming holidays within e.g. 3–7 days (and just-passed major holidays within 1–2 days) with weekday + relative day count, so prompt guidance can naturally support anticipation and follow-up without scripting lines. *(Narrowed by the C1 finding above: the fact layer already has a 14-day lookahead/lookback and run detection — C2's actual remaining work is prompt-guidance wording (telling the LLM how to use what's already there for anticipation/follow-up), not fact-layer plumbing.)*

### Workstream D — Character-Filtered News & Salient Weather
- **D1. Relevance filter for `world_event_context`**: Instead of injecting 3 generic headlines into every turn for every character, check how `event_seed_dispenser` currently scores/selects seeds per character, and tighten persona/interest matching so only 1–2 genuinely character-fitting topics enter the prompt.
- **D2. Weather salience framing**: Keep weather facts factual, but guide chat/proactive prompts to mention weather only when it is **notable** (rain/storm/extreme temp/sudden shift) or **affects the current/planned activity** — never generic weather-anchor small talk.
- **D3. Shared ambient snapshot (optional refactor)**: Check if `chat_service.py` and `character_life_context.py` drift in how they present weather/calendar/news, and unify formatting if inconsistencies are found.
- **D4 (owner's addition, 2026-12-04; tracked as `I-36`, not yet designed/approved)**: Today's gating is uneven — `world_awareness_enabled` already blocks world-event/news injection per character (`_load_world_event_context`/`_load_world_event_recall` both check it), but `_describe_calendar`/`_describe_weather` take **no character parameter at all** and fire unconditionally, so a fantasy/isekai character currently still gets told it's raining on Earth or that it's a public holiday. D4 extends per-character gating to cover calendar/weather too, closing that gap. Open design choice: reuse the existing `world_awareness_enabled` flag (cheap — no migration, just thread `character` into the two call sites and check the flag, mirroring the world-event methods) vs. a second dedicated flag (lets news and weather/calendar be toggled independently, at the cost of a migration + UI field). No `SECTION_ORDER`/cache-prefix conflict either way — both blocks already live in the per-turn volatile zone.

### Workstream E — De-AI-ness & Cross-Day Emotional Carry-Over (`I-23` overlap)
- **E1. Asymmetric initiative & independent stance**: Refine `instructions_footer_style.txt` so characters occasionally lead with their own minor tangent, hold a mild contrary opinion consistent with their personality, and avoid feeling like an always-agreeable mirror.
- **E2. Cross-day emotional carry-over**: Verify how `residue` (24h window) and `idle_drift` interact across overnight gaps so yesterday's warmth or tension leaves natural carry-over instead of resetting to neutral every morning.

---

## 5. Open Questions for Review (Owner / Claude / Codex)

1. **Priority order**: Which 1–2 workstreams address the sharpest current immersion breaks in real chats? (Recommended first batch: **A1 + B1/B2 + C1** — all zero-migration, high leverage, low risk.)
2. **Open-loop storage (A2)**: Should open loops reuse existing memory tags / `persona_curiosity` / `pending_follow_up`, or do they justify a small dedicated table/field? (Claude/Codex: weigh against existing `memory` & `goal` complexity.)
3. **Raw tail width (A1) — geometry resolved, token budget still open**: the coupling is now exact (see the Window-sizing safety invariant in §2): `_RECENT_MESSAGE_LIMIT` must stay `> PROMPT_RAW_TAIL_MESSAGES + 3`, test-enforced. So raising the raw tail to `6` requires `_RECENT_MESSAGE_LIMIT ≥ 10` at minimum (the plan's proposed `16–20` clears this with margin — no conflict). What is **still** open and not derivable from source: whether a 16–20 message window plus a 6–8 message verbatim tail stays inside acceptable per-turn token cost on both Flash and Pro at the owner's typical message length — that needs a measured token-count sample, not a code read.
4. **World awareness gate (D1) — fully resolved (read-only production check, 2026-12-04, by Claude)**: `character.world_awareness_enabled` is not a global switch (see §2); it defaults per `world_frame` at creation time. A read-only query against the hosted PostgreSQL (`SELECT world_frame, world_awareness_enabled, count(*) FROM characters GROUP BY 1,2`, run inside a `BEGIN TRANSACTION READ ONLY` block per `AGENTS.md` §Read-only Production Investigation Access — no writes, no env/secret dump) shows the owner has **2 characters total, both `world_frame = modern`: one with `world_awareness_enabled = true`, one explicitly `= false`** (an explicit override, since `modern` defaults `true`). So D1's prompt-side relevance filtering helps exactly one of the two characters today; the other opted out of world-event injection entirely and D1 will have nothing to filter for it unless that character's flag is also flipped on — a separate decision, not implied by approving D1.
5. **Scope split — resolved, 2026-12-04**: owner approved folding `I-18` (holidays/weekday, → C1/C2) and `I-26` (hypotheticals, → B1/B2) into this rollout rather than separate PRs, specifically because they share source files with Phase 1 (`post_turn/processor.txt`, `describe_calendar`) and `AGENTS.md` already forbids concurrent edits to the same files across Claude/Codex/Antigravity — see §10 item 4 for the full reasoning. `IDEAS_BACKLOG.md` updated accordingly.

---

## 6. Affected Components, Migration & Compatibility Plan

- **Primary layers**:
  - `src/kokoro_link/application/services/` (`chat_service.py`, `dialogue_checkpoint/window.py`, `schedule_service.py`, `character_life_context.py`, `event_seed_dispenser`)
  - `src/kokoro_link/infrastructure/prompt/` (`sections/dialogue.py`, `sections/schedule.py`)
  - `src/kokoro_link/data/prompts/` (`chat/instructions_footer_style.txt`, `post_turn/processor.txt`)
- **Migration plan**:
  - **Phase 1 (A1, B1–B3, C1–C2, D1–D2, E1–E2)**: Zero DB migration; source + prompt + golden updates only.
  - **Phase 2 (A2 open loops, if dedicated persistence is chosen)**: Separate migration approval boundary per `AGENTS.md`.
- **Compatibility**:
  - Preserve `SECTION_ORDER` cache prefix boundary (`presence_frame` and below).
  - Preserve `PROMPT_RAW_TAIL_MESSAGES` single-source-of-truth contract across prompt, updater, and undo guard.

---

## 7. Verification Plan (Once Approved)

Concrete test cases per workstream, naming the existing suites each change must keep green and the new cases each change must add:

- **A1 (window sizing)**:
  - Keep green: `tests/unit/test_dialogue_checkpoint_settings.py::test_the_floor_is_pinned_to_the_constants_it_is_derived_from` (fails immediately if the new constants violate the margin), `tests/unit/dialogue_checkpoint/test_prepare_prompt_dialogue_context.py` (parametrized off the constants, not hardcoded numbers — should not need edits, only re-running).
  - New: a token-count sample over a representative conversation at the new window/tail size (manual or scripted, not a pytest case — see Open Question 3).
- **A2 (open-loop tracking)**:
  - New: unit tests for whichever storage is chosen (existing `memory`/`persona_curiosity` tag, or a new field) covering creation, one natural "how did that go?" surfacing, and expiry/close — mirror the shape of `tests/unit/*idle_drift*` for the expiry-window pattern.
- **B1–B3 (fact vs. hypothetical, conflict hierarchy, weather drift)**:
  - Keep green / extend: `post_turn_processor` unit tests for the new epistemic-framing instruction; a golden-prompt diff for `post_turn/processor.txt`.
  - New: a case where a hypothetical ("if it doesn't rain tomorrow we could...") is NOT promoted to a stored fact/promise/schedule row by `post_turn`.
  - New: a case verifying the `schedule_weather_drift` light observer (`change-map.md` — confirmed existing) actually surfaces a drift note into chat when weather and an outdoor plan conflict, not just logs it silently.
- **C1–C2 (holiday/weekday)**:
  - New: unit tests for `ScheduleService.describe_calendar` covering weekday formatting, holiday lookahead (3–7 days) and just-passed (1–2 days), and the empty-string fail-soft path, across at least one non-UTC operator timezone.
- **D1–D3 (news/weather filtering)**:
  - New: a case where `event_seed_dispenser` scoring now rejects a generic headline that doesn't match `character.world_topics`/persona interests, keeping only 1–2 seeds.
  - Keep green: `tests/unit/test_chat_world_event_recall.py`.
  - New (if D3's shared-snapshot refactor proceeds): a test asserting `chat_service.py` and `character_life_context.py` render identical ambient text from the same inputs.
- **E1–E2 (initiative, emotional carry-over)**:
  - Golden-prompt diff for `instructions_footer_style.txt` (E1).
  - Keep green: `tests/unit/test_chat_idle_drift.py`; new case for E2 verifying `residue` (24h window) is still legible to the prompt after an overnight gap handled by `_maybe_apply_idle_drift`.

Plus, for every Phase 1 change regardless of workstream:

- Golden prompt diff review confirming zero unintended drift outside the targeted section (the cacheable-prefix boundary in particular — see Immutable-Data Rules above).
- Diagnostic export comparison before/after on real conversations (fewer contradictions, better recall of 5–8 turns ago, natural time/weather references) — opt-in per `AGENTS.md` §Diagnostics are opt-in; no prompt/message content goes into `UPDATE_PROGRESS_LOG.md`.
- `make atlas-check` and `make fork-delta-check` clean.

---

## 8. Deployment Status

Phase 1 (`A1 + B1/B2 + C1`, including `I-18`/`I-26`) deployed and verified live on 2026-12-13 (`e095082`, GitHub Actions run `49002275139`, GHCR digest `sha256:796f7d7c94e2be8e11f121d055a607a2321b0143ee2c2fb649cff8e46661e8e7`, compose backup `C:\Entertainment\yuralume\backups\coolify-compose-pre-e095082.yml`; 6/6 Coolify services `running:healthy`, `/health` 3× 200 `ok`). Phase 2/3 deferred pending owner playtest.

---

## 9. Ordered Implementation Checklist (Phase 1 Completed; Phase 2 Deferred)

- [x] 1. Owner + Claude/Codex review of Sections 4 & 5; lock Phase 1 scope. *(Done 2026-12-04 — owner approved A1 + B1/B2 + C1, with `I-18`/`I-26` folded in.)*
- [x] 2. Run read-only code audit for `C1` (`describe_calendar`), `D1` (`event_seed_dispenser`), and `A1` (`window.py` + `turn_undo` coupling); record any new facts in `docs/atlas/`. *(C1 fully closed 2026-12-04 — see workstream C above and `docs/atlas/flows/chat-turn.md`; mechanism, admin toggle, and hot-reload all confirmed correct and currently enabled in production (`site.calendar={"enabled":true,"region":"HK"}`). A1's floor-coupling invariant and D1's `world_awareness_enabled` default are also in the atlas. Still unaudited: `event_seed_dispenser`'s current scoring logic — needed before starting D1 implementation, not before Phase 1.)*
- [x] 3. Implement approved Phase 1 items (`A1` constants 16/6/16, `B1` `post_turn/processor.txt` fact-vs-hypothetical rails, `B2` cached-prefix `事實衝突優先序` + `假設與玩笑區分` + softened `schedule.py` header, `C1` stale manual cleanup).
- [x] 4. Update golden prompts, unit tests (`test_i35_phase1_coherence.py`, `test_dialogue_checkpoint_settings.py`, `test_merge_concurrency.py`, `test_chat_service.py`), `docs/atlas/`, `FORK_DELTA.md` (`F-25`), and `FEATURE_MANUAL.md` (`I-18` known-issue #7 removed).
- [x] 5. Deploy Phase 1 (Stage 3 `e095082`, app-only, no migration, verified live) and playtest before deciding on Phase 2 (`A2` persistence / `B3` / `C2` / `D1–D3` / `E1–E2`).

---

## 10. Claude Review Notes (2026-12-04)

**Overall**: the design is sound and already follows the house conventions well — it correctly separates fact-only ports from prompt-side guidance, respects the `SECTION_ORDER` cache boundary, and scopes Phase 1 to zero-migration changes. Antigravity's baseline-verification claims in §2 all checked out against `docs/atlas/flows/chat-turn.md` and source; nothing there needed correction, only extension (see the two new bullets in §2 and the atlas edits below).

**What this review added**:
- Resolved the exact geometry behind Open Question 3 (A1's window/tail coupling is a test-enforced invariant, not a free parameter) — §2, §5.
- Resolved the mechanism behind Open Question 4 (`world_awareness_enabled` is a per-character, frame-dependent default, not a global flag) — §2, §5 — and then fully closed it with a read-only production query: both of the owner's characters are `modern` frame, one has the flag on, one explicitly off.
- Added an explicit **Immutable-Data & Hard-Rule Boundaries** subsection (§3) — the template calls for this as its own field, and it was previously folded into Non-Goals only.
- Turned §7 from a one-line-per-layer list into concrete per-workstream test cases naming real existing suites (`test_dialogue_checkpoint_settings.py`, `test_chat_idle_drift.py`, `test_chat_world_event_recall.py`, …) plus the specific new cases each workstream needs.
- Recorded both newly-verified facts in `docs/atlas/flows/chat-turn.md` (see end-of-turn atlas report) so a future session does not have to re-derive them from source.

**Risks / things to flag to the owner before locking scope**:
1. **D3's "shared ambient snapshot" is a real architecture debt item, not just a nice-to-have.** `chat_service.py` and `character_life_context.py` already independently format calendar/weather/world-event text (confirmed in `flows/chat-turn.md`); D1/D2's prompt-guidance changes would need to land in *both* places unless D3 is pulled forward, or the two paths will drift again immediately.
2. **A2 (open-loop persistence) is scoped as "Phase 2" but §4 already asks Claude/Codex to weigh it against `memory`/`goal`/`persona_curiosity` complexity in Open Question 2.** That's a real design decision (schema shape), not a code-audit task — recommend treating A2 as its own follow-up design note once Phase 1 ships, rather than trying to pre-decide its storage shape now.
3. **E1 ("occasionally lead with their own minor tangent / mild contrary opinion") is the hardest item in this plan to verify mechanically.** Everything else in Phase 1 has a concrete before/after code path to test; E1 is a prompt-persuasion change whose success criterion is subjective. Recommend treating it as a playtest-only item (owner's own read of transcripts) rather than holding it to the same "verification plan" bar as A–D.
4. **Overlap bookkeeping — resolved, 2026-12-04**: owner approved folding `I-18`/`I-26` into this rollout (Open Question 5). This was not a mere convenience call: `AGENTS.md` §Claude-specific already forbids Claude/Codex/Antigravity editing the same files concurrently, and B1/I-26 and C1/I-18 land in the *exact same files* this plan already touches (`post_turn/processor.txt`, `describe_calendar`) — an "independent" I-18/I-26 PR running on a different session's clock than I-35's Phase 1 is precisely the concurrent-edit scenario that rule exists to prevent, not a looser version of it. Folding them in means one `.codex-round.md` checkpoint and one review pass covers both, so there is exactly one place either session reads "what the other already changed here" from. `IDEAS_BACKLOG.md`'s `I-18`/`I-26` rows now point `Ref` at this file and are marked `folded into I-35`.
5. **D4 / `I-36` (toggle for calendar+weather per character)**: owner raised this while reviewing workstream D — tracked as its own backlog idea (`I-36`), not yet designed or approved, and **not a Phase 1 dependency**: Phase 1 (A1+B1/B2+C1) does not touch `_describe_calendar`/`_describe_weather`'s signature, so I-36 can be designed and landed on its own schedule without blocking or being blocked by Phase 1.

**Recommendation**: approve the recommended first batch (A1 + B1/B2 + C1, per Open Question 1) as literally proposed — it is the lowest-risk, zero-migration subset, and resolving Open Questions 1 and 5 is the only remaining gate before `docs/atlas/` auditing (checklist item 2) and implementation (item 3) can start.

---

## 11. Phase 2A Approved Design & Checklist (Approved 2026-12-13, Zero Migration)

**Owner Decisions (2026-12-13):**
1. **Scope**: Execute zero-migration **Phase 2A** (`I-42` + `E1` + `C2` + `D1` + `D2` + `B3` + `E2`) first and verify live before scoping **Phase 2B** (`A2` persistence migration).
2. **`I-42` Anti-Monotony 3-Layer Defense**: Recency-tail syntax/cadence break (`instructions_footer_style.txt` + `recent_self_lines`) + cross-channel every-3-turns syntax/cadence extractor + non-blocking cadence diversity observations (`ReplyDiversityEvidence.cadence_evidence_lines` → risk router & `novelty_gate` `formulaic` rubric).
3. **`B3` Weather Drift**: Add `character.world_awareness_enabled` gate + lightweight transition note (`原本…因天氣改為…`) in rewritten `schedule/weather_drift.txt` descriptions so chat naturally acknowledges why plans shifted.

### Phase 2A Implementation Checklist
- [x] 1. `I-42` + `E1` Layer 1: Update `data/prompts/chat/instructions_footer_style.txt` and `sections/dialogue.py::_render_recent_self_lines_block`.
- [x] 2. `I-42` Layer 2: Update `data/prompts/self_repetition/extractor.txt` and `ChatService` (interval 5 → 3, character-keyed cache, unified cross-channel message window).
- [x] 3. `I-42` Layer 3: Add `cadence_evidence_lines` to `ReplyDiversityEvidence` (`contracts/reply_quality.py`), compute descriptive cadence stats (`reply_evidence.py`), wire into `register_blocks.py`, `llm_novelty_gate.py`, `_reply_quality_risk_score`, and `novelty_gate/gate.txt`.
- [x] 4. `C2` + `D2` + `D1` + `B3`: Update `sections/schedule.py::_render_calendar_block`, `weather_freshness.py`, `EventCuratorService` (`match_threshold=0.38`), `ChatService._load_world_event_context` (`peek(limit=2)`), `ScheduleWeatherDriftService.vet` (`world_awareness_enabled` gate), and `data/prompts/schedule/weather_drift.txt`.
- [x] 5. Add `tests/unit/test_i35_phase2a_coherence.py` (including `E2` overnight carry-over check), update golden snapshots & impacted tests, run targeted suites (730 passed) + `atlas_check` + `fork_delta_check`, and deploy Stage 4 (`ae7d601`, Actions run `49071512941`, digest `sha256:5d0bb1d23304158df627273a57b6a892dad66452148d4fd8ad1d0f386599be5d`, backup `C:\Entertainment\yuralume\backups\coolify-compose-pre-ae7d601.yml`; 6/6 `running:healthy`, `/health` 3× 200 `ok`).

### Pre-Phase-2 Audit Findings (`B3`, `D1`, and `I-42`)
1. **`I-42`（角色重複句構／語感，搭配 `E1` 非對稱主動性）**：
   - `ChatService._maybe_schedule_repetition_check` runs every `5` turns on a single `conversation_id` (`_SELF_REPETITION_WINDOW = 10`) into in-memory `_self_repetition_cache` (resets on restart, isolated per channel), and `self_repetition/extractor.txt` focuses on repeated topics/openers/metaphors rather than **syntactic templates, clause rhythm, and closing structures**.
   - `reply_evidence.py::build_reply_diversity_evidence` computes only embedding cosine over up to 8 assistant lines; replies with different topics/words in the *same* syntactic skeleton score low cosine and fail to escalate `_reply_quality_risk_score` into `novelty_gate`.
   - `instructions_footer_style.txt` and `sections/dialogue.py::_render_recent_self_lines_block` lack explicit instruction to break repeated sentence skeletons, paragraph rhythm, and ending cadences.
2. **`D1`（世界事件篩選）**：
   - `EventSeedDispenser` (`event_seed_dispenser.py`) is strictly an atomic lock / `peek(limit=3)` queue. Scoring lives in `EventCuratorService` (`event_curator_service.py`, `match_threshold=0.30`, `exclude_threshold=0.55`, `max_new_per_pass=8`). Tightening curation precision means raising `EventCuratorService` `match_threshold` and trimming chat `peek(limit=3 → 2)`.
3. **`B3`（天氣漂移矯正）**：
   - `ScheduleWeatherDriftService.vet` (`schedule_weather_drift_service.py`) already rewrites non-protected current/+2 near-term outdoor blocks when weather shifts, gated by `(weather_vet_activity_id, weather_vet_condition)`. Two gaps verified: (a) it does **not** check `character.world_awareness_enabled` (missing `I-36` parity for fantasy/disabled characters), and (b) rewriting in place discards any "originally planned X, shifted to Y because of weather" transition note for chat to mention naturally.

### Proposed Split: Phase 2A (Zero Migration) vs. Phase 2B (`A2` Migration)

#### Phase 2A — Zero DB Migration (High Feel Impact, App-Only)
1. **`I-42` + `E1` — 破除重複句構／語感＋非對稱主動性**：
   - Upgrade `data/prompts/self_repetition/extractor.txt` to inspect **syntactic templates / clause cadence / closing structures / emotional-action habits** alongside topics; pull unified cross-channel assistant lines in `ChatService._do_repetition_check` and shorten interval (`5 → 3` turns).
   - Add non-blocking structural/cadence diversity signals (repeated openings/closing cadence/skeleton similarity as *evidence only*, LLM-first — never deterministic rejection) into `ReplyDiversityEvidence` and `_reply_quality_risk_score`, and expand `data/prompts/novelty_gate/gate.txt` `formulaic` rubric to catch cross-topic syntactic monotony.
   - Refine `instructions_footer_style.txt` and `sections/dialogue.py::_render_recent_self_lines_block` to explicitly prohibit repeating recent sentence skeletons / closing rhythms and encourage `E1` (occasional small character-led tangents and mild personality-consistent disagreement).
2. **`C2` + `D2` — 節慶前中後語氣原則 ＋ 天氣顯著性指引** *(fact-only ports untouched)*：
   - Add concise prompt-level guidance on `sections/schedule.py::_render_calendar_block` (anticipate upcoming holidays/連假 naturally when relevant, post-holiday reflection) and `weather_freshness.py` (mention weather only when notable or affecting current/planned activity — avoid news-anchor weather small talk).
3. **`D1` — 世界事件篩選精準度微調**：
   - Tighten `EventCuratorService` default `match_threshold` (`0.30 → 0.38`) and reduce chat `peek(limit=3 → 2)` so weak-match headlines drop out.
4. **`B3` — 天氣漂移閘門對齊（`I-36`）＋可選轉折註記**：
   - Guard `ScheduleWeatherDriftService.vet` on `getattr(character, "world_awareness_enabled", False)` so non-world-aware characters never get real-world weather schedule rewrites. *(Optional transition note subject to Q3 below.)*
5. **`E2` — 跨日情緒殘留確認**：
   - Add targeted verification (`residue` 24h window + `_maybe_apply_idle_drift` overnight transition) so yesterday's warmth/tension carries smoothly into the morning without sudden reset.
*(Note: `D3` cross-path ambient snapshot unification remains optional cleanup inside or alongside Phase 2A if weather/calendar prompt lines diverge between `chat_service.py` and `character_life_context.py`.)*

#### Phase 2B — Separate Migration Boundary (`A2` Open-Loop Persistence)
- Authoritative design reference drafted on 2026-12-13 in `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md` (`Status: Draft` — awaiting owner confirmation on Q1–Q3; dedicated `conversation_open_loops` table + `CB0` `BackupTableRule` + additive Alembic migration off `p16c0n7act10063` + `post_turn` zero-extra-LLM-call extraction/resolution + volatile `"open_loops"` section + `turn_undo` + optional proactive material). Kept separate from Phase 2A because it requires an explicit DB backup and migration boundary.

### Open Questions for Owner Confirmation (Before Writing Code)
1. **範圍切分**：是否先實施零資料庫遷移的 **Phase 2A（`I-42` + `E1` + `C2`/`D1`/`D2`/`B3`/`E2`）** 並先部署試玩，之後再開獨立遷移階段 **Phase 2B（`A2` 開放話題持久化）**？還是希望把 `A2` 也一併納入這次一起做（需授權新增 DB table 與 migration）？
2. **`I-42` 反重複頻率與結構證據**：是否採用「跨通道每 **3 輪**背景抽查句構／語感慣性（原為單通道每 5 輪）＋ 非攔截式結構重複 evidence 餵給主生成 prompt 與 `novelty_gate`」的方案？（零 migration，僅在每 3 輪背景多一次極輕量 aux LLM call。）
3. **`B3` 天氣漂移改寫細節**：`ScheduleWeatherDriftService` 補上 `world_awareness_enabled` 閘門後，被改寫的活動是否維持現狀「就地更新活動文字」，還是要同時保留一句輕量的「原計畫 → 改期原因」註記（寫入該活動描述或當日記憶）讓角色在聊天能主動說出「本來想去 X，但剛下大雨改成 Y」？
