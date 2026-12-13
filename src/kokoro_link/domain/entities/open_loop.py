"""Conversation open-loop domain entity and lifecycle invariants."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from kokoro_link.contracts.clock import ensure_utc

OPEN_LOOP_STATUS_OPEN = "open"
OPEN_LOOP_STATUS_ASKED = "asked"
OPEN_LOOP_STATUS_RESOLVED = "resolved"
OPEN_LOOP_STATUS_EXPIRED = "expired"
OPEN_LOOP_STATUS_DISMISSED = "dismissed"

OPEN_LOOP_ACTIVE_STATUSES = frozenset(
    {OPEN_LOOP_STATUS_OPEN, OPEN_LOOP_STATUS_ASKED},
)
OPEN_LOOP_CLOSED_STATUSES = frozenset(
    {
        OPEN_LOOP_STATUS_RESOLVED,
        OPEN_LOOP_STATUS_EXPIRED,
        OPEN_LOOP_STATUS_DISMISSED,
    },
)
OPEN_LOOP_ALL_STATUSES = OPEN_LOOP_ACTIVE_STATUSES | OPEN_LOOP_CLOSED_STATUSES

OPEN_LOOP_SURFACE_CHAT = "chat"
OPEN_LOOP_SURFACE_PROACTIVE = "proactive"
OPEN_LOOP_SURFACES = frozenset(
    {OPEN_LOOP_SURFACE_CHAT, OPEN_LOOP_SURFACE_PROACTIVE},
)

DEFAULT_MAX_ACTIVE_OPEN_LOOPS = 5
DEFAULT_MAX_CHAT_DUE_OPEN_LOOPS = 2
DEFAULT_MAX_PROACTIVE_DUE_OPEN_LOOPS = 1
DEFAULT_FOLLOW_UP_DELAY = timedelta(hours=18)
DEFAULT_EXPIRY_AFTER_FOLLOW_UP = timedelta(days=7)
MAX_EXPIRY_FROM_CREATED = timedelta(days=14)
ASKED_UNANSWERED_TTL = timedelta(hours=48)


def normalize_open_loop_topic(raw: str) -> str:
    """Collapse internal whitespace for stable topic comparison."""
    return " ".join((raw or "").strip().split())


@dataclass(frozen=True, slots=True)
class OpenLoop:
    """One unresolved player-shared thread worth naturally following up on."""

    id: str
    character_id: str
    operator_id: str
    topic: str
    context_note: str
    follow_up_after: datetime
    expires_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime
    conversation_id: str | None = None
    source_turn_id: str | None = None
    asked_at: datetime | None = None
    asked_surface: str | None = None
    closed_at: datetime | None = None
    close_reason: str | None = None

    def __post_init__(self) -> None:
        row_id = (self.id or "").strip()
        if not row_id:
            raise ValueError("OpenLoop.id must be non-empty")
        object.__setattr__(self, "id", row_id)

        character_id = (self.character_id or "").strip()
        if not character_id:
            raise ValueError("OpenLoop.character_id must be non-empty")
        object.__setattr__(self, "character_id", character_id)

        operator_id = (self.operator_id or "").strip()
        if not operator_id:
            raise ValueError("OpenLoop.operator_id must be non-empty")
        object.__setattr__(self, "operator_id", operator_id)

        topic = normalize_open_loop_topic(self.topic)
        if not topic:
            raise ValueError("OpenLoop.topic must be non-empty")
        object.__setattr__(self, "topic", topic[:80])

        context_note = normalize_open_loop_topic(self.context_note)
        if not context_note:
            raise ValueError("OpenLoop.context_note must be non-empty")
        object.__setattr__(self, "context_note", context_note[:280])

        status = (self.status or "").strip().lower()
        if status not in OPEN_LOOP_ALL_STATUSES:
            raise ValueError(
                f"OpenLoop.status must be one of {sorted(OPEN_LOOP_ALL_STATUSES)}",
            )
        object.__setattr__(self, "status", status)

        if self.asked_surface is not None:
            surface = self.asked_surface.strip().lower()
            if not surface:
                object.__setattr__(self, "asked_surface", None)
            elif surface not in OPEN_LOOP_SURFACES:
                raise ValueError(
                    "OpenLoop.asked_surface must be one of "
                    f"{sorted(OPEN_LOOP_SURFACES)}",
                )
            else:
                object.__setattr__(self, "asked_surface", surface)

        object.__setattr__(
            self,
            "conversation_id",
            (self.conversation_id or "").strip() or None,
        )
        object.__setattr__(
            self,
            "source_turn_id",
            (self.source_turn_id or "").strip() or None,
        )
        if self.close_reason is not None:
            reason = normalize_open_loop_topic(self.close_reason)
            object.__setattr__(
                self,
                "close_reason",
                reason[:120] if reason else None,
            )

        object.__setattr__(
            self, "follow_up_after", ensure_utc(self.follow_up_after),
        )
        object.__setattr__(self, "expires_at", ensure_utc(self.expires_at))
        object.__setattr__(self, "created_at", ensure_utc(self.created_at))
        object.__setattr__(self, "updated_at", ensure_utc(self.updated_at))
        if self.asked_at is not None:
            object.__setattr__(self, "asked_at", ensure_utc(self.asked_at))
        if self.closed_at is not None:
            object.__setattr__(self, "closed_at", ensure_utc(self.closed_at))

    @property
    def topic_key(self) -> str:
        return self.topic.casefold()

    @property
    def is_active(self) -> bool:
        return self.status in OPEN_LOOP_ACTIVE_STATUSES

    def is_expired_at(self, now: datetime) -> bool:
        if self.status not in OPEN_LOOP_ACTIVE_STATUSES:
            return False
        current = ensure_utc(now)
        if current >= self.expires_at:
            return True
        if (
            self.status == OPEN_LOOP_STATUS_ASKED
            and self.asked_at is not None
            and current >= self.asked_at + ASKED_UNANSWERED_TTL
        ):
            return True
        return False

    def is_due_at(self, now: datetime) -> bool:
        current = ensure_utc(now)
        return (
            self.status == OPEN_LOOP_STATUS_OPEN
            and not self.is_expired_at(current)
            and current >= self.follow_up_after
        )

    def mark_asked(self, *, surface: str, now: datetime) -> OpenLoop:
        current = ensure_utc(now)
        if self.status == OPEN_LOOP_STATUS_ASKED:
            return self
        return replace(
            self,
            status=OPEN_LOOP_STATUS_ASKED,
            asked_at=current,
            asked_surface=surface,
            updated_at=current,
        )

    def mark_closed(
        self,
        *,
        status: str,
        reason: str | None,
        now: datetime,
    ) -> OpenLoop:
        if status not in OPEN_LOOP_CLOSED_STATUSES:
            raise ValueError(
                "Closed status must be one of "
                f"{sorted(OPEN_LOOP_CLOSED_STATUSES)}",
            )
        current = ensure_utc(now)
        normalized_reason = normalize_open_loop_topic(reason or "")[:120] or None
        return replace(
            self,
            status=status,
            closed_at=current,
            close_reason=normalized_reason,
            updated_at=current,
        )


__all__ = [
    "ASKED_UNANSWERED_TTL",
    "DEFAULT_EXPIRY_AFTER_FOLLOW_UP",
    "DEFAULT_FOLLOW_UP_DELAY",
    "DEFAULT_MAX_ACTIVE_OPEN_LOOPS",
    "DEFAULT_MAX_CHAT_DUE_OPEN_LOOPS",
    "DEFAULT_MAX_PROACTIVE_DUE_OPEN_LOOPS",
    "MAX_EXPIRY_FROM_CREATED",
    "OPEN_LOOP_ACTIVE_STATUSES",
    "OPEN_LOOP_ALL_STATUSES",
    "OPEN_LOOP_CLOSED_STATUSES",
    "OPEN_LOOP_STATUS_ASKED",
    "OPEN_LOOP_STATUS_DISMISSED",
    "OPEN_LOOP_STATUS_EXPIRED",
    "OPEN_LOOP_STATUS_OPEN",
    "OPEN_LOOP_STATUS_RESOLVED",
    "OPEN_LOOP_SURFACE_CHAT",
    "OPEN_LOOP_SURFACE_PROACTIVE",
    "OPEN_LOOP_SURFACES",
    "OpenLoop",
    "normalize_open_loop_topic",
]
