"""Application service for BYOK provider connections."""

from __future__ import annotations

from kokoro_link.infrastructure.observability.runtime_diagnostics import event

import asyncio
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from kokoro_link.contracts.provider_settings import (
    ProviderConnection,
    ProviderConnectionRepositoryPort,
    ProviderSecretState,
)
from kokoro_link.infrastructure.provider_settings.catalog import (
    ProviderCatalogEntry,
    catalog_by_id,
    list_provider_catalog,
)
from kokoro_link.infrastructure.provider_settings.live_probe import (
    ProbeReport,
    diagnose_llm_payload,
    probe_connection,
)
from kokoro_link.contracts.provider_probe import PayloadDiagnosticCheck
from kokoro_link.infrastructure.provider_settings.runtime_ids import (
    CONNECTION_SLUG_FIELD_KEY,
    IDENTITY_SCOPED_CAPABILITIES,
    RUNTIME_ID_SEPARATOR,
    normalize_connection_slug,
    runtime_provider_id,
)
from kokoro_link.infrastructure.security.error_sanitizer import (
    redact_values as _redact_values,
    sanitize_error as _sanitize_error,
)
from kokoro_link.infrastructure.security.provider_secret_cipher import (
    ProviderSecretCipher,
    ProviderSecretCipherError,
)


_RESOURCE_POOL_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


class ProviderConnectionError(ValueError):
    """Provider settings validation error."""


@dataclass(frozen=True, slots=True)
class ProviderConnectionView:
    id: str
    provider: str
    #: Id this row occupies in the runtime registries (preset id, or
    #: ``preset__slug`` when a connection slug is set). Read-only mirror of
    #: ``runtime_ids.runtime_provider_id`` so the admin UI can tell the
    #: operator which entry of the model selector is this connection.
    runtime_provider_id: str
    label: str
    enabled: bool
    capabilities: tuple[str, ...]
    config: dict[str, Any]
    secret: ProviderSecretState
    last_validated_at: datetime | None
    last_validation_error: str | None
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True, slots=True)
class ProviderConnectionTestResult:
    ok: bool
    last_validated_at: datetime | None
    last_validation_error: str | None
    probes: tuple[ProbeReport, ...] = ()


@dataclass(frozen=True, slots=True)
class ProviderConnectionTestOutcome:
    """Saved-row live-test result: the updated row view + probe reports."""

    connection: ProviderConnectionView
    probes: tuple[ProbeReport, ...] = ()


@dataclass(frozen=True, slots=True)
class ProviderPayloadDiagnosticResult:
    """Admin-only result for OpenAI-compatible payload compatibility tests."""

    ok: bool
    model: str
    exhaustive: bool = False
    checks: tuple[PayloadDiagnosticCheck, ...] = ()


def _redact_payload_checks(
    checks: tuple[PayloadDiagnosticCheck, ...],
    secret: dict[str, Any],
) -> tuple[PayloadDiagnosticCheck, ...]:
    """Keep adapter-controlled diagnostic details safe at the API boundary.

    OpenAI-compatible adapters already scrub their own response snippets, but
    this service may also be given a provider-specific adapter. The diagnostic
    endpoint must never rely on every adapter remembering the same redaction
    rule, so sanitize and exact-redact the detail one final time here.
    """
    known_secrets = tuple(
        value for value in secret.values() if isinstance(value, str)
    )
    redacted: list[PayloadDiagnosticCheck] = []
    for check in checks:
        detail = _sanitize_error(str(check.detail))
        if known_secrets:
            detail = _redact_values(detail, known_secrets)
        redacted.append(
            PayloadDiagnosticCheck(
                name=check.name,
                ok=check.ok,
                status_code=check.status_code,
                detail=detail[:500],
                removed_fields=check.removed_fields,
                payload_keys=check.payload_keys,
                latency_ms=check.latency_ms,
            ),
        )
    return tuple(redacted)


def _config_check_failure(error: str) -> tuple[ProbeReport, ...]:
    """Shared-contract shape for a local validation failure: a single
    failed ``config_check`` probe and no network traffic at all."""
    return (
        ProbeReport(
            capability="config",
            action="config_check",
            ok=False,
            detail=error,
            latency_ms=0,
        ),
    )


