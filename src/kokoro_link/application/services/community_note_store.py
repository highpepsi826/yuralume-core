"""Zero-migration KV store for in-chat interactive community notes (I-55)."""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final
from uuid import uuid4

from kokoro_link.contracts.clock import ensure_utc
from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)

_SETTINGS_PREFIX: Final[str] = "community_note_settings:"
_NOTES_PREFIX: Final[str] = "community_notes:"
MAX_NOTES_PER_CHARACTER: Final[int] = 30
MAX_BODY_CHARS: Final[int] = 800
MAX_REPLY_CHARS: Final[int] = 500
MAX_COMMENTS: Final[int] = 8
MAX_PLAYER_REPLIES: Final[int] = 30


def settings_key(character_id: str) -> str:
    return f"{_SETTINGS_PREFIX}{character_id.strip()}"


def notes_key(character_id: str) -> str:
    return f"{_NOTES_PREFIX}{character_id.strip()}"


@dataclass(frozen=True, slots=True)
class CommunityNoteSettings:
    enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"enabled": self.enabled}

    @classmethod
    def from_dict(cls, raw: object) -> "CommunityNoteSettings":
        if not isinstance(raw, Mapping):
            return cls()
        return cls(enabled=bool(raw.get("enabled", False)))


@dataclass(frozen=True, slots=True)
class NoteCommentResponse:
    id: str
    author: str
    text: str
    likes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "author": self.author, "text": self.text, "likes": self.likes}

    @classmethod
    def from_dict(cls, raw: object, fallback_id: str) -> "NoteCommentResponse | None":
        if not isinstance(raw, Mapping):
            return None
        author = str(raw.get("author") or "").strip()[:40]
        text = str(raw.get("text") or "").strip()[:MAX_REPLY_CHARS]
        if not author or not text:
            return None
        try:
            likes = max(0, min(99999, int(raw.get("likes", 0) or 0)))
        except (TypeError, ValueError):
            likes = 0
        return cls(
            id=str(raw.get("id") or fallback_id).strip()[:40],
            author=author,
            text=text,
            likes=likes,
        )


@dataclass(frozen=True, slots=True)
class NoteComment:
    id: str
    author: str
    text: str
    likes: int = 0
    responses: tuple[NoteCommentResponse, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "author": self.author,
            "text": self.text,
            "likes": self.likes,
            "responses": [r.to_dict() for r in self.responses],
        }

    @classmethod
    def from_dict(cls, raw: object, fallback_id: str) -> "NoteComment | None":
        if not isinstance(raw, Mapping):
            return None
        author = str(raw.get("author") or "").strip()[:40]
        text = str(raw.get("text") or "").strip()[:MAX_REPLY_CHARS]
        if not author or not text:
            return None
        try:
            likes = max(0, min(99999, int(raw.get("likes", 0) or 0)))
        except (TypeError, ValueError):
            likes = 0
        cid = str(raw.get("id") or fallback_id).strip()[:40]
        resps: list[NoteCommentResponse] = []
        raw_resps = raw.get("responses")
        if isinstance(raw_resps, list):
            for idx, item in enumerate(raw_resps[:5]):
                parsed = NoteCommentResponse.from_dict(item, f"{cid}r{idx + 1}")
                if parsed is not None:
                    resps.append(parsed)
        return cls(id=cid, author=author, text=text, likes=likes, responses=tuple(resps))


@dataclass(frozen=True, slots=True)
class NoteThreadReply:
    id: str
    floor_id: str
    author: str
    to: str
    text: str
    is_player: bool
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "floor_id": self.floor_id,
            "author": self.author,
            "to": self.to,
            "text": self.text,
            "is_player": self.is_player,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, raw: object) -> "NoteThreadReply | None":
        if not isinstance(raw, Mapping):
            return None
        rid = str(raw.get("id") or "").strip()
        text = str(raw.get("text") or "").strip()[:MAX_REPLY_CHARS]
        if not rid or not text:
            return None
        return cls(
            id=rid,
            floor_id=str(raw.get("floor_id") or "op").strip()[:40],
            author=str(raw.get("author") or "網友").strip()[:40],
            to=str(raw.get("to") or "").strip()[:40],
            text=text,
            is_player=bool(raw.get("is_player", False)),
            created_at=str(raw.get("created_at") or ""),
        )


