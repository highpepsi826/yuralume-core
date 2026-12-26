"""Zero-migration KV store for Studio writing styles (I-46 Phase 4A).

Uses the existing ``app_runtime_settings`` table under the isolated prefix
``studio_style:`` (outside ``site.*``, so writes never trigger site-settings
hot reloads). Keeps:

- Player default: ``studio_style:default:{user_id}`` (or ``studio_style:default``)
- Fusion story snapshot: ``studio_style:fusion:{story_id}``
- Branching drama snapshot: ``studio_style:drama:{drama_id}``

Fail-soft on every read/write so an unavailable KV store falls back cleanly
to ``StudioWritingStyle()`` (``web_novel`` default).
"""

from __future__ import annotations

import json
import logging
from typing import Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort
from kokoro_link.infrastructure.prompt.studio_writing_style import (
    StudioWritingStyle,
    default_nsfw_studio_writing_style,
)

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final = "studio_style:"


def default_style_key(user_id: str | None) -> str:
    uid = (user_id or "").strip()
    return f"{_KEY_PREFIX}default:{uid}" if uid else f"{_KEY_PREFIX}default"


def nsfw_default_style_key(user_id: str | None) -> str:
    uid = (user_id or "").strip()
    return f"{_KEY_PREFIX}nsfw_default:{uid}" if uid else f"{_KEY_PREFIX}nsfw_default"


def fusion_story_style_key(story_id: str) -> str:
    return f"{_KEY_PREFIX}fusion:{story_id.strip()}"


def branching_drama_style_key(drama_id: str) -> str:
    return f"{_KEY_PREFIX}drama:{drama_id.strip()}"


async def _read_style(
    repo: RuntimeSettingsRepositoryPort | None,
    key: str,
) -> StudioWritingStyle | None:
    if repo is None or not key:
        return None
    try:
        raw = await repo.get(key)
    except Exception:
        _LOGGER.debug("studio_writing_style_store: read failed key=%s", key, exc_info=True)
        return None
    if not raw or not raw.strip():
        return None
    try:
        payload = json.loads(raw)
    except Exception:
        _LOGGER.debug("studio_writing_style_store: invalid JSON key=%s", key, exc_info=True)
        return None
    return StudioWritingStyle.from_dict(payload)


async def _write_style(
    repo: RuntimeSettingsRepositoryPort | None,
    key: str,
    style: StudioWritingStyle,
) -> None:
    if repo is None or not key:
        return
    try:
        encoded = json.dumps(style.to_dict(), ensure_ascii=False)
        await repo.set(key, encoded)
    except Exception:
        _LOGGER.debug("studio_writing_style_store: write failed key=%s", key, exc_info=True)


async def read_default_studio_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    user_id: str | None = None,
) -> StudioWritingStyle:
    stored = await _read_style(repo, default_style_key(user_id))
    return stored if stored is not None else StudioWritingStyle()


async def write_default_studio_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    user_id: str | None,
    style: StudioWritingStyle,
) -> None:
    await _write_style(repo, default_style_key(user_id), style)


async def read_default_nsfw_studio_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    user_id: str | None = None,
) -> StudioWritingStyle:
    stored = await _read_style(repo, nsfw_default_style_key(user_id))
    return stored if stored is not None else default_nsfw_studio_writing_style()


async def write_default_nsfw_studio_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    user_id: str | None,
    style: StudioWritingStyle,
) -> None:
    await _write_style(repo, nsfw_default_style_key(user_id), style)


async def read_fusion_story_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    story_id: str,
) -> StudioWritingStyle:
    if not story_id:
        return StudioWritingStyle()
    stored = await _read_style(repo, fusion_story_style_key(story_id))
    return stored if stored is not None else StudioWritingStyle()


async def write_fusion_story_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    story_id: str,
    style: StudioWritingStyle,
) -> None:
    if not story_id:
        return
    await _write_style(repo, fusion_story_style_key(story_id), style)


async def read_branching_drama_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    drama_id: str,
) -> StudioWritingStyle:
    if not drama_id:
        return StudioWritingStyle()
    stored = await _read_style(repo, branching_drama_style_key(drama_id))
    return stored if stored is not None else StudioWritingStyle()


async def write_branching_drama_writing_style(
    repo: RuntimeSettingsRepositoryPort | None,
    drama_id: str,
    style: StudioWritingStyle,
) -> None:
    if not drama_id:
        return
    await _write_style(repo, branching_drama_style_key(drama_id), style)


__all__ = [
    "branching_drama_style_key",
    "default_style_key",
    "fusion_story_style_key",
    "nsfw_default_style_key",
    "read_branching_drama_writing_style",
    "read_default_nsfw_studio_writing_style",
    "read_default_studio_writing_style",
    "read_fusion_story_writing_style",
    "write_branching_drama_writing_style",
    "write_default_nsfw_studio_writing_style",
    "write_default_studio_writing_style",
    "write_fusion_story_writing_style",
]
