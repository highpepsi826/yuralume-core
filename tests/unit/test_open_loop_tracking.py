"""Comprehensive tests for I-35 Phase 2B / A2 open-loop tracking."""

from __future__ import annotations

import importlib.util
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from kokoro_link.application.dto.character_backup.registry import (
    BACKUP_TABLE_RULES_BY_NAME,
    BackupClassification,
)
from kokoro_link.application.services.open_loop_service import OpenLoopService
from kokoro_link.application.services.proactive_dispatcher import ProactiveDispatcher
from kokoro_link.application.services.turn_undo import UndoContext, UndoTally
from kokoro_link.application.services.turn_undo.dependencies import UndoDependencies
from kokoro_link.application.services.turn_undo.registry import UNDO_STEPS
from kokoro_link.application.services.turn_undo.steps.open_loops import (
    OpenLoopDeleteStep,
)
from kokoro_link.contracts.clock import ClockPort
from kokoro_link.contracts.post_turn import OpenLoopCandidate, OpenLoopUpdate
from kokoro_link.contracts.proactive import (
    ProactiveContext,
    ProactiveDeciderPort,
    ProactiveDecision,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import Conversation, Message, MessageRole
from kokoro_link.domain.entities.open_loop import (
    OPEN_LOOP_STATUS_ASKED,
    OPEN_LOOP_STATUS_DISMISSED,
    OPEN_LOOP_STATUS_EXPIRED,
    OPEN_LOOP_STATUS_OPEN,
    OPEN_LOOP_STATUS_RESOLVED,
    OPEN_LOOP_SURFACE_CHAT,
    OPEN_LOOP_SURFACE_PROACTIVE,
    OpenLoop,
)
from kokoro_link.domain.entities.operator_profile import DEFAULT_OPERATOR_ID
from kokoro_link.domain.entities.turn_journal import TurnJournal
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.domain.value_objects.proactive_outcome import ProactiveOutcome
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.infrastructure.persistence.models import Base
from kokoro_link.infrastructure.persistence.sa_open_loop_repository import (
    SAOpenLoopRepository,
)
from kokoro_link.infrastructure.post_turn.llm_processor import (
    _build_prompt,
    _parse_response,
)
from kokoro_link.infrastructure.proactive.heuristic_gate import HeuristicProactiveGate
from kokoro_link.infrastructure.proactive.llm_decider import _build_prompt as _build_proactive_prompt
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.prompt.open_loops import render_open_loops_lines
from kokoro_link.infrastructure.prompt.sections.order import (
    PREFIX_BOUNDARY_SECTION,
    SECTION_ORDERS,
)
from kokoro_link.infrastructure.memory.in_memory import InMemoryMemoryRepository
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_open_loops import (
    InMemoryOpenLoopRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_proactive_attempts import (
    InMemoryProactiveAttemptRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_turn_journals import (
    InMemoryTurnJournalRepository,
)
from tests.unit._messaging_harness import (
    build_messaging_harness,
    create_character,
)


class _StubClock(ClockPort):
    def __init__(self, initial: datetime) -> None:
        self._now = initial

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> datetime:
        self._now = self._now + delta
        return self._now


def _utc(year: int, month: int, day: int, hour: int = 10, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


def _character(now: datetime | None = None) -> Character:
    ref = now or _utc(2026, 12, 13, 10, 0)
    return Character(
        id="char-1",
        name="木木",
        summary="活潑的同伴",
        personality=["體貼", "好奇"],
        interests=["閱讀", "咖啡"],
        speaking_style="自然溫柔",
        boundaries=[],
        user_id="op-1",
        state=CharacterState(
            emotion="平靜",
            affection=50,
            fatigue=0,
            trust=50,
            energy=100,
            last_active_at=ref,
        ),
    )


def _make_loop(
    *,
    loop_id: str = "loop-1111-2222-3333",
    topic: str = "外商面試",
    context_note: str = "使用者下週二要去外商二面",
    follow_up_after: datetime | None = None,
    expires_at: datetime | None = None,
    status: str = OPEN_LOOP_STATUS_OPEN,
    created_at: datetime | None = None,
    asked_at: datetime | None = None,
    asked_surface: str | None = None,
    source_turn_id: str | None = "turn-1",
) -> OpenLoop:
    created = created_at or _utc(2026, 12, 10, 10, 0)
    fup = follow_up_after or (created + timedelta(hours=18))
    exp = expires_at or (fup + timedelta(days=7))
    return OpenLoop(
        id=loop_id,
        character_id="char-1",
        operator_id="op-1",
        conversation_id="conv-1",
        source_turn_id=source_turn_id,
        topic=topic,
        context_note=context_note,
        follow_up_after=fup,
        expires_at=exp,
        status=status,
        asked_at=asked_at,
        asked_surface=asked_surface,
        created_at=created,
        updated_at=created,
    )


def test_open_loop_entity_transitions_and_due_checks() -> None:
    created = _utc(2026, 12, 10, 10, 0)
    loop = _make_loop(created_at=created)
    assert not loop.is_due_at(created + timedelta(hours=17))
    assert loop.is_due_at(created + timedelta(hours=18))
    assert loop.is_due_at(created + timedelta(days=2))
    assert not loop.is_expired_at(created + timedelta(days=7))
    assert loop.is_expired_at(created + timedelta(hours=18, days=7))

    asked = loop.mark_asked(
        surface=OPEN_LOOP_SURFACE_CHAT,
        now=created + timedelta(hours=20),
    )
    assert asked.status == OPEN_LOOP_STATUS_ASKED
    assert asked.asked_surface == OPEN_LOOP_SURFACE_CHAT
    # Ask-once semantics: once asked, never due again in list_due/is_due_at.
    assert not asked.is_due_at(created + timedelta(hours=25))
    # Auto-expires 48h after asked_at even before overall expires_at.
    assert not asked.is_expired_at(created + timedelta(hours=67))
    assert asked.is_expired_at(created + timedelta(hours=68))

    closed = asked.mark_closed(
        status=OPEN_LOOP_STATUS_RESOLVED,
        reason="player_shared_outcome",
        now=created + timedelta(hours=22),
    )
    assert not closed.is_active
    assert closed.close_reason == "player_shared_outcome"


@pytest.mark.asyncio
async def test_service_caps_dedup_defaults_nsfw_skip_and_lazy_expiry() -> None:
    clock = _StubClock(_utc(2026, 12, 13, 10, 0))
    repo = InMemoryOpenLoopRepository()
    service = OpenLoopService(repo=repo, clock=clock)

    # NSFW turn skips creation completely.
    nsfw_res = await service.apply_post_turn_changes(
        character_id="char-1",
        operator_id="op-1",
        conversation_id="conv-1",
        source_turn_id="turn-nsfw",
        new_candidates=[
            OpenLoopCandidate(topic="不該存", context_note="NSFW 模式應略過"),
        ],
        updates=[],
        shown_active_loops=[],
        content_mode="nsfw",
    )
    assert nsfw_res.skipped_nsfw is True
    assert nsfw_res.created == 0
    assert await repo.list_active("char-1", "op-1") == []

    # Create up to 5 active loops + duplicate topic rejected + 6th dropped by cap.
    candidates = [
        OpenLoopCandidate(topic=f"主題 {i}", context_note=f"脈絡 {i}")
        for i in range(1, 7)
    ] + [OpenLoopCandidate(topic="  主題  1 ", context_note="重複主題應跳過")]
    res = await service.apply_post_turn_changes(
        character_id="char-1",
        operator_id="op-1",
        conversation_id="conv-1",
        source_turn_id="turn-1",
        new_candidates=candidates,
        updates=[],
        shown_active_loops=[],
        content_mode="normal",
    )
    assert res.created == 5
    assert res.skipped_capacity == 1
    assert res.skipped_duplicate == 1

    active = await repo.list_active("char-1", "op-1")
    assert len(active) == 5
    # Default follow_up_after = +18h, expires_at = +7d (clamped <= +14d).
    assert active[0].follow_up_after == clock.now() + timedelta(hours=18)
    assert active[0].expires_at == clock.now() + timedelta(hours=18, days=7)

    # Not due yet at +17h.
    clock.advance(timedelta(hours=17))
    assert await service.get_due_for_chat("char-1", "op-1") == []

    # At +18h, chat surfaces max 2 and proactive surfaces max 1.
    clock.advance(timedelta(hours=1))
    chat_due = await service.get_due_for_chat("char-1", "op-1")
    proactive_due = await service.get_due_for_proactive("char-1", "op-1")
    assert len(chat_due) == 2
    assert len(proactive_due) == 1

    # Asking via proactive moves it to asked & stops it from resurfacing.
    marked = await service.mark_proactive_asked(proactive_due[0].id)
    assert marked is True
    assert await service.get_due_for_proactive("char-1", "op-1") == [chat_due[1]]

    # Validated ID intersection: unknown ID ignored; shown ID moves to resolved.
    upd_res = await service.apply_post_turn_changes(
        character_id="char-1",
        operator_id="op-1",
        conversation_id="conv-1",
        source_turn_id="turn-2",
        new_candidates=[],
        updates=[
            OpenLoopUpdate(loop_id="hallucinated-id", action="resolved", reason="fake"),
            OpenLoopUpdate(loop_id=chat_due[1].id, action=OPEN_LOOP_STATUS_RESOLVED, reason="done"),
        ],
        shown_active_loops=active,
    )
    assert upd_res.closed == 1

    # Advance 48h -> asked loop lazy-expires on next service read.
    clock.advance(timedelta(hours=48))
    remaining_active = await service.list_active_for_post_turn("char-1", "op-1")
    assert all(loop.id != proactive_due[0].id for loop in remaining_active)
    expired_row = await repo.get(proactive_due[0].id)
    assert expired_row is not None
    assert expired_row.status == OPEN_LOOP_STATUS_EXPIRED
    assert expired_row.close_reason == "asked_timeout"


@pytest.mark.asyncio
async def test_service_clamps_expiry_at_14_days() -> None:
    clock = _StubClock(_utc(2026, 12, 13, 10, 0))
    repo = InMemoryOpenLoopRepository()
    service = OpenLoopService(repo=repo, clock=clock)
    await service.apply_post_turn_changes(
        character_id="char-1",
        operator_id="op-1",
        conversation_id="conv-1",
        source_turn_id="t1",
        new_candidates=[
            OpenLoopCandidate(
                topic="長期計畫",
                context_note="很遠的期限",
                follow_up_after=clock.now() + timedelta(days=2),
                expires_at=clock.now() + timedelta(days=60),
            ),
        ],
        updates=[],
        shown_active_loops=[],
    )
    active = await repo.list_active("char-1", "op-1")
    assert len(active) == 1
    assert active[0].expires_at == clock.now() + timedelta(days=14)


@pytest.mark.asyncio
async def test_sa_open_loop_repository_roundtrip_and_expiry() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False,
    )
    repo = SAOpenLoopRepository(session_factory)
    t0 = _utc(2026, 12, 10, 10, 0)
    l1 = _make_loop(
        loop_id="loop-sa-1",
        topic="體檢報告",
        follow_up_after=t0 + timedelta(hours=12),
        expires_at=t0 + timedelta(days=5),
        created_at=t0,
        source_turn_id="turn-a",
    )
    l2 = _make_loop(
        loop_id="loop-sa-2",
        topic="修車預約",
        follow_up_after=t0 + timedelta(hours=24),
        expires_at=t0 + timedelta(days=2),
        created_at=t0 + timedelta(minutes=5),
        source_turn_id="turn-b",
    )
    await repo.add(l2)
    await repo.add(l1)

    due = await repo.list_due("char-1", "op-1", now=t0 + timedelta(days=1), limit=2)
    assert [loop.id for loop in due] == ["loop-sa-1", "loop-sa-2"]

    asked = l1.mark_asked(surface=OPEN_LOOP_SURFACE_PROACTIVE, now=t0 + timedelta(days=1))
    assert await repo.update(asked) is True
    # Only unasked open loop stays due.
    due2 = await repo.list_due("char-1", "op-1", now=t0 + timedelta(days=1), limit=2)
    assert [loop.id for loop in due2] == ["loop-sa-2"]

    # Expire l2 by expires_at and asked l1 by 48h timeout.
    expired_count = await repo.expire_stale(now=t0 + timedelta(days=3, hours=1))
    assert expired_count == 2
    assert await repo.list_active("char-1", "op-1") == []

    # Insert another row and test undo deletes.
    l3 = _make_loop(
        loop_id="loop-sa-3",
        topic="Undo 測試",
        created_at=t0 + timedelta(days=4),
        source_turn_id="turn-undo",
    )
    await repo.add(l3)
    assert await repo.delete_by_source_turn("char-1", "conv-1", "turn-undo") == 1
    assert await repo.get("loop-sa-3") is None

    l4 = _make_loop(
        loop_id="loop-sa-4",
        topic="Window 測試",
        created_at=t0 + timedelta(days=5),
        source_turn_id="turn-window",
    )
    await repo.add(l4)
    assert (
        await repo.delete_created_since(
            "char-1", "conv-1", t0 + timedelta(days=4, hours=23),
        )
        == 1
    )
    await engine.dispose()


def test_alembic_sqlite_upgrade_downgrade_reupgrade_roundtrip(tmp_path: Path) -> None:
    alembic_ini = Path(__file__).parents[2] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["a2o9p3n10064"]

    mig_path = (
        Path(__file__).parents[2]
        / "alembic"
        / "versions"
        / "a2o9p3n10064_conversation_open_loops.py"
    )
    spec = importlib.util.spec_from_file_location("a2o9p3n10064_mig", mig_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.revision == "a2o9p3n10064"
    assert migration.down_revision == "p16c0n7act10063"

    db_file = tmp_path / "alembic_open_loops.db"
    sync_engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    with sync_engine.begin() as conn:
        conn.execute(text("CREATE TABLE characters (id VARCHAR(36) PRIMARY KEY)"))
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.upgrade()

    insp = inspect(sync_engine)
    assert "conversation_open_loops" in insp.get_table_names()
    cols = {col["name"] for col in insp.get_columns("conversation_open_loops")}
    assert {
        "id",
        "character_id",
        "operator_id",
        "conversation_id",
        "source_turn_id",
        "topic",
        "context_note",
        "follow_up_after",
        "expires_at",
        "status",
        "asked_at",
        "asked_surface",
        "closed_at",
        "close_reason",
        "created_at",
        "updated_at",
    }.issubset(cols)
    indexes = {idx["name"] for idx in insp.get_indexes("conversation_open_loops")}
    assert "ix_open_loops_due_lookup" in indexes
    assert "ix_open_loops_source_turn" in indexes

    with sync_engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.downgrade()
    assert "conversation_open_loops" not in inspect(sync_engine).get_table_names()

    with sync_engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            migration.upgrade()
    assert "conversation_open_loops" in inspect(sync_engine).get_table_names()
    sync_engine.dispose()


def test_cb0_registry_carries_conversation_open_loops() -> None:
    rule = BACKUP_TABLE_RULES_BY_NAME.get("conversation_open_loops")
    assert rule is not None
    assert rule.classification == BackupClassification.CARRY
    assert rule.dto is not None
    assert "topic" in rule.dto.model_fields


def test_post_turn_open_loop_prompt_and_parsing() -> None:
    loop = _make_loop(loop_id="abcd1234-5678-9012-3456-7890abcdef12", topic="外商面試")
    loop2 = _make_loop(loop_id="abcd9999-5678-9012-3456-7890abcdef12", topic="重感冒")
    char = _character()

    prompt_without = _build_prompt(
        character=char,
        user_message="明天要去外商二面好緊張",
        assistant_message="別擔心，你準備得這麼充分一定可以的",
        recent_messages=[],
        now=_utc(2026, 12, 13, 10, 0),
        active_open_loops=(),
    )
    assert "進行中的使用者近況／開放話題" not in prompt_without
    assert "open_loop_updates" not in prompt_without
    assert "new_open_loops 欄位" in prompt_without

    prompt_with = _build_prompt(
        character=char,
        user_message="剛考完試了，還好都寫完了！",
        assistant_message="太好了！那感冒好些了嗎？",
        recent_messages=[],
        now=_utc(2026, 12, 13, 10, 0),
        active_open_loops=(loop, loop2),
    )
    assert "id=abcd1234" in prompt_with
    assert "open_loop_updates" in prompt_with

    payload = json.dumps({
        "memories": [],
        "state": None,
        "new_open_loops": [
            {
                "topic": "看牙醫",
                "context_note": "使用者明天早上十點要補牙",
                "follow_up_after_iso": "2026-12-14T12:00",
                "expires_at_iso": "2026-12-21",
            },
        ],
        "open_loop_updates": [
            {"loop_id": "abcd1234", "action": "resolved", "reason": "剛交代完結果"},
            {"loop_id": "deadbeef", "action": "dismissed", "reason": "未知 id 應忽略"},
            {"loop_id": loop2.id, "action": "asked", "reason": "角色剛剛主動關懷"},
        ],
    })
    parsed = _parse_response(
        payload,
        character_id=char.id,
        conversation_id="conv-1",
        active_open_loops=(loop, loop2),
        local_tz=timezone.utc,
    )
    assert len(parsed.new_open_loops) == 1
    assert parsed.new_open_loops[0].topic == "看牙醫"
    assert parsed.new_open_loops[0].follow_up_after == _utc(2026, 12, 14, 12, 0)
    assert parsed.new_open_loops[0].expires_at == _utc(2026, 12, 21, 23, 0)

    assert len(parsed.open_loop_updates) == 2
    assert parsed.open_loop_updates[0].loop_id == loop.id
    assert parsed.open_loop_updates[0].action == "resolved"
    assert parsed.open_loop_updates[1].loop_id == loop2.id
    assert parsed.open_loop_updates[1].action == "asked"


def test_volatile_prompt_placement_and_empty_omission() -> None:
    assert SECTION_ORDERS["open_loops"] > SECTION_ORDERS[PREFIX_BOUNDARY_SECTION]
    assert SECTION_ORDERS["open_loops"] > SECTION_ORDERS["persona_curiosity"]
    assert SECTION_ORDERS["open_loops"] < SECTION_ORDERS["recent_dialogue"]

    char = _character()
    now = _utc(2026, 12, 13, 10, 0)
    conv = Conversation(
        id="conv-1",
        character_id=char.id,
        messages=[Message(role=MessageRole.USER, content="hi")],
    )
    builder = DefaultPromptContextBuilder()
    parts_without = builder.build_parts(
        character=char,
        conversation=conv,
        recent_messages=conv.messages,
        memories=[],
        pending_state=char.state,
        latest_user_message="hi",
        now=now,
        due_open_loops=(),
    )
    loop = _make_loop(topic="牙醫檢查", context_note="2026-12-13 早上回診檢查")
    parts_with = builder.build_parts(
        character=char,
        conversation=conv,
        recent_messages=conv.messages,
        memories=[],
        pending_state=char.state,
        latest_user_message="hi",
        now=now,
        due_open_loops=(loop,),
    )
    assert parts_without.stable_prefix == parts_with.stable_prefix
    assert "牙醫檢查" not in parts_without.volatile_turn
    assert "近期可自然關心的對方待辦／近況" in parts_with.volatile_turn
    assert "牙醫檢查" in parts_with.volatile_turn
    assert render_open_loops_lines(()) == []


def test_proactive_prompt_surfaces_single_soft_open_loop() -> None:
    char = _character()
    now = _utc(2026, 12, 13, 14, 0)
    loop1 = _make_loop(loop_id="l1", topic="面試結果", context_note="昨天去外商面試")
    loop2 = _make_loop(loop_id="l2", topic="另一件事", context_note="不應一起塞進去")
    ctx_empty = ProactiveContext(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=now,
        current_activity=None,
        upcoming_activities=[],
        schedule=None,
        idle_minutes=30.0,
        sent_today=0,
        last_proactive_at=None,
    )
    ctx_with = ProactiveContext(
        character=char,
        trigger=ProactiveTrigger.TICK,
        now=now,
        current_activity=None,
        upcoming_activities=[],
        schedule=None,
        idle_minutes=30.0,
        sent_today=0,
        last_proactive_at=None,
        due_open_loops=(loop1, loop2),
    )
    prompt_empty = _build_proactive_prompt(ctx_empty)
    prompt_with = _build_proactive_prompt(ctx_with)
    assert "懸而未決的事" not in prompt_empty
    assert "懸而未決的事" in prompt_with
    assert "面試結果" in prompt_with
    assert "另一件事" not in prompt_with


@pytest.mark.asyncio
async def test_turn_undo_deletes_open_loops_created_on_undone_turn() -> None:
    t0 = _utc(2026, 12, 13, 10, 0)
    repo = InMemoryOpenLoopRepository()
    older = _make_loop(loop_id="old-loop", topic="更早以前的話題", created_at=t0 - timedelta(hours=2))
    this_turn = _make_loop(loop_id="new-loop", topic="這輪才記下的事", created_at=t0 + timedelta(seconds=2))
    await repo.add(older)
    await repo.add(this_turn)

    journal = TurnJournal(
        id="j-1",
        conversation_id="conv-1",
        character_id="char-1",
        turn_index=0,
        turn_started_at=t0,
        prev_character_state={
            "emotion": "平靜",
            "affection": 50,
            "fatigue": 0,
            "trust": 50,
            "energy": 100,
        },
    )
    deps = UndoDependencies(
        journals=InMemoryTurnJournalRepository(),
        conversations=InMemoryConversationRepository(),
        characters=InMemoryCharacterRepository(),
        memories=InMemoryMemoryRepository(),
        open_loops=repo,
    )
    tally = UndoTally()
    step = OpenLoopDeleteStep()
    assert any(isinstance(s, OpenLoopDeleteStep) for s in UNDO_STEPS)

    await step.apply(UndoContext(journal=journal, deps=deps, now=t0 + timedelta(seconds=10)), tally)
    assert tally.deleted_open_loops == 1
    assert await repo.get("old-loop") is not None
    assert await repo.get("new-loop") is None


class _QueueDecider(ProactiveDeciderPort):
    def __init__(self, decisions: list[ProactiveDecision]) -> None:
        self._decisions = list(decisions)
        self.calls: list[ProactiveContext] = []

    async def decide(self, context: ProactiveContext) -> ProactiveDecision:
        self.calls.append(context)
        return self._decisions.pop(0)


@pytest.mark.asyncio
async def test_proactive_dispatcher_marks_open_loop_asked_only_on_send() -> None:
    harness = build_messaging_harness()
    dto = await create_character(harness)
    character = await harness.character_repository.get(dto.id)
    assert character is not None
    now = datetime.now(timezone.utc)
    updated_char = character.update(
        name=None,
        summary=None,
        personality=None,
        interests=None,
        speaking_style=None,
        boundaries=None,
        aspirations=None,
        appearance=None,
        state=CharacterState(
            emotion="neutral",
            affection=50,
            fatigue=0,
            trust=50,
            energy=100,
            last_active_at=now - timedelta(hours=3),
        ),
        proactive_enabled=True,
        accepts_web_proactive=True,
    )
    await harness.character_repository.save(updated_char)
    await harness.conversation_repository.save(
        Conversation(
            id="conv-pro-1",
            character_id=character.id,
            messages=[
                Message(role=MessageRole.USER, content="我明天下午要去面試"),
            ],
        ),
    )

    clock = _StubClock(now)
    loop_repo = InMemoryOpenLoopRepository()
    open_loop_service = OpenLoopService(repo=loop_repo, clock=clock)
    loop = OpenLoop(
        id="loop-pro-1",
        character_id=character.id,
        operator_id=getattr(updated_char, "user_id", DEFAULT_OPERATOR_ID),
        conversation_id="conv-pro-1",
        source_turn_id="turn-pro-1",
        topic="外商面試",
        context_note="昨天提到今天要去外商面試",
        follow_up_after=now - timedelta(hours=1),
        expires_at=now + timedelta(days=5),
        status=OPEN_LOOP_STATUS_OPEN,
        created_at=now - timedelta(hours=20),
        updated_at=now - timedelta(hours=20),
    )
    await loop_repo.add(loop)

    decider = _QueueDecider([
        ProactiveDecision(False, "wait", None),
        ProactiveDecision(True, "check in", "今天面試還順利嗎？"),
        ProactiveDecision(False, "no more loops", None),
    ])
    dispatcher = ProactiveDispatcher(
        character_repository=harness.character_repository,
        conversation_repository=harness.conversation_repository,
        account_repository=harness.account_repository,
        binding_repository=harness.binding_repository,
        attempt_repository=InMemoryProactiveAttemptRepository(),
        gate=HeuristicProactiveGate(
            local_tz=timezone.utc,
            quiet_hour_start=0,
            quiet_hour_end=0,
        ),
        decider=decider,
        adapters={
            Platform.TELEGRAM: harness.telegram_adapter,
            Platform.LINE: harness.line_adapter,
        },
        open_loop_service=open_loop_service,
        clock=clock,
    )

    # First evaluate: decider skips -> loop stays OPEN.
    first = await dispatcher.evaluate(
        character_id=character.id, trigger=ProactiveTrigger.TICK, now=now,
    )
    assert first.outcome == ProactiveOutcome.DECIDER_SKIPPED
    assert [x.id for x in decider.calls[0].due_open_loops] == ["loop-pro-1"]
    stored_after_skip = await loop_repo.get("loop-pro-1")
    assert stored_after_skip is not None
    assert stored_after_skip.status == OPEN_LOOP_STATUS_OPEN

    # Second evaluate: decider sends -> loop marked ASKED on proactive surface.
    clock.advance(timedelta(hours=3))
    second = await dispatcher.evaluate(
        character_id=character.id,
        trigger=ProactiveTrigger.TICK,
        now=clock.now(),
    )
    assert second.outcome == ProactiveOutcome.SENT
    stored_after_send = await loop_repo.get("loop-pro-1")
    assert stored_after_send is not None
    assert stored_after_send.status == OPEN_LOOP_STATUS_ASKED
    assert stored_after_send.asked_surface == OPEN_LOOP_SURFACE_PROACTIVE

    # Third evaluate: already-asked loop does not resurface.
    clock.advance(timedelta(hours=3))
    await dispatcher.evaluate(
        character_id=character.id,
        trigger=ProactiveTrigger.TICK,
        now=clock.now(),
    )
    assert decider.calls[2].due_open_loops == ()
