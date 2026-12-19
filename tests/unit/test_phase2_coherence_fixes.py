"""Unit tests for Phase 2 chat coherence fixes (Fix 2A / PF-23 & Fix 2B / PF-26)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from kokoro_link.application.services.chat_service import (
    _effective_idle_minutes_excluding_sleep_and_shared,
)
from kokoro_link.application.services.feed_candidates import FeedCandidateCollector
from kokoro_link.application.services.pending_follow_up_dispatcher import (
    PendingFollowUpDispatcher,
)
from kokoro_link.application.services.proactive_dispatcher import ProactiveDispatcher
from kokoro_link.application.services.schedule_service import ScheduleService
from kokoro_link.contracts.idle_drift import IdleDrift
from kokoro_link.contracts.proactive import GateVerdict, ProactiveDecision
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.entities.conversation import (
    Conversation,
    Message,
    MessageRole,
)
from kokoro_link.domain.entities.pending_follow_up import (
    PendingFollowUp,
    PendingFollowUpStatus,
)
from kokoro_link.domain.entities.proactive_attempt import ProactiveAttempt
from kokoro_link.domain.entities.schedule import DailySchedule, ScheduleActivity
from kokoro_link.domain.value_objects.actor import ParticipantRef
from kokoro_link.domain.value_objects.feed_source import FeedSource
from kokoro_link.domain.value_objects.proactive_outcome import ProactiveOutcome
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.infrastructure.schedule.llm_planner import _build_prompt

HK_TZ = ZoneInfo("Asia/Hong_Kong")


def _make_character(
    *,
    last_active_at: datetime | None = None,
    proactive_enabled: bool = True,
) -> Character:
    state = CharacterState(
        emotion="平靜", affection=50, fatigue=0, trust=60, energy=80,
    )
    if last_active_at is not None:
        state = state.with_active_now(last_active_at)
    return Character.create(
        name="Jc",
        summary="Test character",
        personality=["溫柔"],
        interests=["電影"],
        speaking_style="自然",
        boundaries=[],
        state=state,
        proactive_enabled=proactive_enabled,
    )


# ---------------------------------------------------------------------------
# Fix 2A (PF-23): idle_drift excludes sleep and confirmed-shared intervals
# ---------------------------------------------------------------------------


def test_effective_idle_minutes_deducts_overnight_sleep_and_shared_stay() -> None:
    last_active = datetime(2026, 12, 17, 15, 30, tzinfo=timezone.utc)  # 23:30 HK
    now = datetime(2026, 12, 18, 0, 15, tzinfo=timezone.utc)  # 08:15 HK (525 min)
    sleep_act = ScheduleActivity.create(
        start_at=datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc),  # 00:00 HK
        end_at=datetime(2026, 12, 17, 23, 30, tzinfo=timezone.utc),  # 07:30 HK
        description="睡覺",
        category="sleep",
        location="玩家家",
        participant_refs=(
            ParticipantRef(
                actor_kind="operator",
                actor_id="op-1",
                display_name="Player",
                role="operator_confirmed_shared",
            ),
        ),
    )
    effective = _effective_idle_minutes_excluding_sleep_and_shared(
        last_active_at=last_active,
        now=now,
        activities=(sleep_act,),
    )
    # 525 raw min - 450 sleep min = 75 min
    assert effective == pytest.approx(75.0)


def test_effective_idle_minutes_keeps_solitary_daytime_absence() -> None:
    last_active = datetime(2026, 12, 18, 2, 0, tzinfo=timezone.utc)
    now = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)  # 480 min
    work_act = ScheduleActivity.create(
        start_at=datetime(2026, 12, 18, 2, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc),
        description="獨自工作",
        category="work",
        location="工作室",
    )
    effective = _effective_idle_minutes_excluding_sleep_and_shared(
        last_active_at=last_active,
        now=now,
        activities=(work_act,),
    )
    assert effective == pytest.approx(480.0)


def test_effective_idle_minutes_merges_overlapping_sleep_and_shared_spans() -> None:
    last_active = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)
    now = datetime(2026, 12, 17, 23, 0, tzinfo=timezone.utc)  # 480 min
    a1 = ScheduleActivity.create(
        start_at=datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 17, 20, 0, tzinfo=timezone.utc),
        description="聊天到睡著",
        category="leisure",
        participant_refs=(
            ParticipantRef(
                actor_kind="operator",
                actor_id="op-1",
                display_name="Player",
                role="operator_confirmed_shared",
            ),
        ),
    )
    a2 = ScheduleActivity.create(
        start_at=datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 17, 23, 0, tzinfo=timezone.utc),
        description="睡覺",
        category="sleep",
    )
    effective = _effective_idle_minutes_excluding_sleep_and_shared(
        last_active_at=last_active,
        now=now,
        activities=(a1, a2),
    )
    assert effective == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# Fix 2A (PF-23): ScheduleService overnight carryover + planner prompt rule
# ---------------------------------------------------------------------------


class _FakeScheduleRepo:
    def __init__(self, schedules: dict[tuple[str, date], DailySchedule]) -> None:
        self._schedules = dict(schedules)

    async def get(self, character_id: str, date_: date) -> DailySchedule | None:
        return self._schedules.get((character_id, date_))

    async def save(self, schedule: DailySchedule) -> None:
        self._schedules[(schedule.character_id, schedule.date)] = schedule


class _FakeConvRepo:
    def __init__(
        self,
        *,
        by_source: dict[str, Conversation] | None = None,
        recent: list[Message] | None = None,
    ) -> None:
        self._by_source = by_source or {}
        self._recent = recent or []

    async def latest_for_character(
        self, character_id: str, *, source: str | None = "web",
    ) -> Conversation | None:
        return self._by_source.get(source or "web")

    async def recent_messages_for_character(
        self, character_id: str, *, limit: int, exclude_tool_only: bool = False,
    ) -> list[Message]:
        return list(self._recent[-limit:])


@pytest.mark.asyncio
async def test_schedule_service_builds_overnight_carryover_note() -> None:
    char = _make_character()
    prev_day = date(2026, 12, 17)
    target = date(2026, 12, 18)
    late_shared = ScheduleActivity.create(
        start_at=datetime(2026, 12, 17, 13, 0, tzinfo=timezone.utc),  # 21:00 HK
        end_at=datetime(2026, 12, 17, 15, 45, tzinfo=timezone.utc),  # 23:45 HK
        description="留宿看電影",
        category="leisure",
        location="玩家家",
        participant_refs=(
            ParticipantRef(
                actor_kind="operator",
                actor_id="op-1",
                display_name="Player",
                role="operator_confirmed_shared",
            ),
        ),
    )
    prev_schedule = DailySchedule.create(
        character_id=char.id,
        date_=prev_day,
        activities=[late_shared],
        is_planned=True,
    )
    stage_conv = Conversation(
        id="c-stage",
        character_id=char.id,
        source="telegram_stage",
        messages=[
            Message(
                role=MessageRole.USER,
                content="晚安",
                created_at=datetime(2026, 12, 17, 15, 50, tzinfo=timezone.utc),  # 23:50 HK
            )
        ],
    )
    svc = ScheduleService(
        repository=_FakeScheduleRepo({(char.id, prev_day): prev_schedule}),
        planner=None,  # type: ignore[arg-type]
        conversation_repository=_FakeConvRepo(by_source={"telegram_stage": stage_conv}),
        local_tz=HK_TZ,
    )
    note = await svc._build_overnight_carryover_note(
        char, target=target, local_tz=HK_TZ,
    )
    assert "前一晚過夜延續事實" in note
    assert "玩家家" in note
    assert "與使用者共同參與" in note
    assert "深夜同場互動" in note

    rendered_prompt = _build_prompt(
        character=char,
        date_=target,
        recent_dialogue_summary=note,
        local_tz=HK_TZ,
    )
    assert "承接該實際過夜地點" in rendered_prompt


# ---------------------------------------------------------------------------
# Fix 2B (PF-26): ProactiveDispatcher idle, stage context, pre-delivery check
# ---------------------------------------------------------------------------


class _FakeCharRepo:
    def __init__(self, char: Character) -> None:
        self.char = char

    async def get(self, character_id: str) -> Character | None:
        return self.char


class _FakeAttemptRepo:
    def __init__(self, attempts: list[ProactiveAttempt] | None = None) -> None:
        self.attempts = list(attempts or [])

    async def list_recent_sent(
        self, character_id: str, *, limit: int = 8,
    ) -> list[ProactiveAttempt]:
        return [
            a for a in reversed(self.attempts)
            if a.character_id == character_id and a.outcome is ProactiveOutcome.SENT
        ][:limit]


@pytest.mark.asyncio
async def test_proactive_effective_idle_and_pre_delivery_freshness() -> None:
    eval_start = datetime(2026, 12, 18, 4, 0, tzinfo=timezone.utc)
    stale_active = eval_start - timedelta(minutes=30)
    char = _make_character(last_active_at=stale_active)
    fresh_msg = Message(
        role=MessageRole.USER,
        content="剛洗好澡",
        created_at=eval_start - timedelta(minutes=2),
    )
    stage_conv = Conversation(
        id="c-stage",
        character_id=char.id,
        source="telegram_stage",
        messages=[fresh_msg],
    )
    conv_repo = _FakeConvRepo(
        by_source={"telegram_stage": stage_conv},
        recent=[fresh_msg],
    )
    char_repo = _FakeCharRepo(char)
    disp = ProactiveDispatcher(
        character_repository=char_repo,  # type: ignore[arg-type]
        conversation_repository=conv_repo,  # type: ignore[arg-type]
        binding_repository=None,  # type: ignore[arg-type]
        account_repository=None,  # type: ignore[arg-type]
        attempt_repository=_FakeAttemptRepo(),  # type: ignore[arg-type]
        gate=None,  # type: ignore[arg-type]
        decider=None,  # type: ignore[arg-type]
        adapters={},
    )
    idle = await disp._effective_idle_minutes(char, eval_start)
    assert idle == pytest.approx(2.0)

    stage_hit = await disp._recent_stage_activity(char.id, now=eval_start)
    assert stage_hit is not None
    assert stage_hit[1] == "telegram_stage"
    assert stage_hit[0] == pytest.approx(2.0)

    # No update after eval_start -> allowed
    assert await disp._pre_delivery_freshness_block_reason(
        character_id=char.id,
        trigger=ProactiveTrigger.TICK,
        evaluation_started_at=eval_start,
        initial_last_active_at=stale_active,
    ) is None

    # New message arrives during eval -> blocked
    conv_repo._recent.append(
        Message(
            role=MessageRole.USER,
            content="我回來了",
            created_at=eval_start + timedelta(seconds=15),
        )
    )
    assert await disp._pre_delivery_freshness_block_reason(
        character_id=char.id,
        trigger=ProactiveTrigger.TICK,
        evaluation_started_at=eval_start,
        initial_last_active_at=stale_active,
    ) == "new message arrived during proactive evaluation"

    # Promise trigger is exempt
    assert await disp._pre_delivery_freshness_block_reason(
        character_id=char.id,
        trigger=ProactiveTrigger.SCHEDULED_PROMISE,
        evaluation_started_at=eval_start,
        initial_last_active_at=stale_active,
    ) is None


# ---------------------------------------------------------------------------
# Fix 2B (PF-26): Morning SCHEDULED_PROMISE dedup
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_morning_scheduled_promise_dedup_skips_plain_greeting_only() -> None:
    char = _make_character()
    now_hk = datetime(2026, 12, 15, 8, 19, tzinfo=HK_TZ)
    now_utc = now_hk.astimezone(timezone.utc)
    queued_at = datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc)  # 23:00 HK
    morning_sent = ProactiveAttempt.record(
        character_id=char.id,
        trigger=ProactiveTrigger.TICK,
        outcome=ProactiveOutcome.SENT,
        now=datetime(2026, 12, 15, 8, 1, tzinfo=HK_TZ).astimezone(timezone.utc),
    )
    fake_proactive = ProactiveDispatcher(
        character_repository=_FakeCharRepo(char),  # type: ignore[arg-type]
        conversation_repository=_FakeConvRepo(),  # type: ignore[arg-type]
        binding_repository=None,  # type: ignore[arg-type]
        account_repository=None,  # type: ignore[arg-type]
        attempt_repository=_FakeAttemptRepo([morning_sent]),  # type: ignore[arg-type]
        gate=None,  # type: ignore[arg-type]
        decider=None,  # type: ignore[arg-type]
        adapters={},
    )
    dispatcher = PendingFollowUpDispatcher(
        repository=None,  # type: ignore[arg-type]
        composer=None,  # type: ignore[arg-type]
        proactive_dispatcher=fake_proactive,
        character_repository=_FakeCharRepo(char),  # type: ignore[arg-type]
        local_tz=HK_TZ,
    )
    plain_morning = PendingFollowUp.new_promise(
        character_id=char.id,
        conversation_id="conv-1",
        promise_intent="明天早上 8 點傳早安叫我起床",
        scheduled_for=now_utc,
        now=queued_at,
    )
    assert await dispatcher._should_skip_duplicate_morning_promise(
        character=char, row=plain_morning, local_tz=HK_TZ, now=now_utc,
    ) is True

    media_morning = PendingFollowUp.new_promise(
        character_id=char.id,
        conversation_id="conv-1",
        promise_intent="明天早上傳一張照片跟我說早安",
        scheduled_for=now_utc,
        now=queued_at,
    )
    assert await dispatcher._should_skip_duplicate_morning_promise(
        character=char, row=media_morning, local_tz=HK_TZ, now=now_utc,
    ) is False

    afternoon = PendingFollowUp.new_promise(
        character_id=char.id,
        conversation_id="conv-1",
        promise_intent="下午三點提醒我喝水",
        scheduled_for=datetime(2026, 12, 15, 15, 0, tzinfo=HK_TZ).astimezone(timezone.utc),
        now=queued_at,
    )
    assert await dispatcher._should_skip_duplicate_morning_promise(
        character=char,
        row=afternoon,
        local_tz=HK_TZ,
        now=datetime(2026, 12, 15, 15, 0, tzinfo=HK_TZ).astimezone(timezone.utc),
    ) is False


# ---------------------------------------------------------------------------
# Fix 2B (PF-26): FeedCandidateCollector suppresses silence & solo sleep
# ---------------------------------------------------------------------------


class _FakeFeedRepo:
    async def find_by_source(self, character_id: str, source: FeedSource):
        return None


@pytest.mark.asyncio
async def test_feed_collector_suppresses_silence_and_solo_sleep_during_stage() -> None:
    now = datetime(2026, 12, 18, 0, 30, tzinfo=timezone.utc)  # 08:30 HK
    char = _make_character(last_active_at=now - timedelta(hours=10))
    solo_sleep = ScheduleActivity.create(
        start_at=now - timedelta(hours=8),
        end_at=now - timedelta(minutes=20),
        description="獨自補眠",
        category="sleep",
        location="短租房",
    )
    verified_shared = ScheduleActivity.create(
        start_at=now - timedelta(hours=8),
        end_at=now - timedelta(minutes=15),
        description="一起醒來",
        category="sleep",
        location="玩家家",
        participant_refs=(
            ParticipantRef(
                actor_kind="operator",
                actor_id="op-1",
                display_name="Player",
                role="operator_confirmed_shared",
            ),
        ),
    )
    schedule = DailySchedule.create(
        character_id=char.id,
        date_=now.astimezone(HK_TZ).date(),
        activities=[solo_sleep, verified_shared],
        is_planned=True,
    )
    stage_msg = Message(
        role=MessageRole.USER,
        content="早呀",
        created_at=now - timedelta(minutes=10),
    )
    collector = FeedCandidateCollector(
        feed_posts=_FakeFeedRepo(),  # type: ignore[arg-type]
        schedules=_FakeScheduleRepo({(char.id, schedule.date): schedule}),  # type: ignore[arg-type]
        conversations=_FakeConvRepo(  # type: ignore[arg-type]
            by_source={"telegram_stage": Conversation("cs", char.id, [stage_msg], source="telegram_stage")},
            recent=[stage_msg],
        ),
        assume_confirmed_shared_occurred=True,
    )
    candidates = await collector.collect(char, now=now, local_tz=HK_TZ)
    ref_ids = {c.source.ref_id for c in candidates}
    assert solo_sleep.id not in ref_ids
    assert verified_shared.id in ref_ids
    assert all(c.source.kind != "silence" for c in candidates)


# ---------------------------------------------------------------------------
# Regression tests: ChatService._adjust_idle_minutes_for_schedule & fail-soft
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_service_adjust_idle_minutes_uses_operator_timezone() -> None:
    from kokoro_link.application.services.chat_service import ChatService
    from kokoro_link.domain.entities.operator_profile import OperatorProfile

    # 2026-12-17 15:30 UTC == 2026-12-17 23:30 HK
    # 2026-12-18 00:15 UTC == 2026-12-18 08:15 HK (raw gap = 525 min)
    last_active = datetime(2026, 12, 17, 15, 30, tzinfo=timezone.utc)
    now_utc = datetime(2026, 12, 18, 0, 15, tzinfo=timezone.utc)
    char = _make_character(last_active_at=last_active)
    sleep_act = ScheduleActivity.create(
        start_at=datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc),  # 00:00 HK
        end_at=datetime(2026, 12, 17, 23, 30, tzinfo=timezone.utc),  # 07:30 HK (450 min)
        description="睡覺",
        category="sleep",
        location="玩家家",
    )
    hk_schedule = DailySchedule.create(
        character_id=char.id,
        date_=date(2026, 12, 18),
        activities=[sleep_act],
        is_planned=True,
    )
    requested_dates: list[date] = []

    class _ScheduleStub:
        async def get_schedule(self, character_id: str, *, date_: date):
            requested_dates.append(date_)
            if character_id == char.id and date_ == date(2026, 12, 18):
                return hk_schedule
            return None

    svc = object.__new__(ChatService)
    svc._schedule_service = _ScheduleStub()  # type: ignore[attr-defined]
    operator = OperatorProfile(
        id="op-1",
        display_name="Player",
        timezone_id="Asia/Hong_Kong",
    )
    effective = await svc._adjust_idle_minutes_for_schedule(
        character=char,
        raw_idle_minutes=525.0,
        now_utc=now_utc,
        operator=operator,
    )
    assert requested_dates == [date(2026, 12, 17), date(2026, 12, 18)]
    assert effective == pytest.approx(75.0)


@pytest.mark.asyncio
async def test_chat_service_maybe_apply_idle_drift_fails_soft_on_schedule_error() -> None:
    from kokoro_link.application.services.chat_service import ChatService
    from kokoro_link.domain.entities.operator_profile import OperatorProfile

    seen_idle_minutes: list[float] = []

    class _JudgeStub:
        async def judge(
            self,
            *,
            character: Character,
            idle_minutes: float,
            operator_primary_language: str = "zh-TW",
        ) -> IdleDrift:
            seen_idle_minutes.append(idle_minutes)
            return IdleDrift()

    class _BrokenScheduleStub:
        async def get_schedule(self, character_id: str, *, date_: date):
            raise RuntimeError("schedule boom")

    svc = object.__new__(ChatService)
    svc._idle_drift_judge = _JudgeStub()  # type: ignore[attr-defined]
    svc._idle_drift_threshold_minutes = 60.0  # type: ignore[attr-defined]
    svc._schedule_service = _BrokenScheduleStub()  # type: ignore[attr-defined]

    async def _explode(**kwargs):  # noqa: ANN003
        raise RuntimeError("unexpected adjust error")

    svc._adjust_idle_minutes_for_schedule = _explode  # type: ignore[method-assign]

    now_utc = datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)
    char = _make_character(last_active_at=now_utc - timedelta(minutes=180))
    pending_state = char.state
    operator = OperatorProfile(
        id="op-1",
        display_name="Player",
        timezone_id="Asia/Hong_Kong",
    )
    result = await svc._maybe_apply_idle_drift(
        character=char,
        pending_state=pending_state,
        idle_minutes=180.0,
        operator=operator,
        now_utc=now_utc,
    )
    assert result == pending_state
    assert seen_idle_minutes == [180.0]
