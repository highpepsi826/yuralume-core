"""Unified provider resource slot gate contracts (I-49).

Defines cross-process priority levels, per-connection/pool resource policies,
the ``contextvars`` priority carrier, and the ``ResourceSlotGatePort`` protocol.

Priority ordering follows Unix nice semantics: smaller integer = higher priority.
Callers without an explicit scope default to ``P4_BACKGROUND_MAINTENANCE`` so
interactive paths always preempt unannotated background work on constrained
local GPU connections.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from enum import IntEnum
from typing import AsyncContextManager, Protocol, runtime_checkable


class ResourcePriority(IntEnum):
    """Priority tier for provider resource slot scheduling (lower = higher)."""

    P0_INTERACTIVE_CHAT = 0
    """Direct player-facing chat turns (WebUI / Telegram / DurableChat / interactive drama)."""

    P1_INTERACTIVE_MEDIA = 1
    """Player-initiated media generation (/pic, manual redraw, interactive TTS)."""

    P2_TURN_FOLLOWUP = 2
    """Per-turn follow-ups (post_turn, safe summaries, pending follow-up releases)."""

    P3_STUDIO_BATCH = 3
    """Creator Studio batch work (Fusion Story drafting, Branching Drama prefetch)."""

    P4_BACKGROUND_MAINTENANCE = 4
    """Background schedulers, memory consolidation, dreams, world events (default)."""


@dataclass(frozen=True, slots=True)
class ResourceSlotPolicy:
    """Resource slot constraints declared on a provider connection."""

    pool_key: str
    max_concurrency: int = 1
    request_timeout_seconds: float | None = None

    def __post_init__(self) -> None:
        key = (self.pool_key or "").strip()
        if not key:
            raise ValueError("ResourceSlotPolicy.pool_key must be non-empty")
        object.__setattr__(self, "pool_key", key)
        if self.max_concurrency < 1:
            raise ValueError("ResourceSlotPolicy.max_concurrency must be >= 1")

    @property
    def is_single_slot(self) -> bool:
        return self.max_concurrency <= 1


def resolve_pool_key(
    *,
    runtime_provider_id: str,
    resource_pool: str | None = None,
) -> str:
    """Return the canonical scheduling pool key for a connection.

    Connections without an explicit ``resource_pool`` stay independent under
    ``provider:<runtime_provider_id>``. Connections sharing a ``resource_pool``
    slug share slots under ``pool:<slug>``.
    """
    slug = (resource_pool or "").strip().lower()
    if slug:
        return f"pool:{slug}"
    return f"provider:{(runtime_provider_id or '').strip()}"


_CURRENT_RESOURCE_PRIORITY: ContextVar[ResourcePriority] = ContextVar(
    "yuralume_resource_priority",
    default=ResourcePriority.P4_BACKGROUND_MAINTENANCE,
)


def current_resource_priority() -> ResourcePriority:
    """Return the active resource priority for this asyncio task."""
    return _CURRENT_RESOURCE_PRIORITY.get()


class _ResourcePriorityScope:
    """Sync + async context manager that binds ``ResourcePriority``."""

    def __init__(self, priority: ResourcePriority) -> None:
        self._priority = ResourcePriority(priority)
        self._token: Token[ResourcePriority] | None = None

    def __enter__(self) -> ResourcePriority:
        self._token = _CURRENT_RESOURCE_PRIORITY.set(self._priority)
        return self._priority

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._token is not None:
            _CURRENT_RESOURCE_PRIORITY.reset(self._token)
            self._token = None

    async def __aenter__(self) -> ResourcePriority:
        return self.__enter__()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.__exit__(exc_type, exc, tb)


def resource_priority_scope(priority: ResourcePriority) -> _ResourcePriorityScope:
    """Bind ``priority`` for the current sync/async block and its awaited calls."""
    return _ResourcePriorityScope(priority)


@runtime_checkable
class ResourceSlotGatePort(Protocol):
    """Cross-process priority slot gate shared by LLM, image, and embedder exits."""

    def acquire(
        self,
        *,
        pool_key: str,
        max_concurrency: int = 1,
        priority: ResourcePriority | None = None,
        purpose: str = "",
    ) -> AsyncContextManager[None]:
        """Acquire one slot on ``pool_key`` honouring priority ordering."""
        ...

    async def has_high_priority_pressure(
        self,
        *,
        pool_key: str | None = None,
        max_priority: ResourcePriority = ResourcePriority.P1_INTERACTIVE_MEDIA,
    ) -> bool:
        """Return True when a constrained pool has active/waiting work at ``<= max_priority``."""
        ...

    def record_provider_policy(
        self,
        runtime_provider_id: str,
        policy: ResourceSlotPolicy | None,
    ) -> None:
        """Register or clear the resource policy for a runtime provider id."""
        ...

    def get_provider_policy(
        self,
        runtime_provider_id: str,
    ) -> ResourceSlotPolicy | None:
        """Look up the registered resource policy for a runtime provider id."""
        ...
