from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
import inspect
from typing import Protocol


def combine_system_and_user_prompt(
    prompt: str,
    system_prompt: str | None,
) -> str:
    """Fold ``system_prompt`` ahead of ``prompt`` for traces and legacy stubs."""
    if system_prompt and system_prompt.strip():
        return f"{system_prompt}\n\n{prompt}" if prompt else system_prompt
    return prompt


def accepts_system_prompt(fn: object) -> bool:
    """Return True when ``fn`` accepts ``system_prompt`` as a keyword arg."""
    try:
        sig = inspect.signature(fn)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    if "system_prompt" in sig.parameters:
        return True
    return any(
        param.kind is inspect.Parameter.VAR_KEYWORD
        for param in sig.parameters.values()
    )


class ImageInputRejectedError(Exception):
    """Raised by chat adapters when an upstream 4xx indicates the
    request's image parts were rejected; callers may retry once without
    images.

    Fires only when the adapter actually sent image parts and the
    upstream answered with a shape/size/unprocessable 4xx (e.g. a
    text-only model returning ``404 No endpoints found that support
    image input``). Auth / rate-limit / server-error statuses are never
    classified as image rejection.

    ``status_code`` and ``body`` are stored as plain values so this
    contract stays dependency-free — ``contracts/`` must not import
    httpx. The original ``httpx.HTTPStatusError`` is chained via
    ``__cause__`` (``raise ... from err``) at the raise site for
    diagnostics.
    """

    def __init__(self, *, status_code: int, body: str) -> None:
        super().__init__(
            f"upstream rejected image input (status {status_code}): "
            f"{body[:200]}",
        )
        self.status_code = status_code
        self.body = body


@dataclass(frozen=True, slots=True)
class ReasoningOverrides:
    """Routing-level reasoning posture for one LLM call path.

    Resolved from the LLM routing preferences (global per-feature
    override → feature-group override). When a routing entry carries
    reasoning settings, the resolver binds this WHOLE trio onto the
    resolved adapter, replacing the provider connection's own
    reasoning defaults for calls routed through that entry — the
    connection-level ``strip_think_tags`` / ``extra_request_params``
    stay untouched (they are endpoint properties, not per-task
    posture). Adapters consume only the fields their API understands
    and ignore the rest.
    """

    disable_reasoning: bool = False
    reasoning_effort: str | None = None
    thinking_budget_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class SamplingOverrides:
    """Per-call sampling posture for player-visible prose generation (I-45 Phase D).

    Strictly reserved for chat and proactive message drafting — never apply to
    structured JSON observers, judges or extractors. Every field is optional;
    ``None`` leaves the provider's own default untouched.
    """

    temperature: float | None = None
    top_p: float | None = None
    presence_penalty: float | None = None
    frequency_penalty: float | None = None

    @property
    def is_empty(self) -> bool:
        return (
            self.temperature is None
            and self.top_p is None
            and self.presence_penalty is None
            and self.frequency_penalty is None
        )

    def with_retry_bump(
        self,
        *,
        temperature_bump: float = 0.10,
        max_temperature: float = 1.15,
        min_presence_penalty: float = 0.45,
    ) -> "SamplingOverrides":
        """Return a slightly higher-entropy copy for a single quality retry."""
        base_temp = self.temperature if self.temperature is not None else 0.90
        new_temp = round(min(base_temp + max(0.0, temperature_bump), max_temperature), 4)
        base_presence = self.presence_penalty if self.presence_penalty is not None else 0.0
        bumped_presence = base_presence + 0.10 if self.presence_penalty is not None else min_presence_penalty
        new_presence = round(min(max(bumped_presence, min_presence_penalty), 0.70 if min_presence_penalty <= 0.70 else min_presence_penalty), 4)
        return SamplingOverrides(
            temperature=new_temp,
            top_p=self.top_p,
            presence_penalty=new_presence,
            frequency_penalty=self.frequency_penalty,
        )


def bind_sampling_overrides(
    model: "ChatModelPort",
    overrides: SamplingOverrides | None,
) -> "ChatModelPort":
    """Return a clone of ``model`` carrying ``overrides`` when supported.

    Adapters/stubs without ``with_sampling_overrides`` pass through untouched.
    """
    if overrides is None or overrides.is_empty:
        return model
    binder = getattr(model, "with_sampling_overrides", None)
    if callable(binder):
        return binder(overrides)
    return model


def bind_runtime_overrides(
    model: "ChatModelPort",
    *,
    max_tokens: int | None = None,
    read_timeout_seconds: float | None = None,
) -> "ChatModelPort":
    """Return a clone of ``model`` carrying per-call max_tokens / read timeout."""
    if max_tokens is None and read_timeout_seconds is None:
        return model
    binder = getattr(model, "with_runtime_overrides", None)
    if callable(binder):
        return binder(
            max_tokens=max_tokens,
            read_timeout_seconds=read_timeout_seconds,
        )
    return model


class ChatModelPort(Protocol):
    provider_id: str
    supports_vision: bool
    """Whether the underlying model can ingest images.

    Implementations set this to ``True`` when the operator has
    explicitly opted in (the provider adapter has no reliable way to
    auto-detect multimodal capability for self-hosted endpoints like
    LM Studio). Callers use it to decide whether to forward image URLs
    or to drop them and append a text placeholder instead. An LLM
    routing entry (per feature / group / active_model) may override
    this connection-level flag for calls resolved through it, since one
    aggregator connection can front both vision and text-only models."""
    prefers_public_image_urls: bool
    """Whether storage-backed images should use an absolute public URL.

    Hosted Cloud sets this because image bytes must not be base64-expanded
    into the bounded Core-to-Gateway JSON body. Direct/self-host adapters keep
    it false and retain the reliable inline-data behavior. Decorators must
    forward the value from their inner adapter.
    """

    async def generate(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        """Generate a chat reply.

        ``image_urls`` is a (possibly empty) list of HTTP(S) URLs the
        caller wants the model to see. Vision-capable implementations
        attach them to the user message; non-vision implementations
        ignore them silently (the caller is expected to downgrade with
        a text placeholder before calling, using ``supports_vision``).

        ``model`` optionally overrides the provider's default model
        for this one call. ``None`` uses whatever the adapter was
        constructed with. Adapters that don't support per-call
        overrides may ignore it.

        ``system_prompt`` optionally passes the cacheable prompt prefix
        separately from the per-turn user message."""

    async def generate_stream(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        """Generate a chat reply as a stream of text chunks."""
        ...

    async def list_models(self) -> list[str]:
        """Return the model IDs the provider currently offers.

        Used by the UI to populate a second-level "which model" dropdown
        once the operator has picked a provider. Adapters that don't
        enumerate models (fake provider, single-model endpoints) may
        return a one-element list containing their default, or an
        empty list to signal "no choice — use whatever's configured"."""


class ChatModelRegistryPort(Protocol):
    def list_ids(self) -> list[str]:
        """List available provider ids."""

    def resolve(self, provider_id: str) -> ChatModelPort:
        """Resolve provider implementation."""
