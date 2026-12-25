"""Adapter-exit wrapper applying ``ResourceSlotGate`` to an image provider (I-49)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from kokoro_link.contracts.image_provider import ImageProviderPort
from kokoro_link.contracts.resource_gate import (
    ResourceSlotGatePort,
    ResourceSlotPolicy,
)

if TYPE_CHECKING:
    from kokoro_link.domain.entities.character import Character


class GatedImageProvider(ImageProviderPort):
    """Wraps an ``ImageProviderPort`` so generations acquire a ``ResourceSlotGate`` slot."""

    def __init__(
        self,
        inner: ImageProviderPort,
        *,
        gate: ResourceSlotGatePort,
        policy: ResourceSlotPolicy,
    ) -> None:
        self._inner = inner
        self._gate = gate
        self._policy = policy

    @property
    def inner_provider(self) -> ImageProviderPort:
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

    async def generate(
        self,
        *,
        character: "Character",
        positive: str,
        aspect: str = "portrait",
        batch: int = 1,
        recent_dialogue: str = "",
        use_runtime_state: bool = True,
        user_attachment_urls: Sequence[str] = (),
    ) -> list[bytes]:
        async with self._gate.acquire(
            pool_key=self._policy.pool_key,
            max_concurrency=self._policy.max_concurrency,
            purpose="image.generate",
        ):
            return await self._inner.generate(
                character=character,
                positive=positive,
                aspect=aspect,
                batch=batch,
                recent_dialogue=recent_dialogue,
                use_runtime_state=use_runtime_state,
                user_attachment_urls=user_attachment_urls,
            )

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)
