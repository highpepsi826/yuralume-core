"""Adapter-exit wrapper applying ``ResourceSlotGate`` to a chat model (I-49).

Cloud connections without ``max_concurrency`` or ``resource_pool`` are NEVER
wrapped — they return the raw adapter directly with zero overhead.

Streaming invariant: ``generate_stream`` acquires the slot BEFORE opening the
upstream HTTP stream / prefill and releases it in ``finally:`` when the stream
finishes, errors, or is closed/cancelled.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Any

from kokoro_link.contracts.llm import (
    ChatModelPort,
    ReasoningOverrides,
    SamplingOverrides,
)
from kokoro_link.contracts.resource_gate import (
    ResourceSlotGatePort,
    ResourceSlotPolicy,
)


class GatedChatModel:
    """Wraps a ``ChatModelPort`` so every call acquires a ``ResourceSlotGate`` slot."""

    def __init__(
        self,
        inner: ChatModelPort,
        *,
        gate: ResourceSlotGatePort,
        policy: ResourceSlotPolicy,
    ) -> None:
        self._inner = inner
        self._gate = gate
        self._policy = policy

    @property
    def inner_model(self) -> ChatModelPort:
        return self._inner

    @property
    def resource_slot_policy(self) -> ResourceSlotPolicy:
        return self._policy

    @property
    def resource_pool_key(self) -> str:
        return self._policy.pool_key

    @property
    def is_single_slot(self) -> bool:
        return self._policy.is_single_slot

    @property
    def provider_id(self) -> str:
        return self._inner.provider_id

    @property
    def supports_vision(self) -> bool:
        return bool(getattr(self._inner, "supports_vision", False))

    @property
    def prefers_public_image_urls(self) -> bool:
        return bool(getattr(self._inner, "prefers_public_image_urls", False))

    @property
    def last_request_id(self) -> str | None:
        return getattr(self._inner, "last_request_id", None)

    def _wrap_clone(self, cloned: Any) -> Any:
        if cloned is None:
            return None
        if isinstance(cloned, GatedChatModel):
            return cloned
        return GatedChatModel(cloned, gate=self._gate, policy=self._policy)

    def with_sampling_overrides(self, overrides: SamplingOverrides | None):
        binder = getattr(self._inner, "with_sampling_overrides", None)
        if not callable(binder):
            return self
        return self._wrap_clone(binder(overrides))

    def with_reasoning_overrides(self, overrides: ReasoningOverrides | None):
        binder = getattr(self._inner, "with_reasoning_overrides", None)
        if not callable(binder):
            return self
        return self._wrap_clone(binder(overrides))

    def with_runtime_overrides(
        self,
        *,
        max_tokens: int | None = None,
        read_timeout_seconds: float | None = None,
    ):
        binder = getattr(self._inner, "with_runtime_overrides", None)
        if not callable(binder):
            return self
        return self._wrap_clone(
            binder(
                max_tokens=max_tokens,
                read_timeout_seconds=read_timeout_seconds,
            ),
        )

    def with_supports_vision(self, supports_vision: bool):
        binder = getattr(self._inner, "with_supports_vision", None)
        if not callable(binder):
            return self
        return self._wrap_clone(binder(supports_vision))

    def with_model(self, model: str):
        binder = getattr(self._inner, "with_model", None)
        if not callable(binder):
            return self
        return self._wrap_clone(binder(model))

    async def generate(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="llm.generate",
        ):
            return await self._inner.generate(
                prompt,
                image_urls=image_urls,
                model=model,
                system_prompt=system_prompt,
            )

    async def generate_with_finish(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> tuple[str, str | None]:
        fn = getattr(self._inner, "generate_with_finish", None)
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="llm.generate_with_finish",
        ):
            if callable(fn):
                return await fn(
                    prompt,
                    image_urls=image_urls,
                    model=model,
                    system_prompt=system_prompt,
                )
            text = await self._inner.generate(
                prompt,
                image_urls=image_urls,
                model=model,
                system_prompt=system_prompt,
            )
            return text, None

    async def generate_with_metadata(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ):
        fn = getattr(self._inner, "generate_with_metadata", None)
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="llm.generate_with_metadata",
        ):
            if callable(fn):
                return await fn(
                    prompt,
                    image_urls=image_urls,
                    model=model,
                    system_prompt=system_prompt,
                )
            return await self._inner.generate(
                prompt,
                image_urls=image_urls,
                model=model,
                system_prompt=system_prompt,
            )

    async def generate_with_tools(
        self,
        messages,
        *,
        tools,
        model: str | None = None,
        system_prompt: str | None = None,
        **kwargs: Any,
    ):
        fn = getattr(self._inner, "generate_with_tools", None)
        if not callable(fn):
            raise AttributeError(
                f"{type(self._inner).__name__} does not implement generate_with_tools",
            )
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="llm.generate_with_tools",
        ):
            return await fn(
                messages,
                tools=tools,
                model=model,
                system_prompt=system_prompt,
                **kwargs,
            )

    async def generate_stream(
        self,
        prompt: str,
        *,
        image_urls: Sequence[str] = (),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        """Acquire slot BEFORE opening the upstream stream; release on exit."""
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="llm.generate_stream",
        ):
            stream = self._inner.generate_stream(
                prompt,
                image_urls=image_urls,
                model=model,
                system_prompt=system_prompt,
            )
            try:
                async for chunk in stream:
                    yield chunk
            finally:
                aclose = getattr(stream, "aclose", None)
                if callable(aclose):
                    await aclose()

    def __getattr__(self, name: str) -> Any:
        # Delegate non-generation metadata/helpers (e.g. list_models) to inner.
        return getattr(self._inner, name)
