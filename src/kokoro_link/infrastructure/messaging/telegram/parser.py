"""Telegram Bot API Update -> ``InboundMessage``.

Text messages pass through as the user typed them. Photo messages get
folded into a placeholder + caption so the chat pipeline never drops
them silently — the character sees ``[使用者傳來一張圖片] {caption}``
and can reply coherently, even though we don't actually pipe the bytes
through a multimodal model yet. Edited messages, callback queries,
stickers, audio, documents, etc. still return ``None`` (skipped).

Reference: https://core.telegram.org/bots/api#update
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from kokoro_link.contracts.messaging import ParsedInbound
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.infrastructure.messaging.inbound_placeholders import (
    PHOTO_PLACEHOLDER as _PHOTO_PLACEHOLDER,
)


def parse_update(update: dict[str, Any]) -> ParsedInbound | None:
    message = update.get("message")
    if not isinstance(message, dict):
        return None

    if _is_bot_command(message):
        return None

    text = _resolve_text(message)
    if text is None:
        return None

    chat = message.get("chat")
    if not isinstance(chat, dict):
        return None
    chat_id = chat.get("id")
    if chat_id is None:
        return None

    sender = message.get("from")
    sender_id: Any = None
    if isinstance(sender, dict):
        sender_id = sender.get("id")
    # Channel posts have no ``from``; fall back to chat_id so sender_ref
    # is always populated.
    if sender_id is None:
        sender_id = chat_id

    message_id = message.get("message_id")
    if message_id is None:
        return None

    received_at = _parse_date(message.get("date"))
    photo_refs = _extract_photo_refs(message)

    return ParsedInbound(
        platform=Platform.TELEGRAM,
        chat_ref=str(chat_id),
        sender_ref=str(sender_id),
        text=text,
        # Telegram ``message_id`` is only unique within a chat, so combine
        # both to form a stable dedup key.
        platform_message_id=f"{chat_id}:{message_id}",
        received_at=received_at,
        photo_refs=photo_refs,
    )


def _extract_photo_refs(message: dict[str, Any]) -> tuple[str, ...]:
    """Pull the highest-resolution photo's ``file_id``.

    Telegram returns ``photo`` as a list of PhotoSize objects in
    ascending quality — the last item is the original upload. We only
    ever want one variant (all point at the same logical image), so
    the tuple has at most one entry."""
    photo = message.get("photo")
    if not isinstance(photo, list) or not photo:
        return ()
    last = photo[-1]
    if not isinstance(last, dict):
        return ()
    file_id = last.get("file_id")
    if not isinstance(file_id, str) or not file_id:
        return ()
    return (file_id,)


def _is_bot_command(message: dict[str, Any]) -> bool:
    """Detect Telegram bot commands (``/start``, ``/help``…) that should
    never reach the chat pipeline. Telegram tags command spans inside
    ``entities`` / ``caption_entities`` as ``type="bot_command"``; when
    the command starts at offset 0 the message is *addressed to the bot
    as a command*, not a piece of dialogue, so we drop it before it
    enters conversation history, memory extraction, or any prompt. The
    application's ``/pic`` command is the one deliberate exception: it
    must reach the chat service so the normal forced-image path can run.

    A trailing ``/start`` inside a regular sentence (offset > 0) is left
    alone — that's the user typing about a command, not invoking one."""
    for key in ("entities", "caption_entities"):
        entities = message.get(key)
        if not isinstance(entities, list):
            continue
        for entity in entities:
            if not isinstance(entity, dict):
                continue
            if entity.get("type") != "bot_command":
                continue
            if entity.get("offset", -1) == 0:
                command_text = message.get(
                    "text" if key == "entities" else "caption",
                )
                if isinstance(command_text, str):
                    command = command_text.split(maxsplit=1)[0]
                    command = command.split("@", maxsplit=1)[0].casefold()
                    if command == "/pic":
                        continue
                return True
    return False


