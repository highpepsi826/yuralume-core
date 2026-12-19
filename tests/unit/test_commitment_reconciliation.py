"""Focused regression coverage for exact-key post-turn reconciliation."""

from datetime import date, datetime, timezone

import pytest

from kokoro_link.application.dto.goal import CreateGoalRequest, UpdateGoalRequest
from kokoro_link.application.services.goal_service import GoalService
from kokoro_link.application.services.schedule_service import ScheduleService
from kokoro_link.application.services.story_arc_service import ArcAdjustment, StoryArcService
from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.contracts.post_turn import GoalAdjustmentSignal, ScheduleAdjustment
from kokoro_link.domain.entities.character_goal import CharacterGoal
from kokoro_link.domain.entities.schedule import DailySchedule, ScheduleActivity
from kokoro_link.domain.entities.story_arc import (
    ARC_ACTIVE,
    BEAT_PENDING,
    BEAT_REALIZED,
    StoryArc,
    StoryArcBeat,
)
from kokoro_link.infrastructure.repositories.in_memory_goals import InMemoryGoalRepository
from kokoro_link.infrastructure.repositories.in_memory_schedules import InMemoryScheduleRepository
from kokoro_link.infrastructure.repositories.in_memory_story_arcs import InMemoryStoryArcRepository
from kokoro_link.infrastructure.repositories.in_memory_pending_follow_ups import InMemoryPendingFollowUpRepository
from kokoro_link.domain.entities.pending_follow_up import PendingFollowUp, PendingFollowUpStatus


UTC = timezone.utc


class _Planner:
    async def plan_day(self, **_: object) -> DailySchedule:  # pragma: no cover
        raise AssertionError("reconciliation must not invoke planner")


def _activity(day: date, hour: int, *, key: str | None = None, first: bool = False, memorialized: bool = False) -> ScheduleActivity:
    return ScheduleActivity.create(
        start_at=datetime(day.year, day.month, day.day, hour, tzinfo=UTC),
        end_at=datetime(day.year, day.month, day.day, hour + 1, tzinfo=UTC),
        description=f"activity {hour}", category="social", commitment_key=key,
        is_first_meeting=first, memorialized=memorialized,
    )


def _schedule(character_id: str, day: date, activities: list[ScheduleActivity]) -> DailySchedule:
    return DailySchedule.create(character_id=character_id, date_=day, activities=activities)


@pytest.mark.asyncio
async def test_schedule_key_only_move_and_first_meeting_uniqueness() -> None:
    repo = InMemoryScheduleRepository()
    old_day = date(2026, 8, 30)
    new_day = date(2026, 8, 31)
    old_first = _activity(old_day, 16, key="old", first=True)
    moving = _activity(old_day, 15, key="meet", first=False)
    existing_1630 = _activity(new_day, 16)
    await repo.save(_schedule("c1", old_day, [old_first, moving]))
    await repo.save(_schedule("c1", new_day, [existing_1630]))
    service = ScheduleService(repository=repo, planner=_Planner(), local_tz=UTC)

    await service.reconcile_commitment_adjustments(
        character_id="c1",
        adjustments=[ScheduleAdjustment(
            action="modify", commitment_key="meet", is_first_meeting=True,
            target_date_iso="2026-08-31", start="18:00", end="19:00",
        )],
    )

    source = await repo.get("c1", old_day)
    destination = await repo.get("c1", new_day)
    assert source is not None and destination is not None
    assert [a.commitment_key for a in source.activities] == ["old"]
    assert old_first.is_first_meeting is True  # original object was not mutated
    stored_old = source.activities[0]
    assert stored_old.is_first_meeting is False
    assert sorted((a.start_at.hour, a.commitment_key) for a in destination.activities) == [(16, None), (18, "meet")]
    assert [a.is_first_meeting for a in destination.activities] == [False, True]


@pytest.mark.asyncio
async def test_schedule_does_not_modify_memorialized_or_ambiguous_keys() -> None:
    repo = InMemoryScheduleRepository()
    day = date(2026, 8, 31)
    memorialized = _activity(day, 10, key="locked", memorialized=True)
    first = _activity(day, 11, key="duplicate")
    second = _activity(day, 12, key="duplicate")
    await repo.save(_schedule("c1", day, [memorialized, first, second]))
    service = ScheduleService(repository=repo, planner=_Planner(), local_tz=UTC)
    await service.reconcile_commitment_adjustments(
        character_id="c1",
        adjustments=[
            ScheduleAdjustment(action="modify", commitment_key="locked", description="changed"),
            ScheduleAdjustment(action="modify", commitment_key="duplicate", description="changed"),
        ],
    )
    stored = await repo.get("c1", day)
    assert stored is not None
    assert stored.activities[0].description == "activity 10"
    assert [a.description for a in stored.activities[1:]] == ["activity 11", "activity 12"]


