"""Unit tests for I-45 Phase H (H1–H4): positive-first anti-mirroring."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import Message, MessageRole
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.infrastructure.diversity.reply_evidence import (
    _user_mirroring_evidence_lines,
    build_reply_diversity_evidence,
)
from kokoro_link.infrastructure.prompt.character_identity import (
    render_character_voice_anchor_lines,
)
from kokoro_link.infrastructure.prompt.prose_naturalness import (
    FICTION_PROSE_COMPACT_LINES,
    FICTION_PROSE_LINES,
    FICTION_PROSE_NSFW_COMPACT_LINES,
    FICTION_PROSE_NSFW_LINES,
    PROSE_NATURALNESS_LINES,
    SHARED_PROSE_CORE_LINES,
)
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _render_character_voice_anchor_block,
)

_NOW = datetime(2026, 12, 27, 14, 0, tzinfo=timezone.utc)


def _user(text: str) -> Message:
    return Message(role=MessageRole.USER, content=text, created_at=_NOW)


def _assistant(text: str) -> Message:
    return Message(role=MessageRole.ASSISTANT, content=text, created_at=_NOW)


def _sample_char() -> Character:
    return Character.create(
        name="Aria",
        summary="Test",
        personality=["冷靜", "嘴硬心軟"],
        interests=[],
        boundaries=[],
        state=CharacterState(emotion="neutral", affection=60, trust=60, fatigue=10, energy=80),
        speaking_style="短句直說，偶爾反虧。",
    )


def test_h1_voice_anchor_anti_mirroring_scoped_to_chat_only() -> None:
    char = _sample_char()
    proactive_lines = render_character_voice_anchor_lines(char)
    assert len(proactive_lines) == 2
    assert "回音" not in "\n".join(proactive_lines)

    chat_lines = _render_character_voice_anchor_block(char)
    assert len(chat_lines) == 3
    assert "維持原本的篇幅與熱度" in chat_lines[2]
    assert "emoji" in chat_lines[2]

    blank = Character.create(
        name="Blank",
        summary="Test",
        personality=[],
        interests=[],
        boundaries=[],
        state=CharacterState(emotion="neutral", affection=50, trust=50, fatigue=10, energy=80),
        speaking_style="",
    )
    assert _render_character_voice_anchor_block(blank) == []


def test_h1_footer_style_and_h2_prose_rule_5_are_positive_first_and_chat_only() -> None:
    footer_style = Path(
        "src/kokoro_link/data/prompts/chat/instructions_footer_style.txt",
    ).read_text(encoding="utf-8")
    assert "維持原本熱度與篇幅" in footer_style
    assert "換主詞對稱句構" in footer_style
    assert "同款 emoji" in footer_style

    rule5 = PROSE_NATURALNESS_LINES[-1]
    assert "維持原本的熱度與篇幅" in rule5
    assert "換主詞式對稱句構複讀" in rule5
    assert "emoji" in rule5

    for lines in (
        SHARED_PROSE_CORE_LINES,
        FICTION_PROSE_LINES,
        FICTION_PROSE_COMPACT_LINES,
        FICTION_PROSE_NSFW_LINES,
        FICTION_PROSE_NSFW_COMPACT_LINES,
    ):
        text = "\n".join(lines)
        assert "換主詞式對稱句構複讀" not in text
        assert "笑死" not in text


def test_h3_detects_repeated_laughter_opener_and_swapped_skeleton() -> None:
    messages = [
        _user("哈哈哈，你這樣講我差點笑出來了啦"),
        _assistant("哈哈哈，我這樣講還不是為了逗你開心"),
        _user("笑死，你這樣真的太會耍賴了吧"),
        _assistant("笑死，我這樣哪算耍賴，明明是實話"),
    ]
    notes = _user_mirroring_evidence_lines(messages)
    assert len(notes) == 1
    assert "開場詞或句式骨架" in notes[0]
    assert "維持原本熱度與篇幅" in notes[0]


def test_h3_detects_repeated_emoji_mirroring_only_at_two_or_more_turns() -> None:
    one_hit = [
        _user("今天加班好累喔，終於回家躺平了😂"),
        _assistant("辛苦了，快去洗個熱水澡好好休息一下😂"),
        _user("晚上想點麻辣燙來犒賞自己一下"),
        _assistant("點吧，別忘了加點蔬菜，不然明天胃會抗議。"),
    ]
    assert _user_mirroring_evidence_lines(one_hit) == ()

    two_hits = [
        _user("今天加班好累喔，終於回家躺平了😂"),
        _assistant("辛苦了，快去洗個熱水澡好好休息😂"),
        _user("結果外送員還不小心迷路繞了兩圈🤣"),
        _assistant("他也太可愛了吧，看來你的宵夜要多吹一下冷氣🤣"),
    ]
    notes = _user_mirroring_evidence_lines(two_hits)
    assert len(notes) == 1
    assert "同款 emoji" in notes[0]
    assert "維持原本對話熱度" in notes[0]


def test_h3_skips_short_user_turns_and_normal_on_topic_replies() -> None:
    short_turns = [
        _user("早安啊"),
        _assistant("早安啊，今天睡得好嗎"),
        _user("好喔啦"),
        _assistant("好喔啦，那你先忙"),
    ]
    assert _user_mirroring_evidence_lines(short_turns) == ()

    normal_turns = [
        _user("剛剛煮了一鍋番茄燉牛肉，整個廚房都超香的"),
        _assistant("聽起來就很下飯，你有放月桂葉嗎？下次也想看成品。"),
        _user("有放耶，不過我覺得湯汁好像收得有點太乾了"),
        _assistant("微稠拌飯反而剛好，或者加一點熱水再小火滾五分鐘就救回來了。"),
    ]
    assert _user_mirroring_evidence_lines(normal_turns) == ()


def test_h3_strips_leading_stage_actions_before_comparing() -> None:
    messages = [
        _user("哈哈哈，你這樣講根本是在偷偷誇我吧"),
        _assistant("*挑眉笑了一聲* 哈哈哈，我這樣講明明只是照實說而已"),
        _user("哈哈，你這樣真的太會順著毛摸了"),
        _assistant("*往後一靠* 哈哈，我這樣哪有順著毛摸，是剛好說到重點"),
    ]
    notes = _user_mirroring_evidence_lines(messages)
    assert len(notes) == 1
    assert "開場詞或句式骨架" in notes[0]


@pytest.mark.asyncio
async def test_h3_integrated_into_build_reply_diversity_evidence() -> None:
    evidence = await build_reply_diversity_evidence(
        recent_messages=[
            _user("哈哈哈，你這樣講真的太誇張了吧😂"),
            _assistant("哈哈哈，我這樣講一點都不誇張啦😂"),
            _user("笑死，你這樣根本就在敷衍我嘛🤣"),
            _assistant("笑死，我這樣哪有敷衍你啊🤣"),
        ],
        embedder=None,
    )
    joined = "\n".join(evidence.cadence_evidence_lines)
    assert "開場詞或句式骨架" in joined
    assert "同款 emoji" in joined


def test_h4_self_repetition_extractor_has_mirroring_rule_and_guardrails() -> None:
    text = Path(
        "src/kokoro_link/data/prompts/self_repetition/extractor.txt",
    ).read_text(encoding="utf-8")
    assert "4. 鏡像覆誦與模仿對方說話模式" in text
    assert "禁止封殺任何話題" in text
    assert "禁止全面禁用表情符號" in text
