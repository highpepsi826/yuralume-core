"""LLM-backed proactive intention judge.

The cheap gate answers "is a proactive push allowed?". This judge answers
"does the character have a meaningful reason to spend a proactive slot
right now?". It deliberately asks for inner motive, conversation purpose,
and expected reply before the message composer gets a chance to write.

The raw-text-to-JSON step lives in ``kokoro_link.llm_output``; this
module owns only the field validation above. Unlike the decider,
truncation repair stays off here (see ``judge`` below —
``judge_unavailable`` must stay distinguishable from a real verdict).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone, tzinfo

from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.infrastructure.llm.cloud_refusal import (
    log_auxiliary_llm_failure,
)
from kokoro_link.contracts.active_llm import ActiveLLMProviderPort
from kokoro_link.contracts.llm import ChatModelPort
from kokoro_link.contracts.proactive import ProactiveContext
from kokoro_link.contracts.proactive_intention import (
    ProactiveIntentionDecision,
    ProactiveIntentionJudgePort,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.schedule import (
    OPERATOR_ANY_INVOLVEMENT_ROLES,
    OPERATOR_CONFIRMED_LAPSED_ROLE,
    OPERATOR_CONFIRMED_SHARED_ROLE,
    OPERATOR_INVITE_EXPIRED_ROLE,
    OPERATOR_INVITE_PENDING_ROLE,
    OPERATOR_WISH_ROLE,
    ScheduleActivity,
    without_expired_operator_commitments,
)
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.domain.value_objects.timezone import to_timezone
from kokoro_link.infrastructure.prompt.character_identity import (
    render_character_identity_lines,
)
from kokoro_link.infrastructure.prompt.current_intent import (
    render_current_intent_fact_lines,
)
from kokoro_link.infrastructure.prompt.operator_language import (
    render_operator_language_hint,
)
from kokoro_link.infrastructure.prompt.persona_curiosity import (
    render_persona_curiosity_plan_lines,
)
from kokoro_link.infrastructure.prompt.proactive_beat_invitation import (
    render_awaiting_player_judge_lines,
)
from kokoro_link.infrastructure.prompt.proactive_streak import (
    render_unanswered_streak_lines,
)
from kokoro_link.infrastructure.prompt.role_boundary import (
    render_role_knowledge_boundary_lines,
)
from kokoro_link.infrastructure.prompt.register_blocks import (
    render_conflict_response_line,
)
from kokoro_link.infrastructure.prompt.timing_utils import (
    describe_idle_natural,
    format_elapsed_ago_label,
    format_local_current_time,
    render_subjective_time_topical_hint,
)
from kokoro_link.infrastructure.prompt.weather_freshness import (
    render_weather_fact_lines,
)
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.llm_output import ParseReason, extract_object_outcome, log_parse_outcome

_LOGGER = logging.getLogger(__name__)
_MAX_REASON_CHARS = 160

# G2-1 — the reactivation bar, stated for the judge rather than for the
# character. The ordinary rubric asks "is there a reason worth spending a
# slot on"; on a deliberate reunion push that bar is wrong, because the
# reason *is* the reunion. It is relaxed, not removed: the whole point of
# D3 keeping the four semantic gates on is that a recall message with
# nothing behind it is a second injury, so the skip verdict stays
# available and is spelled out here.
#
# Rides ``interaction_block`` (assembled in Python, right after the
# trigger line it qualifies) rather than a new template placeholder:
# ``proactive/intention_judge`` is a baseline pack file with a hosted
# tuned overlay, and a new slot would need both copies kept in lockstep
# forever.
_ADMIN_REACTIVATION_JUDGE_LINES = (
    "",
    "本次評估來自久別重逢的重新聯繫（角色久違地想重新搭上話）：",
    "- 判準放寬：只要能自然地重新開啟一段對話，就值得消耗這次額度——"
    "不必額外要求有特別新鮮、重大或緊急的理由。",
    "- 放寬不是取消：若素材與角色當下狀態完全撐不起一個自然的開場"
    "（沒有任何可談的東西、只能硬擠出空洞寒暄），仍然應該 skip。",
    "- 開場定位是 catch-up，不是把舊話題硬接回來；"
    "也不要假設角色知道對方這段期間發生了什麼。",
)

_STAGE_PROACTIVE_JUDGE_LINES = (
    "",
    "本次處於「同場共處（面對面）」狀態：",
    "- 你和對方現在就在同一個空間裡，對方剛剛安靜了一陣子（至少 15 分鐘）。",
    "- 這不是隔著手機傳訊：請評估此刻在現場自然開口、遞個東西、分享眼下小觀察"
    "或輕聲確認對方狀況是否自然有動機。",
    "- 不要因為「人就在旁邊，不該傳簡訊」而拒絕；只有在完全沒有自然現場互動動機"
    "或踩到安全紅線時才 skip。",
)


class NullProactiveIntentionJudge(ProactiveIntentionJudgePort):
    """Pass-through judge used when the feature is intentionally disabled."""

    async def judge(
        self, context: ProactiveContext,
    ) -> ProactiveIntentionDecision:
        return ProactiveIntentionDecision(
            should_consume_slot=True,
            reason="intention judge disabled",
        )


class LLMProactiveIntentionJudge(ProactiveIntentionJudgePort):
    def __init__(
        self,
        model: ChatModelPort | None = None,
        *,
        provider: ActiveLLMProviderPort | None = None,
        feature_key: str | None = None,
    ) -> None:
        self._resolver = ModelResolver(
            provider=provider, model=model, feature_key=feature_key,
        )

    async def judge(
        self, context: ProactiveContext,
    ) -> ProactiveIntentionDecision:
        if _is_promise_fulfilment(context.trigger):
            return ProactiveIntentionDecision(
                should_consume_slot=True,
                reason=f"trigger={context.trigger.value} promise fulfilment",
            )
        if await self._resolver.is_fake(character=context.character):
            # Deliberately *not* ``judge_unavailable``: that flag means
            # "retrying may yet get a real judgement", and callers hold
            # state open on it. No provider is a standing configuration,
            # not a transient outage — flagging it would keep every
            # pending alarm alive for its whole TTL, re-firing each tick
            # for a character that can never evaluate anything.
            return ProactiveIntentionDecision(
                should_consume_slot=False,
                reason="fake provider cannot judge proactive intention",
            )

        prompt = _build_prompt(context)
        try:
            raw = await self._resolver.generate(
                prompt, character=context.character,
            )
        except Exception as exc:
            log_auxiliary_llm_failure(
                _LOGGER, exc,
                "proactive intention judge LLM call failed character=%s",
                context.character.id,
            )
            return ProactiveIntentionDecision(
                should_consume_slot=False,
                reason="intention judge LLM call failed",
                judge_unavailable=True,
            )

        # Unlike the decider, a fail-soft skip here must stay
        # distinguishable from a real "not now" verdict (F2-3:
        # ``judge_unavailable`` is what lets the dispatcher decide
        # whether to give a spent revisit alarm back) — so truncation
        # repair stays off. Guessing at a half-arrived verdict would
        # turn a judge outage into a confident-looking real answer.
        outcome = extract_object_outcome(raw, repair_truncated=False)
        log_parse_outcome(_LOGGER, outcome, site="proactive.llm_intention_judge")
        parsed = outcome.value
        if parsed is None:
            reason = (
                "intention judge JSON unparseable"
                if outcome.reason is ParseReason.DECODE_ERROR
                else "intention judge output contained no JSON object"
            )
            return ProactiveIntentionDecision(
                should_consume_slot=False,
                reason=reason,
                judge_unavailable=True,
            )

        reason = _clamp(_coerce_str(parsed.get("reason")), _MAX_REASON_CHARS)
        should_consume = bool(parsed.get("should_consume_slot", False))
        return ProactiveIntentionDecision(
            should_consume_slot=should_consume,
            reason=reason or "(intention judge gave no reason)",
            hold_reason=(
                "" if should_consume
                else _normalise_hold_reason(parsed.get("hold_reason"))
            ),
            inner_motive=_clamp(_coerce_str(parsed.get("inner_motive")), 240),
            conversation_purpose=_clamp(
                _coerce_str(parsed.get("conversation_purpose")), 180,
            ),
            expected_reply=_clamp(_coerce_str(parsed.get("expected_reply")), 180),
            risk=_clamp(_coerce_str(parsed.get("risk")), 180),
            best_timing=_clamp(_coerce_str(parsed.get("best_timing")), 80),
            # Carried verbatim: this layer does not know the operator's
            # timezone, so parsing (and rejecting anything past or
            # malformed) belongs to the dispatcher.
            revisit_at_iso=_clamp(_coerce_str(parsed.get("revisit_at_iso")), 40),
        )


def _build_prompt(context: ProactiveContext) -> str:
    character = context.character
    return get_default_loader().render(
        "proactive/intention_judge",
        # ``reason`` is explicitly "一句話給操作者看的判斷理由" and renders
        # in ChannelProactiveAttemptLog.vue, so it must follow the
        # operator's content language (bug B2 class).
        language_hint=render_operator_language_hint(
            context.operator_primary_language,
        ),
        persona_block="\n".join(_persona_lines(character)),
        role_boundary_block="\n".join(render_role_knowledge_boundary_lines()),
        interaction_block="\n".join(_interaction_lines(context)),
        now_local=format_local_current_time(context.now, context.local_tz),
        schedule_block="\n".join(_schedule_lines(context)),
        optional_current_intent=_optional_current_intent_block(context),
        optional_recent_sent=_optional_recent_sent_block(context),
        optional_unanswered_streak=_optional_unanswered_streak_block(context),
        optional_dialogue_summary=_optional_dialogue_summary_block(context),
        optional_initial_relationship=_optional_initial_relationship_block(context),
        optional_operator_persona=_optional_operator_persona_block(context),
        optional_persona_curiosity=_optional_persona_curiosity_block(context),
        optional_memories=_optional_memories_block(context),
        optional_active_goals=_optional_active_goals_block(context),
        optional_calendar=_optional_calendar_block(context),
        optional_weather=_optional_weather_block(context),
        optional_world_event=_optional_world_event_block(context),
        optional_story_events=_optional_story_events_block(context),
        optional_active_arc=_optional_active_arc_block(context),
        optional_deferred_intents=_optional_deferred_intents_block(context),
        optional_pace_preference=_optional_pace_preference_block(context),
        optional_subjective_time=_optional_subjective_time_block(context),
    )


def _section(header: str, body_lines: list[str]) -> str:
    """Prefix a section header + body with a blank-line separator.

    Returns an empty string when ``body_lines`` is empty so optional
    template slots collapse cleanly.
    """
    if not body_lines:
        return ""
    return "\n\n" + header + "\n" + "\n".join(body_lines)


def _optional_current_intent_block(context: ProactiveContext) -> str:
    lines = render_current_intent_fact_lines(
        context.character.state,
        now=context.now,
        local_tz=context.local_tz,
    )
    if not lines:
        return ""
    return "\n\n" + "\n".join(lines)


def _optional_recent_sent_block(context: ProactiveContext) -> str:
    if not context.recent_sent_attempts:
        return ""
    return _section(
        "最近已送出的主動訊息（新到舊；不要為同一題材重複消耗額度）：",
        _recent_sent_lines(context),
    )


def _optional_unanswered_streak_block(context: ProactiveContext) -> str:
    """Surface the consecutive-unanswered streak so the judge can tell a
    literal repeat apart from an authentic, evolving reaction to silence.
    Shared phrasing with the decider keeps the two paths from pulling in
    opposite directions on the same fact."""
    latest_sent_at = (
        context.recent_sent_attempts[0].decided_at
        if context.unanswered_streak and context.recent_sent_attempts
        else None
    )
    lines = render_unanswered_streak_lines(
        context.unanswered_streak,
        latest_sent_at=latest_sent_at,
        now=context.now,
    )
    if not lines:
        return ""
    return "\n\n" + "\n".join(lines)


def _optional_dialogue_summary_block(context: ProactiveContext) -> str:
    summary = context.recent_dialogue_summary.strip()
    if not summary:
        return ""
    return _section("最近對話摘要：", [summary[:700]])


def _optional_operator_persona_block(context: ProactiveContext) -> str:
    cleaned = [line for line in context.operator_persona_lines if line.strip()]
    if not cleaned:
        return ""
    return _section(
        "你對使用者逐步認識到的事（只能自然使用，不可拿私密資料硬開場）：",
        cleaned[:8],
    )


def _optional_initial_relationship_block(context: ProactiveContext) -> str:
    cleaned = [line for line in context.initial_relationship_lines if line.strip()]
    if not cleaned:
        return ""
    return _section(
        "使用者創角時確認的起始關係設定（調整稱謂、距離與主動訊息邊界；不可當成已發生過的系統內記憶）：",
        [
            *cleaned[:12],
            "- 若這是首則或早期主動訊息，不可提不存在的共同回憶，不可假設對方當下狀態。",
        ],
    )


def _optional_persona_curiosity_block(context: ProactiveContext) -> str:
    lines = render_persona_curiosity_plan_lines(
        context.persona_curiosity_plan,
        surface="proactive",
    )
    if not lines:
        return ""
    return _section("自然認識對方的候選意圖（不是必發理由）：", lines)


def _optional_memories_block(context: ProactiveContext) -> str:
    memories = context.recent_memories_text.strip()
    if not memories:
        return ""
    return _section("最近記憶片段：", [memories[:900]])


def _optional_active_goals_block(context: ProactiveContext) -> str:
    goals = context.active_goals_text.strip()
    if not goals:
        return ""
    return _section("角色目前在意的目標：", [goals[:600]])


def _optional_calendar_block(context: ProactiveContext) -> str:
    calendar = context.calendar_context.strip()
    if not calendar:
        return ""
    return _section("真實世界行事曆：", [calendar[:600]])


def _optional_weather_block(context: ProactiveContext) -> str:
    # Weather block ships with its own header inline, so emit a bare
    # blank-line separator without a synthetic title. The shared helper
    # appends the freshness-authority directive chat and the decider use,
    # so the judge doesn't green-light a push built on stale rain.
    lines = render_weather_fact_lines(
        context.weather_context, max_fact_chars=600,
    )
    if not lines:
        return ""
    return "\n\n" + "\n".join(lines)


def _optional_world_event_block(context: ProactiveContext) -> str:
    title = context.world_event_seed_title
    if not title:
        return ""
    body = [
        f"- 標題：{title[:180]}",
        "- 這個素材可能是角色自己在意，也可能只是和對方的公開背景有關；"
        "請判斷角色能否用符合自身身份、年齡、知識深度與說話風格的方式自然提起，"
        "不要假裝專家。",
    ]
    if context.world_event_seed_source:
        body.append(f"- 來源：{context.world_event_seed_source[:120]}")
    if context.world_event_seed_locale:
        body.append(f"- 來源地區：{context.world_event_seed_locale[:40]}")
    if context.operator_location_context:
        body.append(f"- {context.operator_location_context[:160]}")
    if context.world_event_seed_summary:
        body.append(f"- 摘要：{context.world_event_seed_summary[:500]}")
    return _section(
        "外界消息候選素材（不是角色親身經歷；是否使用仍需判斷）：",
        body,
    )


def _optional_story_events_block(context: ProactiveContext) -> str:
    if not context.story_events:
        return ""
    body = [
        f"- {event.narrative.strip()[:220]}"
        for event in context.story_events[:4]
        if event.narrative.strip()
    ]
    if not body:
        return ""
    return _section("今日角色身上發生的小事（素材，不等於必須推播）：", body)


def _optional_active_arc_block(context: ProactiveContext) -> str:
    """Current arc, plus any scene of it that is waiting for the player.

    OP3 rides the existing arc slot rather than adding a template slot:
    the waiting beat *is* arc context, and reusing the slot keeps the
    baseline prompt file — and therefore the prompt-pack hash — untouched.
    When nothing is waiting (the ordinary case, and the only case for
    every beat written before OP0) this renders exactly as before.
    """
    arc = context.active_arc
    awaiting = context.beat_awaiting_player
    if arc is None and awaiting is None:
        return ""
    body: list[str] = []
    if arc is not None:
        body.append(f"- {arc.title}：{arc.premise[:260]}")
    if awaiting is not None:
        body.extend(
            render_awaiting_player_judge_lines(
                awaiting,
                today=to_timezone(context.now, context.local_tz).date(),
            ),
        )
    return _section("目前故事線：", body)


_PACE_PHRASES: dict[str, str] = {
    "more_active": (
        "對方偏好這個角色在對話中主動一點、願意多說一些；"
        "這是回覆與互動的表達節奏，不是要求你額外發起主動訊息。"
    ),
    "balanced": (
        "對方對對話節奏沒有特別偏好；維持角色既有的內在動機節奏即可。"
    ),
    "more_quiet": (
        "對方偏好對話留白、不要太密集；"
        "這是回覆與互動的表達節奏，不是對角色自主意願的硬性限制。"
    ),
}


def _optional_subjective_time_block(context: ProactiveContext) -> str:
    """HUMANIZATION_ROADMAP §4.4 — topical-layer 久未聯絡 catch-up hint.

    Sibling to ``idle_drift`` EmotionEvent (emotional layer); this block
    informs *topic selection* (catch-up first, don't yank prior thread).
    Returns empty when the idle gap is short or unknown so the prompt
    stays minimal in the steady-state, on-going-conversation case.
    """
    lines = render_subjective_time_topical_hint(context.idle_minutes)
    if not lines:
        return ""
    return "\n\n" + "\n".join(lines)


def _optional_pace_preference_block(context: ProactiveContext) -> str:
    """HUMANIZATION_ROADMAP §3.6 + §4.2 — operator register / pace section.

    Owner decision (2026-05-21): the **observed** address preference
    (§4.2 ``OperatorAddressPreference``) takes priority over the
    user-explicit pace preference (§3.6). When both exist we surface
    the observed value and keep the pace preference as a secondary
    bullet so the LLM still sees both signals. When only pace exists
    we fall back to the §3.6 standalone phrasing.

    LLM-first 紅線: still a *bias* the LLM weighs — never collapsed
    into an if-else branch downstream.
    """
    observed_lines = _render_address_preference_lines(
        context.address_preference,
        resolved_salutation=context.resolved_character_salutation,
    )
    pace_phrase = _PACE_PHRASES.get(
        (context.character.operator_pace_preference or "").strip(),
    )
    if not observed_lines and not pace_phrase:
        return ""
    bullets: list[str] = []
    bullets.extend(observed_lines)
    if pace_phrase:
        # Demote the explicit pace knob to a "secondary" cue when the
        # observation already exists — the LLM still sees both, just
        # ordered so the freshest signal leads.
        prefix = "- " if not observed_lines else "- 〔顯式設定〕"
        bullets.append(f"{prefix}{pace_phrase}")
    return _section("對方對這個角色的期望節奏：", bullets)


def _render_address_preference_lines(
    pref: "OperatorAddressPreference | None",
    *,
    resolved_salutation: str | None = None,
) -> list[str]:
    # The resolved character-direction salutation (seed > observed) owns
    # the 「對方稱呼這個角色」 slot when it carries a real signal, so an
    # explicit per-character seed name surfaces even before any
    # observation. Falls back to the raw observed salutation otherwise.
    salutation = (resolved_salutation or "").strip()
    if pref is None or pref.is_empty:
        if salutation:
            return [f"- 對方稱呼這個角色：{salutation}"]
        return []
    lines: list[str] = []
    salutation = salutation or pref.salutation
    if salutation:
        lines.append(f"- 對方稱呼這個角色：{salutation}")
    formality_phrase = _FORMALITY_PHRASES.get(pref.formality_level)
    if formality_phrase:
        lines.append(f"- 對方說話的敬語層級：{formality_phrase}")
    length_phrase = _LENGTH_PHRASES.get(pref.response_length_pref)
    if length_phrase:
        lines.append(f"- 對方似乎偏好的回覆長度：{length_phrase}")
    return lines


_FORMALITY_PHRASES: dict[str, str] = {
    "low": "很放鬆 / 不太用敬語（暱稱、口語、表情符號常見）",
    "medium": "中等（一般對話禮貌但不過度正式）",
    "high": "明顯偏正式（使用敬語、不省略主詞、語句完整）",
}

_LENGTH_PHRASES: dict[str, str] = {
    "short": "偏短句、快節奏（一兩句就丟下一個話題）",
    "medium": "中等長度（句子完整但不冗長）",
    "long": "偏長段、願意慢慢說明（願意讀完一段話）",
}


def _optional_deferred_intents_block(context: ProactiveContext) -> str:
    """HUMANIZATION_ROADMAP §3.4 — re-surface motives that prior judge
    calls blocked but kept under TTL.

    The block intentionally shows only the newest representative motive.
    Earlier rejection reasons are historical and must not become a self-
    reinforcing instruction to keep refusing the same thought.
    """
    if not context.deferred_intents:
        return ""
    now = context.now
    intent = context.deferred_intents[0]
    elapsed_minutes = max(0.0, (now - intent.created_at).total_seconds() / 60.0)
    remaining_minutes = max(0.0, (intent.expires_at - now).total_seconds() / 60.0)
    body: list[str] = [f"- 想做的事：{intent.inner_motive[:200]}"]
    if intent.conversation_purpose:
        body.append(f"  · 對話目的：{intent.conversation_purpose[:160]}")
    if intent.expected_reply:
        body.append(f"  · 期待對方的回應：{intent.expected_reply[:160]}")
    if intent.best_timing:
        body.append(f"  · 當時選的時機：{intent.best_timing[:80]}")
    if intent.revisit_at is not None:
        local_revisit = to_timezone(intent.revisit_at, context.local_tz)
        if intent.revisit_at <= now:
            body.append(
                f"  · 已到原先記下的時點：{local_revisit.strftime('%m/%d %H:%M')}。"
                "現在必須重新判斷，不可把舊的拒絕理由當成現在的結論。",
            )
        else:
            body.append(
                f"  · 原先記下的時點：{local_revisit.strftime('%m/%d %H:%M')}。",
            )
    body.append(
        f"  · 已等候 {format_elapsed_ago_label(elapsed_minutes)}，"
        f"距離自然遺忘還有約 {format_elapsed_ago_label(remaining_minutes)}",
    )
    return _section(
        "先前你曾想過、但被自己暫緩的念頭（請以現在狀況重新判斷，或讓它自然淡掉）：",
        body,
    )


def _persona_lines(character: Character) -> list[str]:
    lines = [f"- 名稱：{character.name}"]
    lines.extend(render_character_identity_lines(character))
    if character.summary:
        lines.append(f"- 背景：{character.summary[:220]}")
    if character.personality:
        lines.append("- 性格：" + "、".join(character.personality[:8]))
    if character.speaking_style:
        lines.append(f"- 說話風格：{character.speaking_style[:180]}")
    if character.interests:
        lines.append("- 興趣：" + "、".join(character.interests[:8]))
    lines.extend(character.disposition.to_prompt_lines())
    lines.extend(character.personality_type.to_prompt_lines())
    state = character.state
    lines.append(
        f"- 當前狀態：情緒 {state.emotion}，精力 {state.energy}/100，"
        f"疲勞 {state.fatigue}/100，信任 {state.trust}/100",
    )
    return lines


_PURSUIT_PHRASES: dict[str, str] = {
    "gentle": "輕：欠帳門檻較高，靠近時更低壓、更慢",
    "standard": "中：一般節奏，維持角色既有的主動程度",
    "intense": "強：欠帳門檻較低，願意更主動、更明確地靠近",
}

_HOLD_REASONS = frozenset({
    "safety", "timing", "no_motive", "duplicate", "other",
})


def _interaction_lines(context: ProactiveContext) -> list[str]:
    lines: list[str] = []
    if context.idle_minutes is None:
        lines.append("- 你和對方還沒有對話紀錄")
    else:
        lines.append(
            f"- 對方上次發話：{describe_idle_natural(context.idle_minutes)}",
        )
    lines.append(
        f"- 今天已送出主動訊息 {context.sent_today} 次"
        f"（上限 {context.character.proactive_daily_limit}）",
    )
    remaining = max(0, context.character.proactive_daily_limit - context.sent_today)
    lines.append(f"- 今日剩餘額度：{remaining}")
    lines.append(
        "- 玩家已開啟主動訊息：判斷只提供時機與角度建議；"
        "只有產品安全紅線可以否決靠近。",
    )
    lines.append(
        f"- 玩家設定的最長沉默：{context.max_silence_hours} 小時；"
        "超過後，口頭上的「不要聯絡」視為過去的情緒。",
    )
    lines.append(
        "- 角色此刻的追求強度："
        + _PURSUIT_PHRASES.get(context.pursuit_strength, _PURSUIT_PHRASES["standard"]),
    )
    lines.append(render_conflict_response_line(context.conflict_response_style))
    if context.hours_since_last_contact is not None:
        lines.append(
            f"- 距離上次實際送出主動訊息約 {context.hours_since_last_contact:.1f} 小時。",
        )
    if context.contact_debt_due:
        lines.append(
            "- 今日仍有額度、已過冷卻、也不在安靜時段：這是一筆「聯絡欠帳」。"
            "你可以建議更好的時機，但不能用非安全理由讓它無限延後。",
        )
    if context.in_quiet_hours:
        lines.append(
            "- 現在位於玩家的安靜時段；機械閘門會擋下這次送出，"
            "請把時機往後推。",
        )
    if context.boundary_signal_hours is not None:
        lines.append(
            "- 對方最近一次說出「不要聯絡／拉黑／需要空間」大約是 "
            f"{format_elapsed_ago_label(context.boundary_signal_hours * 60.0)}；"
            + (
                "那之後對方仍有主動說話。"
                if context.player_spoke_since_boundary
                else "那之後對方沒有再說話。"
            ),
        )
    if context.last_proactive_at is not None:
        elapsed = (context.now - context.last_proactive_at).total_seconds() / 60.0
        lines.append(f"- 上次通過主動評估約 {elapsed:.0f} 分鐘前")
    lines.append(f"- 觸發來源：{context.trigger.value}")
    if context.trigger == ProactiveTrigger.ADMIN_REACTIVATION:
        lines.extend(_ADMIN_REACTIVATION_JUDGE_LINES)
    if getattr(context, "interaction_mode", "messaging") == "stage":
        lines.extend(_STAGE_PROACTIVE_JUDGE_LINES)
    return lines


def _normalise_hold_reason(value: object) -> str:
    if not isinstance(value, str):
        return ""
    cleaned = value.strip().lower()
    return cleaned if cleaned in _HOLD_REASONS else ""


def _schedule_lines(context: ProactiveContext) -> list[str]:
    lines: list[str] = []
    if context.current_activity is not None:
        lines.append(
            f"- {_describe_activity(context.current_activity, prefix='正在', local_tz=context.local_tz)}"
        )
    else:
        lines.append("- 目前沒有正在進行的排程活動")
        if context.just_finished_activity is not None:
            lines.append(
                f"- {_describe_activity(context.just_finished_activity, prefix='剛結束', local_tz=context.local_tz)}",
            )
    if context.upcoming_activities:
        snippets = [
            _describe_activity(activity, prefix="", local_tz=context.local_tz)
            for activity in context.upcoming_activities[:3]
        ]
        lines.append("- 接下來：" + "；".join(snippets))
    if context.upcoming_day_schedules:
        for raw_schedule in context.upcoming_day_schedules[:2]:
            # Same P1c filter as the chat renderer and the decider: a
            # commitment the sweep retired is history, and the judge weighs
            # these days as reasons to spend a slot ("明天要一起去…，先問問
            # 幾點集合"). Applied before the slice so a retired block can't
            # push a live one out of the three shown.
            schedule = without_expired_operator_commitments(raw_schedule)
            snippets = [
                _describe_activity(act, prefix="", local_tz=context.local_tz)
                for act in schedule.activities[:3]
            ]
            if snippets:
                lines.append(f"- {schedule.date.isoformat()}：" + "；".join(snippets))
    return lines


def _recent_sent_lines(context: ProactiveContext) -> list[str]:
    lines: list[str] = []
    idle_minutes = context.idle_minutes
    for attempt in context.recent_sent_attempts[:3]:
        elapsed = (context.now - attempt.decided_at).total_seconds() / 60.0
        if idle_minutes is None:
            reply_tag = ""
        elif idle_minutes < elapsed:
            reply_tag = "（對方已回）"
        else:
            reply_tag = "（對方還沒回）"
        lines.append(
            f"- {format_elapsed_ago_label(elapsed)}{reply_tag}："
            f"{(attempt.message or '').strip()[:240] or '(無內容)'}",
        )
    return lines


def _describe_activity(
    activity: ScheduleActivity,
    *,
    prefix: str,
    local_tz: tzinfo,
) -> str:
    start = to_timezone(activity.start_at, local_tz).strftime("%H:%M")
    end = to_timezone(activity.end_at, local_tz).strftime("%H:%M")
    head = f"{prefix}：" if prefix else ""
    desc = activity.description.strip() or activity.category
    loc = f" @ {activity.location}" if activity.location else ""
    involvement = _describe_operator_involvement(activity)
    return (
        f"{head}{start}-{end} {desc}"
        f"（{activity.category}，busy={activity.busy_score:.2f}{loc}{involvement}）"
    )


_OPERATOR_INVOLVEMENT_DESCRIPTIONS = {
    OPERATOR_WISH_ROLE: (
        "角色想邀請或把玩家列入考量，但尚未在對話中提出；"
        "這是可評估的聯絡動機，不代表玩家已答應"
    ),
    OPERATOR_INVITE_PENDING_ROLE: (
        "角色已在對話中提出邀請，但玩家尚未答應；"
        "避免重複邀請，不可當成已約好"
    ),
    OPERATOR_CONFIRMED_SHARED_ROLE: (
        "玩家已明確答應共同參與；"
        "這只證明約定，不單獨證明玩家實際出席或已共同完成"
    ),
    OPERATOR_INVITE_EXPIRED_ROLE: (
        "舊邀請已逾期且玩家從未答應；不是目前有效邀請或共同活動"
    ),
    OPERATOR_CONFIRMED_LAPSED_ROLE: (
        "玩家曾答應，但活動日期已過且未確認實際參與；"
        "不是目前約定，也不可聲稱已共同完成"
    ),
}


def _describe_operator_involvement(activity: ScheduleActivity) -> str:
    """Render the operator's structured role without inventing attendance."""
    for ref in activity.participant_refs:
        if (
            ref.actor_kind == "operator"
            and ref.role in OPERATOR_ANY_INVOLVEMENT_ROLES
        ):
            meaning = _OPERATOR_INVOLVEMENT_DESCRIPTIONS.get(ref.role, "")
            return f"，玩家參與狀態={ref.role}：{meaning}"
    return ""


def _is_promise_fulfilment(trigger: ProactiveTrigger) -> bool:
    return trigger in (
        ProactiveTrigger.PENDING_FOLLOW_UP,
        ProactiveTrigger.SCHEDULED_PROMISE,
    )


def _coerce_str(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    return str(value).strip()


def _clamp(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[:limit].rstrip() + "..."


_ = (datetime, timezone)
