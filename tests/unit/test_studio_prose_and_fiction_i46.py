"""Unit tests for I-46 (F-35): Studio AI-prose detox, voice fingerprints,
fiction cadence evidence, writing-style presets/snapshots, and conservative
``site.studio_sampling``.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from kokoro_link.application.dto.studio_writing_style import (
    StudioWritingStylePayload,
)
from kokoro_link.application.services.branching_drama_critic import (
    _build_prompt as _build_drama_critic_prompt,
)
from kokoro_link.application.services.branching_drama_director import (
    BranchingDramaDirector,
    _build_narrate_prompt,
    _build_scene_response_prompt,
)
from kokoro_link.application.services.branching_drama_polisher import (
    BranchingDramaPolisher,
    _build_prompt as _build_drama_polish_prompt,
)
from kokoro_link.application.services.fusion_character_brief import (
    CharacterBrief,
    FusionCharacterBriefBuilder,
    render_voice_fingerprints_block,
)
from kokoro_link.application.services.fusion_story_critic import (
    _build_prompt as _build_fusion_critic_prompt,
)
from kokoro_link.application.services.fusion_story_polisher import (
    FusionStoryPolisher,
    _build_spot_prompt,
    _build_whole_prompt,
)
from kokoro_link.application.services.fusion_story_writer import (
    FusionStoryWriter,
    _build_prompt as _build_fusion_writer_prompt,
)
from kokoro_link.application.services.studio_writing_style_store import (
    read_branching_drama_writing_style,
    read_default_studio_writing_style,
    read_fusion_story_writing_style,
    write_branching_drama_writing_style,
    write_default_studio_writing_style,
    write_fusion_story_writing_style,
)
from kokoro_link.bootstrap.settings import AppSettings, StudioSamplingSettings
from kokoro_link.bootstrap.site_settings_holder import (
    SITE_SETTINGS_HOT_GROUPS,
    SiteSettingsHolder,
    SiteSettingsSnapshot,
)
from kokoro_link.domain.entities.branching_drama import DramaNode
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.drama_critique import (
    DramaCritique,
    DramaCritiqueFinding,
)
from kokoro_link.domain.value_objects.fusion_critique import (
    FusionCritiqueFinding,
    FusionStoryCritique,
)
from kokoro_link.domain.value_objects.fusion_outline import (
    FusionBeatPlan,
    FusionOutline,
)
from kokoro_link.infrastructure.app_runtime_settings.schemas import (
    APP_SETTINGS_GROUPS,
    StudioSamplingRuntimeConfig,
)
from kokoro_link.infrastructure.diversity.fiction_evidence import (
    build_fiction_cadence_evidence,
    render_fiction_evidence_block,
)
from kokoro_link.infrastructure.prompt.prose_naturalness import (
    FICTION_PROSE_COMPACT_LINES,
    FICTION_PROSE_LINES,
    PROSE_NATURALNESS_LINES,
    SHARED_PROSE_CORE_LINES,
)
from kokoro_link.infrastructure.prompt.studio_writing_style import (
    DEFAULT_STUDIO_STYLE_PRESET,
    StudioWritingStyle,
    normalise_studio_writing_style,
    render_studio_writing_style_block,
)
from kokoro_link.infrastructure.repositories.in_memory_runtime_settings import (
    InMemoryRuntimeSettingsRepository,
)


def _sample_brief(
    cid: str = "c1",
    name: str = "Jc",
    speaking_style: str = "語氣冷靜直白，短句為主，談到遊戲才變流暢。",
    personality_summary: str = "務實、嘴硬心軟",
) -> CharacterBrief:
    return CharacterBrief(
        character_id=cid,
        name=name,
        summary="程式設計師",
        text=f"## 角色：{name}\n- 說話風格：{speaking_style}",
        speaking_style=speaking_style,
        personality_summary=personality_summary,
    )


def _sample_outline() -> FusionOutline:
    return FusionOutline(
        title="測試短篇",
        premise="兩人在雨夜整理舊伺服器。",
        theme="reunion",
        beats=(
            FusionBeatPlan(
                sequence=0,
                act="opening",
                title="機房燈亮",
                hook="深夜收到一封舊警報信。",
                dramatic_question="誰還在跑這個腳本？",
                target_chars=800,
                focus_character_ids=("c1",),
            ),
        ),
    )


def _sample_node() -> DramaNode:
    return DramaNode(
        id="n1",
        drama_id="d1",
        parent_node_id=None,
        depth=0,
        tone=None,
        title="雨夜咖啡館",
        summary="角色們在打烊前碰面。",
        appearing_character_ids=("c1",),
    )


class _RecordingModel:
    """Fake ChatModelPort that captures bound SamplingOverrides."""

    provider_id = "fake_rec"
    supports_vision = False

    def __init__(self, reply: str = "ok") -> None:
        self._reply = reply
        self.calls: list[dict[str, Any]] = []
        self._bound_overrides: Any = None

    def with_sampling_overrides(self, overrides: Any) -> "_RecordingModel":
        clone = _RecordingModel(self._reply)
        clone.calls = self.calls
        clone._bound_overrides = overrides
        return clone

    async def generate(self, prompt: str, **kwargs: Any) -> str:
        self.calls.append({"overrides": self._bound_overrides, "prompt": prompt, "kwargs": kwargs})
        return self._reply


class _StubProvider:
    def __init__(self, model: _RecordingModel) -> None:
        self._model = model

    async def resolve(self, feature_key: str | None = None, **kwargs: Any) -> _RecordingModel:
        return self._model

    async def resolve_model_id(self, feature_key: str | None = None, **kwargs: Any) -> str | None:
        return "stub-model"

    async def is_fake(self, feature_key: str | None = None, **kwargs: Any) -> bool:
        return False


# ── Phase 1: Layered prose naturalness ───────────────────────────────────


def test_prose_naturalness_layers_stay_separated_and_compatible() -> None:
    assert len(SHARED_PROSE_CORE_LINES) >= 3
    chat_text = "\n".join(PROSE_NATURALNESS_LINES)
    fiction_text = "\n".join(FICTION_PROSE_LINES)
    compact_text = "\n".join(FICTION_PROSE_COMPACT_LINES)

    for line in SHARED_PROSE_CORE_LINES:
        assert line in PROSE_NATURALNESS_LINES
        assert line in FICTION_PROSE_LINES

    assert "像…" in fiction_text
    assert "指尖／掌心／指節" in fiction_text
    assert "偽哲理昇華" in fiction_text
    assert "像…" in compact_text
    # Chat-only wording stays in chat layer, not fiction layer.
    assert "不準跑／別想走" in chat_text
    assert "不準跑／別想走" not in fiction_text


def test_story_templates_enforce_short_sentences_and_preserve_date_discipline() -> None:
    base = Path("src/kokoro_link/data/prompts/story")
    for fname in ("beat_scene_writer.txt", "expander_scene.txt"):
        text = (base / fname).read_text(encoding="utf-8")
        assert "15–25 字" in text
        assert "……" in text
        assert "2026-06-03" in text


# ── Phase 2: Voice fingerprints fix Critic/Polisher blind spots ──────────


def test_character_brief_voice_summary_excludes_memories() -> None:
    char = Character(
        id="c1",
        name="Jc",
        summary="工程師",
        personality=("冷靜", "務實"),
        interests=("程式",),
        boundaries=(),
        state=CharacterState(emotion="calm", affection=50, fatigue=10, trust=60, energy=80),
        speaking_style="語氣簡潔直白。",
        aspirations=("寫出穩定系統",),
    )
    builder = FusionCharacterBriefBuilder(memory_repository=None)
    brief = builder.build_persona_only(char)
    assert brief.speaking_style == "語氣簡潔直白。"
    assert brief.personality_summary == "冷靜、務實"
    summary = brief.voice_summary()
    assert "Jc" in summary
    assert "語氣簡潔直白。" in summary
    assert "冷靜、務實" in summary
    assert "記憶" not in summary


def test_critics_and_polishers_receive_voice_fingerprints_and_prose_rules() -> None:
    brief = _sample_brief()
    outline = _sample_outline()
    node = _sample_node()
    style = StudioWritingStyle(
        preset="web_novel",
        custom_instructions="冷幽默、快節奏。",
        style_sample="他推門進去。雨傘滴了兩滴水在瓷磚上。",
    )

    f_writer = _build_fusion_writer_prompt(
        prompt="舊警報",
        outline=outline,
        beat=outline.beats[0],
        briefs=[brief],
        previously_summary="",
        previous_tail="",
        regenerate_hint=None,
        writing_style=style,
    )
    assert "去 AI 腔與敘事品質紀律" in f_writer
    assert "明快網文節奏" in f_writer
    assert "冷幽默、快節奏。" in f_writer
    assert "嚴禁**抄襲" in f_writer

    f_critic = _build_fusion_critic_prompt(
        prompt="舊警報",
        outline=outline,
        paragraphs=["她抬眼看了看他，指尖微微收緊。"],
        briefs=[brief],
        round_index=0,
        previous_critique=None,
    )
    assert "語氣冷靜直白" in f_critic
    assert "AI 腔與文體病症" in f_critic
    assert "結構外露" in f_critic
    assert "語言不符" in f_critic
    assert "可見截斷" in f_critic

    f_whole = _build_whole_prompt(
        prompt="舊警報",
        outline=outline,
        draft_text="測試草稿。",
        briefs=[brief],
        critique=None,
        round_index=0,
        writing_style=style,
    )
    assert "語氣冷靜直白" in f_whole
    assert "去 AI 腔與敘事紀律" in f_whole
    assert "冷幽默、快節奏。" in f_whole

    f_spot = _build_spot_prompt(
        prompt="舊警報",
        outline=outline,
        cast="Jc",
        voice_block=render_voice_fingerprints_block([brief]),
        target_index=0,
        target_text="她說了一句話。",
        context_before="",
        context_after="",
        findings=[FusionCritiqueFinding(kind="語感", quote="", issue="太抽象", suggestion="", paragraph_index=0)],
        ambient_findings=[],
        round_index=0,
        writing_style=style,
    )
    assert "語氣冷靜直白" in f_spot
    assert "去 AI 腔與敘事紀律" in f_spot

    d_narrate = _build_narrate_prompt(
        node=node, briefs=[brief], previous_turns=(), player_input="", writing_style=style,
    )
    assert "去 AI 腔與敘事品質紀律" in d_narrate
    assert "明快網文節奏" in d_narrate

    d_scene = _build_scene_response_prompt(
        node=node, briefs=[brief], previous_turns=(), exchanges=(), player_input="我走過去。", writing_style=style,
    )
    assert "去 AI 腔與敘事紀律" in d_scene
    assert "明快網文節奏" in d_scene

    d_critic = _build_drama_critic_prompt(
        node=node, paragraphs=["他看著門。"], briefs=[brief], previous_turns=(),
    )
    assert "語氣冷靜直白" in d_critic
    assert "AI 腔與文體病症" in d_critic
    assert "結構外露" in d_critic

    d_polish = _build_drama_polish_prompt(
        node=node,
        narration_text="他看著門。",
        critique=DramaCritique.create(
            severity=2,
            summary="需修",
            findings=[DramaCritiqueFinding.create(kind="抽象", quote="", issue="單調", suggestion="", paragraph_index=0)],
        ),
        briefs=[brief],
        previous_turns=(),
        writing_style=style,
    )
    assert "去 AI 腔與敘事紀律" in d_polish
    assert "明快網文節奏" in d_polish


# ── Phase 3: Deterministic fiction cadence evidence ──────────────────────


def test_fiction_cadence_evidence_flags_empirical_tells_and_ignores_clean_text() -> None:
    slop_para = (
        "他的指尖停在桌沿，指尖微微發白，指尖又收了回來，指節也扣緊了。"
        "燈光像是在宣告什麼，空氣像某種凝固的冰，聲音像是要被吞沒，一切像一場夢。"
        "他準備好了茶、餅乾、紙巾。她不是生氣，而是不知道怎麼開口。"
        "他看著窗外……又停下來……然後再說……\n\n"
    )
    slop_text = (
        "他走進房間，拿起了鑰匙。\n\n"
        "他打開櫃子，翻出了舊筆記。\n\n"
        "他坐回椅子，什麼也沒有說。\n\n"
        + slop_para * 2
    )
    lines = build_fiction_cadence_evidence(slop_text, target_max_chars=200)
    joined = "\n".join(lines)
    assert "旁白「像」出現" in joined
    assert "身體微部位套詞" in joined
    assert "三連頓號排比" in joined
    assert "連續 5 段以「他」開頭" in joined
    assert "標點密度偏高" in joined
    assert "篇幅超標" in joined

    assert render_fiction_evidence_block("太短了。") == ""
    clean_text = (
        "雨停後巷子裡還有積水。林哲踩過水窪，把工具包甩到肩上。\n\n"
        "「你遲到了。」陳安坐在鐵捲門前，手裡晃著便利商店的塑膠袋。\n\n"
        "「公車卡在路口，司機還下車跟貨車司機吵架。」林哲喘了一口氣，蹲下去開鎖。"
        "鎖芯有點澀，轉了兩圈才發出清脆的咔噠聲。\n\n"
        "鐵門拉起一半，裡面散出舊書和機油混雜的氣味。陳安先把袋子遞過去，自己先進去按了牆上的電燈開關。"
    )
    assert build_fiction_cadence_evidence(clean_text, character_names=("林哲", "陳安")) == ()


# ── Phase 4A: Writing style store & normalisation ────────────────────────


def test_studio_writing_style_defaults_and_store_isolation() -> None:
    assert DEFAULT_STUDIO_STYLE_PRESET == "web_novel"
    payload = StudioWritingStylePayload(
        preset="custom",
        custom_instructions="  乾脆俐落  ",
        style_sample="短句測試。",
    )
    domain = payload.to_domain()
    assert domain.preset == "custom"
    assert domain.custom_instructions == "乾脆俐落"
    assert "自訂文風" in render_studio_writing_style_block(domain)

    with pytest.raises(ValueError):
        normalise_studio_writing_style(preset="invalid_style")

    async def _run() -> None:
        repo = InMemoryRuntimeSettingsRepository()
        assert (await read_default_studio_writing_style(repo, "u1")).preset == "web_novel"

        custom = StudioWritingStyle(preset="plain_literary", custom_instructions="極簡白描")
        await write_default_studio_writing_style(repo, "u1", custom)
        await write_fusion_story_writing_style(repo, "s1", StudioWritingStyle(preset="visual_novel"))
        await write_branching_drama_writing_style(repo, "d1", StudioWritingStyle(preset="balanced"))

        assert (await read_default_studio_writing_style(repo, "u1")).preset == "plain_literary"
        assert (await read_fusion_story_writing_style(repo, "s1")).preset == "visual_novel"
        assert (await read_branching_drama_writing_style(repo, "d1")).preset == "balanced"
        # Unknown user/work falls back to default web_novel without touching others.
        assert (await read_default_studio_writing_style(repo, "u2")).preset == "web_novel"
        assert (await read_fusion_story_writing_style(repo, "s_unknown")).preset == "web_novel"

    asyncio.run(_run())


# ── Phase 4B: Independent conservative site.studio_sampling ──────────────


def test_studio_sampling_schema_bounds_and_hot_group_registration() -> None:
    assert "studio_sampling" in APP_SETTINGS_GROUPS
    assert "studio_sampling" in SITE_SETTINGS_HOT_GROUPS

    cfg = StudioSamplingRuntimeConfig()
    assert cfg.enabled is True
    assert cfg.temperature == 0.85
    assert cfg.top_p is None
    assert cfg.presence_penalty == 0.15
    assert cfg.frequency_penalty == 0.05

    with pytest.raises(ValidationError):
        StudioSamplingRuntimeConfig(frequency_penalty=0.5)
    with pytest.raises(ValidationError):
        StudioSamplingRuntimeConfig(presence_penalty=0.8)
    with pytest.raises(ValidationError):
        StudioSamplingRuntimeConfig(temperature=1.4)

    holder = SiteSettingsHolder(SiteSettingsSnapshot.from_app_settings(AppSettings()))
    assert holder.studio_sampling().temperature == 0.85


def test_studio_sampling_applies_only_to_prose_never_to_json_calls() -> None:
    rec = _RecordingModel(reply='{"response": "好。", "advance_hint": null}')
    prov = _StubProvider(rec)
    sampling = lambda: StudioSamplingSettings(
        enabled=True, temperature=0.82, top_p=0.92, presence_penalty=0.12, frequency_penalty=0.04,
    )
    outline = _sample_outline()
    brief = _sample_brief()
    node = _sample_node()

    async def _run() -> None:
        writer = FusionStoryWriter(provider=prov, sampling_settings_provider=sampling)
        await writer.write_beat(prompt="p", outline=outline, beat=outline.beats[0], briefs=[brief])
        assert rec.calls[-1]["overrides"] is not None
        assert rec.calls[-1]["overrides"].temperature == 0.82
        assert rec.calls[-1]["overrides"].top_p == 0.92

        polisher = FusionStoryPolisher(provider=prov, sampling_settings_provider=sampling)
        await polisher.polish_whole(prompt="p", outline=outline, draft_text="草稿。", briefs=[brief])
        assert rec.calls[-1]["overrides"] is not None
        assert rec.calls[-1]["overrides"].frequency_penalty == 0.04

        director = BranchingDramaDirector(provider=prov, sampling_settings_provider=sampling)
        await director.narrate(node=node, briefs=[brief], previous_turns=())
        assert rec.calls[-1]["overrides"] is not None
        assert rec.calls[-1]["overrides"].presence_penalty == 0.12

        # JSON paths MUST NOT receive sampling overrides!
        await director.respond_in_scene(
            node=node, briefs=[brief], previous_turns=(), exchanges=(), player_input="嗨",
        )
        assert rec.calls[-1]["overrides"] is None

        await director.classify_tone(exchanges=(), children={})
        assert rec.calls[-1]["overrides"] is None

        d_polisher = BranchingDramaPolisher(provider=prov, sampling_settings_provider=sampling)
        await d_polisher.polish(
            node=node,
            narration_text="草稿。",
            critique=DramaCritique.create(
                severity=2,
                summary="修",
                findings=[DramaCritiqueFinding.create(kind="語感", quote="", issue="怪", suggestion="", paragraph_index=0)],
            ),
            briefs=[brief],
        )
        assert rec.calls[-1]["overrides"] is not None
        assert rec.calls[-1]["overrides"].temperature == 0.82

    asyncio.run(_run())
