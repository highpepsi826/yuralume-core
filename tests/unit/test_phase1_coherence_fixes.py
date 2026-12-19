"""Unit tests for Phase 1 chat coherence remediation (PF-22, PF-24, PF-25)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from kokoro_link.application.services.chat_service import (
    _digest_emotion_lines,
    _digest_feed_lines,
    _digest_story_arc_lines,
)
from kokoro_link.application.services.feed_candidates import FeedCandidateCollector
from kokoro_link.application.services.relationship_milestone_service import (
    RelationshipMilestoneService,
)
from kokoro_link.application.services.schedule_memorializer import ScheduleMemorializer
from kokoro_link.bootstrap.settings import HumanizationSettings, PersonaSettings
from kokoro_link.contracts.activity_aftermath import ActivityAftermath
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import Conversation, Message, MessageRole
from kokoro_link.domain.entities.memory_item import PLAYER_KNOWLEDGE_SHARED, MemoryItem
from kokoro_link.domain.entities.operator_persona import InteractionStrength
from kokoro_link.domain.entities.schedule import (
    OPERATOR_CONFIRMED_SHARED_ROLE,
    DailySchedule,
    ScheduleActivity,
)
from kokoro_link.domain.entities.story_arc import StoryArcBeat, TENSION_SETUP
from kokoro_link.domain.services.shared_activity_evidence import (
    OperatorPresenceEvidence,
    SharedActivityEvidence,
    SharedClaimPolicy,
)
from kokoro_link.domain.value_objects.actor import ParticipantRef
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.familiarity import Familiarity
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.memory.in_memory import InMemoryMemoryRepository
from kokoro_link.infrastructure.persistence.engine import build_session_factory
from kokoro_link.infrastructure.persistence.models import (
    Base,
    ConversationRow,
    MessageRow,
    TurnJournalRow,
)
from kokoro_link.infrastructure.persona.interaction_strength_calculator import (
    InteractionStrengthCalculator,
)
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_feed_posts import (
    InMemoryFeedPostRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_schedules import (
    InMemoryScheduleRepository,
)
from kokoro_link.infrastructure.schedule.llm_aftermath import (
    _render_shared_activity_block,
)

UTC = timezone.utc
HKT = ZoneInfo("Asia/Hong_Kong")


def _char(last_active_at: datetime | None) -> Character:
    c = Character.create(
        name="Jc",
        summary="",
        personality=[],
        interests=[],
        speaking_style="",
        boundaries=[],
        state=CharacterState(
            emotion="平靜",
            affection=100,
            fatigue=5,
            trust=100,
            energy=95,
            last_active_at=last_active_at,
        ),
    )
    return replace(c, user_id="default")


def _shared_activity(start: datetime, end: datetime, desc: str) -> ScheduleActivity:
    return ScheduleActivity.create(
        start_at=start,
        end_at=end,
        description=desc,
        category="sleep",
        location="住處",
        participant_refs=(
            ParticipantRef(
                actor_kind="operator",
                actor_id=None,
                display_name="桃桃",
                role=OPERATOR_CONFIRMED_SHARED_ROLE,
            ),
        ),
    )


class _RecordingAftermath:
    def __init__(self, answer: ActivityAftermath) -> None:
        self.answer = answer
        self.seen: list[SharedActivityEvidence | None] = []

    async def judge(
        self,
        *,
        character: Character,
        activity: ScheduleActivity,
        operator_primary_language: str = "zh-TW",
        evidence: SharedActivityEvidence | None = None,
    ) -> ActivityAftermath:
        _ = character, activity, operator_primary_language
        self.seen.append(evidence)
        return self.answer


# ---------------------------------------------------------------------------
# Fix 1A (PF-22)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_memorializer_verifies_overnight_confirmed_shared_without_doubt() -> None:
    day = date(2026, 12, 18)
    start = datetime(2026, 12, 17, 16, 0, tzinfo=UTC)  # 00:00 HKT
    end = datetime(2026, 12, 17, 23, 30, tzinfo=UTC)   # 07:30 HKT
    now = datetime(2026, 12, 18, 0, 14, tzinfo=UTC)    # 08:14 HKT

    schedules = InMemoryScheduleRepository()
    memories = InMemoryMemoryRepository()
    characters = InMemoryCharacterRepository()
    convs = InMemoryConversationRepository()

    char = _char(last_active_at=datetime(2026, 12, 17, 15, 31, tzinfo=UTC))
    await characters.save(char)
    await schedules.save(
        DailySchedule.create(
            character_id=char.id,
            date_=day,
            activities=[_shared_activity(start, end, "和桃桃一起睡覺")],
        ),
    )
    conv = Conversation.start(character_id=char.id, source="telegram_stage")
    conv.messages.append(
        Message(
            role=MessageRole.USER,
            content="晚安",
            created_at=datetime(2026, 12, 17, 15, 31, tzinfo=UTC),
        ),
    )
    await convs.save(conv)

    port = _RecordingAftermath(
        ActivityAftermath(
            residue_summary="睡得很安穩。",
            emotion_tag="安心",
            factual_summary="和桃桃一起睡到早上。",
        ),
    )
    memorializer = ScheduleMemorializer(
        schedule_repository=schedules,
        memory_repository=memories,
        local_tz=HKT,
        aftermath_port=port,
        character_repository=characters,
        conversation_repository=convs,
        assume_confirmed_shared_occurred=True,
    )

    count = await memorializer.memorialize(character_id=char.id, now=now)
    assert count == 1
    assert port.seen[0] is not None
    assert port.seen[0].policy is SharedClaimPolicy.VERIFIED
    assert port.seen[0].presence is OperatorPresenceEvidence.BEFORE_ACTIVITY
    items = await memories.query(char.id, limit=10)
    assert items[0].player_knowledge == PLAYER_KNOWLEDGE_SHARED
    assert "一起睡到早上" in items[0].content


@pytest.mark.asyncio
async def test_memorializer_uses_in_window_message_even_after_only_after() -> None:
    day = date(2026, 12, 19)
    start = datetime(2026, 12, 19, 4, 7, tzinfo=UTC)
    end = datetime(2026, 12, 19, 5, 37, tzinfo=UTC)
    now = datetime(2026, 12, 19, 6, 0, tzinfo=UTC)

    schedules = InMemoryScheduleRepository()
    memories = InMemoryMemoryRepository()
    characters = InMemoryCharacterRepository()
    convs = InMemoryConversationRepository()

    # last_active_at moved past end_at (ONLY_AFTER).
    char = _char(last_active_at=datetime(2026, 12, 19, 5, 50, tzinfo=UTC))
    await characters.save(char)
    await schedules.save(
        DailySchedule.create(
            character_id=char.id,
            date_=day,
            activities=[_shared_activity(start, end, "一起吃午餐")],
        ),
    )
    conv = Conversation.start(character_id=char.id, source="telegram_stage")
    conv.messages.append(
        Message(
            role=MessageRole.USER,
            content="很好吃",
            created_at=datetime(2026, 12, 19, 4, 57, tzinfo=UTC),
        ),
    )
    await convs.save(conv)

    port = _RecordingAftermath(ActivityAftermath(factual_summary="一起吃午餐。"))
    memorializer = ScheduleMemorializer(
        schedule_repository=schedules,
        memory_repository=memories,
        local_tz=HKT,
        aftermath_port=port,
        character_repository=characters,
        conversation_repository=convs,
        assume_confirmed_shared_occurred=False,
    )
    await memorializer.memorialize(character_id=char.id, now=now)
    assert port.seen[0] is not None
    assert port.seen[0].presence is OperatorPresenceEvidence.DURING_ACTIVITY
    assert port.seen[0].policy is SharedClaimPolicy.VERIFIED


def test_aftermath_block_wording_for_confirmed_shared_without_messages() -> None:
    block = _render_shared_activity_block(
        SharedActivityEvidence(
            policy=SharedClaimPolicy.VERIFIED,
            operator_role=OPERATOR_CONFIRMED_SHARED_ROLE,
            operator_display_name="桃桃",
            presence=OperatorPresenceEvidence.BEFORE_ACTIVITY,
        ),
    )
    assert "無取消或反證" in block
    assert "不要懷疑對方是否沒來" in block
    assert "活動進行期間確實有跟角色互動" not in block


@pytest.mark.asyncio
async def test_feed_collector_schedule_keeps_verified_after_only_after() -> None:
    start = datetime(2026, 12, 19, 4, 7, tzinfo=UTC)
    end = datetime(2026, 12, 19, 5, 37, tzinfo=UTC)
    now = datetime(2026, 12, 19, 5, 55, tzinfo=UTC)

    feed_posts = InMemoryFeedPostRepository()
    schedules = InMemoryScheduleRepository()
    convs = InMemoryConversationRepository()
    char = _char(last_active_at=datetime(2026, 12, 19, 5, 50, tzinfo=UTC))

    await schedules.save(
        DailySchedule.create(
            character_id=char.id,
            date_=date(2026, 12, 19),
            activities=[_shared_activity(start, end, "一起吃午餐")],
        ),
    )
    conv = Conversation.start(character_id=char.id, source="telegram_stage")
    conv.messages.append(
        Message(
            role=MessageRole.USER,
            content="陪你吃飯",
            created_at=datetime(2026, 12, 19, 4, 57, tzinfo=UTC),
        ),
    )
    await convs.save(conv)

    collector = FeedCandidateCollector(
        feed_posts=feed_posts,
        schedules=schedules,
        conversations=convs,
        assume_confirmed_shared_occurred=True,
    )
    cands = await collector.collect(char, now=now, local_tz=HKT)
    assert len(cands) == 1
    assert "沒有證據" not in cands[0].hint
    assert "確實有互動紀錄" in " ".join(cands[0].context_snippets)


@pytest.mark.asyncio
async def test_feed_collector_schedule_assumes_confirmed_shared_occurred() -> None:
    start = datetime(2026, 12, 17, 16, 0, tzinfo=UTC)
    end = datetime(2026, 12, 17, 23, 30, tzinfo=UTC)
    now = datetime(2026, 12, 18, 0, 10, tzinfo=UTC)

    feed_posts = InMemoryFeedPostRepository()
    schedules = InMemoryScheduleRepository()
    convs = InMemoryConversationRepository()
    char = _char(last_active_at=datetime(2026, 12, 17, 15, 30, tzinfo=UTC))

    await schedules.save(
        DailySchedule.create(
            character_id=char.id,
            date_=date(2026, 12, 18),
            activities=[_shared_activity(start, end, "和桃桃一起睡覺")],
        ),
    )

    collector = FeedCandidateCollector(
        feed_posts=feed_posts,
        schedules=schedules,
        conversations=convs,
        assume_confirmed_shared_occurred=True,
    )
    cands = await collector.collect(char, now=now, local_tz=HKT)
    assert len(cands) == 1
    assert "無反證" in " ".join(cands[0].context_snippets)
    assert "不可以**對外宣稱" not in cands[0].hint


# ---------------------------------------------------------------------------
# Fix 1B (PF-24)
# ---------------------------------------------------------------------------


def test_digest_lines_convert_utc_to_operator_timezone_and_drop_future_beats() -> None:
    event = SimpleNamespace(
        created_at=datetime(2026, 12, 19, 3, 27, tzinfo=UTC),
        cause_ref_kind="proactive",
        emotion_label="心動",
        evidence_quote="邀約吃蕨餅",
    )
    post = SimpleNamespace(
        created_at=datetime(2026, 12, 19, 5, 21, tzinfo=UTC),
        content_text="吃午餐",
    )
    arc = SimpleNamespace(title="螢幕之外的評語", premise="公開評審")
    future_beat = StoryArcBeat.create(
        arc_id="arc-1",
        sequence=2,
        scheduled_date=date(2026, 12, 29),
        title="未來節拍",
        summary="尚未發生的報告",
        tension=TENSION_SETUP,
    )

    emo_lines = _digest_emotion_lines([event], local_tz=HKT)
    feed_lines = _digest_feed_lines((post,), local_tz=HKT)
    arc_lines = _digest_story_arc_lines(arc, [future_beat])

    assert "2026-12-19T11:27+08:00" in emo_lines[0]
    assert "03:27" not in emo_lines[0]
    assert "2026-12-19T13:21+08:00" in feed_lines[0]
    assert len(arc_lines) == 1
    assert "螢幕之外的評語" in arc_lines[0]
    assert "2026-12-29" not in arc_lines[0]
    assert "未來節拍" not in arc_lines[0]


# ---------------------------------------------------------------------------
# Fix 1C (PF-25)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_interaction_strength_reads_messages_not_pruned_turn_journals() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = build_session_factory(engine)

    now = datetime.now(timezone.utc)
    char_id = "char-jc"

    async with session_factory() as session, session.begin():
        for idx, source in enumerate(("telegram", "telegram_stage", "web")):
            conv_id = f"conv-{idx}"
            session.add(ConversationRow(id=conv_id, character_id=char_id, source=source))
            # 22 user messages + 22 assistant messages per conversation -> 66 user total.
            for m in range(22):
                ts = now - timedelta(hours=100 - m)
                session.add(
                    MessageRow(
                        conversation_id=conv_id,
                        position=m * 2,
                        role="user",
                        content=f"msg {m}",
                        created_at=ts,
                    ),
                )
                session.add(
                    MessageRow(
                        conversation_id=conv_id,
                        position=m * 2 + 1,
                        role="assistant",
                        content=f"reply {m}",
                        created_at=ts + timedelta(seconds=10),
                    ),
                )
            # Simulate TurnJournal pruning keeping only 5 rows per conversation.
            for j in range(5):
                session.add(
                    TurnJournalRow(
                        id=f"tj-{idx}-{j}",
                        conversation_id=conv_id,
                        character_id=char_id,
                        turn_index=j,
                        created_at=now - timedelta(minutes=j),
                        payload_json="{}",
                    ),
                )

    calc = InteractionStrengthCalculator(
        session_factory=session_factory,
        settings=PersonaSettings(),
    )
    strength = await calc.compute(char_id, "default")
    await engine.dispose()

    assert strength.total_user_messages == 66
    assert strength.messages_last_7_days == 66
    assert strength.familiarity_band is Familiarity.ACQUAINTANCE


@pytest.mark.asyncio
async def test_relationship_milestone_scans_past_non_band_milestones() -> None:
    char_id = "char-jc"
    op_id = "default"
    now = datetime(2026, 12, 18, 0, 21, tzinfo=UTC)

    non_band_arc = MemoryItem.create(
        character_id=char_id,
        kind=MemoryKind.RELATIONSHIP_MILESTONE,
        content="故事高潮",
        salience=0.9,
        tags=("story_event", "arc_milestone"),
        created_at=now - timedelta(hours=2),
    )
    non_band_post_turn = MemoryItem.create(
        character_id=char_id,
        kind=MemoryKind.RELATIONSHIP_MILESTONE,
        content="答應留宿",
        salience=0.95,
        tags=("留宿", "親密"),
        created_at=now - timedelta(hours=1),
    )
    prior_band = MemoryItem.create(
        character_id=char_id,
        kind=MemoryKind.RELATIONSHIP_MILESTONE,
        content="互動熱度進入「互動漸多」",
        salience=1.0,
        tags=("relationship_milestone", "band:acquaintance", f"operator:{op_id}"),
        created_at=now - timedelta(days=3),
    )

    persona_service = MagicMock()
    persona_service.get_interaction_strength = AsyncMock(
        return_value=InteractionStrength(
            character_id=char_id,
            operator_id=op_id,
            first_message_at=now - timedelta(days=8),
            total_user_messages=150,
            days_since_first_contact=8,
            messages_last_7_days=120,
            messages_last_30_days=150,
            longest_session_minutes=60,
            shared_arc_realized_count=1,
            shared_drama_count=0,
            familiarity_band=Familiarity.ACQUAINTANCE,
            computed_at=now,
        ),
    )
    repo = AsyncMock()
    repo.query = AsyncMock(return_value=[non_band_post_turn, non_band_arc, prior_band])
    repo.add = AsyncMock()

    svc = RelationshipMilestoneService(
        persona_service=persona_service,
        memory_repository=repo,
        settings=HumanizationSettings(),
    )
    emitted = await svc.check_and_emit(char_id, op_id, now=now)
    assert emitted is None
    repo.add.assert_not_called()
