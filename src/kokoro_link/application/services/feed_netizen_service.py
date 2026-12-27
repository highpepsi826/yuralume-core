"""AI netizen/passerby comment generator for LumeGram posts (I-58).

Hard invariants:
- Reads ONLY public post content (``post.content_text``, ``post.kind``),
  character public name, and short public persona/speaking_style — NEVER
  chat history, private memories, or NSFW transcripts.
- Never writes to ``feed_comments`` or ``memory_items``.
- Background auto-generation runs ONLY on non-metered self-host setups
  under ``P4_BACKGROUND_MAINTENANCE``, fail-soft.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from uuid import uuid4

from kokoro_link.application.services.feature_keys import (
    FEATURE_FEED_NETIZEN_COMMENTS,
    FEATURE_FEED_NETIZEN_REPLY,
)
from kokoro_link.application.services.feed_netizen_store import (
    MAX_COMMENTS_PER_POST,
    MAX_TEXT_CHARS,
    NetizenComment,
    PostNetizenThread,
    append_netizen_replies,
    read_feed_netizen_settings,
    read_post_netizen_thread,
    save_post_netizen_thread,
)
from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.contracts.active_llm import ActiveLLMProviderPort
from kokoro_link.contracts.clock import ClockPort, ensure_utc
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    resource_priority_scope,
)
from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.feed_post import FeedPost
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.infrastructure.time.system_clock import SystemClock

_LOGGER = logging.getLogger(__name__)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _world_mode_for(character: Character) -> str:
    return "modern" if bool(getattr(character, "world_awareness_enabled", True)) else "world"


def _parse_comments_json(raw: str) -> list[NetizenComment]:
    cleaned = (raw or "").strip()
    if cleaned.startswith("```"):
        cleaned = _FENCE_RE.sub("", cleaned).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        data = json.loads(cleaned[start : end + 1])
    except Exception:
        return []
    raw_list = data.get("comments") if isinstance(data, dict) else None
    if not isinstance(raw_list, list):
        return []
    out: list[NetizenComment] = []
    for entry in raw_list[:MAX_COMMENTS_PER_POST]:
        if not isinstance(entry, dict):
            continue
        author = str(entry.get("author") or "").strip()[:40]
        text = str(entry.get("text") or "").strip()[:MAX_TEXT_CHARS]
        if not author or not text:
            continue
        try:
            likes = max(0, min(99999, int(entry.get("likes", 0) or 0)))
        except (TypeError, ValueError):
            likes = 0
        out.append(NetizenComment(
            id=f"nc_{uuid4().hex[:10]}",
            author=author,
            handle_hint=str(entry.get("handle_hint") or "").strip()[:40],
            text=text,
            likes=likes,
            character_reply=str(entry.get("character_reply") or "").strip()[:300],
            replies=(),
        ))
    return out


class FeedNetizenService:
    def __init__(
        self,
        *,
        active_llm: ActiveLLMProviderPort | None,
        runtime_settings_repository: RuntimeSettingsRepositoryPort | None,
        clock: ClockPort | None = None,
        cloud_billing_active: bool = False,
        allow_character_reply: bool = True,
    ) -> None:
        self._active_llm = active_llm
        self._kv = runtime_settings_repository
        self._clock = clock or SystemClock()
        self._cloud_billing_active = bool(cloud_billing_active)
        self._allow_character_reply = bool(allow_character_reply)

    def _now(self) -> datetime:
        return ensure_utc(self._clock.now())

    async def get_thread(self, character_id: str, post_id: str) -> PostNetizenThread | None:
        return await read_post_netizen_thread(self._kv, character_id, post_id)

    async def generate_for_post(
        self,
        *,
        post: FeedPost,
        character: Character,
        force: bool = False,
        is_background: bool = False,
    ) -> PostNetizenThread | None:
        if self._kv is None or self._active_llm is None:
            return None
        settings = await read_feed_netizen_settings(self._kv, character.id)
        if is_background:
            if not settings.enabled or self._cloud_billing_active:
                return None
        if not force:
            existing = await read_post_netizen_thread(self._kv, character.id, post.id)
            if existing is not None:
                return existing

        world_mode = _world_mode_for(character)
        resolver = ModelResolver(
            provider=self._active_llm,
            feature_key=FEATURE_FEED_NETIZEN_COMMENTS,
        )
        if await resolver.is_fake(character=character):
            return None

        system_prompt = get_default_loader().raw("feed/netizen_comments")
        public_style = str(getattr(character, "speaking_style", "") or "")[:160]
        public_personality = str(getattr(character, "personality", "") or "")[:160]
        payload = {
            "world_mode": world_mode,
            "allow_character_reply": self._allow_character_reply,
            "character_name": character.name,
            "character_public_personality": public_personality,
            "character_speaking_style": public_style,
            "post_kind": getattr(post.kind, "value", str(post.kind)),
            "post_content": (post.content_text or "")[:1000],
        }
        user_prompt = json.dumps(payload, ensure_ascii=False)

        try:
            if is_background:
                with resource_priority_scope(ResourcePriority.P4_BACKGROUND_MAINTENANCE):
                    raw = await resolver.generate(
                        user_prompt,
                        character=character,
                        system_prompt=system_prompt,
                    )
            else:
                raw = await resolver.generate(
                    user_prompt,
                    character=character,
                    system_prompt=system_prompt,
                )
        except Exception:
            _LOGGER.debug(
                "feed_netizen_service: generation failed post=%s",
                post.id,
                exc_info=True,
            )
            return None

        comments = _parse_comments_json(raw)
        if not comments:
            return None
        # Enforce at most 1 character_reply across the batch (Q3=A).
        seen_char_reply = False
        normalized: list[NetizenComment] = []
        for c in comments:
            char_reply = c.character_reply if self._allow_character_reply else ""
            if char_reply and seen_char_reply:
                char_reply = ""
            elif char_reply:
                seen_char_reply = True
            normalized.append(NetizenComment(
                id=c.id,
                author=c.author,
                handle_hint=c.handle_hint,
                text=c.text,
                likes=c.likes,
                character_reply=char_reply,
                replies=(),
            ))

        thread = PostNetizenThread(
            post_id=post.id,
            generated_at=self._now().isoformat(),
            world_mode=world_mode,
            comments=tuple(normalized),
        )
        return await save_post_netizen_thread(self._kv, character.id, thread)

    async def reply_to_netizen(
        self,
        *,
        post: FeedPost,
        character: Character,
        comment_id: str,
        player_name: str,
        text: str,
    ) -> PostNetizenThread:
        if self._kv is None:
            raise RuntimeError("runtime settings store not wired")
        thread = await read_post_netizen_thread(self._kv, character.id, post.id)
        if thread is None:
            raise KeyError("Netizen comment thread not found")
        target = next((c for c in thread.comments if c.id == comment_id), None)
        if target is None:
            raise KeyError("Netizen comment not found")

        reply_text = ""
        if self._active_llm is not None:
            resolver = ModelResolver(
                provider=self._active_llm,
                feature_key=FEATURE_FEED_NETIZEN_REPLY,
            )
            if not await resolver.is_fake(character=character):
                system_prompt = get_default_loader().raw("feed/netizen_reply")
                convo = {
                    "world_mode": thread.world_mode,
                    "post_content": (post.content_text or "")[:1000],
                    "your_nickname": target.author,
                    "your_role": target.handle_hint,
                    "your_original_comment": target.text,
                    "recent_replies": [
                        {"author": r.author, "to": r.to, "text": r.text}
                        for r in target.replies[-6:]
                    ],
                    "player_name": (player_name or "玩家")[:40],
                    "player_message": text.strip()[:MAX_TEXT_CHARS],
                }
                try:
                    raw = await resolver.generate(
                        json.dumps(convo, ensure_ascii=False),
                        character=character,
                        system_prompt=system_prompt,
                    )
                    reply_text = (raw or "").strip()[:MAX_TEXT_CHARS]
                except Exception:
                    _LOGGER.debug(
                        "feed_netizen_service: reply failed post=%s comment=%s",
                        post.id,
                        comment_id,
                        exc_info=True,
                    )
                    reply_text = ""

        updated = await append_netizen_replies(
            self._kv,
            character.id,
            post.id,
            comment_id,
            player_author=player_name,
            player_text=text,
            netizen_reply_text=reply_text,
            now=self._now(),
        )
        if updated is None:
            raise KeyError("Netizen comment not found")
        return updated
