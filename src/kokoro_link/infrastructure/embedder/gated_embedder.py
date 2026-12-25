"""Adapter-exit wrapper applying ``ResourceSlotGate`` to an embedder (I-49)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from kokoro_link.contracts.embedder import EmbedderPort
from kokoro_link.contracts.resource_gate import (
    ResourceSlotGatePort,
    ResourceSlotPolicy,
)


class GatedEmbedder(EmbedderPort):
    """Wraps an ``EmbedderPort`` so embedding calls acquire a ``ResourceSlotGate`` slot."""

    def __init__(
        self,
        inner: EmbedderPort,
        *,
        gate: ResourceSlotGatePort,
        policy: ResourceSlotPolicy,
    ) -> None:
        self._inner = inner
        self._gate = gate
        self._policy = policy

    @property
    def inner_embedder(self) -> EmbedderPort:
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
    def dimension(self) -> int:
        return self._inner.dimension

    @property
    def is_operational(self) -> bool:
        return self._inner.is_operational

    async def embed(self, text: str) -> tuple[float, ...] | None:
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="embedding.embed",
        ):
            return await self._inner.embed(text)

    async def embed_many(
        self,
        texts: Sequence[str],
    ) -> list[tuple[float, ...] | None]:
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="embedding.embed_many",
        ):
            return await self._inner.embed_many(texts)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)
