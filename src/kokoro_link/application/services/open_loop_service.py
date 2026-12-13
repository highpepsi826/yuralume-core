"""Application service managing conversation open loops (I-35 Phase 2B / A2)."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from kokoro_link.application.services.nsfw_mode import CONTENT_MODE_NSFW
from kokoro_link.contracts.clock import ClockPort, ensure_utc
from kokoro_link.contracts.open_loop import OpenLoopRepositoryPort
from kokoro_link.contracts.post_turn import OpenLoopCandidate, OpenLoopUpdate
from kokoro_link.domain.entities.open_loop import (
    DEFAULT_EXPIRY_AFTER_FOLLOW_UP,
    DEFAULT_FOLLOW_UP_DELAY,
    DEFAULT_MAX_ACTIVE_OPEN_LOOPS,
    DEFAULT_MAX_CHAT_DUE_OPEN_LOOPS,
    DEFAULT_MAX_PROACTIVE_DUE_OPEN_LOOPS,
    MAX_EXPIRY_FROM_CREATED,
    OPEN_LOOP_STATUS_DISMISSED,
    OPEN_LOOP_STATUS_OPEN,
    OPEN_LOOP_STATUS_RESOLVED,
    OPEN_LOOP_SURFACE_CHAT,
    OPEN_LOOP_SURFACE_PROACTIVE,
    OpenLoop,
    normalize_open_loop_topic,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class OpenLoopApplyResult:
    created: int = 0
    asked: int = 0
    closed: int = 0
    skipped_nsfw: bool = False
    skipped_capacity: int = 0
    skipped_duplicate: int = 0


class OpenLoopService:
    """Bounded, ask-once ledger for unresolved player topics."""

    def __init__(
        self,
        repo: OpenLoopRepositoryPort,
        clock: ClockPort,
        *,
        max_active: int = DEFAULT_MAX_ACTIVE_OPEN_LOOPS,
        chat_due_limit: int = DEFAULT_MAX_CHAT_DUE_OPEN_LOOPS,
        proactive_due_limit: int = DEFAULT_MAX_PROACTIVE_DUE_OPEN_LOOPS,
    ) -> None:
        self._repo = repo
        self._clock = clock
        self._max_active = max(1, max_active)
        self._chat_due_limit = max(0, chat_due_limit)
        self._proactive_due_limit = max(0, proactive_due_limit)

    async def get_due_for_chat(
        self,
        character_id: str,
        operator_id: str,
        *,
        now: datetime | None = None,
        limit: int | None = None,
    ) -> list[OpenLoop]:
        current = ensure_utc(now) if now is not None else self._clock.now()
        await self._repo.expire_stale(
            now=current, character_id=character_id, operator_id=operator_id,
        )
        effective_limit = (
            self._chat_due_limit if limit is None else max(0, limit)
        )
        return await self._repo.list_due(
            character_id,
            operator_id,
            now=current,
            limit=effective_limit,
        )

    async def get_due_for_proactive(
        self,
        character_id: str,
        operator_id: str,
        *,
        now: datetime | None = None,
        limit: int | None = None,
    ) -> list[OpenLoop]:
        current = ensure_utc(now) if now is not None else self._clock.now()
        await self._repo.expire_stale(
            now=current, character_id=character_id, operator_id=operator_id,
        )
        effective_limit = (
            self._proactive_due_limit if limit is None else max(0, limit)
        )
        return await self._repo.list_due(
            character_id,
            operator_id,
            now=current,
            limit=effective_limit,
        )

    async def list_active_for_post_turn(
        self,
        character_id: str,
        operator_id: str,
        *,
        now: datetime | None = None,
    ) -> list[OpenLoop]:
        current = ensure_utc(now) if now is not None else self._clock.now()
        await self._repo.expire_stale(
            now=current, character_id=character_id, operator_id=operator_id,
        )
        return await self._repo.list_active(character_id, operator_id)

    async def mark_proactive_asked(
        self,
        loop_id: str,
        *,
        now: datetime | None = None,
    ) -> bool:
        current = ensure_utc(now) if now is not None else self._clock.now()
        existing = await self._repo.get(loop_id)
        if existing is None or existing.status != OPEN_LOOP_STATUS_OPEN:
            return False
        updated = existing.mark_asked(
            surface=OPEN_LOOP_SURFACE_PROACTIVE,
            now=current,
        )
        return await self._repo.update(updated)

    async def expire_stale_all(self, *, now: datetime | None = None) -> int:
        current = ensure_utc(now) if now is not None else self._clock.now()
        return await self._repo.expire_stale(now=current)

    async def apply_post_turn_changes(
        self,
        *,
        character_id: str,
        operator_id: str,
        conversation_id: str | None,
        source_turn_id: str | None,
        new_candidates: list[OpenLoopCandidate],
        updates: list[OpenLoopUpdate],
        shown_active_loops: list[OpenLoop],
        content_mode: str = "normal",
        now: datetime | None = None,
    ) -> OpenLoopApplyResult:
        current = ensure_utc(now) if now is not None else self._clock.now()
        shown_map = {loop.id: loop for loop in shown_active_loops}
        asked_count = 0
        closed_count = 0

        for upd in updates:
            target = shown_map.get(upd.loop_id)
            if target is None:
                continue
            if upd.action == "asked":
                if target.status != OPEN_LOOP_STATUS_OPEN:
                    continue
                next_loop = target.mark_asked(
                    surface=OPEN_LOOP_SURFACE_CHAT, now=current,
                )
                if await self._repo.update(next_loop):
                    shown_map[target.id] = next_loop
                    asked_count += 1
            elif upd.action in {
                OPEN_LOOP_STATUS_RESOLVED,
                OPEN_LOOP_STATUS_DISMISSED,
            }:
                if not target.is_active:
                    continue
                next_loop = target.mark_closed(
                    status=upd.action,
                    reason=upd.reason,
                    now=current,
                )
                if await self._repo.update(next_loop):
                    shown_map[target.id] = next_loop
                    closed_count += 1

        if content_mode == CONTENT_MODE_NSFW:
            return OpenLoopApplyResult(
                created=0,
                asked=asked_count,
                closed=closed_count,
                skipped_nsfw=bool(new_candidates),
            )

        if not new_candidates:
            return OpenLoopApplyResult(
                created=0,
                asked=asked_count,
                closed=closed_count,
            )

        active_loops = await self._repo.list_active(character_id, operator_id)
        active_count = len(active_loops)
        active_topics = {loop.topic_key for loop in active_loops}

        created_count = 0
        skipped_capacity = 0
        skipped_duplicate = 0
        max_expires = current + MAX_EXPIRY_FROM_CREATED

        for cand in new_candidates:
            normalized_topic = normalize_open_loop_topic(cand.topic)[:80]
            if not normalized_topic:
                continue
            topic_key = normalized_topic.casefold()
            if topic_key in active_topics:
                skipped_duplicate += 1
                continue
            if active_count >= self._max_active:
                skipped_capacity += 1
                continue

            if cand.follow_up_after is not None:
                follow_up_after = max(ensure_utc(cand.follow_up_after), current)
            else:
                follow_up_after = current + DEFAULT_FOLLOW_UP_DELAY

            if cand.expires_at is not None:
                expires_at = ensure_utc(cand.expires_at)
            else:
                expires_at = follow_up_after + DEFAULT_EXPIRY_AFTER_FOLLOW_UP

            expires_at = min(expires_at, max_expires)
            if expires_at <= follow_up_after:
                expires_at = min(
                    follow_up_after + timedelta(hours=12),
                    max_expires,
                )
            if expires_at <= current:
                continue

            loop = OpenLoop(
                id=str(uuid.uuid4()),
                character_id=character_id,
                operator_id=operator_id,
                conversation_id=conversation_id,
                source_turn_id=source_turn_id,
                topic=normalized_topic,
                context_note=cand.context_note,
                follow_up_after=follow_up_after,
                expires_at=expires_at,
                status=OPEN_LOOP_STATUS_OPEN,
                created_at=current,
                updated_at=current,
            )
            await self._repo.add(loop)
            active_count += 1
            active_topics.add(topic_key)
            created_count += 1

        return OpenLoopApplyResult(
            created=created_count,
            asked=asked_count,
            closed=closed_count,
            skipped_capacity=skipped_capacity,
            skipped_duplicate=skipped_duplicate,
        )
