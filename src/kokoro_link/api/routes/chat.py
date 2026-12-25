import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter, Depends, File, HTTPException, Query, UploadFile, status,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import (
    ensure_not_draining,
    ensure_owned_character_id,
    get_container,
    get_current_user_id,
)
from kokoro_link.api.routes._cloud_errors import (
    insufficient_credits_detail,
    insufficient_credits_guard,
)
from kokoro_link.api.routes._uploads import ensure_allowed_upload_content_type
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    resource_priority_scope,
)
from kokoro_link.application.dto.character import CharacterResponse
from kokoro_link.application.dto.chat import (
    DEFAULT_CONVERSATION_PAGE_SIZE,
    MAX_CONVERSATION_PAGE_SIZE,
    ChatReplyResponse,
    ConversationResponse,
    SendChatMessageRequest,
)
from kokoro_link.contracts.durable_chat_commands import (
    AcceptedCommand,
    ChatTurnCommandState,
    ChatTurnCommandSubmission,
    ConversationBusy,
    IdempotencyConflict,
    canonical_payload_hash,
    canonical_payload_json,
)
from kokoro_link.domain.entities.conversation import Conversation
from kokoro_link.application.services.chat_service import (
    ChatCharacterContractEndedError,
    ChatCharacterRestoringError,
    ChatRuntimeLimitExceeded,
    ChatSubscriptionFrozen,
)
from kokoro_link.application.services.chat_stream_relay import (
    TurnCompleted,
    TurnFrame,
    TurnStreamRelay,
    TurnToken,
)
from kokoro_link.application.services.chat_turn_lease import (
    CONVERSATION_BUSY_CODE,
    ConversationBusyError,
)
from kokoro_link.application.services.turn_undo_service import (
    NoJournalError, UndoResult,
)
from kokoro_link.bootstrap.container import ServiceContainer
from kokoro_link.contracts.cloud_gateway import (
    CloudGatewayRequestTooLargeError,
)
from kokoro_link.contracts.repositories import decode_unified_cursor
from kokoro_link.infrastructure.storage.keys import safe_key_segment

_LOGGER = logging.getLogger(__name__)

_CHAT_SSE_HEARTBEAT_SECONDS = 15.0
"""Keep long-lived chat streams active through idle-sensitive proxies."""

_CHAT_UPLOAD_SUBDIR = "chat-uploads"
_CHAT_UPLOAD_MAX_BYTES = 8 * 1024 * 1024  # 8 MB — matches character images
_CHAT_UPLOAD_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
_CHAT_UPLOAD_MAX_PER_REQUEST = 4
_PAYLOAD_TOO_LARGE_DETAIL = {
    "code": "payload_too_large",
    "message": "LLM request exceeds the size limit",
    "retryable": False,
}


class ChatUploadsResponse(BaseModel):
    urls: list[str] = Field(default_factory=list)


class ChatTurnStatusResponse(BaseModel):
    turn_id: str
    conversation_id: str | None
    status: str
    phase: str | None = None
    attempt_count: int | None = None
    max_attempts: int | None = None
    next_attempt_at: str | None = None
    lease_until: str | None = None
    lease_generation: int | None = None
    generated_snapshot_hash: str | None = None
    duplicate: bool = False
    client_message_id: str | None = None
    result_message_id: int | None = None
    accepted_at: str | None = None
    conversation_revision: int | None = None
    user_message_id: int | None = None
    user_message_position: int | None = None
    assistant_message_id: int | None = None
    assistant_message_position: int | None = None
    failure_message: str | None = None
    failure_code: str | None = None
    started_at: str | None = None
    updated_at: str | None = None
    last_heartbeat_at: str | None = None
    post_turn_effect_state: str | None = None


router = APIRouter(tags=["chat"])


def _durable_chat_acceptance_enabled() -> bool:
    """The new route stays dark until its worker and schema are deployed."""

    return os.getenv("YURALUME_DURABLE_CHAT_ACCEPTANCE_ENABLED", "").strip().lower() in {
        "1", "true", "yes", "on",
    }


