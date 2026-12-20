"""Unit tests for I-35 Phase 2A + I-42 coherence & anti-monotony upgrades."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from kokoro_link.application.services.chat_service import (
    _DEFAULT_SELF_REPETITION_INTERVAL,
    ChatService,
    _reply_quality_risk_score,
)
from kokoro_link.application.services.event_curator_service import (
    EventCuratorService,
)
from kokoro_link.application.services.schedule_weather_drift_service import (
    ScheduleWeatherDriftService,
)
from kokoro_link.contracts.novelty_gate import NoveltyGateContext
from kokoro_link.contracts.reply_quality import ReplyDiversityEvidence
from kokoro_link.contracts.schedule_weather_drift import (
    ActivityWeatherRewrite,
    ScheduleWeatherDriftPort,
)
from kokoro_link.contracts.weather_context import WeatherContextPort
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import (
    Conversation,
    Message,
    MessageRole,
)
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.entities.schedule import DailySchedule, ScheduleActivity
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.diversity.reply_evidence import (
    build_reply_diversity_evidence,
)
from kokoro_link.infrastructure.llm.fake import FakeChatModel
from kokoro_link.infrastructure.llm.registry import InMemoryChatModelRegistry
from kokoro_link.infrastructure.memory.in_memory import InMemoryMemoryRepository
from kokoro_link.infrastructure.post_turn.null_processor import NullPostTurnProcessor
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.prompt.llm_novelty_gate import (
    LLMNoveltyGate,
    _render_diversity_evidence,
)
from kokoro_link.infrastructure.prompt.register_blocks import (
    render_diversity_evidence_block,
)
from kokoro_link.infrastructure.prompt.sections.schedule import (
    _render_calendar_block,
)
from kokoro_link.infrastructure.prompt.weather_freshness import (
    render_weather_fact_lines,
)
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.infrastructure.repositories.in_memory_character_event_inbox import (
    InMemoryCharacterEventInboxRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_schedules import (
    InMemoryScheduleRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_world_events import (
    InMemoryWorldEventRepository,
)
from kokoro_link.infrastructure.state.simple import SimpleStateEngine


def _character(*, world_awareness_enabled: bool = True) -> Character:
    return Character.create(
        name="Airi",
        summary="坦率又有自己節奏的朋友",
        personality=["坦率", "有想法"],
        interests=["音樂", "散步"],
        speaking_style="口語自然",
        boundaries=[],
        state=CharacterState(
            emotion="平靜", affection=60, fatigue=10, trust=60, energy=80,
        ),
        world_awareness_enabled=world_awareness_enabled,
    )


def _assistant(text: str, *, minutes_ago: int = 0) -> Message:
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    return Message(
        role=MessageRole.ASSISTANT,
        content=text,
        created_at=now - timedelta(minutes=minutes_ago),
    )


def _user(text: str, *, minutes_ago: int = 0) -> Message:
    now = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)
    return Message(
        role=MessageRole.USER,
        content=text,
        created_at=now - timedelta(minutes=minutes_ago),
    )


def test_i42_layer1_footer_style_and_self_lines_guide_syntax_variance_and_e1() -> None:
    loader = get_default_loader()
    style = loader.render("chat/instructions_footer_style")
    assert "不是…而是…" in style
    assert "長短句" in style
    assert "錯開開場方式與收尾形態" in style
    assert "小吐槽" in style

    char = _character()
    conv = Conversation.start(character_id=char.id)
    parts = DefaultPromptContextBuilder().build_parts(
        character=char,
        conversation=conv,
        recent_messages=[_user("早", minutes_ago=5), _assistant("早安啊，睡得好嗎？", minutes_ago=4)],
        memories=[],
        pending_state=char.state,
        latest_user_message="剛醒",
    )
    assert "你最近 5 輪自己的回覆結構指紋" in parts.volatile_turn
    assert "請主動錯開開場、結尾、段數與節奏" in parts.volatile_turn
    assert "錯開開場方式與收尾形態" in parts.volatile_turn


@pytest.mark.asyncio
async def test_i42_layer2_cross_channel_repetition_check_every_3_turns() -> None:
    assert _DEFAULT_SELF_REPETITION_INTERVAL == 3

    rendered_extractor = get_default_loader().render(
        "self_repetition/extractor",
        character_name="Airi",
        speaking_style="自然口語",
        transcript="1. 測試內容",
    )
    assert "句子結構與修辭骨架重複" in rendered_extractor
    assert "不是……而是……" in rendered_extractor

    class _StubRepetitionExtractor:
        def __init__(self) -> None:
            self.calls: list[list[str]] = []

        async def extract(self, *, character: Character, recent_assistant_messages):  # noqa: ANN001
            del character
            self.calls.append([m.content for m in recent_assistant_messages])
            return "你連續三輪都以反問句收尾，本輪改用陳述句收尾。"

    char_repo = InMemoryCharacterRepository()
    conv_repo = InMemoryConversationRepository()
    char = _character()
    await char_repo.save(char)

    web_conv = (
        Conversation.start(character_id=char.id, source="web")
        .append(_user("在嗎？", minutes_ago=30))
        .append(_assistant("我在啊，剛泡好茶，你今天忙不忙？", minutes_ago=29))
    )
    tg_conv = (
        Conversation.start(character_id=char.id, source="telegram")
        .append(_user("剛買午餐", minutes_ago=20))
        .append(_assistant("買了什麼好吃的？要不要拍給我看？", minutes_ago=19))
        .append(_user("拉麵", minutes_ago=10))
        .append(_assistant("聽起來不錯，加半熟蛋了嗎？", minutes_ago=9))
    )
    await conv_repo.save(web_conv)
    await conv_repo.save(tg_conv)

    extractor = _StubRepetitionExtractor()
    registry = InMemoryChatModelRegistry(default_provider_id="fake")
    registry.register(FakeChatModel(provider_id="fake"))
    service = ChatService(
        character_repository=char_repo,
        conversation_repository=conv_repo,
        memory_repository=InMemoryMemoryRepository(),
        post_turn_processor=NullPostTurnProcessor(),
        prompt_context_builder=DefaultPromptContextBuilder(),
        model_registry=registry,
        state_engine=SimpleStateEngine(),
        self_repetition_extractor=extractor,
    )

    # Turns 1 (tg), 2 (web), 3 (tg) across channels trigger on 3rd scheduled check.
    service._maybe_schedule_repetition_check(character=char, conversation=tg_conv)
    service._maybe_schedule_repetition_check(character=char, conversation=web_conv)
    # Same conversation/turn_count deduplicated (tool cycle + finalize guard).
    service._maybe_schedule_repetition_check(character=char, conversation=web_conv)
    assert len(extractor.calls) == 0

    tg_conv_next = (
        tg_conv.append(_user("有加蛋", minutes_ago=5))
        .append(_assistant("果然拉麵就是要加蛋，吃飽了嗎？", minutes_ago=4))
    )
    await conv_repo.save(tg_conv_next)
    service._maybe_schedule_repetition_check(character=char, conversation=tg_conv_next)
    await asyncio.sleep(0.05)

    assert len(extractor.calls) == 1
    assert "我在啊，剛泡好茶，你今天忙不忙？" in extractor.calls[0]
    assert "果然拉麵就是要加蛋，吃飽了嗎？" in extractor.calls[0]
    # Cached by character_id so Web turns read hints learned on Telegram!
    assert service._read_self_repetition_hint(char.id) == (
        "你連續三輪都以反問句收尾，本輪改用陳述句收尾。"
    )


@pytest.mark.asyncio
async def test_i42_layer3_cadence_diversity_evidence_and_novelty_gate() -> None:
    monotonous = [
        _assistant("（眨眨眼）今天窗外的陽光與微風都很剛好，你待會打算要出門走走嗎？", minutes_ago=40),
        _assistant("（歪歪頭）轉角咖啡店剛把手工甜點擺上架，你要不要順道點杯冰美式？", minutes_ago=30),
        _assistant("（笑著說）公園的橘貓又跑出來曬著太陽打盹，你想一起去看看牠嗎？", minutes_ago=20),
        _assistant("（靠過去）晚上還沒決定到底要吃哪一家店好，你有沒有特別的主意？", minutes_ago=10),
    ]
    ev = await build_reply_diversity_evidence(recent_messages=monotonous, embedder=None)
    assert ev.has_cadence_evidence is True
    assert any("以問句收尾" in line for line in ev.cadence_evidence_lines)
    assert any("相似的開場形式" in line for line in ev.cadence_evidence_lines)
    assert any("字數高度均勻" in line for line in ev.cadence_evidence_lines)

    score = _reply_quality_risk_score(
        register_profile=None,
        diversity_evidence=ev,
        similarity_threshold=0.85,
    )
    assert score >= 0.7

    prompt_lines = "\n".join(render_diversity_evidence_block(ev))
    assert "節奏與句構觀測" in prompt_lines
    gate_lines = _render_diversity_evidence(ev)
    assert "- cadence:" in gate_lines

    varied = [
        _assistant("好。", minutes_ago=30),
        _assistant("我剛去巷口買完咖啡順便逛了書店，這本小說的結尾比我想像中沉重得多。", minutes_ago=20),
        _assistant("（看了一眼窗外，雨好像快停了）", minutes_ago=10),
        _assistant("你晚餐想吃麵還是飯？我都可以。", minutes_ago=5),
    ]
    ev_varied = await build_reply_diversity_evidence(recent_messages=varied, embedder=None)
    assert ev_varied.has_cadence_evidence is False

    gate_rendered = get_default_loader().render(
        "novelty_gate/gate",
        content_tolerance="frontier",
        operator_primary_language="繁體中文（台灣）（BCP 47：zh-TW）",
        latest_user_message="今天真累",
        response_text="測",
        tool_prompts="（無）",
        mechanical_evidence="（無）",
        temporal_context="（無）",
        known_material="（無）",
        recent_self_lines="（無）",
        self_repetition_hint="（無）",
        register_profile="（無）",
        diversity_evidence=gate_lines,
        persona_context="（無）",
    )
    assert "句型骨架" in gate_rendered
    assert "- cadence:" in gate_rendered


def test_c2_and_d2_calendar_and_weather_prompt_guidance() -> None:
    cal_lines = _render_calendar_block("今天是 2026-12-18（星期五），距離冬至連假還有 2 天。")
    assert len(cal_lines) == 2
    assert "臨近假期／連假或剛過完節日" in cal_lines[0]

    weather_lines = render_weather_fact_lines("台北目前天氣（事實層）：\n- 現在：大雨，22°C")
    assert len(weather_lines) == 2
    assert "只有在天氣明顯反常、剛轉變" in weather_lines[1]
    assert "氣象主播" in weather_lines[1]


@pytest.mark.asyncio
async def test_d1_event_curator_tighter_threshold_and_chat_peek_limit_2() -> None:
    curator = EventCuratorService(
        world_event_repository=InMemoryWorldEventRepository(),
        inbox_repository=InMemoryCharacterEventInboxRepository(),
        embedder=object(),  # type: ignore[arg-type]
    )
    assert curator._match_threshold == pytest.approx(0.38)

    class _RecordingDispenser:
        def __init__(self) -> None:
            self.limits: list[int] = []

        async def peek(self, *, character_id: str, limit: int = 3):  # noqa: ANN202
            del character_id
            self.limits.append(limit)
            return []

    registry = InMemoryChatModelRegistry(default_provider_id="fake")
    registry.register(FakeChatModel(provider_id="fake"))
    dispenser = _RecordingDispenser()
    service = ChatService(
        character_repository=InMemoryCharacterRepository(),
        conversation_repository=InMemoryConversationRepository(),
        memory_repository=InMemoryMemoryRepository(),
        post_turn_processor=NullPostTurnProcessor(),
        prompt_context_builder=DefaultPromptContextBuilder(),
        model_registry=registry,
        state_engine=SimpleStateEngine(),
        event_seed_dispenser=dispenser,  # type: ignore[arg-type]
    )
    await service._load_world_event_context(_character(world_awareness_enabled=True), None)
    assert dispenser.limits == [2]


@pytest.mark.asyncio
async def test_b3_weather_drift_respects_world_awareness_and_transition_prompt() -> None:
    class _SpyWeatherPort(WeatherContextPort):
        def __init__(self) -> None:
            self.calls = 0

        async def describe(self, *, location=None) -> str:  # noqa: ANN001
            del location
            self.calls += 1
            return "台北目前天氣：大雨"

    class _SpyDriftPort(ScheduleWeatherDriftPort):
        def __init__(self) -> None:
            self.calls = 0

        async def judge(self, **kwargs) -> tuple[ActivityWeatherRewrite, ...]:  # noqa: ANN003
            del kwargs
            self.calls += 1
            return ()

    now = datetime(2026, 12, 13, 14, 0, tzinfo=timezone.utc)
    char_off = _character(world_awareness_enabled=False)
    repo = InMemoryScheduleRepository()
    act = ScheduleActivity.create(
        start_at=now - timedelta(hours=1),
        end_at=now + timedelta(hours=1),
        description="河堤散步",
        category="leisure",
    )
    await repo.save(DailySchedule.create(character_id=char_off.id, date_=now.date(), activities=[act]))

    weather = _SpyWeatherPort()
    judge = _SpyDriftPort()
    svc = ScheduleWeatherDriftService(
        schedule_repository=repo,
        drift_port=judge,
        local_tz=timezone.utc,
        weather_context_port=weather,
    )
    result = await svc.vet(char_off, now=now)
    assert result is None
    assert weather.calls == 0
    assert judge.calls == 0

    rendered_drift = get_default_loader().render(
        "schedule/weather_drift",
        persona_block="- 名稱：Airi",
        now_text="14:00",
        weather_block="台北目前天氣：大雨",
        activity_block="- id=a1 13:00-15:00 河堤散步",
        max_description_chars=120,
    )
    assert "自然保留一句簡短轉折" in rendered_drift


def test_e2_overnight_gap_preserves_aftermath_residue_with_drifted_state() -> None:
    char = _character()
    conv = Conversation.start(character_id=char.id)
    yesterday_evening = datetime(2026, 12, 12, 22, 0, tzinfo=timezone.utc)
    morning_now = datetime(2026, 12, 13, 8, 30, tzinfo=timezone.utc)
    aftermath = MemoryItem.create(
        character_id=char.id,
        conversation_id=conv.id,
        kind=MemoryKind.EPISODIC,
        content="昨晚加班弄丟了檔案，心裡還悶悶的",
        tags=("aftermath",),
        created_at=yesterday_evening,
    )
    drifted_state = CharacterState(
        emotion="疲倦", affection=60, fatigue=45, trust=60, energy=55,
    )
    parts = DefaultPromptContextBuilder().build_parts(
        character=char,
        conversation=conv,
        recent_messages=[_user("昨天忙到幾點", minutes_ago=630), _assistant("剛收工", minutes_ago=625)],
        memories=[aftermath],
        pending_state=drifted_state,
        latest_user_message="早安，今天有好一點嗎？",
        now=morning_now,
        idle_minutes=625.0,
    )
    assert "最近活動的情緒尾韻" in parts.volatile_turn
    assert "昨晚加班弄丟了檔案，心裡還悶悶的" in parts.volatile_turn
    assert "疲倦" in parts.volatile_turn
