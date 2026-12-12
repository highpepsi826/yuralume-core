"""Regression tests pinning I-37 Phase A prompt cleanup & deduplication."""

from __future__ import annotations

import inspect

import pytest

from kokoro_link.application.services.nsfw_mode import (
    CONTENT_MODE_NORMAL,
    CONTENT_MODE_NSFW,
)
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.prompt.sections.context import PromptSectionContext
from kokoro_link.infrastructure.prompt.sections.order import SECTION_ORDER
from kokoro_link.infrastructure.prompt.sections.schedule import (
    _render_schedule_block,
)
from kokoro_link.infrastructure.prompts.registry import prompt_template_catalog
from tests.unit.prompt_golden import factories as F


def _build_minimal(**overrides: object) -> str:
    character = F.minimal_character()
    kwargs: dict[str, object] = {
        "character": character,
        "conversation": F.conversation(character),
        "recent_messages": [],
        "memories": [],
        "pending_state": character.state,
        "latest_user_message": "嗨",
    }
    kwargs.update(overrides)
    return DefaultPromptContextBuilder().build(**kwargs)  # type: ignore[arg-type]


def test_honesty_discipline_removed_and_image_rule_appears_once() -> None:
    assert "honesty_discipline" not in SECTION_ORDER
    prompt = _build_minimal()
    assert prompt.count("圖片交付界線只適用於透過產品傳給玩家的真實圖片附件") == 1


def test_broken_directional_references_and_duplicate_footer_are_gone() -> None:
    prompt = _build_minimal()
    assert "上面的「過去事件」「關係筆記」" not in prompt
    assert "上方記憶顯示剛發生嚴重創傷" not in prompt
    assert "下方格式範例" not in prompt
    assert "另外兩條紀律：" not in prompt
    assert "「長期記憶（過去事件／關係筆記）」段落" in prompt
    assert "「長期記憶」段落顯示剛發生嚴重創傷" in prompt
    assert "前述格式範例" in prompt
    assert "**不准跳出戲框**" in prompt


def test_schedule_less_turn_omits_upcoming_days_boilerplate() -> None:
    prompt = _build_minimal()
    assert "4 天以後" not in prompt

    prompt_with_schedule = _build_minimal(
        current_activity=F.current_activity(),
        now=F.NOW,
        today_local=F.TODAY,
    )
    assert "4 天以後" in prompt_with_schedule


@pytest.mark.parametrize(
    ("mode", "profile"),
    [
        (CONTENT_MODE_NORMAL, None),
        (CONTENT_MODE_NORMAL, F.affectionate_conflict_register_profile()),
        (CONTENT_MODE_NSFW, None),
    ],
)
def test_state_numbers_render_once_across_modes(
    mode: str,
    profile: object | None,
) -> None:
    prompt = _build_minimal(
        content_mode=mode,
        turn_register_profile=profile,
    )
    assert prompt.count("- 情緒：neutral") == 1
    assert prompt.count("好感度 50/100") == 1
    assert prompt.count("信任度 50/100") == 1
    assert prompt.count("疲勞度 0/100") == 1
    assert prompt.count("精力 100/100") == 1
    assert "- 好感度：50/100" not in prompt
    assert "- 信任度：50/100" not in prompt


def test_turn_register_profile_slot_is_unique_and_suppress_location_removed() -> None:
    assert "turn_register_profile" not in PromptSectionContext.__dataclass_fields__
    sig = inspect.signature(_render_schedule_block)
    assert "suppress_location" not in sig.parameters


def test_instructions_footer_preserves_template_variables() -> None:
    catalog = prompt_template_catalog()
    footer = catalog["chat/instructions_footer"]
    assert footer.variables == ("response_format_instruction", "style_instruction")
    style = catalog["chat/instructions_footer_style"]
    assert style.player_editable is True
    assert style.variables == ()