def _durable_status_response(
    command,
    *,
    duplicate: bool = False,
    post_turn_effect_state: str | None = None,
) -> ChatTurnStatusResponse:
    return ChatTurnStatusResponse(
        turn_id=command.turn_id,
        conversation_id=command.conversation_id,
        status=command.state.value,
        phase=command.phase.value,
        attempt_count=command.attempt_count,
        max_attempts=command.max_attempts,
        next_attempt_at=(
            command.next_attempt_at.isoformat()
            if command.next_attempt_at else None
        ),
        lease_until=(
            command.lease_until.isoformat()
            if command.lease_until else None
        ),
        lease_generation=command.lease_generation,
        generated_snapshot_hash=command.generated_snapshot_hash,
        duplicate=duplicate,
        client_message_id=command.client_message_id,
        result_message_id=command.result_message_id,
        accepted_at=command.accepted_at.isoformat(),
        conversation_revision=command.conversation_revision,
        user_message_id=command.user_message_id,
        user_message_position=command.user_message_position,
        assistant_message_id=command.assistant_message_id,
        assistant_message_position=command.assistant_message_position,
        failure_code=command.failure_code,
        failure_message=command.failure_message,
        updated_at=command.updated_at.isoformat(),
        last_heartbeat_at=(
            command.last_heartbeat_at.isoformat()
            if command.last_heartbeat_at else None
        ),
        post_turn_effect_state=post_turn_effect_state,
    )


@router.get("/chat/turns/{turn_id}", response_model=ChatTurnStatusResponse)
async def get_chat_turn_status(
    turn_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> ChatTurnStatusResponse:
    if _durable_chat_acceptance_enabled():
        durable_repo = getattr(container, "durable_chat_command_repository", None)
        if durable_repo is not None:
            command = await durable_repo.get(turn_id, owner_id=current_user_id)
            if command is not None:
                effects = getattr(container, "durable_chat_effect_ledger", None)
                effect_state = None
                if effects is not None:
                    effect = await effects.get(
                        turn_id=command.turn_id,
                        effect_kind="post_turn",
                    )
                    effect_state = effect.state.value if effect is not None else None
                return _durable_status_response(
                    command,
                    post_turn_effect_state=effect_state,
                )
    repo = container.turn_record_repository
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Turn status repository is not wired",
        )
    record = await repo.get(turn_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turn not found")
    character = await _safe_get_character_entity(
        container, record.character_id, current_user_id,
    )
    if character is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turn not found")
    return ChatTurnStatusResponse(
        turn_id=record.id,
        conversation_id=record.conversation_id,
        status=record.status,
        failure_code=record.failure_code,
        started_at=record.started_at.isoformat() if record.started_at else None,
        updated_at=record.updated_at.isoformat() if record.updated_at else None,
        last_heartbeat_at=(
            record.last_heartbeat_at.isoformat()
            if record.last_heartbeat_at else None
        ),
    )


@router.post(
    "/chat/turns/{turn_id}/resolve-recovery",
    response_model=ChatTurnStatusResponse,
)
async def resolve_durable_chat_recovery(
    turn_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> ChatTurnStatusResponse:
    """Fence an owner-confirmed, unrecoverable turn and release its gate.

    This is deliberately narrower than a general cancel endpoint.  A live
    worker-owned command cannot be cancelled here; only a command already in
    ``recovery_required`` or one whose execution lease has expired is eligible.
    Ending the wait does not assert that a provider call was refunded or that
    an external effect did not happen.  The terminal row remains queryable for
    reconciliation and the lease generation is bumped to fence stale workers.
    """

    if not _durable_chat_acceptance_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "durable_chat_acceptance_disabled",
                "message": "Durable chat acceptance is not enabled",
            },
        )
    durable_repo = getattr(container, "durable_chat_command_repository", None)
    if durable_repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Durable chat command repository is not wired",
        )
    command = await durable_repo.get(turn_id, owner_id=current_user_id)
    if command is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turn not found")
    if command.state is ChatTurnCommandState.CANCELLED:
        return _durable_status_response(command)
    now = datetime.now(timezone.utc)
    expired = command.lease_until is None or command.lease_until <= now
    eligible_state = command.state in {
        ChatTurnCommandState.RECOVERY_REQUIRED,
        ChatTurnCommandState.CLAIMED,
        ChatTurnCommandState.PROCESSING,
        ChatTurnCommandState.GENERATED,
        ChatTurnCommandState.COMMITTED,
    }
    if not (
        command.state is ChatTurnCommandState.RECOVERY_REQUIRED
        or (eligible_state and expired)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "chat_turn_not_recoverable",
                "message": "The chat turn is still owned by a live worker",
            },
        )
    changed = await durable_repo.resolve_recovery(
        turn_id=turn_id,
        owner_id=current_user_id,
        failure_code="recovery_abandoned",
        failure_message=(
            "The worker wait was ended by the owner; provider and billing "
            "outcome still requires reconciliation"
        ),
        now=now,
    )
    if not changed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "chat_turn_recovery_race",
                "message": "The chat turn changed before recovery could be ended",
            },
        )
    resolved = await durable_repo.get(turn_id, owner_id=current_user_id)
    if resolved is None:  # pragma: no cover - defensive owner-scope guard
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Turn not found")
    effects = getattr(container, "durable_chat_effect_ledger", None)
    effect_state = None
    if effects is not None:
        effect = await effects.get(turn_id=turn_id, effect_kind="post_turn")
        effect_state = effect.state.value if effect is not None else None
    return _durable_status_response(
        resolved,
        post_turn_effect_state=effect_state,
    )


