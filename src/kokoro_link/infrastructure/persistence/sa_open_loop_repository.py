"""SQLAlchemy repository for conversation open-loop tracking."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

from kokoro_link.contracts.clock import ensure_utc
from kokoro_link.contracts.open_loop import OpenLoopRepositoryPort
from kokoro_link.domain.entities.open_loop import (
    ASKED_UNANSWERED_TTL,
    OPEN_LOOP_ACTIVE_STATUSES,
    OPEN_LOOP_STATUS_ASKED,
    OPEN_LOOP_STATUS_EXPIRED,
    OPEN_LOOP_STATUS_OPEN,
    OpenLoop,
)
from kokoro_link.infrastructure.persistence.models import ConversationOpenLoopRow


class SAOpenLoopRepository(OpenLoopRepositoryPort):
    def __init__(self, session_factory: sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def add(self, loop: OpenLoop) -> OpenLoop:
        async with self._session_factory() as session:
            row = ConversationOpenLoopRow(
                id=loop.id,
                character_id=loop.character_id,
                operator_id=loop.operator_id,
                conversation_id=loop.conversation_id,
                source_turn_id=loop.source_turn_id,
                topic=loop.topic,
                context_note=loop.context_note,
                follow_up_after=ensure_utc(loop.follow_up_after),
                expires_at=ensure_utc(loop.expires_at),
                status=loop.status,
                asked_at=(
                    ensure_utc(loop.asked_at)
                    if loop.asked_at is not None
                    else None
                ),
                asked_surface=loop.asked_surface,
                closed_at=(
                    ensure_utc(loop.closed_at)
                    if loop.closed_at is not None
                    else None
                ),
                close_reason=loop.close_reason,
                created_at=ensure_utc(loop.created_at),
                updated_at=ensure_utc(loop.updated_at),
            )
            session.add(row)
            await session.commit()
            return _row_to_domain(row)

    async def get(self, loop_id: str) -> OpenLoop | None:
        async with self._session_factory() as session:
            row = await session.get(ConversationOpenLoopRow, loop_id)
            if row is None:
                return None
            return _row_to_domain(row)

    async def list_active(
        self,
        character_id: str,
        operator_id: str,
    ) -> list[OpenLoop]:
        async with self._session_factory() as session:
            result = await session.execute(
                select(ConversationOpenLoopRow)
                .where(
                    ConversationOpenLoopRow.character_id == character_id,
                    ConversationOpenLoopRow.operator_id == operator_id,
                    ConversationOpenLoopRow.status.in_(
                        tuple(OPEN_LOOP_ACTIVE_STATUSES),
                    ),
                )
                .order_by(
                    ConversationOpenLoopRow.follow_up_after.asc(),
                    ConversationOpenLoopRow.created_at.asc(),
                ),
            )
            rows = list(result.scalars())
        return [_row_to_domain(row) for row in rows]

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
        async with self._session_factory() as session:
            result = await session.execute(
                select(ConversationOpenLoopRow)
                .where(
                    ConversationOpenLoopRow.character_id == character_id,
                    ConversationOpenLoopRow.operator_id == operator_id,
                    ConversationOpenLoopRow.status == OPEN_LOOP_STATUS_OPEN,
                    ConversationOpenLoopRow.follow_up_after <= current,
                    ConversationOpenLoopRow.expires_at > current,
                )
                .order_by(
                    ConversationOpenLoopRow.follow_up_after.asc(),
                    ConversationOpenLoopRow.created_at.asc(),
                )
                .limit(limit),
            )
            rows = list(result.scalars())
        return [_row_to_domain(row) for row in rows]

    async def update(self, loop: OpenLoop) -> bool:
        async with self._session_factory() as session:
            row = await session.get(ConversationOpenLoopRow, loop.id)
            if row is None:
                return False
            row.topic = loop.topic
            row.context_note = loop.context_note
            row.follow_up_after = ensure_utc(loop.follow_up_after)
            row.expires_at = ensure_utc(loop.expires_at)
            row.status = loop.status
            row.asked_at = (
                ensure_utc(loop.asked_at)
                if loop.asked_at is not None
                else None
            )
            row.asked_surface = loop.asked_surface
            row.closed_at = (
                ensure_utc(loop.closed_at)
                if loop.closed_at is not None
                else None
            )
            row.close_reason = loop.close_reason
            row.updated_at = ensure_utc(loop.updated_at)
            await session.commit()
            return True

    async def expire_stale(
        self,
        *,
        now: datetime,
        character_id: str | None = None,
        operator_id: str | None = None,
    ) -> int:
        current = ensure_utc(now)
        asked_cutoff = current - ASKED_UNANSWERED_TTL

        base_filters = []
        if character_id is not None:
            base_filters.append(
                ConversationOpenLoopRow.character_id == character_id,
            )
        if operator_id is not None:
            base_filters.append(
                ConversationOpenLoopRow.operator_id == operator_id,
            )

        ttl_condition = and_(
            ConversationOpenLoopRow.status.in_(
                tuple(OPEN_LOOP_ACTIVE_STATUSES),
            ),
            ConversationOpenLoopRow.expires_at <= current,
        )
        asked_timeout_condition = and_(
            ConversationOpenLoopRow.status == OPEN_LOOP_STATUS_ASKED,
            ConversationOpenLoopRow.asked_at.is_not(None),
            ConversationOpenLoopRow.asked_at <= asked_cutoff,
            ConversationOpenLoopRow.expires_at > current,
        )

        async with self._session_factory() as session:
            ttl_res = await session.execute(
                update(ConversationOpenLoopRow)
                .where(*base_filters, ttl_condition)
                .values(
                    status=OPEN_LOOP_STATUS_EXPIRED,
                    closed_at=current,
                    close_reason="ttl_expired",
                    updated_at=current,
                ),
            )
            asked_res = await session.execute(
                update(ConversationOpenLoopRow)
                .where(*base_filters, asked_timeout_condition)
                .values(
                    status=OPEN_LOOP_STATUS_EXPIRED,
                    closed_at=current,
                    close_reason="asked_timeout",
                    updated_at=current,
                ),
            )
            await session.commit()
            return int((ttl_res.rowcount or 0) + (asked_res.rowcount or 0))

    async def delete_by_source_turn(
        self,
        character_id: str,
        conversation_id: str,
        source_turn_id: str,
    ) -> int:
        async with self._session_factory() as session:
            result = await session.execute(
                delete(ConversationOpenLoopRow).where(
                    ConversationOpenLoopRow.character_id == character_id,
                    ConversationOpenLoopRow.conversation_id == conversation_id,
                    ConversationOpenLoopRow.source_turn_id == source_turn_id,
                ),
            )
            await session.commit()
            return int(result.rowcount or 0)

    async def delete_created_since(
        self,
        character_id: str,
        conversation_id: str,
        since: datetime,
    ) -> int:
        moment = ensure_utc(since)
        async with self._session_factory() as session:
            result = await session.execute(
                delete(ConversationOpenLoopRow).where(
                    ConversationOpenLoopRow.character_id == character_id,
                    ConversationOpenLoopRow.conversation_id == conversation_id,
                    ConversationOpenLoopRow.created_at >= moment,
                ),
            )
            await session.commit()
            return int(result.rowcount or 0)


def _row_to_domain(row: ConversationOpenLoopRow) -> OpenLoop:
    return OpenLoop(
        id=row.id,
        character_id=row.character_id,
        operator_id=row.operator_id,
        conversation_id=row.conversation_id,
        source_turn_id=row.source_turn_id,
        topic=row.topic,
        context_note=row.context_note,
        follow_up_after=ensure_utc(row.follow_up_after),
        expires_at=ensure_utc(row.expires_at),
        status=row.status,
        asked_at=ensure_utc(row.asked_at) if row.asked_at is not None else None,
        asked_surface=row.asked_surface,
        closed_at=(
            ensure_utc(row.closed_at) if row.closed_at is not None else None
        ),
        close_reason=row.close_reason,
        created_at=ensure_utc(row.created_at),
        updated_at=ensure_utc(row.updated_at),
    )
