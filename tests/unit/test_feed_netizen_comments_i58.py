"""Unit tests for I-58 LumeGram AI netizen comments (strictly isolated KV)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.api.routes.feed import router as feed_router
from kokoro_link.application.services.feed_netizen_service import FeedNetizenService
from kokoro_link.application.services.feed_netizen_store import (
    MAX_POSTS_PER_CHARACTER,
    FeedNetizenSettings,
    PostNetizenThread,
    save_post_netizen_thread,
    write_feed_netizen_settings,
)
from kokoro_link.domain.entities.feed_post import FeedPost
from kokoro_link.domain.value_objects.feed_kind import FeedKind
from kokoro_link.domain.value_objects.feed_source import FeedSource


class _FakeKV:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str) -> None:
        self.data[key] = value


class _FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.prompts: list[str] = []

    async def resolve(self, feature_key=None, **kwargs):
        llm = self

        class _M:
            async def generate(self, prompt: str, **kw) -> str:
                llm.prompts.append(prompt)
                return llm.responses.pop(0)

        return _M()

    async def resolve_model_id(self, feature_key=None, **kwargs):
        return None

    async def is_fake(self, feature_key=None, **kwargs) -> bool:
        return False


def _make_post(post_id: str = "post-1") -> FeedPost:
    return FeedPost.create(
        id=post_id,
        character_id="char-1",
        kind=FeedKind.DAILY,
        content_text="雨後的巷口咖啡店超安靜",
        source=FeedSource(kind="schedule", ref_id="act-1"),
        created_at=datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc),
    )


def _make_char(*, world_awareness_enabled: bool = True):
    return SimpleNamespace(
        id="char-1",
        user_id="user-a",
        name="凜",
        personality="溫柔細心",
        speaking_style="簡短自然",
        world_awareness_enabled=world_awareness_enabled,
    )


@pytest.mark.asyncio
async def test_generate_idempotent_world_adaptation_and_zero_privacy_leak():
    kv = _FakeKV()
    await write_feed_netizen_settings(kv, "char-1", FeedNetizenSettings(enabled=True))
    sample = json.dumps({
        "comments": [
            {"author": "路人A", "handle_hint": "鄰居", "text": "看起來好舒服", "likes": 5, "character_reply": "對啊"},
            {"author": "路人B", "handle_hint": "旅人", "text": "我也想去看看", "likes": 3, "character_reply": "這句不該留下"},
        ],
    }, ensure_ascii=False)
    llm = _FakeLLM([sample])
    svc = FeedNetizenService(active_llm=llm, runtime_settings_repository=kv)

    post = _make_post()
    char = _make_char(world_awareness_enabled=False)
    t1 = await svc.generate_for_post(post=post, character=char)
    assert t1 is not None
    assert t1.world_mode == "world"
    assert len(t1.comments) == 2
    # At most 1 character_reply retained
    assert sum(1 for c in t1.comments if c.character_reply) == 1
    # Zero private chat/memory fields passed to prompt
    sent = json.loads(llm.prompts[0])
    assert set(sent.keys()) <= {
        "world_mode", "allow_character_reply", "character_name",
        "character_public_personality", "character_speaking_style",
        "post_kind", "post_content",
    }

    # Idempotent: second call does not invoke LLM again
    t2 = await svc.generate_for_post(post=post, character=char)
    assert t2 is not None and len(llm.prompts) == 1


@pytest.mark.asyncio
async def test_cloud_billing_skips_background_auto_generation():
    kv = _FakeKV()
    await write_feed_netizen_settings(kv, "char-1", FeedNetizenSettings(enabled=True))
    llm = _FakeLLM([])
    svc = FeedNetizenService(
        active_llm=llm,
        runtime_settings_repository=kv,
        cloud_billing_active=True,
    )
    res = await svc.generate_for_post(post=_make_post(), character=_make_char(), is_background=True)
    assert res is None
    assert llm.prompts == []


@pytest.mark.asyncio
async def test_rolling_cap_evicts_oldest_posts():
    kv = _FakeKV()
    for i in range(MAX_POSTS_PER_CHARACTER + 5):
        await save_post_netizen_thread(
            kv,
            "char-1",
            PostNetizenThread(
                post_id=f"p-{i:03d}",
                generated_at=f"2026-12-27T00:{i:02d}:00+00:00",
                world_mode="modern",
                comments=(),
            ),
        )
    stored = json.loads(kv.data["feed_netizens:char-1"])["posts"]
    assert len(stored) == MAX_POSTS_PER_CHARACTER
    assert "p-000" not in stored
    assert f"p-{MAX_POSTS_PER_CHARACTER + 4:03d}" in stored


@pytest.mark.asyncio
async def test_reply_isolated_and_persisted():
    kv = _FakeKV()
    await write_feed_netizen_settings(kv, "char-1", FeedNetizenSettings(enabled=True))
    sample = json.dumps({
        "comments": [{"author": "貓奴阿明", "handle_hint": "咖啡師", "text": "哪家店！", "likes": 9}],
    }, ensure_ascii=False)
    llm = _FakeLLM([sample, "原來就在巷口，明天我也去！"])
    svc = FeedNetizenService(active_llm=llm, runtime_settings_repository=kv)
    thread = await svc.generate_for_post(post=_make_post(), character=_make_char())
    assert thread is not None
    cid = thread.comments[0].id
    updated = await svc.reply_to_netizen(
        post=_make_post(),
        character=_make_char(),
        comment_id=cid,
        player_name="小魚",
        text="就在車站後面",
    )
    replies = updated.comments[0].replies
    assert len(replies) == 2
    assert replies[0].is_player is True
    assert replies[1].is_player is False
    assert replies[1].author == "貓奴阿明"


def test_feed_netizen_routes_auth_and_isolation():
    kv = _FakeKV()
    post = _make_post()
    llm = _FakeLLM([json.dumps({"comments": [{"author": "A", "text": "好棒", "likes": 1}]})])
    svc = FeedNetizenService(active_llm=llm, runtime_settings_repository=kv)

    class _FakeCharSvc:
        async def get_character_entity(self, cid, user_id=None):
            if cid == "char-1" and user_id == "user-a":
                return _make_char()
            return None

    fake_container = SimpleNamespace(
        runtime_settings_repository=kv,
        feed_post_repository=SimpleNamespace(get=lambda pid: _async(post if pid == "post-1" else None)),
        feed_comment_repository=None,
        character_service=_FakeCharSvc(),
        feed_netizen_service=svc,
        operator_profile_service=None,
    )
    app = FastAPI()
    app.include_router(feed_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: fake_container
    app.dependency_overrides[get_current_user_id] = lambda: "user-a"
    client = TestClient(app)

    assert client.put("/api/v1/characters/char-1/feed/netizen-settings", json={"enabled": True}).status_code == 200
    assert client.get("/api/v1/feed/posts/missing/netizen-comments").status_code == 404
    gen = client.post("/api/v1/feed/posts/post-1/netizen-comments/generate")
    assert gen.status_code == 200
    assert len(gen.json()["comments"]) == 1


async def _async(val):
    return val
