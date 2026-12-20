"""Lightweight cross-process KV sharing for ``self_repetition_hint`` (I-45 C2 / Phase F).

Uses the existing ``app_runtime_settings`` table under the isolated prefix
``self_rep_hint:`` (outside ``site.*``, so it never triggers site-settings hot
reloads) — zero DB migration.

Phase F stores a small JSON envelope with creation timestamp and remaining
consumption count so a stale stylistic note can never linger indefinitely or
poison unrelated turns. Legacy plain-text values (pre-Phase F) are treated as
expired and ignored on read. Fail-soft on every read/write so an unavailable
KV store never blocks a chat turn.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from typing import Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final = "self_rep_hint:"
DEFAULT_HINT_TTL_SECONDS: Final = 45 * 60
DEFAULT_HINT_MAX_USES: Final = 2


def self_repetition_hint_key(character_id: str) -> str:
    return f"{_KEY_PREFIX}{character_id}"


def _epoch(now: datetime | None) -> float:
    return now.timestamp() if now is not None else time.time()


def _parse_envelope(raw: str | None) -> tuple[str, float, int] | None:
    if not raw or not raw.strip():
        return None
    stripped = raw.strip()
    if not stripped.startswith("{"):
        # Legacy plain-text hint written before Phase F TTL/decay: ignore.
        return None
    try:
        data = json.loads(stripped)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    hint = data.get("hint")
    created = data.get("created_at_epoch")
    remaining = data.get("remaining_uses")
    if not isinstance(hint, str) or not hint.strip():
        return None
    if not isinstance(created, (int, float)) or isinstance(created, bool):
        return None
    if not isinstance(remaining, int) or isinstance(remaining, bool):
        return None
    return hint.strip(), float(created), remaining


def _serialize_envelope(hint: str, created_at_epoch: float, remaining_uses: int) -> str:
    return json.dumps(
        {
            "hint": hint,
            "created_at_epoch": created_at_epoch,
            "remaining_uses": max(0, int(remaining_uses)),
        },
        ensure_ascii=False,
    )


async def read_shared_self_repetition_hint(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    *,
    now: datetime | None = None,
    ttl_seconds: float = DEFAULT_HINT_TTL_SECONDS,
    consume: bool = False,
) -> str | None:
    if repo is None or not character_id:
        return None
    key = self_repetition_hint_key(character_id)
    try:
        raw = await repo.get(key)
    except Exception:
        _LOGGER.debug(
            "self_repetition_store: read failed character=%s",
            character_id,
            exc_info=True,
        )
        return None
    parsed = _parse_envelope(raw)
    if parsed is None:
        return None
    hint, created_epoch, remaining = parsed
    now_epoch = _epoch(now)
    if remaining <= 0 or (now_epoch - created_epoch) > ttl_seconds:
        return None
    if consume:
        next_remaining = remaining - 1
        try:
            payload = (
                _serialize_envelope(hint, created_epoch, next_remaining)
                if next_remaining > 0
                else ""
            )
            await repo.set(key, payload)
        except Exception:
            _LOGGER.debug(
                "self_repetition_store: consume write failed character=%s",
                character_id,
                exc_info=True,
            )
    return hint


async def write_shared_self_repetition_hint(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    hint: str | None,
    *,
    now: datetime | None = None,
    max_uses: int = DEFAULT_HINT_MAX_USES,
) -> None:
    if repo is None or not character_id:
        return
    cleaned = (hint or "").strip()
    payload = (
        _serialize_envelope(cleaned, _epoch(now), max(1, int(max_uses)))
        if cleaned
        else ""
    )
    try:
        await repo.set(self_repetition_hint_key(character_id), payload)
    except Exception:
        _LOGGER.debug(
            "self_repetition_store: write failed character=%s",
            character_id,
            exc_info=True,
        )
