"""Player pinned-excerpt memory endpoints (I-51 Phase 1, zero migration)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import (
    ensure_character_id_owned_by_user,
    get_container,
    get_current_user_id,
)
from kokoro_link.application.services.pinned_memory_store import (
    MAX_PINNED_EXCERPTS,
    MAX_PINNED_EXCERPT_CHARS,
    PinnedMemoryExcerpt,
    add_pinned_excerpt,
    delete_pinned_excerpt,
    read_pinned_excerpts,
)
from kokoro_link.bootstrap.container import ServiceContainer

router = APIRouter(tags=["pinned-excerpts"])


class PinnedExcerptItem(BaseModel):
    id: str
    content: str
    source_message_id: str | None = None
    content_mode: str = "normal"
    created_at: str = ""

    @classmethod
    def from_domain(cls, item: PinnedMemoryExcerpt) -> "PinnedExcerptItem":
        return cls(
            id=item.id,
            content=item.content,
            source_message_id=item.source_message_id,
            content_mode=item.content_mode,
            created_at=item.created_at,
        )


class PinnedExcerptsListResponse(BaseModel):
    character_id: str
    max_items: int = MAX_PINNED_EXCERPTS
    max_chars: int = MAX_PINNED_EXCERPT_CHARS
    items: list[PinnedExcerptItem] = Field(default_factory=list)


class CreatePinnedExcerptPayload(BaseModel):
    content: str = Field(..., min_length=1, max_length=MAX_PINNED_EXCERPT_CHARS)
    source_message_id: str | None = None


def _require_kv(container: ServiceContainer):
    repo = getattr(container, "runtime_settings_repository", None)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="runtime settings store not wired",
        )
    return repo


async def _resolve_source_content_mode(
    container: ServiceContainer,
    character_id: str,
    source_message_id: str | None,
) -> str:
    """Resolve immutable write-time ``content_mode`` from source message or active mode."""
    conv_repo = getattr(container, "conversation_repository", None)
    if source_message_id and conv_repo is not None:
        try:
            list_convs = getattr(conv_repo, "list_for_character", None)
            if callable(list_convs):
                convs = await list_convs(character_id)
                for conv in convs or ():
                    for msg in getattr(conv, "messages", ()) or ():
                        if getattr(msg, "id", None) == source_message_id:
                            mode = getattr(msg, "content_mode", None)
                            val = getattr(mode, "value", mode)
                            return "nsfw" if str(val or "").lower() == "nsfw" else "normal"
        except Exception:
            pass
    nsfw_service = getattr(container, "nsfw_mode_service", None)
    if nsfw_service is not None:
        try:
            checker = getattr(nsfw_service, "is_active_for_character", None)
            if callable(checker) and await checker(character_id):
                return "nsfw"
        except Exception:
            pass
    return "normal"


def _resolve_now(container: ServiceContainer) -> datetime:
    clock = getattr(container, "clock", None)
    if clock is not None:
        return clock.now()
    return datetime.now(timezone.utc)


@router.get(
    "/characters/{character_id}/pinned-excerpts",
    response_model=PinnedExcerptsListResponse,
)
async def list_pinned_excerpts(
    character_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> PinnedExcerptsListResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    repo = _require_kv(container)
    items = await read_pinned_excerpts(repo, character_id)
    return PinnedExcerptsListResponse(
        character_id=character_id,
        items=[PinnedExcerptItem.from_domain(item) for item in items],
    )


@router.post(
    "/characters/{character_id}/pinned-excerpts",
    response_model=PinnedExcerptsListResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_pinned_excerpt(
    character_id: str,
    payload: CreatePinnedExcerptPayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> PinnedExcerptsListResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    repo = _require_kv(container)
    content_mode = await _resolve_source_content_mode(
        container, character_id, payload.source_message_id,
    )
    try:
        _, updated = await add_pinned_excerpt(
            repo,
            character_id,
            content=payload.content,
            source_message_id=payload.source_message_id,
            content_mode=content_mode,
            now=_resolve_now(container),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    return PinnedExcerptsListResponse(
        character_id=character_id,
        items=[PinnedExcerptItem.from_domain(item) for item in updated],
    )


@router.delete(
    "/characters/{character_id}/pinned-excerpts/{excerpt_id}",
    response_model=PinnedExcerptsListResponse,
)
async def remove_pinned_excerpt(
    character_id: str,
    excerpt_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> PinnedExcerptsListResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    repo = _require_kv(container)
    removed, updated = await delete_pinned_excerpt(repo, character_id, excerpt_id)
    if not removed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pinned excerpt not found",
        )
    return PinnedExcerptsListResponse(
        character_id=character_id,
        items=[PinnedExcerptItem.from_domain(item) for item in updated],
    )
