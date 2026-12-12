# Extend `world_awareness_enabled` to Gate Calendar & Weather (I-36)

**Status:** Approved by owner (2026-12-12) — implementing and deploying per §9 checklist (by Antigravity).

**Backlog:** `IDEAS_BACKLOG.md` `I-36`. Raised by the owner while reviewing `I-35` workstream D; the owner has chosen the **reuse-the-existing-flag** approach (not a second dedicated flag) for this first pass. This is its own small, independently-schedulable change — it is **not** a dependency of `I-35` Phase 1 and does not block or get blocked by it.

---

## 1. Problem Statement

`character.world_awareness_enabled` already gates whether a character perceives the real world — but today it only gates **news** (world events). It does not gate **calendar** (today's weekday, upcoming/just-passed public holidays) or **weather**. A fantasy/isekai-frame character with the flag left at its frame default (`off`) still gets told, every turn, that it is raining in the operator's real-world city or that a real-world public holiday is coming up — a fact that makes no sense inside that character's setting and breaks immersion in the opposite direction `I-35` is trying to fix.

## 2. Verified Current Baseline (facts live in Atlas)

All of the following is recorded in `docs/atlas/flows/chat-turn.md` (verified 2026-12-04):

- **Three real call sites, two different gating behaviors, confirmed by reading all of them:**
  - `chat_service.py::_describe_calendar` (line 5751) and `::_describe_weather` (line 5775) take **no `character` parameter at all**. Both of their call sites (`chat_service.py:2250-2251` and `:2889-2890`) call them unconditionally.
  - `chat_service.py::_load_world_event_context` (5804) and `::_load_world_event_recall` (same area) **do** take `character` and both start with `if not getattr(character, "world_awareness_enabled", False): return ()`.
  - `character_life_context.py::_ambient_lines` (307-339, encounter/proactive path) calls `describe_weather`/`describe_calendar` unconditionally — **no flag check** — while the method right above it, `_world_event_lines` (246-250), **does** check `world_awareness_enabled` before doing anything. Same file, same kind of gate, inconsistently applied.
- **`world_awareness_enabled` default mechanism**: DTO field defaults to `None` ("let the service decide"); `domain/value_objects/world_frame.py::default_world_awareness_enabled(frame)` resolves it — `modern`/`any` → `True`, `fantasy`/`school`/`custom`/unrecognized → `False` — at character-creation time only; an explicit value (including explicit `False`) always wins over the frame default (migration `r9f6d3e20015`).
- **Production state** (read-only query, 2026-12-04, per `AGENTS.md` §Read-only Production Investigation Access): the owner currently has 2 characters, both `world_frame=modern`; one has the flag `true`, one explicitly `false`.
- **Both ports are fact-only, fail-soft** (`contracts/calendar_context.py` convention; `_describe_calendar`/`_describe_weather` already catch and swallow exceptions, returning `""`). This change does not touch what the ports compute — only whether the existing call sites call them at all for a given character.

## 3. Agreed Scope & Explicit Non-Goals

### In Scope
- Thread a `character` parameter into `chat_service.py::_describe_calendar` and `::_describe_weather`, and check `character.world_awareness_enabled` at the start of each — same pattern already used by `_load_world_event_context`/`_load_world_event_recall`, so this is copying an existing, tested pattern, not inventing a new one.
- Apply the same check to `character_life_context.py::_ambient_lines`, bringing it in line with its sibling `_world_event_lines` in the same file.
- Update the two `chat_service.py` call sites (2250-2251, 2889-2890) to pass `character` through (the variable is already in scope at both call sites — confirmed by reading the surrounding code).

### Explicit Non-Goals
- **No second/dedicated flag.** The owner explicitly chose to reuse `world_awareness_enabled` for this first pass rather than add a flag that lets news and weather/calendar be toggled independently. If playtesting later surfaces a character that wants one without the other, that is a new, separately-scoped idea — not silently added here.
- **No change to what `ScheduleService.describe_calendar`/`describe_weather` compute or return.** This change is only about whether the existing call sites call them for a given character — the fact-only port contract is untouched.
- **No change to `_load_world_event_context`/`_load_world_event_recall`'s existing gating** — they already do this correctly; they are the reference pattern, not a target.
- **No production character data changes.** This is a source-only, zero-migration change; the `world_awareness_enabled` column and its values already exist.
- **No new keyword-triggered special cases.**

## 4. Immutable-Data & Hard-Rule Boundaries

- **Fact-only ports** (`docs/atlas/invariants.md` §G, CONVENTION): unaffected — the ports still return facts only; this change decides whether to call them, not what they say.
- **`SECTION_ORDER` cache-prefix boundary**: unaffected. `calendar`/`weather`/`world_event_*` all already live in the per-turn volatile zone (after `timing`, before `schedule`); gating one more of them off for a given character does not move anything across that boundary.
- **No `datetime.now()` in `application`/`domain`** (§E, nominally HARD, actually BROKEN/not CI-enforced): this change adds no new datetime handling, so it neither fixes nor worsens that pre-existing gap.

## 5. Affected Components

- `src/kokoro_link/application/services/chat_service.py` — `_describe_calendar`, `_describe_weather`, and their two call sites.
- `src/kokoro_link/application/services/character_life_context.py` — `_ambient_lines`.
- No other layer touched: no DTO, no migration, no prompt template text changes (the gate decides whether a section renders at all, not its wording).

## 6. Migration & Compatibility Plan

Zero migration. The `world_awareness_enabled` column and its existing values are reused as-is. Source-only change; existing production characters keep their current behavior — the one `world_awareness_enabled=true` character sees no change, the one `=false` character gains the new calendar/weather suppression it did not have before (a behavior change for that character, flagged here so it is not a surprise: it is the entire point of this fix).

## 7. Test Cases

- Unit test: a character with `world_awareness_enabled=False` passed through `_describe_calendar`/`_describe_weather` returns `""` from both, same as the existing `_load_world_event_context` test shape.
- Regression test: a character with `world_awareness_enabled=True` still gets non-empty calendar/weather text when the underlying `ScheduleService` stub returns one — confirms no behavior change for the "on" case (the owner's current production character with the flag on must not regress).
- `character_life_context.py::_ambient_lines`: same on/off pair, mirrored for the encounter/proactive path.
- Golden prompt diff: confirm the rendered prompt for the `world_awareness_enabled=True` production character is byte-identical before/after (pure regression check).

## 8. Deployment Status

Implemented and tested (163 passed, byte-identical goldens); committing & deploying to production (by Antigravity).

## 9. Ordered Implementation Checklist (Pending Approval)

- [x] 1. Owner confirms this design file.
- [x] 2. Thread `character` into `_describe_calendar`/`_describe_weather`; add the `world_awareness_enabled` check at the top of each, mirroring `_load_world_event_context`.
- [x] 3. Update both `chat_service.py` call sites to pass `character` through.
- [x] 4. Add the matching check to `character_life_context.py::_ambient_lines`.
- [x] 5. Add/update unit tests per §7.
- [x] 6. Golden prompt diff review.
- [x] 7. Update `docs/atlas/flows/chat-turn.md` (the gating description already written here needs its "不覆蓋日曆與天氣" line corrected once this ships) and `FEATURE_MANUAL.md` (user-visible: characters without world awareness no longer mention real-world weather/holidays).
- [ ] 8. Commit, push `local/customizations`, and continue through publish/deploy per the standing authorization in `AGENTS.md` (unless this crosses a boundary requiring a stop).
