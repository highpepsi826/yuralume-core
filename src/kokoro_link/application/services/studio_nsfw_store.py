"""Zero-migration KV store for Creator Studio NSFW configuration (I-48).

Uses the existing ``app_runtime_settings`` table under the isolated prefix
``studio_nsfw:`` (outside ``site.*``, so writes never trigger site-settings
hot reloads). Keeps:

- Fusion story snapshot: ``studio_nsfw:fusion:{story_id}``
- Branching drama snapshot: ``studio_nsfw:drama:{drama_id}``

Also houses the shared runtime routing/single-slot resolution helper so
``FusionStoryService`` and ``BranchingDramaService`` agree on how
``content_mode`` and ``execution_profile`` map onto ``I-49``'s
``ResourceSlotGate`` / ``GatedChatModel.is_single_slot`` and ``I-47``'s
``NsfwModeTarget``.

Fail-soft on every read/write so an unavailable KV store falls back cleanly
to ``StudioNsfwConfig()`` (``normal`` / ``auto``).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.content_flow import (
    CONTENT_TOLERANCE_COMMUNITY,
)

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final = "studio_nsfw:"

STUDIO_CONTENT_MODE_NORMAL: Final = "normal"
STUDIO_CONTENT_MODE_NSFW: Final = "nsfw"
VALID_STUDIO_CONTENT_MODES: Final[frozenset[str]] = frozenset({
    STUDIO_CONTENT_MODE_NORMAL,
    STUDIO_CONTENT_MODE_NSFW,
})

STUDIO_EXECUTION_AUTO: Final = "auto"
STUDIO_EXECUTION_HYBRID: Final = "hybrid"
STUDIO_EXECUTION_LOCAL_SERIAL: Final = "local_serial"
VALID_STUDIO_EXECUTION_PROFILES: Final[frozenset[str]] = frozenset({
    STUDIO_EXECUTION_AUTO,
    STUDIO_EXECUTION_HYBRID,
    STUDIO_EXECUTION_LOCAL_SERIAL,
})


def normalize_studio_content_mode(value: object, *, strict: bool = False) -> str:
    if value is None:
        return STUDIO_CONTENT_MODE_NORMAL
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if not cleaned:
            return STUDIO_CONTENT_MODE_NORMAL
        if cleaned in VALID_STUDIO_CONTENT_MODES:
            return cleaned
    if strict:
        raise ValueError(
            "content_mode must be one of "
            + ", ".join(sorted(VALID_STUDIO_CONTENT_MODES)),
        )
    return STUDIO_CONTENT_MODE_NORMAL


def normalize_studio_execution_profile(
    value: object,
    *,
    strict: bool = False,
) -> str:
    if value is None:
        return STUDIO_EXECUTION_AUTO
    if isinstance(value, str):
        cleaned = value.strip().lower()
        if not cleaned:
            return STUDIO_EXECUTION_AUTO
        if cleaned in VALID_STUDIO_EXECUTION_PROFILES:
            return cleaned
    if strict:
        raise ValueError(
            "execution_profile must be one of "
            + ", ".join(sorted(VALID_STUDIO_EXECUTION_PROFILES)),
        )
    return STUDIO_EXECUTION_AUTO


@dataclass(frozen=True, slots=True)
class StudioNsfwConfig:
    content_mode: str = STUDIO_CONTENT_MODE_NORMAL
    execution_profile: str = STUDIO_EXECUTION_AUTO

    @property
    def is_nsfw(self) -> bool:
        return self.content_mode == STUDIO_CONTENT_MODE_NSFW

    def to_dict(self) -> dict[str, str]:
        return {
            "content_mode": normalize_studio_content_mode(self.content_mode),
            "execution_profile": normalize_studio_execution_profile(
                self.execution_profile,
            ),
        }

    @classmethod
    def from_dict(cls, payload: object) -> "StudioNsfwConfig":
        if not isinstance(payload, dict):
            return cls()
        return cls(
            content_mode=normalize_studio_content_mode(payload.get("content_mode")),
            execution_profile=normalize_studio_execution_profile(
                payload.get("execution_profile"),
            ),
        )


@dataclass(frozen=True, slots=True)
class StudioExecutionPlan:
    """Resolved per-run routing and scheduling posture for one Studio work."""

    config: StudioNsfwConfig
    nsfw_target: Any | None
    prose_character: Character | None
    prose_content_tolerance: str | None
    planner_mode: str  # "normal" | "hybrid" | "local"
    is_single_slot: bool

    @property
    def content_mode(self) -> str:
        return self.config.content_mode

    @property
    def is_nsfw(self) -> bool:
        return self.config.is_nsfw

    @property
    def use_hybrid_planner(self) -> bool:
        return self.planner_mode == "hybrid"

    @property
    def planner_character(self) -> Character | None:
        return self.prose_character if self.planner_mode == "local" else None

    @property
    def planner_content_tolerance(self) -> str | None:
        return (
            CONTENT_TOLERANCE_COMMUNITY
            if self.planner_mode == "local"
            else None
        )


def fusion_story_nsfw_key(story_id: str) -> str:
    return f"{_KEY_PREFIX}fusion:{story_id.strip()}"


def branching_drama_nsfw_key(drama_id: str) -> str:
    return f"{_KEY_PREFIX}drama:{drama_id.strip()}"


async def _read_config(
    repo: RuntimeSettingsRepositoryPort | None,
    key: str,
) -> StudioNsfwConfig | None:
    if repo is None or not key:
        return None
    try:
        raw = await repo.get(key)
    except Exception:
        _LOGGER.debug("studio_nsfw_store: read failed key=%s", key, exc_info=True)
        return None
    if not raw:
        return None
    if isinstance(raw, dict):
        return StudioNsfwConfig.from_dict(raw)
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        payload = json.loads(raw)
    except Exception:
        _LOGGER.debug("studio_nsfw_store: invalid JSON key=%s", key, exc_info=True)
        return None
    return StudioNsfwConfig.from_dict(payload)


async def _write_config(
    repo: RuntimeSettingsRepositoryPort | None,
    key: str,
    config: StudioNsfwConfig,
) -> None:
    if repo is None or not key:
        return
    try:
        encoded = json.dumps(config.to_dict(), ensure_ascii=False)
        await repo.set(key, encoded)
    except Exception:
        _LOGGER.debug("studio_nsfw_store: write failed key=%s", key, exc_info=True)


async def read_fusion_story_nsfw_config(
    repo: RuntimeSettingsRepositoryPort | None,
    story_id: str,
) -> StudioNsfwConfig:
    if not story_id:
        return StudioNsfwConfig()
    stored = await _read_config(repo, fusion_story_nsfw_key(story_id))
    return stored if stored is not None else StudioNsfwConfig()


async def write_fusion_story_nsfw_config(
    repo: RuntimeSettingsRepositoryPort | None,
    story_id: str,
    config: StudioNsfwConfig,
) -> None:
    if not story_id:
        return
    await _write_config(repo, fusion_story_nsfw_key(story_id), config)


async def read_branching_drama_nsfw_config(
    repo: RuntimeSettingsRepositoryPort | None,
    drama_id: str,
) -> StudioNsfwConfig:
    if not drama_id:
        return StudioNsfwConfig()
    stored = await _read_config(repo, branching_drama_nsfw_key(drama_id))
    return stored if stored is not None else StudioNsfwConfig()


async def write_branching_drama_nsfw_config(
    repo: RuntimeSettingsRepositoryPort | None,
    drama_id: str,
    config: StudioNsfwConfig,
) -> None:
    if not drama_id:
        return
    await _write_config(repo, branching_drama_nsfw_key(drama_id), config)


def _owner_user_id(
    characters: Sequence[Character],
    explicit_user_id: str | None = None,
) -> str | None:
    if explicit_user_id and explicit_user_id.strip():
        return explicit_user_id.strip()
    if characters:
        uid = getattr(characters[0], "user_id", None)
        if isinstance(uid, str) and uid.strip():
            return uid.strip()
    return None


async def resolve_configured_nsfw_target(
    nsfw_mode_service: Any | None,
    *,
    characters: Sequence[Character] = (),
    user_id: str | None = None,
) -> Any | None:
    """Fetch the installation/user configured NSFW target, ignoring 30m TTL."""
    if nsfw_mode_service is None:
        return None
    owner_id = _owner_user_id(characters, user_id)
    getter = getattr(nsfw_mode_service, "configured_target", None)
    if callable(getter) and owner_id:
        try:
            target = await getter(user_id=owner_id)
            if target is not None:
                return target
        except Exception:
            _LOGGER.debug(
                "studio_nsfw_store: configured_target failed user_id=%s",
                owner_id,
                exc_info=True,
            )
    fallback = getattr(nsfw_mode_service, "get_global_target", None)
    if callable(fallback):
        try:
            return await fallback()
        except Exception:
            _LOGGER.debug(
                "studio_nsfw_store: get_global_target failed",
                exc_info=True,
            )
    return None


async def validate_studio_nsfw_creation(
    *,
    content_mode: str,
    execution_profile: str,
    nsfw_mode_service: Any | None,
    cloud_nsfw_locked: bool,
    characters: Sequence[Character] = (),
    user_id: str | None = None,
) -> StudioNsfwConfig:
    """Validate and normalize creation-time NSFW settings BEFORE billing/writes."""
    mode = normalize_studio_content_mode(content_mode, strict=True)
    profile = normalize_studio_execution_profile(execution_profile, strict=True)
    config = StudioNsfwConfig(content_mode=mode, execution_profile=profile)
    if not config.is_nsfw:
        return config
    if cloud_nsfw_locked:
        raise PermissionError("NSFW mode is unavailable in cloud mode")
    target = await resolve_configured_nsfw_target(
        nsfw_mode_service,
        characters=characters,
        user_id=user_id,
    )
    if target is None:
        raise ValueError(
            "NSFW mode requires an admin-configured routing target",
        )
    return config


def _resolver_of(stage: Any) -> Any | None:
    return getattr(stage, "_resolver", None)


async def _probe_single_slot(
    resolver: Any | None,
    *,
    character: Character | None,
    content_tolerance: str | None,
) -> tuple[Any | None, bool]:
    if resolver is None or not callable(getattr(resolver, "resolve", None)):
        return None, False
    try:
        model, _model_id = await resolver.resolve(
            character=character,
            content_tolerance=content_tolerance,
        )
    except Exception:
        return None, False
    return model, bool(getattr(model, "is_single_slot", False))


async def resolve_studio_execution_plan(
    *,
    config: StudioNsfwConfig,
    characters: Sequence[Character],
    nsfw_mode_service: Any | None,
    prose_stage: Any,
    planner_stage: Any,
    user_id: str | None = None,
) -> StudioExecutionPlan:
    """Resolve routing, hybrid-vs-local planner mode, and single-slot posture."""
    nsfw_target = None
    prose_character: Character | None = None
    prose_tolerance: str | None = None
    if config.is_nsfw:
        nsfw_target = await resolve_configured_nsfw_target(
            nsfw_mode_service,
            characters=characters,
            user_id=user_id,
        )
        prose_character = characters[0] if characters else None
        prose_tolerance = CONTENT_TOLERANCE_COMMUNITY

    prose_resolver = _resolver_of(prose_stage)
    _prose_model, prose_is_single_slot = await _probe_single_slot(
        prose_resolver,
        character=prose_character,
        content_tolerance=prose_tolerance,
    )
    is_single_slot = prose_is_single_slot or (
        config.is_nsfw and bool(getattr(nsfw_target, "local_friendly", False))
    )

    if not config.is_nsfw:
        planner_mode = "normal"
    elif config.execution_profile == STUDIO_EXECUTION_LOCAL_SERIAL:
        planner_mode = "local"
    elif config.execution_profile == STUDIO_EXECUTION_HYBRID:
        planner_mode = "hybrid"
    else:
        # auto: use hybrid when normal planner resolves to a distinct,
        # non-single-slot, non-fake provider; otherwise fall back to local.
        planner_mode = "local"
        planner_resolver = _resolver_of(planner_stage)
        if planner_resolver is not None and nsfw_target is not None:
            try:
                is_fake = False
                if callable(getattr(planner_resolver, "is_fake", None)):
                    is_fake = bool(await planner_resolver.is_fake(character=None))
                if not is_fake:
                    planner_model, planner_single_slot = await _probe_single_slot(
                        planner_resolver,
                        character=None,
                        content_tolerance=None,
                    )
                    planner_provider_id = str(
                        getattr(planner_model, "provider_id", "") or "",
                    ).strip()
                    nsfw_provider_id = str(
                        getattr(nsfw_target, "llm_provider_id", "") or "",
                    ).strip()
                    if (
                        planner_model is not None
                        and not planner_single_slot
                        and planner_provider_id
                        and planner_provider_id != nsfw_provider_id
                    ):
                        planner_mode = "hybrid"
            except Exception:
                planner_mode = "local"

    return StudioExecutionPlan(
        config=config,
        nsfw_target=nsfw_target,
        prose_character=prose_character,
        prose_content_tolerance=prose_tolerance,
        planner_mode=planner_mode,
        is_single_slot=is_single_slot,
    )


__all__ = [
    "STUDIO_CONTENT_MODE_NORMAL",
    "STUDIO_CONTENT_MODE_NSFW",
    "STUDIO_EXECUTION_AUTO",
    "STUDIO_EXECUTION_HYBRID",
    "STUDIO_EXECUTION_LOCAL_SERIAL",
    "StudioExecutionPlan",
    "StudioNsfwConfig",
    "VALID_STUDIO_CONTENT_MODES",
    "VALID_STUDIO_EXECUTION_PROFILES",
    "branching_drama_nsfw_key",
    "fusion_story_nsfw_key",
    "normalize_studio_content_mode",
    "normalize_studio_execution_profile",
    "read_branching_drama_nsfw_config",
    "read_fusion_story_nsfw_config",
    "resolve_configured_nsfw_target",
    "resolve_studio_execution_plan",
    "validate_studio_nsfw_creation",
    "write_branching_drama_nsfw_config",
    "write_fusion_story_nsfw_config",
]
