"""Studio writing-style presets, player custom rules & style anchor (I-46 Phase 4A).

Shared by Fusion Story (writer + polisher) and Branching Drama (narrate +
scene_response + polisher). Default preset is ``web_novel`` (明快網文節奏),
per owner decision on 2026-12-19, while allowing full player customization and
an optional short Few-Shot style anchor excerpt.

Zero migration: persisted via ``studio_writing_style_store.py`` in the existing
``app_runtime_settings`` table under the isolated ``studio_style:`` prefix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final, Mapping

DEFAULT_STUDIO_STYLE_PRESET: Final = "web_novel"
VALID_STUDIO_STYLE_PRESETS: Final[tuple[str, ...]] = (
    "web_novel",
    "balanced",
    "plain_literary",
    "visual_novel",
    "custom",
)
MAX_CUSTOM_STYLE_CHARS: Final = 500
MAX_STYLE_SAMPLE_CHARS: Final = 800

_PRESET_GUIDANCE: Final[dict[str, tuple[str, str]]] = {
    "web_novel": (
        "明快網文節奏",
        "段落輕快俐落、節奏推進明快；多用具體強動詞與白描直接交代動作與衝突，少空轉鋪陳；對白幹脆有力帶互動張力；每幕或小節尾可自然停在轉折、反差或懸念鉤子上（不要硬塞偽哲理總結）。",
    ),
    "balanced": (
        "中性均衡",
        "現代短篇小說自然質感；描寫與對白比例均衡，長短句自然起伏，情緒克制而不冷硬。",
    ),
    "plain_literary": (
        "克制白描",
        "極少使用修飾性形容詞，靠精準物件、動作與空間距離推進敘事；保留大量留白，避免直接點破或總結人物情緒。",
    ),
    "visual_novel": (
        "細膩視覺小說",
        "注重鏡頭距離、五感細節與人物互動微張力；畫面有層次但克制俐落，嚴禁生理反應罐頭詞、比喻堆砌與偽哲理昇華。",
    ),
    "custom": (
        "自訂文風",
        "以玩家填寫的自訂文風指引與參考樣本為最高文風準則；若皆未填寫，則維持自然俐落、去 AI 腔的現代敘事。",
    ),
}


def normalise_studio_style_preset(raw: str | None) -> str:
    value = (raw or "").strip().lower()
    if value in _PRESET_GUIDANCE:
        return value
    if not value:
        return DEFAULT_STUDIO_STYLE_PRESET
    raise ValueError(
        f"writing style preset must be one of {sorted(VALID_STUDIO_STYLE_PRESETS)}",
    )


def _clamp_text(raw: str | None, limit: int) -> str:
    return (raw or "").strip()[:limit]


@dataclass(frozen=True, slots=True)
class StudioWritingStyle:
    """Resolved writing-style preference / per-work snapshot."""

    preset: str = DEFAULT_STUDIO_STYLE_PRESET
    custom_instructions: str = ""
    style_sample: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "preset": self.preset,
            "custom_instructions": self.custom_instructions,
            "style_sample": self.style_sample,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "StudioWritingStyle":
        if not isinstance(data, Mapping):
            return cls()
        raw_preset = str(data.get("preset") or DEFAULT_STUDIO_STYLE_PRESET)
        try:
            preset = normalise_studio_style_preset(raw_preset)
        except ValueError:
            preset = DEFAULT_STUDIO_STYLE_PRESET
        return cls(
            preset=preset,
            custom_instructions=_clamp_text(
                str(data.get("custom_instructions") or ""),
                MAX_CUSTOM_STYLE_CHARS,
            ),
            style_sample=_clamp_text(
                str(data.get("style_sample") or ""),
                MAX_STYLE_SAMPLE_CHARS,
            ),
        )


def normalise_studio_writing_style(
    *,
    preset: str | None = None,
    custom_instructions: str | None = None,
    style_sample: str | None = None,
) -> StudioWritingStyle:
    return StudioWritingStyle(
        preset=normalise_studio_style_preset(preset),
        custom_instructions=_clamp_text(custom_instructions, MAX_CUSTOM_STYLE_CHARS),
        style_sample=_clamp_text(style_sample, MAX_STYLE_SAMPLE_CHARS),
    )


def render_studio_writing_style_block(
    style: StudioWritingStyle | None,
) -> str:
    """Render prompt instructions for the active Studio writing style."""
    resolved = style if style is not None else StudioWritingStyle()
    label, guidance = _PRESET_GUIDANCE.get(
        resolved.preset, _PRESET_GUIDANCE[DEFAULT_STUDIO_STYLE_PRESET],
    )
    lines = [
        f"敘事文風設定（預設模式：{label}）：",
        f"- {guidance}",
    ]
    if resolved.custom_instructions:
        lines.append(
            f"- 玩家自訂文風指引（在不違反角色人設與去 AI 腔底線前提下優先遵循）：{resolved.custom_instructions}",
        )
    if resolved.style_sample:
        lines.extend([
            "- 文風參考樣本（Few-Shot Style Anchor）：僅學習下段文字的**句長節奏、敘述距離、留白克制度與標點風格**；**嚴禁**抄襲樣本中的情節、角色、道具或原句：",
            "<<<",
            resolved.style_sample,
            ">>>",
        ])
    return "\n".join(lines)


__all__ = [
    "DEFAULT_STUDIO_STYLE_PRESET",
    "MAX_CUSTOM_STYLE_CHARS",
    "MAX_STYLE_SAMPLE_CHARS",
    "StudioWritingStyle",
    "VALID_STUDIO_STYLE_PRESETS",
    "normalise_studio_style_preset",
    "normalise_studio_writing_style",
    "render_studio_writing_style_block",
]