def _first_probe_failure(probes: tuple[ProbeReport, ...]) -> str | None:
    """``last_validation_error`` for a probe pass — the first failing
    probe as ``capability: detail`` (keeps the existing UI contract
    meaningful), or ``None`` when every probe passed."""
    for probe in probes:
        if not probe.ok:
            return _sanitize_error(f"{probe.capability}: {probe.detail}")
    return None


# Legacy config-key aliases: rows saved before a catalog field rename still
# carry the old key, and the admin UI round-trips stored config verbatim on
# edit. Normalization runs before validation so those rows keep saving, and
# the stored row self-heals to the new key on its next write.
_LEGACY_CONFIG_ALIASES: dict[str, dict[str, str]] = {
    # 2026-07-16: searxng base_url → searxng_base_url (field re-keyed so
    # its i18n hint stops colliding with the generic Base URL entry).
    "searxng": {"base_url": "searxng_base_url"},
}

# Retired config keys: fields removed from a provider's catalog entry with NO
# successor key (unlike the rename aliases above). Rows saved while the field
# still existed keep the old key, and the admin UI round-trips stored config
# verbatim on edit — so without this, editing an affected row would raise
# "does not support field: <key>" and brick the save. Normalization drops the
# retired key before validation; the stored row self-heals on its next write.
_RETIRED_CONFIG_KEYS: dict[str, frozenset[str]] = {
    # 2026-07-16: disable_reasoning (the vLLM chat_template_kwargs
    # {enable_thinking:false} shape) was pulled from the strict-cloud
    # openai_compatible providers — it hard-422s on Mistral and is a silent
    # no-op on OpenAI/OpenRouter/NanoGPT/DeepSeek. It stays offered on the
    # local/custom presets where chat_template_kwargs is honoured, so those
    # rows keep the key legitimately (not retired for them).
    "openai": frozenset({"disable_reasoning"}),
    "openrouter": frozenset({"disable_reasoning"}),
    "nanogpt": frozenset({"disable_reasoning"}),
    "deepseek": frozenset({"disable_reasoning"}),
    "mistral": frozenset({"disable_reasoning"}),
}


def normalize_legacy_config(
    provider_id: str,
    config: dict[str, Any],
) -> dict[str, Any]:
    """Rename legacy config keys and drop retired ones before validation.

    Renamed keys: an explicit non-empty value under the new key wins; an
    empty/missing new key inherits the legacy value so a stored setting
    never silently vanishes on an edit round-trip.

    Retired keys (no successor): dropped outright so a stored row carrying a
    field the provider no longer offers stays editable and self-heals on its
    next write instead of failing ``_clean_config``'s allow-list check.
    """
    aliases = _LEGACY_CONFIG_ALIASES.get(provider_id)
    retired = _RETIRED_CONFIG_KEYS.get(provider_id)
    if not aliases and not retired:
        return config
    normalized = dict(config)
    for old_key, new_key in (aliases or {}).items():
        if old_key not in normalized:
            continue
        value = normalized.pop(old_key)
        if normalized.get(new_key) in ("", None):
            normalized[new_key] = value
    for key in retired or ():
        normalized.pop(key, None)
    return normalized


