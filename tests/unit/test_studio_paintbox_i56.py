"""Unit tests for Creator Studio Paintbox illustrations (I-56)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.routes.paintbox import router as paintbox_router
from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.application.services.paintbox_service import (
    PaintboxExcerptItem,
    PaintboxImageUnavailableError,
    PaintboxMimeError,
    PaintboxService,
    PaintboxTaskRequest,
    assert_allowed_content_type,
    detect_image_content_type,
)
from kokoro_link.application.services.paintbox_store import (
    MAX_VERSIONS_PER_ANCHOR,
    PaintboxLimitError,
    PaintboxVersion,
    add_paintbox_version,
    compute_excerpt_hash,
)
from kokoro_link.application.services.studio_nsfw_store import (
    StudioNsfwConfig,
    write_fusion_story_nsfw_config,
)
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    current_resource_priority,
)
from kokoro_link.domain.value_objects.content_flow import CONTENT_TOLERANCE_COMMUNITY

PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"


class _FakeClock:
    def now(self) -> datetime:
        return datetime(2026, 12, 27, 12, 0, 0, tzinfo=timezone.utc)


class _FakeKV:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str) -> None:
        self.store[key] = value


class _FakeStorage:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.deleted: list[str] = []

    async def put_bytes(self, *, object_key: str, content: bytes, content_type: str, metadata=None):
        self.objects[object_key] = (content, content_type)
        return SimpleNamespace(object_key=object_key)

    async def get_bytes(self, *, object_key: str) -> bytes:
        return self.objects[object_key][0]

    async def delete(self, *, object_key: str) -> None:
        self.deleted.append(object_key)
        self.objects.pop(object_key, None)


class _FakeModel:
    def __init__(self, output: str) -> None:
        self.output = output
        self.prompts: list[str] = []

    async def generate(self, prompt: str, **kwargs) -> str:
        self.prompts.append(prompt)
        return self.output


class _FakeActiveLLM:
    def __init__(self, output: str = "1girl, rainy alley, neon lights") -> None:
        self.calls: list[dict] = []
        self.model = _FakeModel(output)

    async def resolve(self, feature_key=None, **kwargs):
        self.calls.append({"feature_key": feature_key, **kwargs})
        return self.model

    async def resolve_model_id(self, feature_key=None, **kwargs):
        return "fake-model"


class _FakeImageProvider:
    def __init__(self, *, delay: float = 0.0, payload: bytes = PNG_BYTES) -> None:
        self.delay = delay
        self.payload = payload
        self.active_count = 0
        self.max_concurrent = 0
        self.priorities: list[int] = []
        self.prompts: list[str] = []

    async def generate(self, *, character, positive: str, aspect: str = "portrait", batch: int = 1, **kwargs):
        self.active_count += 1
        self.max_concurrent = max(self.max_concurrent, self.active_count)
        self.priorities.append(int(current_resource_priority()))
        self.prompts.append(positive)
        try:
            if self.delay:
                await asyncio.sleep(self.delay)
            return [self.payload]
        finally:
            self.active_count -= 1


class _FakeActiveImage:
    def __init__(self, *, profile_id: str | None = "openai_polished", provider=None) -> None:
        self.profile_id = profile_id
        self.provider = provider
        self.calls: list[dict] = []

    async def resolve_profile_id(self, feature_key=None, *, character=None, content_mode=None):
        self.calls.append({"op": "id", "feature_key": feature_key, "content_mode": content_mode})
        return self.profile_id

    async def resolve(self, feature_key=None, *, character=None, content_mode=None):
        self.calls.append({"op": "resolve", "feature_key": feature_key, "content_mode": content_mode})
        return self.provider if self.profile_id is not None else None


def _char(cid: str = "c1", user_id: str = "u1"):
    return SimpleNamespace(id=cid, user_id=user_id, name="Lin", appearance="black hair", gender="female")


def test_excerpt_hash_and_mime_whitelist():
    h1 = compute_excerpt_hash("雨落下來。\n  霓虹閃爍。")
    h2 = compute_excerpt_hash("雨落下來。 霓虹閃爍。")
    h3 = compute_excerpt_hash("晴天陽光。")
    assert h1 == h2
    assert h1 != h3
    assert len(h1) == 12

    assert detect_image_content_type(PNG_BYTES) == "image/png"
    assert assert_allowed_content_type("image/webp; charset=binary") == "image/webp"
    with pytest.raises(PaintboxMimeError):
        detect_image_content_type(b"<html>bad</html>")
    with pytest.raises(PaintboxMimeError):
        assert_allowed_content_type("text/html")


@pytest.mark.asyncio
async def test_nsfw_fail_closed_prompt_tolerance_and_no_image_fallback():
    kv = _FakeKV()
    await write_fusion_story_nsfw_config(kv, "s1", StudioNsfwConfig(content_mode="nsfw"))
    llm = _FakeActiveLLM("intimate dim lamp scene")
    img = _FakeActiveImage(profile_id=None, provider=_FakeImageProvider())
    svc = PaintboxService(
        runtime_settings_repository=kv,
        active_llm=llm,
        active_image=img,
        object_storage=_FakeStorage(),
        clock=_FakeClock(),
    )

    extracted = await svc.extract_prompts(
        scope="fusion",
        target_id="s1",
        items=[PaintboxExcerptItem(anchor_key="beat:b1:p:0", excerpt="成人場景段落")],
        characters=[_char()],
    )
    assert extracted["content_mode"] == "nsfw"
    assert llm.calls[0]["content_tolerance"] == CONTENT_TOLERANCE_COMMUNITY
    assert llm.calls[0]["character"].id == "c1"

    with pytest.raises(PaintboxImageUnavailableError, match="refusing fallback"):
        await svc.enqueue_tasks(
            scope="fusion",
            target_id="s1",
            items=[PaintboxTaskRequest(anchor_key="beat:b1:p:0", excerpt="x", prompt="p")],
            characters=[_char()],
        )


@pytest.mark.asyncio
async def test_serial_queue_priority_and_cancel_waiting():
    kv = _FakeKV()
    storage = _FakeStorage()
    provider = _FakeImageProvider(delay=0.05)
    svc = PaintboxService(
        runtime_settings_repository=kv,
        active_llm=_FakeActiveLLM(),
        active_image=_FakeActiveImage(profile_id="local_comfy", provider=provider),
        object_storage=storage,
        clock=_FakeClock(),
    )

    single = await svc.enqueue_tasks(
        scope="fusion",
        target_id="s1",
        items=[PaintboxTaskRequest(anchor_key="beat:b1:p:0", excerpt="seg0", prompt="single")],
        characters=[_char()],
    )
    assert single[0]["priority"] == int(ResourcePriority.P1_INTERACTIVE_MEDIA)
    await svc.wait_for_idle("fusion", "s1")

    batch = await svc.enqueue_tasks(
        scope="fusion",
        target_id="s1",
        items=[
            PaintboxTaskRequest(anchor_key="beat:b1:p:1", excerpt="seg1", prompt="b1"),
            PaintboxTaskRequest(anchor_key="beat:b1:p:2", excerpt="seg2", prompt="b2"),
            PaintboxTaskRequest(anchor_key="beat:b1:p:3", excerpt="seg3", prompt="b3"),
        ],
        characters=[_char()],
    )
    assert all(t["priority"] == int(ResourcePriority.P3_STUDIO_BATCH) for t in batch)
    await asyncio.sleep(0.01)
    cancelled = svc.cancel_waiting("fusion", "s1")
    await svc.wait_for_idle("fusion", "s1")

    assert provider.max_concurrent == 1
    assert cancelled["cancelled_count"] >= 1
    assert int(ResourcePriority.P1_INTERACTIVE_MEDIA) in provider.priorities
    assert int(ResourcePriority.P3_STUDIO_BATCH) in provider.priorities


@pytest.mark.asyncio
async def test_version_limit_eviction_and_delete_cleans_storage():
    kv = _FakeKV()
    storage = _FakeStorage()
    for i in range(MAX_VERSIONS_PER_ANCHOR):
        key = f"studio-paintbox/fusion/s1/h/v{i}.png"
        await storage.put_bytes(object_key=key, content=PNG_BYTES, content_type="image/png")
        await add_paintbox_version(
            kv,
            scope="fusion",
            target_id="s1",
            anchor_key="beat:b1:p:0",
            excerpt="text",
            version=PaintboxVersion(
                id=f"v{i}", object_key=key, prompt="p", aspect="portrait",
                content_type="image/png", profile_id="x", created_at="2026-12-27T00:00:00+00:00",
            ),
        )

    with pytest.raises(PaintboxLimitError):
        await add_paintbox_version(
            kv,
            scope="fusion",
            target_id="s1",
            anchor_key="beat:b1:p:0",
            excerpt="text",
            version=PaintboxVersion(
                id="v_extra", object_key="studio-paintbox/fusion/s1/h/v_extra.png",
                prompt="p", aspect="portrait", content_type="image/png",
                profile_id="x", created_at="2026-12-27T00:00:00+00:00",
            ),
        )

    svc = PaintboxService(
        runtime_settings_repository=kv,
        active_llm=None,
        active_image=None,
        object_storage=storage,
        clock=_FakeClock(),
    )
    deleted, remaining = await svc.delete_version(
        scope="fusion",
        target_id="s1",
        anchor_key="beat:b1:p:0",
        version_id="v4",
    )
    assert deleted is True
    assert remaining is not None and len(remaining.versions) == MAX_VERSIONS_PER_ANCHOR - 1
    assert "studio-paintbox/fusion/s1/h/v4.png" in storage.deleted


def test_routes_ownership_404_and_mime_guard():
    kv = _FakeKV()
    storage = _FakeStorage()
    svc = PaintboxService(
        runtime_settings_repository=kv,
        active_llm=_FakeActiveLLM(),
        active_image=_FakeActiveImage(profile_id="openai", provider=_FakeImageProvider()),
        object_storage=storage,
        clock=_FakeClock(),
    )
    owner_char = _char("c1", user_id="u1")

    class _FakeCharSvc:
        async def get_character_entity(self, cid: str, user_id: str | None = None):
            if cid == owner_char.id and user_id == owner_char.user_id:
                return owner_char
            return None

    class _FakeFusionSvc:
        async def get(self, story_id: str):
            return SimpleNamespace(id="s1", character_ids=["c1"]) if story_id == "s1" else None

    fake_container = SimpleNamespace(
        paintbox_service=svc,
        fusion_story_service=_FakeFusionSvc(),
        branching_drama_service=None,
        character_service=_FakeCharSvc(),
        runtime_settings_repository=kv,
    )
    app = FastAPI()
    app.include_router(paintbox_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: fake_container
    app.dependency_overrides[get_current_user_id] = lambda: "intruder"
    client = TestClient(app)
    assert client.get("/api/v1/studio/paintbox/fusion/s1").status_code == 404

    app.dependency_overrides[get_current_user_id] = lambda: "u1"
    assert client.get("/api/v1/studio/paintbox/fusion/s1").status_code == 200

    # Inject disallowed MIME into KV and ensure serving refuses with 415
    import json
    kv.store["paintbox:fusion:s1"] = json.dumps({
        "anchors": {
            "beat:b1:p:0": {
                "excerpt_hash": "abc",
                "excerpt_preview": "p",
                "active_version_id": "vbad",
                "versions": [{
                    "id": "vbad",
                    "object_key": "bad.html",
                    "prompt": "p",
                    "aspect": "portrait",
                    "content_type": "text/html",
                    "profile_id": "x",
                    "created_at": "2026-12-27T00:00:00+00:00",
                }],
            }
        }
    })
    storage.objects["bad.html"] = (b"<script>x</script>", "text/html")
    assert client.get("/api/v1/studio/paintbox/fusion/s1/objects/vbad").status_code == 415
