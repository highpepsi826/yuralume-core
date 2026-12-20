"""Tests for Phase 1 of COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md (I-21).

Covers:
- T1 (Direction B): ``is_confirmed_shared_with_operator`` and
  ``schedule_yields_to_conversation`` no longer blocked by ``operator_wish``
  or ``operator_invite_pending``.
- T2 (Direction A): ``ChatService._derive_stage_copresence`` surfaces the
  current solo / wish / pending activity on live ``stage`` turns, converges on
  ``operator_confirmed_shared``, and skips memorialized activities.
- T3: ``PostTurnEnqueuer`` -> ``PostTurnHandler`` -> ``run_post_turn_for_record``
  propagates ``is_stage`` and falls back to ``conversation.source.endswith("_stage")``
  when older queued payloads omit the flag.
- T4: ``LLMPostTurnProcessor._build_prompt`` is byte-identical when
  ``stage_copresence=None``, and renders the stage block + rule otherwise.
- ``stage_presence_store`` round-trip and fail-soft handling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

import pytest

from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.application.services.post_turn_runner import (
    PostTurnEnqueuer,
    PostTurnHandler,
)
from kokoro_link.application.services.schedule_service import ScheduleService
from kokoro_link.application.services.stage_presence_store import (
    read_stage_presence,
    write_stage_presence,
)
from kokoro_link.contracts.background_jobs import ClaimedJob
from kokoro_link.contracts.post_turn import PostTurnResult
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import (
    Conversation,
    Message,
    MessageRole,
)
from kokoro_link.domain.entities.schedule import (
    OPERATOR_CONFIRMED_SHARED_ROLE,
    OPERATOR_INVITE_PENDING_ROLE,
    OPERATOR_WISH_ROLE,
    DailySchedule,
    ScheduleActivity,
    is_confirmed_shared_with_operator,
)
from kokoro_link.domain.value_objects.actor import ParticipantRef
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.ongoing_interaction import (
    BoundaryCrossing,
    OngoingInteraction,
    StageCopresenceContext,
    schedule_yields_to_conversation,
)
from kokoro_link.infrastructure.llm.fake import FakeChatModel
from kokoro_link.infrastructure.llm.registry import InMemoryChatModelRegistry
from kokoro_link.infrastructure.memory.in_memory import InMemoryMemoryRepository
from kokoro_link.infrastructure.post_turn.llm_processor import _build_prompt
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_schedules import (
    InMemoryScheduleRepository,
)
from kokoro_link.infrastructure.state.simple import SimpleStateEngine

UTC = timezone.utc
NOW = datetime(2026, 12, 20, 13, 30, tzinfo=UTC)  # 21:30 HK


def _character() -> Character:
    return Character.create(
        name="Jc",
        summary="",
        personality=[],
        interests=[],
        speaking_style="",
        boundaries=[],
        state=CharacterState(
            emotion="neutral", affection=50, fatigue=0, trust=50, energy=100,
        ),
    )


def _activity(
    *,
    role: str | None = None,
    memorialized: bool = False,
    description: str = "夜間休閒與獨處",
    location: str = "秀茂坪短租套房",
    start_offset_min: int = -30,
    end_offset_min: int = 30,
) -> ScheduleActivity:
    refs = (
        (
            ParticipantRef(
                actor_kind="operator",
                actor_id=None,
                display_name="桃桃",
                role=role,
            ),
        )
        if role is not None
        else ()
    )
    return ScheduleActivity.create(
        start_at=NOW + timedelta(minutes=start_offset_min),
        end_at=NOW + timedelta(minutes=end_offset_min),
        description=description,
        category="leisure",
        location=location,
        busy_score=0.2,
        participant_refs=refs,
        memorialized=memorialized,
    )


class _RecordingProcessor:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def process(
        self,
        *,
        character,
        conversation_id,
        user_message,
        assistant_message,
        recent_messages=None,
        active_schedule=None,
        active_arc=None,
        operator=None,
        content_mode="normal",
        now=None,
        peer_context_lines=None,
        player_persona_note="",
        disclosure_candidates=None,
        boundary_crossing=None,
        stage_copresence=None,
        open_promises=None,
        active_open_loops=None,
    ) -> PostTurnResult:
        self.calls.append(
            {
                "boundary_crossing": boundary_crossing,
                "stage_copresence": stage_copresence,
            },
        )
        return PostTurnResult()


class _FakeKVRepo:
    def __init__(self, *, fail: bool = False) -> None:
        self.store: dict[str, str] = {}
        self.fail = fail

    async def get(self, key: str) -> str | None:
        if self.fail:
            raise RuntimeError("kv down")
        return self.store.get(key)

    async def set(self, key: str, value: str) -> None:
        if self.fail:
            raise RuntimeError("kv down")
        self.store[key] = value


class _FakeQueue:
    def __init__(self) -> None:
        self.specs: list = []

    async def enqueue(self, spec, *, now=None):
        self.specs.append(spec)
        return "job-1"


class _FakeLease:
    async def current(self, name: str):
        return ("coord", 1, NOW + timedelta(minutes=5))


class _FixedClock:
    def now(self) -> datetime:
        return NOW


def _make_chat_service(
    *,
    character: Character,
    activity: ScheduleActivity | None,
    processor: _RecordingProcessor,
    conversations: InMemoryConversationRepository | None = None,
) -> ChatService:
    chars = InMemoryCharacterRepository()
    convs = conversations or InMemoryConversationRepository()
    scheds = InMemoryScheduleRepository()
    models = InMemoryChatModelRegistry(default_provider_id="fake")
    models.register(FakeChatModel(provider_id="fake"))
    svc = ChatService(
        character_repository=chars,
        conversation_repository=convs,
        memory_repository=InMemoryMemoryRepository(),
        model_registry=models,
        prompt_context_builder=DefaultPromptContextBuilder(),
        state_engine=SimpleStateEngine(),
        schedule_service=ScheduleService(repository=scheds, planner=None, local_tz=UTC),  # type: ignore[arg-type]
        post_turn_processor=processor,
        clock=_FixedClock(),
    )
    svc.__test_chars = chars  # type: ignore[attr-defined]
    svc.__test_scheds = scheds  # type: ignore[attr-defined]
    svc.__test_convs = convs  # type: ignore[attr-defined]
    svc._test_activity = activity  # type: ignore[attr-defined]
    return svc


async def _seed_service(svc: ChatService, character: Character, activity: ScheduleActivity | None) -> None:
    await svc._character_repository.save(character)
    if activity is not None:
        sched = DailySchedule.create(
            character_id=character.id,
            date_=NOW.date(),
            activities=[activity],
            is_planned=True,
        )
        await svc._schedule_service._repository.save(sched)


# --- T1: Direction B ---


def test_operator_wish_and_pending_invite_do_not_block_yield() -> None:
    ongoing = OngoingInteraction(
        last_exchange_at=NOW - timedelta(minutes=1),
        minutes_since=1,
        streak_started_at=NOW - timedelta(minutes=45),
        activity_started_during_streak=True,
    )
    solo = _activity(role=None)
    wish = _activity(role=OPERATOR_WISH_ROLE)
    pending = _activity(role=OPERATOR_INVITE_PENDING_ROLE)
    shared = _activity(role=OPERATOR_CONFIRMED_SHARED_ROLE)

    assert not is_confirmed_shared_with_operator(solo)
    assert not is_confirmed_shared_with_operator(wish)
    assert not is_confirmed_shared_with_operator(pending)
    assert is_confirmed_shared_with_operator(shared)

    assert schedule_yields_to_conversation(ongoing, solo) is True
    assert schedule_yields_to_conversation(ongoing, wish) is True
    assert schedule_yields_to_conversation(ongoing, pending) is True
    assert schedule_yields_to_conversation(ongoing, shared) is False


# --- T2: Direction A derivation ---


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role,memorialized,expect_context",
    [
        (None, False, True),
        (OPERATOR_WISH_ROLE, False, True),
        (OPERATOR_INVITE_PENDING_ROLE, False, True),
        (OPERATOR_CONFIRMED_SHARED_ROLE, False, False),
        (None, True, False),
    ],
)
async def test_derive_stage_copresence_states(
    role: str | None,
    memorialized: bool,
    expect_context: bool,
) -> None:
    character = _character()
    activity = _activity(role=role, memorialized=memorialized)
    proc = _RecordingProcessor()
    svc = _make_chat_service(character=character, activity=activity, processor=proc)
    await _seed_service(svc, character, activity)

    turn_msgs = (
        Message(role=MessageRole.USER, content="*坐到你旁邊*", created_at=NOW - timedelta(seconds=20)),
        Message(role=MessageRole.ASSISTANT, content="*抬眼看你* 來了？", created_at=NOW),
    )
    ctx = await svc._derive_stage_copresence(
        character=character,
        turn_messages=turn_msgs,
        local_tz=UTC,
    )
    if expect_context:
        assert isinstance(ctx, StageCopresenceContext)
        assert ctx.current_activity.id == activity.id
        assert ctx.judged_at == NOW
    else:
        assert ctx is None


@pytest.mark.asyncio
async def test_do_post_turn_prefers_boundary_crossing_over_stage_copresence() -> None:
    character = _character()
    activity = _activity(role=None, start_offset_min=-10, end_offset_min=50)
    proc = _RecordingProcessor()
    svc = _make_chat_service(character=character, activity=activity, processor=proc)
    await _seed_service(svc, character, activity)

    prior = [
        Message(role=MessageRole.USER, content="hi", created_at=NOW - timedelta(minutes=18)),
        Message(role=MessageRole.ASSISTANT, content="hey", created_at=NOW - timedelta(minutes=12)),
    ]
    turn_msgs = (
        Message(role=MessageRole.USER, content="*靠過去*", created_at=NOW - timedelta(minutes=1)),
        Message(role=MessageRole.ASSISTANT, content="*笑*", created_at=NOW),
    )
    await svc._do_post_turn(
        character=character,
        conversation_id="conv-1",
        turn_record_id="turn-1",
        user_text="*靠過去*",
        assistant_text="*笑*",
        prior_messages=prior,
        turn_messages=turn_msgs,
        is_stage=True,
    )
    assert len(proc.calls) == 1
    assert isinstance(proc.calls[0]["boundary_crossing"], BoundaryCrossing)
    assert proc.calls[0]["stage_copresence"] is None


@pytest.mark.asyncio
async def test_do_post_turn_injects_stage_copresence_after_long_gap() -> None:
    character = _character()
    activity = _activity(role=OPERATOR_WISH_ROLE, start_offset_min=-30, end_offset_min=30)
    proc = _RecordingProcessor()
    svc = _make_chat_service(character=character, activity=activity, processor=proc)
    await _seed_service(svc, character, activity)

    # 45-minute pause resets streak so BoundaryCrossing does NOT fire.
    prior = [
        Message(role=MessageRole.USER, content="hi", created_at=NOW - timedelta(minutes=50)),
        Message(role=MessageRole.ASSISTANT, content="hey", created_at=NOW - timedelta(minutes=45)),
    ]
    turn_msgs = (
        Message(role=MessageRole.USER, content="*坐下*", created_at=NOW - timedelta(seconds=30)),
        Message(role=MessageRole.ASSISTANT, content="*遞給你一杯茶*", created_at=NOW),
    )
    await svc._do_post_turn(
        character=character,
        conversation_id="conv-1",
        turn_record_id="turn-2",
        user_text="*坐下*",
        assistant_text="*遞給你一杯茶*",
        prior_messages=prior,
        turn_messages=turn_msgs,
        is_stage=True,
    )
    assert len(proc.calls) == 1
    assert proc.calls[0]["boundary_crossing"] is None
    assert isinstance(proc.calls[0]["stage_copresence"], StageCopresenceContext)
    assert proc.calls[0]["stage_copresence"].current_activity.id == activity.id


# --- T3: Distributed worker payload & source fallback ---


@pytest.mark.asyncio
async def test_post_turn_runner_propagates_is_stage_and_legacy_source_fallback() -> None:
    queue = _FakeQueue()
    enqueuer = PostTurnEnqueuer(queue=queue, coordinator_lease=_FakeLease())
    await enqueuer.enqueue(
        turn_record_id="t-1",
        conversation_id="c-1",
        character_id="ch-1",
        assistant_index=1,
        persona_enabled=True,
        content_mode="normal",
        is_stage=True,
        now=NOW,
    )
    assert queue.specs[0].payload["is_stage"] is True

    seen: list[bool] = []

    async def _stub_runner(
        *,
        turn_record_id,
        conversation_id,
        character_id,
        assistant_index,
        persona_enabled,
        content_mode,
        has_user_message=True,
        private_memory_ids=(),
        is_stage=False,
        now=None,
    ):
        seen.append(is_stage)
        return {"ok": True}

    handler = PostTurnHandler(runner=_stub_runner)
    job = ClaimedJob(
        id="j-1",
        kind="post_turn",
        attempt_count=1,
        max_attempts=3,
        fencing_epoch=1,
        idempotency_key="post_turn:t-1",
        priority=10,
        due_at=NOW,
        payload_version=1,
        payload=queue.specs[0].payload,
        lease_owner="worker-1",
        lease_until=NOW + timedelta(minutes=5),
    )
    res = await handler.handle(job, now=NOW)
    assert res.executed is True
    assert seen == [True]

    # Legacy payload (missing is_stage) still detects external telegram_stage source
    character = _character()
    activity = _activity(role=None)
    proc = _RecordingProcessor()
    convs = InMemoryConversationRepository()
    conv = Conversation.start(character_id=character.id, source="telegram_stage")
    conv = conv.append(Message(role=MessageRole.USER, content="*點頭*", created_at=NOW - timedelta(seconds=15)))
    conv = conv.append(Message(role=MessageRole.ASSISTANT, content="*笑了笑*", created_at=NOW))
    await convs.save(conv)
    svc = _make_chat_service(character=character, activity=activity, processor=proc, conversations=convs)
    await _seed_service(svc, character, activity)

    await svc.run_post_turn_for_record(
        turn_record_id="t-legacy",
        conversation_id=conv.id,
        character_id=character.id,
        assistant_index=1,
        is_stage=False,
    )
    assert len(proc.calls) == 1
    assert isinstance(proc.calls[0]["stage_copresence"], StageCopresenceContext)


# --- T4: Prompt rendering & byte-identity ---


def test_post_turn_prompt_stage_copresence_rendering() -> None:
    character = _character()
    activity = _activity(role=OPERATOR_WISH_ROLE, description="泡茶放空", location="客廳")
    schedule = DailySchedule.create(
        character_id=character.id,
        date_=NOW.date(),
        activities=[activity],
        is_planned=True,
    )
    base_a = _build_prompt(
        character=character,
        user_message="hi",
        assistant_message="hello",
        recent_messages=[],
        active_schedule=schedule,
        now=NOW,
    )
    base_b = _build_prompt(
        character=character,
        user_message="hi",
        assistant_message="hello",
        recent_messages=[],
        active_schedule=schedule,
        now=NOW,
        stage_copresence=None,
    )
    assert base_a == base_b
    assert "目前正在同場互動（面對面共處）：" not in base_a

    with_stage = _build_prompt(
        character=character,
        user_message="*坐到你旁邊*",
        assistant_message="*倒了杯茶*",
        recent_messages=[],
        active_schedule=schedule,
        now=NOW,
        stage_copresence=StageCopresenceContext(current_activity=activity, judged_at=NOW),
    )
    assert "目前正在同場互動（面對面共處）：" in with_stage
    assert activity.id in with_stage
    assert "不可填「線上聊天」" in with_stage
    assert "例外：上方出現「目前正在同場互動」區段時" in with_stage


# --- KV store round-trip & fail-soft ---


@pytest.mark.asyncio
async def test_stage_presence_store_roundtrip_and_fail_soft() -> None:
    kv = _FakeKVRepo()
    assert await read_stage_presence(kv, "c1") is None
    await write_stage_presence(kv, "c1", at=NOW, source="web_stage", mode="stage")
    rec = await read_stage_presence(kv, "c1")
    assert rec is not None
    assert rec.at == NOW
    assert rec.source == "web_stage"
    assert rec.mode == "stage"

    broken = _FakeKVRepo(fail=True)
    await write_stage_presence(broken, "c1", at=NOW, source="web_stage", mode="stage")
    assert await read_stage_presence(broken, "c1") is None