@pytest.mark.asyncio
async def test_story_reconciliation_updates_only_live_unique_key() -> None:
    repo = InMemoryStoryArcRepository()
    arc = StoryArc.create(character_id="c1", title="arc", premise="p", theme="custom", start_date=date(2026, 8, 1), end_date=date(2026, 9, 1))
    live = StoryArcBeat.create(arc_id=arc.id, sequence=0, scheduled_date=date(2026, 8, 30), title="old", summary="old", commitment_key="meet")
    realized = StoryArcBeat.create(arc_id=arc.id, sequence=1, scheduled_date=date(2026, 8, 31), title="done", summary="done", status=BEAT_REALIZED, commitment_key="locked")
    await repo.add(arc.with_beats([live, realized]))
    service = StoryArcService(repository=repo, planner=_Planner())
    await service.reconcile_commitment_adjustments(character_id="c1", adjustments=[
        ArcAdjustment(action="modify_beat", commitment_key="meet", title="new", summary="new", scheduled_date=date(2026, 8, 31), is_first_meeting=True),
        ArcAdjustment(action="modify_beat", commitment_key="locked", title="bad", summary="bad"),
    ])
    stored = await repo.get(arc.id)
    assert stored is not None
    assert stored.beats[0].title == "new"
    assert stored.beats[0].scheduled_date == date(2026, 8, 31)
    assert stored.beats[0].is_first_meeting is True
    assert stored.beats[1].title == "done"


@pytest.mark.asyncio
async def test_story_reconciliation_does_not_overwrite_new_terminal_status() -> None:
    repo = InMemoryStoryArcRepository()
    arc = StoryArc.create(
        character_id="c1", title="arc", premise="p", theme="custom",
        start_date=date(2026, 8, 1), end_date=date(2026, 9, 1),
    )
    beat = StoryArcBeat.create(
        arc_id=arc.id, sequence=0, scheduled_date=date(2026, 8, 30),
        title="old", summary="old", commitment_key="meet",
    )
    await repo.add(arc.with_beats([beat]))

    class _RaceRepo:
        def __init__(self) -> None:
            self.fired = False

        async def get_active_for_character(self, character_id):
            current = await repo.get_active_for_character(character_id)
            if current is not None and not self.fired:
                self.fired = True
                await StoryArcService(repository=repo, planner=_Planner()).realize_beat(
                    beat_id=beat.id, event_id="evt",
                )
            return current

        async def update_live_beat_commitment(self, *args, **kwargs):
            return await repo.update_live_beat_commitment(*args, **kwargs)

    service = StoryArcService(repository=_RaceRepo(), planner=_Planner())
    updated = await service.reconcile_commitment_adjustments(
        character_id="c1",
        adjustments=[ArcAdjustment(
            action="modify_beat", commitment_key="meet",
            title="must not land", summary="must not land",
        )],
    )
    assert updated is None
    stored = await repo.get(arc.id)
    assert stored is not None
    assert stored.beats[0].status == BEAT_REALIZED
    assert stored.beats[0].title == "old"


@pytest.mark.asyncio
async def test_goal_reconciliation_requires_one_active_key() -> None:
    repo = InMemoryGoalRepository()
    service = GoalService(repo)
    active = CharacterGoal.create(character_id="c1", content="old", commitment_key="meet")
    done = CharacterGoal.create(character_id="c1", content="done", commitment_key="locked")
    await repo.add(active)
    await repo.add(done)
    await service.update_goal(done.id, UpdateGoalRequest(status="done"))
    await service.reconcile_commitment_adjustments(character_id="c1", adjustments=[
        GoalAdjustmentSignal(commitment_key="meet", content="updated", target_date_iso="2026-08-31"),
        GoalAdjustmentSignal(commitment_key="locked", content="must stay"),
    ])
    stored_active = await repo.get(active.id)
    stored_done = await repo.get(done.id)
    assert stored_active is not None and stored_active.content == "updated"
    assert stored_active.target_date == date(2026, 8, 31)
    assert stored_done is not None and stored_done.content == "done"


