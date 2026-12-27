"""Unit tests for I-55 in-chat interactive community notes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.api.routes.community_notes import router as community_notes_router
from kokoro_link.application.services.community_note_service import (
    CommunityNoteService,
    format_note_plain_text,
    parse_and_strip_share_note,
    render_recent_discussion_feedback,
)
from kokoro_link.application.services.community_note_store import (
    MAX_NOTES_PER_CHARACTER,
    CommunityNote,
    CommunityNoteSettings,
    save_community_note,
    write_community_note_settings,
)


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
        self.calls = 0

    async def resolve(self, feature_key=None, **kwargs):
        llm = self

        class _M:
            async def generate(self, prompt: str, **kw) -> str:
                llm.calls += 1
                val = llm.responses.pop(0)
                if isinstance(val, Exception):
                    raise val
                return val

        return _M()

    async def resolve_model_id(self, feature_key=None, **kwargs):
        return None

    async def is_fake(self, feature_key=None, **kwargs) -> bool:
        return False


def _char():
    return SimpleNamespace(id="c1", user_id="u1", name="凜", world_awareness_enabled=True)


def test_parse_and_strip_share_note_valid_and_malformed():
    valid_raw = (
        '你看這篇超好笑！<share_note>{"author":"吃瓜小王","title":"貓把路由器當暖爐",'
        '"cover":"網斷了","body":"回家發現網速歸零，結果兇手睡在上面。","location":"台北",'
        '"tags":["貓咪"],"shares":7,"comments":[{"author":"阿花","text":"我家也一樣","likes":3}]}</share_note>'
    )
    now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)
    cleaned, note = parse_and_strip_share_note(valid_raw, now=now)
    assert cleaned == "你看這篇超好笑！"
    assert "<share_note>" not in cleaned
    assert note is not None and note.title == "貓把路由器當暖爐"
    plain = format_note_plain_text(note)
    assert "貓把路由器當暖爐" in plain and "<share_note>" not in plain

    bad_raw = "哈哈<share_note>{broken json"
    bad_cleaned, bad_note = parse_and_strip_share_note(bad_raw)
    assert "<share_note>" not in bad_cleaned
    assert bad_note is None


@pytest.mark.asyncio
async def test_intent_router_skips_nsfw_and_single_slot_and_fails_safe():
    kv = _FakeKV()
    await write_community_note_settings(kv, "c1", CommunityNoteSettings(enabled=True))
    llm = _FakeLLM(["CHAT_AND_POST", RuntimeError("boom")])
    svc = CommunityNoteService(active_llm=llm, runtime_settings_repository=kv)

    assert await svc.classify_intent(
        recent_messages=(), latest_user_message="hi", character=_char(), content_mode="nsfw",
    ) == "CHAT"
    assert await svc.classify_intent(
        recent_messages=(), latest_user_message="hi", character=_char(), is_single_slot=True,
    ) == "CHAT"
    assert llm.calls == 0

    assert await svc.classify_intent(
        recent_messages=(), latest_user_message="有啥好玩的帖子", character=_char(),
    ) == "CHAT_AND_POST"
    assert await svc.classify_intent(
        recent_messages=(), latest_user_message="hi", character=_char(),
    ) == "CHAT"  # fail-safe on exception


@pytest.mark.asyncio
async def test_rolling_cap_and_feedback_label_and_limit():
    kv = _FakeKV()
    for i in range(MAX_NOTES_PER_CHARACTER + 4):
        await save_community_note(
            kv,
            "c1",
            CommunityNote(id=f"cn_{i}", author="A", title=f"Title {i}", body="body"),
        )
    stored = json.loads(kv.data["community_notes:c1"])
    assert len(stored) == MAX_NOTES_PER_CHARACTER
    assert stored[0]["id"] == "cn_4"

    # Feedback capped <= 500 chars and explicitly labeled fictional
    long_note = CommunityNote(
        id="cn_x",
        author="A",
        title="有趣貼文",
        body="b",
        player_replies=(),
    )
    assert render_recent_discussion_feedback([long_note]) == []
    svc = CommunityNoteService(
        active_llm=_FakeLLM(["哈哈對啊！"]),
        runtime_settings_repository=kv,
    )
    await svc.persist_note("c1", long_note)
    replied = await svc.reply_in_thread(
        character=_char(),
        note_id="cn_x",
        floor_id="op",
        target_author="A",
        player_name="小魚",
        text="x" * 300,
    )
    fb = render_recent_discussion_feedback([replied])
    assert fb and "虛構社群貼文素材" in fb[0] and len(fb[0]) <= 500


def test_community_notes_api_auth_and_roundtrip():
    kv = _FakeKV()
    svc = CommunityNoteService(active_llm=_FakeLLM(["接話"]), runtime_settings_repository=kv)

    class _FakeCharSvc:
        async def get_character_entity(self, cid, user_id=None):
            return _char() if (cid == "c1" and user_id == "u1") else None

    fake_container = SimpleNamespace(
        runtime_settings_repository=kv,
        character_service=_FakeCharSvc(),
        community_note_service=svc,
        operator_profile_service=None,
    )
    app = FastAPI()
    app.include_router(community_notes_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: fake_container
    app.dependency_overrides[get_current_user_id] = lambda: "u1"
    client = TestClient(app)

    assert client.get("/api/v1/characters/other/community-notes/settings").status_code == 404
    assert client.put("/api/v1/characters/c1/community-notes/settings", json={"enabled": True}).status_code == 200
    assert client.get("/api/v1/characters/c1/community-notes/settings").json()["enabled"] is True


@pytest.mark.asyncio
async def test_messaging_dispatcher_degrades_community_note_to_plain_text(
    monkeypatch: pytest.MonkeyPatch,
):
    from kokoro_link.domain.value_objects.platform import Platform
    from tests.unit._messaging_harness import (
        build_messaging_harness,
        create_character,
        create_telegram_account,
        make_inbound,
    )

    kv = _FakeKV()
    note_svc = CommunityNoteService(active_llm=None, runtime_settings_repository=kv)
    harness = build_messaging_harness()
    character = await create_character(harness)
    account = await create_telegram_account(harness, character_id=character.id)
    saved = await note_svc.persist_note(
        character.id,
        CommunityNote(id="cn_tg1", author="小貓", title="今日有趣分享", body="路由器好暖！"),
    )
    setattr(harness.chat_service, "_community_note_service", note_svc)

    note_att = SimpleNamespace(
        kind="community_note",
        url=f"/api/v1/characters/{character.id}/community-notes/{saved.id}",
        mime_type="application/json",
        caption=saved.title,
    )

    async def fake_send_message(_request):
        return SimpleNamespace(
            assistant_message=SimpleNamespace(
                content="你看這篇！",
                attachments=[note_att],
            ),
        )

    monkeypatch.setattr(harness.chat_service, "send_message", fake_send_message)

    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=account.id,
            chat_ref="tg-note-1",
            text="分享一下",
        ),
    )

    assert len(harness.telegram_adapter.sent) >= 1
    combined_text = "\n".join(m.text for m in harness.telegram_adapter.sent)
    assert "你看這篇！" in combined_text
    assert "今日有趣分享" in combined_text
    all_atts = [a for m in harness.telegram_adapter.sent for a in (m.attachments or ())]
    assert not any(getattr(a, "kind", None) == "community_note" for a in all_atts)
