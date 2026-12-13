"""In-memory open-loop repository for unit tests and local dev."""

from __future__ import annotations

from datetime import datetime

from kokoro_link.contracts.clock import ensure_utc
from kokoro_link.contracts.open_loop import OpenLoopRepositoryPort
from kokoro_link.domain.entities.open_loop import (
    ASKED_UNANSWERED_TTL,
    OPEN_LOOP_ACTIVE_STATUSES,
    OPEN_LOOP_STATUS_ASKED,
    OPEN_LOOP_STATUS_EXPIRED,
    OpenLoop,
)


class InMemoryOpenLoopRepository(OpenLoopRepositoryPort):
    def __init__(self) -> None:
        self._rows: dict[str, OpenLoop] = {}

    async def add(self, loop: OpenLoop) -> OpenLoop:
        self._rows[loop.id] = loop
        return loop

    async def get(self, loop_id: str) -> OpenLoop | None:
        return self._rows.get(loop_id)

    async def list_active(
        self,
        character_id: str,
        operator_id: str,
    ) -> list[OpenLoop]:
        rows = [
            row
            for row in self._rows.values()
            if row.character_id == character_id
            and row.operator_id == operator_id
            and row.status in OPEN_LOOP_ACTIVE_STATUSES
        ]
        rows.sort(key=lambda r: (r.follow_up_after, r.created_at))
        return rows

    async def list_due(
        self,
        character_id: str,
        operator_id: str,
        *,
        now: datetime,
        limit: int = 2,
    ) -> list[OpenLoop]:
        if limit <= 0:
            return []
        current = ensure_utc(now)
        rows = [
            row
            for row in self._rows.values()
            if row.character_id == character_id
            and row.operator_id == operator_id
            and row.is_due_at(current)
        ]
        rows.sort(key=lambda r: (r.follow_up_after, r.created_at))
        return rows[:limit]

    async def update(self, loop: OpenLoop) -> bool:
        if loop.id not in self._rows:
            return False
        self._rows[loop.id] = loop
        return True

    async def expire_stale(
        self,
        *,
        now: datetime,
        character_id: str | None = None,
        operator_id: str | None = None,
    ) -> int:
        current = ensure_utc(now)
        expired_count = 0
        for row_id, row in list(self._rows.items()):
            if character_id is not None and row.character_id != character_id:
                continue
            if operator_id is not None and row.operator_id != operator_id:
                continue
            if not row.is_expired_at(current):
                continue
            reason = (
                "asked_timeout"
                if (
                    row.status == OPEN_LOOP_STATUS_ASKED
                    and row.asked_at is not None
                    and current >= row.asked_at + ASKED_UNANSWERED_TTL
                    and current < row.expires_at
                )
                else "ttl_expired"
            )
            self._rows[row_id] = row.mark_closed(
                status=OPEN_LOOP_STATUS_EXPIRED,
                reason=reason,
                now=current,
            )
            expired_count += 1
        return expired_count

    async def delete_by_source_turn(
        self,
        character_id: str,
        conversation_id: str,
        source_turn_id: str,
    ) -> int:
        targets = [
            row_id
            for row_id, row in self._rows.items()
            if row.character_id == character_id
            and row.conversation_id == conversation_id
            and row.source_turn_id == source_turn_id
        ]
        for row_id in targets:
            del self._rows[row_id]
        return len(targets)

    async def delete_created_since(
        self,
        character_id: str,
        conversation_id: str,
        since: datetime,
    ) -> int:
        moment = ensure_utc(since)
        targets = [
            row_id
            for row_id, row in self._rows.items()
            if row.character_id == character_id
            and row.conversation_id == conversation_id
            and row.created_at >= moment
        ]
        for row_id in targets:
            del self._rows[row_id]
        return len(targets)
