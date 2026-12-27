"""Zero-migration KV store for LumeGram AI netizen comments (I-58).

Strictly isolated from ``feed_comments`` and ``memory_items`` so AI
passerby comments never trigger ``FeedCommentReplyService`` reply loops
or pollute long-term character memories.
"""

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

_SETTINGS_PREFIX: Final[str] = "feed_netizen_settings:"
_COMMENTS_PREFIX: Final[str] = "feed_netizens:"
MAX_POSTS_PER_CHARACTER: Final[int] = 40
MAX_COMMENTS_PER_POST: Final[int] = 4
MAX_REPLIES_PER_COMMENT: Final[int] = 20
MAX_TEXT_CHARS: Final[int] = 500


def settings_key(character_id: str) -> str:
    return f"{_SETTINGS_PREFIX}{character_id.strip()}"


def comments_key(character_id: str) -> str:
    return f"{_COMMENTS_PREFIX}{character_id.strip()}"


@dataclass(frozen=True, slots=True)
class FeedNetizenSettings:
    enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"enabled": self.enabled}

    @classmethod
    def from_dict(cls, raw: object) -> "FeedNetizenSettings":
        if not isinstance(raw, Mapping):
            return cls()
        return cls(enabled=bool(raw.get("enabled", False)))


@dataclass(frozen=True, slots=True)
class NetizenReply:
    id: str
    author: str
    is_player: bool
    to: str
    text: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "author": self.author,
            "is_player": self.is_player,
            "to": self.to,
            "text": self.text,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, raw: object) -> "NetizenReply | None":
        if not isinstance(raw, Mapping):
            return None
        rid = str(raw.get("id") or "").strip()
        text = str(raw.get("text") or "").strip()[:MAX_TEXT_CHARS]
        if not rid or not text:
            return None
        return cls(
            id=rid,
            author=str(raw.get("author") or "網友").strip()[:40],
            is_player=bool(raw.get("is_player", False)),
            to=str(raw.get("to") or "").strip()[:40],
            text=text,
            created_at=str(raw.get("created_at") or ""),
        )


@dataclass(frozen=True, slots=True)
class NetizenComment:
    id: str
    author: str
    handle_hint: str
    text: str
    likes: int = 0
    character_reply: str = ""
    replies: tuple[NetizenReply, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "author": self.author,
            "handle_hint": self.handle_hint,
            "text": self.text,
            "likes": self.likes,
            "character_reply": self.character_reply,
            "replies": [r.to_dict() for r in self.replies],
        }

    @classmethod
    def from_dict(cls, raw: object) -> "NetizenComment | None":
        if not isinstance(raw, Mapping):
            return None
        cid = str(raw.get("id") or "").strip()
        author = str(raw.get("author") or "").strip()[:40]
        text = str(raw.get("text") or "").strip()[:MAX_TEXT_CHARS]
        if not cid or not author or not text:
            return None
        try:
            likes = max(0, min(99999, int(raw.get("likes", 0) or 0)))
        except (TypeError, ValueError):
            likes = 0
        replies_raw = raw.get("replies")
        replies: list[NetizenReply] = []
        if isinstance(replies_raw, list):
            for entry in replies_raw[-MAX_REPLIES_PER_COMMENT:]:
                parsed = NetizenReply.from_dict(entry)
                if parsed is not None:
                    replies.append(parsed)
        return cls(
            id=cid,
            author=author,
            handle_hint=str(raw.get("handle_hint") or "").strip()[:40],
            text=text,
            likes=likes,
            character_reply=str(raw.get("character_reply") or "").strip()[:300],
            replies=tuple(replies),
        )


@dataclass(frozen=True, slots=True)
class PostNetizenThread:
    post_id: str
    generated_at: str
    world_mode: str
    comments: tuple[NetizenComment, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "world_mode": self.world_mode,
            "comments": [c.to_dict() for c in self.comments],
        }

    @classmethod
    def from_dict(cls, post_id: str, raw: object) -> "PostNetizenThread | None":
        if not isinstance(raw, Mapping):
            return None
        comments_raw = raw.get("comments")
        comments: list[NetizenComment] = []
        if isinstance(comments_raw, list):
            for entry in comments_raw[:MAX_COMMENTS_PER_POST]:
                parsed = NetizenComment.from_dict(entry)
                if parsed is not None:
                    comments.append(parsed)
        world_mode = "world" if str(raw.get("world_mode") or "") == "world" else "modern"
        return cls(
            post_id=post_id,
            generated_at=str(raw.get("generated_at") or ""),
            world_mode=world_mode,
            comments=tuple(comments),
        )


