"""Lightweight cross-process KV store for latest interaction mode / stage turn.

Uses the existing ``app_runtime_settings`` table under the isolated prefix
``stage_presence:`` (outside ``site.*``, so it never triggers site-settings hot
reloads) — zero DB migration.

Stores only the UTC timestamp, conversation source string, and interaction mode
(``"stage"`` or ``"messaging"``). No message content or secret is ever written.
Fail-soft on every read/write so an unavailable KV store never blocks a turn.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from kokoro_link.contracts.clock import ensure_utc
from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final = "stage_presence:"
_VALID_MODES: Final = frozenset({"stage", "messaging"})


@dataclass(frozen=True, slots=True)
class StagePresenceRecord:
    """Most recent recorded chat surface mode for a character."""

    at: datetime
    source: str
    mode: str  # "stage" | "messaging"


def stage_presence_key(character_id: str) -> str:
    return f"{_KEY_PREFIX}{character_id}"


def _parse_record(raw: str | None) -> StagePresenceRecord | None:
    if not raw or not raw.strip():
        return None
    stripped = raw.strip()
    if not stripped.startswith("{"):
        return None
    try:
        data = json.loads(stripped)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    at_raw = data.get("at")
    source = data.get("source")
    mode = data.get("mode")
    if not isinstance(at_raw, str) or not at_raw.strip():
        return None
    if not isinstance(source, str) or not source.strip():
        return None
    if not isinstance(mode, str) or mode not in _VALID_MODES:
        return None
    try:
        parsed_at = ensure_utc(datetime.fromisoformat(at_raw.strip()))
    except Exception:
        return None
    return StagePresenceRecord(
        at=parsed_at,
        source=source.strip(),
        mode=mode,
    )


async def read_stage_presence(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> StagePresenceRecord | None:
    if repo is None or not character_id:
        return None
    try:
        raw = await repo.get(stage_presence_key(character_id))
    except Exception:
        _LOGGER.debug(
            "stage_presence_store: read failed character=%s",
            character_id,
            exc_info=True,
        )
        return None
    return _parse_record(raw)


async def write_stage_presence(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    *,
    at: datetime,
    source: str,
    mode: str,
) -> None:
    if repo is None or not character_id:
        return
    clean_source = (source or "").strip()
    if not clean_source or mode not in _VALID_MODES:
        return
    payload = json.dumps(
        {
            "at": ensure_utc(at).isoformat(),
            "source": clean_source,
            "mode": mode,
        },
        ensure_ascii=False,
    )
    try:
        await repo.set(stage_presence_key(character_id), payload)
    except Exception:
        _LOGGER.debug(
            "stage_presence_store: write failed character=%s",
            character_id,
            exc_info=True,
        )
