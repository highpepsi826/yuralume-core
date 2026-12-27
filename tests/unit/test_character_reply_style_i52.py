"""Unit tests for I-52 (Track B): per-character Author's Note and reply-preference toggles."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.api.routes.character_reply_style import router as reply_style_router
from kokoro_link.application.services.character_reply_style_store import (
    character_reply_style_key,
    read_character_reply_style,
    write_character_reply_style,
)
from kokoro_link.infrastructure.prompt.character_reply_style import (
    MAX_AUTHOR_NOTE_CHARS,
    NSFW_LOCAL_MAX_AUTHOR_NOTE_CHARS,
    CharacterReplyStyleConfig,
    render_character_reply_style_lines,
)
from kokoro_link.infrastructure.prompt.sections.order import (
    PREFIX_BOUNDARY_SECTION,
    SECTION_ORDER,
)
from kokoro_link.infrastructure.repositories.in_memory_runtime_settings import (
    InMemoryRuntimeSettingsRepository,
)


def test_section_order_places_author_note_in_volatile_tail():
    idx_boundary = SECTION_ORDER.index(PREFIX_BOUNDARY_SECTION)
    idx_latest = SECTION_ORDER.index("latest_user_message")
    idx_note = SECTION_ORDER.index("author_note_and_preferences")
    idx_voice = SECTION_ORDER.index("character_voice_anchor")
    assert idx_boundary < idx_latest < idx_note < idx_voice


@pytest.mark.asyncio
async def test_reply_style_store_roundtrip_and_fail_soft():
    repo = InMemoryRuntimeSettingsRepository()
    # Empty default
    empty = await read_character_reply_style(repo, "char-1")
    assert empty.is_empty is True

    # Write with duplicate/unknown prefs and over-long note
    saved = await write_character_reply_style(
        repo,
        "char-1",
        CharacterReplyStyleConfig(
            author_note="  " + ("A" * 400) + "  ",
            preferences=("anti_cliche_bias", "no_godmoding", "bogus", "no_godmoding"),
            applies_to_nsfw=True,
        ),
    )
    assert len(saved.author_note) == MAX_AUTHOR_NOTE_CHARS
    assert saved.preferences == ("no_godmoding", "anti_cliche_bias")
    assert saved.applies_to_nsfw is True

    loaded = await read_character_reply_style(repo, "char-1")
    assert loaded == saved

    # Corrupt JSON degrades fail-soft
    await repo.set(character_reply_style_key("char-bad"), "{not-json")
    assert (await read_character_reply_style(repo, "char-bad")).is_empty is True


def test_render_respects_stage_only_and_nsfw_gating():
    assert render_character_reply_style_lines(CharacterReplyStyleConfig(), is_stage=True) == []

    cfg = CharacterReplyStyleConfig(
        author_note="保持輕柔安靜的節奏",
        preferences=("no_godmoding", "more_dialogue", "male_focus_otome"),
        applies_to_nsfw=False,
    )
    stage_lines = render_character_reply_style_lines(cfg, is_stage=True)
    assert any("對白" in line for line in stage_lines)
    assert any("作者註：保持輕柔安靜的節奏" in line for line in stage_lines)

    dm_lines = render_character_reply_style_lines(cfg, is_stage=False)
    assert not any("對白" in line for line in dm_lines)
    assert any("不代寫" in line or "絕不代寫" in line for line in dm_lines)

    # NSFW gated off by default
    assert render_character_reply_style_lines(cfg, is_stage=True, content_mode="nsfw") == []

    # NSFW opted in + local_friendly trims note and caps prefs to 2
    nsfw_cfg = CharacterReplyStyleConfig(
        author_note="語氣低沉溫柔。" * 30,
        preferences=("no_godmoding", "more_dialogue", "male_focus_otome"),
        applies_to_nsfw=True,
    )
    lean = render_character_reply_style_lines(
        nsfw_cfg, is_stage=True, content_mode="nsfw", nsfw_local_friendly=True,
    )
    # 1 header + 2 pref bullets + 1 note line
    assert len(lean) == 4
    note_line = lean[-1].removeprefix("- 作者註：")
    assert len(note_line) <= NSFW_LOCAL_MAX_AUTHOR_NOTE_CHARS


def test_reply_style_api_auth_and_roundtrip():
    class _FakeChar:
        def __init__(self, cid: str, user_id: str):
            self.id = cid
            self.user_id = user_id

    class _FakeCharService:
        def __init__(self):
            self._rows = {"c1": _FakeChar("c1", "u1"), "c2": _FakeChar("c2", "u2")}

        async def get_character_entity(self, cid: str, *, user_id: str | None = None):
            row = self._rows.get(cid)
            if row is None or (user_id is not None and row.user_id != user_id):
                return None
            return row

    class _FakeContainer:
        def __init__(self):
            self.runtime_settings_repository = InMemoryRuntimeSettingsRepository()
            self.character_service = _FakeCharService()

    app = FastAPI()
    app.include_router(reply_style_router, prefix="/api/v1")
    container = _FakeContainer()
    app.dependency_overrides[get_container] = lambda: container
    app.dependency_overrides[get_current_user_id] = lambda: "u1"
    client = TestClient(app)

    r_get = client.get("/api/v1/characters/c1/reply-style")
    assert r_get.status_code == 200
    body = r_get.json()
    assert body["author_note"] == ""
    assert len(body["catalog"]) == 7

    r_put = client.put(
        "/api/v1/characters/c1/reply-style",
        json={"author_note": "多一點幽默", "preferences": ["listen_first", "more_proactive"], "applies_to_nsfw": False},
    )
    assert r_put.status_code == 200
    assert r_put.json()["author_note"] == "多一點幽默"
    assert r_put.json()["preferences"] == ["more_proactive", "listen_first"]

    # Another user's character is rejected
    r_forbidden = client.get("/api/v1/characters/c2/reply-style")
    assert r_forbidden.status_code in (403, 404)


@pytest.mark.asyncio
async def test_load_reply_style_lines_accepts_real_presence_frames():
    from types import SimpleNamespace

    from kokoro_link.application.services.chat_service import ChatService
    from kokoro_link.domain.value_objects.platform import Platform
    from kokoro_link.domain.value_objects.presence_frame import PresenceFrame

    repo = InMemoryRuntimeSettingsRepository()
    await write_character_reply_style(
        repo,
        "c1",
        CharacterReplyStyleConfig(
            author_note="保持溫柔",
            preferences=("more_dialogue", "no_godmoding"),
            applies_to_nsfw=False,
        ),
    )
    stub = SimpleNamespace(_runtime_settings_repository=repo)

    web_stage_lines = await ChatService._load_reply_style_lines(
        stub,
        "c1",
        presence_frame=PresenceFrame.web_stage(),
        content_mode="normal",
        nsfw_local_friendly=False,
    )
    ext_stage_lines = await ChatService._load_reply_style_lines(
        stub,
        "c1",
        presence_frame=PresenceFrame.external_stage(platform=Platform.TELEGRAM),
        content_mode="normal",
        nsfw_local_friendly=False,
    )
    dm_lines = await ChatService._load_reply_style_lines(
        stub,
        "c1",
        presence_frame=PresenceFrame.web_dm(),
        content_mode="normal",
        nsfw_local_friendly=False,
    )

    assert any("對白" in line for line in web_stage_lines)
    assert any("對白" in line for line in ext_stage_lines)
    assert not any("對白" in line for line in dm_lines)
    assert any("不代寫" in line or "絕不代寫" in line for line in dm_lines)