@router.get(
    "/conversations/{conversation_id}/active-turn",
    response_model=ChatTurnStatusResponse | None,
)
async def get_active_durable_chat_turn(
    conversation_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> ChatTurnStatusResponse | None:
    """Find a durable foreground turn from any authorized device."""

    if not _durable_chat_acceptance_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "durable_chat_acceptance_disabled",
                "message": "Durable chat acceptance is not enabled",
            },
        )
    durable_repo = getattr(container, "durable_chat_command_repository", None)
    if durable_repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Durable chat command repository is not wired",
        )
    command = await durable_repo.active_for_conversation(
        conversation_id,
        owner_id=current_user_id,
    )
    if command is None:
        return None
    return _durable_status_response(command)


@router.post("/chat/turns", response_model=ChatTurnStatusResponse, status_code=202)
async def submit_durable_chat_turn(
    payload: SendChatMessageRequest,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
    _drain_gate: None = Depends(ensure_not_draining),
) -> ChatTurnStatusResponse:
    """Persist a foreground command and return its durable acceptance receipt.

    This route intentionally does not execute the model.  It remains disabled
    until the dedicated foreground worker and the additive migration are both
    deployed; enabling it earlier would create honest but permanently queued
    work, which is not a useful user experience.
    """

    if not _durable_chat_acceptance_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "durable_chat_acceptance_disabled",
                "message": "Durable chat acceptance is not enabled",
            },
        )
    if not payload.client_message_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "client_message_id_required",
                "message": "client_message_id is required for durable chat",
            },
        )
    durable_repo = getattr(container, "durable_chat_command_repository", None)
    if durable_repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Durable chat command repository is not wired",
        )
    existing = await durable_repo.get_by_client_message_id(
        payload.client_message_id,
        owner_id=current_user_id,
    )
    if existing is not None:
        if (
            existing.character_id != payload.character_id
            or (
                payload.conversation_id is not None
                and payload.conversation_id != existing.conversation_id
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "idempotency_conflict",
                    "message": "client_message_id was already used for different content",
                    "turn_id": existing.turn_id,
                },
            )
        existing_payload_data = payload.model_dump(
            mode="json",
            exclude={"client_message_id"},
        )
        existing_payload_data["conversation_id"] = existing.conversation_id
        if canonical_payload_hash(existing_payload_data) != existing.payload_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "idempotency_conflict",
                    "message": "client_message_id was already used for different content",
                    "turn_id": existing.turn_id,
                },
            )
        return _durable_status_response(existing, duplicate=True)
    character = await _safe_get_character_entity(
        container, payload.character_id, current_user_id,
    )
    if character is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Character not found",
        )
    conversation = await _resolve_durable_conversation(
        container=container,
        payload=payload,
        current_user_id=current_user_id,
    )
    payload_data = payload.model_dump(
        mode="json",
        exclude={"client_message_id"},
    )
    payload_data["conversation_id"] = conversation.id
    payload_json = canonical_payload_json(payload_data)
    result = await durable_repo.submit(
        ChatTurnCommandSubmission(
            owner_id=current_user_id,
            client_message_id=payload.client_message_id,
            character_id=payload.character_id,
            conversation_id=conversation.id,
            payload_hash=canonical_payload_hash(payload_data),
            payload_json=payload_json,
            conversation_revision=conversation.version,
        ),
    )
    if isinstance(result, IdempotencyConflict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "idempotency_conflict",
                "message": "client_message_id was already used for different content",
                "turn_id": result.command.turn_id,
            },
        )
    if isinstance(result, ConversationBusy):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "conversation_busy",
                "message": "conversation already has an active durable turn",
                "turn_id": result.command.turn_id,
                "conversation_id": result.command.conversation_id,
            },
        )
    assert isinstance(result, AcceptedCommand)
    return _durable_status_response(result.command, duplicate=result.duplicate)


