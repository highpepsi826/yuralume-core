"""Helpers for delivering phone-style outbound messages.

Prompt rails ask external-channel replies to use blank lines as natural
IM breaks. The conversation history still stores one assistant turn, but
platform adapters should receive one ``OutboundMessage`` per visible bubble
so Telegram / LINE / Discord / WhatsApp feel like real messaging surfaces.
"""

from __future__ import annotations

import html
import re

from kokoro_link.contracts.messaging import ChannelAdapterPort, OutboundMessage
from kokoro_link.domain.value_objects.platform import Platform

_ACTION_NARRATION_RE = re.compile(r"(?<!\*)\*[^*\n]+\*(?!\*)")
_STAGE_ITALIC_SPAN_RE = re.compile(
    r"(?<!\*)\*([^\s*\n](?:[^*\n]*[^\s*\n])?)\*(?!\*)",
)
_STANDALONE_STAGE_ITALIC_LINE_RE = re.compile(
    r"^\*([^\s*\n](?:[^*\n]*[^\s*\n])?)\*$",
)
_WHATSAPP_ITALIC_RE = re.compile(
    r"(?<![A-Za-z0-9_/:])_([^\s_\n](?:[^_\n]*[^\s_\n])?)_(?![A-Za-z0-9_])",
)
_BLANK_LINE_RE = re.compile(r"(?:\r?\n[ \t]*){2,}")
_HORIZONTAL_WS_RE = re.compile(r"[^\S\r\n]+")

_STAGE_PLATFORM_LIMITS: dict[Platform, int] = {
    Platform.TELEGRAM: 4096,
    Platform.WHATSAPP: 4096,
    Platform.LINE: 5000,
    Platform.DISCORD: 2000,
}
_TELEGRAM_PRE_ESCAPE_CHUNK_LIMIT = 3000


def strip_action_narration(text: str) -> str:
    """Remove accidental single-line ``*action*`` spans from phone replies."""
    without_actions = _ACTION_NARRATION_RE.sub("", text or "")
    lines = [
        _HORIZONTAL_WS_RE.sub(" ", line).strip()
        for line in without_actions.splitlines()
    ]
    return "\n".join(lines)


def split_outbound_text_segments(text: str) -> tuple[str, ...]:
    """Split a phone-style reply into sendable text segments."""
    cleaned = strip_action_narration(text).strip()
    if not cleaned:
        return ()
    segments = tuple(
        segment.strip()
        for segment in _BLANK_LINE_RE.split(cleaned)
        if segment.strip()
    )
    return segments or (cleaned,)


def segment_outbound_message(
    message: OutboundMessage,
) -> tuple[OutboundMessage, ...]:
    """Expand one logical assistant reply into platform-send messages.

    Attachments stay on the final segment so external platforms do not
    duplicate images/files while the text still arrives as multiple chat
    bubbles. Attachment-only messages remain one send.

    ``reply_context`` rides the *first* segment only: reply affinity is
    single-use (LINE's replyToken dies after one call), so the opening
    bubble may go out on the platform's free reply path while the rest
    fall back to the normal send.
    """
    segments = split_outbound_text_segments(message.text)
    if not segments:
        if not message.attachments:
            return ()
        return (
            OutboundMessage(
                platform=message.platform,
                chat_ref=message.chat_ref,
                text="",
                credentials=message.credentials,
                attachments=message.attachments,
                locale=message.locale,
                reply_context=message.reply_context,
            ),
        )

    last_index = len(segments) - 1
    return tuple(
        OutboundMessage(
            platform=message.platform,
            chat_ref=message.chat_ref,
            text=segment,
            credentials=message.credentials,
            attachments=message.attachments if index == last_index else (),
            locale=message.locale,
            reply_context=message.reply_context if index == 0 else {},
        )
        for index, segment in enumerate(segments)
    )


async def send_segmented_outbound(
    adapter: ChannelAdapterPort,
    message: OutboundMessage,
) -> None:
    """Hand the whole segmented reply to the adapter as one batch.

    Batch-capable platforms (LINE) pack several bubbles into a single
    API call — the free reply call fits 5 message objects, so splitting
    the hand-over per bubble would burn push quota for every bubble
    past the first. Adapters without a batch endpoint deliver the
    batch sequentially, identical to the old per-segment loop.
    """
    segments = segment_outbound_message(message)
    if not segments:
        return
    await adapter.send_many(segments)


def normalize_whatsapp_stage_italics(text: str) -> str:
    """Convert WhatsApp ``_action_`` italics into canonical ``*action*``.

    Leaves URLs and snake_case identifiers (``foo_bar``) untouched.
    """
    if not text or "_" not in text:
        return text
    return _WHATSAPP_ITALIC_RE.sub(r"*\1*", text)


def format_stage_text_for_platform(
    text: str, platform: Platform,
) -> tuple[str, str | None]:
    """Render canonical ``*action*`` italics into the target platform format."""
    if platform == Platform.TELEGRAM:
        return _format_telegram_stage_html(text), "HTML"
    if platform == Platform.WHATSAPP:
        return _STAGE_ITALIC_SPAN_RE.sub(r"_\1_", text), None
    return text, None


