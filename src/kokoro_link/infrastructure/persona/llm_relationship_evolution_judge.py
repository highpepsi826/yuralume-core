"""LLM-backed judge for evolving current relationship state (I-44)."""

from __future__ import annotations

import logging

from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.contracts.active_llm import ActiveLLMProviderPort
from kokoro_link.contracts.llm import ChatModelPort
from kokoro_link.contracts.relationship_evolution import (
    RelationshipEvolutionInput,
    RelationshipEvolutionJudgePort,
    RelationshipEvolutionProposal,
)
from kokoro_link.infrastructure.prompts import get_default_loader
from kokoro_link.llm_output import extract_object_outcome, log_parse_outcome

_LOGGER = logging.getLogger(__name__)


class NullRelationshipEvolutionJudge(RelationshipEvolutionJudgePort):
    """No-op judge for tests / disabled wiring."""

    async def evaluate(
        self, payload: RelationshipEvolutionInput,
    ) -> RelationshipEvolutionProposal:
        _ = payload
        return RelationshipEvolutionProposal(should_update=False)


class LLMRelationshipEvolutionJudge(RelationshipEvolutionJudgePort):
    def __init__(
        self,
        model: ChatModelPort | None = None,
        *,
        provider: ActiveLLMProviderPort | None = None,
        feature_key: str | None = None,
    ) -> None:
        self._resolver = ModelResolver(
            provider=provider, model=model, feature_key=feature_key,
        )

    async def evaluate(
        self, payload: RelationshipEvolutionInput,
    ) -> RelationshipEvolutionProposal:
        if not payload.reflection_lines and not payload.memory_lines:
            return RelationshipEvolutionProposal(should_update=False)
        try:
            if await self._resolver.is_fake():
                return RelationshipEvolutionProposal(should_update=False)
            prompt = _build_prompt(payload)
            raw = await self._resolver.generate(prompt)
            return _parse_proposal(raw)
        except Exception:
            _LOGGER.exception(
                "relationship evolution judge call failed character=%s",
                payload.character_name,
            )
            return RelationshipEvolutionProposal(should_update=False)


def _build_prompt(payload: RelationshipEvolutionInput) -> str:
    origin_block = "\n".join(payload.origin_seed_lines) or "（未設定）"
    current = payload.current_state
    if current is None or current.is_empty:
        current_block = "（尚無演進現況）"
    else:
        parts = [
            f"- 關係：{current.current_relationship_label or '（未填）'}",
            f"- 語氣距離：{current.current_tone_distance or '（未填）'}",
            f"- 熟悉度邊界：{current.current_familiarity_boundary or '（未填）'}",
            f"- 居住安排：{current.current_living_arrangement or '（未填）'}",
            f"- 演進脈絡：{current.evolution_summary or '（未填）'}",
        ]
        current_block = "\n".join(parts)
    reflection_block = "\n".join(f"- {line}" for line in payload.reflection_lines) or "（無）"
    memory_block = "\n".join(f"- {line}" for line in payload.memory_lines) or "（無）"
    return get_default_loader().render(
        "persona/relationship_evolution",
        character_name=payload.character_name or "角色",
        operator_primary_language=payload.operator_primary_language or "zh-TW",
        familiarity_band=payload.familiarity_band or "stranger",
        total_messages=str(payload.total_messages),
        days_since_first=str(payload.days_since_first),
        affection=str(payload.affection),
        trust=str(payload.trust),
        origin_seed_block=origin_block,
        current_state_block=current_block,
        reflection_block=reflection_block,
        memory_block=memory_block,
    )


def _clean_optional(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _parse_proposal(raw: str) -> RelationshipEvolutionProposal:
    outcome = extract_object_outcome(raw)
    log_parse_outcome(
        _LOGGER, outcome, site="persona.llm_relationship_evolution_judge",
    )
    data = outcome.value
    if not isinstance(data, dict):
        return RelationshipEvolutionProposal(should_update=False)
    should_update = bool(data.get("should_update", False))
    if not should_update:
        return RelationshipEvolutionProposal(should_update=False)
    evidence_note = (
        data.get("evidence_note", "").strip()
        if isinstance(data.get("evidence_note"), str)
        else ""
    )
    return RelationshipEvolutionProposal(
        should_update=True,
        current_relationship_label=_clean_optional(
            data.get("current_relationship_label")
        ),
        current_tone_distance=_clean_optional(data.get("current_tone_distance")),
        current_familiarity_boundary=_clean_optional(
            data.get("current_familiarity_boundary")
        ),
        current_living_arrangement=_clean_optional(
            data.get("current_living_arrangement")
        ),
        evolution_summary=_clean_optional(data.get("evolution_summary")),
        evidence_note=evidence_note,
    )
