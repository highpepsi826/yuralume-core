"""Player read/edit/lock/evaluate endpoints for evolving relationship state (I-44).

Paired with ``/characters/{character_id}/initial-relationship``, which remains
dedicated to the immutable creation-time origin seed and player consent settings.
"""

from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from kokoro_link.api.dependencies import (
    ensure_character_id_owned_by_user,
    get_container,
    get_current_user_id,
)
from kokoro_link.bootstrap.container import ServiceContainer
from kokoro_link.domain.entities.relationship_evolution_state import (
    MAX_BOUNDARY_CHARS,
    MAX_LABEL_CHARS,
    MAX_LIVING_CHARS,
    MAX_SUMMARY_CHARS,
    MAX_TONE_CHARS,
    RelationshipEvolutionState,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["relationship-state"])

_EDITABLE_FIELDS: tuple[str, ...] = (
    "current_relationship_label",
    "current_tone_distance",
    "current_familiarity_boundary",
    "current_living_arrangement",
    "evolution_summary",
    "manual_lock",
    "reset_to_origin",
)


class RelationshipStatePatch(BaseModel):
    current_relationship_label: str | None = Field(
        default=None, max_length=MAX_LABEL_CHARS,
    )
    current_tone_distance: str | None = Field(
        default=None, max_length=MAX_TONE_CHARS,
    )
    current_familiarity_boundary: str | None = Field(
        default=None, max_length=MAX_BOUNDARY_CHARS,
    )
    current_living_arrangement: str | None = Field(
        default=None, max_length=MAX_LIVING_CHARS,
    )
    evolution_summary: str | None = Field(
        default=None, max_length=MAX_SUMMARY_CHARS,
    )
    manual_lock: bool | None = None
    reset_to_origin: bool = False


class RelationshipStateResponse(BaseModel):
    character_id: str
    operator_id: str
    has_state: bool
    current_relationship_label: str = ""
    current_tone_distance: str = ""
    current_familiarity_boundary: str = ""
    current_living_arrangement: str = ""
    evolution_summary: str = ""
    evidence_note: str = ""
    source: str = "auto_dream"
    manual_lock: bool = False
    version: int = 1
    last_evaluated_at: datetime | None = None
    last_updated_at: datetime | None = None

    @classmethod
    def from_domain(
        cls, state: RelationshipEvolutionState,
    ) -> "RelationshipStateResponse":
        return cls(
            character_id=state.character_id,
            operator_id=state.operator_id,
            has_state=True,
            current_relationship_label=state.current_relationship_label,
            current_tone_distance=state.current_tone_distance,
            current_familiarity_boundary=state.current_familiarity_boundary,
            current_living_arrangement=state.current_living_arrangement,
            evolution_summary=state.evolution_summary,
            evidence_note=state.evidence_note,
            source=state.source,
            manual_lock=state.manual_lock,
            version=state.version,
            last_evaluated_at=state.last_evaluated_at,
            last_updated_at=state.last_updated_at,
        )

    @classmethod
    def empty(
        cls, *, character_id: str, operator_id: str,
    ) -> "RelationshipStateResponse":
        return cls(
            character_id=character_id,
            operator_id=operator_id,
            has_state=False,
        )


class RelationshipStateEvaluateResponse(BaseModel):
    updated: bool
    reason: str
    state: RelationshipStateResponse


def _require_service(container: ServiceContainer):
    service = getattr(container, "relationship_evolution_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="relationship evolution service not wired",
        )
    return service


def _tri_state_text(payload: RelationshipStatePatch, field: str) -> str | None:
    if field not in payload.model_fields_set:
        return None
    return getattr(payload, field) or ""


@router.get(
    "/characters/{character_id}/relationship-state",
    response_model=RelationshipStateResponse,
)
async def get_relationship_state(
    character_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> RelationshipStateResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    service = _require_service(container)
    state = await service.get_state(character_id, current_user_id)
    if state is None:
        return RelationshipStateResponse.empty(
            character_id=character_id, operator_id=current_user_id,
        )
    return RelationshipStateResponse.from_domain(state)


@router.patch(
    "/characters/{character_id}/relationship-state",
    response_model=RelationshipStateResponse,
)
async def update_relationship_state(
    character_id: str,
    payload: RelationshipStatePatch,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> RelationshipStateResponse:
    if not (set(_EDITABLE_FIELDS) & payload.model_fields_set):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="provide at least one of: " + ", ".join(_EDITABLE_FIELDS),
        )
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    service = _require_service(container)
    updated = await service.update_manual(
        character_id,
        current_user_id,
        current_relationship_label=_tri_state_text(
            payload, "current_relationship_label",
        ),
        current_tone_distance=_tri_state_text(payload, "current_tone_distance"),
        current_familiarity_boundary=_tri_state_text(
            payload, "current_familiarity_boundary",
        ),
        current_living_arrangement=_tri_state_text(
            payload, "current_living_arrangement",
        ),
        evolution_summary=_tri_state_text(payload, "evolution_summary"),
        manual_lock=(
            payload.manual_lock
            if "manual_lock" in payload.model_fields_set
            else None
        ),
        reset_to_origin=bool(payload.reset_to_origin),
    )
    if updated is None:
        return RelationshipStateResponse.empty(
            character_id=character_id, operator_id=current_user_id,
        )
    return RelationshipStateResponse.from_domain(updated)


@router.post(
    "/characters/{character_id}/relationship-state/evaluate",
    response_model=RelationshipStateEvaluateResponse,
)
async def evaluate_relationship_state(
    character_id: str,
    container: ServiceContainer = Depends(get_container),
    current_user_id: str = Depends(get_current_user_id),
) -> RelationshipStateEvaluateResponse:
    await ensure_character_id_owned_by_user(
        character_id, current_user_id, container,
    )
    service = _require_service(container)
    state, updated, reason = await service.evaluate_for_pair(
        character_id, current_user_id, force=True,
    )
    if reason == "manual_lock":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="relationship state is manually locked; unlock before re-evaluating",
        )
    resp = (
        RelationshipStateResponse.from_domain(state)
        if state is not None
        else RelationshipStateResponse.empty(
            character_id=character_id, operator_id=current_user_id,
        )
    )
    return RelationshipStateEvaluateResponse(
        updated=updated, reason=reason, state=resp,
    )
