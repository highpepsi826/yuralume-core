"""Unit tests for Phase 3 chat coherence fixes (Fix 3A / 3B / 3C — PF-27)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from kokoro_link.application.services.chat_service import (
    _MEMORY_PROMPT_TOP_K,
    _reply_quality_risk_score,
)
from kokoro_link.contracts.memory import ScoredMemory
from kokoro_link.contracts.register_profile import RegisterProfile
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.domain.value_objects.presence_frame import PresenceFrame
from kokoro_link.infrastructure.memory.ranker import rank_hybrid
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _render_response_format_instruction,
)


# ---------------------------------------------------------------------------
# Fix 3A: Stage first-person "我" rule; messaging untouched
# ---------------------------------------------------------------------------


def test_response_format_instruction_requires_first_person_on_stage_only() -> None:
    stage_text = _render_response_format_instruction(PresenceFrame.web_stage())
    assert "第一人稱「我」" in stage_text
    assert "絕不要用角色本名或「他／她」等第三人稱自稱" in stage_text

    external_stage = _render_response_format_instruction(
        PresenceFrame.external_stage(platform="telegram"),
    )
    assert "第一人稱「我」" in external_stage

    messaging_text = _render_response_format_instruction(
        PresenceFrame.messaging(platform="telegram"),
    )
    assert "第一人稱「我」" not in messaging_text
    assert "不要寫動作、表情、場景旁白" in messaging_text


# ---------------------------------------------------------------------------
# Fix 3B: novelty_gate prompt exemption & warm non-conflict risk scaling
# ---------------------------------------------------------------------------


def test_novelty_gate_prompt_exempts_direct_questions_and_intimacy() -> None:
    gate_path = (
        Path(__file__).resolve().parents[2]
        / "src"
        / "kokoro_link"
        / "data"
        / "prompts"
        / "novelty_gate"
        / "gate.txt"
    )
    text = gate_path.read_text(encoding="utf-8")
    assert "直接問句與親密情感延續豁免" in text
    assert "不得要求角色迴避當前問題或強行轉去無關家務／日常話題" in text


def test_reply_quality_risk_score_scales_warm_non_conflict_emotional_intensity() -> None:
    warm_intimate = RegisterProfile(
        axes={"emotional_intensity": 0.85, "seriousness": 0.3, "help_seeking": 0.1},
        confidence=1.0,
        vulnerable_disclosure=False,
        relationship_mode="warm",
    )
    score_warm = _reply_quality_risk_score(
        register_profile=warm_intimate,
        diversity_evidence=None,
        similarity_threshold=0.85,
    )
    # 0.85 * 1.0 * 0.70 = 0.595 < 0.65 default threshold
    assert score_warm == pytest.approx(0.595)
    assert score_warm < 0.65

    conflict = RegisterProfile(
        axes={"emotional_intensity": 0.85, "seriousness": 0.3, "help_seeking": 0.1},
        confidence=1.0,
        vulnerable_disclosure=False,
        relationship_mode="affectionate_conflict",
    )
    score_conflict = _reply_quality_risk_score(
        register_profile=conflict,
        diversity_evidence=None,
        similarity_threshold=0.85,
    )
    assert score_conflict == pytest.approx(0.85)


# ---------------------------------------------------------------------------
# Fix 3C: 8 + 2 memory slots preserving semantic winners + 24h high salience
# ---------------------------------------------------------------------------


def _memory(
    mem_id: str,
    *,
    salience: float,
    created_at: datetime,
    access_count: int = 0,
) -> MemoryItem:
    return MemoryItem(
        id=mem_id,
        character_id="char-1",
        conversation_id="conv-1",
        content=f"memory {mem_id}",
        salience=salience,
        kind=MemoryKind.EPISODIC,
        created_at=created_at,
        access_count=access_count,
    )


def test_memory_prompt_top_k_is_ten() -> None:
    assert _MEMORY_PROMPT_TOP_K == 10


def test_rank_hybrid_keeps_eight_semantic_winners_and_reserves_two_recent_slots() -> None:
    now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    old_time = now - timedelta(days=90)
    candidates: list[ScoredMemory] = [
        ScoredMemory(
            item=_memory(f"old-{i}", salience=0.9, created_at=old_time, access_count=20),
            similarity=0.95 - i * 0.01,
        )
        for i in range(10)
    ]
    recent_high_1 = _memory("recent-1", salience=0.78, created_at=now - timedelta(hours=2))
    recent_high_2 = _memory("recent-2", salience=0.85, created_at=now - timedelta(hours=5))
    recent_low = _memory("recent-low", salience=0.40, created_at=now - timedelta(hours=1))
    candidates.extend([
        ScoredMemory(item=recent_high_1, similarity=0.05),
        ScoredMemory(item=recent_high_2, similarity=0.05),
        ScoredMemory(item=recent_low, similarity=0.05),
    ])

    picked = rank_hybrid(
        candidates,
        top_k=10,
        now=now,
        reserved_recent_slots=2,
        recent_window_hours=24.0,
        recent_min_salience=0.70,
    )
    picked_ids = [item.id for item in picked]
    assert len(picked_ids) == 10
    # First 8 semantic winners remain untouched
    assert picked_ids[:8] == [f"old-{i}" for i in range(8)]
    # Reserved 2 slots capture both recent high-salience items, not recent-low
    assert picked_ids[8:] == ["recent-1", "recent-2"]


def test_rank_hybrid_backfills_when_no_recent_high_salience_memories() -> None:
    now = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    old_time = now - timedelta(days=90)
    candidates = [
        ScoredMemory(
            item=_memory(f"old-{i}", salience=0.9, created_at=old_time, access_count=10),
            similarity=0.95 - i * 0.01,
        )
        for i in range(10)
    ]
    picked = rank_hybrid(
        candidates,
        top_k=10,
        now=now,
        reserved_recent_slots=2,
        recent_window_hours=24.0,
        recent_min_salience=0.70,
    )
    assert [item.id for item in picked] == [f"old-{i}" for i in range(10)]