async def read_feed_netizen_settings(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> FeedNetizenSettings:
    if repo is None or not character_id.strip():
        return FeedNetizenSettings()
    try:
        raw = await repo.get(settings_key(character_id))
    except Exception:
        _LOGGER.debug("feed_netizen_store: read settings failed", exc_info=True)
        return FeedNetizenSettings()
    if not raw:
        return FeedNetizenSettings()
    try:
        return FeedNetizenSettings.from_dict(json.loads(raw))
    except Exception:
        return FeedNetizenSettings()


async def write_feed_netizen_settings(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    settings: FeedNetizenSettings,
) -> FeedNetizenSettings:
    await repo.set(
        settings_key(character_id),
        json.dumps(settings.to_dict(), ensure_ascii=False, separators=(",", ":")),
    )
    return settings


async def _load_all_posts(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> dict[str, PostNetizenThread]:
    if repo is None or not character_id.strip():
        return {}
    try:
        raw = await repo.get(comments_key(character_id))
    except Exception:
        _LOGGER.debug("feed_netizen_store: read comments failed", exc_info=True)
        return {}
    if not raw:
        return {}
    try:
        payload = json.loads(raw)
    except Exception:
        return {}
    posts_raw = payload.get("posts") if isinstance(payload, Mapping) else None
    if not isinstance(posts_raw, Mapping):
        return {}
    out: dict[str, PostNetizenThread] = {}
    for pid, entry in posts_raw.items():
        parsed = PostNetizenThread.from_dict(str(pid), entry)
        if parsed is not None:
            out[str(pid)] = parsed
    return out


async def _save_all_posts(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    posts: dict[str, PostNetizenThread],
) -> None:
    # Rolling cap: keep newest MAX_POSTS_PER_CHARACTER by generated_at.
    if len(posts) > MAX_POSTS_PER_CHARACTER:
        ordered = sorted(
            posts.values(),
            key=lambda p: p.generated_at,
            reverse=True,
        )[:MAX_POSTS_PER_CHARACTER]
        posts = {p.post_id: p for p in ordered}
    await repo.set(
        comments_key(character_id),
        json.dumps(
            {"posts": {pid: thread.to_dict() for pid, thread in posts.items()}},
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    )


async def read_post_netizen_thread(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    post_id: str,
) -> PostNetizenThread | None:
    posts = await _load_all_posts(repo, character_id)
    return posts.get(post_id)


async def save_post_netizen_thread(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    thread: PostNetizenThread,
) -> PostNetizenThread:
    posts = await _load_all_posts(repo, character_id)
    posts[thread.post_id] = thread
    await _save_all_posts(repo, character_id, posts)
    return thread


async def append_netizen_replies(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    post_id: str,
    comment_id: str,
    *,
    player_author: str,
    player_text: str,
    netizen_reply_text: str,
    now: datetime,
) -> PostNetizenThread | None:
    posts = await _load_all_posts(repo, character_id)
    thread = posts.get(post_id)
    if thread is None:
        return None
    stamp = ensure_utc(now).isoformat()
    updated_comments: list[NetizenComment] = []
    found = False
    for comment in thread.comments:
        if comment.id != comment_id:
            updated_comments.append(comment)
            continue
        found = True
        new_replies = list(comment.replies)
        new_replies.append(NetizenReply(
            id=f"nr_{uuid4().hex[:10]}",
            author=(player_author or "玩家").strip()[:40],
            is_player=True,
            to=comment.author,
            text=player_text.strip()[:MAX_TEXT_CHARS],
            created_at=stamp,
        ))
        if netizen_reply_text.strip():
            new_replies.append(NetizenReply(
                id=f"nr_{uuid4().hex[:10]}",
                author=comment.author,
                is_player=False,
                to=(player_author or "玩家").strip()[:40],
                text=netizen_reply_text.strip()[:MAX_TEXT_CHARS],
                created_at=stamp,
            ))
        updated_comments.append(NetizenComment(
            id=comment.id,
            author=comment.author,
            handle_hint=comment.handle_hint,
            text=comment.text,
            likes=comment.likes,
            character_reply=comment.character_reply,
            replies=tuple(new_replies[-MAX_REPLIES_PER_COMMENT:]),
        ))
    if not found:
        return None
    new_thread = PostNetizenThread(
        post_id=thread.post_id,
        generated_at=thread.generated_at,
        world_mode=thread.world_mode,
        comments=tuple(updated_comments),
    )
    posts[post_id] = new_thread
    await _save_all_posts(repo, character_id, posts)
    return new_thread
