"""Unit tests for I-47 NSFW mode optimization (Phases 1–5)."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.application.services.nsfw_local_gate import NsfwLocalExecutionGate
from kokoro_link.application.services.nsfw_mode import (
    CONTENT_MODE_NORMAL,
    CONTENT_MODE_NSFW,
    NsfwModeService,
    NsfwModeTarget,
)
from kokoro_link.contracts.llm import (
    SamplingOverrides,
)
from kokoro_link.contracts.novelty_gate import (
    ALL_AXES,
    HARD_AXES,
    SOFT_AXES,
    NoveltyGateContext,
    NoveltyVerdict,
)
from kokoro_link.contracts.register_profile import RegisterProfile
from kokoro_link.domain.entities.conversation import (
    Message,
    MessageContentMode,
    MessageRole,
)
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.infrastructure.dialogue.llm_safe_summary import (
    LLMNsfwSafeSummarizer,
)
from kokoro_link.infrastructure.llm.openai_compatible import (
    OpenAICompatibleChatModel,
)
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.prompt.llm_novelty_gate import (
    _strip_soft_axes,
)
from kokoro_link.infrastructure.prompt.register_blocks import (
    render_turn_register_block,
)
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.infrastructure.prompts.registry import prompt_template_catalog
from tests.unit._messaging_harness import (
    build_messaging_harness,
    create_character,
    create_telegram_account,
    make_inbound,
)
from tests.unit.prompt_golden import factories as F


_I47_TEMPLATES = (
    "chat/nsfw_intimacy_stage",
    "chat/nsfw_intimacy_messaging",
    "chat/nsfw_boundary_line",
    "chat/nsfw_footer_anchor_stage",
    "chat/nsfw_footer_anchor_messaging",
    "dialogue/nsfw_safe_summary",
)


def _sample_nsfw_msg(content: str, role: MessageRole = MessageRole.ASSISTANT) -> Message:
    return Message(
        role=role,
        content=content,
        content_mode=MessageContentMode.NSFW,
        created_at=datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc),
    )


class _InMemoryPrefsRepo:
    def __init__(self) -> None:
        self.data: dict[str, dict] = {}

    async def get(self, key: str):
        return self.data.get(key)

    async def set(self, key: str, value: dict) -> None:
        self.data[key] = dict(value)

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)


class _ManualClock:
    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now = self._now + timedelta(seconds=seconds)


class _ScriptedModel:
    def __init__(self, replies: list[object]) -> None:
        self.replies = list(replies)
        self.calls: list[str] = []

    async def generate(self, prompt: str, **kwargs) -> str:  # noqa: ARG002
        self.calls.append(prompt)
        item = self.replies.pop(0)
        if isinstance(item, BaseException):
            raise item
        return str(item)


# 1. Templates & catalog metadata
def test_i47_templates_registered_and_loadable() -> None:
    loader = get_default_loader()
    catalog = prompt_template_catalog()
    for name in _I47_TEMPLATES:
        assert name in catalog, f"Missing template in catalog: {name}"
        meta = catalog[name]
        assert meta.important is True
        assert meta.player_editable is False
        raw = loader.raw(name)
        assert raw.strip(), f"Template {name} is empty"


# 2. intimacy_directive stage vs messaging split + NORMAL empty
def test_intimacy_directive_stage_vs_messaging_and_normal_clean() -> None:
    builder = DefaultPromptContextBuilder()
    character = F.rich_character()
    base = {
        "character": character,
        "conversation": F.conversation(character),
        "recent_messages": [],
        "memories": [],
        "pending_state": F.pending_state(),
        "latest_user_message": "過來。",
        "now": F.NOW,
        "today_local": F.TODAY,
        "content_tolerance": F.COMMUNITY,
    }
    normal_prompt = builder.build(**base, content_mode=CONTENT_MODE_NORMAL)
    assert "親密場景取向" not in normal_prompt
    assert "親密互動取向" not in normal_prompt

    stage_prompt = builder.build(**base, content_mode=CONTENT_MODE_NSFW)
    assert "親密場景取向（成人向同場・完整美型與 PO18 版，直接執行，勿複述）：" in stage_prompt
    assert "主動前戲與魚骨感官深化" in stage_prompt
    assert "親密互動取向（成人向純文字訊息" not in stage_prompt

    msg_prompt = builder.build(
        **base,
        content_mode=CONTENT_MODE_NSFW,
        presence_frame=F.messaging_presence_frame(),
    )
    assert "親密互動取向（成人向純文字訊息，直接執行，勿複述）：" in msg_prompt
    assert "不要寫 `*...*` 動作旁白" in msg_prompt
    assert "親密場景取向（成人向同場" not in msg_prompt


# 3. state_behavior bare numbers + nsfw_boundary_line
def test_state_behavior_nsfw_bare_numbers_and_boundary_line() -> None:
    builder = DefaultPromptContextBuilder()
    character = F.rich_character()
    prompt = builder.build(
        character=character,
        conversation=F.conversation(character),
        recent_messages=[],
        memories=[],
        pending_state=F.pending_state(),
        latest_user_message="看著我。",
        now=F.NOW,
        today_local=F.TODAY,
        content_mode=CONTENT_MODE_NSFW,
        content_tolerance=F.COMMUNITY,
    )
    assert "互動界線（成人向親密場景，優先於上方一般粗魯拒絕規則）：" in prompt
    assert "不要因為對方強勢就退讓" not in prompt


# 4. register_blocks compact NSFW mode vs NORMAL unchanged
def test_register_blocks_nsfw_compact_vs_normal() -> None:
    profile = RegisterProfile(
        axes={
            "emotional_intensity": 0.8,
            "seriousness": 0.2,
            "intimacy": 0.95,
            "humor_latitude": 0.3,
            "help_seeking": 0.1,
        },
        vulnerable_disclosure=False,
        confidence=0.9,
        note="貼近互動",
    )
    nsfw_lines = "\n".join(
        render_turn_register_block(profile, content_mode=CONTENT_MODE_NSFW),
    )
    assert "本輪語域（成人向親密模式）：" in nsfw_lines
    assert "貼近互動" in nsfw_lines

    normal_lines = "\n".join(
        render_turn_register_block(profile, content_mode=CONTENT_MODE_NORMAL),
    )
    assert "本輪語域（成人向親密模式）：" not in normal_lines
    assert "語域剖面：" in normal_lines


# 5. Interference suppression in NSFW
def test_nsfw_suppresses_curiosity_open_loops_and_due_promises() -> None:
    builder = DefaultPromptContextBuilder()
    character = F.rich_character()
    prompt = builder.build(
        character=character,
        conversation=F.conversation(character),
        recent_messages=F.recent_messages(),
        memories=F.memories(),
        pending_state=F.pending_state(),
        latest_user_message="再靠近一點。",
        now=F.NOW,
        today_local=F.TODAY,
        operator=F.operator(),
        persona_curiosity_plan=F.persona_curiosity_plan(),
        content_mode=CONTENT_MODE_NSFW,
        content_tolerance=F.COMMUNITY,
    )
    assert "自然認識對方的提示：" not in prompt


# 6. novelty_gate Option A (_strip_soft_axes)
def test_novelty_gate_strip_soft_axes_keeps_hard_only() -> None:
    soft_only_flags = {axis: (axis in SOFT_AXES) for axis in ALL_AXES}
    soft_verdict = NoveltyVerdict(
        passes=False,
        feedback="too repetitive",
        **soft_only_flags,
    )
    stripped = _strip_soft_axes(soft_verdict)
    assert stripped.passes is True
    assert stripped.feedback == ""
    for axis in SOFT_AXES:
        assert getattr(stripped, axis) is False

    assert HARD_AXES, "Expected at least one hard axis"
    hard_axis = next(iter(HARD_AXES))
    mixed_flags = {axis: (axis in SOFT_AXES or axis == hard_axis) for axis in ALL_AXES}
    mixed_verdict = NoveltyVerdict(
        passes=False,
        feedback="hard violation",
        **mixed_flags,
    )
    stripped_mixed = _strip_soft_axes(mixed_verdict)
    assert stripped_mixed.passes is False
    assert getattr(stripped_mixed, hard_axis) is True
    assert stripped_mixed.feedback == "hard violation"
    for axis in SOFT_AXES:
        assert getattr(stripped_mixed, axis) is False

    # NoveltyGateContext carries content_mode
    ctx = NoveltyGateContext(
        character_id="c1",
        operator_id="u1",
        latest_user_message="hi",
        response_text="hey",
        content_mode=CONTENT_MODE_NSFW,
    )
    assert ctx.content_mode == CONTENT_MODE_NSFW


# 7. LLMNsfwSafeSummarizer retry, fail-closed, summarize_pair JSON & serial fallback
@pytest.mark.asyncio
async def test_safe_summarizer_retry_fail_closed_and_pair_batching() -> None:
    summarizer = LLMNsfwSafeSummarizer()
    character = F.rich_character()
    u_msg = _sample_nsfw_msg("貼近你耳邊低語", MessageRole.USER)
    a_msg = _sample_nsfw_msg("緊緊抱住你吻下來", MessageRole.ASSISTANT)

    # Retry once on transient error and succeed
    retry_model = _ScriptedModel([RuntimeError("timeout"), "兩人親密互動，關係進一步升溫。"])
    summary = await summarizer.summarize(character=character, message=a_msg, model=retry_model)
    assert summary == "兩人親密互動，關係進一步升溫。"
    assert len(retry_model.calls) == 2

    # Fail-closed empty string after 2 failures
    fail_model = _ScriptedModel([RuntimeError("e1"), RuntimeError("e2")])
    assert await summarizer.summarize(character=character, message=a_msg, model=fail_model) == ""
    assert len(fail_model.calls) == 2

    # Batched JSON in 1 call
    pair_model = _ScriptedModel([
        json.dumps({"user_summary": "對方表達親近渴望。", "assistant_summary": "角色主動回應並親吻。"}),
    ])
    us, as_ = await summarizer.summarize_pair(
        character=character, user_message=u_msg, assistant_message=a_msg, model=pair_model,
    )
    assert us == "對方表達親近渴望。"
    assert as_ == "角色主動回應並親吻。"
    assert len(pair_model.calls) == 1

    # Serial fallback on bad JSON (never concurrent)
    bad_json_model = _ScriptedModel(["not-json", "使用者摘要。", "角色摘要。"])
    us2, as_2 = await summarizer.summarize_pair(
        character=character, user_message=u_msg, assistant_message=a_msg, model=bad_json_model,
    )
    assert us2 == "使用者摘要。"
    assert as_2 == "角色摘要。"
    assert len(bad_json_model.calls) == 3


# 8. NsfwLocalExecutionGate mutual exclusion, fg priority, TTL recovery
@pytest.mark.asyncio
async def test_local_execution_gate_mutex_fg_priority_and_ttl_recovery() -> None:
    kv = _InMemoryPrefsRepo()
    clock = _ManualClock(datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc))
    gate = NsfwLocalExecutionGate(
        runtime_settings_repository=kv,
        clock=clock,
        poll_interval_seconds=0.01,
        default_background_delay_seconds=0.0,
    )

    # Pre-seed an expired lease; foreground must reclaim immediately.
    await kv.set(
        "nsfw_local_slot:lease",
        {"owner": "dead-worker", "locked_until": (clock.now() - timedelta(seconds=5)).isoformat()},
    )
    async with gate.foreground(timeout_seconds=1.0):
        lease = await kv.get("nsfw_local_slot:lease")
        assert lease is not None and lease["owner"] != "dead-worker"
    assert await kv.get("nsfw_local_slot:lease") is None

    # Mutual exclusion + foreground priority
    order: list[str] = []
    fg_entered = asyncio.Event()

    async def fg_job() -> None:
        async with gate.foreground(timeout_seconds=2.0):
            order.append("fg_start")
            fg_entered.set()
            await asyncio.sleep(0.05)
            order.append("fg_end")

    async def bg_job() -> None:
        async with gate.background(timeout_seconds=2.0, delay_seconds=0.0):
            order.append("bg_start")
            await asyncio.sleep(0.01)
            order.append("bg_end")

    fg_task = asyncio.create_task(fg_job())
    await fg_entered.wait()
    bg_task = asyncio.create_task(bg_job())
    await asyncio.gather(fg_task, bg_task)
    assert order == ["fg_start", "fg_end", "bg_start", "bg_end"]


# 9. Lean context profile shrinks prompt and keeps stable prefix identical
def test_nsfw_local_lean_profile_shrinks_and_keeps_stable_prefix() -> None:
    builder = DefaultPromptContextBuilder()
    character = F.rich_character()
    kwargs = {
        "character": character,
        "conversation": F.conversation(character),
        "recent_messages": F.recent_messages(),
        "memories": F.memories(),
        "pending_state": F.pending_state(),
        "latest_user_message": "靠近一點。",
        "now": F.NOW,
        "today_local": F.TODAY,
        "operator": F.operator(),
        "story_arc": F.story_arc_with_today_beat(),
        "story_events": F.story_events(),
        "recent_feed_posts": F.recent_feed_posts(),
        "self_reflections": F.self_reflections(),
        "emotion_events": F.emotion_events(),
        "current_activity": F.current_activity(),
        "upcoming_activities": F.upcoming_activities(),
        "content_mode": CONTENT_MODE_NSFW,
        "content_tolerance": F.COMMUNITY,
    }
    full_prompt = builder.build(**kwargs, nsfw_local_friendly=False)
    lean_parts_1 = builder.build_parts(**kwargs, nsfw_local_friendly=True)
    kwargs_turn2 = {**kwargs, "latest_user_message": "再吻我一次。"}
    lean_parts_2 = builder.build_parts(**kwargs_turn2, nsfw_local_friendly=True)

    assert len(lean_parts_1.combined) < len(full_prompt)
    assert lean_parts_1.stable_prefix == lean_parts_2.stable_prefix
    assert "你正在經歷的一段故事" not in lean_parts_1.combined
    assert "你最近在動態牆上發過的貼文" not in lean_parts_1.combined
    assert "**核心紅線**：" in lean_parts_1.combined


# 10. OpenAICompatibleChatModel.with_runtime_overrides
def test_openai_compatible_with_runtime_overrides_clones_and_shares_quirks() -> None:
    base = OpenAICompatibleChatModel(
        provider_id="local",
        api_key="test-key",
        base_url="http://127.0.0.1:8080/v1",
        model="local-model",
        max_tokens=512,
    )
    clone = base.with_runtime_overrides(max_tokens=1280, read_timeout_seconds=360.0)
    assert clone is not base
    assert base._max_tokens == 512
    assert clone._max_tokens == 1280
    assert clone._request_timeout is not None
    assert clone._request_timeout.read == 360.0
    assert clone._quirks_by_model is base._quirks_by_model


# 11. Telegram /nsfw commands
@pytest.mark.asyncio
async def test_messaging_dispatcher_nsfw_commands_auth_cloud_and_no_persist() -> None:
    prefs = _InMemoryPrefsRepo()
    clock = _ManualClock(datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc))
    nsfw_service = NsfwModeService(preferences=prefs, clock=clock)
    await nsfw_service.set_global_target(
        llm_provider_id="fake",
        llm_model_id="fake",
        image_profile_id=None,
    )

    harness = build_messaging_harness()
    character = await create_character(harness)
    char_entity = await harness.character_repository.get(character.id)
    assert char_entity is not None
    owner_id = char_entity.user_id
    # Inject I-47 dependencies on the dispatcher
    harness.dispatcher._nsfw_mode_service = nsfw_service
    harness.dispatcher._character_repository = harness.character_repository
    harness.dispatcher._cloud_mode = False

    account = await create_telegram_account(
        harness,
        character_id=character.id,
        allowed_sender_refs=("owner-1",),
    )
    send_spy = AsyncMock()
    harness.chat_service.send_message = send_spy

    # Unauthorized sender is silently dropped
    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=account.id,
            chat_ref="tg-99",
            sender_ref="stranger",
            text="/nsfw on",
            message_id="m-unauth",
        ),
    )
    assert len(harness.telegram_adapter.sent) == 0
    assert (await nsfw_service.get_status(user_id=owner_id)).active is False

    # Authorized /nsfw on enables mode without calling ChatService or persisting messages
    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=account.id,
            chat_ref="tg-42",
            sender_ref="owner-1",
            text="/nsfw on",
            message_id="m-on",
        ),
    )
    assert (await nsfw_service.get_status(user_id=owner_id)).active is True
    assert send_spy.await_count == 0
    assert len(harness.telegram_adapter.sent) == 1
    binding = await harness.binding_repository.find(account.id, "tg-42")
    if binding is not None and binding.conversation_id is not None:
        conv = await harness.conversation_repository.get(binding.conversation_id)
        assert conv is None or len(conv.messages) == 0

    # Authorized /nsfw checks status
    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=account.id,
            chat_ref="tg-42",
            sender_ref="owner-1",
            text="/nsfw",
            message_id="m-status",
        ),
    )
    assert len(harness.telegram_adapter.sent) == 2

    # Authorized /nsfw off disables mode
    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=account.id,
            chat_ref="tg-42",
            sender_ref="owner-1",
            text="/nsfw off",
            message_id="m-off",
        ),
    )
    assert (await nsfw_service.get_status(user_id=owner_id)).active is False
    assert send_spy.await_count == 0

    # Cloud mode rejects command
    harness.dispatcher._cloud_mode = True
    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=account.id,
            chat_ref="tg-42",
            sender_ref="owner-1",
            text="/nsfw on",
            message_id="m-cloud",
        ),
    )
    assert (await nsfw_service.get_status(user_id=owner_id)).active is False


# 12. ChatService sampling priority & NSFW busy-defer exemption
def test_chat_service_resolve_sampling_overrides_nsfw_priority() -> None:
    svc = object.__new__(ChatService)
    svc._sampling_settings_provider = lambda: SimpleNamespace(
        enabled=True,
        temperature=0.7,
        top_p=0.85,
        presence_penalty=0.1,
        frequency_penalty=0.0,
        retry_temperature_step=0.15,
    )
    target = NsfwModeTarget(
        llm_provider_id="local",
        llm_model_id="qwen",
        image_profile_id=None,
        sampling=SamplingOverrides(temperature=0.92, top_p=0.95, presence_penalty=0.3),
    )
    nsfw_sampling = svc._resolve_sampling_overrides(
        is_retry=False,
        content_mode=MessageContentMode.NSFW,
        nsfw_target=target,
    )
    assert nsfw_sampling is not None
    assert nsfw_sampling.temperature == 0.92
    assert nsfw_sampling.top_p == 0.95
    assert nsfw_sampling.presence_penalty == 0.3

    normal_sampling = svc._resolve_sampling_overrides(
        is_retry=False,
        content_mode=MessageContentMode.NORMAL,
        nsfw_target=target,
    )
    assert normal_sampling is not None
    assert normal_sampling.temperature == 0.7


@pytest.mark.asyncio
async def test_chat_service_maybe_defer_reply_exempt_in_nsfw() -> None:
    svc = object.__new__(ChatService)
    svc._busy_reply_decider = AsyncMock()
    svc._pending_follow_up_repository = AsyncMock()
    svc._pending_follow_up_repository.list_open_for_conversation = AsyncMock(return_value=[])
    result = await svc._maybe_defer_reply(
        character=F.rich_character(),
        conversation=F.conversation(F.rich_character()),
        user_message_text="過來。",
        user_attachments=(),
        current_activity=None,
        pending_state=F.pending_state(),
        older_dialogue_summary=None,
        now_utc=datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc),
        operator=F.operator(),
        recent_messages=[],
        journal=None,
        content_mode=MessageContentMode.NSFW,
    )
    assert result is None
    svc._busy_reply_decider.assert_not_awaited()


@pytest.mark.asyncio
async def test_streaming_foreground_gate_wraps_open_and_releases_on_exhaust_and_error() -> None:
    """Regression guard for start_message_stream foreground gate timing."""
    kv = _InMemoryPrefsRepo()
    clock = _ManualClock(datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc))
    gate = NsfwLocalExecutionGate(
        runtime_settings_repository=kv,
        clock=clock,
        poll_interval_seconds=0.01,
        default_background_delay_seconds=0.0,
    )
    events: list[str] = []

    async def _run_gated_stream(*, fail_open: bool, fail_mid: bool):
        gate_cm = gate.foreground(timeout_seconds=5.0)
        await gate_cm.__aenter__()
        try:
            lease = await kv.get("nsfw_local_slot:lease")
            assert lease is not None, "Lease must be held BEFORE upstream open/prefill"
            events.append("opened_under_lease")
            if fail_open:
                raise RuntimeError("open failed")

            async def _inner():
                yield "chunk-1"
                if fail_mid:
                    raise RuntimeError("mid stream error")
                yield "chunk-2"

            inner = _inner()
        except BaseException as exc:
            await asyncio.shield(gate_cm.__aexit__(type(exc), exc, exc.__traceback__))
            raise

        async def _gated():
            try:
                async for ch in inner:
                    assert await kv.get("nsfw_local_slot:lease") is not None
                    yield ch
            finally:
                await asyncio.shield(gate_cm.__aexit__(None, None, None))

        return _gated()

    # Normal exhaustion
    stream = await _run_gated_stream(fail_open=False, fail_mid=False)
    chunks = [c async for c in stream]
    assert chunks == ["chunk-1", "chunk-2"]
    assert await kv.get("nsfw_local_slot:lease") is None

    # Open/prefill error releases lease
    with pytest.raises(RuntimeError, match="open failed"):
        await _run_gated_stream(fail_open=True, fail_mid=False)
    assert await kv.get("nsfw_local_slot:lease") is None

    # Mid-stream error releases lease
    stream2 = await _run_gated_stream(fail_open=False, fail_mid=True)
    with pytest.raises(RuntimeError, match="mid stream error"):
        _ = [c async for c in stream2]
    assert await kv.get("nsfw_local_slot:lease") is None

