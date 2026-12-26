"""Sampling and runtime-override helper for Studio LLM generation (I-46 / I-48).

Isolated from chat/proactive ``site.llm_sampling``. Applied strictly to
fiction prose generation/polish paths — never to structured JSON planners,
critics, classifiers, or scene-interaction JSON responses.

For NSFW Studio works (I-48):
- Prose stages prefer ``nsfw_target.sampling`` over conservative
  ``site.studio_sampling``.
- All NSFW Studio calls apply ``with_runtime_overrides`` using the target's
  ``request_timeout_seconds`` and ``max_tokens`` floored at ``2048`` so chat
  length caps never truncate story beats or outline JSON.
- Cloning via ``GatedChatModel`` preserves the ``I-49`` resource slot gate;
  if ``nsfw_target.local_friendly=True`` and the provider has no explicit
  ``resource_slot_policy`` yet, an implicit single-slot lease is acquired via
  ``resource_slot_gate`` while preserving the caller's ``contextvars`` priority.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.contracts.llm import SamplingOverrides, bind_sampling_overrides

STUDIO_NSFW_MAX_TOKENS_FLOOR = 2048
STUDIO_NSFW_DEFAULT_SAMPLING = SamplingOverrides(
    temperature=0.90,
    top_p=0.92,
    presence_penalty=0.35,
    frequency_penalty=0.25,
)


def resolve_studio_sampling_overrides(
    provider: Callable[[], Any] | None,
) -> SamplingOverrides | None:
    """Project a ``StudioSamplingSettings`` snapshot into ``SamplingOverrides``."""
    if provider is None:
        return None
    settings = provider()
    if settings is None or not getattr(settings, "enabled", False):
        return None
    overrides = SamplingOverrides(
        temperature=getattr(settings, "temperature", None),
        top_p=getattr(settings, "top_p", None),
        presence_penalty=getattr(settings, "presence_penalty", None),
        frequency_penalty=getattr(settings, "frequency_penalty", None),
    )
    return None if overrides.is_empty else overrides


def resolve_studio_runtime_overrides(
    nsfw_target: Any | None,
) -> tuple[int | None, float | None]:
    """Return ``(max_tokens, read_timeout_seconds)`` for an NSFW Studio call."""
    if nsfw_target is None:
        return None, None
    raw_max_tokens = getattr(nsfw_target, "max_tokens", None)
    max_tokens = (
        max(int(raw_max_tokens), STUDIO_NSFW_MAX_TOKENS_FLOOR)
        if raw_max_tokens is not None and int(raw_max_tokens) > 0
        else None
    )
    raw_timeout = getattr(nsfw_target, "request_timeout_seconds", None)
    read_timeout = (
        float(raw_timeout)
        if raw_timeout is not None and float(raw_timeout) > 0
        else None
    )
    return max_tokens, read_timeout


def bind_studio_runtime_overrides(model: Any, nsfw_target: Any | None) -> Any:
    """Apply NSFW runtime overrides while preserving ``GatedChatModel`` wrapping."""
    max_tokens, read_timeout = resolve_studio_runtime_overrides(nsfw_target)
    if max_tokens is None and read_timeout is None:
        return model
    binder = getattr(model, "with_runtime_overrides", None)
    if not callable(binder):
        return model
    return binder(max_tokens=max_tokens, read_timeout_seconds=read_timeout)


def _resolve_nsfw_sampling_overrides(nsfw_target: Any | None) -> SamplingOverrides | None:
    if nsfw_target is None:
        return None
    sampling = getattr(nsfw_target, "sampling", None)
    if sampling is None or getattr(sampling, "is_empty", True):
        return None
    return sampling


def _resolver_supports_context(resolver: ModelResolver) -> bool:
    return bool(getattr(resolver, "supports_content_tolerance_routing", False))


async def generate_with_studio_model(
    resolver: ModelResolver,
    prompt: str,
    *,
    character: Any | None = None,
    content_tolerance: str | None = None,
    sampling_settings_provider: Callable[[], Any] | None = None,
    nsfw_target: Any | None = None,
    apply_prose_sampling: bool = False,
    resource_slot_gate: Any | None = None,
) -> str:
    """Resolve, bind optional sampling/runtime overrides, gate if needed, generate."""
    resolve_kwargs: dict[str, Any] = {}
    if character is not None:
        resolve_kwargs["character"] = character
    if content_tolerance is not None:
        resolve_kwargs["content_tolerance"] = content_tolerance

    prose_overrides: SamplingOverrides | None = None
    if apply_prose_sampling:
        if nsfw_target is not None:
            prose_overrides = (
                _resolve_nsfw_sampling_overrides(nsfw_target)
                or STUDIO_NSFW_DEFAULT_SAMPLING
            )
        else:
            prose_overrides = resolve_studio_sampling_overrides(
                sampling_settings_provider,
            )

    max_tokens, read_timeout = resolve_studio_runtime_overrides(nsfw_target)
    needs_binding = (
        prose_overrides is not None
        or max_tokens is not None
        or read_timeout is not None
    )
    needs_implicit_gate = (
        nsfw_target is not None
        and bool(getattr(nsfw_target, "local_friendly", False))
        and resource_slot_gate is not None
    )

    if not needs_binding and not needs_implicit_gate:
        return await resolver.generate(prompt, **resolve_kwargs)

    model, model_id = await resolver.resolve(**resolve_kwargs)
    bound = model
    if prose_overrides is not None:
        bound = bind_sampling_overrides(bound, prose_overrides)
    if max_tokens is not None or read_timeout is not None:
        bound = bind_studio_runtime_overrides(bound, nsfw_target)

    async def _invoke() -> str:
        if model_id is not None:
            return await bound.generate(prompt, model=model_id)
        return await bound.generate(prompt)

    if (
        needs_implicit_gate
        and getattr(model, "resource_slot_policy", None) is None
    ):
        provider_id = str(getattr(nsfw_target, "llm_provider_id", "") or "").strip()
        pool_key = (
            f"provider:{provider_id}"
            if provider_id
            else "provider:nsfw_local_default"
        )
        # Do NOT force a priority here — inherit the caller's
        # resource_priority_scope (P0 for start/advance/interact, P3 for batch).
        async with resource_slot_gate.acquire(
            pool_key=pool_key,
            max_concurrency=1,
            purpose="studio.nsfw_implicit_local",
        ):
            return await _invoke()

    return await _invoke()


async def generate_with_studio_sampling(
    resolver: ModelResolver,
    prompt: str,
    sampling_settings_provider: Callable[[], Any] | None = None,
    *,
    character: Any | None = None,
    content_tolerance: str | None = None,
    nsfw_target: Any | None = None,
    resource_slot_gate: Any | None = None,
) -> str:
    """Resolve the model, bind Studio/NSFW sampling if enabled, and generate."""
    return await generate_with_studio_model(
        resolver,
        prompt,
        character=character,
        content_tolerance=content_tolerance,
        sampling_settings_provider=sampling_settings_provider,
        nsfw_target=nsfw_target,
        apply_prose_sampling=True,
        resource_slot_gate=resource_slot_gate,
    )


__all__ = [
    "STUDIO_NSFW_DEFAULT_SAMPLING",
    "STUDIO_NSFW_MAX_TOKENS_FLOOR",
    "bind_studio_runtime_overrides",
    "generate_with_studio_model",
    "generate_with_studio_sampling",
    "resolve_studio_runtime_overrides",
    "resolve_studio_sampling_overrides",
]
