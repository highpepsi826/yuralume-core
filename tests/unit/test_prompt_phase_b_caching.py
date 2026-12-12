"""Regression & wire tests for I-37 Phase B (prefix split + system_prompt + cache_control)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import replace
from datetime import timedelta

import pytest

from kokoro_link.contracts.llm import ChatModelPort, ReasoningOverrides
from kokoro_link.contracts.prompt import PromptParts, PromptToolDescriptor
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.domain.value_objects.presence_frame import PresenceFrame
from kokoro_link.infrastructure.llm.anthropic import AnthropicChatModel
from kokoro_link.infrastructure.llm.cloud_gateway_model import (
    CloudGatewayChatModel,
)
from kokoro_link.infrastructure.llm.openai_compatible import (
    OpenAICompatibleChatModel,
)
from kokoro_link.infrastructure.observability.llm_metadata_wrapper import (
    MetadataCapturingChatModel,
)
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.prompt.sections.order import (
    PREFIX_BOUNDARY_SECTION,
    SECTION_ORDER,
)
from kokoro_link.infrastructure.prompts.loader import request_template_overrides
from kokoro_link.infrastructure.usage.llm_metering import MeteredChatModel
from tests.unit.prompt_golden import factories as F


def _rich_kwargs(**overrides: object) -> dict[str, object]:
    character = F.rich_character()
    kwargs: dict[str, object] = {
        "character": character,
        "conversation": F.conversation(character),
        "recent_messages": F.recent_messages(),
        "memories": F.memories(),
        "pending_state": F.pending_state(),
        "latest_user_message": "你今天還好嗎？",
        "now": F.NOW,
        "today_local": F.TODAY,
        "available_tools": [
            PromptToolDescriptor(
                name="generate_image",
                description="Generate an image",
                parameters_schema={"type": "object", "properties": {"positive": {"type": "string"}}},
            ),
        ],
    }
    kwargs.update(overrides)
    return kwargs


def test_build_parts_matches_combined_build_and_splits_at_presence_frame() -> None:
    builder = DefaultPromptContextBuilder()
    kwargs = _rich_kwargs()
    parts = builder.build_parts(**kwargs)  # type: ignore[arg-type]
    full = builder.build(**kwargs)  # type: ignore[arg-type]

    assert isinstance(parts, PromptParts)
    assert parts.combined == full
    assert "最高原則之一" in parts.stable_prefix
    assert "情緒過載模式" in parts.stable_prefix
    assert "可用工具" in parts.stable_prefix
    assert "互動語境：" not in parts.stable_prefix
    assert parts.volatile_turn.startswith("互動語境：")
    assert "最新使用者訊息：" in parts.volatile_turn
    assert "指示：以角色身份直接回覆使用者" in parts.volatile_turn


def test_stable_prefix_is_invariant_to_per_turn_volatile_fields() -> None:
    builder = DefaultPromptContextBuilder()
    base = builder.build_parts(**_rich_kwargs())  # type: ignore[arg-type]

    aftermath = MemoryItem(
        id="mem-aftermath-1",
        character_id=F.rich_character().id,
        conversation_id=F.CONVERSATION_ID,
        content="下午被鄰居追問很煩躁",
        kind=MemoryKind.EPISODIC,
        salience=0.8,
        created_at=F.NOW - timedelta(hours=1),
        tags=["aftermath"],
    )
    mutated = builder.build_parts(
        **_rich_kwargs(
            latest_user_message="換一個完全不同的話題！",
            recent_messages=[],
            memories=[aftermath],
            presence_frame=PresenceFrame.messaging(),
            pending_state=CharacterState(emotion="sad", affection=5, trust=5, fatigue=80, energy=10),
            retry_directive="上次太重複了",
        )  # type: ignore[arg-type]
    )
    assert base.stable_prefix == mutated.stable_prefix
    assert "情緒尾韻" in mutated.volatile_turn
    assert "【當前已達過載觸發閾值】" in mutated.volatile_turn
    assert "【當前已達過載觸發閾值】" not in base.stable_prefix


def test_tool_hop_and_forced_tool_keep_static_rules_before_tools_identical() -> None:
    order = list(SECTION_ORDER)
    assert order.index("core_principles") < order.index("tools")
    assert order.index("emotional_overload_rules") < order.index("tools")
    assert order.index("tools") + 1 == order.index(PREFIX_BOUNDARY_SECTION)

    builder = DefaultPromptContextBuilder()
    hop1 = builder.build_parts(**_rich_kwargs())  # type: ignore[arg-type]
    hop2 = builder.build_parts(**_rich_kwargs(available_tools=[]))  # type: ignore[arg-type]
    forced = builder.build_parts(**_rich_kwargs(forced_tool_name="generate_image"))  # type: ignore[arg-type]

    marker = "可用工具："
    static_head_hop1 = hop1.stable_prefix.split(marker, 1)[0].rstrip("\n")
    static_head_hop2 = hop2.stable_prefix.rstrip("\n")
    static_head_forced = forced.stable_prefix.split("⚡ 本回合強制工具呼叫", 1)[0].rstrip("\n")
    assert static_head_hop1 == static_head_hop2
    assert static_head_hop1 == static_head_forced


def test_admin_footer_override_suppresses_core_principles() -> None:
    builder = DefaultPromptContextBuilder()
    custom_footer = (
        "自訂指示：保留變數 ${response_format_instruction} 與 ${style_instruction}"
    )
    parts = builder.build_parts(
        **_rich_kwargs(template_overrides={"chat/instructions_footer": custom_footer}),  # type: ignore[arg-type]
    )

    assert "最高原則之一" not in parts.stable_prefix
    assert "自訂指示：保留變數" in parts.volatile_turn

    with request_template_overrides({"chat/instructions_footer": custom_footer}):
        parts_via_ctx = builder.build_parts(**_rich_kwargs())  # type: ignore[arg-type]
    assert "最高原則之一" not in parts_via_ctx.stable_prefix


def test_anthropic_payload_emits_cache_control_only_for_system_prompt_non_probe() -> None:
    model = AnthropicChatModel(api_key="sk-ant-test")

    plain_payload = model._build_payload("hello")
    assert isinstance(plain_payload["system"], str)

    cached_payload = model._build_payload("volatile turn", system_prompt="stable prefix")
    assert isinstance(cached_payload["system"], list)
    assert cached_payload["system"][0]["type"] == "text"
    assert "stable prefix" in cached_payload["system"][0]["text"]
    assert cached_payload["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert cached_payload["messages"][0]["content"] == "volatile turn"

    probe_payload = model._build_payload("OK", max_tokens_override=1, system_prompt="stable")
    assert isinstance(probe_payload["system"], str)


def test_openai_compatible_and_cloud_gateway_map_system_prompt() -> None:
    oai = OpenAICompatibleChatModel(
        provider_id="oai",
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="gpt-4o-mini",
    )
    p1 = oai._build_payload("user turn", system_prompt="sys prefix")
    assert p1["messages"][0]["role"] == "system"
    assert isinstance(p1["messages"][0]["content"], str)
    assert "sys prefix" in p1["messages"][0]["content"]
    assert p1["messages"][1]["content"] == "user turn"

    # Retry adaptation retains system_prompt
    oai._remember_system_role_merge("gpt-4o-mini")
    p_merged = oai._build_payload("user turn", system_prompt="sys prefix")
    assert len(p_merged["messages"]) == 1
    assert "sys prefix" in p_merged["messages"][0]["content"]
    assert "user turn" in p_merged["messages"][0]["content"]

    resp = OpenAICompatibleChatModel(
        provider_id="resp",
        base_url="https://api.example.com/v1",
        api_key="sk-test",
        model="gpt-5",
        llm_protocol="responses",
    )
    rp = resp._build_payload("user turn", system_prompt="sys prefix")
    assert "sys prefix" in rp["instructions"]
    assert rp["input"] == "user turn"

    gw = CloudGatewayChatModel(
        base_url="https://gw.example.com",
        deployment_token="tok",
        default_model="claude-sonnet-4-5",
        feature_key="chat",
        identity=None,
    )
    gp = gw._build_payload("user turn", image_urls=(), model=None, system_prompt="sys prefix")
    assert gp["messages"][0]["role"] == "system"
    assert "sys prefix" in gp["messages"][0]["content"]
    assert gp["messages"][1]["content"] == "user turn"


class _LegacyStubChatModel(ChatModelPort):
    provider_id = "legacy-stub"
    supports_vision = False
    prefers_public_image_urls = False

    def __init__(self) -> None:
        self.seen_prompts: list[str] = []

    async def generate(
        self, prompt: str, *, image_urls: Sequence[str] = (), model: str | None = None,
    ) -> str:
        self.seen_prompts.append(prompt)
        return "ok"

    async def generate_stream(
        self, prompt: str, *, image_urls: Sequence[str] = (), model: str | None = None,
    ) -> AsyncIterator[str]:
        self.seen_prompts.append(prompt)
        yield "ok"

    async def list_models(self) -> list[str]:
        return []


class _ModernStubChatModel(ChatModelPort):
    provider_id = "modern-stub"
    supports_vision = False
    prefers_public_image_urls = False

    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []

    async def generate(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        self.calls.append((prompt, system_prompt))
        return "ok"

    async def generate_stream(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        self.calls.append((prompt, system_prompt))
        yield "ok"

    async def list_models(self) -> list[str]:
        return []


@pytest.mark.asyncio
async def test_metadata_wrapper_and_metering_account_for_system_prompt() -> None:
    modern = _ModernStubChatModel()
    wrapper = MetadataCapturingChatModel(modern)
    captured = await wrapper.generate_capturing("u" * 40, system_prompt="s" * 80)
    assert modern.calls == [("u" * 40, "s" * 80)]
    # Combined prompt is 80 + 2 + 40 = 122 chars -> 30 tokens
    assert captured.metadata.prompt_tokens == 30

    recorded = []

    class _Recorder:
        async def record(self, draft) -> None:
            recorded.append(draft)

    metered = MeteredChatModel(
        inner=modern,
        recorder=lambda: _Recorder(),
        feature_key="chat",
        character=None,
        operator_id="op-1",
        content_tolerance="frontier",
    )
    await metered.generate("u" * 40, system_prompt="s" * 80)
    assert recorded[0].quantity.prompt_tokens == 30

    legacy = _LegacyStubChatModel()
    legacy_wrapper = MetadataCapturingChatModel(legacy)
    await legacy_wrapper.generate_capturing("USER_PART", system_prompt="SYS_PART")
    assert legacy.seen_prompts == ["SYS_PART\n\nUSER_PART"]


@pytest.mark.asyncio
async def test_chat_service_capturing_forwards_system_prompt_and_records_combined_trace() -> None:
    from kokoro_link.application.services.chat_service import (
        _build_chat_prompt_parts,
        _generate_capturing,
        _stream_capturing,
    )

    builder = DefaultPromptContextBuilder()
    parts = _build_chat_prompt_parts(builder, **_rich_kwargs())
    assert parts.stable_prefix and parts.volatile_turn

    modern = _ModernStubChatModel()
    text, trace = await _generate_capturing(
        modern,
        parts.volatile_turn,
        system_prompt=parts.stable_prefix,
    )
    assert text == "ok"
    assert modern.calls[0] == (parts.volatile_turn, parts.stable_prefix)
    assert "最高原則之一" in trace.prompt_assembled
    assert "最新使用者訊息：" in trace.prompt_assembled

    stream_iter, _capture, sent_prompt = await _stream_capturing(
        modern,
        parts.volatile_turn,
        system_prompt=parts.stable_prefix,
    )
    collected = "".join([chunk async for chunk in stream_iter])
    assert collected == "ok"
    assert modern.calls[1] == (parts.volatile_turn, parts.stable_prefix)
    assert "最高原則之一" in sent_prompt
    assert "最新使用者訊息：" in sent_prompt