@dataclass(frozen=True, slots=True)
class CommunityNote:
    id: str
    author: str
    title: str
    body: str
    cover: str = ""
    location: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)
    shares: int = 0
    world_mode: str = "modern"
    content_mode: str = "normal"
    created_at: str = ""
    comments: tuple[NoteComment, ...] = field(default_factory=tuple)
    player_replies: tuple[NoteThreadReply, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "author": self.author,
            "title": self.title,
            "cover": self.cover,
            "body": self.body,
            "location": self.location,
            "tags": list(self.tags),
            "shares": self.shares,
            "world_mode": self.world_mode,
            "content_mode": self.content_mode,
            "created_at": self.created_at,
            "comments": [c.to_dict() for c in self.comments],
            "player_replies": [r.to_dict() for r in self.player_replies],
        }

    @classmethod
    def from_dict(cls, raw: object) -> "CommunityNote | None":
        if not isinstance(raw, Mapping):
            return None
        author = str(raw.get("author") or "").strip()[:40]
        title = str(raw.get("title") or "").strip()[:80]
        body = str(raw.get("body") or "").strip()[:MAX_BODY_CHARS]
        if not author or not title or not body:
            return None
        nid = str(raw.get("id") or f"cn_{uuid4().hex[:12]}").strip()[:64]
        raw_tags = raw.get("tags")
        tags = (
            tuple(str(t).strip()[:20] for t in raw_tags if isinstance(t, str) and t.strip())[:6]
            if isinstance(raw_tags, list) else ()
        )
        try:
            shares = max(0, min(99999, int(raw.get("shares", 0) or 0)))
        except (TypeError, ValueError):
            shares = 0
        comments: list[NoteComment] = []
        raw_comments = raw.get("comments")
        if isinstance(raw_comments, list):
            for idx, item in enumerate(raw_comments[:MAX_COMMENTS]):
                parsed = NoteComment.from_dict(item, f"c{idx + 1}")
                if parsed is not None:
                    comments.append(parsed)
        replies: list[NoteThreadReply] = []
        raw_replies = raw.get("player_replies")
        if isinstance(raw_replies, list):
            for item in raw_replies[-MAX_PLAYER_REPLIES:]:
                parsed = NoteThreadReply.from_dict(item)
                if parsed is not None:
                    replies.append(parsed)
        world_mode = "world" if str(raw.get("world_mode") or "") == "world" else "modern"
        content_mode = "nsfw" if str(raw.get("content_mode") or "") == "nsfw" else "normal"
        return cls(
            id=nid,
            author=author,
            title=title,
            body=body,
            cover=str(raw.get("cover") or "").strip()[:60],
            location=str(raw.get("location") or "").strip()[:40],
            tags=tags,
            shares=shares,
            world_mode=world_mode,
            content_mode=content_mode,
            created_at=str(raw.get("created_at") or ""),
            comments=tuple(comments),
            player_replies=tuple(replies),
        )


async def read_community_note_settings(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> CommunityNoteSettings:
    if repo is None or not character_id.strip():
        return CommunityNoteSettings()
    try:
        raw = await repo.get(settings_key(character_id))
    except Exception:
        return CommunityNoteSettings()
    if not raw:
        return CommunityNoteSettings()
    try:
        return CommunityNoteSettings.from_dict(json.loads(raw))
    except Exception:
        return CommunityNoteSettings()


async def write_community_note_settings(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    settings: CommunityNoteSettings,
) -> CommunityNoteSettings:
    await repo.set(
        settings_key(character_id),
        json.dumps(settings.to_dict(), ensure_ascii=False, separators=(",", ":")),
    )
    return settings


async def read_community_notes(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> list[CommunityNote]:
    if repo is None or not character_id.strip():
        return []
    try:
        raw = await repo.get(notes_key(character_id))
    except Exception:
        return []
    if not raw:
        return []
    try:
        payload = json.loads(raw)
    except Exception:
        return []
    items = payload if isinstance(payload, list) else (payload.get("notes") if isinstance(payload, Mapping) else None)
    if not isinstance(items, list):
        return []
    out: list[CommunityNote] = []
    for entry in items:
        parsed = CommunityNote.from_dict(entry)
        if parsed is not None:
            out.append(parsed)
    return out


async def save_community_note(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    note: CommunityNote,
) -> CommunityNote:
    existing = await read_community_notes(repo, character_id)
    filtered = [n for n in existing if n.id != note.id]
    filtered.append(note)
    trimmed = filtered[-MAX_NOTES_PER_CHARACTER:]
    await repo.set(
        notes_key(character_id),
        json.dumps([n.to_dict() for n in trimmed], ensure_ascii=False, separators=(",", ":")),
    )
    return note


async def get_community_note(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    note_id: str,
) -> CommunityNote | None:
    for note in await read_community_notes(repo, character_id):
        if note.id == note_id:
            return note
    return None


async def append_community_note_replies(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    note_id: str,
    *,
    floor_id: str,
    target_author: str,
    player_author: str,
    player_text: str,
    npc_reply_text: str,
    now: datetime,
) -> CommunityNote | None:
    existing = await read_community_notes(repo, character_id)
    target_idx = next((i for i, n in enumerate(existing) if n.id == note_id), None)
    if target_idx is None:
        return None
    note = existing[target_idx]
    stamp = ensure_utc(now).isoformat()
    new_replies = list(note.player_replies)
    new_replies.append(NoteThreadReply(
        id=f"r_{uuid4().hex[:10]}",
        floor_id=floor_id.strip()[:40] or "op",
        author=(player_author or "玩家").strip()[:40],
        to=target_author.strip()[:40] or note.author,
        text=player_text.strip()[:MAX_REPLY_CHARS],
        is_player=True,
        created_at=stamp,
    ))
    if npc_reply_text.strip():
        new_replies.append(NoteThreadReply(
            id=f"r_{uuid4().hex[:10]}",
            floor_id=floor_id.strip()[:40] or "op",
            author=target_author.strip()[:40] or note.author,
            to=(player_author or "玩家").strip()[:40],
            text=npc_reply_text.strip()[:MAX_REPLY_CHARS],
            is_player=False,
            created_at=stamp,
        ))
    updated = CommunityNote(
        id=note.id,
        author=note.author,
        title=note.title,
        body=note.body,
        cover=note.cover,
        location=note.location,
        tags=note.tags,
        shares=note.shares,
        world_mode=note.world_mode,
        content_mode=note.content_mode,
        created_at=note.created_at,
        comments=note.comments,
        player_replies=tuple(new_replies[-MAX_PLAYER_REPLIES:]),
    )
    existing[target_idx] = updated
    await repo.set(
        notes_key(character_id),
        json.dumps([n.to_dict() for n in existing], ensure_ascii=False, separators=(",", ":")),
    )
    return updated
