"""Tests for Phase 2 of COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md (I-05).

Covers:
- T6: ``ProactiveDispatcher._resolve_proactive_interaction_mode`` (physical
  shared schedule vs online chat, ≤2h recent stage / web_stage KV, >2h expiry,
  switch back to remote messaging, promise/reactivation stay messaging).
- T7: ``HeuristicProactiveGate`` 15m idle floor for stage vs 10m for messaging;
  sleep & quiet hours remain enforced.
- T8: Delivery routing priority (external stage ONLY with stage formatting &
  ``<platform>_stage`` conversation -> WebUI fallback -> NO_BINDING, never
  falling back to regular messaging bot; messaging mode never hits stage bot).
- T9: ``LLMProactiveIntentionJudge`` and ``LLMProactiveDecider`` byte-identical
  for ``messaging``; stage framing injected & phone rhythm card skipped for
  ``stage``.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from kokoro_link.application.services.proactive_delivery.eligible_binding import (
    find_eligible_proactive_binding,
)
from kokoro_link.application.services.proactive_delivery.local_adapter import (
    LocalMessagingProactiveDeliveryAdapter,
)
from kokoro_link.application.services.proactive_dispatcher import (
    STAGE_PROACTIVE_MIN_IDLE_MINUTES,
    ProactiveDispatcher,
)
from kokoro_link.application.services.stage_presence_store import write_stage_presence
from kokoro_link.contracts.messaging import OutboundMessage
from kokoro_link.contracts.proactive import ProactiveContext, ProactiveDecision
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.channel_binding import ChannelBinding
from kokoro_link.domain.entities.conversation import (
    Conversation,
    Message,
    MessageRole,
)
from kokoro_link.domain.entities.messaging_account import (
    INTERACTION_MODE_MESSAGING,
    INTERACTION_MODE_STAGE,
    MessagingAccount,
)
from kokoro_link.domain.entities.schedule import (
    OPERATOR_CONFIRMED_SHARED_ROLE,
    ScheduleActivity,
)
from kokoro_link.domain.value_objects.actor import ParticipantRef
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.domain.value_objects.proactive_outcome import ProactiveOutcome
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.infrastructure.proactive.heuristic_gate import HeuristicProactiveGate
from kokoro_link.infrastructure.proactive.llm_decider import (
    _build_prompt as _build_decider_prompt,
)
from kokoro_link.infrastructure.proactive.llm_intention_judge import (
    _build_prompt as _build_judge_prompt,
)
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_channel_bindings import (
    InMemoryChannelBindingRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_messaging_accounts import (
    InMemoryMessagingAccountRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_proactive_attempts import (
    InMemoryProactiveAttemptRepository,
)

UTC = timezone.utc
NOW = datetime(2026, 12, 20, 13, 0, tzinfo=UTC)  # 21:00 HK


def _character(*, accepts_web_proactive: bool = True, idle_minutes: float = 20.0) -> Character:
    return Character.create(
        name="Jc",
        summary="",
        personality=["溫柔"],
        interests=[],
        speaking_style="簡短自然",
        boundaries=[],
        accepts_web_proactive=accepts_web_proactive,
        proactive_enabled=True,
        state=CharacterState(
            emotion="平靜",
            affection=80,
            fatigue=10,
            trust=80,
            energy=80,
            last_active_at=NOW - timedelta(minutes=idle_minutes),
        ),
    )


def _shared_activity(*, location: str = "秀茂坪短租套房", category: str = "晚餐") -> ScheduleActivity:
    return ScheduleActivity.create(
        start_at=NOW - timedelta(minutes=30),
        end_at=NOW + timedelta(minutes=30),
        description="一起吃晚餐",
        category=category,
        location=location,
        busy_score=0.3,
        participant_refs=(
            ParticipantRef(
                actor_kind="operator",
                actor_id=None,
                display_name="桃桃",
                role=OPERATOR_CONFIRMED_SHARED_ROLE,
            ),
        ),
    )


class _KV:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str) -> None:
        self.data[key] = value


class _StubDecider:
    def __init__(self, text: str = "*輕輕倒了一杯溫水放到你手邊* 剛看你發呆好一會了。") -> None:
        self.text = text
        self.seen_contexts: list[ProactiveContext] = []

    async def decide(self, context: ProactiveContext) -> ProactiveDecision:
        self.seen_contexts.append(context)
        return ProactiveDecision(should_send=True, reason="co-presence beat", message=self.text)


class _RecordingAdapter:
    def __init__(self) -> None:
        self.batches: list[tuple[OutboundMessage, ...]] = []

    async def send(self, message: OutboundMessage) -> None:
        self.batches.append((message,))

    async def send_many(self, messages) -> None:
        self.batches.append(tuple(messages))


class _FixedScheduleService:
    def __init__(self, activity: ScheduleActivity | None) -> None:
        self._activity = activity

    async def resolve_current(self, character, *, now=None, local_tz=None):
        return self._activity, [], None, None

    async def resolve_activity_at(self, character, at, *, local_tz=None):
        return self._activity


def _build_dispatcher(
    *,
    character: Character,
    activity: ScheduleActivity | None = None,
    accounts: InMemoryMessagingAccountRepository | None = None,
    bindings: InMemoryChannelBindingRepository | None = None,
    conversations: InMemoryConversationRepository | None = None,
    kv: _KV | None = None,
    tg_adapter: _RecordingAdapter | None = None,
    decider: _StubDecider | None = None,
):
    chars = InMemoryCharacterRepository()
    convs = conversations or InMemoryConversationRepository()
    accts = accounts or InMemoryMessagingAccountRepository()
    binds = bindings or InMemoryChannelBindingRepository()
    attempts = InMemoryProactiveAttemptRepository()
    adapter = tg_adapter or _RecordingAdapter()
    local_delivery = LocalMessagingProactiveDeliveryAdapter(
        account_repository=accts,
        binding_repository=binds,
        conversation_repository=convs,
        adapters={Platform.TELEGRAM: adapter},
    )
    dispatcher = ProactiveDispatcher(
        character_repository=chars,
        conversation_repository=convs,
        account_repository=accts,
        binding_repository=binds,
        attempt_repository=attempts,
        gate=HeuristicProactiveGate(local_tz=UTC),
        decider=decider or _StubDecider(),
        schedule_service=_FixedScheduleService(activity),
        local_delivery=local_delivery,
        adapters={Platform.TELEGRAM: adapter},
        runtime_settings_repository=kv or _KV(),
        clock=lambda: NOW,
        local_tz=UTC,
    )
    return dispatcher, chars, convs, accts, binds, attempts, adapter


# --- T6: Mode resolution ---


@pytest.mark.asyncio
async def test_resolve_proactive_interaction_mode_signals() -> None:
    char = _character()
    kv = _KV()
    convs = InMemoryConversationRepository()
    dispatcher, chars, *_ = _build_dispatcher(character=char, conversations=convs, kv=kv)
    await chars.save(char)

    # Physical shared schedule -> stage
    mode = await dispatcher._resolve_proactive_interaction_mode(
        character=char,
        trigger=ProactiveTrigger.TICK,
        current_activity=_shared_activity(location="秀茂坪短租套房"),
        now=NOW,
    )
    assert mode == INTERACTION_MODE_STAGE

    # Remote online-chat shared schedule -> messaging
    mode = await dispatcher._resolve_proactive_interaction_mode(
        character=char,
        trigger=ProactiveTrigger.TICK,
        current_activity=_shared_activity(location="線上聊天", category="互動聊天"),
        now=NOW,
    )
    assert mode == INTERACTION_MODE_MESSAGING

    # Promise / follow-up / reactivation always stay messaging
    for trig in (
        ProactiveTrigger.SCHEDULED_PROMISE,
        ProactiveTrigger.PENDING_FOLLOW_UP,
        ProactiveTrigger.ADMIN_REACTIVATION,
    ):
        assert (
            await dispatcher._resolve_proactive_interaction_mode(
                character=char,
                trigger=trig,
                current_activity=_shared_activity(),
                now=NOW,
            )
            == INTERACTION_MODE_MESSAGING
        )

    # Recent web_stage KV within 2h -> stage; >2h -> messaging
    await write_stage_presence(
        kv, char.id, at=NOW - timedelta(minutes=90), source="web_stage", mode="stage",
    )
    assert (
        await dispatcher._resolve_proactive_interaction_mode(
            character=char,
            trigger=ProactiveTrigger.TICK,
            current_activity=None,
            now=NOW,
        )
        == INTERACTION_MODE_STAGE
    )
    await write_stage_presence(
        kv, char.id, at=NOW - timedelta(minutes=150), source="web_stage", mode="stage",
    )
    assert (
        await dispatcher._resolve_proactive_interaction_mode(
            character=char,
            trigger=ProactiveTrigger.TICK,
            current_activity=None,
            now=NOW,
        )
        == INTERACTION_MODE_MESSAGING
    )

    # Switching back to regular telegram overrides physical shared schedule
    await write_stage_presence(
        kv, char.id, at=NOW - timedelta(minutes=10), source="telegram", mode="messaging",
    )
    assert (
        await dispatcher._resolve_proactive_interaction_mode(
            character=char,
            trigger=ProactiveTrigger.TICK,
            current_activity=_shared_activity(),
            now=NOW,
        )
        == INTERACTION_MODE_MESSAGING
    )


# --- T7: Gate 15m idle floor for stage ---


@pytest.mark.asyncio
async def test_heuristic_gate_stage_min_idle_and_safety_guards() -> None:
    gate = HeuristicProactiveGate(local_tz=UTC, quiet_hour_start=0, quiet_hour_end=7)
    char = _character()
    noon = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)

    # Default messaging floor (10m): 12m passes
    v_msg = await gate.check(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=noon,
        sent_today=0,
        last_attempt_at=None,
        idle_minutes=12.0,
        current_activity=None,
    )
    assert v_msg.passed is True

    # Stage floor (15m): 12m blocked, 16m passes
    v_blocked = await gate.check(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=noon,
        sent_today=0,
        last_attempt_at=None,
        idle_minutes=12.0,
        current_activity=None,
        min_idle_minutes=STAGE_PROACTIVE_MIN_IDLE_MINUTES,
    )
    assert v_blocked.passed is False
    assert "15min" in v_blocked.reason

    v_passed = await gate.check(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=noon,
        sent_today=0,
        last_attempt_at=None,
        idle_minutes=16.0,
        current_activity=None,
        min_idle_minutes=STAGE_PROACTIVE_MIN_IDLE_MINUTES,
    )
    assert v_passed.passed is True

    # Sleep still blocked even with stage min_idle
    sleep_act = ScheduleActivity.create(
        start_at=noon - timedelta(minutes=30),
        end_at=noon + timedelta(minutes=30),
        description="睡覺",
        category="睡眠",
        location="臥室",
        busy_score=0.95,
    )
    v_sleep = await gate.check(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=noon,
        sent_today=0,
        last_attempt_at=None,
        idle_minutes=30.0,
        current_activity=sleep_act,
        min_idle_minutes=STAGE_PROACTIVE_MIN_IDLE_MINUTES,
    )
    assert v_sleep.passed is False


# --- T8: Delivery priority ---


@pytest.mark.asyncio
async def test_stage_proactive_delivers_only_to_external_stage_binding() -> None:
    char = _character(accepts_web_proactive=True, idle_minutes=20.0)
    kv = _KV()
    await write_stage_presence(
        kv, char.id, at=NOW - timedelta(minutes=20), source="telegram_stage", mode="stage",
    )
    decider = _StubDecider("*輕輕倒了杯熱茶*\n你坐著休息一下？")
    dispatcher, chars, convs, accts, binds, _attempts, adapter = _build_dispatcher(
        character=char, kv=kv, decider=decider,
    )
    await chars.save(char)

    msg_acct = MessagingAccount.create(
        character_id=char.id,
        platform=Platform.TELEGRAM,
        interaction_mode=INTERACTION_MODE_MESSAGING,
        display_name="TG Msg",
        credentials={"bot_token": "tok-msg"},
        enabled=True,
    )
    stage_acct = MessagingAccount.create(
        character_id=char.id,
        platform=Platform.TELEGRAM,
        interaction_mode=INTERACTION_MODE_STAGE,
        display_name="TG Stage",
        credentials={"bot_token": "tok-stage"},
        enabled=True,
    )
    await accts.save(msg_acct)
    await accts.save(stage_acct)

    msg_bind = ChannelBinding.create(
        account_id=msg_acct.id, chat_ref="111", accepts_proactive=True,
    )
    stage_bind = ChannelBinding.create(
        account_id=stage_acct.id, chat_ref="222", accepts_proactive=True,
    )
    await binds.save(msg_bind)
    await binds.save(stage_bind)

    # Messaging mode still excludes stage binding
    picked_msg = await find_eligible_proactive_binding(
        account_repository=accts,
        binding_repository=binds,
        character_id=char.id,
        interaction_mode=INTERACTION_MODE_MESSAGING,
    )
    assert picked_msg is not None and picked_msg[0].id == msg_bind.id

    attempt = await dispatcher.evaluate(character_id=char.id, trigger=ProactiveTrigger.TICK, now=NOW)
    assert attempt.outcome is ProactiveOutcome.SENT
    assert attempt.binding_id == stage_bind.id
    assert attempt.metadata["interaction_mode"] == INTERACTION_MODE_STAGE
    assert decider.seen_contexts[0].interaction_mode == INTERACTION_MODE_STAGE
    assert decider.seen_contexts[0].rhythm_card_line == ""

    # Delivered via stage HTML formatting (preserved *...* as <blockquote><i>...</i></blockquote>)
    assert len(adapter.batches) == 1
    assert len(adapter.batches[0]) == 1
    sent = adapter.batches[0][0]
    assert sent.chat_ref == "222"
    assert sent.parse_mode == "HTML"
    assert "<blockquote><i>輕輕倒了杯熱茶</i></blockquote>" in sent.text

    # No duplicate web thread write (WebUI reads unified telegram_stage timeline)
    assert await convs.latest_for_character(char.id, source="web") is None
    stage_conv = await convs.latest_for_character(char.id, source="telegram_stage")
    assert stage_conv is not None and len(stage_conv.messages) == 1


@pytest.mark.asyncio
async def test_stage_proactive_falls_back_to_web_never_regular_messaging() -> None:
    char = _character(accepts_web_proactive=True, idle_minutes=20.0)
    kv = _KV()
    await write_stage_presence(
        kv, char.id, at=NOW - timedelta(minutes=20), source="web_stage", mode="stage",
    )
    dispatcher, chars, convs, accts, binds, _attempts, adapter = _build_dispatcher(
        character=char, kv=kv,
    )
    await chars.save(char)

    # Regular messaging bot accepts proactive, stage bot does NOT
    msg_acct = MessagingAccount.create(
        character_id=char.id,
        platform=Platform.TELEGRAM,
        interaction_mode=INTERACTION_MODE_MESSAGING,
        display_name="TG Msg",
        credentials={"bot_token": "tok-msg"},
        enabled=True,
    )
    stage_acct = MessagingAccount.create(
        character_id=char.id,
        platform=Platform.TELEGRAM,
        interaction_mode=INTERACTION_MODE_STAGE,
        display_name="TG Stage",
        credentials={"bot_token": "tok-stage"},
        enabled=True,
    )
    await accts.save(msg_acct)
    await accts.save(stage_acct)
    await binds.save(ChannelBinding.create(account_id=msg_acct.id, chat_ref="111", accepts_proactive=True))
    await binds.save(ChannelBinding.create(account_id=stage_acct.id, chat_ref="222", accepts_proactive=False))

    attempt = await dispatcher.evaluate(character_id=char.id, trigger=ProactiveTrigger.TICK, now=NOW)
    assert attempt.outcome is ProactiveOutcome.SENT
    assert attempt.binding_id is None
    assert adapter.batches == []  # Never leaked to regular messaging bot
    web_conv = await convs.latest_for_character(char.id, source="web")
    assert web_conv is not None and len(web_conv.messages) == 1

    # With accepts_web_proactive=False and no stage proactive binding -> NO_BINDING
    char_no_web = _character(accepts_web_proactive=False, idle_minutes=20.0)
    await write_stage_presence(
        kv, char_no_web.id, at=NOW - timedelta(minutes=20), source="web_stage", mode="stage",
    )
    await chars.save(char_no_web)
    await binds.save(
        ChannelBinding.create(
            account_id=msg_acct.id, chat_ref="333", accepts_proactive=True,
        ),
    )
    attempt_no_web = await dispatcher.evaluate(
        character_id=char_no_web.id, trigger=ProactiveTrigger.TICK, now=NOW,
    )
    assert attempt_no_web.outcome is ProactiveOutcome.NO_BINDING


# --- T9: Prompt byte-identity & stage framing ---


def test_proactive_prompts_stage_framing_and_messaging_identity() -> None:
    char = _character()
    base = ProactiveContext(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=NOW,
        current_activity=None,
        upcoming_activities=[],
        schedule=None,
        idle_minutes=20.0,
        sent_today=0,
        last_proactive_at=None,
        rhythm_card_line="靈感牌：分享一張自拍",
        interaction_mode="messaging",
    )
    judge_msg = _build_judge_prompt(base)
    decider_msg = _build_decider_prompt(base)
    assert "同場共處" not in judge_msg
    assert "面對面同場共處（I-05）" not in decider_msg
    assert "靈感牌：分享一張自拍" in decider_msg

    stage_ctx = ProactiveContext(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=NOW,
        current_activity=None,
        upcoming_activities=[],
        schedule=None,
        idle_minutes=20.0,
        sent_today=0,
        last_proactive_at=None,
        rhythm_card_line="靈感牌：分享一張自拍",
        interaction_mode="stage",
    )
    judge_stage = _build_judge_prompt(stage_ctx)
    decider_stage = _build_decider_prompt(stage_ctx)
    assert "同場共處" in judge_stage
    assert "面對面同場共處（I-05）" in decider_stage
    assert "靈感牌：分享一張自拍" not in decider_stage