async def _resolve_durable_conversation(
    *,
    container: ServiceContainer,
    payload: SendChatMessageRequest,
    current_user_id: str,
) -> Conversation:
    """Fix the conversation target before a command can be accepted."""

    repository = container.conversation_repository
    if repository is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Conversation repository is not wired",
        )
    if payload.conversation_id:
        conversation = await repository.get(payload.conversation_id)
        if (
            conversation is None
            or conversation.character_id != payload.character_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="conversation not found",
            )
        await _ensure_conversation_owner(
            container=container,
            conversation_id=conversation.id,
            current_user_id=current_user_id,
        )
        return conversation
    latest = await repository.latest_for_character(
        payload.character_id,
        source="web",
    )
    if latest is not None:
        return latest
    conversation = Conversation.start(character_id=payload.character_id)
    await repository.save(conversation)
    return conversation


@router.get(
    "/characters/{character_id}/conversations/latest",
    response_model=ConversationResponse | None,
)
async def get_latest_conversation(
    character_id: str,
    limit: int | None = Query(
        default=None,
        ge=1,
        le=MAX_CONVERSATION_PAGE_SIZE,
    ),
    before: int | None = Query(default=None, ge=0),
    unified: bool = Query(default=False),
    before_cursor: str | None = Query(default=None),
    container: ServiceContainer = Depends(get_container),
    _owned_character_id: str = Depends(ensure_owned_character_id),
) -> ConversationResponse | None:
    """The newest page of the character's latest thread (IV10).

    Which thread is "latest" is exactly what it always was; ``limit`` /
    ``before`` only decide how much of its message tail comes back. ``before``
    is a message ``position`` (exclusive) — the feed's keyset shape (plan D8),
    not a page number: this codebase has no ``page`` / ``page_size`` anywhere
    and a second convention would be one more thing to get wrong.

    The IV10 panel sends ``limit`` explicitly.  Omitting both parameters keeps
    the whole-thread response used by cached pre-IV10 clients; this is the
    compatibility seam that makes a mixed-replica rollout safe.
    """
    use_unified = unified if isinstance(unified, bool) else False
    cursor_val = before_cursor if isinstance(before_cursor, str) else None
    if cursor_val is not None:
        try:
            decode_unified_cursor(cursor_val)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid before_cursor",
            ) from exc
    if not use_unified and cursor_val is None:
        return await container.chat_service.get_latest_conversation(
            character_id,
            limit=limit if limit is not None else (
                DEFAULT_CONVERSATION_PAGE_SIZE if before is not None else None
            ),
            before_position=before,
        )
    return await container.chat_service.get_latest_conversation(
        character_id,
        limit=limit if limit is not None else DEFAULT_CONVERSATION_PAGE_SIZE,
        before_position=before,
        unified=use_unified,
        before_cursor=cursor_val,
    )


@router.post(
    "/characters/{character_id}/conversations/mark-read",
    response_model=CharacterResponse,
)
async def mark_conversation_read(
    character_id: str,
    container: ServiceContainer = Depends(get_container),
    _owned_character_id: str = Depends(ensure_owned_character_id),
) -> CharacterResponse:
    """Zero out the proactive unread badge for this character.

    Called by the frontend as soon as the user opens / refocuses the
    chat panel. Idempotent — repeatedly marking a character with zero
    unread is a no-op.
    """
    result = await container.character_service.mark_web_conversation_read(
        character_id,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"character {character_id} not found",
        )
    return result


