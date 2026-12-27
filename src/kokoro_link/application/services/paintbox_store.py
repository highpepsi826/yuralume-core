"""Zero-migration KV store for Creator Studio Paintbox illustrations (I-56).

Stores per-work anchor metadata and candidate image versions inside the
existing ``app_runtime_settings`` table under prefix ``paintbox:`` (outside
``site.*`` so writes never trigger site-settings hot reloads):

- ``paintbox:fusion:{story_id}``
- ``paintbox:drama:{drama_id}``

Image bytes live in ``ObjectStoragePort`` under
``studio-paintbox/{scope}/{target_id}/{anchor_hash}/{version_id}.{ext}``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)

VALID_PAINTBOX_SCOPES: Final[frozenset[str]] = frozenset({"fusion", "drama"})
MAX_VERSIONS_PER_ANCHOR: Final = 5
MAX_IMAGES_PER_WORK: Final = 40
_KEY_PREFIX: Final = "paintbox:"


class PaintboxLimitError(ValueError):
    """Raised when anchor version or per-work image limits are reached."""


def validate_scope(scope: str) -> str:
    cleaned = (scope or "").strip().lower()
    if cleaned not in VALID_PAINTBOX_SCOPES:
        raise ValueError(f"Unsupported paintbox scope: {scope!r}")
    return cleaned


def paintbox_kv_key(scope: str, target_id: str) -> str:
    s = validate_scope(scope)
    tid = (target_id or "").strip()
    if not tid:
        raise ValueError("target_id must be non-empty")
    return f"{_KEY_PREFIX}{s}:{tid}"


def compute_excerpt_hash(excerpt: str) -> str:
    """Return stable 12-hex SHA-256 of whitespace-normalized paragraph text."""
    normalized = " ".join((excerpt or "").split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]


def compute_anchor_hash(anchor_key: str) -> str:
    return hashlib.sha256((anchor_key or "").encode("utf-8")).hexdigest()[:12]


@dataclass(slots=True)
class PaintboxVersion:
    id: str
    object_key: str
    prompt: str
    aspect: str
    content_type: str
    profile_id: str | None
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "object_key": self.object_key,
            "prompt": self.prompt,
            "aspect": self.aspect,
            "content_type": self.content_type,
            "profile_id": self.profile_id,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "PaintboxVersion | None":
        if not isinstance(raw, dict):
            return None
        vid = str(raw.get("id") or "").strip()
        object_key = str(raw.get("object_key") or "").strip()
        if not vid or not object_key:
            return None
        return cls(
            id=vid,
            object_key=object_key,
            prompt=str(raw.get("prompt") or ""),
            aspect=str(raw.get("aspect") or "portrait"),
            content_type=str(raw.get("content_type") or "image/png"),
            profile_id=(str(raw["profile_id"]) if raw.get("profile_id") else None),
            created_at=str(raw.get("created_at") or ""),
        )


@dataclass(slots=True)
class PaintboxAnchor:
    excerpt_hash: str
    excerpt_preview: str
    active_version_id: str | None = None
    versions: list[PaintboxVersion] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "excerpt_hash": self.excerpt_hash,
            "excerpt_preview": self.excerpt_preview,
            "active_version_id": self.active_version_id,
            "versions": [v.to_dict() for v in self.versions],
        }

    @classmethod
    def from_dict(cls, raw: Any) -> "PaintboxAnchor | None":
        if not isinstance(raw, dict):
            return None
        versions: list[PaintboxVersion] = []
        raw_versions = raw.get("versions")
        if isinstance(raw_versions, list):
            for item in raw_versions:
                parsed = PaintboxVersion.from_dict(item)
                if parsed is not None:
                    versions.append(parsed)
        active_id = str(raw.get("active_version_id") or "").strip() or None
        if active_id and not any(v.id == active_id for v in versions):
            active_id = versions[-1].id if versions else None
        return cls(
            excerpt_hash=str(raw.get("excerpt_hash") or ""),
            excerpt_preview=str(raw.get("excerpt_preview") or "")[:120],
            active_version_id=active_id,
            versions=versions,
        )


def total_images(anchors: dict[str, PaintboxAnchor]) -> int:
    return sum(len(a.versions) for a in anchors.values())


async def read_paintbox_anchors(
    repo: RuntimeSettingsRepositoryPort | None,
    scope: str,
    target_id: str,
) -> dict[str, PaintboxAnchor]:
    if repo is None:
        return {}
    key = paintbox_kv_key(scope, target_id)
    try:
        raw = await repo.get(key)
    except Exception:
        _LOGGER.debug("paintbox_store: read failed key=%s", key, exc_info=True)
        return {}
    if not raw:
        return {}
    payload: Any = raw
    if isinstance(raw, str):
        if not raw.strip():
            return {}
        try:
            payload = json.loads(raw)
        except Exception:
            _LOGGER.warning("paintbox_store: invalid JSON key=%s", key)
            return {}
    if not isinstance(payload, dict):
        return {}
    raw_anchors = payload.get("anchors")
    if not isinstance(raw_anchors, dict):
        return {}
    result: dict[str, PaintboxAnchor] = {}
    for anchor_key, raw_anchor in raw_anchors.items():
        if not isinstance(anchor_key, str) or not anchor_key.strip():
            continue
        parsed = PaintboxAnchor.from_dict(raw_anchor)
        if parsed is not None:
            result[anchor_key] = parsed
    return result


async def write_paintbox_anchors(
    repo: RuntimeSettingsRepositoryPort,
    scope: str,
    target_id: str,
    anchors: dict[str, PaintboxAnchor],
) -> None:
    key = paintbox_kv_key(scope, target_id)
    payload = {
        "anchors": {k: v.to_dict() for k, v in anchors.items()},
    }
    await repo.set(key, json.dumps(payload, ensure_ascii=False))


async def add_paintbox_version(
    repo: RuntimeSettingsRepositoryPort,
    *,
    scope: str,
    target_id: str,
    anchor_key: str,
    excerpt: str,
    version: PaintboxVersion,
    evict_oldest_non_active: bool = False,
) -> tuple[PaintboxAnchor, list[str]]:
    """Append ``version`` under ``anchor_key`` respecting caps.

    Returns ``(updated_anchor, evicted_object_keys)`` so callers delete evicted
    bytes from ``ObjectStoragePort``.
    """
    anchors = await read_paintbox_anchors(repo, scope, target_id)
    anchor = anchors.get(anchor_key)
    excerpt_hash = compute_excerpt_hash(excerpt)
    excerpt_preview = " ".join((excerpt or "").split())[:60]
    if anchor is None:
        anchor = PaintboxAnchor(
            excerpt_hash=excerpt_hash,
            excerpt_preview=excerpt_preview,
            active_version_id=None,
            versions=[],
        )
        anchors[anchor_key] = anchor

    evicted_keys: list[str] = []

    if len(anchor.versions) >= MAX_VERSIONS_PER_ANCHOR:
        if not evict_oldest_non_active:
            raise PaintboxLimitError(
                f"Anchor already has {MAX_VERSIONS_PER_ANCHOR} versions; delete one or enable eviction"
            )
        victim_idx = next(
            (i for i, v in enumerate(anchor.versions) if v.id != anchor.active_version_id),
            0,
        )
        victim = anchor.versions.pop(victim_idx)
        evicted_keys.append(victim.object_key)

    if total_images(anchors) >= MAX_IMAGES_PER_WORK:
        raise PaintboxLimitError(
            f"Work already reached the {MAX_IMAGES_PER_WORK}-image Paintbox limit"
        )

    anchor.excerpt_hash = excerpt_hash
    anchor.excerpt_preview = excerpt_preview
    anchor.versions.append(version)
    anchor.active_version_id = version.id
    await write_paintbox_anchors(repo, scope, target_id, anchors)
    return anchor, evicted_keys


async def set_active_paintbox_version(
    repo: RuntimeSettingsRepositoryPort,
    *,
    scope: str,
    target_id: str,
    anchor_key: str,
    version_id: str,
) -> PaintboxAnchor | None:
    anchors = await read_paintbox_anchors(repo, scope, target_id)
    anchor = anchors.get(anchor_key)
    if anchor is None:
        return None
    if not any(v.id == version_id for v in anchor.versions):
        return None
    anchor.active_version_id = version_id
    await write_paintbox_anchors(repo, scope, target_id, anchors)
    return anchor


async def delete_paintbox_version(
    repo: RuntimeSettingsRepositoryPort,
    *,
    scope: str,
    target_id: str,
    anchor_key: str,
    version_id: str,
) -> tuple[PaintboxAnchor | None, str | None]:
    """Delete one version; returns ``(remaining_anchor_or_None, deleted_object_key)``."""
    anchors = await read_paintbox_anchors(repo, scope, target_id)
    anchor = anchors.get(anchor_key)
    if anchor is None:
        return None, None
    idx = next((i for i, v in enumerate(anchor.versions) if v.id == version_id), None)
    if idx is None:
        return None, None
    removed = anchor.versions.pop(idx)
    if not anchor.versions:
        anchors.pop(anchor_key, None)
        remaining: PaintboxAnchor | None = None
    else:
        if anchor.active_version_id == version_id:
            anchor.active_version_id = anchor.versions[-1].id
        remaining = anchor
    await write_paintbox_anchors(repo, scope, target_id, anchors)
    return remaining, removed.object_key


def find_paintbox_version(
    anchors: dict[str, PaintboxAnchor],
    version_id: str,
) -> PaintboxVersion | None:
    for anchor in anchors.values():
        for version in anchor.versions:
            if version.id == version_id:
                return version
    return None