class ProviderConnectionService:
    def __init__(
        self,
        *,
        repository: ProviderConnectionRepositoryPort,
        cipher: ProviderSecretCipher,
    ) -> None:
        self._repository = repository
        self._cipher = cipher
        self._catalog = catalog_by_id()

    def catalog(self) -> tuple[ProviderCatalogEntry, ...]:
        return list_provider_catalog()

    async def list_connections(self) -> list[ProviderConnectionView]:
        rows = await self._repository.list_all()
        return [self._redact(row) for row in rows]

    async def list_enabled_runtime(
        self,
        capability: str | None = None,
    ) -> list[ProviderConnection]:
        return await self._repository.list_enabled(capability=capability)

    async def get_connection(self, connection_id: str) -> ProviderConnectionView:
        row = await self._get_required(connection_id)
        return self._redact(row)

    async def get_decrypted_secret(self, connection_id: str) -> dict[str, Any]:
        row = await self._get_required(connection_id)
        if not row.encrypted_secret:
            return {}
        return self._cipher.decrypt(row.encrypted_secret)

    async def create_connection(
        self,
        *,
        provider: str,
        label: str,
        enabled: bool,
        capabilities: list[str],
        config: dict[str, Any] | None = None,
        secret: dict[str, Any] | None = None,
    ) -> ProviderConnectionView:
        entry = self._require_catalog(provider)
        cleaned_capabilities = self._clean_capabilities(entry, capabilities)
        cleaned_config = self._clean_config(
            entry,
            self._normalize_legacy_config(entry, config or {}),
            fields=entry.config_fields,
            payload_name="config",
        )
        cleaned_secret = self._clean_config(
            entry,
            secret or {},
            fields=entry.auth_fields,
            payload_name="secret",
        )
        self._validate_required(
            entry,
            config=cleaned_config,
            secret=cleaned_secret,
            has_existing_secret=False,
            enabled=enabled,
            capabilities=cleaned_capabilities,
        )
        await self._assert_runtime_id_available(
            entry,
            config=cleaned_config,
            capabilities=cleaned_capabilities,
            enabled=bool(enabled),
            exclude_id=None,
        )
        encrypted_secret, fingerprint = self._encrypt_secret(cleaned_secret)
        now = datetime.now(timezone.utc)
        row = ProviderConnection(
            id=str(uuid.uuid4()),
            provider=entry.id,
            label=self._clean_label(label, entry),
            enabled=bool(enabled),
            capabilities=tuple(cleaned_capabilities),
            config=cleaned_config,
            encrypted_secret=encrypted_secret,
            secret_fingerprint=fingerprint,
            created_at=now,
            updated_at=now,
        )
        saved = await self._repository.save(row)
        event("config.connection.created", provider_id=runtime_provider_id(saved),
              revision=saved.updated_at.isoformat() if saved.updated_at else "",
              status="enabled" if saved.enabled else "disabled")
        return self._redact(saved)

    async def update_connection(
        self,
        connection_id: str,
        *,
        provider: str | None = None,
        label: str | None = None,
        enabled: bool | None = None,
        capabilities: list[str] | None = None,
        config: dict[str, Any] | None = None,
        secret: dict[str, Any] | None = None,
        clear_secret: bool = False,
    ) -> ProviderConnectionView:
        current = await self._get_required(connection_id)
        entry = self._require_catalog(provider or current.provider)
        cleaned_capabilities = (
            tuple(self._clean_capabilities(entry, capabilities))
            if capabilities is not None
            else current.capabilities
        )
        cleaned_config = (
            self._clean_config(
                entry,
                self._normalize_legacy_config(entry, config),
                fields=entry.config_fields,
                payload_name="config",
            )
            if config is not None
            else dict(current.config)
        )
        encrypted_secret = current.encrypted_secret
        fingerprint = current.secret_fingerprint
        secret_for_validation: dict[str, Any] = {}
        if clear_secret:
            encrypted_secret = ""
            fingerprint = ""
        elif secret is not None:
            meaningful = self._clean_config(
                entry,
                secret,
                fields=entry.auth_fields,
                payload_name="secret",
            )
            secret_for_validation = meaningful
            if meaningful:
                encrypted_secret, fingerprint = self._encrypt_secret(meaningful)
        elif encrypted_secret:
            secret_for_validation = self._cipher.decrypt(encrypted_secret)
        self._validate_required(
            entry,
            config=cleaned_config,
            secret=secret_for_validation,
            has_existing_secret=bool(encrypted_secret),
            enabled=current.enabled if enabled is None else bool(enabled),
            capabilities=cleaned_capabilities,
        )
        await self._assert_runtime_id_available(
            entry,
            config=cleaned_config,
            capabilities=cleaned_capabilities,
            enabled=current.enabled if enabled is None else bool(enabled),
            exclude_id=current.id,
        )
        row = ProviderConnection(
            id=current.id,
            provider=entry.id,
            label=self._clean_label(label if label is not None else current.label, entry),
            enabled=current.enabled if enabled is None else bool(enabled),
            capabilities=cleaned_capabilities,
            config=cleaned_config,
            encrypted_secret=encrypted_secret,
            secret_fingerprint=fingerprint,
            last_validated_at=current.last_validated_at,
            last_validation_error=current.last_validation_error,
            created_at=current.created_at,
            updated_at=datetime.now(timezone.utc),
        )
        saved = await self._repository.save(row)
        event("config.connection.updated", provider_id=runtime_provider_id(saved),
              revision=saved.updated_at.isoformat() if saved.updated_at else "",
              status="enabled" if saved.enabled else "disabled")
        return self._redact(saved)

    async def delete_connection(self, connection_id: str) -> None:
        await self._repository.delete(connection_id)
        event("config.connection.deleted", request_id=connection_id)

    async def record_runtime_status(
        self,
        connection_id: str,
        *,
        error: str | None,
    ) -> None:
        """Persist the outcome of the last runtime sync attempt.

        ``runtime_sync`` calls this after building (or failing to build)
        the adapter for a row, so the admin UI can surface the same
        diagnostic that previously only existed in backend logs. ``error``
        is sanitised here in the same way as test results.
        """
        row = await self._repository.get(connection_id)
        if row is None:
            return
        sanitized = _sanitize_error(error) if error else None
        now = datetime.now(timezone.utc)
        # Avoid writing identical state on every sync — sync runs on every
        # BYOK CRUD plus on app startup, so we'd otherwise churn updated_at
        # for no reason. Skip when the row is already in the target state.
        if sanitized == row.last_validation_error:
            if sanitized is None and row.last_validated_at is not None:
                return
            if sanitized is not None:
                return
        updated = ProviderConnection(
            id=row.id,
            provider=row.provider,
            label=row.label,
            enabled=row.enabled,
            capabilities=row.capabilities,
            config=row.config,
            encrypted_secret=row.encrypted_secret,
            secret_fingerprint=row.secret_fingerprint,
            last_validated_at=None if sanitized else now,
            last_validation_error=sanitized,
            created_at=row.created_at,
            updated_at=now,
        )
        await self._repository.save(updated)

    async def test_connection(
        self,
        connection_id: str,
        *,
        deep: bool = False,
    ) -> ProviderConnectionTestOutcome:
        row = await self._get_required(connection_id)
        probes: tuple[ProbeReport, ...]
        try:
            entry = self._require_catalog(row.provider)
            capabilities = self._clean_capabilities(entry, list(row.capabilities))
            secret = self._cipher.decrypt(row.encrypted_secret) if row.encrypted_secret else {}
            self._validate_required(
                entry,
                config=dict(row.config),
                secret=secret,
                has_existing_secret=bool(row.encrypted_secret),
                enabled=row.enabled,
                capabilities=row.capabilities,
            )
        except Exception as exc:
            probes = _config_check_failure(_sanitize_error(str(exc)))
        else:
            probes = tuple(
                await probe_connection(
                    entry=entry,
                    capabilities=capabilities,
                    config=dict(row.config),
                    secret=secret,
                    deep=deep,
                ),
            )
        error = _first_probe_failure(probes)
        updated = ProviderConnection(
            id=row.id,
            provider=row.provider,
            label=row.label,
            enabled=row.enabled,
            capabilities=row.capabilities,
            config=row.config,
            encrypted_secret=row.encrypted_secret,
            secret_fingerprint=row.secret_fingerprint,
            last_validated_at=None if error else datetime.now(timezone.utc),
            last_validation_error=error,
            created_at=row.created_at,
            updated_at=datetime.now(timezone.utc),
        )
        saved = await self._repository.save(updated)
        return ProviderConnectionTestOutcome(
            connection=self._redact(saved),
            probes=probes,
        )

    async def test_draft_connection(
        self,
        *,
        provider: str,
        enabled: bool,
        capabilities: list[str],
        config: dict[str, Any] | None = None,
        secret: dict[str, Any] | None = None,
        deep: bool = False,
    ) -> ProviderConnectionTestResult:
        probes: tuple[ProbeReport, ...]
        try:
            entry = self._require_catalog(provider)
            cleaned_capabilities = self._clean_capabilities(entry, capabilities)
            cleaned_config = self._clean_config(
                entry,
                self._normalize_legacy_config(entry, config or {}),
                fields=entry.config_fields,
                payload_name="config",
            )
            cleaned_secret = self._clean_config(
                entry,
                secret or {},
                fields=entry.auth_fields,
                payload_name="secret",
            )
            self._validate_required(
                entry,
                config=cleaned_config,
                secret=cleaned_secret,
                has_existing_secret=bool(cleaned_secret),
                enabled=enabled,
                capabilities=capabilities,
            )
        except Exception as exc:
            # Local validation failed → single config_check probe, no
            # network traffic (shared contract).
            probes = _config_check_failure(_sanitize_error(str(exc)))
        else:
            probes = tuple(
                await probe_connection(
                    entry=entry,
                    capabilities=cleaned_capabilities,
                    config=cleaned_config,
                    secret=cleaned_secret,
                    deep=deep,
                ),
            )
        error = _first_probe_failure(probes)
        return ProviderConnectionTestResult(
            ok=error is None,
            last_validated_at=None if error else datetime.now(timezone.utc),
            last_validation_error=error,
            probes=probes,
        )

    async def generate_test_video(
        self,
        *,
        provider: str,
        config: dict[str, Any],
        secret: dict[str, Any],
        prompt: str,
        connection_id: str | None = None,
    ) -> bytes:
        """Generate an isolated preview without saving settings or publishing media."""
        from kokoro_link.domain.entities.character import Character
        from kokoro_link.domain.value_objects.character_state import CharacterState
        from kokoro_link.infrastructure.provider_settings.adapter_builders import (
            build_video_provider,
        )

        entry = self._require_catalog(provider)
        self._clean_capabilities(entry, ["video"])
        prompt = prompt.strip()
        if not prompt or len(prompt) > 2000:
            raise ProviderConnectionError("video test prompt must contain 1–2000 characters")
        stored_secret: dict[str, Any] = {}
        if connection_id:
            current = await self._get_required(connection_id)
            if current.provider != provider:
                raise ProviderConnectionError("connection provider does not match the video draft")
            try:
                stored_secret = await self.get_decrypted_secret(connection_id)
            except ProviderSecretCipherError as exc:
                raise ProviderConnectionError("stored provider secret could not be decrypted") from exc
        cleaned_secret = self._clean_config(
            entry, secret, fields=entry.auth_fields, payload_name="secret",
        )
        effective_secret = {**stored_secret, **cleaned_secret}
        try:
            cleaned_config = self._clean_config(
                entry, self._normalize_legacy_config(entry, config),
                fields=entry.config_fields, payload_name="config",
            )
            self._validate_required(
                entry, config=cleaned_config, secret=effective_secret,
                has_existing_secret=False, enabled=True, capabilities=["video"],
            )
            adapter = build_video_provider(
                ProviderConnection(
                    id="video-generation-test", provider=provider, label="Video test",
                    enabled=True, capabilities=("video",), config=cleaned_config,
                ),
                effective_secret,
            )
            if adapter is None:
                raise ProviderConnectionError("video generation test is not supported by this provider")
            async with asyncio.timeout(1800):
                output = await adapter.generate(
                    character=Character.create(
                        name="Video test", summary="", personality=[], interests=[],
                        speaking_style="", boundaries=[], state=CharacterState(
                            emotion="calm", affection=0, fatigue=0, trust=0, energy=100,
                        ),
                    ),
                    positive=prompt, aspect="landscape", length_frames=81,
                    use_runtime_state=False,
                )
            if not output:
                raise ProviderConnectionError("provider returned no video")
            return output
        except TimeoutError as exc:
            raise ProviderConnectionError("video generation test timed out; the upstream job may still run") from exc
        except Exception as exc:
            detail = _redact_values(
                str(exc), tuple(value for value in effective_secret.values() if isinstance(value, str)),
            )
            raise ProviderConnectionError(_sanitize_error(detail)) from exc

    async def diagnose_draft_payload(
        self,
        *,
        provider: str,
        enabled: bool,
        capabilities: list[str],
        config: dict[str, Any] | None = None,
        secret: dict[str, Any] | None = None,
        connection_id: str | None = None,
        exhaustive: bool = False,
    ) -> ProviderPayloadDiagnosticResult:
        """Run the progressive payload test without changing any row.

        ``connection_id`` is optional and is used only as a secret source
        when an edit form leaves the stored API key blank. The draft config
        still wins, so an operator can change the endpoint/model and test it
        before saving.
        """

        stored_secret: dict[str, Any] = {}
        has_existing_secret = False
        if connection_id:
            current = await self._get_required(connection_id)
            if current.provider != provider:
                raise ProviderConnectionError(
                    "connection provider does not match the diagnostic draft",
                )
            has_existing_secret = bool(current.encrypted_secret)
            if has_existing_secret:
                try:
                    stored_secret = self._cipher.decrypt(current.encrypted_secret)
                except ProviderSecretCipherError as exc:
                    raise ProviderConnectionError(
                        "stored provider secret could not be decrypted",
                    ) from exc
        return await self._diagnose_payload_values(
            provider=provider,
            enabled=enabled,
            capabilities=capabilities,
            config=config or {},
            secret=secret or stored_secret,
            has_existing_secret=has_existing_secret,
            exhaustive=exhaustive,
        )

    async def diagnose_saved_payload(
        self,
        connection_id: str,
        *,
        exhaustive: bool = False,
    ) -> ProviderPayloadDiagnosticResult:
        """Run the progressive payload test against a saved connection."""

        row = await self._get_required(connection_id)
        if row.encrypted_secret:
            try:
                secret = self._cipher.decrypt(row.encrypted_secret)
            except ProviderSecretCipherError as exc:
                raise ProviderConnectionError(
                    "stored provider secret could not be decrypted",
                ) from exc
        else:
            secret = {}
        return await self._diagnose_payload_values(
            provider=row.provider,
            enabled=row.enabled,
            capabilities=list(row.capabilities),
            config=dict(row.config),
            secret=secret,
            has_existing_secret=bool(row.encrypted_secret),
            exhaustive=exhaustive,
        )

    async def _diagnose_payload_values(
        self,
        *,
        provider: str,
        enabled: bool,
        capabilities: list[str],
        config: dict[str, Any],
        secret: dict[str, Any],
        has_existing_secret: bool,
        exhaustive: bool,
    ) -> ProviderPayloadDiagnosticResult:
        """Validate and dispatch one no-write payload diagnostic."""

        effective_secret = dict(secret)
        try:
            entry = self._require_catalog(provider)
            cleaned_capabilities = self._clean_capabilities(entry, capabilities)
            cleaned_config = self._clean_config(
                entry,
                self._normalize_legacy_config(entry, config),
                fields=entry.config_fields,
                payload_name="config",
            )
            cleaned_secret = self._clean_config(
                entry,
                secret,
                fields=entry.auth_fields,
                payload_name="secret",
            )
            effective_secret = cleaned_secret
            self._validate_required(
                entry,
                config=cleaned_config,
                secret=cleaned_secret,
                has_existing_secret=has_existing_secret,
                enabled=enabled,
                capabilities=cleaned_capabilities,
            )
            if "llm" not in cleaned_capabilities:
                raise ProviderConnectionError(
                    "payload diagnostic requires the llm capability",
                )
            checks = tuple(
                await diagnose_llm_payload(
                    entry=entry,
                    config=cleaned_config,
                    secret=cleaned_secret,
                    exhaustive=exhaustive,
                ),
            )
        except Exception as exc:
            checks = (
                PayloadDiagnosticCheck(
                    name="config_check",
                    ok=False,
                    status_code=None,
                    detail=_sanitize_error(str(exc) or exc.__class__.__name__),
                ),
            )
            cleaned_config = config
        checks = _redact_payload_checks(checks, effective_secret)
        model = str(cleaned_config.get("default_model") or "")
        return ProviderPayloadDiagnosticResult(
            ok=any(check.ok for check in checks if check.name != "model_list"),
            model=model,
            exhaustive=exhaustive,
            checks=checks,
        )

    async def _get_required(self, connection_id: str) -> ProviderConnection:
        row = await self._repository.get(connection_id)
        if row is None:
            raise ProviderConnectionError("provider connection not found")
        return row

    def _require_catalog(self, provider: str) -> ProviderCatalogEntry:
        entry = self._catalog.get(provider)
        if entry is None:
            raise ProviderConnectionError(f"unknown provider: {provider}")
        return entry

    def _clean_capabilities(
        self,
        entry: ProviderCatalogEntry,
        capabilities: list[str],
    ) -> list[str]:
        allowed = set(entry.capabilities)
        cleaned: list[str] = []
        for capability in capabilities:
            normalized = str(capability).strip().lower()
            if not normalized:
                continue
            if normalized not in allowed:
                raise ProviderConnectionError(
                    f"{entry.id} does not support capability: {normalized}",
                )
            if normalized not in cleaned:
                cleaned.append(normalized)
        if not cleaned:
            cleaned = [entry.capabilities[0]]
        return cleaned

    def _normalize_legacy_config(
        self,
        entry: ProviderCatalogEntry,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        return normalize_legacy_config(entry.id, config)

    def _clean_config(
        self,
        entry: ProviderCatalogEntry,
        config: dict[str, Any],
        *,
        fields: tuple[Any, ...],
        payload_name: str,
    ) -> dict[str, Any]:
        allowed = {field.key: field for field in fields}
        cleaned: dict[str, Any] = {}
        for key, value in config.items():
            if not isinstance(key, str):
                continue
            normalized_key = key.strip()
            if not normalized_key:
                continue
            field = allowed.get(normalized_key)
            if field is None:
                raise ProviderConnectionError(
                    f"{entry.id} {payload_name} does not support field: {normalized_key}",
                )
            if isinstance(value, str):
                value = value.strip()
            if value in ("", None):
                continue
            if normalized_key == "max_concurrency":
                if isinstance(value, bool):
                    raise ProviderConnectionError(
                        "max_concurrency must be an integer between 1 and 32",
                    )
                try:
                    parsed_int = int(value)
                except (TypeError, ValueError) as exc:
                    raise ProviderConnectionError(
                        "max_concurrency must be an integer between 1 and 32",
                    ) from exc
                if isinstance(value, float) and parsed_int != value:
                    raise ProviderConnectionError(
                        "max_concurrency must be an integer between 1 and 32",
                    )
                if not (1 <= parsed_int <= 32):
                    raise ProviderConnectionError(
                        "max_concurrency must be an integer between 1 and 32",
                    )
                value = parsed_int
            elif normalized_key == "resource_pool":
                slug = str(value).strip().lower()
                if not _RESOURCE_POOL_SLUG_RE.match(slug):
                    raise ProviderConnectionError(
                        "resource_pool must be 1-32 lowercase letters, digits, "
                        "hyphens, or underscores",
                    )
                value = slug
            elif normalized_key == "timeout_seconds":
                if isinstance(value, bool):
                    raise ProviderConnectionError(
                        "timeout_seconds must be an integer between 10 and 1800",
                    )
                try:
                    parsed_timeout = int(value)
                except (TypeError, ValueError) as exc:
                    raise ProviderConnectionError(
                        "timeout_seconds must be an integer between 10 and 1800",
                    ) from exc
                if not (10 <= parsed_timeout <= 1800):
                    raise ProviderConnectionError(
                        "timeout_seconds must be an integer between 10 and 1800",
                    )
                value = parsed_timeout
            if entry.id == "custom_openai_compatible" and normalized_key in {
                "video_size", "video_duration_seconds",
            }:
                from kokoro_link.contracts.video_profile import (
                    normalize_video_duration_seconds,
                    normalize_video_size,
                )
                normalizer = (
                    normalize_video_size if normalized_key == "video_size"
                    else normalize_video_duration_seconds
                )
                try:
                    value = normalizer(value)
                except ValueError as exc:
                    raise ProviderConnectionError(str(exc)) from exc
            if field.options and value not in field.options:
                raise ProviderConnectionError(
                    f"{entry.id} {payload_name} field {normalized_key!r} "
                    f"must be one of: {', '.join(field.options)}",
                )
            cleaned[normalized_key] = value
        return cleaned

    def _validate_required(
        self,
        entry: ProviderCatalogEntry,
        *,
        config: dict[str, Any],
        secret: dict[str, Any],
        has_existing_secret: bool,
        enabled: bool,
        capabilities: tuple[str, ...] | list[str] | None = None,
    ) -> None:
        if not enabled:
            return
        selected_caps = set(capabilities or ())
        for field in entry.config_fields:
            if field.required and field.key not in config:
                raise ProviderConnectionError(
                    f"{entry.id} config requires field: {field.key}",
                )
            # Per-capability required: catalog marks fields (default_model,
            # embedding_model, …) that are mandatory only when the matching
            # capability is selected. Lets one provider definition serve all
            # combinations without forcing irrelevant fields on the user.
            if field.required_for_capabilities and field.key not in config:
                triggered = selected_caps.intersection(field.required_for_capabilities)
                if triggered:
                    raise ProviderConnectionError(
                        f"{entry.id} config requires field {field.key!r} "
                        f"when capability {sorted(triggered)[0]!r} is selected",
                    )
        for field in entry.auth_fields:
            if not field.required:
                continue
            if field.key in secret:
                continue
            if has_existing_secret:
                continue
            raise ProviderConnectionError(
                f"{entry.id} secret requires field: {field.key}",
            )

    async def _assert_runtime_id_available(
        self,
        entry: ProviderCatalogEntry,
        *,
        config: dict[str, Any],
        capabilities: tuple[str, ...] | list[str],
        enabled: bool,
        exclude_id: str | None,
    ) -> None:
        """Refuse a row that would take a runtime id another row already has.

        ``llm`` / ``image`` / ``video`` adapters live in registries keyed by
        id, so two rows resolving to the same id do not coexist — the later
        sync silently replaces the earlier registration and the admin UI
        still shows both as enabled. Catching it here turns that invisible
        loss into a save-time error naming the fix (``connection_slug``).

        Scope of the check mirrors the runtime exactly: same preset, same
        derived id, both enabled, and at least one *registry-keyed*
        capability in common. An ``openai`` llm row and an ``openai`` image
        row keep coexisting (different registries), and tts / embedding /
        search rows are untouched — extra rows there are standby by design.
        """
        scoped = set(capabilities) & IDENTITY_SCOPED_CAPABILITIES
        raw_slug = config.get(CONNECTION_SLUG_FIELD_KEY)
        slug = normalize_connection_slug(raw_slug)
        if raw_slug not in ("", None) and not slug:
            raise ProviderConnectionError(
                f"{CONNECTION_SLUG_FIELD_KEY} must contain ASCII letters or "
                "digits (it becomes part of the provider id used by the "
                "model selector)",
            )
        if not enabled or not scoped:
            return
        desired = (
            f"{entry.id}{RUNTIME_ID_SEPARATOR}{slug}" if slug else entry.id
        )
        for other in await self._repository.list_all():
            if other.id == exclude_id or not other.enabled:
                continue
            if other.provider != entry.id:
                continue
            if not scoped.intersection(other.capabilities):
                continue
            other_slug = normalize_connection_slug(
                other.config.get(CONNECTION_SLUG_FIELD_KEY),
            )
            other_id = (
                f"{other.provider}{RUNTIME_ID_SEPARATOR}{other_slug}"
                if other_slug
                else other.provider
            )
            if other_id != desired:
                continue
            raise ProviderConnectionError(
                f"connection {other.label!r} already serves "
                f"{sorted(scoped.intersection(other.capabilities))[0]} as "
                f"{desired!r}; give this one a distinct "
                f"{CONNECTION_SLUG_FIELD_KEY} so both can run at once",
            )

    def _clean_label(self, label: str, entry: ProviderCatalogEntry) -> str:
        value = str(label or "").strip()
        return value or entry.display_name

    def _encrypt_secret(self, secret: dict[str, Any]) -> tuple[str, str]:
        if not secret:
            return "", ""
        try:
            return self._cipher.encrypt(secret), self._cipher.fingerprint(secret)
        except ProviderSecretCipherError as exc:
            raise ProviderConnectionError(str(exc)) from exc

    def _redact(self, row: ProviderConnection) -> ProviderConnectionView:
        return ProviderConnectionView(
            id=row.id,
            provider=row.provider,
            runtime_provider_id=runtime_provider_id(row),
            label=row.label,
            enabled=row.enabled,
            capabilities=row.capabilities,
            config=dict(row.config),
            secret=ProviderSecretState(
                configured=bool(row.encrypted_secret),
                fingerprint=row.secret_fingerprint,
            ),
            last_validated_at=row.last_validated_at,
            last_validation_error=row.last_validation_error,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
