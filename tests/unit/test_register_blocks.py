"""Unit tests for the shared register/diversity prompt blocks.

Extracted from ``infrastructure/prompt/default.py``; these assertions
lock the neutral/warm selection rule and the evidence rendering so the
encounter surface inherits exactly the chat behaviour.
"""

from __future__ import annotations

from kokoro_link.contracts.register_profile import RegisterProfile
from kokoro_link.contracts.reply_quality import ReplyDiversityEvidence
from kokoro_link.infrastructure.prompt.register_blocks import (
    render_diversity_evidence_block,
    render_turn_register_block,
)


def _profile(**axes: float) -> RegisterProfile:
    vulnerable = bool(axes.pop("vulnerable_disclosure", False))
    return RegisterProfile(
        axes={
            "emotional_intensity": axes.get("emotional_intensity", 0.1),
            "seriousness": axes.get("seriousness", 0.1),
            "intimacy": axes.get("intimacy", 0.1),
            "humor_latitude": axes.get("humor_latitude", 0.5),
            "help_seeking": axes.get("help_seeking", 0.1),
        },
        confidence=0.8,
        note="平常日常閒聊",
        vulnerable_disclosure=vulnerable,
    )


def test_none_profile_falls_back_to_neutral_with_base_rail() -> None:
    lines = render_turn_register_block(None)
    text = "\n".join(lines)
    assert "語域剖面：未提供" in text
    # Base rail must be present regardless of profile availability.
    assert lines[0]


def test_low_intensity_profile_selects_neutral_increment() -> None:
    neutral = "\n".join(render_turn_register_block(_profile()))
    warm = "\n".join(
        render_turn_register_block(_profile(emotional_intensity=0.9)),
    )
    assert neutral != warm
    assert "語域剖面：" in neutral


def test_vulnerable_disclosure_earns_warm_increment() -> None:
    warm_by_flag = "\n".join(
        render_turn_register_block(_profile(vulnerable_disclosure=True)),
    )
    warm_by_axis = "\n".join(
        render_turn_register_block(_profile(help_seeking=0.7)),
    )
    assert warm_by_flag.splitlines()[:-2] == warm_by_axis.splitlines()[:-2]


def _mode_profile(
    mode: str,
    mode_confidence: float,
    **axes: float,
) -> RegisterProfile:
    """A profile with a relationship mode, otherwise shaped like ``_profile``."""
    base = _profile(**axes)
    return RegisterProfile(
        axes=dict(base.axes),
        confidence=base.confidence,
        note=base.note,
        vulnerable_disclosure=base.vulnerable_disclosure,
        relationship_mode=mode,
        relationship_mode_confidence=mode_confidence,
    )


RETAIN_MARKER = "本輪語域增量（撒嬌爭執"
WARM_MARKER = "本輪語域增量（高情緒 / 脆弱揭露）"
NEUTRAL_MARKER = "本輪語域增量（中性 / 低情緒）"


def test_affectionate_conflict_selects_retain_increment() -> None:
    text = "\n".join(
        render_turn_register_block(
            _mode_profile("affectionate_conflict", 0.85),
        ),
    )
    assert RETAIN_MARKER in text
    assert WARM_MARKER not in text
    assert NEUTRAL_MARKER not in text


def test_affectionate_conflict_wins_over_warm_axes() -> None:
    """A playful fight can carry high intensity and still take the retain rail."""
    text = "\n".join(
        render_turn_register_block(
            _mode_profile(
                "affectionate_conflict", 0.9,
                emotional_intensity=0.9, vulnerable_disclosure=True,
            ),
        ),
    )
    assert RETAIN_MARKER in text
    assert WARM_MARKER not in text


def test_affectionate_conflict_below_threshold_is_byte_identical() -> None:
    with_mode = _mode_profile("affectionate_conflict", 0.49)
    without = _mode_profile("neutral", 0.0)
    assert (
        render_turn_register_block(with_mode)
        == render_turn_register_block(without)
    )


def test_genuine_conflict_keeps_existing_warm_selection() -> None:
    text = "\n".join(
        render_turn_register_block(
            _mode_profile(
                "genuine_conflict", 0.9, emotional_intensity=0.9,
            ),
        ),
    )
    assert WARM_MARKER in text
    assert RETAIN_MARKER not in text


def test_diversity_block_none_renders_empty() -> None:
    assert render_diversity_evidence_block(None) == []


def test_diversity_block_renders_evidence_lines() -> None:
    evidence = ReplyDiversityEvidence(
        assistant_line_count=6,
        max_self_similarity=0.912,
        mean_self_similarity=0.71,
        self_repetition_hint="最近三句都以「嗯，」開頭",
        phrase_frequency_lines=("『亮亮的東西』近 3 場出現 5 次",),
    )
    text = "\n".join(render_diversity_evidence_block(evidence))
    assert "只作 evidence" in text
    assert "0.912" in text
    assert "頻率窗" in text
    assert "亮亮的東西" in text


def test_default_builder_uses_shared_helpers() -> None:
    from kokoro_link.infrastructure.prompt import default as default_mod

    assert default_mod._render_turn_register_block is render_turn_register_block
    assert (
        default_mod._render_diversity_evidence_block
        is render_diversity_evidence_block
    )


def test_conflict_response_style_line_is_rendered_for_every_style() -> None:
    cases = {
        "auto": "留著回來的方向",
        "soothe": "先哄",
        "assertive": "強勢",
        "cool": "冷處理",
    }
    for style, phrase in cases.items():
        lines = render_turn_register_block(
            _profile(), conflict_response_style=style,
        )
        assert any(
            "關係衝突時的行為" in line and phrase in line for line in lines
        ), style


def test_retain_rail_still_defers_to_the_conflict_style() -> None:
    lines = render_turn_register_block(
        _mode_profile("affectionate_conflict", 0.9),
        conflict_response_style="cool",
    )
    text = "\n".join(lines)
    assert "關係衝突時的行為" in text
    assert "冷處理" in text
    # The retain rail no longer prescribes one fixed posture.
    assert "追問、加碼、耍賴、不放人走" not in text
