"""Unit tests for I-44: immutable origin seed vs evolving relationship state."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.api.routes.relationship_state import router as relationship_state_router
from kokoro_link.application.dto.character_backup.registry import (
    CHARACTER_BACKUP_TABLE_RULES,
    BackupClassification,
)
from kokoro_link.application.services.character_data_erasure import (
    CHARACTER_ERASURE_REPOSITORY_SLOTS,
)
from kokoro_link.application.services.relationship_evolution_service import (
    RelationshipEvolutionService,
    _format_safe_memories,
)
from kokoro_link.bootstrap.settings import HumanizationSettings
from kokoro_link.contracts.relationship_evolution import (
    RelationshipEvolutionInput,
    RelationshipEvolutionProposal,
)
from kokoro_link.domain.entities.character_operator_relationship_seed import (
    CharacterOperatorRelationshipSeed,
)
from kokoro_link.domain.entities.conversation import MessageContentMode
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.entities.relationship_evolution_state import (
    SOURCE_AUTO_DREAM,
    SOURCE_USER_MANUAL,
    RelationshipEvolutionState,
)
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.prompt.initial_relationship import (
    render_arc_planner_relationship_lines,
    render_initial_relationship_seed_lines,
    render_relationship_context_lines,
)
from kokoro_link.infrastructure.repositories.in_memory_initial_relationship import (
    InMemoryCharacterOperatorRelationshipSeedRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_relationship_evolution import (
    InMemoryRelationshipEvolutionStateRepository,
)


def _seed() -> CharacterOperatorRelationshipSeed:
    return CharacterOperatorRelationshipSeed(
        character_id="char-1",
        operator_id="op-1",
        relationship_label="網友",
        known_context="最初在線上遊戲論壇認識，還沒線下見面",
        living_arrangement="分開住",
        user_address_name="小宇",
        character_address_name="Jc",
        tone_distance="有點客氣",
        familiarity_boundary="先當朋友聊日常",
        schedule_involvement_policy="shared_allowed",
        proactive_permission=True,
        proactive_cadence_hint="一天最多一兩次",
        user_profile_notes="喜歡喝拿鐵",
    )


def _evolved_state(**overrides) -> RelationshipEvolutionState:
    base = dict(
        character_id="char-1",
        operator_id="op-1",
        current_relationship_label="穩定交往的伴侶",
        current_tone_distance="自然親密",
        current_familiarity_boundary="彼此信任且會留宿",
        current_living_arrangement="週末常留宿玩家家",
        evolution_summary="從當初的網友一路聊到線下見面並穩定交往。",
        evidence_note="累積多次留宿與高顯著度互動",
        source=SOURCE_AUTO_DREAM,
        manual_lock=False,
        version=2,
    )
    base.update(overrides)
    return RelationshipEvolutionState(**base)


# ---------------------------------------------------------------------------
# Prompt Renderer: zero-regression fallback + separated origin/current blocks
# ---------------------------------------------------------------------------


def test_renderer_byte_identical_when_current_state_missing_or_empty() -> None:
    seed = _seed()
    legacy = render_initial_relationship_seed_lines(seed)
    assert render_relationship_context_lines(seed, None) == legacy
    empty_state = RelationshipEvolutionState(character_id="char-1", operator_id="op-1")
    assert render_relationship_context_lines(seed, empty_state) == legacy
    assert render_arc_planner_relationship_lines(seed, None) == render_arc_planner_relationship_lines(seed)


def test_renderer_separates_current_state_origin_and_player_consent() -> None:
    seed = _seed()
    state = _evolved_state()
    lines = render_relationship_context_lines(
        seed, state, include_address=True, include_proactive_permission=False,
    )
    text = "\n".join(lines)
    assert "目前關係現況" in text
    assert "穩定交往的伴侶" in text
    assert "最初相遇起點" in text
    assert "起點關係：網友" in text
    assert "玩家設定的互動邊界與補充" in text
    assert "一天最多一兩次" in text
    assert "喜歡喝拿鐵" in text
    assert "主動訊息授權：" not in text

    arc_text = "\n".join(render_arc_planner_relationship_lines(seed, state))
    assert "關係：穩定交往的伴侶" in arc_text
    assert "起點關係：網友" in arc_text


# ---------------------------------------------------------------------------
# NSFW safety filter
# ---------------------------------------------------------------------------


def test_format_safe_memories_never_emits_raw_nsfw_without_safe_summary() -> None:
    now = datetime.now(timezone.utc)
    tagged_nsfw = MemoryItem(
        id="m0",
        character_id="char-1",
        conversation_id="c1",
        content="RAW_TAGGED_NSFW",
        salience=0.9,
        kind=MemoryKind.EPISODIC,
        tags=("nsfw",),
        created_at=now,
    )
    raw_nsfw = SimpleNamespace(
        id="m1",
        content="RAW_SECRET_NSFW_TEXT",
        content_mode=MessageContentMode.NSFW,
        safe_summary="",
        salience=0.9,
        tags=(),
    )
    summarized_nsfw = SimpleNamespace(
        id="m2",
        content="RAW_SECRET_NSFW_TEXT_2",
        content_mode=MessageContentMode.NSFW,
        safe_summary="兩人親密相處後感情升溫",
        salience=0.9,
        tags=(),
    )
    normal = MemoryItem(
        id="m3",
        character_id="char-1",
        conversation_id="c1",
        content="一起去海邊散步",
        salience=0.8,
        kind=MemoryKind.EPISODIC,
        tags=("milestone",),
        created_at=now,
    )
    lines = _format_safe_memories([tagged_nsfw, raw_nsfw, summarized_nsfw, normal])
    joined = "\n".join(lines)
    assert "RAW_TAGGED_NSFW" not in joined
    assert "RAW_SECRET_NSFW_TEXT" not in joined
    assert "兩人親密相處後感情升溫" in joined
    assert "一起去海邊散步" in joined


# ---------------------------------------------------------------------------
# Service guardrails & origin immutability
# ---------------------------------------------------------------------------


class _FakeJudge:
    def __init__(self, proposal: RelationshipEvolutionProposal) -> None:
        self.proposal = proposal
        self.calls: list[RelationshipEvolutionInput] = []

    async def evaluate(
        self, payload: RelationshipEvolutionInput,
    ) -> RelationshipEvolutionProposal:
        self.calls.append(payload)
        return self.proposal


class _FakePersonaService:
    def __init__(self, total_messages: int, messages_7d: int) -> None:
        self.total_messages = total_messages
        self.messages_7d = messages_7d

    async def get_interaction_strength(self, character_id: str, operator_id: str):
        return SimpleNamespace(
            familiarity_band="familiar",
            total_messages=self.total_messages,
            messages_last_7_days=self.messages_7d,
            days_since_first_interaction=30,
        )


@pytest.mark.asyncio
async def test_evolution_service_bootstraps_mature_pair_without_mutating_origin_seed() -> None:
    seed_repo = InMemoryCharacterOperatorRelationshipSeedRepository()
    seed = _seed()
    await seed_repo.save(seed)
    evo_repo = InMemoryRelationshipEvolutionStateRepository()
    judge = _FakeJudge(
        RelationshipEvolutionProposal(
            should_update=True,
            current_relationship_label="穩定伴侶",
            current_tone_distance="自然親密",
            evolution_summary="從網友走到穩定伴侶。",
            evidence_note="累積互動與里程碑",
        )
    )
    now = datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)
    svc = RelationshipEvolutionService(
        repository=evo_repo,
        judge=judge,
        seed_repository=seed_repo,
        persona_service=_FakePersonaService(total_messages=120, messages_7d=40),
        settings=HumanizationSettings(
            relationship_evolution_enabled=True,
            relationship_evolution_cooldown_hours=48,
            relationship_evolution_min_messages=15,
        ),
    )

    state, updated, reason = await svc.evaluate_for_pair("char-1", "op-1", now=now)
    assert updated is True
    assert reason == "updated"
    assert state is not None
    assert state.current_relationship_label == "穩定伴侶"
    assert state.version == 1
    assert state.source == SOURCE_AUTO_DREAM

    # Origin seed MUST remain completely untouched
    stored_seed = await seed_repo.get("char-1", "op-1")
    assert stored_seed is not None
    assert stored_seed.relationship_label == "網友"
    assert stored_seed.known_context == seed.known_context

    # Second run inside 48h cooldown skips judge
    state2, updated2, reason2 = await svc.evaluate_for_pair(
        "char-1", "op-1", now=now + timedelta(hours=12),
    )
    assert updated2 is False
    assert reason2 == "cooldown"
    assert len(judge.calls) == 1

    # Manual lock skips even forced evaluation
    locked = await svc.update_manual("char-1", "op-1", manual_lock=True, now=now)
    assert locked is not None and locked.manual_lock is True
    _, updated3, reason3 = await svc.evaluate_for_pair(
        "char-1", "op-1", force=True, now=now + timedelta(days=5),
    )
    assert updated3 is False
    assert reason3 == "manual_lock"
    assert len(judge.calls) == 1


@pytest.mark.asyncio
async def test_evolution_service_no_change_stamps_evaluated_at_without_bumping_version() -> None:
    evo_repo = InMemoryRelationshipEvolutionStateRepository()
    t0 = datetime(2026, 12, 10, 8, 0, tzinfo=timezone.utc)
    initial = _evolved_state(version=2, last_evaluated_at=t0, last_updated_at=t0, created_at=t0)
    await evo_repo.save(initial)
    judge = _FakeJudge(RelationshipEvolutionProposal(should_update=False))
    svc = RelationshipEvolutionService(
        repository=evo_repo,
        judge=judge,
        persona_service=_FakePersonaService(total_messages=200, messages_7d=30),
        settings=HumanizationSettings(relationship_evolution_cooldown_hours=48),
    )
    t1 = t0 + timedelta(hours=60)
    state, updated, reason = await svc.evaluate_for_pair("char-1", "op-1", now=t1)
    assert updated is False
    assert reason == "no_change"
    assert state is not None
    assert state.version == 2
    assert state.last_evaluated_at == t1
    assert state.last_updated_at == t0


# ---------------------------------------------------------------------------
# Backup registry, erasure slot, and API endpoints
# ---------------------------------------------------------------------------


def test_backup_registry_and_erasure_slot_registered() -> None:
    rule = next(
        (r for r in CHARACTER_BACKUP_TABLE_RULES if r.table == "character_operator_relationship_states"),
        None,
    )
    assert rule is not None
    assert rule.classification is BackupClassification.CARRY
    assert "relationship_evolution_state" in CHARACTER_ERASURE_REPOSITORY_SLOTS


def test_relationship_state_api_routes_and_lock_conflict() -> None:
    evo_repo = InMemoryRelationshipEvolutionStateRepository()
    svc = RelationshipEvolutionService(
        repository=evo_repo,
        judge=_FakeJudge(RelationshipEvolutionProposal(should_update=False)),
        persona_service=_FakePersonaService(total_messages=50, messages_7d=20),
    )

    class _FakeCharRepo:
        async def get(self, char_id: str):
            return SimpleNamespace(id=char_id, user_id="op-1")

    container = SimpleNamespace(
        relationship_evolution_service=svc,
        character_repository=_FakeCharRepo(),
    )
    app = FastAPI()
    app.include_router(relationship_state_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: container
    app.dependency_overrides[get_current_user_id] = lambda: "op-1"
    client = TestClient(app)

    r_get = client.get("/api/v1/characters/char-1/relationship-state")
    assert r_get.status_code == 200
    assert r_get.json()["has_state"] is False

    r_patch = client.patch(
        "/api/v1/characters/char-1/relationship-state",
        json={"current_relationship_label": "穩定伴侶", "manual_lock": True},
    )
    assert r_patch.status_code == 200
    data = r_patch.json()
    assert data["has_state"] is True
    assert data["source"] == SOURCE_USER_MANUAL
    assert data["manual_lock"] is True

    r_eval = client.post("/api/v1/characters/char-1/relationship-state/evaluate")
    assert r_eval.status_code == 409

    r_reset = client.patch(
        "/api/v1/characters/char-1/relationship-state",
        json={"reset_to_origin": True},
    )
    assert r_reset.status_code == 200
    assert r_reset.json()["has_state"] is False


# ---------------------------------------------------------------------------
# SQLAlchemy repository round-trip (SQLite in-memory)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sa_relationship_evolution_repository_round_trip() -> None:
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.orm import sessionmaker

    from kokoro_link.infrastructure.persistence.models import (
        CharacterOperatorRelationshipStateRow,
    )
    from kokoro_link.infrastructure.persistence.sa_relationship_evolution_repository import (
        SARelationshipEvolutionStateRepository,
    )

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as conn:
            await conn.run_sync(
                CharacterOperatorRelationshipStateRow.__table__.create,
            )
        session_factory = sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False,
        )
        repo = SARelationshipEvolutionStateRepository(session_factory)

        assert await repo.get("char-1", "op-1") is None

        now = datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)
        initial = RelationshipEvolutionState(
            character_id="char-1",
            operator_id="op-1",
            current_relationship_label="曖昧昇溫",
            current_tone_distance="自然親近",
            current_familiarity_boundary="偶爾開玩笑",
            current_living_arrangement="各有住處",
            evolution_summary="從網友逐漸走向線下互動。",
            evidence_note="多次深夜聊天與見面",
            source=SOURCE_AUTO_DREAM,
            manual_lock=False,
            version=1,
            last_evaluated_at=now,
            last_updated_at=now,
            created_at=now,
        )
        await repo.save(initial)

        loaded = await repo.get("char-1", "op-1")
        assert loaded is not None
        assert loaded.current_relationship_label == "曖昧昇溫"
        assert loaded.version == 1
        assert loaded.manual_lock is False
        assert loaded.source == SOURCE_AUTO_DREAM

        updated = RelationshipEvolutionState(
            character_id="char-1",
            operator_id="op-1",
            current_relationship_label="穩定伴侶",
            current_tone_distance="親密安心",
            current_familiarity_boundary="可自然討論生活與未來",
            current_living_arrangement="常在對方家過夜",
            evolution_summary="正式確認關係並開始共同生活節奏。",
            evidence_note="玩家手動更新",
            source=SOURCE_USER_MANUAL,
            manual_lock=True,
            version=2,
            last_evaluated_at=now,
            last_updated_at=now + timedelta(hours=2),
            created_at=now,
        )
        await repo.save(updated)

        loaded2 = await repo.get("char-1", "op-1")
        assert loaded2 is not None
        assert loaded2.current_relationship_label == "穩定伴侶"
        assert loaded2.version == 2
        assert loaded2.manual_lock is True
        assert loaded2.source == SOURCE_USER_MANUAL

        assert await repo.delete("char-1", "op-1") is True
        assert await repo.get("char-1", "op-1") is None
        assert await repo.delete("char-1", "op-1") is False
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# LLM judge parser & real-entity loader adapter tests (regression for I-44 500)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_llm_relationship_evolution_judge_parses_outcome_value() -> None:
    from kokoro_link.infrastructure.persona.llm_relationship_evolution_judge import (
        LLMRelationshipEvolutionJudge,
        _parse_proposal,
    )

    class _FakeModel:
        def __init__(self, reply: str) -> None:
            self._reply = reply

        async def generate(self, prompt: str, **kwargs) -> str:
            _ = (prompt, kwargs)
            return self._reply

    base_input = RelationshipEvolutionInput(
        character_name="Jc",
        origin_seed_lines=("起點關係：網友",),
        current_state=None,
        familiarity_band="close",
        total_messages=420,
        days_since_first=30,
        affection=80,
        trust=75,
        reflection_lines=("[week] 這週我們常常一起吃飯聊到很晚。",),
        memory_lines=("[sal=0.90] 確認彼此心意。",),
        operator_primary_language="zh-TW",
    )

    # 1. Clean JSON object
    judge_ok = LLMRelationshipEvolutionJudge(
        model=_FakeModel(
            '{"should_update":true,"current_relationship_label":"穩定交往的伴侶",'
            '"current_tone_distance":"親密自然","current_familiarity_boundary":"會自然留宿",'
            '"current_living_arrangement":"常互相過夜","evolution_summary":"從網友走向穩定伴侶。",'
            '"evidence_note":"長期互動與里程碑"}'
        )
    )
    prop = await judge_ok.evaluate(base_input)
    assert prop.should_update is True
    assert prop.current_relationship_label == "穩定交往的伴侶"
    assert prop.current_living_arrangement == "常互相過夜"

    # 2. Markdown-fenced JSON
    fenced = _parse_proposal(
        '```json\n{"should_update":true,"current_relationship_label":"戀人","evidence_note":"fenced"}\n```'
    )
    assert fenced.should_update is True
    assert fenced.current_relationship_label == "戀人"

    # 3. should_update=false
    no_change = _parse_proposal('{"should_update":false}')
    assert no_change.should_update is False

    # 4. Malformed prose (never raises)
    judge_bad = LLMRelationshipEvolutionJudge(model=_FakeModel("這不是 JSON 格式"))
    prop_bad = await judge_bad.evaluate(base_input)
    assert prop_bad.should_update is False


@pytest.mark.asyncio
async def test_service_loads_real_interaction_strength_reflection_and_profile() -> None:
    from datetime import date

    from kokoro_link.domain.entities.operator_persona import InteractionStrength
    from kokoro_link.domain.entities.self_reflection import PERIOD_WEEK, SelfReflection
    from kokoro_link.domain.value_objects.familiarity import Familiarity
    from kokoro_link.infrastructure.repositories.in_memory_relationship_evolution import (
        InMemoryRelationshipEvolutionStateRepository,
    )

    now = datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)
    strength = InteractionStrength(
        character_id="char-1",
        operator_id="op-1",
        first_message_at=now - timedelta(days=30),
        total_user_messages=420,
        days_since_first_contact=30,
        messages_last_7_days=45,
        messages_last_30_days=180,
        longest_session_minutes=120,
        shared_arc_realized_count=2,
        shared_drama_count=1,
        familiarity_band=Familiarity.CLOSE,
        computed_at=now,
    )
    reflection = SelfReflection(
        id="ref-1",
        character_id="char-1",
        operator_id="op-1",
        period=PERIOD_WEEK,
        narrative="這週彼此的默契加深了，開始像真正的情侶一樣規劃週末。",
        dominant_themes=("relationships",),
        period_start=date(2026, 12, 12),
        period_end=date(2026, 12, 19),
        created_at=now,
    )

    class _RealPersonaSvc:
        async def get_interaction_strength(self, char_id: str, op_id: str):
            assert (char_id, op_id) == ("char-1", "op-1")
            return strength

    class _RealReflectionRepo:
        async def latest_for(self, char_id: str, op_id: str):
            assert (char_id, op_id) == ("char-1", "op-1")
            return [reflection]

    class _RealProfileSvc:
        async def get_for_user(self, user_id: str):
            assert user_id == "op-1"
            return SimpleNamespace(primary_language="ja-JP")

    fake_judge = _FakeJudge(
        RelationshipEvolutionProposal(
            should_update=True,
            current_relationship_label="穩定伴侶",
            evolution_summary="從網友演進為穩定伴侶。",
            evidence_note="test",
        )
    )
    svc = RelationshipEvolutionService(
        repository=InMemoryRelationshipEvolutionStateRepository(),
        judge=fake_judge,
        settings=HumanizationSettings(),
        persona_service=_RealPersonaSvc(),
        self_reflection_repository=_RealReflectionRepo(),
        operator_profile_service=_RealProfileSvc(),
    )
    state, updated, reason = await svc.evaluate_for_pair(
        "char-1", "op-1", force=True, now=now,
    )
    assert updated is True
    assert reason == "updated"
    assert state is not None
    assert len(fake_judge.calls) == 1
    sent = fake_judge.calls[0]
    assert sent.total_messages == 420
    assert sent.days_since_first == 30
    assert sent.familiarity_band == "close"
    assert sent.operator_primary_language == "ja-JP"
    assert any("這週彼此的默契加深了" in line for line in sent.reflection_lines)
