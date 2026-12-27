"""REST endpoints for in-chat interactive community notes (I-55)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import (
    ensure_character_id_owned_by_user,
    get_container,
    get_current_user_id,
)
from kokoro_link.application.services.community_note_store import (
    CommunityNote,
    CommunityNoteSettings,
    read_community_note_settings,
    write_community_note_settings,
)
from kokoro_link.bootstrap.container import ServiceContainer

router = APIRouter(tags=["community-notes"])


class CommunityNoteSettingsPayload(BaseModel):
    enabled: bool = False


class CommunityNoteReplyPayload(BaseModel):
    floor_id: str = Field("op", max_length=40)
    target_author: str = Field("", max_length=40)
    text: str = Field(..., min_length=1, max_length=500)


class CommunityNoteResponse(BaseModel):
    id: str
    author: str
    title: str
    cover: str
    body: str
    location: str
    tags: list[str]
    shares: int
    world_mode: str
    content_mode: str
    created_at: str
    comments: list[dict]
    player_replies: list[dict]

    @classmethod
    def from_domain(cls, note: CommunityNote) -> "CommunityNoteResponse":
        d = note.to_dict()
        return cls(**d)


@router.get(
    "/characters/{character_id}/community-notes/settings",
    response_model=CommunityNoteSettingsPayload,
)
async def get_note_settings(
    character_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> CommunityNoteSettingsPayload:
    await ensure_character_id_owned_by_user(character_id, current_user_id, container)
    repo = getattr(container, "runtime_settings_repository", None)
    s = await read_community_note_settings(repo, character_id)
    return CommunityNoteSettingsPayload(enabled=s.enabled)


@router.put(
    "/characters/{character_id}/community-notes/settings",
    response_model=CommunityNoteSettingsPayload,
)
async def put_note_settings(
    character_id: str,
    payload: CommunityNoteSettingsPayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> CommunityNoteSettingsPayload:
    await ensure_character_id_owned_by_user(character_id, current_user_id, container)
    repo = getattr(container, "runtime_settings_repository", None)
    if repo is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="runtime settings store not wired",
        )
    saved = await write_community_note_settings(
        repo, character_id, CommunityNoteSettings(enabled=payload.enabled),
    )
    return CommunityNoteSettingsPayload(enabled=saved.enabled)


@router.get(
    "/characters/{character_id}/community-notes/{note_id}",
    response_model=CommunityNoteResponse,
)
async def read_note(
    character_id: str,
    note_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> CommunityNoteResponse:
    await ensure_character_id_owned_by_user(character_id, current_user_id, container)
    svc = getattr(container, "community_note_service", None)
    if svc is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="community note service not wired",
        )
    note = await svc.get_note(character_id, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return CommunityNoteResponse.from_domain(note)


@router.post(
    "/characters/{character_id}/community-notes/{note_id}/replies",
    response_model=CommunityNoteResponse,
)
async def post_note_reply(
    character_id: str,
    note_id: str,
    payload: CommunityNoteReplyPayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> CommunityNoteResponse:
    await ensure_character_id_owned_by_user(character_id, current_user_id, container)
    svc = getattr(container, "community_note_service", None)
    if svc is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="community note service not wired",
        )
    character = await container.character_service.get_character_entity(
        character_id, user_id=current_user_id,
    )
    if character is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Character not found")
    player_name = "玩家"
    op_svc = getattr(container, "operator_profile_service", None)
    if op_svc is not None:
        try:
            op = await op_svc.get_for_user(current_user_id)
            if op is not None and getattr(op, "display_name", None):
                player_name = str(op.display_name)
        except Exception:
            pass
    try:
        updated = await svc.reply_in_thread(
            character=character,
            note_id=note_id,
            floor_id=payload.floor_id,
            target_author=payload.target_author,
            player_name=player_name,
            text=payload.text,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return CommunityNoteResponse.from_domain(updated)
