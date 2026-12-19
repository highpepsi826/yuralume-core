"""Application service for evolving relationship state (I-44).

Runs as a fail-soft tail stage of ``PersonaDreamService`` after
``SelfReflectionService`` and before ``RelationshipCoherenceService``.
Strictly **never** mutates ``character_operator_relationship_seeds``.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from kokoro_link.bootstrap.settings import HumanizationSettings
from kokoro_link.contracts.clock import ClockPort, ensure_utc
from kokoro_link.contracts.relationship_evolution import (
    RelationshipEvolutionInput,
    RelationshipEvolutionJudgePort,
    RelationshipEvolutionStateRepositoryPort,
)
from kokoro_link.domain.entities.conversation import MessageContentMode
from kokoro_link.domain.entities.operator_profile import DEFAULT_PRIMARY_LANGUAGE
from kokoro_link.domain.entities.relationship_evolution_state import (
    SOURCE_AUTO_DREAM,
    SOURCE_USER_MANUAL,
    RelationshipEvolutionState,
)
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.prompt.initial_relationship import (
    render_initial_relationship_seed_lines,
)

_LOGGER = logging.getLogger(__name__)


class RelationshipEvolutionService:
    def __init__(
        self,
        *,
        repository: RelationshipEvolutionStateRepositoryPort,
        judge: RelationshipEvolutionJudgePort,
        seed_repository=None,  # noqa: ANN001
        persona_service=None,  # noqa: ANN001
        memory_repository=None,  # noqa: ANN001
        self_reflection_repository=None,  # noqa: ANN001
        character_repository=None,  # noqa: ANN001
        operator_profile_service=None,  # noqa: ANN001
        settings: HumanizationSettings | None = None,
        clock: ClockPort | None = None,
    ) -> None:
        self._repository = repository
        self._judge = judge
        self._seeds = seed_repository
        self._persona_service = persona_service
        self._memories = memory_repository
        self._reflections = self_reflection_repository
        self._characters = character_repository
        self._profiles = operator_profile_service
        self._settings = settings or HumanizationSettings()
        self._clock = clock

    @property
    def enabled(self) -> bool:
        return bool(self._settings.relationship_evolution_enabled)

    async def get_state(
        self, character_id: str, operator_id: str,
    ) -> RelationshipEvolutionState | None:
        return await self._repository.get(character_id, operator_id)

    async def update_manual(
        self,
        character_id: str,
        operator_id: str,
        *,
        current_relationship_label: str | None = None,
        current_tone_distance: str | None = None,
        current_familiarity_boundary: str | None = None,
        current_living_arrangement: str | None = None,
        evolution_summary: str | None = None,
        manual_lock: bool | None = None,
        reset_to_origin: bool = False,
        now: datetime | None = None,
    ) -> RelationshipEvolutionState | None:
        if reset_to_origin:
            await self._repository.delete(character_id, operator_id)
            return None

        ref = self._resolve_now(now)
        existing = await self._repository.get(character_id, operator_id)
        base = existing or RelationshipEvolutionState(
            character_id=character_id,
            operator_id=operator_id,
            source=SOURCE_USER_MANUAL,
            created_at=ref,
        )
        new_label = (
            base.current_relationship_label
            if current_relationship_label is None
            else current_relationship_label
        )
        new_tone = (
            base.current_tone_distance
            if current_tone_distance is None
            else current_tone_distance
        )
        new_boundary = (
            base.current_familiarity_boundary
            if current_familiarity_boundary is None
            else current_familiarity_boundary
        )
        new_living = (
            base.current_living_arrangement
            if current_living_arrangement is None
            else current_living_arrangement
        )
        new_summary = (
            base.evolution_summary
            if evolution_summary is None
            else evolution_summary
        )
        new_lock = base.manual_lock if manual_lock is None else bool(manual_lock)

        candidate = RelationshipEvolutionState(
            character_id=character_id,
            operator_id=operator_id,
            current_relationship_label=new_label,
            current_tone_distance=new_tone,
            current_familiarity_boundary=new_boundary,
            current_living_arrangement=new_living,
            evolution_summary=new_summary,
            evidence_note=base.evidence_note,
            source=SOURCE_USER_MANUAL if (
                existing is None or base.content_tuple() != (
                    new_label.strip(),
                    new_tone.strip(),
                    new_boundary.strip(),
                    new_living.strip(),
                    new_summary.strip(),
                )
            ) else base.source,
            manual_lock=new_lock,
            version=(
                existing.version + 1
                if existing is not None
                and existing.content_tuple() != (
                    new_label.strip(),
                    new_tone.strip(),
                    new_boundary.strip(),
                    new_living.strip(),
                    new_summary.strip(),
                )
                else (existing.version if existing is not None else 1)
            ),
            last_evaluated_at=base.last_evaluated_at,
            last_updated_at=ref if (
                existing is None
                or existing.content_tuple() != (
                    new_label.strip(),
                    new_tone.strip(),
                    new_boundary.strip(),
                    new_living.strip(),
                    new_summary.strip(),
                )
            ) else existing.last_updated_at,
            created_at=base.created_at or ref,
        )
        await self._repository.save(candidate)
        return candidate

    async def evaluate_for_pair(
        self,
        character_id: str,
        operator_id: str,
        *,
        force: bool = False,
        now: datetime | None = None,
    ) -> tuple[RelationshipEvolutionState | None, bool, str]:
        """Run one conservative evolution evaluation.

        Returns ``(state, updated, reason)``. Never writes to the origin seed.
        """
        if not force and not self.enabled:
            return None, False, "disabled"

        ref = self._resolve_now(now)
        existing = await self._repository.get(character_id, operator_id)
        if existing is not None and existing.manual_lock:
            return existing, False, "manual_lock"

        strength = await self._load_interaction_strength(character_id, operator_id)
        total_messages = int(
            getattr(strength, "total_user_messages", None)
            if getattr(strength, "total_user_messages", None) is not None
            else (getattr(strength, "total_messages", 0) or 0)
        )
        messages_7d = int(getattr(strength, "messages_last_7_days", 0) or 0)
        days_since_first = int(
            getattr(strength, "days_since_first_contact", None)
            if getattr(strength, "days_since_first_contact", None) is not None
            else (getattr(strength, "days_since_first_interaction", 0) or 0)
        )
        raw_band = getattr(strength, "familiarity_band", "stranger")
        if hasattr(raw_band, "value"):
            familiarity_band = str(raw_band.value)
        else:
            familiarity_band = str(raw_band or "stranger")
        min_messages = max(1, int(self._settings.relationship_evolution_min_messages))
        cooldown = timedelta(
            hours=max(1, int(self._settings.relationship_evolution_cooldown_hours)),
        )

        milestones = await self._load_memories(
            character_id, kinds=[MemoryKind.RELATIONSHIP_MILESTONE], limit=8,
        )
        if not force:
            if existing is None:
                if total_messages < min_messages and not milestones:
                    return None, False, "insufficient_history"
            else:
                if (
                    existing.last_evaluated_at is not None
                    and (ref - ensure_utc(existing.last_evaluated_at)) < cooldown
                ):
                    return existing, False, "cooldown"
                if messages_7d < min_messages:
                    return existing, False, "insufficient_new_messages"

        origin_seed_lines = await self._load_origin_seed_lines(character_id, operator_id)
        char_name, affection, trust, owner_id = await self._load_character_facts(
            character_id,
        )
        language = await self._resolve_language(owner_id or operator_id)
        reflection_lines = await self._load_reflection_lines(character_id, operator_id)
        episodic_memories = await self._load_memories(
            character_id,
            kinds=[MemoryKind.EPISODIC, MemoryKind.SEMANTIC, MemoryKind.RELATIONSHIP],
            limit=12,
            min_salience=0.65,
        )
        memory_lines = _format_safe_memories([*milestones, *episodic_memories])

        payload = RelationshipEvolutionInput(
            character_name=char_name,
            origin_seed_lines=origin_seed_lines,
            current_state=existing,
            familiarity_band=familiarity_band,
            total_messages=total_messages,
            days_since_first=days_since_first,
            affection=affection,
            trust=trust,
            reflection_lines=reflection_lines,
            memory_lines=memory_lines,
            operator_primary_language=language,
        )
        proposal = await self._judge.evaluate(payload)
        if not proposal.should_update:
            if existing is not None:
                stamped = existing.with_evaluated_at(ref)
                await self._repository.save(stamped)
                return stamped, False, "no_change"
            return None, False, "no_change"

        base_label = existing.current_relationship_label if existing else ""
        base_tone = existing.current_tone_distance if existing else ""
        base_boundary = existing.current_familiarity_boundary if existing else ""
        base_living = existing.current_living_arrangement if existing else ""
        base_summary = existing.evolution_summary if existing else ""

        updated_state = RelationshipEvolutionState(
            character_id=character_id,
            operator_id=operator_id,
            current_relationship_label=proposal.current_relationship_label or base_label,
            current_tone_distance=proposal.current_tone_distance or base_tone,
            current_familiarity_boundary=proposal.current_familiarity_boundary or base_boundary,
            current_living_arrangement=proposal.current_living_arrangement or base_living,
            evolution_summary=proposal.evolution_summary or base_summary,
            evidence_note=proposal.evidence_note or (existing.evidence_note if existing else ""),
            source=SOURCE_AUTO_DREAM,
            manual_lock=False,
            version=(existing.version + 1) if existing is not None else 1,
            last_evaluated_at=ref,
            last_updated_at=ref,
            created_at=existing.created_at if existing is not None else ref,
        )
        if updated_state.is_empty or (
            existing is not None and updated_state.content_tuple() == existing.content_tuple()
        ):
            if existing is not None:
                stamped = existing.with_evaluated_at(ref)
                await self._repository.save(stamped)
                return stamped, False, "no_change"
            return None, False, "no_change"

        await self._repository.save(updated_state)
        return updated_state, True, "updated"

    # ---- fail-soft data loaders ----------------------------------------

    def _resolve_now(self, now: datetime | None) -> datetime:
        if now is not None:
            return ensure_utc(now)
        if self._clock is not None:
            return ensure_utc(self._clock.now())
        return datetime.now(timezone.utc)

    async def _load_interaction_strength(self, character_id: str, operator_id: str):
        if self._persona_service is None:
            return None
        try:
            return await self._persona_service.get_interaction_strength(
                character_id, operator_id,
            )
        except Exception:
            _LOGGER.exception(
                "relationship evolution: interaction strength load failed (%s/%s)",
                character_id, operator_id,
            )
            return None

    async def _load_origin_seed_lines(
        self, character_id: str, operator_id: str,
    ) -> tuple[str, ...]:
        if self._seeds is None:
            return ()
        try:
            seed = await self._seeds.get(character_id, operator_id)
            return tuple(render_initial_relationship_seed_lines(seed))
        except Exception:
            _LOGGER.exception(
                "relationship evolution: origin seed load failed (%s/%s)",
                character_id, operator_id,
            )
            return ()

    async def _load_character_facts(
        self, character_id: str,
    ) -> tuple[str, int, int, str]:
        if self._characters is None:
            return "", 50, 50, ""
        try:
            character = await self._characters.get(character_id)
        except Exception:
            _LOGGER.exception(
                "relationship evolution: character load failed (%s)", character_id,
            )
            return "", 50, 50, ""
        if character is None:
            return "", 50, 50, ""
        return (
            character.name or "",
            int(getattr(character.state, "affection", 50)),
            int(getattr(character.state, "trust", 50)),
            str(getattr(character, "user_id", "") or ""),
        )

    async def _resolve_language(self, user_id: str) -> str:
        if self._profiles is None or not user_id:
            return DEFAULT_PRIMARY_LANGUAGE
        try:
            profile = await self._profiles.get_for_user(user_id)
            lang = (getattr(profile, "primary_language", "") or "").strip()
            return lang or DEFAULT_PRIMARY_LANGUAGE
        except Exception:
            return DEFAULT_PRIMARY_LANGUAGE

    async def _load_reflection_lines(
        self, character_id: str, operator_id: str,
    ) -> tuple[str, ...]:
        if self._reflections is None:
            return ()
        try:
            rows = await self._reflections.latest_for(character_id, operator_id)
        except Exception:
            _LOGGER.exception(
                "relationship evolution: reflection load failed (%s/%s)",
                character_id, operator_id,
            )
            return ()
        lines: list[str] = []
        for row in (rows or ())[:2]:
            summary = (
                getattr(row, "narrative", "")
                or getattr(row, "summary", "")
                or ""
            ).strip()
            if summary:
                period = getattr(row, "period", "") or "reflection"
                lines.append(f"[{period}] {summary[:240]}")
        return tuple(lines)

    async def _load_memories(
        self,
        character_id: str,
        *,
        kinds: list[MemoryKind],
        limit: int,
        min_salience: float = 0.0,
    ) -> list:
        if self._memories is None:
            return []
        try:
            return list(await self._memories.query(
                character_id,
                kinds=kinds,
                limit=limit,
                min_salience=min_salience,
            ))
        except Exception:
            _LOGGER.exception(
                "relationship evolution: memory load failed (%s)", character_id,
            )
            return []


def _format_safe_memories(items: list) -> tuple[str, ...]:
    """Sanitize memories for frontier LLM input (never emit raw NSFW text)."""
    seen: set[str] = set()
    lines: list[str] = []
    for item in items:
        item_id = getattr(item, "id", "") or ""
        if item_id and item_id in seen:
            continue
        if item_id:
            seen.add(item_id)
        content_mode = getattr(item, "content_mode", MessageContentMode.NORMAL)
        tags = tuple(str(t).lower() for t in (getattr(item, "tags", ()) or ()))
        is_nsfw_flagged = (
            content_mode == MessageContentMode.NSFW
            or str(content_mode) == "nsfw"
            or "nsfw" in tags
            or "explicit" in tags
        )
        if is_nsfw_flagged:
            text = (getattr(item, "safe_summary", "") or "").strip()
            if not text:
                continue
        else:
            text = (getattr(item, "content", "") or "").strip()
        if not text:
            continue
        sal = float(getattr(item, "salience", 0.0) or 0.0)
        lines.append(f"[sal={sal:.2f}] {text[:220]}")
        if len(lines) >= 16:
            break
    return tuple(lines)
