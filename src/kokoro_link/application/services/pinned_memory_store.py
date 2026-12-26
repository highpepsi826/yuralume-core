"""Zero-migration KV store for player-pinned memory excerpts (I-51 Phase 1).

Stores up to 3 curated excerpts (max 200 chars each) per character under
``pinned_excerpts:{character_id}`` in ``app_runtime_settings``.

**HARD NSFW invariant (docs/atlas/invariants.md §A):**
Every excerpt records its write-time ``content_mode`` (copied from the source
message when available — never inferred from text). On NORMAL / frontier turns
(``content_tolerance != CONTENT_TOLERANCE_COMMUNITY``), any excerpt with
``content_mode == "nsfw"`` MUST be filtered out before prompt rendering.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Final
from uuid import uuid4

from kokoro_link.contracts.clock import ensure_utc
from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort
from kokoro_link.domain.value_objects.content_flow import (
    CONTENT_TOLERANCE_COMMUNITY,
)

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final[str] = "pinned_excerpts:"

MAX_PINNED_EXCERPTS: Final[int] = 3
MAX_PINNED_EXCERPT_CHARS: Final[int] = 200
_ALLOWED_CONTENT_MODES: Final[frozenset[str]] = frozenset({"normal", "nsfw"})


def pinned_excerpts_key(character_id: str) -> str:
    return f"{_KEY_PREFIX}{character_id.strip()}"


def _normalize_mode(raw: object) -> str:
    text = str(raw or "").strip().lower()
    return text if text in _ALLOWED_CONTENT_MODES else "normal"


@dataclass(frozen=True, slots=True)
class PinnedMemoryExcerpt:
    id: str
    content: str
    source_message_id: str | None
    content_mode: str
    created_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "content": self.content,
            "source_message_id": self.source_message_id,
            "content_mode": _normalize_mode(self.content_mode),
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, raw: object) -> "PinnedMemoryExcerpt | None":
        if not isinstance(raw, Mapping):
            return None
        content = str(raw.get("content") or "").strip()[:MAX_PINNED_EXCERPT_CHARS]
        excerpt_id = str(raw.get("id") or "").strip()
        if not content or not excerpt_id:
            return None
        src_raw = raw.get("source_message_id")
        src_id = str(src_raw).strip() if isinstance(src_raw, str) and src_raw.strip() else None
        return cls(
            id=excerpt_id,
            content=content,
            source_message_id=src_id,
            content_mode=_normalize_mode(raw.get("content_mode")),
            created_at=str(raw.get("created_at") or ""),
        )


def filter_pinned_excerpts_for_tolerance(
    excerpts: Iterable[PinnedMemoryExcerpt],
    *,
    content_tolerance: str,
) -> tuple[PinnedMemoryExcerpt, ...]:
    """Drop NSFW-tagged excerpts unless routed strictly to a community model."""
    allow_nsfw = (content_tolerance or "").strip().lower() == CONTENT_TOLERANCE_COMMUNITY
    if allow_nsfw:
        return tuple(excerpts)
    return tuple(item for item in excerpts if item.content_mode != "nsfw")


def render_pinned_memory_lines(
    excerpts: Iterable[PinnedMemoryExcerpt],
    *,
    content_tolerance: str,
) -> list[str]:
    visible = filter_pinned_excerpts_for_tolerance(
        excerpts, content_tolerance=content_tolerance,
    )
    if not visible:
        return []
    lines = ["【玩家收藏的重要回憶】"]
    for item in visible[:MAX_PINNED_EXCERPTS]:
        lines.append(f"- {item.content}")
    return lines


async def read_pinned_excerpts(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> list[PinnedMemoryExcerpt]:
    if repo is None or not character_id or not character_id.strip():
        return []
    key = pinned_excerpts_key(character_id)
    try:
        raw = await repo.get(key)
    except Exception:
        _LOGGER.debug("pinned_memory_store: read failed key=%s", key, exc_info=True)
        return []
    if not raw or not raw.strip():
        return []
    try:
        data = json.loads(raw)
    except Exception:
        _LOGGER.debug("pinned_memory_store: invalid JSON key=%s", key, exc_info=True)
        return []
    if not isinstance(data, list):
        return []
    out: list[PinnedMemoryExcerpt] = []
    for entry in data:
        parsed = PinnedMemoryExcerpt.from_dict(entry)
        if parsed is not None:
            out.append(parsed)
        if len(out) >= MAX_PINNED_EXCERPTS:
            break
    return out


async def _write_excerpts(
    repo: RuntimeSettingsRepositoryPort,
    character_id: str,
    items: list[PinnedMemoryExcerpt],
) -> None:
    key = pinned_excerpts_key(character_id)
    encoded = json.dumps([item.to_dict() for item in items], ensure_ascii=False)
    await repo.set(key, encoded)


async def add_pinned_excerpt(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    *,
    content: str,
    source_message_id: str | None = None,
    content_mode: str = "normal",
    now: datetime,
) -> tuple[PinnedMemoryExcerpt, list[PinnedMemoryExcerpt]]:
    """Pin an excerpt (deduplicates exact text; enforces ``MAX_PINNED_EXCERPTS``)."""
    trimmed = (content or "").strip()[:MAX_PINNED_EXCERPT_CHARS]
    if not trimmed:
        raise ValueError("excerpt content must be non-empty")
    existing = await read_pinned_excerpts(repo, character_id)
    for item in existing:
        if item.content == trimmed:
            return item, existing
    if len(existing) >= MAX_PINNED_EXCERPTS:
        raise ValueError(f"maximum {MAX_PINNED_EXCERPTS} pinned excerpts per character")
    created_iso = ensure_utc(now).isoformat()
    created = PinnedMemoryExcerpt(
        id=str(uuid4()),
        content=trimmed,
        source_message_id=(source_message_id or "").strip() or None,
        content_mode=_normalize_mode(content_mode),
        created_at=created_iso,
    )
    updated = [*existing, created]
    if repo is not None and character_id.strip():
        await _write_excerpts(repo, character_id, updated)
    return created, updated


async def delete_pinned_excerpt(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    excerpt_id: str,
) -> tuple[bool, list[PinnedMemoryExcerpt]]:
    existing = await read_pinned_excerpts(repo, character_id)
    filtered = [item for item in existing if item.id != excerpt_id]
    removed = len(filtered) != len(existing)
    if removed and repo is not None and character_id.strip():
        await _write_excerpts(repo, character_id, filtered)
    return removed, filtered


__all__ = [
    "MAX_PINNED_EXCERPTS",
    "MAX_PINNED_EXCERPT_CHARS",
    "PinnedMemoryExcerpt",
    "add_pinned_excerpt",
    "delete_pinned_excerpt",
    "filter_pinned_excerpts_for_tolerance",
    "pinned_excerpts_key",
    "read_pinned_excerpts",
    "render_pinned_memory_lines",
]
