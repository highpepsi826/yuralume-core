"""Lightweight cross-process KV sharing for ``self_repetition_hint`` (I-45 C2).

Uses the existing ``app_runtime_settings`` table under the isolated prefix
``self_rep_hint:`` (outside ``site.*``, so it never triggers site-settings hot
reloads) — zero DB migration. Fail-soft on every read/write so an unavailable
KV store never blocks a chat turn or proactive tick.
"""

from __future__ import annotations

import logging
from typing import Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final = "self_rep_hint:"


def self_repetition_hint_key(character_id: str) -> str:
    return f"{_KEY_PREFIX}{character_id}"


async def read_shared_self_repetition_hint(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> str | None:
    if repo is None or not character_id:
        return None
    try:
        raw = await repo.get(self_repetition_hint_key(character_id))
    except Exception:
        _LOGGER.debug(
            "self_repetition_store: read failed character=%s",
            character_id,
            exc_info=True,
        )
        return None
    if not raw or not raw.strip():
        return None
    return raw.strip()


async def write_shared_self_repetition_hint(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    hint: str | None,
) -> None:
    if repo is None or not character_id:
        return
    try:
        await repo.set(self_repetition_hint_key(character_id), (hint or "").strip())
    except Exception:
        _LOGGER.debug(
            "self_repetition_store: write failed character=%s",
            character_id,
            exc_info=True,
        )
