"""Unit tests for I-50: ChocoChip 1.5 writing aesthetics & 2x2 style split."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from kokoro_link.api.routes.studio_jobs import (
    get_studio_writing_style,
    update_studio_writing_style,
)
from kokoro_link.application.dto.studio_writing_style import (
    StudioNsfwStyleOptionsPayload,
    StudioWritingStylePayload,
)
from kokoro_link.application.services.studio_nsfw_store import (
    StudioExecutionPlan,
    StudioNsfwConfig,
)
from kokoro_link.application.services.studio_writing_style_store import (
    read_default_nsfw_studio_writing_style,
    read_default_studio_writing_style,
    write_default_nsfw_studio_writing_style,
    write_default_studio_writing_style,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.domain.value_objects.presence_frame import PresenceFrame
from kokoro_link.infrastructure.prompt.sections.context import (
    DialogueContext,
    IdentityContext,
    PromptSectionContext,
    RailsContext,
    ScheduleContext,
    StateContext,
    StoryContext,
    TimeContext,
    ToolsContext,
    VisionContext,
)
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _render_response_format_instruction,
)
from kokoro_link.infrastructure.prompt.sections.intimacy import (
    _intimacy_directive,
)
from kokoro_link.infrastructure.prompt.studio_writing_style import (
    DEFAULT_NSFW_STUDIO_STYLE_PRESET,
    DEFAULT_STUDIO_STYLE_PRESET,
    StudioNsfwStyleOptions,
    StudioWritingStyle,
    render_studio_writing_style_block,
)
from kokoro_link.infrastructure.prompts.registry import (
    prompt_template_catalog,
)
from kokoro_link.contracts.story_scene import (
    StorySceneMaterial,
    StorySceneOpeningContext,
)
from kokoro_link.infrastructure.story.llm_scene_opener import (
    _build_prompt as build_scene_opener_prompt,
)


class _FakeKV:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str) -> None:
        self.data[key] = value


def _make_char() -> Character:
    return Character(
        id="c1",
        name="阿軒",
        user_id="u1",
        summary="冷靜又溫柔",
        personality=["冷靜", "強勢"],
        interests=["音樂"],
        boundaries=[],
        speaking_style="低沉簡短",
        state=CharacterState(
            emotion="平靜", affection=60, fatigue=10, trust=60, energy=90,
        ),
    )


def _make_ctx(
    *,
    content_mode: str = "normal",
    nsfw_local_friendly: bool = False,
    frame: PresenceFrame | None = None,
) -> Any:
    return SimpleNamespace(
        dialogue=SimpleNamespace(presence_frame=frame or PresenceFrame.web_stage()),
        rails=SimpleNamespace(
            content_mode=content_mode,
            nsfw_local_friendly=nsfw_local_friendly,
        ),
    )


def test_new_i50_templates_registered_with_expected_metadata() -> None:
    catalog = prompt_template_catalog()
    for name in ("chat/stage_aesthetic_hint", "chat/nsfw_intimacy_stage_local"):
        assert name in catalog
        entry = catalog[name]
        assert entry.important is True
        assert entry.player_editable is False
        assert entry.variables == ()


def test_sfw_and_nsfw_writing_style_store_isolation_and_routes() -> None:
    async def _run() -> None:
        kv = _FakeKV()
        # Defaults when empty
        assert (await read_default_studio_writing_style(kv, "u1")).preset == DEFAULT_STUDIO_STYLE_PRESET
        assert (await read_default_nsfw_studio_writing_style(kv, "u1")).preset == DEFAULT_NSFW_STUDIO_STYLE_PRESET

        sfw = StudioWritingStyle(preset="jinjiang_portrait", custom_instructions="多寫眼神")
        nsfw = StudioWritingStyle(
            preset="po18_sweet",
            custom_instructions="邊哄邊愛",
            nsfw_options=StudioNsfwStyleOptions(
                explicit_lexicon=True,
                onomatopoeia=False,
                dirty_talk_and_inner=True,
            ),
        )
        await write_default_studio_writing_style(kv, "u1", sfw)
        await write_default_nsfw_studio_writing_style(kv, "u1", nsfw)

        assert (await read_default_studio_writing_style(kv, "u1")).preset == "jinjiang_portrait"
        got_nsfw = await read_default_nsfw_studio_writing_style(kv, "u1")
        assert got_nsfw.preset == "po18_sweet"
        assert got_nsfw.nsfw_options.explicit_lexicon is True
        assert got_nsfw.nsfw_options.onomatopoeia is False
        assert got_nsfw.nsfw_options.dirty_talk_and_inner is True

        # Legacy JSON without nsfw_options still deserializes cleanly.
        kv.data["studio_style:default:legacy"] = '{"preset":"balanced","custom_instructions":"","style_sample":""}'
        legacy = await read_default_studio_writing_style(kv, "legacy")
        assert legacy.preset == "balanced"
        assert legacy.nsfw_options == StudioNsfwStyleOptions()

        # Route handlers respect mode=sfw (default) vs mode=nsfw.
        container = SimpleNamespace(runtime_settings_repository=kv)
        sfw_resp = await get_studio_writing_style(mode="sfw", container=container, current_user_id="u1")  # type: ignore[arg-type]
        nsfw_resp = await get_studio_writing_style(mode="nsfw", container=container, current_user_id="u1")  # type: ignore[arg-type]
        assert sfw_resp.preset == "jinjiang_portrait"
        assert nsfw_resp.preset == "po18_sweet"

        updated = await update_studio_writing_style(
            StudioWritingStylePayload(
                preset="po18_dark_tension",
                nsfw_options=StudioNsfwStyleOptionsPayload(
                    explicit_lexicon=True,
                    onomatopoeia=True,
                    dirty_talk_and_inner=True,
                ),
            ),
            mode="nsfw",
            container=container,  # type: ignore[arg-type]
            current_user_id="u1",
        )
        assert updated.preset == "po18_dark_tension"
        # SFW remained untouched!
        assert (await read_default_studio_writing_style(kv, "u1")).preset == "jinjiang_portrait"

    asyncio.run(_run())


def test_studio_writing_style_2x2_cloud_local_tier_rendering() -> None:
    # SFW literary_sensual auto-downgrades on local tier.
    lit = StudioWritingStyle(preset="literary_sensual")
    lit_cloud = render_studio_writing_style_block(lit, content_mode="normal", model_tier="cloud")
    lit_local = render_studio_writing_style_block(lit, content_mode="normal", model_tier="local")
    assert "韻律感" in lit_cloud
    assert "本地模型自動精簡" in lit_local

    # SFW jinjiang_portrait keeps portraiture on cloud, trims on local.
    jj = StudioWritingStyle(preset="jinjiang_portrait")
    jj_cloud = render_studio_writing_style_block(jj, content_mode="normal", model_tier="cloud")
    jj_local = render_studio_writing_style_block(jj, content_mode="normal", model_tier="local")
    assert "五官輪廓、眼型眸色" in jj_cloud
    assert "聚焦關鍵的女性向美型細節" in jj_local

    # NSFW presets + 3 toggles.
    nsfw_full = StudioWritingStyle(
        preset="po18_intense",
        nsfw_options=StudioNsfwStyleOptions(
            explicit_lexicon=True,
            onomatopoeia=True,
            dirty_talk_and_inner=True,
        ),
    )
    rendered_cloud = render_studio_writing_style_block(nsfw_full, content_mode="nsfw", model_tier="cloud")
    rendered_local = render_studio_writing_style_block(nsfw_full, content_mode="nsfw", model_tier="local")
    assert "裹、絞、含、嘬" in rendered_cloud
    assert "啪啪、噗嗤、咕唧" in rendered_cloud
    assert "嚴禁使用 `#` / `##` 標題語法" in rendered_cloud
    assert "色氣粗口與內心獨白" in rendered_cloud
    assert "女性向品質底線" in rendered_cloud
    assert "女性向品質底線" not in rendered_local
    assert "裹、絞、含、嘬" in rendered_local

    # Turning all 3 toggles off omits them cleanly.
    nsfw_min = StudioWritingStyle(
        preset="po18_sweet",
        nsfw_options=StudioNsfwStyleOptions(
            explicit_lexicon=False,
            onomatopoeia=False,
            dirty_talk_and_inner=False,
        ),
    )
    rendered_min = render_studio_writing_style_block(nsfw_min, content_mode="nsfw", model_tier="local")
    assert "PO18 甜蜜哄寵" in rendered_min
    assert "裹、絞、含、嘬" not in rendered_min
    assert "擬聲詞自然融入" not in rendered_min
    assert "色氣粗口與內心獨白" not in rendered_min

    # StudioExecutionPlan.model_tier maps directly from is_single_slot.
    p_cloud = StudioExecutionPlan(
        config=StudioNsfwConfig(), nsfw_target=None, prose_character=None,
        prose_content_tolerance=None, planner_mode="normal", is_single_slot=False,
    )
    p_local = StudioExecutionPlan(
        config=StudioNsfwConfig(), nsfw_target=None, prose_character=None,
        prose_content_tolerance=None, planner_mode="local", is_single_slot=True,
    )
    assert p_cloud.model_tier == "cloud"
    assert p_local.model_tier == "local"


def test_chat_sfw_stage_aesthetic_and_messaging_untouched() -> None:
    stage_text = _render_response_format_instruction(PresenceFrame.web_stage(), content_mode="normal")
    assert "同場畫面感" in stage_text
    assert "女性向美型與感官細節" in stage_text

    msg_text = _render_response_format_instruction(PresenceFrame.messaging(), content_mode="normal")
    assert "同場畫面感" not in msg_text
    assert "手機文字訊息" in msg_text


def test_chat_nsfw_stage_routes_cloud_vs_local_template() -> None:
    cloud_lines = "\n".join(_intimacy_directive(_make_ctx(content_mode="nsfw", nsfw_local_friendly=False)))
    local_lines = "\n".join(_intimacy_directive(_make_ctx(content_mode="nsfw", nsfw_local_friendly=True)))
    msg_lines = "\n".join(
        _intimacy_directive(
            _make_ctx(
                content_mode="nsfw",
                nsfw_local_friendly=True,
                frame=PresenceFrame.messaging(),
            ),
        ),
    )
    assert "完整美型與 PO18 版" in cloud_lines
    assert "魚骨寫法" in cloud_lines
    assert "本地高密度精簡版" in local_lines
    assert "裹、絞、含、嘬" in local_lines
    assert "手機傳訊" in msg_lines
    assert "裹、絞、含、嘬" not in msg_lines


def test_scene_opener_includes_lightweight_aesthetic_hint() -> None:
    material = StorySceneMaterial(
        layer="ad_hoc",
        title="雨夜",
        summary="避雨",
        tension="曖昧",
        scene_type="encounter",
        location="走廊",
        scene_characters=("阿軒",),
        dramatic_question="誰先開口？",
    )
    ctx = StorySceneOpeningContext(
        character=_make_char(),
        today=datetime(2026, 12, 26, tzinfo=timezone.utc).date(),
        material=material,
        operator_primary_language="zh-TW",
    )
    prompt = build_scene_opener_prompt(ctx)
    assert "畫面美感提示（女性向・輕量）" in prompt
