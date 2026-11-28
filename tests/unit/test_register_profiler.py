from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from dataclasses import replace

import pytest

from kokoro_link.contracts.register_profile import (
    RegisterProfile,
    RegisterProfileContext,
    normalise_relationship_mode,
    normalise_relationship_mode_confidence,
)
from kokoro_link.infrastructure.register.llm_register_profiler import (
    LLMRegisterProfiler,
    _build_prompt,
)
from kokoro_link.infrastructure.register.null_register_profiler import (
    NullRegisterProfiler,
)


class _Model:
    provider_id = "unit-provider"
    supports_vision = False

    def __init__(self, response: str | Exception) -> None:
        self.response = response

    async def generate(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
    ) -> str:
        del prompt, image_urls, model
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    async def generate_stream(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
    ) -> AsyncIterator[str]:
        del prompt, image_urls, model
        if False:
            yield ""

    async def list_models(self) -> list[str]:
        return []


def _context() -> RegisterProfileContext:
    return RegisterProfileContext(
        character_id="c1",
        operator_id="u1",
        latest_user_message="今天只是想隨便聊聊午餐",
        recent_dialogue_summary="最近都在聊日常和工作。",
        relationship_context=("互動還很少。",),
        content_tolerance="frontier",
    )


def test_register_profiler_prompt_contains_scaffolding_context() -> None:
    prompt = _build_prompt(_context())

    assert "軟性多軸剖面" in prompt
    assert "latest" not in prompt.lower()
    assert "今天只是想隨便聊聊午餐" in prompt
    assert "互動還很少" in prompt
    assert "frontier" in prompt


@pytest.mark.asyncio
async def test_llm_register_profiler_parses_axes_and_vulnerability_metadata() -> None:
    profiler = LLMRegisterProfiler(
        model=_Model(
            '{"axes":{"emotional_intensity":0.8,"seriousness":0.7,'
            '"intimacy":0.4,"humor_latitude":0.1,"help_seeking":0.6},'
            '"confidence":0.35,"vulnerable_disclosure":true,'
            '"note":"可能在低信心下揭露脆弱"}',
        ),
    )

    profile = await profiler.profile(_context())

    assert profile is not None
    assert profile.emotional_intensity == 0.8
    assert profile.vulnerable_disclosure is True
    assert profile.confidence == 0.35
    assert profile.metadata["provider_id"] == "unit-provider"
    assert profile.metadata["model_id"] == "unit-provider"


@pytest.mark.asyncio
@pytest.mark.parametrize("response", ["not json", '{"axes":[]}', '{"confidence":"x"}'])
async def test_llm_register_profiler_fails_soft_for_bad_output(response: str) -> None:
    profile = await LLMRegisterProfiler(model=_Model(response)).profile(_context())

    assert profile is None


@pytest.mark.asyncio
async def test_llm_register_profiler_clamps_bad_confidence_with_valid_axes() -> None:
    profile = await LLMRegisterProfiler(
        model=_Model(
            '{"axes":{"emotional_intensity":0.2,"seriousness":0.3,'
            '"intimacy":0.1,"humor_latitude":0.7,"help_seeking":0.0},'
            '"confidence":"x","vulnerable_disclosure":false,"note":"日常"}',
        ),
    ).profile(_context())

    assert profile is not None
    assert profile.confidence == 0.0


@pytest.mark.asyncio
async def test_llm_register_profiler_fails_soft_on_provider_error() -> None:
    profile = await LLMRegisterProfiler(model=_Model(RuntimeError("boom"))).profile(
        _context(),
    )

    assert profile is None


@pytest.mark.asyncio
async def test_null_register_profiler_returns_none() -> None:
    profile = await NullRegisterProfiler().profile(_context())

    assert profile is None


# -- relationship_mode (PF-13, data layer) ----------------------------------

_RECENT_HEADING = "近期原始對話（較早 → 較新，不含本輪）："
_LATEST_HEADING = "最新使用者訊息："


def _recent_section(prompt: str) -> str:
    return prompt.split(_RECENT_HEADING, 1)[1].split(_LATEST_HEADING, 1)[0].strip()


def _response(**overrides: object) -> str:
    payload: dict[str, object] = {
        "axes": {
            "emotional_intensity": 0.8,
            "seriousness": 0.2,
            "intimacy": 0.6,
            "humor_latitude": 0.4,
            "help_seeking": 0.1,
        },
        "confidence": 0.7,
        "vulnerable_disclosure": False,
        "note": "表演性的不滿",
    }
    payload.update(overrides)
    return json.dumps(payload, ensure_ascii=False)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("neutral", "neutral"),
        ("affectionate_conflict", "affectionate_conflict"),
        ("genuine_conflict", "genuine_conflict"),
        (" Affectionate_Conflict ", "affectionate_conflict"),
        ("playful_conflict", "neutral"),
        ("", "neutral"),
        (None, "neutral"),
        (3, "neutral"),
    ],
)
def test_normalise_relationship_mode(raw: object, expected: str) -> None:
    assert normalise_relationship_mode(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0.0, 0.0),
        (0.85, 0.85),
        (1.0, 1.0),
        (1.7, 1.0),
        (-0.2, 0.0),
        ("0.6", 0.6),
        ("x", 0.0),
        (None, 0.0),
    ],
)
def test_normalise_relationship_mode_confidence(
    raw: object, expected: float
) -> None:
    assert normalise_relationship_mode_confidence(raw) == expected


def test_neutral_profile_keeps_relationship_defaults() -> None:
    profile = RegisterProfile.neutral("fallback")

    assert profile.relationship_mode == "neutral"
    assert profile.relationship_mode_confidence == 0.0


