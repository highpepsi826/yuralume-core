"""In-memory repository for evolving relationship state (I-44)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

from kokoro_link.contracts.relationship_evolution import (
    RelationshipEvolutionStateRepositoryPort,
)
from kokoro_link.domain.entities.relationship_evolution_state import (
    RelationshipEvolutionState,
)


class InMemoryRelationshipEvolutionStateRepository(
    RelationshipEvolutionStateRepositoryPort,
):
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], RelationshipEvolutionState] = {}

    async def get(
        self, character_id: str, operator_id: str,
    ) -> RelationshipEvolutionState | None:
        return self._rows.get((character_id, operator_id))

    async def save(self, state: RelationshipEvolutionState) -> None:
        key = (state.character_id, state.operator_id)
        existing = self._rows.get(key)
        created_at = (
            existing.created_at
            if existing is not None and existing.created_at is not None
            else (state.created_at or datetime.now(timezone.utc))
        )
        self._rows[key] = replace(state, created_at=created_at)

    async def delete(self, character_id: str, operator_id: str) -> bool:
        return self._rows.pop((character_id, operator_id), None) is not None

    async def delete_for_character(self, character_id: str) -> int:
        keys = [key for key in self._rows if key[0] == character_id]
        for key in keys:
            self._rows.pop(key, None)
        return len(keys)
