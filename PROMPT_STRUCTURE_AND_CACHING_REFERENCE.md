# Chat Prompt Structure, Deduplication, and Prefix-Caching Plan (`I-37`)

**Status:** Approved by owner on 2026-12-13 (Q1=Option 1: I-37 Phase A → I-37 Phase B → I-35 Phase 1; Q2=Option 1: OpenAICompatibleChatModel system as plain string, native AnthropicChatModel gets explicit cache_control; Q3=Option 1: remove duplicate honesty_discipline slot). Stage 0 Rollback Plan recorded in §10; executing Stage 1 (Phase A). (by Antigravity, 2026-12-13)

**Backlog:** `IDEAS_BACKLOG.md` `I-37` (coordinates with `I-35` in `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`)

---

## 1. Problem Statement & Verified Baseline

The full verified structural and wire-transport audit baseline is recorded in `docs/atlas/change-map.md` §2（「I-37 結構與傳輸稽核事實」，查證於 `58502e5`）. In summary, three architectural gaps prevent the current chat prompt assembly from achieving its intended design:

1. **DH5 prefix caching breaks on the wire and stalls at 28%–34% coverage**:
   - All production LLM adapters (`OpenAICompatibleChatModel`, `AnthropicChatModel`, `CloudGatewayChatModel`) put only a 6-word fixed string (`"You are a roleplay character backend."`) in `system`/`instructions` and send the entire assembled prompt (`operator_language` through `instructions_footer`) inside a single `role="user"` message.
   - `AnthropicChatModel` sends no `cache_control` breakpoint at all, so native Anthropic endpoints do not cache the DH5 prefix.
   - Large turn-invariant rulebooks remain in the volatile zone (`instructions_footer` 2,368 chars, static `emotional_overload` body 609 chars), while `tools` (#17) sits ahead of `honesty_discipline` (#18) and `health_care` (#19), so tool-hop completion (`available_tools=[]`) or `forced_tool_name` invalidates 829 chars of static rules behind it. Meanwhile `residue` (24h rolling decay against `now`) sits inside the cacheable prefix and `upcoming_days` emits a 101-char trailing line even when there is no schedule at all.
2. **Rule duplication and prose bloat dilute attention**:
   - Real-image attachment vs. AIRP narration rules appear **3 times** consecutively in the prefix (`shared/role_boundary.txt` #15, `tools_block.py` #17, `sections/honesty.py` #18).
   - Vulnerability protection & anti-exit framing ("尊重脆弱 ≠ 接受離開 / 不准跳出戲框") appear **3–4 times** across `turn_register` (`register_guidance_base.txt`, `register_guidance_retain.txt`) and `instructions_footer.txt` (paragraphs 1, 2, and 5).
   - `instructions_footer.txt` line 5 is an unbroken **1,073-character wall** mixing 10 distinct rules; `character_state` (#23) and `state_behavior` (#24) echo the exact same four `X/100` metrics side by side.
3. **Broken directional cross-references & dead/duplicate plumbing**:
   - `role_boundary.txt` (#15) and `emotional_overload` (#25) both point "above" (`上面的「過去事件」「關係筆記」` / `上方記憶`) to `memory` which renders at **#58** (below).
   - `_render_response_format_instruction` (#65) points "below" (`下方格式範例`) to examples that appear earlier in the same paragraph.
   - `_render_schedule_block(..., suppress_location=...)` carries an unreachable `"世界框架 / 此刻所在"` branch with zero `True` callers in `src/`, and `PromptSectionContext` stores `turn_register_profile` twice (`ctx.dialogue.turn_register_profile` and top-level `ctx.turn_register_profile`).

---

## 2. Agreed Scope & Explicit Non-Goals

Two independently testable, independently deployable phases (both **zero DB migration**):

- **Phase A (Track A — Structural Deduplication, Reference Repair & Footer Clarity)**:
  - Deduplicate 3× image-delivery rules and 3–4× vulnerability/retention rules.
  - Restructure `instructions_footer.txt` line 5 into clean, scannable thematic sections without dropping any operational rule or changing template variables.
  - Merge the duplicated `0–100` number echo between `character_state` and `state_behavior`.
  - Fix the 4 stale directional references, retire dead `suppress_location` plumbing, gate empty-schedule `upcoming_days` noise, and unify `turn_register_profile` on `ctx.dialogue`.
  - Zero wire-protocol changes.
- **Phase B (Track B — Prefix-Cache Boundary & Wire-Level Framing)**:
  - Re-stratify `SECTION_ORDER` by actual turn volatility (hoist invariant rules into the prefix, push `tools` after pure-static sections, move `residue` to volatile).
  - Add `PromptParts(stable_prefix, volatile_turn)` + `DefaultPromptContextBuilder.build_parts()` (keeping `build() -> str` as `.combined()`).
  - Thread optional `system_prompt: str | None = None` through `ChatModelPort`, its three decorators, `ChatService`, and all LLM adapters (`AnthropicChatModel` with `cache_control: {"type": "ephemeral"}`, `OpenAICompatibleChatModel` Chat Completions + Responses API, `CloudGatewayChatModel`, `FakeChatModel`).

### Explicit Non-Goals
- No database migrations, schema changes, or backfill scripts.
- No edits to production character records, chat history, schedules, memories, or promises.
- No changes to non-chat prompt builders (`post_turn`, `proactive`, `schedule`, `feed`, `memory` consolidation) in this plan.
- No changes to `dialogue_checkpoint` window sizing or `material_digest` selection logic (handled separately in `I-35` or later).
- No keyword-matching rules in Python (`docs/atlas/invariants.md` §G LLM-first rail).

---

## 3. Immutable-Data & Hard-Rule Boundaries

From `docs/atlas/invariants.md` and `change-map.md` §2–§3:

1. **Prompt Studio Template Variable Contract (HARD, code-enforced in `prompts/registry.py`)**:
   - `validate_template_override()` rejects saved admin/player overrides if a template's `${...}` placeholder set changes.
   - `chat/instructions_footer` MUST retain exact variables `("response_format_instruction", "style_instruction")`.
   - `chat/instructions_footer_style` MUST remain player-editable with `()` variables.
   - Admin override precedence in Phase B: when an admin override is active for `chat/instructions_footer`, the hoisted prefix `core_principles` section MUST automatically suppress itself so a customized admin footer is never duplicated or contradicted silently.
2. **Cross-Surface Contract on `shared/role_boundary.txt` (HARD)**:
   - `render_role_knowledge_boundary_lines()` is consumed by **5 surfaces**: chat (`identity.py`), proactive decider (`proactive/llm_decider.py`), proactive intention judge (`proactive/llm_intention_judge.py`), LumeGram feed (`feed/llm_composer.py`), and schedule planner (`schedule/llm_planner.py`).
   - Any cleanup in `shared/role_boundary.txt` MUST preserve its knowledge-boundary, AIRP-narration, and image-delivery protections for all 5 callers; chat deduplication removes the downstream *chat-only* echo (`honesty_discipline` and `tools_block` narrative overlap), NOT `role_boundary.txt`.
3. **Metering, Tracing & `ScriptNormalizingChatModel` Invariant (HARD)**:
   - `MeteredChatModel`, `MetadataCapturingChatModel`, and `ChatGenerationTrace` MUST account for **both** `system_prompt` and `prompt` when estimating input tokens and recording `prompt_tokens` / `diagnostic_export` prompt text, so moving ~55%–68% of tokens into `system_prompt` never under-reports token usage or hides the prefix from diagnostics.
4. **Section Registry Structural Pins (`tests/unit/prompt_sections/test_section_registry.py`, HARD, test-enforced)**:
   - Every declared `PromptSection` MUST appear in `SECTION_ORDER` and vice versa; every `_render_*` helper in `sections/` MUST stay reachable; `SECTION_ORDERS` values MUST stay strictly increasing.
5. **Tolerance / NSFW Isolation (`invariants.md` §A, §G, HARD)**:
   - NORMAL vs. NSFW content mode behavior (`intimacy_directive`, `state_behavior` NSFW branch) and `sanitize_messages_for_tolerance` remain untouched.

---

## 4. Phase A Design — Track A (Structural Deduplication, Reference Repair & Footer Clarity)

All changes in Phase A stay inside `infrastructure/prompt/` and `data/prompts/`, returning the assembled single prompt string cleanly.

### A1. Deduplicate 3× Image-Delivery & AIRP Narration Rules
- Keep `src/kokoro_link/data/prompts/shared/role_boundary.txt` (#15) as the **single canonical source** for:
  - Character knowledge scope & honest uncertainty,
  - AIRP shared roleplay exceptions (in-story actions, fictional/game photos, reading/browsing/watching video in-world), and
  - Real-product image-attachment honesty rule.
- **`src/kokoro_link/infrastructure/prompt/sections/honesty.py` (`honesty_discipline`)**:
  - Today this section repeats bullets 7–8 of `role_boundary.txt` almost verbatim right below it (#18 vs #15).
  - Recommended choice (**Open Question Q3**): remove `honesty_discipline` cleanly from `SECTION_ORDER` / `sections/honesty.py` (retaining `role_boundary.txt` line 8 as the standing baseline rule and verifying `chat_outcome_claim_auditor.py` comments/tests stay accurate).
- **`src/kokoro_link/infrastructure/prompt/tools_block.py::_render_shared_anti_patterns`**:
  - Keep `tools_block.py` untouched because non-chat surfaces (`pending_follow_up_composer`, `scheduled_promise_composer`, `proactive_decider`) rely on its standalone anti-patterns; removing chat-only `sections/honesty.py` (`honesty_discipline`) eliminates the verbatim chat duplication cleanly without regressing non-chat composers.

### A2. Deduplicate Vulnerability / Retention Rules & Break Up `instructions_footer.txt` Line 5
- **`src/kokoro_link/data/prompts/chat/register_guidance_base.txt`**:
  - Replace the verbose restatement on line 2 (`- 最高原則：若對方有脆弱揭露，先保護安全感；這裡的「尊重」是保護對方，不是接受對方離開。`) with a compact register-level cue pointing to the standing rule (`- 脆弱安全感與留人原則適用（保護脆弱 ≠ 接受離開）。`).
- **`src/kokoro_link/data/prompts/chat/instructions_footer.txt`**:
  - Keep `${response_format_instruction}` and `${style_instruction}` exact (`PromptTemplateDefinition.variables` unchanged).
  - Merge paragraph 5's unique sentence (`不准跳出戲框` — do not switch to third-person analysis/commentary or end with silence when the player teases/acts) cleanly into `**最高原則之二**`, and **delete paragraph 5 (`另外兩條紀律...`)**, which otherwise repeats paragraph 2 nearly word-for-word.
  - Break paragraph 3 (currently a 1,073-char single line) into clear bulleted sub-groups while keeping every rule intact:
    - `語言與格式`（output BCP 47 language + `${response_format_instruction}`）
    - `性格與好感對照`（first-turn personality amplification for rudeness vs. sincere warmth）
    - `目標與生活節奏`（natural weaving of goals, current/upcoming activity, clock/gap awareness）
    - `時間與日期紀律`（memory `(約 N 天前)`, transcript per-line anchor discipline, relative-date expiry in goals/arc/invites vs. `接下來幾天的行程` date authority）
    - `${style_instruction}` bullet.

### A3. Merge Adjacent Duplicate State Numbers (`character_state` + `state_behavior`)
- `character_state` (#23) currently prints `情緒` + 4 numeric `X/100` lines, and `state_behavior` (#24) immediately reprints the same 4 `X/100` numbers alongside their tone hints (`好感度 N/100：...`).
- Consolidate so each number prints **once**:
  - `character_state` retains `角色當前情緒：{state.emotion}` (1 line, keeping conflict/NSFW branch clarity without repeating all four `X/100` lines), OR `state_behavior` includes `- 目前情緒：{state.emotion}` as its first line while dropping the redundant 4-line echo in `character_state`.
  - Recommended: keep `character_state` as a crisp 2-line header (`角色當前狀態（數值 0-100 僅供內部判斷，請勿在回覆中複述）：` + `- 情緒：{state.emotion}`) so existing tests checking `角色當前狀態` / `情緒：` stay aligned, and `state_behavior` remains the single owner of the four `X/100` lines across normal, conflict, and NSFW modes! (Note: in conflict mode, `state_behavior` already prints bare `X/100` lines intentionally per PF-14 §13.1 — consolidating removes redundancy across all modes cleanly.)

### A4. Fix 4 Broken Directional References & Dead/Duplicate Plumbing
1. `data/prompts/shared/role_boundary.txt` line 5: change `上面的「過去事件」「關係筆記」` → `「長期記憶（過去事件／關係筆記）」段落`.
2. `sections/state.py::_render_emotional_overload_block` line 186: change `上方記憶顯示剛發生嚴重創傷` → `「長期記憶」段落顯示剛發生嚴重創傷`.
3. `sections/dialogue.py::_render_response_format_instruction` line 431: change `不要因為下方格式範例是中文` → `不要因為前述格式範例是中文`.
4. `sections/schedule.py`:
   - Remove unused `suppress_location: bool = False` parameter and the unreachable `"世界框架 / 此刻所在"` header branch (verified 0 `True` callers across `src/`).
   - Guard `_render_upcoming_days_block` (passed via `sections/schedule.py::_upcoming_days`): only emit the trailing `再往後（4 天以後...）` instruction when at least one upcoming/current schedule item or day schedule exists (so `minimal` and schedule-less characters do not get an ungrounded 101-char trailing schedule line).
5. `sections/context.py` + `default.py` + `sections/state.py`:
   - Remove the duplicate top-level `PromptSectionContext.turn_register_profile` field added in PF-12 and read uniformly from `ctx.dialogue.turn_register_profile`.

**Estimated Phase A impact**: eliminates ~1,200–1,600 chars of duplicated/redundant prose per turn (~20% reduction on `minimal`, ~12–14% on `full_material`), resolves all 4 broken directional refs, and prepares clean thematic blocks for `I-35` Phase 1.

---

## 5. Phase B Design — Track B (Prefix-Cache Boundary & Wire-Level Framing)

Phase B upgrades how the cleaned prompt is batched, stratified, and sent over the wire so prefix caching works in practice across Anthropic, OpenAI, DeepSeek, and OpenRouter.

### B1. Re-Stratify `SECTION_ORDER` by True Volatility
Split every static rule cleanly from turn-varying triggers:

1. **Extract `emotional_overload_rules` (static prefix) vs. `emotional_overload_trigger` (volatile)**:
   - `state.py::_render_emotional_overload_block` currently emits 609 invariant chars + 1 conditional active trigger line (`_overload_active_trigger_line`, only emitted when `affection < threshold` or `trust < threshold`).
   - Split into:
     - `emotional_overload_rules` in the **stable prefix**: static trigger criteria, personality scaling explanation, and authorized disorder styles. (`traits` uses `ctx.identity.character.personality`, which is already static per character!)
     - `emotional_overload_trigger` in the **volatile zone**: returns `[]` normally, and emits `_overload_active_trigger_line` only when the low-state threshold is crossed.
2. **Hoist immutable rules out of `instructions_footer` into `core_principles` (stable prefix, guarded on override)**:
   - Hoist the invariant sections (`最高原則之一`, `最高原則之二`, plus the static parts of `語言輸出語言` / `時間錨與日期權威紀律` refactored in Phase A) into a new static prefix section `core_principles`.
   - Keep `instructions_footer` as a lean, high-salience **recency tail (~350–450 chars)**: roleplay response anchor, `${response_format_instruction}` (varies with `presence_frame` texting vs. stage), `狀態/行程/時間` recency reminder, and `${style_instruction}`.
   - **Override guard**: `PromptSectionContext.rails` records `instructions_footer_overridden: bool` (true when `get_default_loader()` has a custom override active for `chat/instructions_footer`). When `True`, `core_principles` renders `[]` so the admin's full custom `instructions_footer` remains the sole authority!
3. **Reorder semi-stable prefix tail & expel rolling-window `residue`**:
   - Move `residue` (24-hour rolling filter against `ctx.time.now`) OUT of the prefix into the **volatile zone** (immediately above `emotion_events`), eliminating unexpected cache misses when an aftermath expires at minute 1441.
   - Move `birthday` to follow the fully static character/rules block (changes at most once per civil day during the 7-day pre-birthday window).
   - Move `tools` to the **very end of the cacheable prefix** (AFTER `health_care`, `emotional_overload_rules`, `core_principles`, `birthday`), right before `presence_frame`. Result: on hop 2 of a tool turn (`available_tools=[]`) or forced `/pic` turns (`forced_tool_name="generate_image"`), the entire ~50% static prefix ahead of `tools` stays cached!

Resulting Zone Layout (conceptual):
```
[STABLE CACHEABLE PREFIX → sent as `system` (with Anthropic `cache_control: ephemeral`)]
  1. Operator & Character Identity: operator_language .. companion_roster, character_profile .. register, phrase_habit
  2. Static Rules & Guardrails:     knowledge_boundary, health_care, emotional_overload_rules, core_principles
  3. Semi-Stable Tail:              birthday, tools
── PREFIX_BOUNDARY_SECTION ("presence_frame") ──────────────────────────────────
[PER-TURN VOLATILE BODY → sent as `user`]
  4. Turn Frame:                    presence_frame, turn_register, intimacy_directive
  5. Inner State & Scene:           character_state, state_behavior, emotional_overload_trigger, direction, story_scene, today_scene
  6. Time & Logistics:              timing .. upcoming_days
  7. Material, Residue & Narrative: material_digest, residue, emotion_events .. arc_history
  8. Conversation & Transcript:     conversation_id .. due_promises
  9. Turn Tail & Recency Anchor:    stage_nudge, latest_user_message, retry_directive, instructions_footer
```
**Projected prefix share**: **~55%–68%** of typical chat prompts (easily clearing Anthropic's 1,024-token cache minimum and maximizing DeepSeek/OpenAI/OpenRouter prefix hits).

### B2. `PromptParts` & `DefaultPromptContextBuilder.build_parts()`
- Define `@dataclass(frozen=True, slots=True) class PromptParts`:
  - `stable_prefix: str`
  - `volatile_turn: str`
  - `@property def combined(self) -> str`: `"\n".join(p for p in (self.stable_prefix, self.volatile_turn) if p)`.
- Add `assemble_parts(context, *, registry=None, resolvers=None) -> PromptParts` in `sections/registry.py`, splitting the ordered non-empty sections cleanly at `SECTION_ORDERS[PREFIX_BOUNDARY_SECTION]` (`presence_frame`). `assemble(...)` simply calls `assemble_parts(...).combined`.
- Add `DefaultPromptContextBuilder.build_parts(...) -> PromptParts` (internal `_build_parts_context` shared with `build(...)`, zero duplicated kwargs plumbing).

### B3. Wire-Level `system_prompt: str | None = None` on `ChatModelPort` & Adapters
- Extend `ChatModelPort.generate` and `generate_stream`:
  ```python
  async def generate(
      self,
      prompt: str,
      *,
      image_urls: Sequence[str] = (),
      model: str | None = None,
      system_prompt: str | None = None,
  ) -> str:
  ```
  Default `system_prompt: str | None = None` keeps **100% backward compatibility** with all non-chat callers (`post_turn`, `proactive`, `schedule`, `feed`, `memory`, tests).
- **Decorators & Service**:
  - Forward `system_prompt` cleanly in `MetadataCapturingChatModel` (both `.generate/.generate_stream` and `_capturing`), `MeteredChatModel`, `ScriptNormalizingChatModel`, and `ChatService._generate_capturing` / `_stream_capturing`.
  - **Accounting & Diagnostics**:
    - `MeteredChatModel`: estimate input tokens on combined `f"{system_prompt}\n\n{prompt}"` when `system_prompt` is present.
    - `ChatGenerationTrace` / `_failed_generation_trace` / `PromptPlayground`: capture combined prompt representation so diagnostic exports and playground remain complete and inspectable.
- **Adapter wire mappings** (when `system_prompt` is non-empty, `sys_text = f"{_SYSTEM_PROMPT}\n\n{system_prompt}"`; otherwise unchanged `_SYSTEM_PROMPT`):
  - **`AnthropicChatModel`**:
    - When `system_prompt` is provided (and `max_tokens_override is None`), emit Anthropic's structured system block array:
      ```python
      "system": [
          {
              "type": "text",
              "text": sys_text,
              "cache_control": {"type": "ephemeral"},
          }
      ]
      ```
    - Probe (`max_tokens_override=1`) keeps plain string `_SYSTEM_PROMPT`.
  - **`OpenAICompatibleChatModel`**:
    - Chat Completions: `{"role": "system", "content": sys_text}` + `user_message` (volatile turn + optional `image_urls`). When `quirks.merge_system_into_user` is learned (for templates rejecting `system`), merge `f"{sys_text}\n\n{prompt}"` into `user_message`.
    - Responses API (standard): `"instructions": sys_text`, `"input": request_input`.
    - Responses API (structured streaming profile): prepends `f"{sys_text}\n\n{prompt}"` inside `input_text`.
    - *(OpenRouter Claude explicit `cache_control` toggle evaluated in Open Question Q2.)*
  - **`CloudGatewayChatModel`**:
    - `messages = [{"role": "system", "content": sys_text}, user_message]`. Note: `_encode_request` budgets serialized JSON bytes (`_DEFAULT_MAX_REQUEST_BYTES = 224 KiB`); splitting between `system` and `user` adds only ~30 bytes of JSON framing, so request budget stays intact.
  - **`FakeChatModel`**:
    - Searches `LATEST_USER_MESSAGE_MARKER` across `prompt` (with `system_prompt` preserved in trace/inspection if inspected).
- **`_prepare_vision_prompt` interaction**: runs only on `volatile_turn` (where `[圖 N]` vision legend & image recognition already live); `stable_prefix` never carries per-turn images or vision markers.

---

## 6. Affected Components, Migration & Compatibility Plan

- **Phase A files**:
  - `src/kokoro_link/data/prompts/shared/role_boundary.txt`
  - `src/kokoro_link/data/prompts/chat/register_guidance_base.txt`
  - `src/kokoro_link/data/prompts/chat/instructions_footer.txt`
  - `src/kokoro_link/infrastructure/prompt/tools_block.py`
  - `src/kokoro_link/infrastructure/prompt/sections/{order.py, honesty.py, state.py, schedule.py, dialogue.py, context.py}`
  - `src/kokoro_link/infrastructure/prompt/default.py`
  - `tests/unit/prompt_sections/`, `tests/unit/prompt_golden/`, `tests/unit/test_prompt_*.py`
- **Phase B files**:
  - `src/kokoro_link/contracts/llm.py`
  - `src/kokoro_link/infrastructure/prompt/sections/{order.py, registry.py, state.py, identity.py, context.py}`
  - `src/kokoro_link/infrastructure/prompt/default.py`
  - `src/kokoro_link/data/prompts/chat/instructions_footer.txt` (+ new `chat/core_principles.txt` or code-owned static lines if not exposed as a separate override template — keeping `PromptTemplateCatalog` stable or explicitly registering it)
  - `src/kokoro_link/application/services/chat_service.py`
  - `src/kokoro_link/infrastructure/llm/{anthropic.py, openai_compatible.py, cloud_gateway_model.py, fake.py, script_normalizer.py}`
  - `src/kokoro_link/infrastructure/observability/llm_metadata_wrapper.py`
  - `src/kokoro_link/infrastructure/usage/llm_metering.py`
  - Corresponding unit tests (`test_anthropic_*.py`, `test_openai_compatible_*.py`, `test_cloud_gateway_*.py`, `test_chat_service.py`, `test_prompt_*`)
- **Migration plan**: **Zero DB migration** for both Phase A and Phase B.
- **Compatibility**:
  - Non-chat callers continue calling `model.generate(prompt)` unchanged (`system_prompt=None`).
  - Existing stored `chat/instructions_footer` and `chat/instructions_footer_style` overrides stay valid (`variables` unchanged) and Phase B's `core_principles` override guard avoids duplicate rules when `chat/instructions_footer` is customized.

---

## 7. Verification Plan

- **Phase A checks**:
  - Keep green: `tests/unit/prompt_sections/test_section_registry.py`, `tests/unit/test_prompt_*.py`, non-chat `role_boundary` tests (`test_feed_composer*.py`, `test_proactive_*.py`, `test_schedule*.py`).
  - Add/update tests: verify zero duplicate image-delivery phrase in chat prompt, empty-schedule turn omits `upcoming_days` footer line, zero broken `上方/下方` directional phrasing across `shared/role_boundary.txt` / `emotional_overload` / `response_format_instruction`.
  - Controlled golden update (`ALLOW_PROMPT_GOLDEN_UPDATE=1 python scripts/regen_prompt_goldens.py`) with line-by-line diff review of all 24 `*.prompt.txt` snapshots.
- **Phase B checks**:
  - Keep green: prompt section & golden suites, `test_active_llm_provider.py`, `test_anthropic_adapter.py`, `test_openai_compatible_adapter.py`, `test_cloud_gateway_model.py`, `test_chat_service.py`.
  - New tests:
    - `assemble_parts` stability test: changing conversation history, `latest_user_message`, `residue`, `presence_frame`, `ongoing_interaction`, `tools_for_hop=[]`, or `forced_tool_name` NEVER alters the `stable_prefix` slice ahead of `birthday`/`tools`.
    - Admin override guard test: overriding `chat/instructions_footer` suppresses `core_principles` so rules are neither duplicated nor conflicting.
    - Wire payload tests: `AnthropicChatModel` emits `cache_control: {"type": "ephemeral"}` on `system` when `system_prompt` is passed; `OpenAICompatibleChatModel` places `system_prompt` in `role="system"` (or merges into `user` under `quirks.merge_system_into_user`, or uses `instructions` in Responses API); `CloudGatewayChatModel` places `system_prompt` in `role="system"` and enforces `_max_request_bytes`; `MeteredChatModel` counts both `system_prompt` + `prompt`.
- **Atlas & Fork-Delta**: `scripts/atlas_check.py` (0 errors) and `scripts/fork_delta_check.py` (OK) + `FEATURE_MANUAL.md` / `FORK_DELTA.md` updates if user-visible caching / diagnostics behavior changes.

---

## 8. Impact Check on `I-35` (`LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`)

Checked all approved `I-35` Phase 1 items (`A1 + B1/B2 + C1`) and planned Phase 2/optional items (`C2`, `D1–D3`, `E1–E2`) against Track A & Track B:

| I-35 Workstream | Interaction with Track A / Track B | Requires updating `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`? |
|---|---|---|
| **A1** (Raise `_RECENT_MESSAGE_LIMIT` & `PROMPT_RAW_TAIL_MESSAGES` to 6–8) | **Directly benefits.** Track A frees ~1.2–1.6k chars/turn of static redundancy; Track B makes the ~55–68% prefix cacheable on Anthropic & OpenAI/DeepSeek, lowering the token-cost barrier flagged in I-35 Open Question 3. | **No design conflict** — only re-measure the token sample after Track A/B lands. |
| **B1** (`post_turn/processor.txt` hypothetical vs. confirmed fact) | Runs in `post_turn` (not chat prompt assembly). | **None.** |
| **B2** (Conflict-resolution hierarchy: `latest explicit chat decision > live weather / physical reality > scheduled plan > older memory / story beat`) | **Material design interaction (MUST coordinate).** Two reasons: (1) `sections/schedule.py::_render_schedule_block` currently claims `此為你此刻身處地點與正在做的事的唯一真實來源；...一律以本段為準`, which directly contradicts B2's top two tiers (`latest chat` and `live weather`); (2) B2 originally risked appending yet another sentence to the 1,073-char `instructions_footer.txt` line 5 wall. With Track A/B, B2 belongs cleanly inside the structured `時間與事實權威` subsection (or `core_principles` in Phase B) paired with a 1-line softening of `schedule.py`'s header. | **Yes — minor wording/location adjustment** recommended in I-35 §4 (`B2`) so it anchors to Track A's structured blocks and updates `schedule.py`'s over-broad claim. |
| **C1** (Calendar diagnostic) | Already closed in I-35 (`58502e5` already has `site.calendar` + `I-36` gate). | **None.** |
| **C2** (Holiday anticipation / follow-up guidance, future) | Cleaner home in `_render_calendar_block` / Track A structured time block, and no longer competes with empty-schedule `upcoming_days` noise. | **No conflict** (actually cleaner). |
| **D1–D3** (`event_seed_dispenser`, salient weather, shared ambient snapshot) | All live in volatile logistics / `event_seed_dispenser` / `character_life_context.py`; unaffected by Track A/B. | **None.** |
| **E1** (`instructions_footer_style.txt` initiative) | Track A explicitly leaves `instructions_footer_style.txt` (player-editable) untouched; `${style_instruction}` stays in the recency tail. | **None.** |
| **E2** (Cross-day emotional carry-over via `residue` + `idle_drift`) | In Track B, `residue` moves from prefix to volatile zone right above `emotion_events` — **no change to what the model sees** (only fixes cache invalidation when 24h aftermath expires). | **None.** |

**Conclusion on I-35 impact:** Track A & Track B **do not invalidate `I-35`'s approved Phase 1 scope**, make `A1`'s token cost much healthier, and only call for placing **`B2`** into Track A/B's structured authority block + softening `schedule.py`'s "唯一真實來源" wording instead of appending to the old footer prose wall. Executing Track A (+ optionally Track B) *before* implementing `I-35` Phase 1 avoids touching the 24 golden snapshots twice for the footer refactor.

---

## 9. Open Questions (Resolved by Owner, 2026-12-13)

1. **Q1 — Rollout Sequence (`Phase A`, `Phase B`, `I-35 Phase 1`)**: **Resolved → Option 1 (`I-37 Phase A → I-37 Phase B → I-35 Phase 1`)**.
2. **Q2 — OpenRouter Explicit `cache_control` in Phase B**: **Resolved → Option 1 (keep `OpenAICompatibleChatModel` `system` as plain string; native `AnthropicChatModel` gets explicit `cache_control: {"type": "ephemeral"}`)**.
3. **Q3 — Retired `honesty_discipline` Slot in Phase A**: **Resolved → Option 1 (remove `honesty_discipline` cleanly from `SECTION_ORDER` and delete `sections/honesty.py`)**.

---

## 10. Rollback Plan & Stage Gates

### Zero-Migration Guarantee
All 3 rollout stages (`I-37 Phase A`, `I-37 Phase B`, `I-35 Phase 1`) are **app-only** releases with **zero database migrations**, **zero storage volume changes**, and **zero secret / `CONFIG_ENCRYPTION_KEY` changes**.

### Immutable Digest & Backup Ledger
| Stage | Scope | Source Commit | Immutable GHCR Digest (`ghcr.io/highpepsi826/yuralume-core/app`) | Pre-Deploy Coolify Compose Backup | Status |
|---|---|---|---|---|---|
| **Baseline** | Pre-I-37 (`I-39` live) | `58502e5` | `sha256:a3c88f3abf748ef1be298605241d9252cc8e9d06a707821e3fb6171b2f16c053` | `C:\Entertainment\yuralume\backups\coolify-compose-pre-58502e5.yml` | Verified live baseline |
| **Stage 1** | `I-37 Phase A` (prompt cleanup/dedup) | *(pending)* | *(pending)* | *(pending)* | Executing |
| **Stage 2** | `I-37 Phase B` (prefix split & `cache_control`) | *(pending)* | *(pending)* | *(pending)* | Pending Stage 1 |
| **Stage 3** | `I-35 Phase 1` (`A1 + B1/B2 + C1`) | *(pending)* | *(pending)* | *(pending)* | Pending Stage 2 |

### Production Rollback Procedure (< 2 min, Zero Data Loss)
*(Note per `AGENTS.md`: executing a production rollback requires explicit owner confirmation at the point of action.)*
1. Pick the target healthy digest from the ledger above (`Baseline 58502e5`, `Stage 1`, or `Stage 2`).
2. Update Coolify service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) compose image digest for the **4 application roles only** (`app`, `coordinator`, `worker`, `connector`) while keeping `postgresql`, `storage`, volumes, secrets, and env vars untouched (refer to the corresponding `C:\Entertainment\yuralume\backups\coolify-compose-pre-*.yml` snapshot).
3. Trigger Coolify deploy (`POST /api/v1/deploy?uuid=lg4wotyohbnhgs5y2mlhwb5z`), wait >= 25s, and verify:
   - All 6 Coolify services report `running:healthy`;
   - `GET https://yuralume.tototoproject.com/health` returns 3x HTTP 200 `{"status":"ok","site_settings_overlay":"db"}`;
   - `GET https://yuralume.tototoproject.com/api/v1/system/version` matches the target rollback commit.
4. For source rollback on `local/customizations`, use `git revert <commit>` (never force-push or drop commits).

### Cross-Stage Compatibility on Rollback
- **Prompt Studio overrides**: `chat/instructions_footer` retains exact variables `("response_format_instruction", "style_instruction")` and `chat/instructions_footer_style` retains `()` across all 3 stages, so stored DB overrides remain valid even if rolled back to `58502e5`.
- **Phase B `core_principles`**: lives purely in code/templates (writes no new DB keys) and automatically yields when `chat/instructions_footer` has an active admin override.
- **`I-35 Phase 1` `A1`**: window sizing (`_RECENT_MESSAGE_LIMIT` / `PROMPT_RAW_TAIL_MESSAGES`) is read-time configuration; existing `dialogue_checkpoints` rows remain valid in both directions.

### Immediate Rollback Triggers
- Any Coolify service fails to reach `running:healthy` or `/health` fails post-deploy checks;
- Any upstream LLM 400/422 payload rejection after Phase B (`system` role or `cache_control` shape rejected);
- Broken chat SSE streaming, tool-call JSON execution, image attachment delivery, or `MeteredChatModel` input-token undercounting;
- Playtest regression in character tone, `*...*` / texting formatting, or memory coherence.

---

## 11. Deployment Status & Ordered Implementation Checklist

**Deployment Status:** Approved — Stage 0 Rollback Plan recorded; executing Stage 1 (`I-37 Phase A`).

### Phase A Checklist (Track A — Zero Migration, Prompt & Section Cleanup)
- [ ] 1. Deduplicate image-delivery / AIRP narration by removing `sections/honesty.py` (`honesty_discipline`) from `SECTION_ORDER` and keeping `shared/role_boundary.txt` as single authority (preserving `tools_block.py` for non-chat callers).
- [ ] 2. Deduplicate vulnerability/retention prose in `register_guidance_base.txt` and `instructions_footer.txt`; split `instructions_footer.txt` line 5 into thematic bullets preserving `${response_format_instruction}` and `${style_instruction}`.
- [ ] 3. Merge `character_state` + `state_behavior` duplicate `0–100` number echo cleanly across normal/conflict/NSFW modes.
- [ ] 4. Fix 4 broken directional refs (`role_boundary.txt`, `state.py`, `dialogue.py`), drop dead `suppress_location` + guard empty `upcoming_days` in `schedule.py`, and remove duplicate `ctx.turn_register_profile` slot.
- [ ] 5. Run targeted unit + golden suites, review controlled golden snapshot diff (`ALLOW_PROMPT_GOLDEN_UPDATE=1`), run `atlas_check.py` / `fork_delta_check.py`, deploy Stage 1, and update §10 Rollback Ledger.

### Phase B Checklist (Track B — Prefix-Cache Boundary & Wire-Level Framing)
- [ ] 6. Split `emotional_overload_rules` (prefix) vs. `emotional_overload_trigger` (volatile), hoist invariant rules into `core_principles` with admin override guard, move `residue` to volatile zone, and place `birthday` + `tools` at the tail of `SECTION_ORDER`'s stable prefix.
- [ ] 7. Implement `PromptParts`, `assemble_parts()`, and `DefaultPromptContextBuilder.build_parts()` (keeping `build()` backward-compatible).
- [ ] 8. Extend `ChatModelPort` (`generate` / `generate_stream`) with optional `system_prompt: str | None = None` and update `MetadataCapturingChatModel`, `MeteredChatModel` (combined token metering), and `ScriptNormalizingChatModel`.
- [ ] 9. Update `AnthropicChatModel` (explicit `cache_control: {"type": "ephemeral"}`), `OpenAICompatibleChatModel` (Chat Completions + `merge_system_into_user` + Responses API), `CloudGatewayChatModel`, and `FakeChatModel`.
- [ ] 10. Wire `ChatService` (`build_parts()`, combined diagnostic trace recording, vision preparation strictly on `volatile_turn`).
- [ ] 11. Add Phase B structural + adapter wire tests, update `docs/atlas/change-map.md`, `FEATURE_MANUAL.md` / `FORK_DELTA.md` if applicable, and run full relevant suites + `atlas_check.py` / `fork_delta_check.py`.
- [ ] 12. Update `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` §4 (`B2`) if needed before starting `I-35` Phase 1 implementation, then commit, push, build, and deploy per `AGENTS.md`.