@router.post("/chat/uploads", response_model=ChatUploadsResponse)
async def upload_chat_attachments(
    files: list[UploadFile] = File(...),
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> ChatUploadsResponse:
    """Receive up to 4 image files the user wants to attach to their
    next chat turn. Writes them to Object Storage under
    ``users/{user_id}/chat-uploads/`` with a fresh UUID filename and
    returns public URLs the caller passes back in
    ``SendChatMessageRequest.attachment_urls``.

    Images are not associated with a conversation at this point — the
    frontend holds the returned URLs until the user hits send. Any
    files uploaded but never referenced stay in Object Storage
    (size-bounded by the per-file cap, so leakage is small in practice).

    Multi-user (P1-5 in the auth review): the per-user subdirectory
    plus UUID filename behaves as a capability URL — the URL itself
    structurally segregates which user owns the file, and the UUID
    prevents enumeration. A signed / auth-protected file route is the
    middle-term follow-up the review flags; until then, treat upload
    URLs as bearer-equivalent secrets in the public API."""
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="no files provided",
        )
    if len(files) > _CHAT_UPLOAD_MAX_PER_REQUEST:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"too many files (max {_CHAT_UPLOAD_MAX_PER_REQUEST})",
        )

    object_storage = container.object_storage
    # Sanitise the user_id before it becomes part of an object key.
    # Strict allow-list: alphanum / dash / underscore / dot only.
    safe_user_dir = _safe_user_dir(current_user_id)

    saved: list[str] = []
    for upload in files:
        filename = upload.filename or ""
        suffix = Path(filename).suffix.lower()
        if suffix not in _CHAT_UPLOAD_ALLOWED_EXT:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=f"unsupported file type: {suffix or '(missing)'}",
            )
        # The suffix check above cannot stand in for this one. The stored object
        # is served back from the app's own origin *with this content type*, so
        # a part named ``a.png`` but declared ``text/html`` becomes same-origin
        # HTML at a URL the app minted — the extension never entered into it.
        content_type = ensure_allowed_upload_content_type(upload.content_type)
        data = await upload.read()
        if len(data) > _CHAT_UPLOAD_MAX_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"{filename!r} exceeds {_CHAT_UPLOAD_MAX_BYTES} bytes"
                ),
            )
        if not data:
            continue
        out_name = f"{uuid4().hex}{suffix}"
        stored = await object_storage.put_bytes(
            object_key=f"users/{safe_user_dir}/{_CHAT_UPLOAD_SUBDIR}/{out_name}",
            content=data,
            # The validated (and normalised) type, not the raw header: this is
            # the value the public media route will serve it back with.
            content_type=content_type,
            metadata={"user_id": safe_user_dir, "kind": "chat-upload"},
        )
        saved.append(stored.url)

    return ChatUploadsResponse(urls=saved)


def _safe_user_dir(user_id: str) -> str:
    """Restrict ``user_id`` to a single key-safe subdirectory name.

    Thin wrapper over the shared
    :func:`~kokoro_link.infrastructure.storage.keys.safe_key_segment`, which
    documents the allow-list and the two traps it closes.

    That helper reads alnum as **ASCII** alnum, where this used to accept
    anything ``str.isalnum`` liked — a tightening with no effect on real
    traffic (auth mints UUIDs; every id that reaches here is ASCII) and a
    correction where it does bite: a CJK id previously produced a segment the
    downstream key validator rejects, i.e. a "sanitised" name that only ever
    turned into a failed write.
    """
    return safe_key_segment(user_id, fallback="unknown")