@pytest.mark.asyncio
async def test_pending_promise_reconciliation_updates_open_only() -> None:
    repo = InMemoryPendingFollowUpRepository()
    now = datetime(2026, 8, 28, 12, 0, tzinfo=UTC)
    row = PendingFollowUp.new_promise(
        character_id="c1", conversation_id="conv", promise_intent="舊提醒",
        scheduled_for=datetime(2026, 8, 29, 10, 0, tzinfo=UTC),
        now=now, commitment_key="meet",
    )
    resolving = PendingFollowUp.new_promise(
        character_id="c1", conversation_id="conv", promise_intent="另一個",
        scheduled_for=datetime(2026, 8, 29, 11, 0, tzinfo=UTC),
        now=now, commitment_key="resolve",
    )
    resolving = resolving.marked_resolving(now=now)
    done = PendingFollowUp.new_promise(
        character_id="c1", conversation_id="conv", promise_intent="已完成",
        scheduled_for=datetime(2026, 8, 29, 12, 0, tzinfo=UTC),
        now=now, commitment_key="done",
    ).marked_resolved(message_text="done", now=now)
    ambiguous = PendingFollowUp.new_promise(
        character_id="c1", conversation_id="conv", promise_intent="A",
        scheduled_for=datetime(2026, 8, 29, 13, 0, tzinfo=UTC),
        now=now, commitment_key="ambiguous",
    )
    ambiguous2 = PendingFollowUp.new_promise(
        character_id="c1", conversation_id="conv", promise_intent="B",
        scheduled_for=datetime(2026, 8, 29, 14, 0, tzinfo=UTC),
        now=now, commitment_key="ambiguous",
    )
    for item in (row, resolving, done, ambiguous, ambiguous2):
        await repo.add(item)

    service = object.__new__(ChatService)
    service._pending_follow_up_repository = repo

    class _FixedClock:
        def now(self) -> datetime:
            return now

    service._clock = _FixedClock()
    from kokoro_link.contracts.post_turn import MessagePromise
    await ChatService._reconcile_message_promises(
        service,
        character_id="c1",
        promises=[
            MessagePromise(scheduled_for_iso="2026-08-29T15:30:00+00:00", intent="新提醒", commitment_key="meet"),
            MessagePromise(scheduled_for_iso="2026-08-29T16:30:00+00:00", intent="新另一個", commitment_key="resolve"),
            MessagePromise(scheduled_for_iso="2026-08-29T17:30:00+00:00", intent="不可改", commitment_key="done"),
            MessagePromise(scheduled_for_iso="2026-08-29T18:30:00+00:00", intent="不明確", commitment_key="ambiguous"),
        ],
        operator=None,
    )
    updated = await repo.get(row.id)
    updated_resolving = await repo.get(resolving.id)
    unchanged_done = await repo.get(done.id)
    unchanged_ambiguous = await repo.get(ambiguous.id)
    assert updated is not None and updated.scheduled_for.hour == 15 and updated.promise_intent == "新提醒"
    assert updated_resolving is not None and updated_resolving.scheduled_for.hour == 16
    assert unchanged_done is not None and unchanged_done.scheduled_for.hour == 12
    assert unchanged_ambiguous is not None and unchanged_ambiguous.scheduled_for.hour == 13


@pytest.mark.asyncio
async def test_chat_service_reconcile_goal_adjustments_delegates_to_goal_service() -> None:
    repo = InMemoryGoalRepository()
    goal_service = GoalService(repo)
    active = CharacterGoal.create(character_id="c1", content="old", commitment_key="meet")
    done = CharacterGoal.create(character_id="c1", content="done", commitment_key="locked")
    await repo.add(active)
    await repo.add(done)
    await goal_service.update_goal(done.id, UpdateGoalRequest(status="done"))

    service = object.__new__(ChatService)
    service._goal_service = goal_service  # type: ignore[attr-defined]
    await service._reconcile_goal_adjustments(
        character_id="c1",
        adjustments=[
            GoalAdjustmentSignal(
                commitment_key="meet",
                content="週日改約 18:00",
                target_date_iso="2026-08-31",
            ),
            GoalAdjustmentSignal(commitment_key="locked", content="must stay"),
        ],
    )
    stored_active = await repo.get(active.id)
    stored_done = await repo.get(done.id)
    assert stored_active is not None
    assert stored_active.content == "週日改約 18:00"
    assert stored_active.target_date == date(2026, 8, 31)
    assert stored_done is not None
    assert stored_done.content == "done"

    # Also returns cleanly when goal_service is not wired.
    service._goal_service = None  # type: ignore[attr-defined]
    await service._reconcile_goal_adjustments(
        character_id="c1",
        adjustments=[GoalAdjustmentSignal(commitment_key="meet", content="noop")],
    )
