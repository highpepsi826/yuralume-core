"""SFW image provider retry & fallback wrapper (I-07 / I-43 synergy).

Never used when ``content_mode == "nsfw"`` or ``image_profile_id is None``.
On transient errors (timeout, HTTP 429/500/502/503/504), optionally retries
the primary once with a short backoff before moving to the next SFW profile.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass

from kokoro_link.contracts.image_provider import (
    ImageGenerationError,
    ImageProviderPort,
    ImageTimeoutError,
)
from kokoro_link.infrastructure.llm.circuit_breaker import ProviderCircuitBreaker
from kokoro_link.infrastructure.observability.runtime_diagnostics import (
    event as diag_event,
)

_LOGGER = logging.getLogger(__name__)
_TRANSIENT_HTTP_RE = re.compile(r"\b(429|500|502|503|504|529)\b")


@dataclass(frozen=True, slots=True)
class ImageFailoverCandidate:
    profile_id: str
    provider: ImageProviderPort


def _is_retryable_image_error(exc: BaseException) -> str | None:
    if isinstance(exc, asyncio.CancelledError):
        return None
    if isinstance(exc, (ImageTimeoutError, asyncio.TimeoutError, TimeoutError)):
        return "timeout"
    if isinstance(exc, ImageGenerationError):
        match = _TRANSIENT_HTTP_RE.search(str(exc))
        if match:
            return f"http_{match.group(1)}"
        text = str(exc).lower()
        if any(k in text for k in ("timed out", "timeout", "gateway", "overloaded", "connection")):
            return "transient_error"
    return None


class FailoverImageProvider(ImageProviderPort):
    """Wraps a primary SFW image profile and ordered backup profiles."""

    def __init__(
        self,
        *,
        candidates: Sequence[ImageFailoverCandidate],
        circuit_breaker: ProviderCircuitBreaker,
        feature_key: str | None = None,
        retry_same_once: bool = True,
        retry_backoff_seconds: float = 1.5,
        breaker_threshold: int = 2,
        breaker_cooldown_seconds: float = 60.0,
    ) -> None:
        if not candidates:
            raise ValueError("FailoverImageProvider requires at least one candidate")
        self._candidates = tuple(candidates)
        self._breaker = circuit_breaker
        self._feature_key = feature_key or ""
        self._retry_same_once = bool(retry_same_once)
        self._retry_backoff = max(0.0, float(retry_backoff_seconds))
        self._threshold = max(1, int(breaker_threshold))
        self._cooldown = max(10.0, float(breaker_cooldown_seconds))
        self._last_used = self._candidates[0]

    @property
    def provider_id(self) -> str:
        return getattr(self._last_used.provider, "provider_id", self._last_used.profile_id)

    @property
    def last_model_id(self) -> str | None:
        return getattr(self._last_used.provider, "last_model_id", None)

    @property
    def last_usage(self):
        return getattr(self._last_used.provider, "last_usage", None)

    def _ordered(self) -> list[ImageFailoverCandidate]:
        healthy = [
            c for c in self._candidates
            if not self._breaker.is_open(self._breaker.key("image", c.profile_id))
        ]
        return healthy if healthy else [self._candidates[0]]

    async def generate(self, **kwargs) -> list[bytes]:
        plan = self._ordered()
        last_exc: BaseException | None = None
        for idx, cand in enumerate(plan):
            bkey = self._breaker.key("image", cand.profile_id)
            max_attempts = 2 if (idx == 0 and self._retry_same_once) else 1
            for sub in range(max_attempts):
                t0 = time.monotonic()
                try:
                    result = await cand.provider.generate(**kwargs)
                    self._breaker.record_success(bkey)
                    self._last_used = cand
                    return result
                except Exception as exc:
                    reason = _is_retryable_image_error(exc)
                    if reason is None:
                        raise
                    last_exc = exc
                    if sub + 1 < max_attempts:
                        if self._retry_backoff > 0:
                            await asyncio.sleep(self._retry_backoff)
                        continue
                    self._breaker.record_failure(
                        bkey,
                        threshold=self._threshold,
                        cooldown_seconds=self._cooldown,
                        reason=reason,
                    )
                    elapsed_ms = int((time.monotonic() - t0) * 1000)
                    if idx + 1 < len(plan):
                        nxt = plan[idx + 1]
                        diag_event(
                            "routing.failover",
                            kind="image",
                            feature_key=self._feature_key,
                            from_provider=cand.profile_id,
                            from_model="",
                            to_provider=nxt.profile_id,
                            to_model="",
                            reason_code=reason,
                            elapsed_ms=elapsed_ms,
                            attempt_index=idx + 1,
                        )
                        _LOGGER.warning(
                            "Image failover feature=%s %s -> %s reason=%s elapsed_ms=%d",
                            self._feature_key or "-",
                            cand.profile_id,
                            nxt.profile_id,
                            reason,
                            elapsed_ms,
                        )
                    else:
                        raise
        assert last_exc is not None
        raise last_exc