class UndoTurnResponse(BaseModel):
    """Summary of what the turn-undo operation reversed.

    Every field the whole TU series reports is declared here at once,
    each with a default, so a client can be written against the final
    shape today: a subsystem whose rollback has not shipped yet answers
    ``0`` / ``false``, which is also exactly what it answers when the
    subsystem is not wired on this deployment. Fields are additive and a
    reader must not assume the set is closed.
    """

    conversation_id: str
    turn_index: int
    reverted_messages: int = 0
    deleted_memories: int = 0
    deleted_state_snapshots: int = 0
    rejected_persona_fields: int = 0
    restored_goals: bool = False
    restored_arc: bool = False
    restored_schedule: bool = False
    restored_character_state: bool = False
    recorded_tombstone: bool = False
    deleted_emotion_events: int = 0
    deleted_follow_ups: int = 0
    restored_follow_ups: int = 0
    cancelled_follow_up_jobs: int = 0
    restored_address_preference: bool = False
    reverted_address_log_entries: int = 0
    restored_scene_session: bool = False
    deleted_created_arc: bool = False
    deleted_encounter_intents: int = 0
    deleted_curiosity_attempts: int = 0
    deleted_story_events: int = 0
    marked_checkpoint_stale: bool = False

    @classmethod
    def from_result(cls, result: UndoResult) -> "UndoTurnResponse":
        # Field-for-field with ``UndoResult``; copied by name rather than
        # by ``**asdict`` so a field added on one side and forgotten on
        # the other is a missing key here, not a silently dropped number.
        return cls(
            conversation_id=result.conversation_id,
            turn_index=result.turn_index,
            reverted_messages=result.reverted_messages,
            deleted_memories=result.deleted_memories,
            deleted_state_snapshots=result.deleted_state_snapshots,
            rejected_persona_fields=result.rejected_persona_fields,
            restored_goals=result.restored_goals,
            restored_arc=result.restored_arc,
            restored_schedule=result.restored_schedule,
            restored_character_state=result.restored_character_state,
            recorded_tombstone=result.recorded_tombstone,
            deleted_emotion_events=result.deleted_emotion_events,
            deleted_follow_ups=result.deleted_follow_ups,
            restored_follow_ups=result.restored_follow_ups,
            cancelled_follow_up_jobs=result.cancelled_follow_up_jobs,
            restored_address_preference=result.restored_address_preference,
            reverted_address_log_entries=result.reverted_address_log_entries,
            restored_scene_session=result.restored_scene_session,
            deleted_created_arc=result.deleted_created_arc,
            deleted_encounter_intents=result.deleted_encounter_intents,
            deleted_curiosity_attempts=result.deleted_curiosity_attempts,
            deleted_story_events=result.deleted_story_events,
            marked_checkpoint_stale=result.marked_checkpoint_stale,
        )


async def _ensure_conversation_owner(
    *,
    container: ServiceContainer,
    conversation_id: str,
    current_user_id: str,
) -> None:
    """Verify the caller owns the character behind ``conversation_id``.

    Collapses every cross-user case (missing conversation, missing
    character, owner mismatch) to the same 404 so callers can't probe
    which ids exist.
    """
    repo = container.conversation_repository
    if repo is None:
        # Test harness without conversation persistence — fall back to
        # the chat-service surface. Skipping the owner check here is
        # safe because such harnesses don't multiplex users.
        return
    conversation = await repo.get(conversation_id)
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="conversation not found",
        )
    character = await _safe_get_character_entity(
        container, conversation.character_id, current_user_id,
    )
    if character is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="conversation not found",
        )


async def _safe_get_character_entity(
    container: ServiceContainer,
    character_id: str,
    current_user_id: str,
):
    """Ownership-aware character entity lookup with stub-compat fallback.

    Mirrors ``api.dependencies.get_owned_character`` so chat routes that
    have to resolve ownership from a payload (rather than a path
    variable) can share the same compat behaviour with pre-auth
    ``CharacterService`` stubs in unit tests."""
    service = container.character_service
    try:
        character = await service.get_character_entity(
            character_id, user_id=current_user_id,
        )
    except TypeError:
        character = await service.get_character_entity(character_id)
        if character is not None and getattr(
            character, "user_id", current_user_id,
        ) != current_user_id:
            character = None
    return character


@router.post(
    "/conversations/{conversation_id}/turns/undo",
    response_model=UndoTurnResponse,
)
async def undo_last_turn(
    conversation_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> UndoTurnResponse:
    """Reverse the most recent turn of a conversation.

    Pops the last user + assistant message pair, restores character
    state / goals / active arc / today's schedule from the journal
    snapshot, and deletes any memories + state-history rows created
    during the turn window. Limited to the 5 most recent turns (older
    journals are GC'd after each new turn).

    Returns 409 when the conversation has no undoable turns (either
    brand new or all journals already consumed / pruned).
    """
    if container.turn_undo_service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="undo subsystem not wired",
        )
    await _ensure_conversation_owner(
        container=container,
        conversation_id=conversation_id,
        current_user_id=current_user_id,
    )
    try:
        result = await container.turn_undo_service.undo_last_turn(
            conversation_id,
        )
    except NoJournalError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error
    return UndoTurnResponse.from_result(result)


