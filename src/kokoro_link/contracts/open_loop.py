"""Repository port for conversation open-loop tracking."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from kokoro_link.domain.entities.open_loop import OpenLoop


class OpenLoopRepositoryPort(Protocol):
    async def add(self, loop: OpenLoop) -> OpenLoop:
        """Persist a new open loop."""

    async def get(self, loop_id: str) -> OpenLoop | None:
        """Return a single open loop by ID if it exists."""

    async def list_active(
        self,
        character_id: str,
        operator_id: str,
    ) -> list[OpenLoop]:
        """Return active (open/asked) loops ordered by follow_up_after asc."""

    async def list_due(
        self,
        character_id: str,
        operator_id: str,
        *,
        now: datetime,
        limit: int = 2,
    ) -> list[OpenLoop]:
        """Return oldest-due open loops eligible to surface at ``now``."""

    async def update(self, loop: OpenLoop) -> bool:
        """Persist updated fields for an existing loop; return False if absent."""

    async def expire_stale(
        self,
        *,
        now: datetime,
        character_id: str | None = None,
        operator_id: str | None = None,
    ) -> int:
        """Mark stale open/asked loops as expired; return number closed."""

    async def delete_by_source_turn(
        self,
        character_id: str,
        conversation_id: str,
        source_turn_id: str,
    ) -> int:
        """Delete loops created by one undone turn anchor."""

    async def delete_created_since(
        self,
        character_id: str,
        conversation_id: str,
        since: datetime,
    ) -> int:
        """Delete loops in ``conversation_id`` created at-or-after ``since``."""
