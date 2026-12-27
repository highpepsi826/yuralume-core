"""Preference-backed :class:`ActiveImageProviderPort` implementation.

Three layers of preference drive resolution, highest priority first:

  * Per-character ``character.feature_image_profile_for(key)`` — only
    consulted when the caller passes a ``character``. Lets operators
    pin one character to a different image profile than the rest of the
    app (anime vs realistic, fast vs polished, …).

  * Global ``image_feature_profiles`` — per-feature overrides written
    by the per-feature image profile picker. Shape::

        {
          "image_chat_tool": {"profile_id": "anime_local"},
          "image_portrait":  {"profile_id": "openai_polished"},
          ...
        }

  * Global ``active_image_profile`` — single picker. Shape::

        {"profile_id": "anime_local"}

Final fallback is the first profile registered in
:class:`ImageProfileRegistry`. Malformed entries / unknown profile ids
degrade to the next level so a stale preference doesn't take image
generation offline; the worst case is "wrong profile picked", which
the operator can fix in the UI.
"""

from __future__ import annotations

from kokoro_link.infrastructure.observability.runtime_diagnostics import event

import logging
from typing import Any

from kokoro_link.contracts.active_image import ActiveImageProviderPort
from kokoro_link.contracts.image_provider import ImageProviderPort
from kokoro_link.contracts.repositories import PreferencesRepositoryPort
from kokoro_link.application.services.nsfw_mode import (
    CONTENT_MODE_NORMAL,
    CONTENT_MODE_NSFW,
    NsfwModeService,
    NsfwModeTarget,
)
from kokoro_link.application.services.scoped_preferences import (
    get_preference_with_user_fallback,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.application.services.failover_policy_store import (
    read_image_failover_policy,
)
from kokoro_link.infrastructure.image.failover_provider import (
    FailoverImageProvider,
    ImageFailoverCandidate,
)
from kokoro_link.infrastructure.image.profile_registry import (
    ImageProfileRegistry,
)
from kokoro_link.infrastructure.llm.circuit_breaker import (
    ProviderCircuitBreaker,
)

_LOGGER = logging.getLogger(__name__)
_ACTIVE_KEY = "active_image_profile"
_FEATURE_KEY = "image_feature_profiles"


class PreferenceBackedActiveImageProvider(ActiveImageProviderPort):
    def __init__(
        self,
        *,
        registry: ImageProfileRegistry,
        preferences: PreferencesRepositoryPort,
        nsfw_mode_service: NsfwModeService | None = None,
        runtime_settings_repository=None,
        circuit_breaker: ProviderCircuitBreaker | None = None,
    ) -> None:
        self._registry = registry
        self._preferences = preferences
        self._nsfw_mode_service = nsfw_mode_service
        self._runtime_settings_repository = runtime_settings_repository
        self._circuit_breaker = circuit_breaker

    def set_failover_policy_source(
        self,
        *,
        runtime_settings_repository,
        circuit_breaker: ProviderCircuitBreaker | None = None,
    ) -> None:
        self._runtime_settings_repository = runtime_settings_repository
        if circuit_breaker is not None:
            self._circuit_breaker = circuit_breaker

    def has_registered_profiles(self) -> bool:
        return bool(self._registry.profile_ids)

    async def resolve(
        self,
        feature_key: str | None = None,
        *,
        character: Character | None = None,
        content_mode: str | None = None,
    ) -> ImageProviderPort | None:
        profile_id = await self.resolve_profile_id(
            feature_key,
            character=character,
            content_mode=content_mode,
        )
        event("routing.image", character_id=getattr(character, "id", None),
              feature_key=feature_key, profile_id=profile_id,
              status="resolved" if profile_id else "disabled_or_unavailable")
        if profile_id is None:
            return None
        provider = self._registry.resolve(profile_id)
        if provider is not None:
            return await self._maybe_wrap_sfw_failover(
                provider,
                primary_profile_id=profile_id,
                feature_key=feature_key,
                character=character,
                content_mode=content_mode,
            )
        # Stale preference (profile renamed/removed) — fall back to the
        # registry's first profile so generation keeps working until the
        # operator fixes the picker.
        _LOGGER.warning(
            "active image: profile %r not registered (feature=%s, "
            "character=%s); falling back to first available profile",
            profile_id, feature_key,
            character.id if character is not None else None,
        )
        fallback_id = self._fallback_id()
        if fallback_id is None:
            return None
        return self._registry.resolve(fallback_id)

    async def _maybe_wrap_sfw_failover(
        self,
        primary: ImageProviderPort,
        *,
        primary_profile_id: str,
        feature_key: str | None,
        character: Character | None,
        content_mode: str | None,
    ) -> ImageProviderPort:
        """Wrap SFW image profiles with optional retry + backup chain (I-07/I-43).

        Strictly skipped on NSFW mode/content so an NSFW prompt NEVER leaks
        to a normal image profile.
        """
        repo = self._runtime_settings_repository
        if repo is None:
            return primary
        normalized_mode = (
            content_mode.strip().lower()
            if isinstance(content_mode, str) and content_mode.strip()
            else None
        )
        if normalized_mode == CONTENT_MODE_NSFW:
            return primary
        if normalized_mode != CONTENT_MODE_NORMAL:
            active_nsfw = await self._read_nsfw_target(character=character)
            if active_nsfw is not None:
                return primary
        policy = await read_image_failover_policy(repo)
        if not policy.enabled:
            return primary
        raw_chain: list[str] = []
        if feature_key and feature_key in policy.feature_chains:
            raw_chain.extend(policy.feature_chains[feature_key])
        raw_chain.extend(policy.global_chain)
        candidates: list[ImageFailoverCandidate] = [
            ImageFailoverCandidate(profile_id=primary_profile_id, provider=primary),
        ]
        seen: set[str] = {primary_profile_id}
        for pid in raw_chain:
            if pid in seen:
                continue
            if self._registry.get_profile(pid) is None:
                continue
            fb = self._registry.resolve(pid)
            if fb is None:
                continue
            seen.add(pid)
            candidates.append(ImageFailoverCandidate(profile_id=pid, provider=fb))
        if len(candidates) <= 1 and not policy.retry_same_once:
            return primary
        breaker = self._circuit_breaker
        if breaker is None:
            breaker = ProviderCircuitBreaker()
            self._circuit_breaker = breaker
        return FailoverImageProvider(
            candidates=candidates,
            circuit_breaker=breaker,
            feature_key=feature_key,
            retry_same_once=policy.retry_same_once,
        )

    async def resolve_profile_id(
        self,
        feature_key: str | None = None,
        *,
        character: Character | None = None,
        content_mode: str | None = None,
    ) -> str | None:
        def selected(value, source):
            event("routing.image_profile", character_id=getattr(character, "id", None),
                  feature_key=feature_key, profile_id=value, routing_source=source)
            return value

        # Work-level NSFW pinning (I-48): read configured target regardless
        # of the global 30m chat TTL, and strictly refuse fallback.
        normalized_mode = (
            content_mode.strip().lower()
            if isinstance(content_mode, str) and content_mode.strip()
            else None
        )
        if normalized_mode == CONTENT_MODE_NSFW:
            nsfw_target = await self._read_configured_nsfw_target(
                character=character,
            )
            if nsfw_target is None:
                _LOGGER.info(
                    "active image: NSFW content requires configured target; "
                    "refusing fallback",
                )
                return selected(None, "nsfw_content")
            nsfw_profile_id = nsfw_target.image_profile_id
            if nsfw_profile_id is None:
                _LOGGER.info(
                    "active image: NSFW content image generation is disabled "
                    "by operator; refusing fallback",
                )
                return selected(None, "nsfw_content")
            if self._registry.get_profile(nsfw_profile_id) is None:
                _LOGGER.error(
                    "active image: NSFW content profile %r is not registered; "
                    "refusing fallback",
                    nsfw_profile_id,
                )
                return selected(None, "nsfw_content")
            return selected(nsfw_profile_id, "nsfw_content")

        nsfw_target = (
            None
            if normalized_mode == CONTENT_MODE_NORMAL
            else await self._read_nsfw_target(character=character)
        )
        if nsfw_target is not None:
            nsfw_profile_id = nsfw_target.image_profile_id
            if nsfw_profile_id is None:
                # Operator explicitly disabled image generation while the
                # mode is active — same refuse-fallback contract as a
                # stale profile (an NSFW prompt must never reach a normal
                # provider), but it's a deliberate choice, not breakage.
                _LOGGER.info(
                    "active image: NSFW mode image generation is disabled "
                    "by operator; refusing fallback",
                )
                return selected(None, "nsfw_mode")
            if self._registry.get_profile(nsfw_profile_id) is None:
                _LOGGER.error(
                    "active image: NSFW mode profile %r is not registered; "
                    "refusing fallback",
                    nsfw_profile_id,
                )
                return selected(None, "nsfw_mode")
            return selected(nsfw_profile_id, "nsfw_mode")
        # Per-character override first.
        if feature_key and character is not None:
            override = character.feature_image_profile_for(feature_key)
            if override is not None and override.profile_id:
                if self._registry.get_profile(override.profile_id) is not None:
                    return selected(override.profile_id, "character_feature")
                _LOGGER.warning(
                    "character %s pins image profile %r which is not "
                    "registered; falling through",
                    character.id, override.profile_id,
                )
        # Global per-feature override.
        if feature_key:
            entry = await self._read_feature_entry(
                feature_key, character=character,
            )
            if entry is not None:
                value = entry.get("profile_id")
                if isinstance(value, str) and value.strip():
                    candidate = value.strip()
                    if self._registry.get_profile(candidate) is not None:
                        return selected(candidate, "global_feature")
        # Global active.
        raw = await self._read_pref(_ACTIVE_KEY, character=character)
        if isinstance(raw, dict):
            value = raw.get("profile_id")
            if isinstance(value, str) and value.strip():
                candidate = value.strip()
                if self._registry.get_profile(candidate) is not None:
                    return selected(candidate, "active_image_profile")
        # Final fallback: first registered profile.
        return selected(self._fallback_id(), "runtime_fallback")

    # ---- internals ----------------------------------------------------

    def _fallback_id(self) -> str | None:
        ids = self._registry.profile_ids
        return ids[0] if ids else None

    async def _read_feature_entry(
        self,
        feature_key: str,
        *,
        character: Character | None = None,
    ) -> dict[str, Any] | None:
        raw = await self._read_pref(_FEATURE_KEY, character=character)
        if not isinstance(raw, dict):
            return None
        entry = raw.get(feature_key)
        if isinstance(entry, dict):
            return entry
        return None

    async def _read_pref(
        self,
        key: str,
        *,
        character: Character | None = None,
    ) -> Any:
        try:
            user_id = getattr(character, "user_id", None) if character else None
            return await get_preference_with_user_fallback(
                self._preferences,
                key,
                user_id=user_id,
            )
        except Exception:
            _LOGGER.exception(
                "active image: preferences read failed for %r", key,
            )
            return None

    async def _read_nsfw_target(
        self,
        *,
        character: Character | None,
    ) -> NsfwModeTarget | None:
        if self._nsfw_mode_service is None or character is None:
            return None
        return await self._nsfw_mode_service.active_target(
            user_id=getattr(character, "user_id", None),
        )

    async def _read_configured_nsfw_target(
        self,
        *,
        character: Character | None,
    ) -> NsfwModeTarget | None:
        if self._nsfw_mode_service is None:
            return None
        user_id = getattr(character, "user_id", None) if character is not None else None
        getter = getattr(self._nsfw_mode_service, "configured_target", None)
        if callable(getter) and user_id:
            target = await getter(user_id=user_id)
            if target is not None:
                return target
        fallback = getattr(self._nsfw_mode_service, "get_global_target", None)
        if callable(fallback):
            return await fallback()
        return None
