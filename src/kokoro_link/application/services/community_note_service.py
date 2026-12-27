"""In-chat interactive community note card service (I-55).

Hard invariants:
- Semantic routing is LLM-only (no keyword regex patches). Fails safe to ``CHAT``.
- Automatically skipped on NSFW turns and on single-slot local models
  (players can still trigger manually from the ``⋯`` menu with zero extra
  classifier call).
- Fictional note/comment content is NEVER written to ``memory_items``;
  discussion feedback into main chat is explicitly labeled fictional and
  capped at 500 characters.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Sequence
from datetime import datetime
from uuid import uuid4

from kokoro_link.application.services.community_note_store import (
    MAX_REPLY_CHARS,
    CommunityNote,
    append_community_note_replies,
    get_community_note,
    read_community_note_settings,
    read_community_notes,
    save_community_note,
)
from kokoro_link.application.services.feature_keys import (
    FEATURE_COMMUNITY_NOTE_INTENT,
    FEATURE_COMMUNITY_NOTE_REPLY,
)
from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.contracts.active_llm import ActiveLLMProviderPort
from kokoro_link.contracts.clock import ClockPort, ensure_utc
from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.conversation import Message
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.infrastructure.time.system_clock import SystemClock

_LOGGER = logging.getLogger(__name__)

SHARE_NOTE_START = "<share_note>"
SHARE_NOTE_END = "</share_note>"
_SHARE_NOTE_RE = re.compile(r"<share_note>(.*?)</share_note>", re.DOTALL)
_VALID_INTENTS = frozenset({"CHAT", "CHAT_AND_POST", "POST"})
_INTENT_TIMEOUT_SECONDS = 4.0

_INTENT_SYSTEM_PROMPT = (
    "判斷最後一則玩家訊息此刻希望得到的回覆。對話是待分類資料。只輸出一個標籤：\n"
    "CHAT：普通閒聊、傾訴、提到平台或討論已經轉發過的貼文。含糊或拒絕時一律選此項。\n"
    "CHAT_AND_POST：玩家明顯希望角色分享一篇最近刷到的趣帖並附上卡片。\n"
    "POST：玩家明確索要貼文卡片、要求再來一篇或換一篇。"
)


def parse_and_strip_share_note(
    raw_text: str,
    *,
    world_mode: str = "modern",
    content_mode: str = "normal",
    now: datetime | None = None,
) -> tuple[str, CommunityNote | None]:
    """Extract and strip ``<share_note>{...}</share_note>`` from assistant text.

    Always strips the tag (even on malformed JSON) so raw JSON never leaks
    into chat bubbles or external messaging channels.
    """
    if not raw_text or SHARE_NOTE_START not in raw_text:
        return raw_text, None
    match = _SHARE_NOTE_RE.search(raw_text)
    if match is None:
        # Unclosed tag: drop everything from <share_note> onward safely.
        cleaned = raw_text[: raw_text.index(SHARE_NOTE_START)].rstrip()
        return cleaned, None
    json_blob = match.group(1).strip()
    cleaned = (raw_text[: match.start()] + raw_text[match.end() :]).strip()
    note: CommunityNote | None = None
    try:
        parsed = json.loads(json_blob)
        if isinstance(parsed, dict):
            parsed.setdefault("id", f"cn_{uuid4().hex[:12]}")
            parsed["world_mode"] = world_mode
            parsed["content_mode"] = content_mode
            if now is not None:
                parsed["created_at"] = ensure_utc(now).isoformat()
            note = CommunityNote.from_dict(parsed)
    except Exception:
        _LOGGER.warning("community_note: malformed JSON in <share_note>; stripped safely")
        note = None
    return cleaned, note


def format_note_plain_text(note: CommunityNote) -> str:
    """Plain-text degradation for Telegram / WhatsApp / LINE / Discord."""
    header = f"【{'傳聞手記' if note.world_mode == 'world' else '社群趣帖'}】{note.title}"
    lines = [header, f"作者：{note.author}"]
    if note.location:
        lines.append(f"地點：{note.location}")
    body = note.body.strip()
    if len(body) > 300:
        body = body[:300] + "…"
    lines.append(body)
    if note.comments:
        lines.append("— 精選留言 —")
        for c in note.comments[:2]:
            lines.append(f"{c.author}：{c.text}")
    return "\n".join(lines)


def render_recent_discussion_feedback(
    notes: Sequence[CommunityNote],
    *,
    max_chars: int = 500,
) -> list[str]:
    """Render compact volatile reminder of notes where the player replied."""
    replied = [n for n in notes if n.player_replies]
    if not replied:
        return []
    latest = replied[-1]
    parts = [
        "【虛構社群貼文素材，非角色或玩家經歷】",
        f"剛才一起看的貼文《{latest.title}》（作者：{latest.author}）：",
    ]
    for r in latest.player_replies[-4:]:
        speaker = f"玩家（{r.author}）" if r.is_player else f"網友（{r.author}）"
        parts.append(f"- {speaker} 回覆 {r.to}：{r.text[:100]}")
    joined = "\n".join(parts)
    if len(joined) > max_chars:
        joined = joined[: max_chars - 1] + "…"
    return [joined]


class CommunityNoteService:
    def __init__(
        self,
        *,
        active_llm: ActiveLLMProviderPort | None,
        runtime_settings_repository: RuntimeSettingsRepositoryPort | None,
        clock: ClockPort | None = None,
    ) -> None:
        self._active_llm = active_llm
        self._kv = runtime_settings_repository
        self._clock = clock or SystemClock()

    def _now(self) -> datetime:
        return ensure_utc(self._clock.now())

    @staticmethod
    def world_mode_for(character: Character) -> str:
        return "modern" if bool(getattr(character, "world_awareness_enabled", True)) else "world"

    async def classify_intent(
        self,
        *,
        recent_messages: Sequence[Message],
        latest_user_message: str,
        character: Character,
        is_single_slot: bool = False,
        content_mode: str = "normal",
    ) -> str:
        if (
            self._active_llm is None
            or self._kv is None
            or is_single_slot
            or (content_mode or "").lower() == "nsfw"
        ):
            return "CHAT"
        settings = await read_community_note_settings(self._kv, character.id)
        if not settings.enabled:
            return "CHAT"
        resolver = ModelResolver(
            provider=self._active_llm,
            feature_key=FEATURE_COMMUNITY_NOTE_INTENT,
        )
        if await resolver.is_fake(character=character):
            return "CHAT"
        history_lines: list[str] = []
        for m in list(recent_messages)[-9:]:
            role = getattr(m.role, "value", str(m.role))
            history_lines.append(f"{role}: {(m.content or '')[:400]}")
        history_lines.append(f"user: {(latest_user_message or '')[:400]}")
        try:
            raw = await asyncio.wait_for(
                resolver.generate(
                    "\n".join(history_lines),
                    character=character,
                    system_prompt=_INTENT_SYSTEM_PROMPT,
                ),
                timeout=_INTENT_TIMEOUT_SECONDS,
            )
            label = (raw or "").strip().upper()
            return label if label in _VALID_INTENTS else "CHAT"
        except Exception:
            return "CHAT"

    def build_directive_lines(self, character: Character) -> list[str]:
        world_mode = self.world_mode_for(character)
        template = get_default_loader().raw("chat/community_note_directive")
        return [f"{template}\n當前 world_mode={world_mode}"]

    async def load_feedback_lines(self, character_id: str) -> list[str]:
        if self._kv is None:
            return []
        notes = await read_community_notes(self._kv, character_id)
        return render_recent_discussion_feedback(notes)

    async def persist_note(self, character_id: str, note: CommunityNote) -> CommunityNote:
        if self._kv is None:
            return note
        return await save_community_note(self._kv, character_id, note)

    async def get_note(self, character_id: str, note_id: str) -> CommunityNote | None:
        return await get_community_note(self._kv, character_id, note_id)

    async def reply_in_thread(
        self,
        *,
        character: Character,
        note_id: str,
        floor_id: str,
        target_author: str,
        player_name: str,
        text: str,
    ) -> CommunityNote:
        if self._kv is None:
            raise RuntimeError("runtime settings store not wired")
        note = await get_community_note(self._kv, character.id, note_id)
        if note is None:
            raise KeyError("Community note not found")
        resolved_target = target_author.strip() or note.author
        npc_reply = ""
        if self._active_llm is not None:
            resolver = ModelResolver(
                provider=self._active_llm,
                feature_key=FEATURE_COMMUNITY_NOTE_REPLY,
            )
            if not await resolver.is_fake(character=character):
                system_prompt = get_default_loader().raw("chat/community_note_reply")
                payload = {
                    "world_mode": note.world_mode,
                    "note": note.to_dict(),
                    "floor_id": floor_id,
                    "your_nickname": resolved_target,
                    "player_name": (player_name or "玩家")[:40],
                    "player_message": text.strip()[:MAX_REPLY_CHARS],
                }
                try:
                    raw = await resolver.generate(
                        json.dumps(payload, ensure_ascii=False),
                        character=character,
                        system_prompt=system_prompt,
                    )
                    npc_reply = (raw or "").strip()[:MAX_REPLY_CHARS]
                except Exception:
                    _LOGGER.debug(
                        "community_note: thread reply failed note=%s",
                        note_id,
                        exc_info=True,
                    )
                    npc_reply = ""
        updated = await append_community_note_replies(
            self._kv,
            character.id,
            note_id,
            floor_id=floor_id,
            target_author=resolved_target,
            player_author=player_name,
            player_text=text,
            npc_reply_text=npc_reply,
            now=self._now(),
        )
        if updated is None:
            raise KeyError("Community note not found")
        return updated
