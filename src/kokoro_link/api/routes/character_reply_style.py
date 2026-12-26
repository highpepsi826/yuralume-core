"""Per-character Author's Note and lightweight reply-preference endpoints (I-52)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import (
    ensure_character_id_owned_by_user,
    get_container,
    get_current_user_id,
)
from kokoro_link.application.services.character_reply_style_store import (
    read_character_reply_style,
    write_character_reply_style,
)
from kokoro_link.bootstrap.container import ServiceContainer
from kokoro_link.infrastructure.prompt.character_reply_style import (
    MAX_AUTHOR_NOTE_CHARS,
    REPLY_PREFERENCE_CATALOG,
    CharacterReplyStyleConfig,
    normalize_author_note,
    normalize_preferences,
)

router = APIRouter(tags=["character-reply-style"])


class ReplyPreferenceCatalogItem(BaseModel):
    id: str
    label_key: str
    stage_only: bool = False


class CharacterReplyStylePayload(BaseModel):
    author_note: str = Field(default="", max_length=MAX_AUTHOR_NOTE_CHARS)
    preferences: list[str] = Field(default_factory=list)
    applies_to_nsfw: bool = False


class CharacterReplyStyleResponse(BaseModel):
    character_id: str
    author_note: str = ""
    preferences: list[str] = Field(default_factory=list)
    applies_to_nsfw: bool = False
    catalog: list[ReplyPreferenceCatalogItem] = Field(default_factory=list)


def _catalog_items() -> list[ReplyPreferenceCatalogItem]:
    return [
        ReplyPreferenceCatalogItem(
            id=opt.id,
            label_key=opt.label_key,
            stage_only=opt.stage_only,
        )
        for opt in REPLY_PREFERENCE_CATALOG
    ]


def _require_kv(container: ServiceContainer):
    repo = getattr(container, "runtime_settings_repository", None)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="runtime settings store not wired",
        )
    return repo


@router.get(
    "/characters/{character_id}/reply-style",
    response_model=CharacterReplyStyleResponse,
)
async def get_character_reply_style(
    character_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> CharacterReplyStyleResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    repo = _require_kv(container)
    config = await read_character_reply_style(repo, character_id)
    return CharacterReplyStyleResponse(
        character_id=character_id,
        author_note=config.author_note,
        preferences=list(config.preferences),
        applies_to_nsfw=config.applies_to_nsfw,
        catalog=_catalog_items(),
    )


@router.put(
    "/characters/{character_id}/reply-style",
    response_model=CharacterReplyStyleResponse,
)
async def update_character_reply_style(
    character_id: str,
    payload: CharacterReplyStylePayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> CharacterReplyStyleResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    repo = _require_kv(container)
    config = CharacterReplyStyleConfig(
        author_note=normalize_author_note(payload.author_note),
        preferences=normalize_preferences(payload.preferences),
        applies_to_nsfw=bool(payload.applies_to_nsfw),
    )
    saved = await write_character_reply_style(repo, character_id, config)
    return CharacterReplyStyleResponse(
        character_id=character_id,
        author_note=saved.author_note,
        preferences=list(saved.preferences),
        applies_to_nsfw=saved.applies_to_nsfw,
        catalog=_catalog_items(),
    )
