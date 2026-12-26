"""Zero-migration KV store for per-character reply style & Author's Note (I-52).

Uses the existing ``app_runtime_settings`` table under ``char_reply_style:``
(outside ``site.*``, so updates never trigger site-settings hot reloads).
"""

from __future__ import annotations

import json
import logging
from typing import Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort
from kokoro_link.infrastructure.prompt.character_reply_style import (
    CharacterReplyStyleConfig,
)

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final[str] = "char_reply_style:"


def character_reply_style_key(character_id: str) -> str:
    return f"{_KEY_PREFIX}{character_id.strip()}"


async def read_character_reply_style(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> CharacterReplyStyleConfig:
    if repo is None or not character_id or not character_id.strip():
        return CharacterReplyStyleConfig()
    key = character_reply_style_key(character_id)
    try:
        raw = await repo.get(key)
    except Exception:
        _LOGGER.debug(
            "character_reply_style_store: read failed key=%s", key, exc_info=True,
        )
        return CharacterReplyStyleConfig()
    if not raw or not raw.strip():
        return CharacterReplyStyleConfig()
    try:
        payload = json.loads(raw)
    except Exception:
        _LOGGER.debug(
            "character_reply_style_store: invalid JSON key=%s", key, exc_info=True,
        )
        return CharacterReplyStyleConfig()
    return CharacterReplyStyleConfig.from_dict(payload)


async def write_character_reply_style(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    config: CharacterReplyStyleConfig,
) -> CharacterReplyStyleConfig:
    normalized = CharacterReplyStyleConfig.from_dict(config.to_dict())
    if repo is None or not character_id or not character_id.strip():
        return normalized
    key = character_reply_style_key(character_id)
    try:
        await repo.set(key, json.dumps(normalized.to_dict(), ensure_ascii=False))
    except Exception:
        _LOGGER.debug(
            "character_reply_style_store: write failed key=%s", key, exc_info=True,
        )
    return normalized


__all__ = [
    "character_reply_style_key",
    "read_character_reply_style",
    "write_character_reply_style",
]
