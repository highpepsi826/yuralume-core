"""Post-turn / scheduled auto-trigger for memory decay + consolidation.

Sits between ``CharacterTickExecutor`` (via ``due_jobs``) and
``MemoryConsolidationService``. Keeps the existing cross-process atomic
``claim_consolidation_slot`` guard so scaled workers and manual admin API
calls never consolidate the same character simultaneously.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from kokoro_link.application.services.memory_consolidation_service import (
    MemoryConsolidationService,
)
from kokoro_link.contracts.memory import MemoryRepositoryPort
from kokoro_link.contracts.repositories import CharacterRepositoryPort

_LOGGER = logging.getLogger(__name__)

DEFAULT_SCHEDULED_MAX_CLUSTERS = 20
DEFAULT_SCHEDULED_MAX_CANDIDATES = 100
DEFAULT_CONTINUATION_COOLDOWN = timedelta(seconds=15)


@dataclass(frozen=True, slots=True)
class ConsolidationTriggerResult:
    """Outcome of a scheduled consolidation batch."""

    ran: bool
    has_more: bool = False
    next_cursor_created_at: datetime | None = None
    clusters_merged: int = 0


class AutoConsolidationTrigger:
    def __init__(
        self,
        *,
        memory_repository: MemoryRepositoryPort,
        consolidation_service: MemoryConsolidationService,
        character_repository: CharacterRepositoryPort,
        threshold: int = 200,
        cooldown: timedelta = timedelta(hours=6),
    ) -> None:
        self._memory_repository = memory_repository
        self._consolidation_service = consolidation_service
        self._characters = character_repository
        self._threshold = max(1, threshold)
        self._cooldown = cooldown
        self._running: set[str] = set()
        self._locks: dict[str, asyncio.Lock] = {}

    @property
    def threshold(self) -> int:
        return self._threshold

    @property
    def cooldown(self) -> timedelta:
        return self._cooldown

    async def maybe_trigger(self, character_id: str) -> bool:
        """Run consolidation if the pool is full and the claim is ours.

        Returns ``True`` when consolidation actually ran. Safe to call
        from fire-and-forget tasks; all errors are logged and swallowed.
        """
        result = await self.run_scheduled_batch(
            character_id,
            max_clusters=None,
            max_candidates=None,
        )
        return result.ran

    async def run_scheduled_batch(
        self,
        character_id: str,
        *,
        max_clusters: int | None = DEFAULT_SCHEDULED_MAX_CLUSTERS,
        max_candidates: int | None = DEFAULT_SCHEDULED_MAX_CANDIDATES,
        cursor_created_at: datetime | None = None,
        is_continuation: bool = False,
    ) -> ConsolidationTriggerResult:
        """Run one bounded consolidation batch for a scheduled worker job.

        Continuation hops bypass the long inter-cycle cooldown while still
        acquiring a short single-flight claim so they never collide with a
        manual admin consolidation request.
        """
        if not character_id:
            return ConsolidationTriggerResult(ran=False)
        lock = self._locks.setdefault(character_id, asyncio.Lock())
        if lock.locked() or character_id in self._running:
            return ConsolidationTriggerResult(ran=False)
        effective_cooldown = (
            DEFAULT_CONTINUATION_COOLDOWN if is_continuation else self._cooldown
        )
        async with lock:
            if not is_continuation and not await self._pool_is_large_enough(
                character_id
            ):
                return ConsolidationTriggerResult(ran=False)
            if not await self._claim(character_id, cooldown=effective_cooldown):
                return ConsolidationTriggerResult(ran=False)
            self._running.add(character_id)
        try:
            report = await self._consolidation_service.consolidate(
                character_id,
                max_clusters=max_clusters,
                max_candidates=max_candidates,
                cursor_created_at=cursor_created_at,
            )
            _LOGGER.info(
                "Auto-consolidation for %s: decayed=%d merged=%d remaining=%d has_more=%s",
                character_id,
                report.decayed,
                report.clusters_merged,
                report.memories_after,
                getattr(report, "has_more", False),
            )
            return ConsolidationTriggerResult(
                ran=True,
                has_more=bool(getattr(report, "has_more", False)),
                next_cursor_created_at=getattr(
                    report, "next_cursor_created_at", None
                ),
                clusters_merged=int(getattr(report, "clusters_merged", 0)),
            )
        except Exception:
            # The claim is deliberately NOT released: it was consumed on
            # attempt, exactly as the pre-distributed code stamped its run
            # timestamp before running, so a consolidation that keeps crashing
            # cannot re-enter on every subsequent turn.
            _LOGGER.exception("Auto-consolidation crashed for %s", character_id)
            return ConsolidationTriggerResult(ran=False)
        finally:
            self._running.discard(character_id)

    async def claim_manual(self, character_id: str) -> bool:
        """Claim an explicit non-dry-run admin consolidation.

        Manual API calls share the same cross-process cooldown claim as the
        automatic worker schedule, so an API replica cannot overlap a worker
        consolidation. The explicit request bypasses the automatic pool-size
        threshold but still fails closed when the claim cannot be proven.
        """
        if not character_id:
            return False
        return await self._claim(character_id)

    async def _claim(
        self, character_id: str, *, cooldown: timedelta | None = None,
    ) -> bool:
        try:
            return await self._characters.claim_consolidation_slot(
                character_id,
                cooldown=self._cooldown if cooldown is None else cooldown,
            )
        except Exception:
            # Fail closed: an unclaimable slot means we cannot prove we are the
            # only runner, and a duplicated consolidation corrupts memories.
            _LOGGER.exception(
                "Failed to claim consolidation slot for %s; skipping",
                character_id,
            )
            return False

    async def _pool_is_large_enough(self, character_id: str) -> bool:
        try:
            count = await self._memory_repository.count_for_character(character_id)
        except Exception:
            _LOGGER.exception(
                "Failed to count memories for %s; skipping consolidation", character_id,
            )
            return False
        return count >= self._threshold
