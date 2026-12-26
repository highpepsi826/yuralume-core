"""Unit tests for Creator Studio NSFW mode & single-slot local scheduling (I-48)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

import pytest

from kokoro_link.application.services.active_image_provider import (
    PreferenceBackedActiveImageProvider,
)
from kokoro_link.application.services.branching_drama_critic import (
    BranchingDramaCritic,
)
from kokoro_link.application.services.branching_drama_director import (
    BranchingDramaDirector,
)
from kokoro_link.application.services.branching_drama_planner import (
    BranchingDramaPlanner,
    BranchingPlannerAttemptFailed,
    NodeOutline,
)
from kokoro_link.application.services.branching_drama_polisher import (
    BranchingDramaPolisher,
)
from kokoro_link.application.services.branching_drama_service import (
    BranchingDramaService,
    SceneImageUnavailable,
)
from kokoro_link.application.services.fusion_character_brief import (
    CharacterBrief,
    select_brief_memories,
)
from kokoro_link.application.services.fusion_story_critic import (
    FusionStoryCritic,
)
from kokoro_link.application.services.fusion_story_planner import (
    FusionStoryPlanner,
    PlannerAttemptFailed,
)
from kokoro_link.application.services.fusion_story_polisher import (
    FusionStoryPolisher,
)
from kokoro_link.application.services.fusion_story_service import (
    FusionStoryService,
)
from kokoro_link.application.services.fusion_story_writer import (
    FusionStoryWriter,
)
from kokoro_link.application.services.nsfw_mode import (
    MEMORY_TAG_NSFW_MODE,
    NsfwModeTarget,
)
from kokoro_link.application.services.studio_nsfw_store import (
    STUDIO_CONTENT_MODE_NORMAL,
    STUDIO_CONTENT_MODE_NSFW,
    STUDIO_EXECUTION_AUTO,
    STUDIO_EXECUTION_HYBRID,
    STUDIO_EXECUTION_LOCAL_SERIAL,
    StudioNsfwConfig,
    read_branching_drama_nsfw_config,
    read_fusion_story_nsfw_config,
    resolve_studio_execution_plan,
    validate_studio_nsfw_creation,
    write_branching_drama_nsfw_config,
    write_fusion_story_nsfw_config,
)
from kokoro_link.contracts.llm import SamplingOverrides
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    ResourceSlotPolicy,
    current_resource_priority,
)
from kokoro_link.domain.entities.branching_drama import (
    BranchingDrama,
    DramaNode,
    STATUS_READY as DRAMA_READY,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.fusion_story import (
    FusionStory,
    STATUS_READY as FUSION_READY,
)
from kokoro_link.domain.entities.memory_item import MemoryItem, MemoryKind
from kokoro_link.domain.value_objects.content_flow import (
    CONTENT_TOLERANCE_COMMUNITY,
)
from kokoro_link.domain.value_objects.drama_critique import (
    DramaCritique,
    DramaCritiqueFinding,
)
from kokoro_link.domain.value_objects.fusion_critique import (
    FusionCritiqueFinding,
    FusionStoryCritique,
)
from kokoro_link.domain.value_objects.fusion_outline import (
    ACT_OPENING,
    FusionBeatPlan,
    FusionOutline,
)
from kokoro_link.infrastructure.image.active_provider_scene_image import (
    ActiveProviderSceneImageAdapter,
)
from kokoro_link.infrastructure.image.profile_registry import (
    ImageProfileRegistry,
)
from kokoro_link.infrastructure.prompt.studio_sampling import (
    STUDIO_NSFW_MAX_TOKENS_FLOOR,
    generate_with_studio_model,
    generate_with_studio_sampling,
    resolve_studio_runtime_overrides,
)
from kokoro_link.infrastructure.prompts.registry import (
    prompt_template_catalog,
)
from kokoro_link.application.services.model_resolver import ModelResolver


# ── Helpers ──────────────────────────────────────────────────────────


class _FakeKV:
    def __init__(self) -> None:
        self.data: dict[str, Any] = {}

    async def get(self, key: str) -> Any:
        return self.data.get(key)

    async def set(self, key: str, value: Any) -> None:
        self.data[key] = value


class _FakeNsfwModeService:
    def __init__(
        self,
        *,
        active: NsfwModeTarget | None = None,
        configured: NsfwModeTarget | None = None,
    ) -> None:
        self._active = active
        self._configured = configured

    async def active_target(self, *, user_id: str | None = None):
        return self._active

    async def configured_target(self, *, user_id: str | None = None):
        return self._configured

    async def get_global_target(self):
        return self._configured


class _FakeModel:
    def __init__(
        self,
        response: str = "generated text",
        *,
        provider_id: str = "fake_local",
        is_single_slot: bool = False,
        resource_slot_policy: ResourceSlotPolicy | None = None,
        fail: Exception | None = None,
    ) -> None:
        self.provider_id = provider_id
        self.is_single_slot = is_single_slot
        self.resource_slot_policy = resource_slot_policy
        self._response = response
        self._fail = fail
        self.calls: list[dict[str, Any]] = []
        self.sampling_bound: SamplingOverrides | None = None
        self.runtime_max_tokens: int | None = None
        self.runtime_read_timeout: float | None = None

    def with_sampling_overrides(self, overrides: SamplingOverrides | None):
        clone = _FakeModel(
            self._response,
            provider_id=self.provider_id,
            is_single_slot=self.is_single_slot,
            resource_slot_policy=self.resource_slot_policy,
            fail=self._fail,
        )
        clone.calls = self.calls
        clone.sampling_bound = overrides
        clone.runtime_max_tokens = self.runtime_max_tokens
        clone.runtime_read_timeout = self.runtime_read_timeout
        return clone

    def with_runtime_overrides(
        self,
        *,
        max_tokens: int | None = None,
        read_timeout_seconds: float | None = None,
    ):
        clone = _FakeModel(
            self._response,
            provider_id=self.provider_id,
            is_single_slot=self.is_single_slot,
            resource_slot_policy=self.resource_slot_policy,
            fail=self._fail,
        )
        clone.calls = self.calls
        clone.sampling_bound = self.sampling_bound
        clone.runtime_max_tokens = max_tokens
        clone.runtime_read_timeout = read_timeout_seconds
        return clone

    supports_vision: bool = False

    async def generate(
        self,
        prompt: str,
        *,
        image_urls: Any = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        self.calls.append({
            "prompt": prompt,
            "model": model,
            "sampling": self.sampling_bound,
            "max_tokens": self.runtime_max_tokens,
            "read_timeout": self.runtime_read_timeout,
            "priority": current_resource_priority(),
        })
        if self._fail is not None:
            raise self._fail
        return self._response


class _FakeActiveLLMProvider:
    def __init__(
        self,
        *,
        normal_model: _FakeModel,
        nsfw_model: _FakeModel,
    ) -> None:
        self.normal_model = normal_model
        self.nsfw_model = nsfw_model
        self.resolve_calls: list[dict[str, Any]] = []

    async def resolve(
        self,
        feature_key: str | None = None,
        *,
        character: Any | None = None,
        operator_id: str | None = None,
        content_tolerance: str | None = None,
    ):
        self.resolve_calls.append({
            "feature_key": feature_key,
            "character": character,
            "content_tolerance": content_tolerance,
        })
        if content_tolerance == CONTENT_TOLERANCE_COMMUNITY and character is not None:
            return self.nsfw_model
        return self.normal_model

    async def resolve_model_id(
        self,
        feature_key: str | None = None,
        *,
        character: Any | None = None,
        operator_id: str | None = None,
        content_tolerance: str | None = None,
    ):
        if content_tolerance == CONTENT_TOLERANCE_COMMUNITY and character is not None:
            return "local-nsfw-model"
        return "cloud-normal-model"

    async def is_fake(self, *args, **kwargs) -> bool:
        return False


class _FakeMemoryRepo:
    def __init__(self, items: list[MemoryItem]) -> None:
        self._items = items

    async def query(self, character_id: str, *, limit: int = 30, min_salience: float = 0.0):
        return [m for m in self._items if m.salience >= min_salience][:limit]


class _FakeCharacterService:
    def __init__(self, chars: list[Character]) -> None:
        self._chars = {c.id: c for c in chars}

    async def get_character_entity(self, character_id: str):
        return self._chars.get(character_id)


class _FakeBriefBuilder:
    def __init__(self) -> None:
        self.build_many_calls: list[bool] = []

    async def build_many(self, characters, *, exclude_nsfw_memories: bool = False):
        self.build_many_calls.append(exclude_nsfw_memories)
        return [_make_brief(c) for c in characters]

    def build_persona_only_many(self, characters):
        return [_make_brief(c) for c in characters]


class _FakeFusionRepo:
    def __init__(self) -> None:
        self.stories: dict[str, FusionStory] = {}

    async def add(self, story: FusionStory) -> None:
        self.stories[story.id] = story

    async def save(self, story: FusionStory) -> None:
        self.stories[story.id] = story

    async def get(self, story_id: str) -> FusionStory | None:
        return self.stories.get(story_id)

    async def list_recent(self, *, limit: int = 50):
        return list(self.stories.values())[:limit]

    async def delete(self, story_id: str) -> None:
        self.stories.pop(story_id, None)


class _FakeDramaRepo:
    def __init__(self) -> None:
        self.dramas: dict[str, BranchingDrama] = {}
        self.nodes: dict[str, DramaNode] = {}
        self.sessions: dict[str, Any] = {}

    async def add(self, drama: BranchingDrama) -> None:
        self.dramas[drama.id] = drama

    async def save(self, drama: BranchingDrama) -> None:
        self.dramas[drama.id] = drama

    async def get(self, drama_id: str) -> BranchingDrama | None:
        return self.dramas.get(drama_id)

    async def list_recent(self, *, limit: int = 50):
        return list(self.dramas.values())[:limit]

    async def delete(self, drama_id: str) -> None:
        self.dramas.pop(drama_id, None)

    async def add_nodes(self, nodes: list[DramaNode]) -> None:
        for n in nodes:
            self.nodes[n.id] = n

    async def save_node(self, node: DramaNode) -> None:
        self.nodes[node.id] = node

    async def get_node(self, node_id: str) -> DramaNode | None:
        return self.nodes.get(node_id)

    async def get_root_node(self, drama_id: str) -> DramaNode | None:
        for n in self.nodes.values():
            if n.drama_id == drama_id and n.parent_node_id is None:
                return n
        return None

    async def get_children(self, parent_node_id: str) -> list[DramaNode]:
        return [n for n in self.nodes.values() if n.parent_node_id == parent_node_id]

    async def get_nodes_at_depth(self, drama_id: str, depth: int) -> list[DramaNode]:
        return [
            n for n in self.nodes.values()
            if n.drama_id == drama_id and n.depth == depth
        ]

    async def count_nodes(self, drama_id: str) -> int:
        return sum(1 for n in self.nodes.values() if n.drama_id == drama_id)

    async def add_session(self, session) -> None:
        self.sessions[session.id] = session

    async def save_session(self, session) -> None:
        self.sessions[session.id] = session

    async def get_session(self, session_id: str):
        return self.sessions.get(session_id)

    async def list_sessions(self, drama_id: str):
        return [s for s in self.sessions.values() if s.drama_id == drama_id]


from kokoro_link.domain.value_objects.character_state import CharacterState


def _make_char(cid: str, name: str, user_id: str = "u1") -> Character:
    return Character(
        id=cid,
        name=name,
        user_id=user_id,
        summary="冷靜又溫柔",
        personality=["冷靜", "強勢"],
        interests=["音樂"],
        boundaries=[],
        speaking_style="低沉簡短",
        state=CharacterState(
            emotion="平靜", affection=60, fatigue=10, trust=60, energy=90,
        ),
    )


def _make_brief(char: Character) -> CharacterBrief:
    return CharacterBrief(
        character_id=char.id,
        name=char.name,
        summary=char.summary,
        text=f"## 角色：{char.name}\n- 說話風格：{char.speaking_style}",
        speaking_style=char.speaking_style,
        personality_summary="、".join(char.personality),
    )


def _make_outline(cid: str, count: int = 2) -> FusionOutline:
    beats = tuple(
        FusionBeatPlan(
            sequence=i,
            act=ACT_OPENING,
            title=f"幕{i + 1}",
            hook="推進",
            dramatic_question="會怎樣？",
            target_chars=600,
            focus_character_ids=(cid,),
        )
        for i in range(count)
    )
    return FusionOutline(title="標題", theme="情感", premise="前提", beats=beats)


# ── Tests ────────────────────────────────────────────────────────────


def test_nsfw_prompt_addons_registered_with_expected_metadata() -> None:
    catalog = prompt_template_catalog()
    for name in (
        "fusion/nsfw_writer_addon",
        "branching/nsfw_narrate_addon",
        "branching/nsfw_interact_addon",
    ):
        assert name in catalog
        entry = catalog[name]
        assert entry.important is True
        assert entry.player_editable is False
        assert entry.variables == ()

    for name in ("fusion/nsfw_planner", "fusion/nsfw_writer"):
        assert name in catalog
        entry = catalog[name]
        assert entry.important is True
        assert entry.player_editable is False
        assert len(entry.variables) > 0


def test_studio_nsfw_store_round_trip_and_fallback() -> None:
    async def _run() -> None:
        kv = _FakeKV()
        assert (await read_fusion_story_nsfw_config(kv, "s1")) == StudioNsfwConfig()
        cfg = StudioNsfwConfig(
            content_mode=STUDIO_CONTENT_MODE_NSFW,
            execution_profile=STUDIO_EXECUTION_LOCAL_SERIAL,
        )
        await write_fusion_story_nsfw_config(kv, "s1", cfg)
        await write_branching_drama_nsfw_config(kv, "d1", cfg)
        assert (await read_fusion_story_nsfw_config(kv, "s1")) == cfg
        assert (await read_branching_drama_nsfw_config(kv, "d1")) == cfg
        kv.data["studio_nsfw:fusion:bad"] = "{not json"
        assert (await read_fusion_story_nsfw_config(kv, "bad")) == StudioNsfwConfig()

    asyncio.run(_run())


def test_validate_studio_nsfw_creation_guards() -> None:
    async def _run() -> None:
        with pytest.raises(PermissionError):
            await validate_studio_nsfw_creation(
                content_mode="nsfw",
                execution_profile="auto",
                nsfw_mode_service=_FakeNsfwModeService(
                    configured=NsfwModeTarget("local", "m", None),
                ),
                cloud_nsfw_locked=True,
            )
        with pytest.raises(ValueError):
            await validate_studio_nsfw_creation(
                content_mode="nsfw",
                execution_profile="auto",
                nsfw_mode_service=_FakeNsfwModeService(configured=None),
                cloud_nsfw_locked=False,
            )
        ok = await validate_studio_nsfw_creation(
            content_mode="nsfw",
            execution_profile="local_serial",
            nsfw_mode_service=_FakeNsfwModeService(
                configured=NsfwModeTarget("local", "m", None),
            ),
            cloud_nsfw_locked=False,
        )
        assert ok.is_nsfw and ok.execution_profile == "local_serial"

    asyncio.run(_run())


def test_select_brief_memories_excludes_nsfw_when_requested() -> None:
    async def _run() -> None:
        safe = MemoryItem.create(
            character_id="c1",
            kind=MemoryKind.EPISODIC,
            content="一起喝咖啡",
            salience=0.7,
            tags=("daily",),
        )
        nsfw = MemoryItem.create(
            character_id="c1",
            kind=MemoryKind.EPISODIC,
            content="私密親密紀錄",
            salience=0.9,
            tags=(MEMORY_TAG_NSFW_MODE,),
        )
        repo = _FakeMemoryRepo([nsfw, safe])
        all_items = await select_brief_memories(repo, "c1", exclude_nsfw_memories=False)
        filtered = await select_brief_memories(repo, "c1", exclude_nsfw_memories=True)
        assert len(all_items) == 2
        assert [m.content for m in filtered] == ["一起喝咖啡"]

    asyncio.run(_run())


def test_studio_sampling_prefers_nsfw_sampling_and_floors_max_tokens() -> None:
    async def _run() -> None:
        target = NsfwModeTarget(
            llm_provider_id="strata",
            llm_model_id="qwen-local",
            image_profile_id=None,
            sampling=SamplingOverrides(temperature=0.95, top_p=0.9),
            max_tokens=512,
            request_timeout_seconds=360,
        )
        assert resolve_studio_runtime_overrides(target) == (
            STUDIO_NSFW_MAX_TOKENS_FLOOR,
            360.0,
        )
        model = _FakeModel("ok", provider_id="strata")
        resolver = ModelResolver(model=model)

        @dataclass
        class _SiteStudioSampling:
            enabled: bool = True
            temperature: float = 0.65
            top_p: float = 0.85
            presence_penalty: float | None = None
            frequency_penalty: float | None = None

        await generate_with_studio_sampling(
            resolver,
            "hello",
            lambda: _SiteStudioSampling(),
            nsfw_target=target,
        )
        assert len(model.calls) == 1
        assert model.calls[0]["sampling"].temperature == 0.95
        assert model.calls[0]["max_tokens"] == STUDIO_NSFW_MAX_TOKENS_FLOOR
        assert model.calls[0]["read_timeout"] == 360.0

        # JSON / non-prose call skips prose sampling but retains runtime overrides.
        await generate_with_studio_model(
            resolver,
            "json please",
            nsfw_target=target,
            apply_prose_sampling=False,
        )
        assert model.calls[1]["sampling"] is None
        assert model.calls[1]["max_tokens"] == STUDIO_NSFW_MAX_TOKENS_FLOOR

        # When nsfw_target has no explicit sampling, PO18 anti-repetition default applies.
        from kokoro_link.infrastructure.prompt.studio_sampling import STUDIO_NSFW_DEFAULT_SAMPLING

        target_no_sampling = NsfwModeTarget(
            llm_provider_id="strata",
            llm_model_id="qwen-local",
            image_profile_id=None,
            sampling=None,
            max_tokens=1024,
            request_timeout_seconds=300,
        )
        await generate_with_studio_sampling(
            resolver,
            "nsfw prose",
            lambda: _SiteStudioSampling(),
            nsfw_target=target_no_sampling,
        )
        assert model.calls[2]["sampling"] == STUDIO_NSFW_DEFAULT_SAMPLING

        # Normal Studio prose (nsfw_target=None) still uses site.studio_sampling.
        await generate_with_studio_sampling(
            resolver,
            "normal prose",
            lambda: _SiteStudioSampling(),
            nsfw_target=None,
        )
        assert model.calls[3]["sampling"].temperature == 0.65

    asyncio.run(_run())


def test_all_eight_executors_route_nsfw_target_and_inject_addons() -> None:
    async def _run() -> None:
        char = _make_char("c1", "阿軒")
        brief = _make_brief(char)
        target = NsfwModeTarget(
            llm_provider_id="strata",
            llm_model_id="local-nsfw-model",
            image_profile_id=None,
            local_friendly=True,
            max_tokens=1024,
            request_timeout_seconds=300,
        )
        normal = _FakeModel("normal-out", provider_id="openai")
        nsfw = _FakeModel(
            json.dumps({
                "title": "浴間熱意",
                "theme": "甜蜜溫馨",
                "premise": "一起洗澡迅速升溫到親密結合",
                "beats": [
                    {
                        "act": act,
                        "title": title,
                        "hook": "推進",
                        "dramatic_question": "張力如何升溫",
                        "target_chars": 950,
                        "focus_character_ids": ["c1"],
                        "entry_state": "浴室熱水下貼近",
                        "exit_state": "進入下一步",
                        "transition_from_previous": "直接承接",
                    }
                    for act, title in (
                        ("opening", "破題貼近"),
                        ("rising", "褪衣前戲"),
                        ("rising", "私處愛撫"),
                        ("turn", "實質交合"),
                        ("resolution", "餘韻溫存"),
                    )
                ],
            }, ensure_ascii=False),
            provider_id="strata",
            is_single_slot=True,
        )
        provider = _FakeActiveLLMProvider(normal_model=normal, nsfw_model=nsfw)
        outline = _make_outline("c1", count=2)
        node = DramaNode.create_root(
            drama_id="d1",
            title="開場",
            summary="雨夜",
            appearing_character_ids=("c1",),
        )

        # 1. FusionStoryPlanner (dedicated 5-act PO18 template & 4-6 beat parser)
        fp = FusionStoryPlanner(provider=provider, feature_key="fusion_story")
        parsed_nsfw_outline = await fp.plan(
            prompt="一起洗澡",
            briefs=[brief],
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
        )
        assert len(parsed_nsfw_outline.beats) == 5
        assert "PO18 黃金五幕肉文結構" in nsfw.calls[-1]["prompt"]
        assert "嚴禁寫「下午五點十分」" in nsfw.calls[-1]["prompt"]
        assert nsfw.calls[-1]["max_tokens"] == STUDIO_NSFW_MAX_TOKENS_FLOOR

        # 2. FusionStoryWriter (dedicated PO18 writer template)
        nsfw._response = "這是一段正文"
        fw = FusionStoryWriter(provider=provider, feature_key="fusion_story")
        await fw.write_beat(
            prompt="一起洗澡",
            outline=outline,
            beat=outline.beats[0],
            briefs=[brief],
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
        )
        assert "PO18 成人肉文硬性寫作規則" in nsfw.calls[-1]["prompt"]
        assert "禁止開頭報時" in nsfw.calls[-1]["prompt"]

        # 3. FusionStoryCritic
        nsfw._response = '{"severity":0,"summary":"ok","findings":[]}'
        fc = FusionStoryCritic(provider=provider, feature_key="fusion_story_critic")
        await fc.review(
            prompt="雨夜",
            outline=outline,
            draft_text="一段文字",
            briefs=[brief],
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
        )
        assert len(normal.calls) == 0

        # 4. FusionStoryPolisher (spot_only never calls polish_whole)
        nsfw._response = "潤飾後段落"
        fpol = FusionStoryPolisher(provider=provider, feature_key="fusion_story")
        anchorless = FusionStoryCritique(
            severity=2,
            summary="global",
            should_continue=True,
            findings=(
                FusionCritiqueFinding(
                    kind="tone",
                    issue="too flat",
                    quote="",
                    suggestion="tighten",
                    paragraph_index=None,
                ),
            ),
        )
        unchanged = await fpol.polish(
            prompt="雨夜",
            outline=outline,
            draft_text="第一段\n\n第二段",
            briefs=[brief],
            critique=anchorless,
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
            spot_only=True,
        )
        assert unchanged == "第一段\n\n第二段"

        # 5. BranchingDramaPlanner
        nsfw._response = json.dumps({
            "drama_title": "雨夜",
            "title": "起",
            "summary": "共處",
            "appearing_character_ids": ["c1"],
        }, ensure_ascii=False)
        bp = BranchingDramaPlanner(provider=provider, feature_key="branching_drama")
        await bp.plan_root(
            prompt="雨夜",
            briefs=[brief],
            total_segments=4,
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
        )
        assert "PO18 女性向成人（NSFW）分歧劇場大綱指引" in nsfw.calls[-1]["prompt"]

        # 6. BranchingDramaDirector (narrate + respond_in_scene + classify)
        bd = BranchingDramaDirector(provider=provider, feature_key="branching_drama")
        nsfw._response = "旁白"
        await bd.narrate(
            node=node,
            briefs=[brief],
            previous_turns=(),
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
        )
        assert "PO18 場景演繹指引" in nsfw.calls[-1]["prompt"]

        nsfw._response = '{"response":"貼近耳邊","advance_hint":null}'
        await bd.respond_in_scene(
            node=node,
            briefs=[brief],
            previous_turns=(),
            exchanges=(),
            player_input="靠過去",
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
        )
        assert "PO18 場景互動指引" in nsfw.calls[-1]["prompt"]

        nsfw._response = "sunny"
        await bd.classify_tone(
            exchanges=(),
            children={},
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
        )

        # 7. BranchingDramaCritic
        nsfw._response = '{"severity":0,"summary":"ok","findings":[]}'
        bc = BranchingDramaCritic(provider=provider, feature_key="branching_drama_critic")
        await bc.review(
            node=node,
            narration_text="文字",
            briefs=[brief],
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
        )

        # 8. BranchingDramaPolisher
        nsfw._response = "潤飾旁白"
        bpol = BranchingDramaPolisher(provider=provider, feature_key="branching_drama_critic")
        crit = DramaCritique(
            severity=1,
            summary="fix",
            findings=(
                DramaCritiqueFinding(
                    kind="rep",
                    issue="dup",
                    quote="",
                    suggestion="vary",
                    paragraph_index=0,
                ),
            ),
        )
        await bpol.polish(
            node=node,
            narration_text="文字",
            critique=crit,
            briefs=[brief],
            character=char,
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
            nsfw_target=target,
            content_mode="nsfw",
        )
        assert "PO18 場景演繹指引" in nsfw.calls[-1]["prompt"]
        assert len(normal.calls) == 0

    asyncio.run(_run())


def test_active_image_provider_uses_configured_target_past_ttl_and_refuses_fallback() -> None:
    async def _run() -> None:
        char = _make_char("c1", "阿軒")

        class _ImgStub:
            provider_id = "normal_img"

            async def generate(self, **kwargs):
                return [b"png"]

        class _RegistryStub:
            def __init__(self, mapping: dict[str, Any]) -> None:
                self._mapping = mapping

            @property
            def profile_ids(self) -> list[str]:
                return list(self._mapping.keys())

            def get_profile(self, pid: str):
                return self._mapping.get(pid)

            def resolve(self, pid: str):
                return self._mapping.get(pid)

        registry = _RegistryStub({"normal_profile": _ImgStub()})
        # active_target is None (simulates 30m TTL expired), configured_target disables images.
        nsfw_svc = _FakeNsfwModeService(
            active=None,
            configured=NsfwModeTarget("strata", "m", image_profile_id=None),
        )
        prefs = _FakeKV()
        await prefs.set("active_image_profile", {"profile_id": "normal_profile"})
        active_img = PreferenceBackedActiveImageProvider(
            registry=registry,
            preferences=prefs,
            nsfw_mode_service=nsfw_svc,  # type: ignore[arg-type]
        )
        assert active_img.has_registered_profiles() is True
        # NSFW work ignores expired TTL and refuses fallback to normal_profile.
        assert await active_img.resolve_profile_id(
            "branching_drama_scene",
            character=char,
            content_mode="nsfw",
        ) is None
        # Normal work ignores global NSFW toggle and uses normal_profile.
        assert await active_img.resolve_profile_id(
            "branching_drama_scene",
            character=char,
            content_mode="normal",
        ) == "normal_profile"

        from kokoro_link.bootstrap.container import _build_scene_image_port
        from types import SimpleNamespace

        port = _build_scene_image_port(
            settings=SimpleNamespace(
                cloud=SimpleNamespace(active=False),
                comfyui=SimpleNamespace(enabled=False),
            ),  # type: ignore[arg-type]
            active_image_provider=active_img,
        )
        assert isinstance(port, ActiveProviderSceneImageAdapter)

    asyncio.run(_run())


def test_fusion_hybrid_fallback_and_single_slot_direct_output() -> None:
    async def _run() -> None:
        char = _make_char("c1", "阿軒")
        repo = _FakeFusionRepo()
        kv = _FakeKV()
        brief_builder = _FakeBriefBuilder()
        target = NsfwModeTarget(
            llm_provider_id="strata",
            llm_model_id="local-m",
            image_profile_id=None,
            local_friendly=True,
        )
        calls: list[dict[str, Any]] = []

        class _Planner:
            async def plan(self, **kwargs):
                calls.append({"stage": "plan", **kwargs})
                if kwargs.get("raise_on_failure"):
                    raise PlannerAttemptFailed("cloud refused")
                return _make_outline("c1", count=2)

        class _Writer:
            def __init__(self) -> None:
                self._resolver = ModelResolver(
                    model=_FakeModel("ok", provider_id="strata", is_single_slot=True),
                )

            async def write_beat(self, **kwargs):
                calls.append({"stage": "write", **kwargs})
                return f"寫好第{kwargs['beat'].sequence + 1}幕"

        class _Critic:
            async def review(self, **kwargs):
                calls.append({"stage": "critic", **kwargs})
                return FusionStoryCritique(
                    severity=1,
                    summary="fix",
                    should_continue=True,
                    findings=(
                        FusionCritiqueFinding(
                            kind="style",
                            issue="polish",
                            quote="",
                            suggestion="tighten",
                            paragraph_index=0,
                        ),
                    ),
                )

        class _Polisher:
            async def polish(self, **kwargs):
                calls.append({"stage": "polish", **kwargs})
                return "局部潤飾"

        service = FusionStoryService(
            repository=repo,
            character_service=_FakeCharacterService([char]),  # type: ignore[arg-type]
            brief_builder=brief_builder,  # type: ignore[arg-type]
            planner=_Planner(),  # type: ignore[arg-type]
            writer=_Writer(),  # type: ignore[arg-type]
            polisher=_Polisher(),  # type: ignore[arg-type]
            critic=_Critic(),  # type: ignore[arg-type]
            runtime_settings_repository=kv,
            nsfw_mode_service=_FakeNsfwModeService(active=None, configured=target),
        )
        # v2.1: even a legacy "hybrid" snapshot routes planning + prose locally
        # on the configured NSFW target (no cloud censoring LLM on outlines).
        story = await service.create(
            character_ids=["c1"],
            prompt="雨夜",
            user_id="u1",
            content_mode="nsfw",
            execution_profile="hybrid",
        )
        await asyncio.sleep(0.05)
        saved = await repo.get(story.id)
        assert saved is not None and saved.status == FUSION_READY
        # Full local planning never triggers cloud-filtered brief_builder call.
        assert True not in brief_builder.build_many_calls
        plan_calls = [c for c in calls if c["stage"] == "plan"]
        assert len(plan_calls) == 1
        assert plan_calls[0].get("content_tolerance") == CONTENT_TOLERANCE_COMMUNITY
        assert plan_calls[0].get("character") is not None
        assert not plan_calls[0].get("raise_on_failure")
        # Single-slot direct output: 0 critic/polish calls on create.
        assert [c for c in calls if c["stage"] in ("critic", "polish")] == []

        # Manual polish on single-slot: 1 round, spot_only=True.
        await service.iterate_polish(story.id, user_id="u1")
        await asyncio.sleep(0.05)
        polish_calls = [c for c in calls if c["stage"] == "polish"]
        assert len(polish_calls) == 1
        assert polish_calls[0]["spot_only"] is True

    asyncio.run(_run())


def test_branching_single_slot_root_only_p0_start_and_no_images_when_disabled() -> None:
    async def _run() -> None:
        c1 = _make_char("c1", "阿軒")
        c2 = _make_char("c2", "小凜")
        repo = _FakeDramaRepo()
        kv = _FakeKV()
        target = NsfwModeTarget(
            llm_provider_id="strata",
            llm_model_id="local-m",
            image_profile_id=None,
            local_friendly=True,
        )
        image_calls = 0
        critic_calls = 0
        start_priorities: list[Any] = []

        class _SceneImg:
            async def generate(self, **kwargs):
                nonlocal image_calls
                image_calls += 1
                return b"png"

        class _Storage:
            async def put_bytes(self, **kwargs):
                @dataclass
                class _Stored:
                    url: str = "/img.png"

                return _Stored()

        class _Planner:
            async def plan_root(self, **kwargs):
                return "夜雨", NodeOutline("起", "相遇", ("c1", "c2"))

            async def plan_children(self, **kwargs):
                return {
                    "dark": NodeOutline("暗", "暗", ("c1", "c2")),
                    "sunny": NodeOutline("亮", "亮", ("c1", "c2")),
                    "neutral": NodeOutline("中", "中", ("c1", "c2")),
                }

        class _Director:
            def __init__(self) -> None:
                self._resolver = ModelResolver(
                    model=_FakeModel("ok", provider_id="strata", is_single_slot=True),
                )

            async def narrate(self, **kwargs):
                start_priorities.append(current_resource_priority())
                return "開場敘事"

            async def respond_in_scene(self, **kwargs):
                return "回應", None

            async def classify_tone(self, **kwargs):
                return "sunny"

        class _Critic:
            async def review(self, **kwargs):
                nonlocal critic_calls
                critic_calls += 1
                return DramaCritique.clean()

        service = BranchingDramaService(
            repository=repo,  # type: ignore[arg-type]
            character_service=_FakeCharacterService([c1, c2]),  # type: ignore[arg-type]
            brief_builder=_FakeBriefBuilder(),  # type: ignore[arg-type]
            planner=_Planner(),  # type: ignore[arg-type]
            director=_Director(),  # type: ignore[arg-type]
            critic=_Critic(),  # type: ignore[arg-type]
            scene_image=_SceneImg(),  # type: ignore[arg-type]
            object_storage=_Storage(),  # type: ignore[arg-type]
            runtime_settings_repository=kv,
            nsfw_mode_service=_FakeNsfwModeService(active=None, configured=target),
        )
        drama = await service.create(
            character_ids=["c1", "c2"],
            prompt="雨夜",
            total_segments=4,
            user_id="u1",
            content_mode="nsfw",
            execution_profile="local_serial",
        )
        await asyncio.sleep(0.05)
        saved = await repo.get(drama.id)
        assert saved is not None and saved.status == DRAMA_READY
        # Single-slot local build generates root only (depth 1 -> 1 node).
        assert await repo.count_nodes(drama.id) == 1
        assert saved.initial_node_target(initial_outline_depth=1) == 1
        # image_profile_id=None -> 0 image calls silently.
        assert image_calls == 0

        # start_session enters P0 and skips critic/polish.
        session, root, _narration = await service.start_session(drama.id, user_id="u1")
        await asyncio.sleep(0.05)
        assert start_priorities[0] == ResourcePriority.P0_INTERACTIVE_CHAT
        assert critic_calls == 0
        # Prefetch from root builds depth 1 only (3 children -> 4 total nodes).
        assert await repo.count_nodes(drama.id) == 4
        # Manual redraw rejects cleanly when NSFW image generation is disabled.
        with pytest.raises(SceneImageUnavailable):
            await service.regenerate_node_image(root.id, drama_id=drama.id, user_id="u1")
        assert image_calls == 0

    asyncio.run(_run())


def test_normal_single_slot_uses_serial_scheduling_without_nsfw_addon() -> None:
    async def _run() -> None:
        char = _make_char("c1", "阿軒")
        normal_single = _FakeModel("ok", provider_id="local_normal", is_single_slot=True)
        nsfw_model = _FakeModel("ok", provider_id="strata", is_single_slot=True)
        provider = _FakeActiveLLMProvider(normal_model=normal_single, nsfw_model=nsfw_model)
        writer = FusionStoryWriter(provider=provider, feature_key="fusion_story")
        planner = FusionStoryPlanner(provider=provider, feature_key="fusion_story")
        plan = await resolve_studio_execution_plan(
            config=StudioNsfwConfig(content_mode="normal", execution_profile="auto"),
            characters=[char],
            nsfw_mode_service=None,
            prose_stage=writer,
            planner_stage=planner,
        )
        assert plan.is_nsfw is False
        assert plan.is_single_slot is True
        assert plan.planner_mode == "normal"

        await writer.write_beat(
            prompt="日常",
            outline=_make_outline("c1", count=1),
            beat=_make_outline("c1", count=1).beats[0],
            briefs=[_make_brief(char)],
            content_mode=plan.content_mode,
        )
        assert "成人向親密寫作指引" not in normal_single.calls[-1]["prompt"]
        assert len(nsfw_model.calls) == 0

    asyncio.run(_run())


def test_nsfw_execution_plan_always_uses_local_planner_for_all_profiles() -> None:
    async def _run() -> None:
        char = _make_char("c1", "阿軒")
        cloud_normal = _FakeModel("ok", provider_id="openai", is_single_slot=False)
        local_nsfw = _FakeModel("ok", provider_id="strata", is_single_slot=True)
        provider = _FakeActiveLLMProvider(normal_model=cloud_normal, nsfw_model=local_nsfw)
        target = NsfwModeTarget(
            llm_provider_id="strata",
            llm_model_id="local-nsfw",
            image_profile_id=None,
            local_friendly=False,
        )
        writer = FusionStoryWriter(provider=provider, feature_key="fusion_story")
        planner = FusionStoryPlanner(provider=provider, feature_key="fusion_story")
        for profile in (STUDIO_EXECUTION_AUTO, STUDIO_EXECUTION_HYBRID, STUDIO_EXECUTION_LOCAL_SERIAL):
            plan = await resolve_studio_execution_plan(
                config=StudioNsfwConfig(content_mode="nsfw", execution_profile=profile),
                characters=[char],
                nsfw_mode_service=_FakeNsfwModeService(active=None, configured=target),
                prose_stage=writer,
                planner_stage=planner,
            )
            assert plan.planner_mode == "local"
            assert plan.use_hybrid_planner is False
            assert plan.planner_character is char
            assert plan.planner_content_tolerance == CONTENT_TOLERANCE_COMMUNITY
            assert plan.is_single_slot is True

    asyncio.run(_run())


def test_wrapper_chain_transparency_metered_script_gated_openai() -> None:
    async def _run() -> None:
        from kokoro_link.infrastructure.llm.gated_model import GatedChatModel
        from kokoro_link.infrastructure.llm.openai_compatible import OpenAICompatibleChatModel
        from kokoro_link.infrastructure.llm.script_normalizer import ScriptNormalizingChatModel
        from kokoro_link.infrastructure.usage.llm_metering import MeteredChatModel
        from kokoro_link.application.services.resource_slot_gate import ResourceSlotGate

        recorded: list[Any] = []

        class _Recorder:
            async def record(self, draft: Any) -> None:
                recorded.append(draft)

        base = OpenAICompatibleChatModel(
            provider_id="strata",
            base_url="http://127.0.0.1:8080/v1",
            api_key=None,
            model="local-m",
            stream_collect_for_generate=True,
        )
        policy = ResourceSlotPolicy(pool_key="provider:strata", max_concurrency=1)
        gated = GatedChatModel(base, gate=ResourceSlotGate(p2_yield_after_p0_seconds=0.0), policy=policy)
        normalized = ScriptNormalizingChatModel(gated)
        metered = MeteredChatModel(
            inner=normalized,
            recorder=lambda: _Recorder(),
            feature_key="fusion_story",
            character=None,
            operator_id="u1",
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
        )
        assert metered.is_single_slot is True
        assert metered.resource_slot_policy == policy
        assert metered.resource_pool_key == "provider:strata"

        from kokoro_link.contracts.llm import ReasoningOverrides

        cloned = (
            metered
            .with_sampling_overrides(SamplingOverrides(temperature=0.9))
            .with_runtime_overrides(max_tokens=4096, read_timeout_seconds=300)
            .with_reasoning_overrides(ReasoningOverrides(disable_reasoning=True))
        )
        assert isinstance(cloned, MeteredChatModel)
        assert cloned.is_single_slot is True
        assert cloned.resource_slot_policy == policy
        assert isinstance(cloned._inner, ScriptNormalizingChatModel)
        assert isinstance(cloned._inner._inner, GatedChatModel)
        inner_oa = cloned._inner._inner.inner_model
        assert isinstance(inner_oa, OpenAICompatibleChatModel)
        assert inner_oa._sampling_overrides == SamplingOverrides(temperature=0.9)
        assert inner_oa._max_tokens == 4096
        assert inner_oa._request_timeout.read == 300.0
        assert inner_oa._disable_reasoning is True
        assert inner_oa._stream_collect_for_generate is True

        # Ensure normal script cloning preserves normalization & metering.
        normal_inner = _FakeModel("简体测试", provider_id="strata", is_single_slot=True)
        norm2 = ScriptNormalizingChatModel(GatedChatModel(normal_inner, gate=ResourceSlotGate(), policy=policy))
        met2 = MeteredChatModel(
            inner=norm2,
            recorder=lambda: _Recorder(),
            feature_key="fusion_story",
            character=None,
            operator_id="u1",
            content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
        )
        out = await met2.with_runtime_overrides(max_tokens=2048).generate("hi")
        assert out == "簡體測試"
        assert len(recorded) == 1

    asyncio.run(_run())


def test_nsfw_prose_rules_and_dual_anchors() -> None:
    from kokoro_link.infrastructure.prompt.prose_naturalness import render_fiction_prose_block

    normal_full = render_fiction_prose_block(compact=False, nsfw=False)
    normal_compact = render_fiction_prose_block(compact=True, nsfw=False)
    assert "旁白克制" in normal_full
    assert "兩段克制" in normal_full
    assert "指尖／掌心／指節／指腹／鎖骨／喉結" in normal_full
    assert "指尖／掌心／指節／指腹／鎖骨／喉結" in normal_compact

    nsfw_full = render_fiction_prose_block(compact=False, nsfw=True)
    nsfw_compact = render_fiction_prose_block(compact=True, nsfw=True)
    assert "旁白克制" not in nsfw_full
    assert "兩段克制" not in nsfw_full
    assert "不要反覆盯著「指尖" not in nsfw_full
    assert "允許並鼓勵直白寫出胸乳" in nsfw_full
    assert "推拿說明書" in nsfw_full
    assert "禁報時開場" in nsfw_full
    assert "裝酷偽文青" in nsfw_compact

    # Check dedicated PO18 writer template & BranchingDramaDirector dual anchoring.
    from kokoro_link.application.services.fusion_story_writer import _build_prompt as build_writer_prompt
    from kokoro_link.application.services.branching_drama_director import (
        _build_narrate_prompt,
        _build_scene_response_prompt,
    )

    char = _make_char("c1", "阿軒")
    brief = _make_brief(char)
    outline = _make_outline("c1", count=1)
    node = DramaNode.create_root(drama_id="d1", title="開場", summary="雨夜", appearing_character_ids=("c1",))

    wp = build_writer_prompt(
        prompt="一起洗澡", outline=outline, beat=outline.beats[0], briefs=[brief],
        previously_summary="", previous_tail="", regenerate_hint=None, content_mode="nsfw",
    )
    assert "PO18 成人肉文硬性寫作規則" in wp
    assert "禁止開頭報時" in wp
    assert "不退回克制擦邊" in wp
    assert "旁白克制" not in wp

    np = _build_narrate_prompt(
        node=node, briefs=[brief], previous_turns=(), player_input="", content_mode="nsfw",
    )
    assert "【成人向 NSFW 演繹模式】" in np
    assert "PO18 場景演繹指引" in np
    assert "旁白克制" not in np

    ip = _build_scene_response_prompt(
        node=node, briefs=[brief], previous_turns=(), exchanges=(),
        player_input="靠過去", content_mode="nsfw",
    )
    assert "【成人向 NSFW 演繹模式】" in ip
    assert "PO18 場景互動指引" in ip


def test_openai_compatible_stream_collect_for_single_slot_local() -> None:
    from datetime import datetime, timezone
    import httpx
    from kokoro_link.contracts.provider_settings import ProviderConnection
    from kokoro_link.infrastructure.provider_settings.adapter_builders import build_chat_model
    from kokoro_link.infrastructure.llm.openai_compatible import OpenAICompatibleChatModel

    now = datetime(2026, 12, 26, 0, 0, tzinfo=timezone.utc)
    row_single = ProviderConnection(
        id="conn-1",
        capabilities=("llm",),
        provider="custom_openai_compatible",
        label="Strata Local",
        enabled=True,
        config={
            "base_url": "https://strata.example/v1",
            "default_model": "qwen-local",
            "max_concurrency": 1,
            "disable_streaming": False,
        },
        encrypted_secret="",
        secret_fingerprint="",
        created_at=now,
        updated_at=now,
    )
    adapter_single = build_chat_model(row_single, {"api_key": "k"})
    assert isinstance(adapter_single, OpenAICompatibleChatModel)
    assert adapter_single._stream_collect_for_generate is True

    row_multi = ProviderConnection(
        id="conn-2",
        capabilities=("llm",),
        provider="custom_openai_compatible",
        label="Cloud",
        enabled=True,
        config={
            "base_url": "https://cloud.example/v1",
            "default_model": "gpt-fast",
        },
        encrypted_secret="",
        secret_fingerprint="",
        created_at=now,
        updated_at=now,
    )
    adapter_multi = build_chat_model(row_multi, {"api_key": "k"})
    assert isinstance(adapter_multi, OpenAICompatibleChatModel)
    assert adapter_multi._stream_collect_for_generate is False

    row_nostream = ProviderConnection(
        id="conn-3",
        capabilities=("llm",),
        provider="custom_openai_compatible",
        label="Local NoStream",
        enabled=True,
        config={
            "base_url": "https://strata.example/v1",
            "default_model": "qwen-local",
            "max_concurrency": 1,
            "disable_streaming": True,
        },
        encrypted_secret="",
        secret_fingerprint="",
        created_at=now,
        updated_at=now,
    )
    adapter_nostream = build_chat_model(row_nostream, {"api_key": "k"})
    assert isinstance(adapter_nostream, OpenAICompatibleChatModel)
    assert adapter_nostream._stream_collect_for_generate is False

    async def _run() -> None:
        captured: list[dict[str, Any]] = []

        class _MockStream(httpx.AsyncByteStream):
            def __init__(self, body: bytes) -> None:
                self._body = body

            async def __aiter__(self):
                yield self._body

        def _handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content.decode("utf-8"))
            captured.append(payload)
            sse = (
                'data: {"choices":[{"delta":{"content":"<think>h</think>"}}]}\n\n'
                'data:{"choices":[{"delta":{"content":"第一段"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"第二段"}}]}\n\n'
                "data: [DONE]\n\n"
            ).encode("utf-8")
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                stream=_MockStream(sse),
            )

        orig_async_client = httpx.AsyncClient

        def _patched_client(*args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(_handler)
            return orig_async_client(*args, **kwargs)

        import kokoro_link.infrastructure.llm.openai_compatible as oa_mod

        old = oa_mod.httpx.AsyncClient
        oa_mod.httpx.AsyncClient = _patched_client  # type: ignore[assignment]
        try:
            model = OpenAICompatibleChatModel(
                provider_id="strata",
                base_url="https://strata.example/v1",
                api_key="k",
                model="qwen-local",
                strip_think_tags=True,
                stream_collect_for_generate=True,
            )
            out = await model.generate("write a scene")
        finally:
            oa_mod.httpx.AsyncClient = old  # type: ignore[assignment]

        assert len(captured) == 1
        assert captured[0]["stream"] is True
        assert out == "第一段第二段"

    asyncio.run(_run())


def test_studio_nsfw_prompts_have_no_hardcoded_bathroom_examples() -> None:
    from kokoro_link.infrastructure.prompt.prose_naturalness import (
        FICTION_PROSE_NSFW_COMPACT_LINES,
        FICTION_PROSE_NSFW_LINES,
    )
    from kokoro_link.infrastructure.prompts import get_default_loader

    loader = get_default_loader()
    banned = ("浴室", "洗澡", "蓮蓬", "搓背", "熱水先認出")
    planner_text = loader.raw("fusion/nsfw_planner")
    writer_text = loader.raw("fusion/nsfw_writer")
    addon_text = loader.raw("fusion/nsfw_writer_addon")
    prose_text = "\n".join((*FICTION_PROSE_NSFW_LINES, *FICTION_PROSE_NSFW_COMPACT_LINES))

    for name, text in (
        ("fusion/nsfw_planner", planner_text),
        ("fusion/nsfw_writer", writer_text),
        ("fusion/nsfw_writer_addon", addon_text),
        ("FICTION_PROSE_NSFW_*", prose_text),
    ):
        for term in banned:
            assert term not in text, f"{name} must not contain hardcoded bathroom term: {term!r}"

    assert "嚴格忠於操作者提示" in planner_text