def _resolve_text(message: dict[str, Any]) -> str | None:
    """Derive a text payload from a Telegram message.

    Plain text → return as-is (with Telegram italic entities reconstructed
    to canonical ``*...*`` markers). Photo → placeholder + caption (caption
    alone is ambiguous without the marker, since the model wouldn't
    know the user meant "this caption is about the picture I just
    attached"). Anything else → ``None`` so the caller drops it.
    """
    text = message.get("text")
    if isinstance(text, str) and text:
        return _apply_italic_entities(text, message.get("entities"))

    photo = message.get("photo")
    if isinstance(photo, list) and photo:
        caption = message.get("caption")
        if isinstance(caption, str) and caption.strip():
            formatted_caption = _apply_italic_entities(
                caption, message.get("caption_entities"),
            ).strip()
            return f"{_PHOTO_PLACEHOLDER} {formatted_caption}"
        return _PHOTO_PLACEHOLDER
    return None


def _apply_italic_entities(text: str, entities: Any) -> str:
    """Convert Telegram ``italic`` message entities into canonical ``*...*`` spans.

    Telegram Bot API measures ``offset`` and ``length`` in UTF-16 code units,
    where supplementary-plane characters (such as emojis) occupy 2 units.
    """
    if not text or not isinstance(entities, list) or not entities:
        return text

    utf16_to_py: list[int] = []
    for py_idx, ch in enumerate(text):
        utf16_to_py.append(py_idx)
        if ord(ch) > 0xFFFF:
            utf16_to_py.append(py_idx)
    utf16_to_py.append(len(text))
    max_utf16 = len(utf16_to_py) - 1

    spans: list[tuple[int, int]] = []
    for entity in entities:
        if not isinstance(entity, dict) or entity.get("type") != "italic":
            continue
        offset = entity.get("offset")
        length = entity.get("length")
        if (
            isinstance(offset, bool)
            or not isinstance(offset, int)
            or isinstance(length, bool)
            or not isinstance(length, int)
            or offset < 0
            or length <= 0
            or offset >= max_utf16
        ):
            continue
        end_utf16 = min(offset + length, max_utf16)
        start_py = utf16_to_py[offset]
        end_py = utf16_to_py[end_utf16]
        if end_py > start_py:
            spans.append((start_py, end_py))

    if not spans:
        return text

    spans.sort(key=lambda pair: (pair[0], pair[1]))
    parts: list[str] = []
    cursor = 0
    for start, end in spans:
        if start < cursor:
            continue
        parts.append(text[cursor:start])
        fragment = text[start:end]
        before_char = text[start - 1] if start > 0 else ""
        after_char = text[end] if end < len(text) else ""
        parts.append(
            _wrap_italic_fragment(
                fragment, before_char=before_char, after_char=after_char,
            ),
        )
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def _wrap_italic_fragment(
    fragment: str, *, before_char: str, after_char: str,
) -> str:
    if not fragment.strip():
        return fragment
    if "\n" not in fragment:
        return _wrap_single_line_italic(
            fragment, before_char=before_char, after_char=after_char,
        )
    lines = fragment.splitlines(keepends=True)
    last_idx = len(lines) - 1
    out: list[str] = []
    for idx, line in enumerate(lines):
        if line.endswith("\r\n"):
            body, eol = line[:-2], "\r\n"
        elif line.endswith("\n"):
            body, eol = line[:-1], "\n"
        else:
            body, eol = line, ""
        wrapped = _wrap_single_line_italic(
            body,
            before_char=before_char if idx == 0 else "",
            after_char=after_char if idx == last_idx else "",
        )
        out.append(f"{wrapped}{eol}")
    return "".join(out)


def _wrap_single_line_italic(
    fragment: str, *, before_char: str, after_char: str,
) -> str:
    stripped = fragment.strip()
    if not stripped:
        return fragment
    if (stripped.startswith("*") and stripped.endswith("*")) or (
        before_char == "*" and after_char == "*"
    ):
        return fragment
    leading = fragment[: len(fragment) - len(fragment.lstrip())]
    trailing = fragment[len(fragment.rstrip()) :]
    return f"{leading}*{stripped}*{trailing}"


def _parse_date(raw: Any) -> datetime:
    if isinstance(raw, int):
        return datetime.fromtimestamp(raw, tz=timezone.utc)
    return datetime.now(timezone.utc)
