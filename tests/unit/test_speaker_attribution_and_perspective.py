"""Unit tests for speaker attribution and perspective alignment (F-36)."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from kokoro_link.application.services.chat_service import (
    ChatService,
    _digest_emotion_lines,
    _format_attributed_evidence_quote,
    _resolve_operator_speaker_label,
)
from kokoro_link.contracts.post_turn import EmotionEventCandidate, StateSuggestion
from kokoro_link.contracts.prompt_material_digest import PromptMaterialDigestContext
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.character_operator_relationship_seed import (
    CharacterOperatorRelationshipSeed,
)
from kokoro_link.domain.entities.conversation import Conversation, Message, MessageRole
from kokoro_link.domain.entities.emotion_event import (
    CAUSE_IDLE_DRIFT,
    CAUSE_PROACTIVE_ATTEMPT,
    CAUSE_REST_RECOVERY,
    CAUSE_TURN,
    EmotionEvent,
    is_prompt_visible_emotion_event,
)
from kokoro_link.domain.entities.operator_profile import OperatorProfile
from kokoro_link.domain.entities.relationship_evolution_state import (
    RelationshipEvolutionState,
)
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.presence_frame import PresenceFrame
from kokoro_link.infrastructure.llm.fake import FakeChatModel
from kokoro_link.infrastructure.post_turn.llm_processor import _parse_emotion_events
from kokoro_link.infrastructure.prompt.default import DefaultPromptContextBuilder
from kokoro_link.infrastructure.prompt.initial_relationship import (
    render_initial_relationship_seed_lines,
    render_relationship_context_lines,
)
from kokoro_link.infrastructure.prompt.llm_material_digester import (
    _build_prompt as build_digest_prompt,
)
from kokoro_link.infrastructure.prompt.player_persona_note_lines import (
    render_player_persona_note_lines,
)
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _STAGE_PRESENCE_GUIDANCE,
    _STAGE_PRESENCE_PRIVATE_SLOT_INDEX,
    _render_presence_frame_block,
)
from kokoro_link.infrastructure.prompt.sections.state import (
    _render_emotion_events_block,
)
from kokoro_link.infrastructure.prompt.sections.text import LATEST_USER_MESSAGE_MARKER


def _make_character(name: str = "Jc") -> Character:
    return Character(
        id="char-1",
        user_id="default",
        name=name,
        summary="21歲工程師",
        appearance="黑髮",
        personality=["害羞內向"],
        interests=["寫程式"],
        speaking_style="簡潔直白",
        boundaries=[],
        state=CharacterState(emotion="平靜", affection=80, trust=80, energy=80, fatigue=10),
    )


def _make_operator(display_name: str = "桃桃") -> OperatorProfile:
    return OperatorProfile(
        id="default",
        display_name=display_name,
        aliases=(),
        pronouns="她",
        primary_language="zh-TW",
    )


def test_parse_emotion_events_parses_and_normalizes_speaker() -> None:
    parsed = _parse_emotion_events([
        {"emotion_label": "被理解", "evidence_quote": "想留點空間給你", "speaker": "operator"},
        {"emotion_label": "開心", "evidence_quote": "我很想你", "speaker": "character"},
        {"emotion_label": "開心", "evidence_quote": "別走", "speaker": " USER "},
        {"emotion_label": "害羞", "evidence_quote": "耳朵紅了", "speaker": "assistant"},
        {"emotion_label": "平靜", "evidence_quote": "好喔", "speaker": "unknown"},
    ])
    assert [e.speaker for e in parsed] == [
        "operator",
        "character",
        "operator",
        "character",
        None,
    ]
    omitted = _parse_emotion_events([{"emotion_label": "平靜", "evidence_quote": "嗯"}])
    assert omitted[0].speaker is None


def test_format_attributed_evidence_quote_explicit_fallback_and_idempotent() -> None:
    # Explicit operator
    assert (
        _format_attributed_evidence_quote(
            "布丁是我烤給你的",
            speaker="operator",
            user_text="布丁是我烤給你的",
            assistant_text="好，我乖乖吃",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "桃桃說：「布丁是我烤給你的」"
    )
    # Explicit character
    assert (
        _format_attributed_evidence_quote(
            "我很想黏著妳",
            speaker="character",
            user_text="你想我黏你嗎",
            assistant_text="我很想黏著妳",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "Jc說：「我很想黏著妳」"
    )
    # Fallback via unique substring when speaker is None
    assert (
        _format_attributed_evidence_quote(
            "讓你有點私人的放空空間",
            speaker=None,
            user_text="最近是不是不黏你，讓你有點私人的放空空間比較好",
            assistant_text="別把我推遠",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "桃桃說：「讓你有點私人的放空空間」"
    )
    assert (
        _format_attributed_evidence_quote(
            "別把我推遠",
            speaker=None,
            user_text="最近是不是不黏你",
            assistant_text="別把我推遠",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "Jc說：「別把我推遠」"
    )
    # Ambiguous (in both) or absent -> leave naked
    assert (
        _format_attributed_evidence_quote(
            "好",
            speaker=None,
            user_text="好",
            assistant_text="好",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "好"
    )
    assert (
        _format_attributed_evidence_quote(
            "不在原文裡",
            speaker=None,
            user_text="甲",
            assistant_text="乙",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "不在原文裡"
    )
    # Idempotent: already prefixed quotes are never double-prefixed
    already = "桃桃說：「布丁是我烤給你的」"
    assert (
        _format_attributed_evidence_quote(
            already,
            speaker="operator",
            user_text="布丁是我烤給你的",
            assistant_text="好",
            operator_label="桃桃",
            character_name="Jc",
        )
        == already
    )
    assert (
        _format_attributed_evidence_quote(
            "使用者說：「嗯」",
            speaker="character",
            user_text="",
            assistant_text="",
            operator_label="桃桃",
            character_name="Jc",
        )
        == "使用者說：「嗯」"
    )


def test_resolve_operator_speaker_label_prefers_resolved_then_display_name() -> None:
    op = _make_operator("桃桃")
    assert _resolve_operator_speaker_label(op, None) == "桃桃"
    resolved = SimpleNamespace(primary="桃子", is_fallback=False)
    assert _resolve_operator_speaker_label(op, resolved) == "桃子"
    fallback = SimpleNamespace(primary="某名", is_fallback=True)
    assert _resolve_operator_speaker_label(op, fallback) == "桃桃"
    assert _resolve_operator_speaker_label(None, None) == "使用者"


@pytest.mark.asyncio
async def test_record_emotion_event_from_state_suggestion_prefixes_character_name() -> None:
    repo = AsyncMock()
    service = ChatService.__new__(ChatService)
    service._emotion_event_repository = repo
    character = _make_character("Jc")
    operator = _make_operator("桃桃")
    suggestion = StateSuggestion(emotion="開心", affection_delta=2)

    await service._record_emotion_event_from_state_suggestion(
        character=character,
        cause_ref_id="turn-1",
        operator=operator,
        suggestion=suggestion,
        assistant_text="我剛剛一直等妳回來。",
    )
    repo.add.assert_awaited_once()
    saved: EmotionEvent = repo.add.call_args.args[0]
    assert saved.evidence_quote == "Jc說：「我剛剛一直等妳回來。」"


@pytest.mark.asyncio
async def test_record_emotion_event_candidates_attributes_speaker() -> None:
    repo = AsyncMock()
    service = ChatService.__new__(ChatService)
    service._emotion_event_repository = repo
    character = _make_character("Jc")
    operator = _make_operator("桃桃")
    candidates = [
        EmotionEventCandidate(emotion_label="被理解", evidence_quote="想留點空間給你", speaker="operator"),
        EmotionEventCandidate(emotion_label="開心", evidence_quote="我很喜歡妳靠過來", speaker=None),
    ]

    await service._record_emotion_event_candidates(
        character=character,
        cause_ref_id="turn-2",
        operator=operator,
        candidates=candidates,
        user_text="最近想留點空間給你",
        assistant_text="我很喜歡妳靠過來",
        operator_label="桃桃",
    )
    repo.add_many.assert_awaited_once()
    saved = repo.add_many.call_args.args[0]
    assert saved[0].evidence_quote == "桃桃說：「想留點空間給你」"
    assert saved[1].evidence_quote == "Jc說：「我很喜歡妳靠過來」"


def test_proactive_telemetry_events_are_filtered_from_digest_and_raw_block() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    blocked = EmotionEvent.new(
        character_id="char-1",
        operator_id="default",
        cause_ref_kind=CAUSE_PROACTIVE_ATTEMPT,
        emotion_label="proactive:gate_blocked",
        evidence_quote="trigger=tick | reason=daily limit",
        intensity=0.8,
        now=now,
    )
    skipped = EmotionEvent.new(
        character_id="char-1",
        operator_id="default",
        cause_ref_kind=CAUSE_PROACTIVE_ATTEMPT,
        emotion_label="proactive:skipped",
        evidence_quote="trigger=tick | reason=busy",
        intensity=0.5,
        now=now,
    )
    turn_evt = EmotionEvent.new(
        character_id="char-1",
        operator_id="default",
        cause_ref_kind=CAUSE_TURN,
        emotion_label="被理解",
        evidence_quote="桃桃說：「想留點空間給你」",
        intensity=0.7,
        now=now,
    )
    idle_evt = EmotionEvent.new(
        character_id="char-1",
        operator_id="default",
        cause_ref_kind=CAUSE_IDLE_DRIFT,
        emotion_label="有點想念",
        evidence_quote="",
        intensity=0.4,
        now=now,
    )
    rest_evt = EmotionEvent.new(
        character_id="char-1",
        operator_id="default",
        cause_ref_kind=CAUSE_REST_RECOVERY,
        emotion_label="平靜",
        evidence_quote="",
        intensity=0.3,
        now=now,
    )

    assert not is_prompt_visible_emotion_event(blocked)
    assert not is_prompt_visible_emotion_event(skipped)
    assert is_prompt_visible_emotion_event(turn_evt)
    assert is_prompt_visible_emotion_event(idle_evt)
    assert is_prompt_visible_emotion_event(rest_evt)

    # Put 8 blocked events in front to ensure filtering runs BEFORE [:8] slicing.
    digest_lines = _digest_emotion_lines([blocked] * 8 + [turn_evt, idle_evt, rest_evt])
    joined = "\n".join(digest_lines)
    assert "proactive:gate_blocked" not in joined
    assert "桃桃說：「想留點空間給你」" in joined
    assert "有點想念" in joined
    assert "平靜" in joined

    raw_block = "\n".join(_render_emotion_events_block(events=[blocked, skipped, turn_evt], now=now))
    assert "proactive:gate_blocked" not in raw_block
    assert "proactive:skipped" not in raw_block
    assert "桃桃說：「想留點空間給你」" in raw_block


def test_material_digest_prompt_includes_names_and_anti_inversion_rules() -> None:
    ctx = PromptMaterialDigestContext(
        character_id="char-1",
        operator_id="default",
        emotion_events=("2026-12-20 20:46 | turn | 被理解 | 桃桃說：「想留點空間給你」",),
        source_language="zh-TW",
        character_name="Jc",
        operator_name="桃桃",
    )
    prompt = build_digest_prompt(ctx)
    assert "角色名稱：Jc" in prompt
    assert "對方（使用者）名稱：桃桃" in prompt
    assert "絕對不可把 桃桃 的發言、提議、感受或糾正改寫成 Jc 說的或做的" in prompt
    assert "皆指 Jc 本人" in prompt


def test_perspective_guards_on_relationship_and_player_persona_note() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    seed = CharacterOperatorRelationshipSeed(
        character_id="char-1",
        operator_id="default",
        relationship_label="網友",
        known_context="他是遊戲大神，你是菜鳥",
        user_profile_notes="他比你小，實際上你大7歲",
        confirmed_by_user=True,
        created_at=now,
        updated_at=now,
    )
    state = RelationshipEvolutionState(
        character_id="char-1",
        operator_id="default",
        current_relationship_label="戀人",
        current_tone_distance="親密",
        current_familiarity_boundary="尊重彼此",
        current_living_arrangement="分開住",
        evolution_summary="從網友變成戀人",
        evidence_note="",
        source="auto_dream",
        manual_lock=False,
        version=1,
        last_evaluated_at=now,
        last_updated_at=now,
        created_at=now,
    )

    evolved_lines = "\n".join(render_relationship_context_lines(seed, state))
    assert evolved_lines.count("視角提醒：以下文字由玩家撰寫") == 2

    seed_only_lines = "\n".join(render_initial_relationship_seed_lines(seed))
    assert seed_only_lines.count("視角提醒：以下文字由玩家撰寫") == 1

    note_lines = "\n".join(render_player_persona_note_lines("我是桃桃，比你大7歲"))
    assert "「我」＝玩家、「你」＝你這個角色" in note_lines


def test_stage_presence_guidance_keeps_private_slot_index_and_adds_second_person_rule() -> None:
    assert "洗澡" in _STAGE_PRESENCE_GUIDANCE[_STAGE_PRESENCE_PRIVATE_SLOT_INDEX]
    assert len(_STAGE_PRESENCE_GUIDANCE) >= 5
    assert "*你靠在他懷裡*" in _STAGE_PRESENCE_GUIDANCE[4]

    normal = "\n".join(_render_presence_frame_block(PresenceFrame.web_stage(), schedule_yields=False))
    assert "洗澡" in normal
    assert "*你靠在他懷裡*" in normal

    yielded = "\n".join(_render_presence_frame_block(PresenceFrame.web_stage(), schedule_yields=True))
    assert "洗澡" not in yielded
    assert "*你靠在他懷裡*" in yielded


@pytest.mark.asyncio
async def test_real_name_dialogue_labels_and_fake_model_marker_compatibility() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    builder = DefaultPromptContextBuilder()
    character = _make_character("Jc")
    operator = _make_operator("桃桃")
    conv = Conversation(id="conv-1", character_id="char-1", source="telegram_stage")
    recent = [
        Message(role=MessageRole.USER, content="早安", created_at=now),
        Message(role=MessageRole.ASSISTANT, content="早啊", created_at=now),
    ]

    prompt_named = builder.build(
        character=character,
        conversation=conv,
        recent_messages=recent,
        memories=[],
        pending_state=character.state,
        latest_user_message="想留點私人空間給你",
        operator=operator,
        now=now,
        presence_frame=PresenceFrame.web_stage(),
    )
    assert "近期對話（說話者對照：桃桃＝對方／使用者；Jc（你）＝角色本人）：" in prompt_named
    assert "桃桃：早安" in prompt_named
    assert "Jc（你）：早啊" in prompt_named
    assert f"以下為「桃桃」剛傳給「Jc（你）」的最新訊息：\n{LATEST_USER_MESSAGE_MARKER}想留點私人空間給你" in prompt_named

    fake_reply = await FakeChatModel(provider_id="fake").generate(prompt_named)
    assert "想留點私人空間給你" in fake_reply

    # Anonymous / default placeholder name -> byte-identical legacy fallback
    anon_op = _make_operator("操作者")
    prompt_anon = builder.build(
        character=character,
        conversation=conv,
        recent_messages=recent,
        memories=[],
        pending_state=character.state,
        latest_user_message="你好",
        operator=anon_op,
        now=now,
        presence_frame=PresenceFrame.web_stage(),
    )
    assert "\n近期對話：\n" in prompt_anon
    assert "使用者：早安" in prompt_anon
    assert "角色：早啊" in prompt_anon
    assert "以下為「" not in prompt_anon
