"""Unit tests for I-35 Phase 1 coherence guardrails (A1 + B1/B2)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest

from kokoro_link.application.services.chat_service import _RECENT_MESSAGE_LIMIT
from kokoro_link.application.services.dialogue_checkpoint.window import (
    PROMPT_RAW_TAIL_MESSAGES,
    WINDOW_PRESSURE_SAFETY_MARGIN,
)
from kokoro_link.bootstrap.settings import (
    MINIMUM_DIALOGUE_WINDOW_MESSAGES,
    DialogueCheckpointSettings,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import Conversation
from kokoro_link.domain.entities.schedule import ScheduleActivity
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.ongoing_interaction import OngoingInteraction
from kokoro_link.infrastructure.post_turn.llm_processor import LLMPostTurnProcessor
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder


class _ScriptedPostTurnModel:
    provider_id = "scripted"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return '{"memories": []}'

    async def generate_stream(self, prompt: str) -> AsyncIterator[str]:  # pragma: no cover
        if False:
            yield ""


def _character() -> Character:
    return Character.create(
        name="Airi",
        summary="溫柔但有原則的角色",
        personality=["溫柔", "坦率"],
        interests=["音樂", "散步"],
        speaking_style="自然口語",
        boundaries=[],
        state=CharacterState(
            emotion="平靜", affection=60, fatigue=10, trust=60, energy=80,
        ),
    )


def test_a1_window_and_raw_tail_constants_raised_with_valid_geometry() -> None:
    assert PROMPT_RAW_TAIL_MESSAGES == 6
    assert _RECENT_MESSAGE_LIMIT == 16
    assert MINIMUM_DIALOGUE_WINDOW_MESSAGES == 16
    assert MINIMUM_DIALOGUE_WINDOW_MESSAGES > (
        PROMPT_RAW_TAIL_MESSAGES + WINDOW_PRESSURE_SAFETY_MARGIN
    )
    clamped = DialogueCheckpointSettings(window_messages=15)
    assert clamped.window_messages == 16


@pytest.mark.asyncio
async def test_b1_post_turn_prompt_includes_fact_vs_hypothetical_discipline() -> None:
    model = _ScriptedPostTurnModel()
    processor = LLMPostTurnProcessor(model=model)

    await processor.process(
        character=_character(),
        conversation_id="conv-1",
        user_message="如果明天我們不用上班直接搭清晨班機飛去北海道吃拉麵怎樣？哈哈",
        assistant_message="聽起來超瘋狂的，感覺你只是做白日夢吧？",
    )

    assert len(model.prompts) == 1
    rendered = model.prompts[0]
    assert "事實與假設區分紀律" in rendered
    assert "禁止寫成既成事實" in rendered
    assert "禁止異動行程" in rendered
    assert "禁止建立承諾" in rendered
    assert "假設與玩笑不得升級成既成事實" in rendered
    assert "假設、玩笑或純腦洞情境" in rendered


def test_b2_conflict_hierarchy_lives_in_cached_prefix_and_schedule_defers() -> None:
    character = _character()
    conversation = Conversation.start(character_id=character.id)
    now = datetime(2026, 12, 13, 14, 0, tzinfo=timezone.utc)
    activity = ScheduleActivity.create(
        start_at=datetime(2026, 12, 13, 13, 0, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 13, 16, 0, tzinfo=timezone.utc),
        description="在公園寫生",
        category="leisure",
        location="代代木公園",
    )

    parts = DefaultPromptContextBuilder().build_parts(
        character=character,
        conversation=conversation,
        recent_messages=[],
        memories=[],
        pending_state=character.state,
        latest_user_message="外面下大雨，我們改去咖啡廳坐吧",
        now=now,
        today_local=now.date(),
        current_activity=activity,
        upcoming_activities=[],
    )

    assert "事實衝突優先序" in parts.stable_prefix
    assert (
        "最新明確的對話決定與現場共識 ＞ 即時天氣與物理現實 ＞ 原訂今日行程 ＞ 較舊記憶或故事節拍"
        in parts.stable_prefix
    )
    assert "假設與玩笑區分" in parts.stable_prefix
    assert "最新明確的對話決定與現場共識" not in parts.volatile_turn
    assert "假設與玩笑區分" not in parts.volatile_turn
    assert "唯一真實來源" not in parts.combined
    assert "依上方『事實衝突優先序』以現場對話與現實為準" in parts.volatile_turn


def test_b2_yielding_ongoing_interaction_preserves_conversation_framing() -> None:
    character = _character()
    conversation = Conversation.start(character_id=character.id)
    now = datetime(2026, 12, 13, 14, 0, tzinfo=timezone.utc)
    activity = ScheduleActivity.create(
        start_at=datetime(2026, 12, 13, 13, 30, tzinfo=timezone.utc),
        end_at=datetime(2026, 12, 13, 16, 0, tzinfo=timezone.utc),
        description="準備晚餐",
        category="daily",
    )
    ongoing = OngoingInteraction(
        last_exchange_at=datetime(2026, 12, 13, 13, 55, tzinfo=timezone.utc),
        minutes_since=5,
        streak_started_at=datetime(2026, 12, 13, 13, 10, tzinfo=timezone.utc),
        activity_started_during_streak=True,
        activity_at_streak_start=None,
    )

    parts = DefaultPromptContextBuilder().build_parts(
        character=character,
        conversation=conversation,
        recent_messages=[],
        memories=[],
        pending_state=character.state,
        latest_user_message="好呀",
        now=now,
        today_local=now.date(),
        current_activity=activity,
        upcoming_activities=[],
        ongoing_interaction=ongoing,
    )

    assert "角色今日行程（以下是你今天的計畫；你此刻的實際處境見下方『互動狀態』）：" in parts.volatile_turn
    assert "事實衝突優先序" in parts.stable_prefix
