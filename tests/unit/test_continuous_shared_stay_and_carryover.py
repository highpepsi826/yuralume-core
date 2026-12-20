"""Unit tests for continuous shared stay bridging, overnight carryover, and manual shared toggle (F-38)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container
from kokoro_link.api.routes.schedule import router as schedule_router
from kokoro_link.application.dto.character import CharacterResponse
from kokoro_link.application.services.schedule_service import (
    ScheduleService,
    _bridge_continuous_shared_stay,
    _detect_overnight_shared_carryover,
)
from kokoro_link.application.services.turn_snapshot_codec import schedule_to_dict
from kokoro_link.application.services.turn_undo.dependencies import UndoDependencies
from kokoro_link.application.services.turn_undo.result import UndoTally
from kokoro_link.application.services.turn_undo.step import UndoContext
from kokoro_link.application.services.turn_undo.steps.schedule import ScheduleRestoreStep
from kokoro_link.contracts.post_turn import ScheduleAdjustment
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.schedule import (
    DailySchedule,
    OPERATOR_CONFIRMED_SHARED_ROLE,
    OPERATOR_WISH_ROLE,
    OvernightSharedCarryover,
    ScheduleActivity,
    is_confirmed_shared_with_operator,
    is_morning_wakeup_continuation_activity,
    is_online_only_activity,
    is_overnight_sleep_or_stay_activity,
)
from kokoro_link.domain.entities.story_arc import StoryArcBeat
from kokoro_link.domain.entities.turn_journal import TurnJournal
from kokoro_link.domain.value_objects.actor import ParticipantRef
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.infrastructure.post_turn.llm_processor import _MAX_ADJUSTMENTS
from kokoro_link.infrastructure.repositories.in_memory_schedules import (
    InMemoryScheduleRepository,
)
from kokoro_link.infrastructure.schedule.llm_planner import (
    _build_activities,
    _drop_unconfirmed_future_operator_events,
)

HKT = timezone(timedelta(hours=8))
DAY1 = date(2026, 12, 20)
DAY2 = date(2026, 12, 21)


def _dt(d: date, hh: int, mm: int) -> datetime:
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=HKT).astimezone(timezone.utc)


def _op_ref(role: str = OPERATOR_CONFIRMED_SHARED_ROLE, name: str = "桃桃") -> ParticipantRef:
    return ParticipantRef(actor_kind="operator", actor_id=None, display_name=name, role=role)


def _act(
    d: date,
    sh: int,
    sm: int,
    eh: int,
    em: int,
    *,
    category: str = "日常",
    description: str = "活動",
    location: str | None = "秀茂坪短租套房",
    refs: tuple[ParticipantRef, ...] = (),
    companion_names: tuple[str, ...] = (),
    memorialized: bool = False,
    activity_id: str | None = None,
) -> ScheduleActivity:
    act = ScheduleActivity.create(
        start_at=_dt(d, sh, sm),
        end_at=_dt(d, eh, em),
        description=description,
        category=category,
        location=location,
        participant_refs=refs,
        companion_names=companion_names,
        memorialized=memorialized,
    )
    if activity_id is not None:
        from dataclasses import replace
        act = replace(act, id=activity_id)
    return act


def _make_character(char_id: str = "c1") -> Character:
    from dataclasses import replace

    return replace(
        Character.create(
            name="Jc",
            summary="",
            personality=("溫柔",),
            interests=(),
            speaking_style="",
            boundaries=(),
            state=CharacterState(emotion="calm", affection=60, fatigue=10, trust=70, energy=80),
        ),
        id=char_id,
    )


class _EmptyPlanner:
    async def plan_day(self, *, character: Character, date_: date, local_tz, **_: object) -> DailySchedule:
        return DailySchedule.create(character_id=character.id, date_=date_, activities=[], is_planned=True)


class _StubCharacterService:
    def __init__(self, character: Character) -> None:
        self._character = character

    async def get_character(self, character_id: str):
        return CharacterResponse.from_domain(self._character) if character_id == self._character.id else None

    async def get_character_entity(self, character_id: str) -> Character | None:
        return self._character if character_id == self._character.id else None


@dataclass
class _StubContainer:
    schedule_service: ScheduleService
    character_service: _StubCharacterService


def _build_client(repo: InMemoryScheduleRepository, character: Character) -> TestClient:
    service = ScheduleService(repository=repo, planner=_EmptyPlanner(), local_tz=HKT)
    container = _StubContainer(
        schedule_service=service,
        character_service=_StubCharacterService(character),
    )
    app = FastAPI()
    app.state.container = container
    app.dependency_overrides[get_container] = lambda: container
    app.include_router(schedule_router, prefix="/api/v1")
    return TestClient(app)


# ---------------------------------------------------------------------------
# Part 1 — Domain helpers & overnight carryover detection
# ---------------------------------------------------------------------------

def test_domain_helpers_classify_activities() -> None:
    online = _act(DAY1, 9, 0, 10, 0, category="互動聊天", location="線上聊天")
    sleep = _act(DAY1, 22, 0, 23, 59, category="共同就寢", description="與桃桃一起睡覺")
    morning = _act(DAY2, 8, 30, 9, 30, category="起床與早餐", description="和桃桃一起醒來吃早餐")
    work = _act(DAY2, 9, 30, 12, 0, category="逐字稿工具開發", description="自己寫程式")

    assert is_online_only_activity(online) is True
    assert is_overnight_sleep_or_stay_activity(online) is False
    assert is_overnight_sleep_or_stay_activity(sleep) is True
    assert is_morning_wakeup_continuation_activity(morning) is True
    assert is_morning_wakeup_continuation_activity(work) is False


def test_detect_overnight_shared_carryover_cases() -> None:
    # 22:00–23:59 physical shared sleep -> detected
    sleep_sched = DailySchedule.create(
        character_id="c1",
        date_=DAY1,
        activities=[
            _act(
                DAY1, 22, 0, 23, 59,
                category="共同就寢",
                description="與桃桃一起過夜",
                location="秀茂坪短租套房",
                refs=(_op_ref(name="桃桃"),),
            ),
        ],
    )
    c1 = _detect_overnight_shared_carryover(sleep_sched, target=DAY2, local_tz=HKT)
    assert c1 is not None
    assert c1.display_name == "桃桃"
    assert c1.location == "秀茂坪短租套房"

    # Cross-midnight shared activity -> detected
    cross_sched = DailySchedule.create(
        character_id="c1",
        date_=DAY1,
        activities=[
            ScheduleActivity.create(
                start_at=_dt(DAY1, 23, 0),
                end_at=_dt(DAY2, 1, 0),
                category="跨年散步",
                description="和桃桃在外面散步",
                location="海邊",
                participant_refs=(_op_ref(name="桃桃"),),
            ),
        ],
    )
    assert _detect_overnight_shared_carryover(cross_sched, target=DAY2, local_tz=HKT) is not None

    # Dinner 18:45–20:00 then solo sleep -> None
    dinner_only = DailySchedule.create(
        character_id="c1",
        date_=DAY1,
        activities=[
            _act(DAY1, 18, 45, 20, 0, category="晚餐", refs=(_op_ref(),)),
            _act(DAY1, 22, 0, 23, 59, category="睡眠", description="自己睡覺"),
        ],
    )
    assert _detect_overnight_shared_carryover(dinner_only, target=DAY2, local_tz=HKT) is None

    # Online chat until 23:59 -> None
    online_late = DailySchedule.create(
        character_id="c1",
        date_=DAY1,
        activities=[
            _act(DAY1, 22, 0, 23, 59, category="互動聊天", location="線上聊天", refs=(_op_ref(),)),
        ],
    )
    assert _detect_overnight_shared_carryover(online_late, target=DAY2, local_tz=HKT) is None


# ---------------------------------------------------------------------------
# Part 1 — Planner prefix promotion, anti-fabrication, and future beat safety
# ---------------------------------------------------------------------------

def test_planner_blocks_confirmed_shared_without_carryover_and_promotes_prefix_with_carryover() -> None:
    raw_entries = [
        {
            "start": "00:00",
            "end": "08:30",
            "category": "睡眠",
            "description": "承接前一晚與桃桃過夜",
            "location": "秀茂坪短租套房",
            "operator_involvement": "operator_confirmed_shared",
        },
        {
            "start": "08:30",
            "end": "09:30",
            "category": "起床與早餐",
            "description": "和桃桃一起醒來吃早餐",
            "location": "秀茂坪短租套房",
            "operator_involvement": None,
        },
        {
            "start": "09:30",
            "end": "11:30",
            "category": "工具開發",
            "description": "自己寫逐字稿工具",
            "location": "工作桌",
            "operator_involvement": None,
        },
        {
            "start": "11:30",
            "end": "12:30",
            "category": "午餐",
            "description": "假裝跟桃桃吃午餐",
            "location": "餐廳",
            "operator_involvement": "operator_confirmed_shared",
        },
    ]

    # Without carryover: strict anti-fabrication strips every operator_confirmed_shared
    no_carryover = _build_activities(
        raw_entries,
        date_=DAY2,
        local_tz=HKT,
        overnight_shared_carryover=None,
        operator_reference_names=("桃桃",),
    )
    assert all(not is_confirmed_shared_with_operator(a) for a in no_carryover)

    # With verified carryover: only contiguous 00:00 morning prefix promoted; stops at work block
    carryover = OvernightSharedCarryover(display_name="桃桃", location="秀茂坪短租套房")
    with_carryover = _build_activities(
        raw_entries,
        date_=DAY2,
        local_tz=HKT,
        overnight_shared_carryover=carryover,
        operator_reference_names=("桃桃",),
    )
    assert is_confirmed_shared_with_operator(with_carryover[0]) is True
    assert with_carryover[0].participant_refs[0].display_name == "桃桃"
    assert is_confirmed_shared_with_operator(with_carryover[1]) is True
    assert is_confirmed_shared_with_operator(with_carryover[2]) is False
    # Later block stays stripped even though raw JSON claimed confirmed_shared
    assert is_confirmed_shared_with_operator(with_carryover[3]) is False

    # Future story beat guard must NOT delete verified confirmed-shared morning continuation
    future_beat = StoryArcBeat.create(
        arc_id="arc1",
        sequence=1,
        title="見面",
        summary="以後見面",
        scheduled_date=DAY2 + timedelta(days=2),
        tension="rising",
    )
    kept = _drop_unconfirmed_future_operator_events(
        with_carryover,
        operator_reference_names=("桃桃",),
        pre_committed_activities=(),
    )
    assert future_beat.scheduled_date > DAY2
    # Both grounded morning carryover blocks and solo work are kept; the
    # fabricated lunch ("假裝跟桃桃吃午餐") had its flag stripped so the
    # future-beat guard rightly drops it.
    assert len(kept) == 3
    assert is_confirmed_shared_with_operator(kept[0]) is True
    assert is_confirmed_shared_with_operator(kept[1]) is True
    assert all(a.category != "午餐" for a in kept)


@pytest.mark.asyncio
async def test_sync_next_day_overnight_carryover_respects_manual_and_memorialized() -> None:
    repo = InMemoryScheduleRepository()
    service = ScheduleService(repository=repo, planner=_EmptyPlanner(), local_tz=HKT)
    char = _make_character()

    day1 = DailySchedule.create(
        character_id=char.id,
        date_=DAY1,
        activities=[
            _act(DAY1, 20, 0, 22, 0, category="休息", activity_id="a_rest"),
            _act(DAY1, 22, 0, 23, 59, category="就寢", description="準備睡覺", activity_id="a_sleep"),
        ],
        is_planned=True,
    )
    day2 = DailySchedule.create(
        character_id=char.id,
        date_=DAY2,
        activities=[
            _act(DAY2, 0, 0, 8, 30, category="睡眠", description="睡覺", activity_id="b_sleep"),
            _act(DAY2, 8, 30, 9, 30, category="起床與早餐", description="起床吃早餐", activity_id="b_wake"),
            _act(DAY2, 9, 30, 12, 0, category="工作", description="寫程式", activity_id="b_work"),
        ],
        is_planned=True,
    )
    await repo.save(day1)
    await repo.save(day2)

    await service.apply_adjustments(
        character_id=char.id,
        adjustments=[
            ScheduleAdjustment(
                action="modify",
                activity_id="a_sleep",
                operator_involvement=OPERATOR_CONFIRMED_SHARED_ROLE,
                operator_display_name="桃桃",
                description="與桃桃共同就寢過夜",
            ),
        ],
        date_=DAY1,
        character=char,
        manual=False,
    )
    reloaded_day2 = await repo.get(char.id, DAY2)
    assert reloaded_day2 is not None
    assert is_confirmed_shared_with_operator(reloaded_day2.activities[0]) is True
    assert is_confirmed_shared_with_operator(reloaded_day2.activities[1]) is True
    assert is_confirmed_shared_with_operator(reloaded_day2.activities[2]) is False

    # If day2 is manually_adjusted, automatic sync leaves it untouched
    day2_manual = DailySchedule.create(
        character_id=char.id,
        date_=DAY2,
        activities=[
            _act(DAY2, 0, 0, 8, 30, category="睡眠", description="睡覺", activity_id="b_sleep2"),
        ],
        is_planned=True,
    ).with_manual_adjustment()
    await repo.save(day2_manual)
    await service.apply_adjustments(
        character_id=char.id,
        adjustments=[
            ScheduleAdjustment(
                action="modify",
                activity_id="a_sleep",
                operator_involvement=OPERATOR_CONFIRMED_SHARED_ROLE,
                operator_display_name="桃桃",
                description="與桃桃一起睡",
            ),
        ],
        date_=DAY1,
        character=char,
        manual=False,
    )
    still_manual = await repo.get(char.id, DAY2)
    assert still_manual is not None
    assert is_confirmed_shared_with_operator(still_manual.activities[0]) is False


# ---------------------------------------------------------------------------
# Part 2 — Continuous shared stay bridging & TurnUndo & prompt rule
# ---------------------------------------------------------------------------

def test_bridge_continuous_shared_stay_and_negative_guards() -> None:
    # Dinner 18:45–20:00 -> shower 20:00–21:00 -> wish leisure 21:00–22:00 (with pet) -> sleep 22:00–23:59
    dinner = _act(DAY1, 18, 45, 20, 0, category="晚餐", location="秀茂坪短租套房", refs=(_op_ref(),), activity_id="dinner")
    shower = _act(DAY1, 20, 0, 21, 0, category="盥洗", location="秀茂坪短租套房浴室", activity_id="shower")
    leisure = _act(
        DAY1, 21, 0, 22, 0,
        category="夜間休閒",
        location="秀茂坪短租套房",
        refs=(_op_ref(role=OPERATOR_WISH_ROLE, name="使用者"),),
        companion_names=("墨墨",),
        activity_id="leisure",
    )
    sleep = _act(DAY1, 22, 0, 23, 59, category="共同就寢", location="秀茂坪短租套房", refs=(_op_ref(),), activity_id="sleep")

    bridged = _bridge_continuous_shared_stay(
        [dinner, shower, leisure, sleep],
        newly_confirmed_ids={"sleep"},
        local_tz=HKT,
    )
    assert all(is_confirmed_shared_with_operator(a) for a in bridged)
    assert bridged[2].participant_refs[0].display_name == "桃桃"

    # Online chat endpoint -> never bridged
    online_a = _act(DAY1, 18, 0, 19, 0, category="互動聊天", location="線上聊天", refs=(_op_ref(),), activity_id="oa")
    gap = _act(DAY1, 19, 0, 20, 0, category="休息", location="秀茂坪短租套房", activity_id="og")
    sleep_b = _act(DAY1, 20, 0, 21, 0, category="晚餐", location="秀茂坪短租套房", refs=(_op_ref(),), activity_id="ob")
    out_online = _bridge_continuous_shared_stay([online_a, gap, sleep_b], newly_confirmed_ids={"ob"}, local_tz=HKT)
    assert is_confirmed_shared_with_operator(out_online[1]) is False

    # Work/commute in the middle -> never bridged
    work_mid = _act(DAY1, 20, 0, 21, 0, category="上班", location="公司", activity_id="wm")
    out_work = _bridge_continuous_shared_stay([dinner, work_mid, sleep], newly_confirmed_ids={"sleep"}, local_tz=HKT)
    assert is_confirmed_shared_with_operator(out_work[1]) is False

    # Gap > 4 hours -> never bridged
    morning = _act(DAY1, 9, 0, 10, 0, category="早餐", location="秀茂坪短租套房", refs=(_op_ref(),), activity_id="morn")
    mid_long = _act(DAY1, 10, 0, 15, 0, category="閱讀", location="秀茂坪短租套房", activity_id="ml")
    evening = _act(DAY1, 15, 0, 16, 0, category="茶敘", location="秀茂坪短租套房", refs=(_op_ref(),), activity_id="eve")
    out_gap = _bridge_continuous_shared_stay([morning, mid_long, evening], newly_confirmed_ids={"eve"}, local_tz=HKT)
    assert is_confirmed_shared_with_operator(out_gap[1]) is False

    # Memorialized middle block stays untouched while un-memorialized middle block bridges
    shower_mem = _act(DAY1, 20, 0, 21, 0, category="盥洗", location="秀茂坪短租套房", memorialized=True, activity_id="sm")
    out_mem = _bridge_continuous_shared_stay([dinner, shower_mem, leisure, sleep], newly_confirmed_ids={"sleep"}, local_tz=HKT)
    assert is_confirmed_shared_with_operator(out_mem[1]) is False
    assert is_confirmed_shared_with_operator(out_mem[2]) is True


@pytest.mark.asyncio
async def test_two_turn_bridge_manual_skip_and_turn_undo() -> None:
    repo = InMemoryScheduleRepository()
    service = ScheduleService(repository=repo, planner=_EmptyPlanner(), local_tz=HKT)
    char = _make_character()

    initial = DailySchedule.create(
        character_id=char.id,
        date_=DAY1,
        activities=[
            _act(DAY1, 18, 45, 20, 0, category="晚餐", location="家", activity_id="t_dinner"),
            _act(DAY1, 20, 0, 22, 0, category="休息", location="家", activity_id="t_mid"),
            _act(DAY1, 22, 0, 23, 59, category="共同就寢", location="家", activity_id="t_sleep"),
        ],
        is_planned=True,
    )
    await repo.save(initial)
    snapshot = schedule_to_dict(initial)

    # Turn 1 confirms dinner only
    await service.apply_adjustments(
        character_id=char.id,
        adjustments=[
            ScheduleAdjustment(
                action="modify",
                activity_id="t_dinner",
                operator_involvement=OPERATOR_CONFIRMED_SHARED_ROLE,
                operator_display_name="桃桃",
            ),
        ],
        date_=DAY1,
        character=char,
        manual=False,
    )
    after_t1 = await repo.get(char.id, DAY1)
    assert after_t1 is not None
    assert is_confirmed_shared_with_operator(after_t1.activities[1]) is False

    # Turn 2 confirms sleep -> bridges t_mid automatically
    await service.apply_adjustments(
        character_id=char.id,
        adjustments=[
            ScheduleAdjustment(
                action="modify",
                activity_id="t_sleep",
                operator_involvement=OPERATOR_CONFIRMED_SHARED_ROLE,
                operator_display_name="桃桃",
            ),
        ],
        date_=DAY1,
        character=char,
        manual=False,
    )
    after_t2 = await repo.get(char.id, DAY1)
    assert after_t2 is not None
    assert all(is_confirmed_shared_with_operator(a) for a in after_t2.activities)

    # Turn undo restores the whole pre-bridge schedule
    journal = TurnJournal(
        id="j1",
        conversation_id="conv1",
        character_id=char.id,
        turn_index=0,
        turn_started_at=_dt(DAY1, 21, 55),
        prev_character_state={},
        prev_daily_schedule=snapshot,
    )
    await ScheduleRestoreStep().apply(
        UndoContext(
            journal=journal,
            deps=UndoDependencies(
                journals=None,  # type: ignore[arg-type]
                conversations=None,  # type: ignore[arg-type]
                characters=None,  # type: ignore[arg-type]
                memories=None,  # type: ignore[arg-type]
                schedules=repo,
            ),
            now=_dt(DAY1, 22, 5),
        ),
        UndoTally(),
    )
    restored = await repo.get(char.id, DAY1)
    assert restored is not None
    assert all(not is_confirmed_shared_with_operator(a) for a in restored.activities)


def test_post_turn_prompt_includes_continuous_stay_rule_and_limit_is_6() -> None:
    text = Path("src/kokoro_link/data/prompts/post_turn/processor.txt").read_text(encoding="utf-8")
    assert "連續共處／留宿區間" in text
    assert _MAX_ADJUSTMENTS == 6


# ---------------------------------------------------------------------------
# Part 3 — Manual UI/API shared_with_operator toggle
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_schedule_routes_shared_with_operator_post_and_patch() -> None:
    repo = InMemoryScheduleRepository()
    char = _make_character()
    npc_ref = ParticipantRef(actor_kind="character", actor_id="npc1", display_name="米菈", role="companion")
    existing = DailySchedule.create(
        character_id=char.id,
        date_=DAY2,
        activities=[
            _act(DAY2, 8, 30, 9, 30, category="起床與早餐", description="吃早餐", refs=(npc_ref,), activity_id="wake1"),
            _act(DAY2, 0, 0, 8, 30, category="睡眠", description="睡眠", memorialized=True, activity_id="mem1"),
        ],
        is_planned=True,
    )
    await repo.save(existing)
    client = _build_client(repo, char)

    # POST with shared_with_operator=True
    r_add = client.post(
        f"/api/v1/characters/{char.id}/schedule/activities?date={DAY2.isoformat()}",
        json={
            "start": "18:00",
            "end": "19:30",
            "description": "一起吃晚餐",
            "category": "晚餐",
            "location": "秀茂坪短租套房",
            "shared_with_operator": True,
        },
    )
    assert r_add.status_code == 201
    added = [a for a in r_add.json()["activities"] if a["description"] == "一起吃晚餐"][0]
    assert any(r["actor_kind"] == "operator" and r["role"] == OPERATOR_CONFIRMED_SHARED_ROLE for r in added["participant_refs"])

    # PATCH wake1 True -> adds operator_confirmed_shared and keeps npc_ref
    r_on = client.patch(
        f"/api/v1/characters/{char.id}/schedule/activities/wake1?date={DAY2.isoformat()}",
        json={"shared_with_operator": True},
    )
    assert r_on.status_code == 200
    wake_on = [a for a in r_on.json()["activities"] if a["id"] == "wake1"][0]
    assert any(r["actor_kind"] == "operator" and r["role"] == OPERATOR_CONFIRMED_SHARED_ROLE for r in wake_on["participant_refs"])
    assert any(r["actor_kind"] == "character" and r["display_name"] == "米菈" for r in wake_on["participant_refs"])

    # PATCH wake1 omitting shared_with_operator -> keeps operator_confirmed_shared
    r_keep = client.patch(
        f"/api/v1/characters/{char.id}/schedule/activities/wake1?date={DAY2.isoformat()}",
        json={"description": "一起吃早餐"},
    )
    assert r_keep.status_code == 200
    wake_keep = [a for a in r_keep.json()["activities"] if a["id"] == "wake1"][0]
    assert any(r["actor_kind"] == "operator" and r["role"] == OPERATOR_CONFIRMED_SHARED_ROLE for r in wake_keep["participant_refs"])

    # PATCH wake1 False -> clears operator ref while preserving npc_ref
    r_off = client.patch(
        f"/api/v1/characters/{char.id}/schedule/activities/wake1?date={DAY2.isoformat()}",
        json={"shared_with_operator": False},
    )
    assert r_off.status_code == 200
    wake_off = [a for a in r_off.json()["activities"] if a["id"] == "wake1"][0]
    assert not any(r["actor_kind"] == "operator" for r in wake_off["participant_refs"])
    assert any(r["actor_kind"] == "character" and r["display_name"] == "米菈" for r in wake_off["participant_refs"])

    # PATCH memorialized block -> remains protected (no operator ref added)
    r_mem = client.patch(
        f"/api/v1/characters/{char.id}/schedule/activities/mem1?date={DAY2.isoformat()}",
        json={"shared_with_operator": True},
    )
    assert r_mem.status_code == 200
    mem = [a for a in r_mem.json()["activities"] if a["id"] == "mem1"][0]
    assert mem["participant_refs"] == []
