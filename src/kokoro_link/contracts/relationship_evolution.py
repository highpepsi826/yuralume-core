"""Ports and DTOs for evolving relationship state (I-44)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from kokoro_link.domain.entities.relationship_evolution_state import (
    RelationshipEvolutionState,
)


class RelationshipEvolutionStateRepositoryPort(Protocol):
    async def get(
        self, character_id: str, operator_id: str,
    ) -> RelationshipEvolutionState | None: ...

    async def save(self, state: RelationshipEvolutionState) -> None: ...

    async def delete(self, character_id: str, operator_id: str) -> bool: ...

    async def delete_for_character(self, character_id: str) -> int: ...


@dataclass(frozen=True, slots=True)
class RelationshipEvolutionInput:
    """Bounded, content-safe read-only facts handed to the evolution judge."""

    character_name: str
    origin_seed_lines: tuple[str, ...]
    current_state: RelationshipEvolutionState | None
    familiarity_band: str = "stranger"
    total_messages: int = 0
    days_since_first: int = 0
    affection: int = 50
    trust: int = 50
    reflection_lines: tuple[str, ...] = ()
    memory_lines: tuple[str, ...] = ()
    operator_primary_language: str = "zh-TW"


@dataclass(frozen=True, slots=True)
class RelationshipEvolutionProposal:
    """Conservative diff-only verdict returned by the evolution judge."""

    should_update: bool = False
    current_relationship_label: str | None = None
    current_tone_distance: str | None = None
    current_familiarity_boundary: str | None = None
    current_living_arrangement: str | None = None
    evolution_summary: str | None = None
    evidence_note: str = ""


class RelationshipEvolutionJudgePort(Protocol):
    async def evaluate(
        self, payload: RelationshipEvolutionInput,
    ) -> RelationshipEvolutionProposal: ...
