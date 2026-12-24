"""Shared register-guidance / diversity-evidence prompt blocks.

Extracted from ``infrastructure/prompt/default.py`` so background
surfaces (character encounters) can inject the same register rails and
statistical diversity evidence as chat, instead of shipping player
visible dialogue with no tone guidance at all. The chat builder imports
these back — output stays byte-identical.
"""

from __future__ import annotations

from kokoro_link.application.services.nsfw_mode import CONTENT_MODE_NSFW
from kokoro_link.contracts.register_profile import RegisterProfile
from kokoro_link.contracts.reply_quality import ReplyDiversityEvidence
from kokoro_link.infrastructure.prompts import get_default_loader

AFFECTIONATE_CONFLICT_MIN_CONFIDENCE = 0.5
"""Below this mode confidence the turn falls back to the neutral/warm rail."""

AFFECTIONATE_CONFLICT_MODE = "affectionate_conflict"


def _clip(value: str, limit: int) -> str:
    text = " ".join((value or "").strip().split())
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "…"


CONFLICT_RESPONSE_PHRASES: dict[str, str] = {
    "auto": (
        "依角色性格與當下情境決定：可以哄、可以強勢、也可以先冷靜，"
        "但都要留著回來的方向。"
    ),
    "soothe": (
        "先哄、先安撫、先接住對方的情緒；可以低姿態，但不卑微、不消失。"
    ),
    "assertive": (
        "強勢、直接、不退讓，把界線與在意說清楚；可以生氣，但不辱罵、不消失。"
    ),
    "cool": (
        "先拉開距離、用短句冷靜；可以冷處理，但有上限（最長沉默），"
        "時間到了要自己回來。"
    ),
}


def render_conflict_response_line(style: object = "auto") -> str:
    """One fact-layer line for how this character handles a real conflict.

    PF-16 §14.4 — the player chooses the posture (or leaves it to the
    persona). Every value still carries the same hard edge: the character
    may be hurt, cold or confrontational, but may not disappear.
    """
    cleaned = style.strip().lower() if isinstance(style, str) else "auto"
    phrase = CONFLICT_RESPONSE_PHRASES.get(
        cleaned, CONFLICT_RESPONSE_PHRASES["auto"],
    )
    return f"- 關係衝突時的行為：{phrase}"


def render_turn_register_block(
    profile: RegisterProfile | None,
    *,
    conflict_response_style: str = "auto",
    content_mode: str = "normal",
) -> list[str]:
    if content_mode == CONTENT_MODE_NSFW:
        lines = [
            "本輪語域（成人向親密模式）：",
            "- 脆弱保護與明確停止紅線適用；其餘日常聊天口吻與「溫柔必須賺得」規則由下方親密場景取向覆寫。",
        ]
        if profile is not None:
            axes = (
                f"情緒強度 {profile.emotional_intensity:.2f}；"
                f"嚴肅度 {profile.seriousness:.2f}；"
                f"親密度 {profile.intimacy:.2f}；"
                f"幽默容許 {profile.humor_latitude:.2f}；"
                f"求助性 {profile.help_seeking:.2f}；"
                f"脆弱揭露 {'是' if profile.vulnerable_disclosure else '否'}；"
                f"信心 {profile.confidence:.2f}"
            )
            note = _clip(profile.note, 180) or "（無）"
            lines.append(f"- 語域剖面：{axes}")
            lines.append(f"- 語域備註：{note}")
        return lines
    loader = get_default_loader()
    base_lines = loader.render_lines("chat/register_guidance_base")
    style_line = render_conflict_response_line(conflict_response_style)
    if profile is None:
        return [
            *base_lines,
            *loader.render_lines("chat/register_guidance_neutral"),
            style_line,
            "- 語域剖面：未提供；以中性日常處理。",
        ]
    axes = (
        f"情緒強度 {profile.emotional_intensity:.2f}；"
        f"嚴肅度 {profile.seriousness:.2f}；"
        f"親密度 {profile.intimacy:.2f}；"
        f"幽默容許 {profile.humor_latitude:.2f}；"
        f"求助性 {profile.help_seeking:.2f}；"
        f"脆弱揭露 {'是' if profile.vulnerable_disclosure else '否'}；"
        f"信心 {profile.confidence:.2f}"
    )
    note = _clip(profile.note, 180) or "（無）"
    if (
        profile.relationship_mode == AFFECTIONATE_CONFLICT_MODE
        and profile.relationship_mode_confidence
        >= AFFECTIONATE_CONFLICT_MIN_CONFIDENCE
    ):
        # A playful, performed fight replaces the warmth increment outright:
        # no warm line is allowed to sit next to the retain rail.
        return [
            *base_lines,
            *loader.render_lines("chat/register_guidance_retain"),
            style_line,
            f"- 語域剖面：{axes}",
            f"- 語域備註：{note}",
        ]
    warmth_earned = (
        profile.vulnerable_disclosure
        or profile.emotional_intensity >= 0.65
        or profile.help_seeking >= 0.65
        or profile.seriousness >= 0.75
    )
    increment_template = (
        "chat/register_guidance_warm"
        if warmth_earned
        else "chat/register_guidance_neutral"
    )
    return [
        *base_lines,
        *loader.render_lines(increment_template),
        style_line,
        f"- 語域剖面：{axes}",
        f"- 語域備註：{note}",
    ]


def render_diversity_evidence_block(
    evidence: ReplyDiversityEvidence | None,
    *,
    include_hint_text: bool = True,
) -> list[str]:
    if evidence is None:
        return []
    lines = [
        "本輪多樣性統計證據（只作 evidence，不可機械攔截或改寫）：",
        f"- 近期角色回覆樣本數：{evidence.assistant_line_count}",
    ]
    if evidence.max_self_similarity is not None:
        lines.append(
            f"- 近期回覆最高 embedding 自相似：{evidence.max_self_similarity:.3f}",
        )
    if evidence.mean_self_similarity is not None:
        lines.append(
            f"- 近期回覆平均 embedding 自相似：{evidence.mean_self_similarity:.3f}",
        )
    if include_hint_text and evidence.self_repetition_hint.strip():
        lines.append(
            "- LLM 已點名重複模式："
            + _clip(evidence.self_repetition_hint.strip(), 260),
        )
    for item in evidence.phrase_frequency_lines[:4]:
        if item.strip():
            lines.append("- 頻率窗：" + _clip(item.strip(), 180))
    for item in evidence.cadence_evidence_lines[:5]:
        if item.strip():
            lines.append("- 節奏與句構觀測：" + _clip(item.strip(), 180))
    return lines
