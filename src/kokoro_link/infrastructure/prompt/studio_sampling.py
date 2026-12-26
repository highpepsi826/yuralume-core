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
from kokoro_link.infrastructure.observability.runtime_diagnostics import event

STUDIO_NSFW_MAX_TOKENS_FLOOR = 2048
_TRUNCATION_FINISH_REASONS = frozenset({"length", "max_tokens"})
_CONTINUATION_TAIL_CHARS = 800
_CONTINUATION_OVERLAP_MAX_CHARS = 120


def has_unclosed_code_fence(text: str) -> bool:
    """Return True when Markdown fenced code blocks (``` or ~~~) are unclosed."""
    open_marker = ""
    for line in (text or "").splitlines():
        stripped = line.lstrip()
        if len(stripped) < 3 or stripped[0] not in ("`", "~"):
            continue
        ch = stripped[0]
        count = 0
        while count < len(stripped) and stripped[count] == ch:
            count += 1
        marker = ch * count
        if not open_marker:
            open_marker = marker
        elif ch == open_marker[0] and count >= len(open_marker) and not stripped[count:].strip():
            open_marker = ""
    return bool(open_marker)


def stitch_continuation(prefix: str, continuation: str) -> str:
    """Join continuation onto prefix, stripping any repeated overlap boundary."""
    if not continuation:
        return prefix
    if not prefix:
        return continuation
    cont = continuation.lstrip("\r\n")
    max_check = min(len(prefix), len(cont), _CONTINUATION_OVERLAP_MAX_CHARS)
    for overlap in range(max_check, 3, -1):
        if prefix[-overlap:] == cont[:overlap]:
            return prefix + cont[overlap:]
    return prefix + cont


def _should_continue(text: str, finish_reason: str | None) -> bool:
    if not text or not text.strip():
        return False
    if finish_reason and finish_reason.strip().lower() in _TRUNCATION_FINISH_REASONS:
        return True
    return has_unclosed_code_fence(text)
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
    auto_continue_on_truncation: bool = False,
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

    if not needs_binding and not needs_implicit_gate and not auto_continue_on_truncation:
        return await resolver.generate(prompt, **resolve_kwargs)

    model, model_id = await resolver.resolve(**resolve_kwargs)
    bound = model
    if prose_overrides is not None:
        bound = bind_sampling_overrides(bound, prose_overrides)
    if max_tokens is not None or read_timeout is not None:
        bound = bind_studio_runtime_overrides(bound, nsfw_target)

    async def _invoke_once(call_prompt: str) -> tuple[str, str | None]:
        fn = getattr(bound, "generate_with_finish", None)
        if callable(fn):
            if model_id is not None:
                return await fn(call_prompt, model=model_id)
            return await fn(call_prompt)
        if model_id is not None:
            return await bound.generate(call_prompt, model=model_id), None
        return await bound.generate(call_prompt), None

    is_single_slot = bool(getattr(model, "is_single_slot", False)) or bool(
        nsfw_target is not None and getattr(nsfw_target, "local_friendly", False),
    )

    async def _invoke() -> str:
        text, finish_reason = await _invoke_once(prompt)
        if (
            auto_continue_on_truncation
            and not is_single_slot
            and _should_continue(text, finish_reason)
        ):
            tail = text[-_CONTINUATION_TAIL_CHARS:]
            cont_prompt = (
                "你剛才的正文因長度限制在中途截斷。請緊接以下結尾直接續寫剩餘情節直到自然收束，"
                "不要重複已寫出的句子，不要加前言或解釋：\n\n"
                f"{tail}"
            )
            cont_text, cont_finish = await _invoke_once(cont_prompt)
            if cont_text and cont_text.strip():
                event(
                    "studio.truncation_continued",
                    provider_id=str(getattr(bound, "provider_id", "") or ""),
                    model_id=str(model_id or ""),
                    initial_finish_reason=finish_reason or "unclosed_fence",
                    continuation_finish_reason=cont_finish or "",
                    initial_chars=len(text),
                    continuation_chars=len(cont_text),
                )
                return stitch_continuation(text, cont_text)
        return text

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
    auto_continue_on_truncation: bool = False,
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
        auto_continue_on_truncation=auto_continue_on_truncation,
    )


__all__ = [
    "STUDIO_NSFW_DEFAULT_SAMPLING",
    "STUDIO_NSFW_MAX_TOKENS_FLOOR",
    "bind_studio_runtime_overrides",
    "generate_with_studio_model",
    "generate_with_studio_sampling",
    "has_unclosed_code_fence",
    "resolve_studio_runtime_overrides",
    "resolve_studio_sampling_overrides",
    "stitch_continuation",
]
