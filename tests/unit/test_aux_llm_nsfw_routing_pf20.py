"""PF-20 regression tests: custom/community main chat provider must not hijack
NORMAL-turn auxiliary calls (register_profile, novelty_gate, prompt_material_digest)
onto the configured NSFW target, while preserving fail-closed NSFW isolation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.application.services.chat_turn_aux import load_turn_aux_context
from kokoro_link.contracts.novelty_gate import NoveltyGateContext, NoveltyVerdict
from kokoro_link.contracts.prompt_material_digest import (
    PromptMaterialDigest,
    PromptMaterialDigestContext,
)
from kokoro_link.contracts.register_profile import RegisterProfile, RegisterProfileContext
from kokoro_link.domain.entities.character import Character, CharacterState
from kokoro_link.domain.entities.conversation import (
    Message,
    MessageContentMode,
    MessageRole,
)
from kokoro_link.domain.entities.operator_profile import OperatorProfile
from kokoro_link.domain.value_objects.content_flow import (
    CONTENT_TOLERANCE_COMMUNITY,
    CONTENT_TOLERANCE_FRONTIER,
)
from kokoro_link.infrastructure.llm.fake import FakeChatModel
from kokoro_link.infrastructure.llm.registry import InMemoryChatModelRegistry
from kokoro_link.infrastructure.post_turn.null_processor import NullPostTurnProcessor
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.memory.in_memory import InMemoryMemoryRepository
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)
from kokoro_link.infrastructure.state.simple import SimpleStateEngine


class _RecordingRegisterProfiler:
    def __init__(self) -> None:
        self.contexts: list[RegisterProfileContext] = []

    async def profile(
        self,
        context: RegisterProfileContext,
        *,
        character: Character | None = None,
    ) -> RegisterProfile:
        _ = character
        self.contexts.append(context)
        return RegisterProfile(
            emotional_intensity=0.2,
            seriousness=0.2,
            humor_tolerance=0.8,
            help_seeking=0.1,
            vulnerable_disclosure=False,
        )


class _RecordingDigester:
    def __init__(self) -> None:
        self.contexts: list[PromptMaterialDigestContext] = []

    async def digest(
        self,
        context: PromptMaterialDigestContext,
        *,
        character: Character | None = None,
    ) -> PromptMaterialDigest:
        _ = character
        self.contexts.append(context)
        return PromptMaterialDigest(bullets=("摘要",))


class _RecordingNoveltyGate:
    def __init__(self) -> None:
        self.contexts: list[NoveltyGateContext] = []

    async def evaluate(
        self,
        context: NoveltyGateContext,
        *,
        character: Character | None = None,
    ) -> NoveltyVerdict:
        _ = character
        self.contexts.append(context)
        return NoveltyVerdict(pass_=True)


def _character() -> Character:
    return Character.create(
        name="Mio",
        summary="溫柔的同伴",
        personality=["gentle"],
        interests=[],
        speaking_style="自然口語",
        boundaries=[],
        state=CharacterState(
            emotion="calm",
            affection=50,
            fatigue=10,
            trust=50,
            energy=80,
        ),
    )


def _operator() -> OperatorProfile:
    return OperatorProfile(id="op-1", display_name="Owner", primary_language="zh-TW")


def _build_service(
    *,
    register_profiler: _RecordingRegisterProfiler | None = None,
    digester: _RecordingDigester | None = None,
    novelty_gate: _RecordingNoveltyGate | None = None,
    provider_id: str = "custom_openai_compatible__deepseek-sharebus",
) -> ChatService:
    registry = InMemoryChatModelRegistry(default_provider_id=provider_id)
    registry.register(FakeChatModel(provider_id))
    return ChatService(
        character_repository=InMemoryCharacterRepository(),
        conversation_repository=InMemoryConversationRepository(),
        memory_repository=InMemoryMemoryRepository(),
        post_turn_processor=NullPostTurnProcessor(),
        prompt_context_builder=DefaultPromptContextBuilder(),
        model_registry=registry,
        state_engine=SimpleStateEngine(),
        register_profiler=register_profiler,
        register_profile_enabled=register_profiler is not None,
        prompt_material_digester=digester,
        prompt_material_digest_enabled=digester is not None,
    )


@pytest.mark.asyncio
async def test_digest_tolerance_follows_content_mode_not_custom_chat_provider() -> None:
    """NORMAL turns resolve digest tolerance to frontier even when the main chat
    provider is a custom_openai_compatible connection; NSFW turns stay community.
    """
    service = _build_service()
    character = _character()

    normal_tol = await service._resolve_digest_content_tolerance(
        character=character,
        content_mode=MessageContentMode.NORMAL.value,
    )
    nsfw_tol = await service._resolve_digest_content_tolerance(
        character=character,
        content_mode=MessageContentMode.NSFW.value,
    )

    assert normal_tol == CONTENT_TOLERANCE_FRONTIER
    assert nsfw_tol == CONTENT_TOLERANCE_COMMUNITY


@pytest.mark.asyncio
async def test_register_profiler_sanitizes_nsfw_history_under_frontier_tolerance() -> None:
    """When routed on frontier tolerance (NORMAL turn), historical NSFW messages
    must be replaced with safe_summary or dropped before entering recent_turns.
    """
    profiler = _RecordingRegisterProfiler()
    service = _build_service(register_profiler=profiler)
    character = _character()
    operator = _operator()

    history = [
        Message(
            role=MessageRole.USER,
            content="NORMAL_USER_LINE",
            content_mode=MessageContentMode.NORMAL,
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="EXPLICIT_WITH_SUMMARY_SECRET",
            content_mode=MessageContentMode.NSFW,
            safe_summary="兩人親密互動後情緒放鬆",
        ),
        Message(
            role=MessageRole.USER,
            content="EXPLICIT_WITHOUT_SUMMARY_SECRET",
            content_mode=MessageContentMode.NSFW,
            safe_summary="",
        ),
    ]

    await service._load_register_profile(
        character=character,
        operator=operator,
        latest_user_message="今天吃什麼？",
        recent_dialogue_summary="",
        relationship_context=(),
        content_tolerance=CONTENT_TOLERANCE_FRONTIER,
        recent_messages=history,
    )

    assert len(profiler.contexts) == 1
    ctx = profiler.contexts[0]
    assert ctx.content_tolerance == CONTENT_TOLERANCE_FRONTIER
    joined = "\n".join(text for _, text in ctx.recent_turns)
    assert "NORMAL_USER_LINE" in joined
    assert "兩人親密互動後情緒放鬆" in joined
    assert "EXPLICIT_WITH_SUMMARY_SECRET" not in joined
    assert "EXPLICIT_WITHOUT_SUMMARY_SECRET" not in joined


@pytest.mark.asyncio
async def test_novelty_context_factory_sanitizes_nsfw_history_under_frontier_tolerance() -> None:
    """When novelty_gate runs on frontier tolerance (NORMAL turn), historical
    NSFW assistant replies must not leak raw text into recent_self_lines.
    """
    service = _build_service()
    character = _character()
    operator = _operator()

    history = [
        Message(
            role=MessageRole.ASSISTANT,
            content="NORMAL_ASSISTANT_REPLY",
            content_mode=MessageContentMode.NORMAL,
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="NSFW_RAW_WITH_SUMMARY",
            content_mode=MessageContentMode.NSFW,
            safe_summary="安全摘要版本",
        ),
        Message(
            role=MessageRole.ASSISTANT,
            content="NSFW_RAW_NO_SUMMARY",
            content_mode=MessageContentMode.NSFW,
            safe_summary="",
        ),
    ]

    factory = service._novelty_context_factory(
        character=character,
        operator=operator,
        material_digest=None,
        emotion_events=[],
        self_reflections=[],
        story_events=[],
        story_arc=None,
        upcoming_arc_beats=[],
        recent_feed_posts=(),
        recent_messages=history,
        self_repetition_hint=None,
        latest_user_message="早安",
        content_tolerance=CONTENT_TOLERANCE_FRONTIER,
    )
    ctx = factory(SimpleNamespace(text="早安呀"))

    assert ctx.content_tolerance == CONTENT_TOLERANCE_FRONTIER
    joined = "\n".join(ctx.recent_self_lines)
    assert "NORMAL_ASSISTANT_REPLY" in joined
    assert "安全摘要版本" in joined
    assert "NSFW_RAW_WITH_SUMMARY" not in joined
    assert "NSFW_RAW_NO_SUMMARY" not in joined


@pytest.mark.asyncio
async def test_load_turn_aux_context_propagates_content_mode_tolerance_to_register_and_digest() -> None:
    """Both register_profile and cached material digest lookup receive the
    content-mode-driven tolerance (frontier on NORMAL turns).
    """
    profiler = _RecordingRegisterProfiler()
    service = _build_service(register_profiler=profiler)
    character = _character()
    operator = _operator()
    seen_digest_tols: list[str] = []

    async def _capture_cached_digest(**kwargs):  # noqa: ANN003
        seen_digest_tols.append(kwargs["content_tolerance"])
        return None

    service._load_cached_prompt_material_digest = _capture_cached_digest  # type: ignore[method-assign]

    await load_turn_aux_context(
        service,
        character=character,
        operator=operator,
        conversation_id="conv-1",
        now=datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc),
        main_model=FakeChatModel("custom_openai_compatible__deepseek-sharebus"),
        vision_urls=(),
        recognition_content_tolerance=CONTENT_TOLERANCE_FRONTIER,
        content_tolerance=CONTENT_TOLERANCE_FRONTIER,
        persona_enabled=False,
        load_operator_persona=False,
        latest_user_message="你好",
        recent_dialogue_summary="",
        diversity_messages=[],
        register_recent_messages=[],
        self_repetition_hint=None,
        embedder=None,
        script_mix_decorator=lambda ev, **_: ev,
    )

    assert seen_digest_tols == [CONTENT_TOLERANCE_FRONTIER]
    assert [c.content_tolerance for c in profiler.contexts] == [
        CONTENT_TOLERANCE_FRONTIER,
    ]