@pytest.mark.asyncio
async def test_profiler_defaults_missing_relationship_fields() -> None:
    profile = await LLMRegisterProfiler(model=_Model(_response())).profile(
        _context(),
    )

    assert profile is not None
    assert profile.relationship_mode == "neutral"
    assert profile.relationship_mode_confidence == 0.0


@pytest.mark.asyncio
async def test_profiler_normalises_unknown_relationship_mode() -> None:
    profile = await LLMRegisterProfiler(
        model=_Model(
            _response(
                relationship_mode="playful_conflict",
                relationship_mode_confidence=0.9,
            ),
        ),
    ).profile(_context())

    assert profile is not None
    assert profile.relationship_mode == "neutral"
    assert profile.relationship_mode_confidence == 0.9


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("raw", "expected"),
    [(1.7, 1.0), (-0.4, 0.0), ("x", 0.0)],
)
async def test_profiler_clamps_relationship_mode_confidence(
    raw: object, expected: float
) -> None:
    profile = await LLMRegisterProfiler(
        model=_Model(
            _response(
                relationship_mode="affectionate_conflict",
                relationship_mode_confidence=raw,
            ),
        ),
    ).profile(_context())

    assert profile is not None
    assert profile.relationship_mode == "affectionate_conflict"
    assert profile.relationship_mode_confidence == expected


@pytest.mark.asyncio
async def test_profiler_with_metadata_keeps_relationship_fields() -> None:
    profile = await LLMRegisterProfiler(
        model=_Model(
            _response(
                relationship_mode="affectionate_conflict",
                relationship_mode_confidence=0.9,
            ),
        ),
    ).profile(_context())

    assert profile is not None
    assert profile.relationship_mode == "affectionate_conflict"
    assert profile.relationship_mode_confidence == 0.9
    assert profile.metadata["enabled"] is True
    assert profile.metadata["provider_id"] == "unit-provider"


def test_profiler_prompt_renders_recent_turns_in_order() -> None:
    context = replace(
        _context(),
        recent_turns=(
            ("user", "Jc不要桃子"),
            ("assistant", "我才沒有鬧"),
            ("user", "（桃子已滾走回不到信息）"),
        ),
    )

    section = _recent_section(_build_prompt(context))

    assert section.splitlines() == [
        "使用者：Jc不要桃子",
        "角色：我才沒有鬧",
        "使用者：（桃子已滾走回不到信息）",
    ]


def test_profiler_prompt_marks_empty_recent_turns() -> None:
    assert _recent_section(_build_prompt(_context())) == "（無）"
    blank = replace(
        _context(),
        recent_turns=(("user", "  "), ("assistant", "")),
    )
    assert _recent_section(_build_prompt(blank)) == "（無）"


def test_profiler_prompt_limits_recent_turns_to_last_ten() -> None:
    turns = tuple(("user", f"[t{i}]") for i in range(12))

    section = _recent_section(_build_prompt(replace(_context(), recent_turns=turns)))
    lines = section.splitlines()

    assert len(lines) == 10
    assert lines[0] == "使用者：[t2]"
    assert lines[-1] == "使用者：[t11]"


def test_profiler_prompt_clips_each_recent_turn() -> None:
    context = replace(_context(), recent_turns=(("user", "長" * 3000),))

    line = _recent_section(_build_prompt(context))

    assert line.startswith("使用者：長")
    assert line.endswith("…")
    assert len(line) <= len("使用者：") + 1001


def test_profiler_prompt_caps_total_recent_turns_size() -> None:
    turns = tuple(("user", "字" * 900) for _ in range(10))

    section = _recent_section(_build_prompt(replace(_context(), recent_turns=turns)))

    assert len(section) <= 2000
    assert len(section.splitlines()) < 10


def test_register_recent_turns_keeps_only_dialogue_roles() -> None:
    from kokoro_link.application.services.chat_service import (
        _register_recent_turns,
    )
    from kokoro_link.domain.entities.conversation import Message, MessageRole

    messages = [
        Message(role=MessageRole.SYSTEM, content="系統提示"),
        Message(role=MessageRole.USER, content="Jc不要桃子"),
        Message(role=MessageRole.ASSISTANT, content="我才沒有鬧"),
        Message(role=MessageRole.USER, content="  （桃子已滾走回不到信息）  "),
    ]

    assert _register_recent_turns(messages) == (
        ("user", "Jc不要桃子"),
        ("assistant", "我才沒有鬧"),
        ("user", "（桃子已滾走回不到信息）"),
    )


def test_register_recent_turns_keeps_the_newest_ten() -> None:
    from kokoro_link.application.services.chat_service import (
        _register_recent_turns,
    )
    from kokoro_link.domain.entities.conversation import Message, MessageRole

    messages = [
        Message(role=MessageRole.USER, content=f"[t{i}]") for i in range(14)
    ]

    turns = _register_recent_turns(messages)

    assert len(turns) == 10
    assert turns[0] == ("user", "[t4]")
    assert turns[-1] == ("user", "[t13]")


def test_register_recent_turns_skips_blank_content() -> None:
    from kokoro_link.application.services.chat_service import (
        _register_recent_turns,
    )
    from kokoro_link.domain.entities.conversation import Message, MessageRole

    messages = [
        Message(role=MessageRole.USER, content="在嗎"),
        Message(role=MessageRole.ASSISTANT, content="   "),
    ]

    assert _register_recent_turns(messages) == (("user", "在嗎"),)
