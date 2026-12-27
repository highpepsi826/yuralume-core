"""REST endpoints for Creator Studio Paintbox illustrations (I-56)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.application.services.paintbox_service import (
    PaintboxExcerptItem,
    PaintboxImageUnavailableError,
    PaintboxMimeError,
    PaintboxService,
    PaintboxTaskRequest,
)
from kokoro_link.application.services.paintbox_store import (
    PaintboxLimitError,
    validate_scope,
)
from kokoro_link.bootstrap.container import ServiceContainer
from kokoro_link.contracts.object_storage import ObjectNotFoundError

router = APIRouter(tags=["studio-paintbox"])


class ExtractPromptItemPayload(BaseModel):
    anchor_key: str = Field(..., min_length=1, max_length=160)
    excerpt: str = Field(..., min_length=1, max_length=4000)
    prev_excerpt: str = Field("", max_length=2000)
    next_excerpt: str = Field("", max_length=2000)


class ExtractPromptsPayload(BaseModel):
    items: list[ExtractPromptItemPayload] = Field(..., min_length=1, max_length=20)


class EnqueueTaskItemPayload(BaseModel):
    anchor_key: str = Field(..., min_length=1, max_length=160)
    excerpt: str = Field(..., min_length=1, max_length=4000)
    prompt: str = Field(..., min_length=1, max_length=4000)
    aspect: str = Field("portrait", max_length=20)
    evict_oldest_non_active: bool = False


class EnqueueTasksPayload(BaseModel):
    items: list[EnqueueTaskItemPayload] = Field(..., min_length=1, max_length=20)


class SwitchActiveVersionPayload(BaseModel):
    active_version_id: str = Field(..., min_length=1, max_length=80)


def _require_service(container: ServiceContainer) -> PaintboxService:
    svc = getattr(container, "paintbox_service", None)
    if svc is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Paintbox service is not configured",
        )
    return svc


def _norm_scope(scope: str) -> str:
    try:
        return validate_scope(scope)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None


async def _load_owned_work_characters(
    container: ServiceContainer,
    scope: str,
    target_id: str,
    current_user_id: str,
) -> list[Any]:
    """Load the work, verify every cast character belongs to current user."""
    work: Any = None
    if scope == "fusion":
        fusion_svc = getattr(container, "fusion_story_service", None)
        if fusion_svc is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Fusion story service not configured",
            )
        work = await fusion_svc.get(target_id)
    else:
        drama_svc = getattr(container, "branching_drama_service", None)
        if drama_svc is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Branching drama service not configured",
            )
        work = await drama_svc.get(target_id)

    if work is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Work not found",
        )
    char_ids = list(getattr(work, "character_ids", ()) or ())
    char_svc = getattr(container, "character_service", None)
    if char_svc is None:
        return []
    characters: list[Any] = []
    for cid in char_ids:
        try:
            character = await char_svc.get_character_entity(cid, user_id=current_user_id)
        except TypeError:
            character = await char_svc.get_character_entity(cid)
            if (
                character is not None
                and getattr(character, "user_id", current_user_id) != current_user_id
            ):
                character = None
        if character is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Work not found",
            )
        characters.append(character)
    return characters


@router.get("/studio/paintbox/{scope}/{target_id}")
async def get_paintbox_state(
    scope: str,
    target_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    s = _norm_scope(scope)
    svc = _require_service(container)
    await _load_owned_work_characters(container, s, target_id, current_user_id)
    return await svc.get_state(s, target_id)


@router.post("/studio/paintbox/{scope}/{target_id}/extract-prompt")
async def extract_paintbox_prompts(
    scope: str,
    target_id: str,
    payload: ExtractPromptsPayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    s = _norm_scope(scope)
    svc = _require_service(container)
    characters = await _load_owned_work_characters(container, s, target_id, current_user_id)
    items = [
        PaintboxExcerptItem(
            anchor_key=it.anchor_key,
            excerpt=it.excerpt,
            prev_excerpt=it.prev_excerpt,
            next_excerpt=it.next_excerpt,
        )
        for it in payload.items
    ]
    try:
        return await svc.extract_prompts(
            scope=s,
            target_id=target_id,
            items=items,
            characters=characters,
        )
    except PaintboxImageUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from None


@router.post(
    "/studio/paintbox/{scope}/{target_id}/tasks",
    status_code=status.HTTP_202_ACCEPTED,
)
async def enqueue_paintbox_tasks(
    scope: str,
    target_id: str,
    payload: EnqueueTasksPayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    s = _norm_scope(scope)
    svc = _require_service(container)
    characters = await _load_owned_work_characters(container, s, target_id, current_user_id)
    items = [
        PaintboxTaskRequest(
            anchor_key=it.anchor_key,
            excerpt=it.excerpt,
            prompt=it.prompt,
            aspect=it.aspect,
            evict_oldest_non_active=it.evict_oldest_non_active,
        )
        for it in payload.items
    ]
    try:
        tasks = await svc.enqueue_tasks(
            scope=s,
            target_id=target_id,
            items=items,
            characters=characters,
        )
    except PaintboxImageUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from None
    except PaintboxLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    return {"tasks": tasks}


@router.post("/studio/paintbox/{scope}/{target_id}/tasks/cancel-waiting")
async def cancel_waiting_paintbox_tasks(
    scope: str,
    target_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    s = _norm_scope(scope)
    svc = _require_service(container)
    await _load_owned_work_characters(container, s, target_id, current_user_id)
    return svc.cancel_waiting(s, target_id)


@router.patch("/studio/paintbox/{scope}/{target_id}/anchors/{anchor_key:path}")
async def switch_paintbox_active_version(
    scope: str,
    target_id: str,
    anchor_key: str,
    payload: SwitchActiveVersionPayload,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    s = _norm_scope(scope)
    svc = _require_service(container)
    await _load_owned_work_characters(container, s, target_id, current_user_id)
    anchor = await svc.switch_active_version(
        scope=s,
        target_id=target_id,
        anchor_key=anchor_key,
        version_id=payload.active_version_id,
    )
    if anchor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anchor or version not found",
        )
    return {"anchor_key": anchor_key, "anchor": anchor.to_dict()}


@router.delete(
    "/studio/paintbox/{scope}/{target_id}/anchors/{anchor_key:path}/versions/{version_id}",
)
async def delete_paintbox_anchor_version(
    scope: str,
    target_id: str,
    anchor_key: str,
    version_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> dict[str, Any]:
    s = _norm_scope(scope)
    svc = _require_service(container)
    await _load_owned_work_characters(container, s, target_id, current_user_id)
    deleted, remaining = await svc.delete_version(
        scope=s,
        target_id=target_id,
        anchor_key=anchor_key,
        version_id=version_id,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anchor or version not found",
        )
    return {
        "deleted": True,
        "anchor_key": anchor_key,
        "anchor": remaining.to_dict() if remaining is not None else None,
    }


@router.get("/studio/paintbox/{scope}/{target_id}/objects/{version_id}")
async def serve_paintbox_object(
    scope: str,
    target_id: str,
    version_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> Response:
    s = _norm_scope(scope)
    svc = _require_service(container)
    await _load_owned_work_characters(container, s, target_id, current_user_id)
    try:
        found = await svc.read_version_bytes(
            scope=s,
            target_id=target_id,
            version_id=version_id,
        )
    except PaintboxMimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        ) from None
    except ObjectNotFoundError:
        found = None
    if found is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Image not found",
        )
    data, content_type = found
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )
