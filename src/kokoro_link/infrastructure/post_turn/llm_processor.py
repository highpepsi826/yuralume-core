"""LLM-backed post-turn processor.

Sends a single prompt that asks the model to output both structured
memory items **and** character-state delta suggestions. This avoids a
separate inference call for the state engine while keeping the memory
extraction quality.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from datetime import date, datetime, timezone, tzinfo

from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.application.services.nsfw_mode import CONTENT_MODE_NSFW
from kokoro_link.contracts.active_llm import ActiveLLMProviderPort
from kokoro_link.contracts.clock import ensure_utc
from kokoro_link.contracts.llm import ChatModelPort
from kokoro_link.contracts.post_turn import (
    ArcAdjustmentSignal,
    EmotionEventCandidate,
    GoalAdjustmentSignal,
    OPEN_LOOP_UPDATE_ACTIONS,
    PROMISE_UPDATE_ACTIONS,
    OpenLoopCandidate,
    OpenLoopUpdate,
    OpenPromise,
    PeerMeetIntent,
    PostTurnProcessorPort,
    PostTurnResult,
    PromiseUpdate,
    ScheduleAdjustment,
    StateSuggestion,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import Message, MessageRole
from kokoro_link.domain.entities.memory_item import (
    PLAYER_KNOWLEDGE_SHARED,
    MemoryItem,
)
from kokoro_link.domain.entities.open_loop import OpenLoop
from kokoro_link.domain.entities.operator_profile import OperatorProfile
from kokoro_link.domain.entities.schedule import (
    DailySchedule,
    OPERATOR_CONFIRMED_SHARED_ROLE,
    OPERATOR_INVITE_PENDING_ROLE,
    OPERATOR_WISH_ROLE,
)
from kokoro_link.domain.entities.story_arc import StoryArc
from kokoro_link.domain.value_objects.actor import ParticipantRef
from kokoro_link.domain.value_objects.commitment import normalize_commitment_key
from kokoro_link.domain.value_objects.memory_kind import CANONICAL_KINDS, MemoryKind
from kokoro_link.domain.value_objects.ongoing_interaction import (
    BoundaryCrossing,
    StageCopresenceContext,
)
from kokoro_link.domain.value_objects.resolved_address import ResolvedAddress
from kokoro_link.domain.value_objects.timezone import timezone_for_id, to_timezone
from kokoro_link.infrastructure.prompt.operator_language import (
    render_operator_language_lines,
)
from kokoro_link.infrastructure.prompt.player_persona_note_lines import (
    render_player_persona_note_lines,
)
from kokoro_link.infrastructure.prompt.timing_utils import (
    render_current_time_fact_lines,
    render_date_anchor_lines,
)
from kokoro_link.infrastructure.observability.runtime_diagnostics import event as diag_event
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.llm_output import extract_object_outcome, log_parse_outcome

_LOGGER = logging.getLogger(__name__)

_MAX_CONTENT_CHARS = 400
_MAX_TAGS = 5
_MAX_TAG_CHARS = 40
_MAX_ITEMS = 6
_MAX_INTENT_CHARS = 140
_MAX_PARTICIPANTS = 6
_MAX_PARTICIPANT_NAME_CHARS = 60
_MAX_PARTICIPANT_ROLE_CHARS = 40
_MAX_LOCATION_CHARS_MEMORY = 120
_ALLOWED_PARTICIPANT_KINDS = frozenset({"operator", "character", "npc"})

_ALLOWED_KINDS = {kind.value for kind in CANONICAL_KINDS}

_DELTA_CLAMP = 20  # max absolute value for a single-turn delta

_MAX_ADJUSTMENTS = 6
_MAX_DESC_CHARS = 120
_MAX_CATEGORY_CHARS = 40
_MAX_LOCATION_CHARS = 80
_MAX_REASON_CHARS = 120
_ALLOWED_ADJUSTMENT_ACTIONS = {"add", "remove", "modify"}

_MAX_ARC_ADJUSTMENTS = 2
_MAX_ARC_TITLE_CHARS = 80
_MAX_ARC_SUMMARY_CHARS = 400
_ALLOWED_ARC_ACTIONS = {
    "advance_beat", "delay_beat", "modify_beat", "insert_beat",
    "mark_realized", "skip_beat",
}
_ALLOWED_ARC_TENSIONS = {"setup", "rising", "climax", "falling", "resolution"}
_MAX_ARC_SHIFT_DAYS = 14

_MAX_HISTORY_TURNS = 6
_MAX_HISTORY_CHARS_PER_TURN = 300


class LLMPostTurnProcessor(PostTurnProcessorPort):
    def __init__(
        self,
        *,
        provider: ActiveLLMProviderPort | None = None,
        model: ChatModelPort | None = None,
        feature_key: str | None = None,
        local_tz: tzinfo = timezone.utc,
    ) -> None:
        """Accept either a live ``provider`` (preferred — honours the
        operator's UI model pick per-call) or a fixed ``model`` (for
        tests that want a single deterministic backend). Exactly one
        must be supplied.

        ``feature_key`` enables per-feature routing (usually
        ``FEATURE_POST_TURN``). The container passes it when wiring
        the live provider; tests using a fixed model leave it ``None``.
        """
        self._resolver = ModelResolver(
            provider=provider, model=model, feature_key=feature_key,
        )
        self._local_tz = local_tz

    async def process(
        self,
        *,
        character: Character,
        conversation_id: str,
        user_message: str,
        assistant_message: str,
        recent_messages: list[Message] | None = None,
        active_schedule: DailySchedule | None = None,
        active_arc: StoryArc | None = None,
        upcoming_schedules: list[DailySchedule] | None = None,
        active_goals: list[object] | None = None,
        operator: OperatorProfile | None = None,
        now: datetime | None = None,
        content_mode: str = "normal",
        peer_context_lines: list[str] | None = None,
        resolved_player_address: ResolvedAddress | None = None,
        player_persona_note: str = "",
        disclosure_candidates: list[MemoryItem] | None = None,
        boundary_crossing: BoundaryCrossing | None = None,
        stage_copresence: StageCopresenceContext | None = None,
        open_promises: list[OpenPromise] | None = None,
        active_open_loops: list[OpenLoop] | None = None,
    ) -> PostTurnResult:
        # Short-circuit when the operator picked the fake provider —
        # fake emits deterministic text that won't parse as the JSON
        # memory schema and would pollute storage with nothing useful.
        if await self._resolver.is_fake(character=character):
            return PostTurnResult()
        candidates = tuple(disclosure_candidates or ())
        resolved_open_loops = tuple(active_open_loops or ())
        resolved_local_tz = _operator_timezone(operator, self._local_tz)
        prompt = _build_prompt(
            character=character,
            user_message=user_message,
            assistant_message=assistant_message,
            recent_messages=recent_messages or [],
            active_schedule=active_schedule,
            active_arc=active_arc,
            upcoming_schedules=upcoming_schedules,
            active_goals=active_goals,
            operator=operator,
            local_tz=resolved_local_tz,
            now=now,
            content_mode=content_mode,
            peer_context_lines=peer_context_lines or [],
            resolved_player_address=resolved_player_address,
            player_persona_note=player_persona_note,
            disclosure_candidates=candidates,
            boundary_crossing=boundary_crossing,
            stage_copresence=stage_copresence,
            open_promises=tuple(open_promises or ()),
            active_open_loops=resolved_open_loops,
        )
        try:
            raw = await self._resolver.generate(prompt, character=character)
        except Exception:
            _LOGGER.exception("Post-turn LLM call failed")
            return PostTurnResult()

        all_schedules = [active_schedule, *(upcoming_schedules or [])]
        known_ids = {a.id for schedule in all_schedules if schedule is not None for a in schedule.activities}
        activity_keys: dict[str, set[str]] = {}
        for schedule in all_schedules:
            if schedule is None:
                continue
            for activity in schedule.activities:
                if activity.commitment_key:
                    activity_keys.setdefault(activity.commitment_key, set()).add(activity.id)
        # I-19 Part 2 -- which known ids live on a *future* day. Only a
        # ``remove`` may carry that day through to ``apply_adjustments``.
        future_activity_dates = {
            a.id: schedule.date.isoformat()
            for schedule in (upcoming_schedules or [])
            if schedule is not None
            for a in schedule.activities
        }
        known_beat_ids = (
            {b.id for b in active_arc.beats if b.status in {"pending", "active"}}
            if active_arc is not None
            else set()
        )
        beat_keys: dict[str, set[str]] = {}
        if active_arc is not None:
            for beat in active_arc.beats:
                if beat.status in {"pending", "active"} and beat.commitment_key:
                    beat_keys.setdefault(beat.commitment_key, set()).add(beat.id)
        goal_keys: dict[str, set[str]] = {}
        for goal in active_goals or []:
            key = getattr(goal, "commitment_key", None)
            if key and getattr(getattr(goal, "status", None), "value", None) == "active":
                goal_keys.setdefault(key, set()).add(goal.id)
        return _parse_response(
            raw,
            character_id=character.id,
            conversation_id=conversation_id,
            user_message=user_message,
            assistant_message=assistant_message,
            known_activity_ids=known_ids,
            activity_key_ids=activity_keys,
            known_beat_ids=known_beat_ids,
            beat_key_ids=beat_keys,
            goal_key_ids=goal_keys,
            known_peer_lines=peer_context_lines or [],
            # KB8 — the candidate set is the ceiling on the verdict, and
            # it is enforced here rather than only at the call site so
            # the port can never hand back an id the prompt never showed.
            known_disclosure_ids={item.id for item in candidates},
            open_promises=tuple(open_promises or ()),
            active_open_loops=resolved_open_loops,
            local_tz=resolved_local_tz,
            future_activity_dates=future_activity_dates,
        )

def _build_prompt(
    *,
    character: Character,
    user_message: str,
    assistant_message: str,
    recent_messages: list[Message],
    active_schedule: DailySchedule | None = None,
    active_arc: StoryArc | None = None,
    upcoming_schedules: list[DailySchedule] | None = None,
    active_goals: list[object] | None = None,
    operator: OperatorProfile | None = None,
    local_tz: tzinfo = timezone.utc,
    now: datetime | None = None,
    content_mode: str = "normal",
    peer_context_lines: list[str] | None = None,
    resolved_player_address: ResolvedAddress | None = None,
    player_persona_note: str = "",
    disclosure_candidates: "tuple[MemoryItem, ...]" = (),
    boundary_crossing: BoundaryCrossing | None = None,
    stage_copresence: StageCopresenceContext | None = None,
    open_promises: "tuple[OpenPromise, ...]" = (),
    active_open_loops: "tuple[OpenLoop, ...]" = (),
) -> str:
    state = character.state
    ref_now = ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    today = to_timezone(ref_now, local_tz).date()
    schedule_section = "\n".join(
        _render_schedule_context(active_schedule, local_tz=local_tz, upcoming=upcoming_schedules or []),
    )
    arc_section = "\n".join(
        _render_arc_context(
            active_arc,
            today=today,
        ),
    )
    history_section = "\n".join(
        _render_history(recent_messages, character_name=character.name),
    )
    operator_lines = [
        # Player-visible state fields (emotion word, current_intent) must
        # follow the operator's content language — same fact injected in
        # every other operator-visible LLM job (see operator_language.py).
        *render_operator_language_lines(
            operator.primary_language if operator is not None else None,
        ),
        *_render_operator_context(operator, resolved_player_address),
        *render_current_time_fact_lines(ref_now, local_tz),
        # Absolute-date discipline (COMMITMENT_LIFECYCLE_AND_FRESHNESS
        # P3): everything this processor writes lands in long-term state
        # and is re-read days later, so the template forbids bare
        # relative time words. The model can only obey that if it can do
        # the conversion — this table is the arithmetic it needs.
        *render_date_anchor_lines(
            ref_now,
            local_tz,
            language_tag=(
                operator.primary_language if operator is not None else None
            ),
        ),
        *_render_content_mode_context(content_mode),
        # Extraction reads the declaration as a *stop* list, not as
        # material: the same text is injected into every reply prompt
        # already, so a memory row repeating it is pure duplication that
        # will still be there long after the player rewrites the note.
        *_render_player_persona_note_context(player_persona_note),
        *(peer_context_lines or []),
    ]
    operator_section = "\n".join(operator_lines)
    if boundary_crossing is not None:
        resolved_boundary_section = "\n".join(
            _render_boundary_crossing_section(boundary_crossing, local_tz=local_tz),
        )
        resolved_boundary_rule = _BOUNDARY_CROSSING_RULE
    elif stage_copresence is not None:
        resolved_boundary_section = "\n".join(
            _render_stage_copresence_section(stage_copresence, local_tz=local_tz),
        )
        resolved_boundary_rule = _STAGE_COPRESENCE_RULE
    else:
        resolved_boundary_section = ""
        resolved_boundary_rule = ""
    prompt = get_default_loader().render(
        "post_turn/processor",
        character_name=character.name,
        character_summary=character.summary,
        character_personality=", ".join(character.personality) if character.personality else "（未設定）",
        character_boundaries=", ".join(character.boundaries) if character.boundaries else "（未設定）",
        state_emotion=state.emotion,
        state_affection=state.affection,
        state_fatigue=state.fatigue,
        state_trust=state.trust,
        state_energy=state.energy,
        operator_section=operator_section,
        history_section=history_section,
        schedule_section=schedule_section,
        boundary_section=resolved_boundary_section,
        promise_section="\n".join(
            _render_open_promise_section(open_promises, local_tz=local_tz),
        ),
        open_loop_section="\n".join(
            _render_open_loop_section(active_open_loops, local_tz=local_tz),
        ),
        boundary_rule=resolved_boundary_rule,
        arc_section=arc_section,
        disclosure_section="\n".join(
            _render_disclosure_section(disclosure_candidates),
        ),
        user_message=user_message,
        assistant_message=assistant_message,
        kinds_hint=", ".join(sorted(_ALLOWED_KINDS)),
        max_adjustments=_MAX_ADJUSTMENTS,
        max_arc_shift_days=_MAX_ARC_SHIFT_DAYS,
        max_arc_adjustments=_MAX_ARC_ADJUSTMENTS,
    )
    if peer_context_lines:
        prompt += _peer_meet_intent_extension(character_name=character.name)
    return prompt


_BOUNDARY_CROSSING_RULE = (
    "例外：上方出現「互動跨越行程邊界」區段時，依該區段的說明判斷並輸出。"
)
"""Spliced into the ``schedule_adjustments`` rule only when the section is
present, so a turn without a crossing renders the template exactly as before."""

_STAGE_COPRESENCE_RULE = (
    "例外：上方出現「目前正在同場互動」區段時，依該區段的說明判斷並輸出。"
)
"""Spliced into the ``schedule_adjustments`` rule only on a live stage turn
whose current activity is not yet marked ``operator_confirmed_shared``."""

BOUNDARY_DEFAULT_SHARED_MINUTES = 30
"""When the model cannot estimate how long the shared time will last."""


def _render_stage_copresence_section(
    stage_copresence: StageCopresenceContext | None,
    *,
    local_tz: tzinfo,
) -> list[str]:
    """I-21 phase 3 (Direction A) -- ask post-turn to align the current slot
    on a live ``stage`` (co-presence) turn even without a streak crossing."""
    if stage_copresence is None:
        return []

    def _hm(moment: datetime) -> str:
        return to_timezone(moment, local_tz).strftime("%H:%M")

    current = stage_copresence.current_activity
    location_label = (current.location or "").strip() or "未指定"
    minutes = BOUNDARY_DEFAULT_SHARED_MINUTES
    return [
        "",
        "",
        "目前正在同場互動（面對面共處）：",
        f"- 現在是 {_hm(stage_copresence.judged_at)}，你們正處於同場互動（面對面共處）。",
        f"- 行程上原定 {_hm(current.start_at)}–{_hm(current.end_at)} 要"
        f"「{current.description}」（id={current.id}，地點：{location_label}），"
        "目前標記為角色獨處或尚未確認共同參與。",
        "請依對話內容判斷並用 schedule_adjustments 反映現場實際情況：",
        "- 對方一起加入原定活動：對該 id 輸出 modify，把 operator_involvement 填成",
        '  "operator_confirmed_shared"（必要時一併更新 description／location）。',
        "- 兩人此刻正在現場一起做別的事、沒照原定獨處行程走：",
        f"  新增一筆 add，時段從 {_hm(stage_copresence.judged_at)}（或對話顯示的實際開始時間）"
        f"到你估計這段共處會持續到的時間（不確定就估到現在之後 {minutes} 分鐘），",
        "  描述你們實際在做的事，operator_involvement 填 "
        '"operator_confirmed_shared"，location 填寫實際共處地點（不可填「線上聊天」）；',
        "  並對原定活動輸出 modify（延後或縮短）或 remove（這次不做了）。",
        "  這兩者一定要擇一輸出：若新增段與原定活動起點相同卻未 modify／remove，原定活動會把新增段擠掉。",
        "- 對話顯示角色實際上正獨自進行該活動（例如關門洗澡），或看不出來：不需要調整，給空陣列。",
    ]


def _render_boundary_crossing_section(
    crossing: BoundaryCrossing | None,
    *,
    local_tz: tzinfo,
) -> list[str]:
    """I-21 phase 2 -- ask explicitly for a schedule write-back.

    Empty when the turn's interaction did not cross a schedule boundary, so
    the rendered prompt is byte-identical to the one without this feature
    (the template places the placeholder on the schedule section's own line).
    All times are the turn's own, in the operator's local timezone.
    """
    if crossing is None:
        return []

    def _hm(moment: datetime) -> str:
        return to_timezone(moment, local_tz).strftime("%H:%M")

    current = crossing.current_activity
    before = crossing.activity_at_streak_start
    started = (
        f"當時的活動是「{before.description}」。"
        if before is not None
        else "當時行程上沒有安排活動。"
    )
    minutes = BOUNDARY_DEFAULT_SHARED_MINUTES
    return [
        "",
        "",
        "互動跨越行程邊界：",
        f"- 你們從 {_hm(crossing.streak_started_at)} 起一直在互動，{started}",
        f"- 行程上原定 {_hm(current.start_at)}–{_hm(current.end_at)} 要"
        f"「{current.description}」（id={current.id}），現在是 {_hm(crossing.judged_at)}。",
        "請依對話內容判斷並用 schedule_adjustments 反映實際情況：",
        "- 角色還沒去做原定活動、仍和對方在一起：",
        f"  新增一筆 add，時段從 {_hm(current.start_at)} 到你估計這段共處會持續到的時間"
        f"（不確定就估到現在之後 {minutes} 分鐘），描述你們實際在做的事，",
        '  operator_involvement 填 "operator_confirmed_shared"；',
        "  原定活動若只是延後，對它輸出 modify 改到之後的時段；若這次不做了，輸出 remove。",
        "  這兩者一定要擇一輸出：原定活動留在原時段的話，新增的那筆會被它擠掉。",
        "- 角色已經在對話裡動身去做原定活動：不需要調整，給空陣列。",
        "- 對方一起加入了原定活動：對該 id 輸出 modify，把 operator_involvement 填成",
        '  "operator_confirmed_shared"。',
        "- 看不出來：不要調整。",
    ]


PROMISE_SHORT_ID_CHARS = 8
"""Length of the id prefix shown to the model for an open promise."""

_MAX_OPEN_PROMISES_SHOWN = 8
_MAX_PROMISE_UPDATES = 6


def _promise_short_id(promise: OpenPromise) -> str:
    return promise.id[:PROMISE_SHORT_ID_CHARS]


def _render_open_promise_section(
    promises: "tuple[OpenPromise, ...]",
    *,
    local_tz: tzinfo,
) -> list[str]:
    """I-19 -- the character's still-queued promises, plus the rules for
    reporting which of them this conversation already settled.

    Empty when there is none, so the rendered prompt is byte-identical to
    the one without this feature (the template places the placeholder on
    the boundary section's own line).
    """
    if not promises:
        return []
    lines = [
        "",
        "",
        "尚未發送的約定訊息（角色答應過、時間到了系統會自動發出；id 供 promise_updates 引用）：",
    ]
    for promise in promises[:_MAX_OPEN_PROMISES_SHOWN]:
        when = to_timezone(promise.scheduled_for, local_tz).strftime("%Y-%m-%d %H:%M")
        media = "｜含需要真的送出的照片／圖片" if promise.has_media_obligation else ""
        lines.append(
            f"- id={_promise_short_id(promise)} {when}｜{promise.intent}{media}"
        )
    lines.extend([
        "",
        "請依「近期對話脈絡」和本輪對話，額外輸出欄位 promise_updates（JSON 陣列，預設空陣列 []）：",
        "- 預設不動。只有對話**明確顯示**某筆約定已完成、已不需要或要改時間時，才輸出一筆。",
        "- 每筆欄位：promise_id（必須是上方清單的 id，否則該筆被忽略）、action、"
        "scheduled_for_iso（僅 rescheduled）、reason（一句話）。",
        "- action 只能是：",
        "  - fulfilled：這件事在對話中已經完成（兩人已經實際開始約好的那件事、"
        "已經提醒過、已經回報過）。玩家只是傳了一句話、或只是提到這件事，不算。",
        "  - cancelled：這件事已不需要了（對方說不用了、前提已不存在，例如已經起床）。",
        "  - rescheduled：同一件事改到另一個時間；scheduled_for_iso 填新的完整時間"
        "（`YYYY-MM-DDTHH:MM`，角色所在時區，必須是未來，禁止相對詞）。",
        "- 標示「含需要真的送出的照片／圖片」的約定不可輸出 fulfilled（照片必須真的送出），"
        "只能 cancelled 或 rescheduled。",
        "- 約定改期時，請輸出 rescheduled，不要另外在 message_promises 重寫一筆同樣的約定。",
        "- 行程對齊：若某筆見面型約定被判為 fulfilled（提早開始了）：今日行程裡有對應的共同活動，"
        "就對該 activity_id 在 schedule_adjustments 輸出 modify，把 start 改成實際開始的時間；"
        '今日行程沒有對應活動，就 add 一筆從現在起的共同活動，operator_involvement 填 '
        '"operator_confirmed_shared"。',
    ])
    return lines


OPEN_LOOP_SHORT_ID_CHARS = 8
"""Length of the id prefix shown to the model for an active open loop."""

_MAX_OPEN_LOOPS_SHOWN = 5
_MAX_NEW_OPEN_LOOPS = 2
_MAX_OPEN_LOOP_UPDATES = 5


def _open_loop_short_id(loop: OpenLoop) -> str:
    return loop.id[:OPEN_LOOP_SHORT_ID_CHARS]


def _render_open_loop_section(
    active_loops: "tuple[OpenLoop, ...]",
    *,
    local_tz: tzinfo,
) -> list[str]:
    """I-35 Phase 2B -- active player open loops for lifecycle tracking.

    Empty when there is none, keeping prompts without open loops concise.
    """
    if not active_loops:
        return []
    lines = [
        "",
        "",
        "進行中的使用者近況／開放話題（id 供 open_loop_updates 引用）：",
    ]
    for loop in active_loops[:_MAX_OPEN_LOOPS_SHOWN]:
        when = to_timezone(loop.follow_up_after, local_tz).strftime(
            "%Y-%m-%d %H:%M",
        )
        lines.append(
            f"- id={_open_loop_short_id(loop)} status={loop.status} "
            f"追問最早={when}｜主題={loop.topic}｜脈絡={loop.context_note}",
        )
    lines.extend([
        "",
        "請依對話脈絡額外輸出欄位 open_loop_updates（JSON 陣列，預設空陣列 []）：",
        "- 預設不動。只有對話明確符合下列條件時才輸出一筆：",
        "- 每筆欄位：loop_id（必須是上方清單 id）、action、reason（一句話）。",
        "- action 只能是：",
        "  - asked：該筆原本 status=open，且「角色剛才的回覆」確實主動關懷／問了這件事。",
        "  - resolved：對方已經在本輪說出這件事的結果或進度（無論是否被問到）。",
        "  - dismissed：這件事已取消、改成不重要，或對方明確表示別再問了。",
    ])
    return lines


_MAX_DISCLOSURE_CANDIDATES = 8
"""Ceiling on the candidate list. The chat prompt injects at most
``_MEMORY_PROMPT_TOP_K`` memories in the first place, so this is a
belt-and-braces bound rather than a real filter — it exists so a caller
that ever hands over an unfiltered pool can't turn this section into the
longest part of the prompt."""

_MAX_DISCLOSURE_CONTENT_CHARS = 120
"""Enough to recognise which memory a line refers to. The model is
matching the reply against these, not reasoning from them, so a
truncated tail costs nothing and a full one would crowd out the
dialogue this pass is actually here to read."""


def _render_disclosure_section(
    candidates: "tuple[MemoryItem, ...]",
) -> list[str]:
    """KB8 — the private memories this turn's reply prompt carried.

    Returns ``[]`` when there are none, which renders the template
    placeholder as an empty string: the field's rules stay in the
    template (so they are reviewable and overridable like every other
    rule) while the *data* only appears on turns that have any. An
    always-present empty list would be an invitation to populate it.

    Ids are printed verbatim because the model's whole job here is to
    hand a subset of them back. Content is included — abbreviated —
    because an id alone gives it nothing to match the reply against.
    """
    if not candidates:
        return []
    lines = [
        "",
        "玩家還不知道的記憶（本輪已放進角色的回想區；id 供 disclosed_memory_ids 引用）：",
    ]
    for item in candidates[:_MAX_DISCLOSURE_CANDIDATES]:
        content = (item.content or "").strip()
        if len(content) > _MAX_DISCLOSURE_CONTENT_CHARS:
            content = content[:_MAX_DISCLOSURE_CONTENT_CHARS] + "…"
        lines.append(f"- id={item.id}｜{content}")
    return lines


def _render_player_persona_note_context(note: str) -> list[str]:
    """The declaration plus the one line that makes it a dedupe rule."""
    lines = render_player_persona_note_lines(note)
    if not lines:
        return []
    return [
        *lines,
        "- 玩家自述設定已由系統長期供給，其中已載明的事實不需再抽成記憶。",
    ]


def _peer_meet_intent_extension(*, character_name: str) -> str:
    return (
        "\n\n額外輸出欄位：peer_meet_intents。\n"
        "- 即使上方 baseline 範例沒有列出，也請在 JSON 物件中加入 "
        '"peer_meet_intents" 欄位；沒有明確約定時給空陣列 []。\n'
        "- 只在使用者明確要求或確認，且角色也答應/接下，要讓"
        f"{character_name} 與上方已知角色名冊中的某一位碰面時產出。\n"
        "- 不要為模糊的「改天見」「有空找她」產出；必須有明確 peer，"
        "且能推得日期或最早時間。\n"
        "- 每筆欄位：peer_character_id, peer_name, desired_after_iso, topic, source_text。\n"
        "- peer_character_id 必須使用上方名冊的 id；若只知道名字，請先對到名冊中的 id。\n"
        "- desired_after_iso 使用 ISO-8601；若只說日期（例如明天），用該日 00:00。"
        "禁止輸出「明天」「下午」等相對詞。\n"
        "- topic 是要帶進碰面對話的自然語言話題或約定理由。\n"
        "- 同一輪最多 1 筆；寧可漏掉，不要誤判。\n"
    )




def _render_history(
    messages: list[Message], *, character_name: str,
) -> list[str]:
    if not messages:
        return ["", "近期對話脈絡：（無）"]
    tail = messages[-_MAX_HISTORY_TURNS:]
    lines = ["", "近期對話脈絡（較早 → 較新，不含本輪）："]
    for msg in tail:
        content = (msg.content or "").strip()
        if not content:
            continue
        if len(content) > _MAX_HISTORY_CHARS_PER_TURN:
            content = content[: _MAX_HISTORY_CHARS_PER_TURN] + "…"
        label = "使用者" if msg.role == MessageRole.USER else character_name
        lines.append(f"- {label}：{content}")
    if len(lines) == 2:
        lines.append("- （無有效內容）")
    return lines


def _render_operator_context(
    operator: OperatorProfile | None,
    resolved: "ResolvedAddress | None" = None,
) -> list[str]:
    """Render the operator-identity block injected near the top of the
    extractor prompt.

    Phase 1 of the world-system roadmap: when the operator has saved a
    real name, the extractor is told to write memory ``content`` using
    that name (e.g. "艾力說他住在東京") instead of the generic
    "使用者". When no real name is set, returns an empty list so the
    legacy "使用者" wording in the example output still reads
    correctly. This is the minimal change that lets memories carry
    cross-character disambiguation without rewriting every example
    string in the prompt.

    When a ``resolved`` player address is supplied (the bidirectional
    address resolver, run by the caller with seed + persona + profile in
    hand), its primary term names the operator in memory content — so a
    per-character seed name outranks a raw platform/OAuth display name,
    and the lower-precedence names ride along as 別稱 so memories under an
    older name still resolve to the same person. Falls back to the legacy
    display-name rendering when no resolver result is passed (keeps
    non-chat callers untouched)."""
    if resolved is not None and not resolved.is_fallback:
        name = resolved.primary
        aliases: tuple[str, ...] = resolved.aliases
        pronouns = operator.pronouns if operator is not None else None
    elif operator is not None and operator.has_real_name():
        name = operator.display_name
        aliases = operator.aliases
        pronouns = operator.pronouns
    else:
        return []
    lines = [
        "",
        "對方身份（即下方對話中標記為「使用者」的那個人，請在 memory content 用這個稱呼）：",
        f"- 稱呼：{name}",
    ]
    if aliases:
        lines.append(f"- 別稱：{', '.join(aliases)}")
    if pronouns:
        lines.append(f"- 代名詞：{pronouns}")
    lines.append(
        f"在記憶 content 中請直接用「{name}」（或其別稱）"
        f"代替「使用者」一詞，例：「{name}說他住在東京」、"
        f"「{name}今天嘲笑我的興趣」。"
        "這樣未來其他角色檢索到這筆記憶時也能正確指認是誰。",
    )
    return lines


def _render_arc_context(arc: StoryArc | None, *, today: date) -> list[str]:
    if arc is None or not arc.beats:
        return ["", "劇情主軸：（無或尚未建立）"]
    lines = [
        "",
        f"劇情主軸「{arc.title}」：{arc.premise}",
        "尚未發生的 beat（供 arc_adjustments 引用的 id 清單；含推進事實）：",
    ]
    pending = [b for b in arc.beats if b.status == "pending"]
    if not pending:
        lines.append("- （所有 beat 都已實現或跳過）")
        return lines
    for beat in pending:
        overdue_days = max(0, (today - beat.scheduled_date).days)
        last_attempt = (
            beat.last_play_attempt_at.isoformat(timespec="minutes")
            if beat.last_play_attempt_at is not None else "無"
        )
        result = beat.last_play_attempt_result or "無"
        push = beat.last_play_push_intensity or "尚未嘗試"
        scene_type = f"｜場景類型={beat.scene_type}"
        required = f"｜必演={'是' if beat.required else '否'}"
        cast = (
            f"｜出場={ '、'.join(beat.scene_characters) }"
            if beat.scene_characters else ""
        )
        location = f"｜地點={beat.location}" if beat.location else ""
        question = (
            f"｜戲劇問題={beat.dramatic_question}"
            if beat.dramatic_question else ""
        )
        lines.append(
            f"- id={beat.id} {beat.scheduled_date.isoformat()} "
            f"[{beat.tension}] {beat.title}｜已延={overdue_days}天"
            f"｜嘗試={beat.play_attempt_count}次｜上次={last_attempt}"
            f"｜上次結果={result}｜上次力道={push}"
            f"{scene_type}{required}{cast}{location}{question}"
        )
    return lines


def _render_content_mode_context(content_mode: str) -> list[str]:
    if content_mode != CONTENT_MODE_NSFW:
        return []
    return [
        "",
        "內容流向模式：NSFW mode（使用者手動開啟的暫時模式）。",
        "- 記憶必須 born-safe：只保留情感、關係進展、界線、信任、里程碑與情緒餘韻。",
        "- 不要記錄露骨、煽情、可重建原場面的細節；不要引用露骨原文。",
        "- 若需要記住事件，用模糊且可放入一般模型 context 的寫法，例如「共度了一段親密時光」「關係更進一步」。",
        "- 另外必須保留一個不含露骨細節的事實：雙方之間已經發生過何種程度的親密"
        "（例如：已經接吻、已經有過性關係、已經同床）。這一條要寫清楚，"
        "因為它決定下一次互動的起點。",
    ]


def _render_schedule_context(
    schedule: DailySchedule | None,
    *,
    local_tz: tzinfo,
    upcoming: list[DailySchedule] | None = None,
) -> list[str]:
    if schedule is None or not schedule.activities:
        return [
            "",
            "今日行程：（尚未建立）",
        ]
    lines = ["", "今日行程（供 schedule_adjustments 引用的 id 清單）："]
    for activity in schedule.activities:
        start = to_timezone(activity.start_at, local_tz).strftime("%H:%M")
        end = to_timezone(activity.end_at, local_tz).strftime("%H:%M")
        loc = f"｜{activity.location}" if activity.location else ""
        character_names = [
            ref.display_name
            for ref in activity.participant_refs
            if ref.actor_kind == "character" and ref.display_name
        ]
        companion_names = character_names or list(activity.companion_names)
        companions = (
            f"｜一起：{ '、'.join(companion_names) }"
            if companion_names else ""
        )
        lines.append(
            f"- id={activity.id} {start}-{end} {activity.description}"
            f"（{activity.category}{loc}{companions}）"
        )
    for future in upcoming or []:
        lines.append(f"未來行程 {future.date.isoformat()}（只可引用已驗證 id）：")
        for activity in future.activities:
            start = to_timezone(activity.start_at, local_tz).strftime("%H:%M")
            end = to_timezone(activity.end_at, local_tz).strftime("%H:%M")
            key = f"｜commitment_key={activity.commitment_key}" if activity.commitment_key else ""
            lines.append(f"- id={activity.id} {start}-{end} {activity.description}{key}")
    return lines


def _render_goal_context(goals: list[object]) -> list[str]:
    lines = ["", "進行中的中期目標（只可引用已驗證 goal_id/commitment_key）："]
    found = False
    for goal in goals:
        if getattr(getattr(goal, "status", None), "value", None) != "active":
            continue
        found = True
        key = f"｜commitment_key={goal.commitment_key}" if getattr(goal, "commitment_key", None) else ""
        lines.append(f"- id={goal.id} {goal.content}{key}")
    if not found:
        lines.append("- （無）")
    return lines


def _operator_timezone(
    operator: OperatorProfile | None,
    fallback: tzinfo,
) -> tzinfo:
    if operator is None:
        return fallback
    try:
        return timezone_for_id(getattr(operator, "timezone_id", None))
    except ValueError:
        return fallback


def _parse_response(
    raw: str,
    *,
    character_id: str,
    conversation_id: str,
    user_message: str | None = None,
    assistant_message: str | None = None,
    known_activity_ids: set[str] | None = None,
    activity_key_ids: dict[str, set[str]] | None = None,
    known_beat_ids: set[str] | None = None,
    beat_key_ids: dict[str, set[str]] | None = None,
    goal_key_ids: dict[str, set[str]] | None = None,
    known_peer_lines: list[str] | None = None,
    known_disclosure_ids: set[str] | None = None,
    open_promises: "tuple[OpenPromise, ...]" = (),
    active_open_loops: "tuple[OpenLoop, ...]" = (),
    local_tz: tzinfo = timezone.utc,
    future_activity_dates: dict[str, str] | None = None,
) -> PostTurnResult:
    # This processor asks for the single largest JSON object any prompt
    # in the codebase requests — memories, state, schedule, arc and
    # promises in one reply — which makes it the site most likely to be
    # cut off by ``max_tokens``. Truncation repair therefore buys back
    # the fields that *did* arrive instead of dropping the whole turn's
    # extraction; the per-field validation below is unchanged and still
    # discards anything half-formed.
    outcome = extract_object_outcome(raw)
    log_parse_outcome(_LOGGER, outcome, site="post_turn.llm_processor")
    obj = outcome.value
    if obj is None:
        return PostTurnResult()

    memories = _parse_memories(
        obj.get("memories"),
        character_id=character_id,
        conversation_id=conversation_id,
        user_message=user_message,
        assistant_message=assistant_message,
    )
    state_suggestion = _parse_state(obj.get("state"))
    adjustments = _parse_adjustments(
        obj.get("schedule_adjustments"),
        known_activity_ids=known_activity_ids or set(),
        activity_key_ids=activity_key_ids or {},
        future_activity_dates=future_activity_dates or {},
    )
    arc_adjustments = _parse_arc_adjustments(
        obj.get("arc_adjustments"),
        known_beat_ids=known_beat_ids or set(),
        beat_key_ids=beat_key_ids or {},
    )
    message_promises = _parse_message_promises(obj.get("message_promises"))
    promise_updates = _parse_promise_updates(
        obj.get("promise_updates"), open_promises=open_promises,
    )
    new_open_loops = _parse_new_open_loops(
        obj.get("new_open_loops"), local_tz=local_tz,
    )
    open_loop_updates = _parse_open_loop_updates(
        obj.get("open_loop_updates"), active_open_loops=active_open_loops,
    )
    goal_adjustments = _parse_goal_adjustments(obj.get("goal_adjustments"), goal_key_ids=goal_key_ids or {})
    peer_ids, peer_names = _known_peers_from_lines(known_peer_lines or [])
    peer_meet_intents = _parse_peer_meet_intents(
        obj.get("peer_meet_intents"),
        known_peer_ids=peer_ids,
        known_peer_name_to_id=peer_names,
    )
    emotion_events = _parse_emotion_events(obj.get("emotion_events"))
    address_changes = _parse_address_changes(
        obj.get("address_changes"), user_message=user_message,
    )
    disclosed_memory_ids = _parse_disclosed_memory_ids(
        obj.get("disclosed_memory_ids"),
        known_ids=known_disclosure_ids or set(),
    )
    return PostTurnResult(
        memories=memories,
        state_suggestion=state_suggestion,
        schedule_adjustments=adjustments,
        arc_adjustments=arc_adjustments,
        message_promises=message_promises,
        promise_updates=promise_updates,
        new_open_loops=new_open_loops,
        open_loop_updates=open_loop_updates,
        goal_adjustments=goal_adjustments,
        peer_meet_intents=peer_meet_intents,
        emotion_events=emotion_events,
        address_changes=address_changes,
        disclosed_memory_ids=disclosed_memory_ids,
    )


def _parse_disclosed_memory_ids(
    raw: Any, *, known_ids: set[str],
) -> list[str]:
    """KB8 — read the disclosure verdict, bounded by what was injected.

    Two rules, both of which exist because the value being written is
    hard to walk back (a ``disclosed`` memory stops being introduced):

    * **allow-list, not validation.** An id outside ``known_ids`` is
      dropped without a lookup. Anything else — including "check whether
      it exists and flip it if so" — lets a hallucinated but real id
      mark an untold memory as told.
    * **order and uniqueness from the caller's set, not the model's
      reply.** Duplicates collapse; the result is a plain list so the
      caller can log exactly what it is about to flip.

    A non-list reply (a bare string, an object, an absent field) yields
    ``[]`` — the shape was wrong, so there is no verdict, and no verdict
    means no flip.
    """
    if not isinstance(raw, list) or not known_ids:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for entry in raw:
        if not isinstance(entry, str):
            continue
        item_id = entry.strip()
        if item_id in seen or item_id not in known_ids:
            continue
        seen.add(item_id)
        out.append(item_id)
    return out


_MAX_MESSAGE_PROMISES = 2
"""Cap on message-promise extraction per turn. A single chat turn very
rarely produces more than one promise; >2 is almost always the model
over-emitting (e.g. converting every future-tense verb into a promise).
Beyond the cap we drop silently."""

_MAX_PEER_MEET_INTENTS = 1


def _known_peers_from_lines(lines: list[str]) -> tuple[set[str], dict[str, str]]:
    ids: set[str] = set()
    names: dict[str, str] = {}
    for line in lines:
        fragments = [part.strip(" -") for part in line.split("|")]
        peer_id = ""
        peer_name = ""
        for fragment in fragments:
            key, sep, value = fragment.partition("=")
            if not sep:
                continue
            key = key.strip()
            value = value.strip()
            if key == "id":
                peer_id = value
            elif key == "name":
                peer_name = value
        if peer_id:
            ids.add(peer_id)
            if peer_name:
                names[peer_name] = peer_id
    return ids, names


def _parse_peer_meet_intents(
    raw: Any,
    *,
    known_peer_ids: set[str],
    known_peer_name_to_id: dict[str, str],
) -> list[PeerMeetIntent]:
    if not isinstance(raw, list):
        return []
    out: list[PeerMeetIntent] = []
    for entry in raw[:_MAX_PEER_MEET_INTENTS]:
        if not isinstance(entry, dict):
            continue
        peer_id = _coerce_plain_str(
            entry.get("peer_character_id") or entry.get("peer_id"),
        )
        peer_name = (
            _coerce_adj_text(entry.get("peer_name") or entry.get("name"), limit=120)
            or ""
        )
        if not peer_id and peer_name:
            peer_id = known_peer_name_to_id.get(peer_name, "")
        if peer_id not in known_peer_ids:
            continue
        desired = _coerce_iso_date_or_datetime(entry.get("desired_after_iso"))
        topic = _coerce_adj_text(entry.get("topic") or entry.get("reason"), limit=300)
        if not desired or not topic:
            continue
        out.append(
            PeerMeetIntent(
                peer_character_id=peer_id,
                peer_name=peer_name,
                desired_after_iso=desired,
                topic=topic,
                source_text=_coerce_adj_text(entry.get("source_text"), limit=200) or "",
            ),
        )
    return out


_MAX_ADDRESS_CHANGES = 2
"""Cap on address-change signals per turn. A turn almost never changes
more than one direction of address; >2 is the model over-emitting."""

_VALID_ADDRESS_DIRECTIONS = frozenset({"player", "character"})


def _parse_address_changes(raw: Any, *, user_message: str | None = None) -> list:
    """Parse the LLM's ``address_changes`` array into the contract DTO.

    Each entry is a typed directional rename (「叫我森森」 → direction
    ``player``; 「我以後叫你小美」 → direction ``character``). Malformed
    entries drop silently, mirroring the other parsers. ``new_value`` is
    required and trimmed to the seed name length budget.

    Evidence guard: when ``user_message`` is supplied (``None`` skips the
    guard), an entry must carry a non-empty ``source_text`` that is a
    verbatim substring of the player's message — an unquotable rename is
    not a rename. Mirrors the persona extractor's quote guard."""
    from kokoro_link.contracts.post_turn import AddressChangeSignal

    if not isinstance(raw, list):
        return []
    out: list = []
    for entry in raw[:_MAX_ADDRESS_CHANGES]:
        if not isinstance(entry, dict):
            continue
        direction = _coerce_plain_str(entry.get("direction")).strip().lower()
        if direction not in _VALID_ADDRESS_DIRECTIONS:
            continue
        new_value = _coerce_adj_text(
            entry.get("new_value") or entry.get("new"), limit=80,
        ) or ""
        if not new_value:
            continue
        subject = _coerce_plain_str(entry.get("subject")).strip().lower()
        # A ``player``-direction change becomes the operator's *own*
        # identity name (seed + persona name at high confidence), so it
        # must be the operator naming themselves — the same subject
        # discipline the persona extractor enforces. This drops a mis-read
        # like 「叫小美過來」 that names a peer. ``character``-direction names
        # the character (never the operator persona), so it isn't gated
        # here.
        if direction == "player" and subject != "operator_self":
            continue
        source_text = _coerce_adj_text(
            entry.get("source_text"), limit=200,
        ) or ""
        # Evidence guard: the rename must be quotable from the player's own
        # message. Empty or non-verbatim ``source_text`` means the model
        # inferred the rename rather than read it.
        if user_message is not None and (
            not source_text or source_text not in user_message
        ):
            continue
        out.append(
            AddressChangeSignal(
                direction=direction,
                new_value=new_value,
                subject=subject,
                old_value=_coerce_adj_text(
                    entry.get("old_value") or entry.get("old"), limit=80,
                ) or "",
                source_text=source_text,
            ),
        )
    return out


def _parse_message_promises(raw: Any) -> list:
    """Parse the LLM's ``message_promises`` array into the contract DTO.

    Tolerance policy mirrors the other parsers: drop malformed entries
    silently rather than raise. ISO-8601 validation happens at this
    layer so the service can trust ``scheduled_for_iso`` is parseable.
    """
    from kokoro_link.contracts.post_turn import MessagePromise

    if not isinstance(raw, list):
        return []
    out = []
    for entry in raw[:_MAX_MESSAGE_PROMISES]:
        if not isinstance(entry, dict):
            continue
        scheduled = _coerce_iso_datetime(entry.get("scheduled_for_iso"))
        intent = _coerce_adj_text(entry.get("intent"), limit=300)
        if not scheduled or not intent:
            continue
        source_text = _coerce_adj_text(entry.get("source_text"), limit=200)
        commitment_key = normalize_commitment_key(entry.get("commitment_key"))
        out.append(
            MessagePromise(
                scheduled_for_iso=scheduled,
                intent=intent,
                source_text=source_text,
                commitment_key=commitment_key,
            )
        )
    return out


def _parse_promise_updates(
    raw: Any, *, open_promises: "tuple[OpenPromise, ...]",
) -> list[PromiseUpdate]:
    """Parse ``promise_updates`` against the promises the prompt showed.

    An id that is not in the shown list (or whose short form is ambiguous)
    drops the entry; a media promise never accepts ``fulfilled``;
    ``rescheduled`` needs a parseable timestamp. One verdict per promise
    (the first wins). No shown promises means nothing can be accepted.
    """
    if not open_promises or not isinstance(raw, list):
        return []
    shown = open_promises[:_MAX_OPEN_PROMISES_SHOWN]
    out: list[PromiseUpdate] = []
    seen: set[str] = set()
    for entry in raw[:_MAX_PROMISE_UPDATES]:
        if not isinstance(entry, dict):
            continue
        ref = _coerce_plain_str(entry.get("promise_id")).strip()
        if not ref:
            continue
        matches = [p for p in shown if p.id == ref]
        if not matches and len(ref) == PROMISE_SHORT_ID_CHARS:
            matches = [p for p in shown if _promise_short_id(p) == ref]
        if len(matches) != 1:
            continue
        promise = matches[0]
        if promise.id in seen:
            continue
        action_raw = entry.get("action")
        if not isinstance(action_raw, str):
            continue
        action = action_raw.strip().lower()
        if action not in PROMISE_UPDATE_ACTIONS:
            continue
        if action == "fulfilled" and promise.has_media_obligation:
            continue
        scheduled = None
        if action == "rescheduled":
            scheduled = _coerce_iso_datetime(entry.get("scheduled_for_iso"))
            if scheduled is None:
                continue
        seen.add(promise.id)
        out.append(
            PromiseUpdate(
                promise_id=promise.id,
                action=action,
                scheduled_for_iso=scheduled,
                reason=_coerce_adj_text(entry.get("reason"), limit=_MAX_REASON_CHARS) or "",
            )
        )
    return out


def _coerce_open_loop_datetime(
    raw: Any,
    *,
    local_tz: tzinfo,
    default_hour: int = 9,
) -> datetime | None:
    if raw is None or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if len(text) <= 10 and parsed.hour == 0 and parsed.minute == 0:
        parsed = parsed.replace(hour=default_hour, minute=0)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=local_tz)
    return ensure_utc(parsed)


def _parse_new_open_loops(
    raw: Any,
    *,
    local_tz: tzinfo,
) -> list[OpenLoopCandidate]:
    if not isinstance(raw, list):
        return []
    out: list[OpenLoopCandidate] = []
    for entry in raw[:_MAX_NEW_OPEN_LOOPS]:
        if not isinstance(entry, dict):
            continue
        topic = _coerce_adj_text(entry.get("topic"), limit=80)
        context_note = _coerce_adj_text(entry.get("context_note"), limit=280)
        if not topic or not context_note:
            continue
        follow_up_after = _coerce_open_loop_datetime(
            entry.get("follow_up_after_iso"),
            local_tz=local_tz,
            default_hour=9,
        )
        expires_at = _coerce_open_loop_datetime(
            entry.get("expires_at_iso"),
            local_tz=local_tz,
            default_hour=23,
        )
        out.append(
            OpenLoopCandidate(
                topic=topic,
                context_note=context_note,
                follow_up_after=follow_up_after,
                expires_at=expires_at,
            )
        )
    return out


def _parse_open_loop_updates(
    raw: Any,
    *,
    active_open_loops: "tuple[OpenLoop, ...]",
) -> list[OpenLoopUpdate]:
    if not active_open_loops or not isinstance(raw, list):
        return []
    shown = active_open_loops[:_MAX_OPEN_LOOPS_SHOWN]
    out: list[OpenLoopUpdate] = []
    seen: set[str] = set()
    for entry in raw[:_MAX_OPEN_LOOP_UPDATES]:
        if not isinstance(entry, dict):
            continue
        ref = _coerce_plain_str(entry.get("loop_id")).strip()
        if not ref:
            continue
        matches = [loop for loop in shown if loop.id == ref]
        if not matches and len(ref) == OPEN_LOOP_SHORT_ID_CHARS:
            matches = [
                loop for loop in shown if _open_loop_short_id(loop) == ref
            ]
        if len(matches) != 1:
            continue
        loop = matches[0]
        if loop.id in seen:
            continue
        action_raw = entry.get("action")
        if not isinstance(action_raw, str):
            continue
        action = action_raw.strip().lower()
        if action not in OPEN_LOOP_UPDATE_ACTIONS:
            continue
        seen.add(loop.id)
        out.append(
            OpenLoopUpdate(
                loop_id=loop.id,
                action=action,
                reason=_coerce_adj_text(entry.get("reason"), limit=_MAX_REASON_CHARS) or "",
            )
        )
    return out


def _parse_goal_adjustments(raw: Any, *, goal_key_ids: dict[str, set[str]]) -> list[GoalAdjustmentSignal]:
    if not isinstance(raw, list):
        return []
    out: list[GoalAdjustmentSignal] = []
    for entry in raw[:2]:
        if not isinstance(entry, dict):
            continue
        key = normalize_commitment_key(entry.get("commitment_key"))
        ids = goal_key_ids.get(key or "", set())
        goal_id = _coerce_plain_str(entry.get("goal_id")) or None
        if goal_id is not None and not any(goal_id == candidate for values in goal_key_ids.values() for candidate in values):
            goal_id = None
        if key is None or len(ids) != 1:
            continue
        if goal_id is not None and goal_id not in ids:
            continue
        target = _coerce_iso_date(entry.get("target_date_iso"))
        content = _coerce_adj_text(entry.get("content"), limit=400) or None
        if target is None and content is None:
            continue
        out.append(GoalAdjustmentSignal(goal_id=goal_id or next(iter(ids)), commitment_key=key, target_date_iso=target, content=content))
    return out


def _coerce_iso_date_or_datetime(raw: Any) -> str | None:
    if raw is None or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    if len(text) == 10:
        try:
            parsed_date = date.fromisoformat(text)
        except ValueError:
            return None
        return datetime.combine(parsed_date, datetime.min.time()).isoformat(
            timespec="minutes",
        )
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed.isoformat(timespec="minutes")


def _coerce_iso_datetime(raw: Any) -> str | None:
    """Accept an ISO-8601 datetime and return canonical form.

    Returns ``None`` for missing / malformed / date-only input — a
    message promise needs a time-of-day. Naive datetimes are passed
    through verbatim (ChatService will apply the character's local
    timezone before persisting).
    """
    from datetime import datetime as _dt

    if raw is None or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        parsed = _dt.fromisoformat(text)
    except ValueError:
        return None
    # Reject date-only inputs (no time component). A wake-up at "明天"
    # without an hour is too vague to act on.
    if parsed.hour == 0 and parsed.minute == 0 and len(text) <= 10:
        return None
    return parsed.isoformat(timespec="minutes")


def _parse_arc_adjustments(
    raw: Any,
    *,
    known_beat_ids: set[str],
    beat_key_ids: dict[str, set[str]] | None = None,
) -> list[ArcAdjustmentSignal]:
    if not isinstance(raw, list):
        return []
    out: list[ArcAdjustmentSignal] = []
    for entry in raw[: _MAX_ARC_ADJUSTMENTS * 2]:
        if not isinstance(entry, dict):
            continue
        action = _coerce_plain_str(entry.get("action")).lower()
        if action not in _ALLOWED_ARC_ACTIONS:
            continue

        if action in {"advance_beat", "delay_beat"}:
            beat_id = _coerce_plain_str(entry.get("beat_id"))
            key = normalize_commitment_key(entry.get("commitment_key"))
            if not beat_id and key and len((beat_key_ids or {}).get(key, set())) == 1:
                beat_id = next(iter((beat_key_ids or {})[key]))
            if beat_id not in known_beat_ids:
                continue
            days = _coerce_int(entry.get("days"))
            if days is None or days == 0:
                continue
            magnitude = min(abs(days), _MAX_ARC_SHIFT_DAYS)
            signed = magnitude if action == "delay_beat" else -magnitude
            out.append(ArcAdjustmentSignal(
                action=action, beat_id=beat_id, commitment_key=key,
                is_first_meeting=bool(entry.get("is_first_meeting", False)), days=signed,
                reason=_trim(entry.get("reason"), _MAX_REASON_CHARS),
            ))

        elif action == "modify_beat":
            beat_id = _coerce_plain_str(entry.get("beat_id"))
            key = normalize_commitment_key(entry.get("commitment_key"))
            if not beat_id and key and len((beat_key_ids or {}).get(key, set())) == 1:
                beat_id = next(iter((beat_key_ids or {})[key]))
            if beat_id not in known_beat_ids:
                continue
            title = _trim(entry.get("title"), _MAX_ARC_TITLE_CHARS) or None
            summary = _trim(entry.get("summary"), _MAX_ARC_SUMMARY_CHARS) or None
            tension_raw = _coerce_plain_str(entry.get("tension")).lower()
            tension = tension_raw if tension_raw in _ALLOWED_ARC_TENSIONS else None
            if not any([title, summary, tension]):
                continue
            out.append(ArcAdjustmentSignal(
                action="modify_beat", beat_id=beat_id, commitment_key=key,
                is_first_meeting=bool(entry.get("is_first_meeting", False)),
                title=title, summary=summary, tension=tension,
                reason=_trim(entry.get("reason"), _MAX_REASON_CHARS),
            ))

        elif action == "insert_beat":
            scheduled = _parse_iso_date(entry.get("scheduled_date"))
            title = _trim(entry.get("title"), _MAX_ARC_TITLE_CHARS)
            summary = _trim(entry.get("summary"), _MAX_ARC_SUMMARY_CHARS)
            tension_raw = _coerce_plain_str(entry.get("tension")).lower()
            tension = tension_raw if tension_raw in _ALLOWED_ARC_TENSIONS else "rising"
            if scheduled is None or not title or not summary:
                continue
            out.append(ArcAdjustmentSignal(
                action="insert_beat",
                scheduled_date=scheduled, title=title, summary=summary,
                tension=tension,
                reason=_trim(entry.get("reason"), _MAX_REASON_CHARS),
            ))

        elif action == "mark_realized":
            beat_id = _coerce_plain_str(entry.get("beat_id"))
            key = normalize_commitment_key(entry.get("commitment_key"))
            if not beat_id and key and len((beat_key_ids or {}).get(key, set())) == 1:
                beat_id = next(iter((beat_key_ids or {})[key]))
            if beat_id not in known_beat_ids:
                continue
            narrative = (
                _trim(entry.get("narrative"), _MAX_ARC_SUMMARY_CHARS)
                or _trim(entry.get("summary"), _MAX_ARC_SUMMARY_CHARS)
            )
            out.append(ArcAdjustmentSignal(
                action="mark_realized", beat_id=beat_id, commitment_key=key,
                is_first_meeting=bool(entry.get("is_first_meeting", False)),
                narrative=narrative or None,
                reason=_trim(entry.get("reason"), _MAX_REASON_CHARS),
            ))

        elif action == "skip_beat":
            beat_id = _coerce_plain_str(entry.get("beat_id"))
            key = normalize_commitment_key(entry.get("commitment_key"))
            if not beat_id and key and len((beat_key_ids or {}).get(key, set())) == 1:
                beat_id = next(iter((beat_key_ids or {})[key]))
            if beat_id not in known_beat_ids:
                continue
            out.append(ArcAdjustmentSignal(
                action="skip_beat", beat_id=beat_id, commitment_key=key,
                is_first_meeting=bool(entry.get("is_first_meeting", False)),
                reason=_trim(entry.get("reason"), _MAX_REASON_CHARS),
            ))

        if len(out) >= _MAX_ARC_ADJUSTMENTS:
            break
    return out


def _coerce_plain_str(raw: Any) -> str:
    if isinstance(raw, str):
        return raw.strip()
    return ""


def _coerce_int(raw: Any) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        return int(raw)
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            return None
    return None


def _parse_iso_date(raw: Any) -> date | None:
    if not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return None


def _trim(raw: Any, limit: int) -> str:
    if isinstance(raw, str):
        return raw.strip()[:limit]
    return ""


# ------------------------------------------------------------------
# Memory parsing (mirrors llm_extractor logic)
# ------------------------------------------------------------------

_EVIDENCE_STRIP_RE = re.compile(r"[\s，。！？、；：「」『』（）()【】\[\],.!?;:\"'`~～—–-]+")
_HARD_FACT_UNVERIFIED_SALIENCE_CAP = 0.45


def _normalize_for_evidence(text: str) -> str:
    return _EVIDENCE_STRIP_RE.sub("", (text or "").lower())


def _verify_hard_fact_evidence(
    evidence_quote: str,
    *,
    user_message: str | None,
    assistant_message: str | None,
) -> bool:
    norm_quote = _normalize_for_evidence(evidence_quote)
    if len(norm_quote) < 2:
        return False
    haystacks = (
        _normalize_for_evidence(user_message or ""),
        _normalize_for_evidence(assistant_message or ""),
    )
    return any(norm_quote in h for h in haystacks if h)


def _parse_memories(
    raw: Any,
    *,
    character_id: str,
    conversation_id: str,
    user_message: str | None = None,
    assistant_message: str | None = None,
) -> list[MemoryItem]:
    if not isinstance(raw, list):
        return []

    items: list[MemoryItem] = []
    for payload in raw[:_MAX_ITEMS]:
        if not isinstance(payload, dict):
            continue
        item = _payload_to_item(
            payload,
            character_id=character_id,
            conversation_id=conversation_id,
            user_message=user_message,
            assistant_message=assistant_message,
        )
        if item is not None:
            items.append(item)
    return items


def _payload_to_item(
    payload: dict[str, Any],
    *,
    character_id: str,
    conversation_id: str,
    user_message: str | None = None,
    assistant_message: str | None = None,
) -> MemoryItem | None:
    content = payload.get("content")
    if not isinstance(content, str) or not content.strip():
        return None
    trimmed = content.strip()[:_MAX_CONTENT_CHARS]

    kind = _coerce_kind(payload.get("kind"))
    salience = _coerce_salience(payload.get("salience"))
    fact_type = _coerce_plain_str(payload.get("fact_type")).lower()
    evidence_quote = _coerce_plain_str(payload.get("evidence_quote"))
    if (
        (user_message is not None or assistant_message is not None)
        and (fact_type == "hard_fact" or bool(evidence_quote))
    ):
        if not _verify_hard_fact_evidence(
            evidence_quote,
            user_message=user_message,
            assistant_message=assistant_message,
        ):
            salience = min(salience, _HARD_FACT_UNVERIFIED_SALIENCE_CAP)
            diag_event(
                "memory.evidence_unverified",
                character_id=character_id,
                conversation_id=conversation_id,
                fact_type=fact_type or "unspecified",
                has_quote=bool(evidence_quote),
            )
    tags = _coerce_tags(payload.get("tags"))
    participants = _coerce_participants(payload.get("participants"))
    location = _coerce_location(payload.get("location"))
    audience = _coerce_plain_str(payload.get("audience"))
    try:
        return MemoryItem.create(
            character_id=character_id,
            conversation_id=conversation_id,
            kind=kind,
            content=trimmed,
            salience=salience,
            tags=tags,
            participants=participants,
            location=location,
            audience=audience,
            # KB6: post-turn runs after a message actually reached the
            # player — a chat reply, a proactive push, a busy-defer
            # follow-up, a scheduled promise. Every one of those means
            # the player saw the exchange this memory summarises, so
            # the pathway (not the model) stamps ``shared``.
            player_knowledge=PLAYER_KNOWLEDGE_SHARED,
        )
    except ValueError:
        return None


def _coerce_kind(raw: Any) -> MemoryKind:
    if isinstance(raw, str):
        candidate = raw.strip().lower()
        if candidate in _ALLOWED_KINDS:
            return MemoryKind.from_string(candidate)
    return MemoryKind.EPISODIC


def _coerce_salience(raw: Any) -> float:
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw)
        except ValueError:
            return 0.5
    return 0.5


def _coerce_tags(raw: Any) -> tuple[str, ...]:
    if not isinstance(raw, list):
        return ()
    cleaned: list[str] = []
    for tag in raw:
        if not isinstance(tag, (str, int, float)):
            continue
        text = str(tag).strip().lower()[:_MAX_TAG_CHARS]
        if text:
            cleaned.append(text)
        if len(cleaned) >= _MAX_TAGS:
            break
    return tuple(cleaned)


def _coerce_participants(raw: Any) -> tuple[ParticipantRef, ...]:
    """Phase 2 of the world-system roadmap: parse the LLM's
    ``participants`` array into typed refs, dropping malformed entries
    rather than crashing the whole turn.

    Acceptable shapes per element:
    - ``{"actor_kind": "...", "actor_id": "...", "display_name": "...",
      "role": "..."}`` (preferred)
    - ``{"kind": ..., "id": ..., "name": ..., "role": ...}`` (alias —
      models occasionally drop the ``actor_`` prefix)
    - ``{"display_name": "..."}`` alone → defaults to npc with no id
    """
    if not isinstance(raw, list):
        return ()
    refs: list[ParticipantRef] = []
    for entry in raw[:_MAX_PARTICIPANTS]:
        if not isinstance(entry, dict):
            continue
        kind_raw = (
            entry.get("actor_kind") or entry.get("kind") or "npc"
        )
        kind = str(kind_raw).strip().lower()
        if kind not in _ALLOWED_PARTICIPANT_KINDS:
            kind = "npc"
        name_raw = (
            entry.get("display_name") or entry.get("name") or ""
        )
        name = str(name_raw).strip()[:_MAX_PARTICIPANT_NAME_CHARS]
        if not name:
            continue
        actor_id_raw = (
            entry.get("actor_id") if "actor_id" in entry else entry.get("id")
        )
        actor_id: str | None
        if actor_id_raw is None:
            actor_id = None
        else:
            actor_id = str(actor_id_raw).strip() or None
        role_raw = entry.get("role")
        role: str | None
        if role_raw is None:
            role = None
        else:
            role = str(role_raw).strip()[:_MAX_PARTICIPANT_ROLE_CHARS] or None
        try:
            refs.append(ParticipantRef(
                actor_kind=kind,  # type: ignore[arg-type]
                actor_id=actor_id,
                display_name=name,
                role=role,
            ))
        except ValueError:
            continue
    return tuple(refs)