def _conversation_busy_http_error(
    error: ConversationBusyError,
) -> HTTPException:
    """409 for "this conversation already has a turn in flight".

    A dedicated status + structured code so it stays distinguishable from the
    existing chat outcomes: 403 ``subscription_frozen`` (entitlement), 404
    (unknown/foreign character or conversation), 429 (session message cap). 409 is
    the accurate shape — the request is well-formed and authorized, it just
    conflicts with the conversation's current state, and retrying after the
    in-flight turn lands will succeed.
    """
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "code": CONVERSATION_BUSY_CODE,
            "message": str(error),
            "conversation_id": error.conversation_id,
        },
    )


@router.post("/chat/messages", response_model=ChatReplyResponse)
async def send_chat_message(
    payload: SendChatMessageRequest,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
    # Runs before the handler body — which is the point: the ownership lookup
    # below persists rest-recovery state, so a drain refused only inside the
    # service would still have written on the way to its 503.
    _drain_gate: None = Depends(ensure_not_draining),
) -> ChatReplyResponse:
    character = await _safe_get_character_entity(
        container, payload.character_id, current_user_id,
    )
    if character is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Character not found",
        )
    try:
        with (
            insufficient_credits_guard(),
            resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT),
        ):
            return await container.chat_service.send_message(
                payload, current_user_id=current_user_id,
            )
    except ConversationBusyError as error:
        raise _conversation_busy_http_error(error) from error
    except ChatSubscriptionFrozen as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "subscription_frozen", "message": str(error)},
        ) from error
    except ChatCharacterContractEndedError as error:
        # D7 / EC10: the licensor's contract for this character's source
        # card ended. Its own code, not `subscription_frozen` — the player's
        # subscription is fine and renewing it would change nothing.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "character_contract_ended", "message": str(error),
            },
        ) from error
    except ChatCharacterRestoringError as error:
        # CB A3: the character row landed but its restore is still running
        # — a temporary state conflict, not an authorization problem.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "character_restoring", "message": str(error)},
        ) from error
    except ChatRuntimeLimitExceeded as error:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(error),
        ) from error
    except CloudGatewayRequestTooLargeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=_PAYLOAD_TOO_LARGE_DETAIL,
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.post("/chat/messages/stream")
async def send_chat_message_stream(
    payload: SendChatMessageRequest,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
    # Same gate, same reason as the sync route above.
    _drain_gate: None = Depends(ensure_not_draining),
) -> StreamingResponse:
    character = await _safe_get_character_entity(
        container, payload.character_id, current_user_id,
    )
    if character is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Character not found",
        )
    try:
        with (
            insufficient_credits_guard(),
            resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT),
        ):
            token_stream, finalizer = (
                await container.chat_service.send_message_stream(
                    payload, current_user_id=current_user_id,
                )
            )
    except ConversationBusyError as error:
        raise _conversation_busy_http_error(error) from error
    except ChatSubscriptionFrozen as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "subscription_frozen", "message": str(error)},
        ) from error
    except ChatCharacterContractEndedError as error:
        # D7 / EC10 — same mapping, same reason as the sync route above.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "character_contract_ended", "message": str(error),
            },
        ) from error
    except ChatCharacterRestoringError as error:
        # CB A3 — same mapping, same reason as the sync route above.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "character_restoring", "message": str(error)},
        ) from error
    except ChatRuntimeLimitExceeded as error:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(error),
        ) from error
    except CloudGatewayRequestTooLargeError as error:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=_PAYLOAD_TOO_LARGE_DETAIL,
        ) from error
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error

    # The turn runs in its own task from here. This generator is a *forwarder*
    # and owns nothing: a client that goes away cancels the forwarding and
    # leaves the turn to finish, because a disconnect means the audience left,
    # not that the performance was cancelled. Everything about releasing the
    # lease / charge / drain slot lives in the relay, which is also what makes
    # the release single-owner — the double-release window between this
    # ``finally`` and a shielded finalize no longer exists.
    with resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT):
        relay = TurnStreamRelay(
            token_stream,
            finalizer,
            timeout_seconds=getattr(finalizer, "detached_timeout_seconds", None),
        ).start()

    async def event_generator() -> AsyncIterator[str]:
        try:
            # Send conversation_id immediately so frontend can track it.
            #
            # Inside the ``try`` on purpose: a client that goes away while this
            # very first frame is in flight closes the generator *at this yield
            # point*, and a yield sitting above the ``try`` would skip the
            # ``detach`` below — leaving the turn running with nothing bounding
            # it. The window is small (one frame) but it is a disconnect at
            # exactly the moment disconnects cluster: the user hitting send and
            # immediately navigating away.
            yield f"data: {json.dumps({'conversation_id': finalizer.conversation_id, 'turn_id': getattr(finalizer, 'turn_record_id', None)})}\n\n"

            # Ordered by frequency: every reply is mostly tokens. A comment
            # heartbeat keeps the HTTP/SSE connection alive when the upstream
            # model pauses between chunks; comments are invisible to the
            # frontend SSE parser but reset idle timers in proxies.
            #
            # Use ``relay.next_frame(timeout=...)`` rather than wrapping
            # ``anext(relay.frames())`` in ``asyncio.wait_for``: cancelling
            # ``anext`` on an async generator throws ``CancelledError`` into
            # ``frames()`` and permanently closes it on the very first
            # heartbeat timeout, causing an early detach.
            while True:
                try:
                    event = await relay.next_frame(
                        timeout=_CHAT_SSE_HEARTBEAT_SECONDS,
                    )
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if event is None:
                    break
                if isinstance(event, TurnToken):
                    yield f"data: {json.dumps({'token': event.text})}\n\n"
                elif isinstance(event, TurnFrame):
                    # Tool-activity and friends: forwarded verbatim.
                    yield f"data: {json.dumps(event.payload)}\n\n"
                elif isinstance(event, TurnCompleted):
                    # mode='json' so datetime/UUID fields become primitives;
                    # otherwise json.dumps raises TypeError mid-stream, the
                    # connection closes without the final event, and the client
                    # is left waiting with no way to unstick its UI state.
                    yield (
                        "data: "
                        f"{json.dumps({'done': True, 'response': event.response.model_dump(mode='json')})}"
                        "\n\n"
                    )
                    yield "data: [DONE]\n\n"
                else:
                    # ``TurnFailed``. The 200 + SSE headers are already on the
                    # wire, so an out-of-credits refusal cannot become a 402
                    # status here — it travels as a terminal ``error`` frame
                    # instead, mirroring the sync route's structured detail.
                    # The relay has already released the turn by the time it
                    # publishes this terminal event.
                    detail = insufficient_credits_detail(event.error)
                    if detail is None:
                        _LOGGER.exception(
                            "chat stream failed for conversation %s",
                            finalizer.conversation_id,
                            exc_info=event.error,
                        )
                        detail = {
                            "code": "stream_failed",
                            "message": "The reply could not be completed. Please try again.",
                        }
                    _LOGGER.info(
                        "chat stream stopped with terminal error "
                        "(conversation %s, code=%s)",
                        finalizer.conversation_id,
                        detail["code"],
                    )
                    yield f"data: {json.dumps({'error': detail})}\n\n"
                    yield "data: [DONE]\n\n"
        except asyncio.CancelledError:
            # Browser closed the tab / navigated away mid-generation. The user
            # turn is already persisted (send_message_stream saved it pre-LLM)
            # and the turn task keeps going, so the assistant reply still lands
            # and the player sees it when they reload. Re-raise so uvicorn can
            # unwind the request task cleanly.
            relay.mark_client_cancelled()
            _LOGGER.info(
                "chat stream cancelled by client for conversation %s",
                finalizer.conversation_id,
            )
            raise
        finally:
            # Whether we finished, failed or were cancelled, nobody is reading
            # after this point. ``detach`` stops publishing and — if the turn is
            # still running — starts the watchdog that bounds it.
            relay.detach()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
