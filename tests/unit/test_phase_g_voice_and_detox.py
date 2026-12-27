"""Unit tests for I-45 Phase G (G1–G4): phrase habit anti-pollution, voice anchor,
state_tone neutrality, chat-only prose naturalness rule 5, and persona disclaimer stripping.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from kokoro_link.application.services.operator_persona_service import (
    OperatorPersonaService,
    _clean_persona_value_for_prompt,
)
from kokoro_link.bootstrap.settings import PersonaSettings
from kokoro_link.contracts.proactive import ProactiveContext
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.domain.entities.conversation import MessageContentMode
from kokoro_link.domain.entities.operator_persona import OperatorPersona
from kokoro_link.domain.value_objects.profile_field import EvidenceRef, ProfileField
from kokoro_link.infrastructure.behavior.llm_phrase_habit_extractor import (
    _build_prompt,
    is_filtered_phrase_habit,
)
from kokoro_link.infrastructure.proactive.llm_decider import (
    _build_prompt as build_proactive_prompt,
)
from kokoro_link.infrastructure.prompt.prose_naturalness import (
    FICTION_PROSE_COMPACT_LINES,
    FICTION_PROSE_LINES,
    PROSE_NATURALNESS_LINES,
    SHARED_PROSE_CORE_LINES,
)
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _render_character_voice_anchor_block,
)
from kokoro_link.infrastructure.prompt.sections.order import (
    PREFIX_BOUNDARY_SECTION,
    SECTION_ORDER,
)
from kokoro_link.infrastructure.prompt.state_tone import (
    affection_tone,
    energy_tone,
)


# ---- G1: phrase_habit 5-category filter & extractor prompt -----------------


@pytest.mark.parametrize(
    "habit",
    [
        # 1. Address variants
        "常以『小名』稱呼對方",
        "常叫對方「姐」",
        "會暱稱對方為「這顆桃子」",
        # 2. Single, compound, listed filler particles / interjections / transitions
        "句尾常加『啦』或『了啦』",
        "句尾常加『啦』或『欸』",
        "常用「吧」收尾，如「好吧」",
        "開口常用『嗯……』",
        "開場常用「嗯，」",
        "常用「不過」轉折",
        "句尾會加「欸」",
        # 3. AI formula / cliché patterns
        "常用「不是……是……」句式",
        "常用『不準』『不准跑』叮囑對方",
        "被誇時常接『妳這樣誇，我會……』",
        "常用『好不好？』收尾",
        "常說「先收下」",
        "常說「我收下了」",
        # 4. Physical action descriptions & pure emoji habits
        "動作描寫常把下巴抵在對方頭頂",
        "被哄開心時常說『嘴角收不回來／下不來』",
        "常用😗表達親吻",
        # 5. Generic relationship-role self-titles
        "常以「男朋友」自稱",
        "自稱「老公」",
    ],
)
def test_g1_filters_polluting_phrase_habits(habit: str) -> None:
    assert is_filtered_phrase_habit(habit) is True


@pytest.mark.parametrize(
    "habit",
    [
        "猶豫時會先說『等我想一下』",
        "得意時偶爾補一句『就這樣』",
        "自稱「小Jc」",
        "邀對方上線時常說「來抓我」",
    ],
)
def test_g1_preserves_distinct_character_catchphrases(habit: str) -> None:
    assert is_filtered_phrase_habit(habit) is False


def test_g1_extractor_prompt_demands_restraint_and_drops_action_quirks() -> None:
    prompt = _build_prompt(character_name="測試角", recent_lines=["你好", "晚安"])
    assert "動作小癖好" not in prompt
    assert "寧缺勿濫" in prompt
    assert "空陣列" in prompt


# ---- G2: volatile voice anchor & neutral state_tone ------------------------


def test_g2_character_voice_anchor_position_is_volatile_before_footer() -> None:
    order = list(SECTION_ORDER)
    assert order.index(PREFIX_BOUNDARY_SECTION) < order.index("character_voice_anchor")
    assert order.index("latest_user_message") < order.index("character_voice_anchor")
    assert order.index("character_voice_anchor") < order.index("instructions_footer")


def test_g2_character_voice_anchor_renders_two_lines_or_empty() -> None:
    char = Character.create(
        name="Aria",
        summary="Test",
        personality=["冷靜", "寡言", "嘴硬心軟"],
        interests=[],
        boundaries=[],
        state=CharacterState(emotion="neutral", affection=50, trust=50, fatigue=10, energy=80),
        speaking_style="短句直說，少用感嘆號與可愛語助詞。",
    )
    lines = _render_character_voice_anchor_block(char)
    assert len(lines) == 3
    assert "角色本色" in lines[0]
    assert "冷靜、寡言、嘴硬心軟" in lines[1]
    assert "短句直說" in lines[1]
    assert "維持原本的篇幅與熱度" in lines[2]

    empty_char = Character.create(
        name="Blank",
        summary="Test",
        personality=[],
        interests=[],
        boundaries=[],
        state=CharacterState(emotion="neutral", affection=50, trust=50, fatigue=10, energy=80),
        speaking_style="",
    )
    assert _render_character_voice_anchor_block(empty_char) == []


def test_g2_high_state_tones_are_character_neutral() -> None:
    aff = affection_tone(80)
    eng = energy_tone(70)
    assert "主動撒嬌" not in aff
    assert "活潑" not in eng
    assert "性格" in aff
    assert "性格" in eng


# ---- G3: chat/proactive-only prose naturalness rule 5 ----------------------


def test_g3_prose_naturalness_rule_5_is_chat_only() -> None:
    assert len(PROSE_NATURALNESS_LINES) == 2 + len(SHARED_PROSE_CORE_LINES) + 1
    rule5 = PROSE_NATURALNESS_LINES[-1]
    assert rule5.startswith("  5.")
    assert "卻像／彷彿" in rule5
    assert "你會不會" in rule5
    assert "廣告文案" in rule5
    assert "百科定義" in rule5
    assert "emoji" in rule5

    fiction_text = "\n".join(FICTION_PROSE_LINES)
    compact_text = "\n".join(FICTION_PROSE_COMPACT_LINES)
    shared_text = "\n".join(SHARED_PROSE_CORE_LINES)
    for needle in ("廣告文案", "百科定義", "免得亂猜", "卻像／彷彿", "你會不會"):
        assert needle not in fiction_text
        assert needle not in compact_text
        assert needle not in shared_text


def test_g2_proactive_prompt_includes_tail_voice_anchor_before_instructions() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    char = Character.create(
        name="Aria",
        summary="Test",
        personality=["冷靜", "寡言"],
        interests=[],
        boundaries=[],
        state=CharacterState(emotion="neutral", affection=50, trust=50, fatigue=10, energy=80),
        speaking_style="短句直說，不用文青反差比喻。",
    )
    ctx = ProactiveContext(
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
    prompt = build_proactive_prompt(ctx)
    anchor_pos = prompt.index("回應前對齊角色本色")
    assert "冷靜、寡言" in prompt[anchor_pos:]
    assert "短句直說，不用文青反差比喻。" in prompt[anchor_pos:]
    assert "卻像／彷彿" in prompt
    assert prompt.index("卻像／彷彿") < anchor_pos

    blank_char = Character.create(
        name="Blank",
        summary="Test",
        personality=[],
        interests=[],
        boundaries=[],
        state=CharacterState(emotion="neutral", affection=50, trust=50, fatigue=10, energy=80),
        speaking_style="",
    )
    blank_prompt = build_proactive_prompt(
        ProactiveContext(
            character=blank_char,
            trigger=ProactiveTrigger.TICK,
            now=now,
            current_activity=None,
            upcoming_activities=[],
            schedule=None,
            idle_minutes=30.0,
            sent_today=0,
            last_proactive_at=None,
        ),
    )
    assert "回應前對齊角色本色" not in blank_prompt


# ---- G4: persona disclaimer stripping & prompt templates -------------------


def test_g4_cleans_persona_disclaimer_clauses_without_losing_core_facts() -> None:
    assert (
        _clean_persona_value_for_prompt("想學烘焙。僅記錄當次預計行程，不確認已成行或推定固定作息")
        == "想學烘焙"
    )
    assert (
        _clean_persona_value_for_prompt("喜歡買手工香氛；這是當次設想，不推定固定購買習慣")
        == "喜歡買手工香氛"
    )
    assert (
        _clean_persona_value_for_prompt(
            "自述以前沒聽過量子電腦，近期看到很多人討論，記錄為當次對知識跟不上話題的擔憂。不推定持續焦慮",
        )
        == "自述以前沒聽過量子電腦，近期看到很多人討論"
    )
    assert (
        _clean_persona_value_for_prompt("住處附近有公園（僅確認當次描述，不推定實際距離）")
        == "住處附近有公園"
    )
    # Fallback to original trimmed value if stripping would leave nothing.
    only_disclaimer = "僅記錄當次設想，不推定固定習慣"
    assert _clean_persona_value_for_prompt(only_disclaimer) == only_disclaimer


def test_g4_render_for_prompt_strips_disclaimers_without_mutating_field() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    raw_value = "晚間常喝無糖茶。僅記錄當次情境，不推定固定作息"
    fld = ProfileField(
        character_id="c1",
        field_key="diet",
        layer=2,
        value=raw_value,
        confidence=0.9,
        evidence_refs=(
            EvidenceRef(
                turn_id="t1",
                conversation_id="conv1",
                quote="我晚上都喝無糖茶",
                extracted_at=now,
            ),
        ),
        last_updated=now,
        update_count=1,
        source="extraction",
        content_mode=MessageContentMode.NORMAL,
    )
    persona = OperatorPersona(
        character_id="c1",
        operator_id="op1",
        layer2_life={"diet": fld},
    )
    service = OperatorPersonaService(
        repository=None,  # type: ignore[arg-type]
        strength_calculator=None,  # type: ignore[arg-type]
        settings=PersonaSettings(),
    )
    lines = service.render_for_prompt(persona)
    joined = "\n".join(lines)
    assert "晚間常喝無糖茶" in joined
    assert "不推定" not in joined
    assert fld.value == raw_value


def test_g4_prompt_templates_include_concise_and_plain_action_rules() -> None:
    extractor = Path("src/kokoro_link/data/prompts/persona/extractor.txt").read_text(encoding="utf-8")
    consolidator = Path("src/kokoro_link/data/prompts/persona/consolidator.txt").read_text(encoding="utf-8")
    planner = Path("src/kokoro_link/data/prompts/schedule/planner.txt").read_text(encoding="utf-8")
    assert "15–40 字" in extractor
    assert "免責" in extractor
    assert "15–40 字" in consolidator
    assert "免責" in consolidator
    assert "交付期限" in planner
    assert "平實的日常具體動作" in planner