def _coerce_location(raw: Any) -> str | None:
    """Best-effort string extractor for the optional ``location``
    field. Models sometimes echo ``"未知"`` / ``"unknown"`` / empty
    string when there's no setting; we treat all of those as
    ``None`` to keep the column tidy."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    if text.lower() in {"unknown", "n/a", "none", "未知", "無"}:
        return None
    return text[:_MAX_LOCATION_CHARS_MEMORY]


# ------------------------------------------------------------------
# State parsing
# ------------------------------------------------------------------

def _parse_state(raw: Any) -> StateSuggestion | None:
    if not isinstance(raw, dict):
        return None

    emotion = raw.get("emotion")
    if not isinstance(emotion, str) or not emotion.strip():
        emotion = None
    else:
        emotion = emotion.strip()

    intent_raw = raw.get("current_intent")
    current_intent: str | None = None
    if isinstance(intent_raw, str):
        trimmed = intent_raw.strip()[:_MAX_INTENT_CHARS]
        if trimmed:
            current_intent = trimmed

    return StateSuggestion(
        emotion=emotion,
        affection_delta=_clamp_delta(raw.get("affection_delta")),
        fatigue_delta=_clamp_delta(raw.get("fatigue_delta")),
        trust_delta=_clamp_delta(raw.get("trust_delta")),
        energy_delta=_clamp_delta(raw.get("energy_delta")),
        current_intent=current_intent,
    )


def _clamp_delta(raw: Any) -> int:
    if isinstance(raw, bool):
        return 0
    if isinstance(raw, (int, float)):
        val = int(raw)
        return max(-_DELTA_CLAMP, min(_DELTA_CLAMP, val))
    return 0


_MAX_EMOTION_EVENTS = 5
"""Cap per turn. Realistic conversations rarely produce more — beyond
this the model is usually splitting one feeling into duplicates."""

_MAX_EVIDENCE_CHARS = 200
_MIN_HALF_LIFE_MIN = 30
_MAX_HALF_LIFE_MIN = 60 * 24 * 14  # 14 days


def _clamp_float(raw: Any, *, lo: float, hi: float, default: float) -> float:
    if isinstance(raw, bool):
        return default
    if isinstance(raw, (int, float)):
        return max(lo, min(hi, float(raw)))
    return default


def _parse_emotion_events(raw: Any) -> list[EmotionEventCandidate]:
    if not isinstance(raw, list):
        return []
    out: list[EmotionEventCandidate] = []
    for entry in raw[:_MAX_EMOTION_EVENTS]:
        if not isinstance(entry, dict):
            continue
        label = entry.get("emotion_label")
        evidence = entry.get("evidence_quote")
        speaker_raw = entry.get("speaker")
        speaker_val: str | None = None
        if isinstance(speaker_raw, str):
            norm_speaker = speaker_raw.strip().lower()
            if norm_speaker in {"operator", "user", "player"}:
                speaker_val = "operator"
            elif norm_speaker in {"character", "assistant", "self"}:
                speaker_val = "character"
        label_str = label.strip() if isinstance(label, str) else ""
        evidence_str = (
            evidence.strip()[:_MAX_EVIDENCE_CHARS]
            if isinstance(evidence, str) else ""
        )
        half_life_raw = entry.get("decay_half_life_minutes")
        if isinstance(half_life_raw, bool):
            half_life = 240
        elif isinstance(half_life_raw, (int, float)):
            half_life = max(
                _MIN_HALF_LIFE_MIN,
                min(_MAX_HALF_LIFE_MIN, int(half_life_raw)),
            )
        else:
            half_life = 240
        out.append(EmotionEventCandidate(
            emotion_label=label_str,
            evidence_quote=evidence_str,
            speaker=speaker_val,
            valence=_clamp_float(entry.get("valence"), lo=-1.0, hi=1.0, default=0.0),
            arousal=_clamp_float(entry.get("arousal"), lo=0.0, hi=1.0, default=0.0),
            intensity=_clamp_float(entry.get("intensity"), lo=0.0, hi=1.0, default=0.5),
            affection_delta=_clamp_delta(entry.get("affection_delta")),
            fatigue_delta=_clamp_delta(entry.get("fatigue_delta")),
            trust_delta=_clamp_delta(entry.get("trust_delta")),
            energy_delta=_clamp_delta(entry.get("energy_delta")),
            decay_half_life_minutes=half_life,
        ))
    return out


# ------------------------------------------------------------------
# Schedule adjustment parsing
# ------------------------------------------------------------------

def _parse_adjustments(
    raw: Any,
    *,
    known_activity_ids: set[str],
    activity_key_ids: dict[str, set[str]] | None = None,
    future_activity_dates: dict[str, str] | None = None,
) -> list[ScheduleAdjustment]:
    if not isinstance(raw, list):
        return []
    out: list[ScheduleAdjustment] = []
    for entry in raw[:_MAX_ADJUSTMENTS]:
        if not isinstance(entry, dict):
            continue
        action_raw = entry.get("action")
        if not isinstance(action_raw, str):
            continue
        action = action_raw.strip().lower()
        if action not in _ALLOWED_ADJUSTMENT_ACTIONS:
            continue

        activity_id = entry.get("activity_id")
        if not isinstance(activity_id, str) or not activity_id.strip():
            activity_id = None
        else:
            activity_id = activity_id.strip()

        commitment_key = normalize_commitment_key(entry.get("commitment_key"))
        if activity_id is None and commitment_key:
            matching = (activity_key_ids or {}).get(commitment_key, set())
            if len(matching) == 1:
                activity_id = next(iter(matching))
        # remove / modify must target a known id — otherwise skip the
        # adjustment to avoid applying a guess.
        if action in ("remove", "modify"):
            if activity_id is None or activity_id not in known_activity_ids:
                continue

        start = _coerce_time_string(entry.get("start"))
        end = _coerce_time_string(entry.get("end"))
        description = _coerce_adj_text(entry.get("description"), limit=_MAX_DESC_CHARS)
        category = _coerce_adj_text(entry.get("category"), limit=_MAX_CATEGORY_CHARS)
        location = _coerce_adj_text(entry.get("location"), limit=_MAX_LOCATION_CHARS)
        busy_score = _coerce_adj_busy(entry.get("busy_score"))
        operator_involvement = _coerce_operator_involvement(
            entry.get("operator_involvement"),
        )
        operator_display_name = _coerce_adj_text(
            entry.get("operator_display_name"),
            limit=40,
        )
        reason = _coerce_adj_text(entry.get("reason"), limit=_MAX_REASON_CHARS)
        target_date_iso = _coerce_iso_date(entry.get("target_date_iso"))

        # ``add`` needs enough info to build a real activity — reject if
        # the core fields are missing.
        if action == "add":
            if start is None or end is None or not description or not category:
                continue
        elif action == "remove" and activity_id in (future_activity_dates or {}):
            # I-19 Part 2 -- a ``remove`` of a future-day activity keeps that
            # day (taken from the shown schedule, not from the model) so
            # ``apply_adjustments`` looks in the right day's schedule.
            target_date_iso = (future_activity_dates or {})[activity_id]
        else:
            # modify (and a remove of a today activity) never carry a future
            # date -- those operate on known today-existing activities.
            target_date_iso = None

        out.append(
            ScheduleAdjustment(
                action=action,
                activity_id=activity_id,
                commitment_key=commitment_key,
                is_first_meeting=bool(entry.get("is_first_meeting", False)),
                start=start,
                end=end,
                description=description,
                category=category,
                location=location,
                busy_score=busy_score,
                operator_involvement=operator_involvement,
                operator_display_name=operator_display_name,
                reason=reason,
                target_date_iso=target_date_iso,
            )
        )
    return out


def _coerce_operator_involvement(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    value = raw.strip().lower()
    aliases = {
        "confirmed_shared": OPERATOR_CONFIRMED_SHARED_ROLE,
        OPERATOR_CONFIRMED_SHARED_ROLE: OPERATOR_CONFIRMED_SHARED_ROLE,
        "invite_pending": OPERATOR_INVITE_PENDING_ROLE,
        OPERATOR_INVITE_PENDING_ROLE: OPERATOR_INVITE_PENDING_ROLE,
        "wish": OPERATOR_WISH_ROLE,
        OPERATOR_WISH_ROLE: OPERATOR_WISH_ROLE,
    }
    return aliases.get(value)


def _coerce_iso_date(raw: Any) -> str | None:
    """Accept an ISO-8601 date string and normalise it.

    Returns the canonical ``YYYY-MM-DD`` form on success, ``None``
    when the value is missing / malformed / out of range. ScheduleService
    runs its own parse on the way in, so this only guards against
    obviously broken LLM output (``"tomorrow"`` / ``"2026/05/19"``).
    """
    from datetime import date as _date_cls

    if raw is None or not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        return _date_cls.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _coerce_time_string(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    # light validation — accept H:MM or HH:MM
    parts = text.split(":")
    if len(parts) < 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except ValueError:
        return None
    if hour == 24 and minute == 0:
        return "24:00"
    if not (0 <= hour <= 23) or not (0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def _coerce_adj_text(raw: Any, *, limit: int) -> str | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()[:limit]
    return text or None


def _coerce_adj_busy(raw: Any) -> float | None:
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, (int, float)):
        return max(0.0, min(1.0, float(raw)))
    if isinstance(raw, str):
        try:
            return max(0.0, min(1.0, float(raw.strip())))
        except ValueError:
            return None
    return None
