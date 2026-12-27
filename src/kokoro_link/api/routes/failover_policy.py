"""Admin API endpoints for primary/secondary API failover policy (I-07)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import get_container, require_admin
from kokoro_link.application.services.failover_policy_store import (
    FailoverPolicyBundle,
    FailoverTargetSpec,
    ImageFailoverPolicy,
    LlmFailoverPolicy,
    read_failover_policy,
    write_failover_policy,
)
from kokoro_link.bootstrap.container import ServiceContainer

router = APIRouter(tags=["failover-policy"])


class FailoverTargetPayload(BaseModel):
    provider_id: str = Field(..., min_length=1)
    model_id: str | None = None
    enabled: bool = True


class LlmFailoverPolicyPayload(BaseModel):
    enabled: bool = False
    first_token_timeout_seconds: float = Field(25.0, ge=5.0, le=300.0)
    local_first_token_timeout_seconds: float = Field(90.0, ge=10.0, le=600.0)
    breaker_failure_threshold: int = Field(2, ge=1, le=10)
    breaker_cooldown_seconds: float = Field(60.0, ge=10.0, le=600.0)
    max_fallbacks: int = Field(2, ge=0, le=5)
    global_chain: list[FailoverTargetPayload] = Field(default_factory=list)
    feature_chains: dict[str, list[FailoverTargetPayload]] = Field(default_factory=dict)
    nsfw_chain: list[FailoverTargetPayload] = Field(default_factory=list)


class ImageFailoverPolicyPayload(BaseModel):
    enabled: bool = False
    retry_same_once: bool = True
    timeout_seconds: float = Field(90.0, ge=15.0, le=300.0)
    global_chain: list[str] = Field(default_factory=list)
    feature_chains: dict[str, list[str]] = Field(default_factory=dict)


class FailoverPolicyResponse(BaseModel):
    llm: LlmFailoverPolicyPayload
    image: ImageFailoverPolicyPayload
    available_providers: list[str] = Field(default_factory=list)
    available_image_profiles: list[str] = Field(default_factory=list)
    breakers: list[dict] = Field(default_factory=list)


class UpdateFailoverPolicyRequest(BaseModel):
    llm: LlmFailoverPolicyPayload
    image: ImageFailoverPolicyPayload


def _require_kv(container: ServiceContainer):
    repo = getattr(container, "runtime_settings_repository", None)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="runtime settings store not wired",
        )
    return repo


def _registered_providers(container: ServiceContainer) -> list[str]:
    registry = getattr(container, "model_registry", None)
    if registry is None:
        return []
    list_ids = getattr(registry, "list_ids", None)
    if callable(list_ids):
        return sorted(str(x) for x in list_ids())
    ids = getattr(registry, "provider_ids", None)
    if callable(ids):
        return sorted(str(x) for x in ids())
    if isinstance(ids, (list, tuple, set, frozenset)):
        return sorted(str(x) for x in ids)
    return []


def _registered_image_profiles(container: ServiceContainer) -> list[str]:
    registry = getattr(container, "image_profile_registry", None)
    if registry is None:
        return []
    ids = getattr(registry, "profile_ids", None)
    if isinstance(ids, (list, tuple, set, frozenset)):
        return sorted(str(x) for x in ids)
    return []


def _bundle_to_response(
    bundle: FailoverPolicyBundle,
    container: ServiceContainer,
) -> FailoverPolicyResponse:
    breaker = getattr(container, "provider_circuit_breaker", None)
    return FailoverPolicyResponse(
        llm=LlmFailoverPolicyPayload(
            enabled=bundle.llm.enabled,
            first_token_timeout_seconds=bundle.llm.first_token_timeout_seconds,
            local_first_token_timeout_seconds=bundle.llm.local_first_token_timeout_seconds,
            breaker_failure_threshold=bundle.llm.breaker_failure_threshold,
            breaker_cooldown_seconds=bundle.llm.breaker_cooldown_seconds,
            max_fallbacks=bundle.llm.max_fallbacks,
            global_chain=[
                FailoverTargetPayload(
                    provider_id=t.provider_id, model_id=t.model_id, enabled=t.enabled,
                )
                for t in bundle.llm.global_chain
            ],
            feature_chains={
                k: [
                    FailoverTargetPayload(
                        provider_id=t.provider_id, model_id=t.model_id, enabled=t.enabled,
                    )
                    for t in v
                ]
                for k, v in bundle.llm.feature_chains.items()
            },
            nsfw_chain=[
                FailoverTargetPayload(
                    provider_id=t.provider_id, model_id=t.model_id, enabled=t.enabled,
                )
                for t in bundle.llm.nsfw_chain
            ],
        ),
        image=ImageFailoverPolicyPayload(
            enabled=bundle.image.enabled,
            retry_same_once=bundle.image.retry_same_once,
            timeout_seconds=bundle.image.timeout_seconds,
            global_chain=list(bundle.image.global_chain),
            feature_chains={k: list(v) for k, v in bundle.image.feature_chains.items()},
        ),
        available_providers=_registered_providers(container),
        available_image_profiles=_registered_image_profiles(container),
        breakers=breaker.snapshot() if breaker is not None else [],
    )


@router.get("/system/failover-policy", response_model=FailoverPolicyResponse)
async def get_failover_policy(
    container: ServiceContainer = Depends(get_container),
    _admin=Depends(require_admin),
) -> FailoverPolicyResponse:
    repo = _require_kv(container)
    bundle = await read_failover_policy(repo)
    return _bundle_to_response(bundle, container)


@router.put("/system/failover-policy", response_model=FailoverPolicyResponse)
async def put_failover_policy(
    payload: UpdateFailoverPolicyRequest,
    container: ServiceContainer = Depends(get_container),
    _admin=Depends(require_admin),
) -> FailoverPolicyResponse:
    repo = _require_kv(container)
    known_providers = set(_registered_providers(container))
    known_profiles = set(_registered_image_profiles(container))

    def _validate_specs(items: list[FailoverTargetPayload]) -> tuple[FailoverTargetSpec, ...]:
        out: list[FailoverTargetSpec] = []
        for item in items:
            pid = item.provider_id.strip()
            if known_providers and pid not in known_providers:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unknown provider_id: {pid}",
                )
            mid = item.model_id.strip() if item.model_id and item.model_id.strip() else None
            out.append(FailoverTargetSpec(provider_id=pid, model_id=mid, enabled=item.enabled))
        return tuple(out)

    def _validate_profiles(items: list[str]) -> tuple[str, ...]:
        out: list[str] = []
        for raw in items:
            pid = raw.strip()
            if not pid:
                continue
            if known_profiles and pid not in known_profiles:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unknown image profile_id: {pid}",
                )
            out.append(pid)
        return tuple(out)

    bundle = FailoverPolicyBundle(
        llm=LlmFailoverPolicy(
            enabled=payload.llm.enabled,
            first_token_timeout_seconds=payload.llm.first_token_timeout_seconds,
            local_first_token_timeout_seconds=payload.llm.local_first_token_timeout_seconds,
            breaker_failure_threshold=payload.llm.breaker_failure_threshold,
            breaker_cooldown_seconds=payload.llm.breaker_cooldown_seconds,
            max_fallbacks=payload.llm.max_fallbacks,
            global_chain=_validate_specs(payload.llm.global_chain),
            feature_chains={
                k.strip(): _validate_specs(v)
                for k, v in payload.llm.feature_chains.items()
                if k.strip() and v
            },
            nsfw_chain=_validate_specs(payload.llm.nsfw_chain),
        ),
        image=ImageFailoverPolicy(
            enabled=payload.image.enabled,
            retry_same_once=payload.image.retry_same_once,
            timeout_seconds=payload.image.timeout_seconds,
            global_chain=_validate_profiles(payload.image.global_chain),
            feature_chains={
                k.strip(): _validate_profiles(v)
                for k, v in payload.image.feature_chains.items()
                if k.strip() and v
            },
        ),
    )
    saved = await write_failover_policy(repo, bundle)
    return _bundle_to_response(saved, container)
