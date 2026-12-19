"""Evolving current relationship state for one (character, operator) pair (I-44).

Kept deliberately separate from ``CharacterOperatorRelationshipSeed`` (the
immutable creation-time origin) so the character always remembers *how they
started* while everyday tone, distance, living arrangement, and relationship
label evolve organically through the dream pass — or manual player edits.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

SOURCE_AUTO_DREAM = "auto_dream"
SOURCE_USER_MANUAL = "user_manual"
VALID_SOURCES: frozenset[str] = frozenset({SOURCE_AUTO_DREAM, SOURCE_USER_MANUAL})

MAX_LABEL_CHARS = 80
MAX_TONE_CHARS = 80
MAX_BOUNDARY_CHARS = 400
MAX_LIVING_CHARS = 240
MAX_SUMMARY_CHARS = 400
MAX_EVIDENCE_CHARS = 240


def _trim(value: object, max_chars: int) -> str:
    if not isinstance(value, str):
        return ""
    return value.strip()[:max_chars]


@dataclass(frozen=True, slots=True)
class RelationshipEvolutionState:
    """Mutable current relationship state paired with an immutable origin seed."""

    character_id: str
    operator_id: str
    current_relationship_label: str = ""
    current_tone_distance: str = ""
    current_familiarity_boundary: str = ""
    current_living_arrangement: str = ""
    evolution_summary: str = ""
    evidence_note: str = ""
    source: str = SOURCE_AUTO_DREAM
    manual_lock: bool = False
    version: int = 1
    last_evaluated_at: datetime | None = None
    last_updated_at: datetime | None = None
    created_at: datetime | None = None

    def __post_init__(self) -> None:
        char_id = (self.character_id or "").strip()
        if not char_id:
            raise ValueError("RelationshipEvolutionState.character_id must be non-empty")
        object.__setattr__(self, "character_id", char_id)
        op_id = (self.operator_id or "").strip()
        if not op_id:
            raise ValueError("RelationshipEvolutionState.operator_id must be non-empty")
        object.__setattr__(self, "operator_id", op_id)

        object.__setattr__(
            self,
            "current_relationship_label",
            _trim(self.current_relationship_label, MAX_LABEL_CHARS),
        )
        object.__setattr__(
            self,
            "current_tone_distance",
            _trim(self.current_tone_distance, MAX_TONE_CHARS),
        )
        object.__setattr__(
            self,
            "current_familiarity_boundary",
            _trim(self.current_familiarity_boundary, MAX_BOUNDARY_CHARS),
        )
        object.__setattr__(
            self,
            "current_living_arrangement",
            _trim(self.current_living_arrangement, MAX_LIVING_CHARS),
        )
        object.__setattr__(
            self,
            "evolution_summary",
            _trim(self.evolution_summary, MAX_SUMMARY_CHARS),
        )
        object.__setattr__(
            self,
            "evidence_note",
            _trim(self.evidence_note, MAX_EVIDENCE_CHARS),
        )

        normalized_source = (self.source or SOURCE_AUTO_DREAM).strip().lower()
        if normalized_source not in VALID_SOURCES:
            raise ValueError(
                f"RelationshipEvolutionState.source must be one of {sorted(VALID_SOURCES)}, "
                f"got {self.source!r}"
            )
        object.__setattr__(self, "source", normalized_source)
        object.__setattr__(self, "manual_lock", bool(self.manual_lock))
        object.__setattr__(self, "version", max(1, int(self.version or 1)))

    @property
    def is_empty(self) -> bool:
        return not any((
            self.current_relationship_label,
            self.current_tone_distance,
            self.current_familiarity_boundary,
            self.current_living_arrangement,
            self.evolution_summary,
        ))

    def content_tuple(self) -> tuple[str, str, str, str, str]:
        """Comparable tuple of the five narrative fields for no-op diff checks."""
        return (
            self.current_relationship_label,
            self.current_tone_distance,
            self.current_familiarity_boundary,
            self.current_living_arrangement,
            self.evolution_summary,
        )

    def with_evaluated_at(self, evaluated_at: datetime) -> "RelationshipEvolutionState":
        return replace(self, last_evaluated_at=evaluated_at)
