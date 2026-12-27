"""Pre-first-token failover wrapper for :class:`ChatModelPort` (I-07).

Hard invariants:
- NEVER switches provider after ANY non-empty chunk has been yielded to
  the caller (prevents duplicate or spliced assistant replies).
- ALWAYS ``aclose()``s a failed stream iterator before advancing to the
  next candidate so any inner ``GatedChatModel`` releases its slot first.
- NEVER passes the primary's ``model`` kwarg to a fallback candidate:
  fallbacks strictly use their own configured ``model_id`` (or ``None``).
- NEVER fails over on HTTP 400 validation errors or ``CancelledError``.
- Emits structured ``routing.failover`` diagnostic events containing NO
  prompts, completions, or secrets.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from kokoro_link.contracts.llm import (
    ChatModelPort,
    ReasoningOverrides,
    SamplingOverrides,
)
from kokoro_link.infrastructure.llm.circuit_breaker import ProviderCircuitBreaker
from kokoro_link.infrastructure.llm.openai_compatible import (
    OpenAICompatibleStreamError,
)
from kokoro_link.infrastructure.observability.runtime_diagnostics import (
    event as diag_event,
)

_LOGGER = logging.getLogger(__name__)

_FAILOVER_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504, 529})


@dataclass(frozen=True, slots=True)
class FailoverCandidate:
    provider_id: str
    model: ChatModelPort
    model_id: str | None = None
    is_primary: bool = False


def classify_failover_error(exc: BaseException) -> str | None:
    """Return short structured reason code if *exc* justifies failover, else ``None``."""
    if isinstance(exc, asyncio.CancelledError):
        return None
    if isinstance(exc, OpenAICompatibleStreamError):
        return f"stream_{exc.code}" if exc.retryable else None
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(exc, (httpx.ConnectError, httpx.NetworkError, httpx.RemoteProtocolError)):
        return "network_error"
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code if exc.response is not None else 0
        if code in _FAILOVER_HTTP_STATUSES:
            return f"http_{code}"
        return None
    # Surface wrapped timeouts/errors carrying an explicit status_code attribute
    status_code = getattr(exc, "status_code", None)
    if isinstance(status_code, int) and status_code in _FAILOVER_HTTP_STATUSES:
        return f"http_{status_code}"
    return None


def _candidate_has_vision(candidate: FailoverCandidate) -> bool:
    return bool(getattr(candidate.model, "supports_vision", False))


class FailoverChatModel(ChatModelPort):
    """Ordered failover wrapper around a primary and fallback LLM adapters."""

    def __init__(
        self,
        *,
        candidates: Sequence[FailoverCandidate],
        circuit_breaker: ProviderCircuitBreaker,
        feature_key: str | None = None,
        first_token_timeout_seconds: float = 25.0,
        local_first_token_timeout_seconds: float = 90.0,
        breaker_failure_threshold: int = 2,
        breaker_cooldown_seconds: float = 60.0,
        max_fallbacks: int = 2,
    ) -> None:
        if not candidates:
            raise ValueError("FailoverChatModel requires at least one candidate")
        self._candidates: tuple[FailoverCandidate, ...] = tuple(candidates)
        self._breaker = circuit_breaker
        self._feature_key = feature_key or ""
        self._ttft_cloud = max(5.0, float(first_token_timeout_seconds))
        self._ttft_local = max(10.0, float(local_first_token_timeout_seconds))
        self._threshold = max(1, int(breaker_failure_threshold))
        self._cooldown = max(10.0, float(breaker_cooldown_seconds))
        self._max_fallbacks = max(0, int(max_fallbacks))
        self._last_used: FailoverCandidate = self._candidates[0]
        self._last_model_id: str | None = self._candidates[0].model_id

    # ---- transparent metadata / wrapper contract ----------------------

    @property
    def _primary(self) -> FailoverCandidate:
        return self._candidates[0]

    @property
    def provider_id(self) -> str:
        return self._last_used.provider_id or getattr(self._primary.model, "provider_id", "")

    @property
    def supports_vision(self) -> bool:
        return bool(getattr(self._primary.model, "supports_vision", False))

    @property
    def prefers_public_image_urls(self) -> bool:
        return bool(getattr(self._primary.model, "prefers_public_image_urls", False))

    @property
    def is_single_slot(self) -> bool:
        return bool(getattr(self._primary.model, "is_single_slot", False))

    @property
    def resource_slot_policy(self):
        return getattr(self._primary.model, "resource_slot_policy", None)

    @property
    def resource_pool_key(self) -> str | None:
        return getattr(self._primary.model, "resource_pool_key", None)

    @property
    def last_usage(self):
        return getattr(self._last_used.model, "last_usage", None)

    @property
    def last_model_id(self) -> str | None:
        return getattr(self._last_used.model, "last_model_id", self._last_model_id)

    def _clone_with(self, fn) -> "FailoverChatModel":
        clone = copy.copy(self)
        new_candidates: list[FailoverCandidate] = []
        for cand in self._candidates:
            updated_model = fn(cand.model)
            new_candidates.append(FailoverCandidate(
                provider_id=cand.provider_id,
                model=updated_model,
                model_id=cand.model_id,
                is_primary=cand.is_primary,
            ))
        clone._candidates = tuple(new_candidates)
        clone._last_used = clone._candidates[0]
        return clone

    def with_sampling_overrides(self, overrides: SamplingOverrides | None) -> "FailoverChatModel":
        return self._clone_with(
            lambda m: m.with_sampling_overrides(overrides)
            if hasattr(m, "with_sampling_overrides") else m,
        )

    def with_runtime_overrides(
        self,
        *,
        max_tokens: int | None = None,
        read_timeout_seconds: float | None = None,
    ) -> "FailoverChatModel":
        def _apply(m):
            fn = getattr(m, "with_runtime_overrides", None)
            if callable(fn):
                return fn(max_tokens=max_tokens, read_timeout_seconds=read_timeout_seconds)
            return m
        return self._clone_with(_apply)

    def with_reasoning_overrides(self, overrides: ReasoningOverrides) -> "FailoverChatModel":
        # Only propagate onto primary; fallbacks keep their own connection defaults
        # so an incompatible reasoning budget never breaks a different model family.
        clone = copy.copy(self)
        primary = self._candidates[0]
        fn = getattr(primary.model, "with_reasoning_overrides", None)
        updated = fn(overrides) if callable(fn) else primary.model
        clone._candidates = (
            FailoverCandidate(
                provider_id=primary.provider_id,
                model=updated,
                model_id=primary.model_id,
                is_primary=True,
            ),
            *self._candidates[1:],
        )
        clone._last_used = clone._candidates[0]
        return clone

    def with_supports_vision(self, value: bool) -> "FailoverChatModel":
        clone = copy.copy(self)
        primary = self._candidates[0]
        fn = getattr(primary.model, "with_supports_vision", None)
        updated = fn(value) if callable(fn) else primary.model
        clone._candidates = (
            FailoverCandidate(
                provider_id=primary.provider_id,
                model=updated,
                model_id=primary.model_id,
                is_primary=True,
            ),
            *self._candidates[1:],
        )
        clone._last_used = clone._candidates[0]
        return clone

    async def list_models(self) -> list[str]:
        return await self._primary.model.list_models()

    # ---- candidate ordering & invocation helpers ----------------------

    def _ttft_for(self, candidate: FailoverCandidate) -> float:
        return (
            self._ttft_local
            if bool(getattr(candidate.model, "is_single_slot", False))
            else self._ttft_cloud
        )

    def _breaker_key(self, candidate: FailoverCandidate, model_arg: str | None) -> str:
        return self._breaker.key("llm", candidate.provider_id, model_arg or candidate.model_id)

    def _ordered_candidates(
        self,
        *,
        require_vision: bool,
        primary_model_arg: str | None,
    ) -> list[tuple[FailoverCandidate, str | None]]:
        max_total = 1 + self._max_fallbacks
        eligible: list[tuple[FailoverCandidate, str | None]] = []
        for idx, cand in enumerate(self._candidates):
            if idx > 0 and require_vision and not _candidate_has_vision(cand):
                continue
            model_arg = primary_model_arg if cand.is_primary else cand.model_id
            eligible.append((cand, model_arg))
            if len(eligible) >= max_total:
                break

        if not eligible:
            return [(self._primary, primary_model_arg)]

        open_filtered = [
            pair for pair in eligible
            if not self._breaker.is_open(self._breaker_key(pair[0], pair[1]))
        ]
        # Fail-open to primary if every candidate is cooling down
        return open_filtered if open_filtered else [eligible[0]]

    @staticmethod
    def _kwargs_for(
        cand: FailoverCandidate,
        model_arg: str | None,
        base_kwargs: dict[str, Any],
    ) -> dict[str, Any]:
        call_kwargs = dict(base_kwargs)
        if cand.is_primary:
            if model_arg is not None:
                call_kwargs["model"] = model_arg
        else:
            if model_arg is not None:
                call_kwargs["model"] = model_arg
            else:
                call_kwargs.pop("model", None)
        return call_kwargs

    def _emit_failover(
        self,
        *,
        from_cand: FailoverCandidate,
        from_model: str | None,
        to_cand: FailoverCandidate,
        to_model: str | None,
        reason_code: str,
        elapsed_ms: int,
        attempt_index: int,
    ) -> None:
        diag_event(
            "routing.failover",
            kind="llm",
            feature_key=self._feature_key,
            from_provider=from_cand.provider_id,
            from_model=from_model or "",
            to_provider=to_cand.provider_id,
            to_model=to_model or "",
            reason_code=reason_code,
            elapsed_ms=elapsed_ms,
            attempt_index=attempt_index,
        )
        _LOGGER.warning(
            "LLM failover feature=%s %s/%s -> %s/%s reason=%s elapsed_ms=%d attempt=%d",
            self._feature_key or "-",
            from_cand.provider_id,
            from_model or "-",
            to_cand.provider_id,
            to_model or "-",
            reason_code,
            elapsed_ms,
            attempt_index,
        )

    # ---- ChatModelPort methods ----------------------------------------

    async def generate(self, prompt: str, **kwargs: Any) -> str:
        text, _ = await self.generate_with_finish(prompt, **kwargs)
        return text

    async def generate_with_finish(self, prompt: str, **kwargs: Any) -> tuple[str, str | None]:
        image_urls = kwargs.get("image_urls") or ()
        require_vision = bool(image_urls)
        primary_model_arg = kwargs.get("model") or self._primary.model_id
        plan = self._ordered_candidates(
            require_vision=require_vision,
            primary_model_arg=primary_model_arg,
        )
        last_exc: BaseException | None = None
        for attempt_idx, (cand, model_arg) in enumerate(plan):
            call_kwargs = self._kwargs_for(cand, model_arg, kwargs)
            bkey = self._breaker_key(cand, model_arg)
            t0 = time.monotonic()
            try:
                fn = getattr(cand.model, "generate_with_finish", None)
                if callable(fn):
                    text, finish = await fn(prompt, **call_kwargs)
                else:
                    text = await cand.model.generate(prompt, **call_kwargs)
                    finish = None
                self._breaker.record_success(bkey)
                self._last_used = cand
                self._last_model_id = model_arg
                return text, finish
            except Exception as exc:
                reason = classify_failover_error(exc)
                if reason is None:
                    raise
                self._breaker.record_failure(
                    bkey,
                    threshold=self._threshold,
                    cooldown_seconds=self._cooldown,
                    reason=reason,
                )
                last_exc = exc
                elapsed_ms = int((time.monotonic() - t0) * 1000)
                if attempt_idx + 1 < len(plan):
                    next_cand, next_model = plan[attempt_idx + 1]
                    self._emit_failover(
                        from_cand=cand,
                        from_model=model_arg,
                        to_cand=next_cand,
                        to_model=next_model,
                        reason_code=reason,
                        elapsed_ms=elapsed_ms,
                        attempt_index=attempt_idx + 1,
                    )
                    continue
                raise
        assert last_exc is not None
        raise last_exc

    async def generate_stream(self, prompt: str, **kwargs: Any) -> AsyncIterator[str]:
        image_urls = kwargs.get("image_urls") or ()
        require_vision = bool(image_urls)
        primary_model_arg = kwargs.get("model") or self._primary.model_id
        plan = self._ordered_candidates(
            require_vision=require_vision,
            primary_model_arg=primary_model_arg,
        )
        last_exc: BaseException | None = None
        for attempt_idx, (cand, model_arg) in enumerate(plan):
            call_kwargs = self._kwargs_for(cand, model_arg, kwargs)
            bkey = self._breaker_key(cand, model_arg)
            ttft = self._ttft_for(cand)
            t0 = time.monotonic()
            stream_obj = cand.model.generate_stream(prompt, **call_kwargs)
            aiter = stream_obj.__aiter__()
            yielded_chars = 0
            try:
                # Strictly enforce TTFT deadline only until the first non-empty chunk.
                first_chunk: str | None = None
                while True:
                    remaining = max(0.05, ttft - (time.monotonic() - t0))
                    try:
                        chunk = await asyncio.wait_for(aiter.__anext__(), timeout=remaining)
                    except StopAsyncIteration:
                        first_chunk = None
                        break
                    if chunk:
                        first_chunk = chunk
                        break
                self._breaker.record_success(bkey)
                self._last_used = cand
                self._last_model_id = model_arg
                if first_chunk is not None:
                    yielded_chars += len(first_chunk)
                    yield first_chunk
                async for chunk in aiter:
                    if chunk:
                        yielded_chars += len(chunk)
                    yield chunk
                return
            except Exception as exc:
                # Once any token reached the caller, NEVER switch providers.
                if yielded_chars > 0:
                    raise
                reason = classify_failover_error(exc)
                if reason is None:
                    raise
                self._breaker.record_failure(
                    bkey,
                    threshold=self._threshold,
                    cooldown_seconds=self._cooldown,
                    reason=reason,
                )
                last_exc = exc
                elapsed_ms = int((time.monotonic() - t0) * 1000)
                if attempt_idx + 1 < len(plan):
                    next_cand, next_model = plan[attempt_idx + 1]
                    self._emit_failover(
                        from_cand=cand,
                        from_model=model_arg,
                        to_cand=next_cand,
                        to_model=next_model,
                        reason_code=reason,
                        elapsed_ms=elapsed_ms,
                        attempt_index=attempt_idx + 1,
                    )
                    continue
                raise
            finally:
                aclose = getattr(aiter, "aclose", None)
                if callable(aclose):
                    try:
                        await aclose()
                    except Exception:
                        pass
        assert last_exc is not None
        raise last_exc