def _format_telegram_stage_html(text: str) -> str:
    """Format canonical ``*action*`` spans for Telegram readability.

    CJK system fonts in Telegram render bare ``<i>`` nearly identical to
    upright text, so standalone action lines use Telegram's native quote
    block (``<blockquote><i>...</i></blockquote>``) and inline action spans
    on mixed lines use full-width parentheses inside ``<i>（...）</i>``.
    """
    formatted_lines: list[str] = []
    for line in text.split("\n"):
        standalone = _STANDALONE_STAGE_ITALIC_LINE_RE.fullmatch(line.strip())
        if standalone:
            escaped_inner = html.escape(standalone.group(1), quote=False)
            formatted_lines.append(f"<blockquote><i>{escaped_inner}</i></blockquote>")
            continue

        parts: list[str] = []
        cursor = 0
        for match in _STAGE_ITALIC_SPAN_RE.finditer(line):
            parts.append(html.escape(line[cursor : match.start()], quote=False))
            inner = match.group(1)
            escaped_inner = html.escape(inner, quote=False)
            if (inner.startswith("（") and inner.endswith("）")) or (
                inner.startswith("(") and inner.endswith(")")
            ):
                parts.append(f"<i>{escaped_inner}</i>")
            else:
                parts.append(f"<i>（{escaped_inner}）</i>")
            cursor = match.end()
        parts.append(html.escape(line[cursor:], quote=False))
        formatted_lines.append("".join(parts))
    return "\n".join(formatted_lines)


def split_stage_text_by_limit(text: str, max_chars: int) -> tuple[str, ...]:
    """Chunk long stage text only when exceeding ``max_chars``.

    Preserves paragraph breaks inside cohesive messages and falls back to
    single-line or hard slicing only for oversized single paragraphs.
    """
    cleaned = text.strip()
    if not cleaned:
        return ()
    if max_chars <= 0 or len(cleaned) <= max_chars:
        return (cleaned,)

    paragraphs = [p.strip() for p in _BLANK_LINE_RE.split(cleaned) if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        if len(para) <= max_chars:
            candidate = f"{current}\n\n{para}" if current else para
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                current = para
            continue

        if current:
            chunks.append(current)
            current = ""
        for piece in _split_oversized_paragraph(para, max_chars):
            if not current:
                current = piece
            elif len(f"{current}\n{piece}") <= max_chars:
                current = f"{current}\n{piece}"
            else:
                chunks.append(current)
                current = piece

    if current:
        chunks.append(current)
    return tuple(chunks)


def _split_oversized_paragraph(paragraph: str, max_chars: int) -> list[str]:
    pieces: list[str] = []
    lines = paragraph.splitlines()
    current = ""
    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue
        if len(line) <= max_chars:
            candidate = f"{current}\n{line}" if current else line
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    pieces.append(current)
                current = line
            continue
        if current:
            pieces.append(current)
            current = ""
        for idx in range(0, len(line), max_chars):
            pieces.append(line[idx : idx + max_chars])
    if current:
        pieces.append(current)
    return pieces


def prepare_stage_outbound_messages(
    message: OutboundMessage,
) -> tuple[OutboundMessage, ...]:
    """Format a co-presence (``stage``) reply without stripping ``*action*``.

    Keeps the entire turn in one cohesive message unless it exceeds the
    platform's character ceiling, and formats canonical ``*action*`` spans
    to native platform italics (Telegram HTML ``<i>...</i>``; WhatsApp
    ``_..._``; Discord/LINE canonical ``*...*``).
    """
    cleaned = (message.text or "").strip()
    if not cleaned:
        if not message.attachments:
            return ()
        return (
            OutboundMessage(
                platform=message.platform,
                chat_ref=message.chat_ref,
                text="",
                credentials=message.credentials,
                attachments=message.attachments,
                locale=message.locale,
                reply_context=message.reply_context,
            ),
        )

    hard_limit = _STAGE_PLATFORM_LIMITS.get(message.platform, 4096)
    target_limit = (
        _TELEGRAM_PRE_ESCAPE_CHUNK_LIMIT
        if message.platform == Platform.TELEGRAM
        else hard_limit
    )
    rendered_pairs = _chunk_and_format_stage_text(
        cleaned,
        platform=message.platform,
        target_limit=target_limit,
        hard_limit=hard_limit,
    )
    last_index = len(rendered_pairs) - 1
    return tuple(
        OutboundMessage(
            platform=message.platform,
            chat_ref=message.chat_ref,
            text=rendered_text,
            credentials=message.credentials,
            attachments=message.attachments if index == last_index else (),
            locale=message.locale,
            reply_context=message.reply_context if index == 0 else {},
            parse_mode=parse_mode,
        )
        for index, (rendered_text, parse_mode) in enumerate(rendered_pairs)
    )


def _chunk_and_format_stage_text(
    text: str,
    *,
    platform: Platform,
    target_limit: int,
    hard_limit: int,
) -> list[tuple[str, str | None]]:
    rendered: list[tuple[str, str | None]] = []
    for raw_chunk in split_stage_text_by_limit(text, target_limit):
        formatted, parse_mode = format_stage_text_for_platform(raw_chunk, platform)
        if len(formatted) <= hard_limit or len(raw_chunk) <= 1:
            rendered.append((formatted, parse_mode))
            continue
        smaller_limit = max(256, len(raw_chunk) // 2)
        if smaller_limit >= target_limit:
            smaller_limit = max(1, len(raw_chunk) // 2)
        rendered.extend(
            _chunk_and_format_stage_text(
                raw_chunk,
                platform=platform,
                target_limit=smaller_limit,
                hard_limit=hard_limit,
            ),
        )
    return rendered


async def send_stage_outbound(
    adapter: ChannelAdapterPort,
    message: OutboundMessage,
) -> None:
    """Deliver a co-presence (``stage``) message without stripping ``*action*``."""
    segments = prepare_stage_outbound_messages(message)
    if not segments:
        return
    await adapter.send_many(segments)
