"""SQLAlchemy repository for evolving relationship state (I-44)."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

from kokoro_link.contracts.relationship_evolution import (
    RelationshipEvolutionStateRepositoryPort,
)
from kokoro_link.domain.entities.relationship_evolution_state import (
    RelationshipEvolutionState,
)
from kokoro_link.infrastructure.persistence.models import (
    CharacterOperatorRelationshipStateRow,
)


class SARelationshipEvolutionStateRepository(
    RelationshipEvolutionStateRepositoryPort,
):
    def __init__(self, session_factory: sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def get(
        self, character_id: str, operator_id: str,
    ) -> RelationshipEvolutionState | None:
        async with self._session_factory() as session:
            row = await session.get(
                CharacterOperatorRelationshipStateRow,
                {"character_id": character_id, "operator_id": operator_id},
            )
            return _row_to_domain(row) if row is not None else None

    async def save(self, state: RelationshipEvolutionState) -> None:
        now = datetime.now(timezone.utc)
        async with self._session_factory() as session:
            row = await session.get(
                CharacterOperatorRelationshipStateRow,
                {
                    "character_id": state.character_id,
                    "operator_id": state.operator_id,
                },
            )
            if row is None:
                row = CharacterOperatorRelationshipStateRow(
                    character_id=state.character_id,
                    operator_id=state.operator_id,
                    created_at=state.created_at or now,
                )
                session.add(row)
            _apply(state, row)
            await session.commit()

    async def delete(self, character_id: str, operator_id: str) -> bool:
        async with self._session_factory() as session:
            result = await session.execute(
                delete(CharacterOperatorRelationshipStateRow).where(
                    CharacterOperatorRelationshipStateRow.character_id == character_id,
                    CharacterOperatorRelationshipStateRow.operator_id == operator_id,
                )
            )
            await session.commit()
            return bool(result.rowcount or 0)

    async def delete_for_character(self, character_id: str) -> int:
        async with self._session_factory() as session:
            result = await session.execute(
                delete(CharacterOperatorRelationshipStateRow).where(
                    CharacterOperatorRelationshipStateRow.character_id == character_id,
                )
            )
            await session.commit()
            return int(result.rowcount or 0)


def _row_to_domain(
    row: CharacterOperatorRelationshipStateRow,
) -> RelationshipEvolutionState:
    return RelationshipEvolutionState(
        character_id=row.character_id,
        operator_id=row.operator_id,
        current_relationship_label=row.current_relationship_label or "",
        current_tone_distance=row.current_tone_distance or "",
        current_familiarity_boundary=row.current_familiarity_boundary or "",
        current_living_arrangement=row.current_living_arrangement or "",
        evolution_summary=row.evolution_summary or "",
        evidence_note=row.evidence_note or "",
        source=row.source or "auto_dream",
        manual_lock=bool(row.manual_lock),
        version=int(row.version or 1),
        last_evaluated_at=row.last_evaluated_at,
        last_updated_at=row.last_updated_at,
        created_at=row.created_at,
    )


def _apply(
    state: RelationshipEvolutionState,
    row: CharacterOperatorRelationshipStateRow,
) -> None:
    row.current_relationship_label = state.current_relationship_label
    row.current_tone_distance = state.current_tone_distance
    row.current_familiarity_boundary = state.current_familiarity_boundary
    row.current_living_arrangement = state.current_living_arrangement
    row.evolution_summary = state.evolution_summary
    row.evidence_note = state.evidence_note
    row.source = state.source
    row.manual_lock = bool(state.manual_lock)
    row.version = int(state.version)
    row.last_evaluated_at = state.last_evaluated_at
    row.last_updated_at = state.last_updated_at
