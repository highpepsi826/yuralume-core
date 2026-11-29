"""Tests for self-silencing intent expiry and reviewer self_silencing parsing."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from kokoro_link.application.services.current_intent_reconciler import (
    CurrentIntentReconciler,
    _AUTO_REVIEW_MIN_AGE,
)
from kokoro_link.contracts.current_intent_reviewer import CurrentIntentReview
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_schedules import (
    InMemoryScheduleRepository,
)
from kokoro_link.infrastructure.state.llm_current_intent_reviewer import _parse


UTC = timezone.utc
NOW = datetime(2026, 8, 17, 12, 0, tzinfo=UTC)


class _Clock:
    def __init__(self, now: datetime) -> None:
        self.value = now

    def now(self) -> datetime:
        return self.value


class _StaticReviewer:
    def __init__(self, result: CurrentIntentReview) -> None:
        self._result = result
        self.calls: int = 0
        self.last_recent_dialogue: str = ""

    async def review(self, *, recent_dialogue: str = "", **_kwargs) -> CurrentIntentReview:
        self.calls += 1
        self.last_recent_dialogue = recent_dialogue
        return self._result


def _character(*, state: CharacterState) -> Character:
    return Character.create(
        name="Mio",
        summary="",
        personality=[],
        interests=[],
        speaking_style="",
        boundaries=[],
        state=state,
    )


def _make_reconciler(reviewer, characters, schedules, *, clock=None):
    return CurrentIntentReconciler(
        character_repository=characters,
        schedule_repository=schedules,
        reviewer=reviewer,
        clock=clock or _Clock(NOW),
    )


async def _set_reviewing(characters, char, state):
    """Mark the character's intent as reviewing so _run_review proceeds."""
    return await characters.update_current_intent_if_unchanged(
        char.id,
        expected_intent=state.current_intent,
        expected_updated_at=state.current_intent_updated_at,
        expected_reviewed_at=None,
        expected_candidate_at=None,
        expected_candidate_key="",
        current_intent=state.current_intent,
        updated_at=state.current_intent_updated_at,
        checked_at=state.current_intent_checked_at,
        reviewed_at=None,
        status="reviewing",
        source=state.current_intent_source or "post_turn",
        candidate_at=None,
        candidate_key="",
    )


# ---------------------------------------------------------------------------
# Parser tests
# ---------------------------------------------------------------------------

def test_parse_self_silencing_yes():
    raw = "判定：keep\n新意圖：\n原因：not relevant\n自我封口：是"
    result = _parse(raw)
    assert result is not None
    assert result.self_silencing is True


def test_parse_self_silencing_no():
    raw = "判定：keep\n新意圖：\n原因：still valid\n自我封口：否"
    result = _parse(raw)
    assert result is not None
    assert result.self_silencing is False


def test_parse_self_silencing_missing_defaults_false():
    raw = "判定：keep\n新意圖：\n原因：old format output"
    result = _parse(raw)
    assert result is not None
    assert result.self_silencing is False


# ---------------------------------------------------------------------------
# Reconciler self-silencing expiry tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_self_silencing_plus_old_intent_clears():
    """Age >= 6h + keep + self_silencing=True → expired/clear."""
    old_enough = NOW - _AUTO_REVIEW_MIN_AGE - timedelta(minutes=1)
    state = CharacterState(
        emotion="neutral",
        affection=50,
        fatigue=0,
        trust=50,
        energy=100,
        current_intent="等她先開口吧",
        current_intent_updated_at=old_enough,
        current_intent_status="needs_review",
        current_intent_source="post_turn",
        current_intent_candidate_at=None,
        current_intent_candidate_key="",
        current_intent_reviewed_at=None,
        current_intent_checked_at=old_enough,
    )
    char = _character(state=state)
    characters = InMemoryCharacterRepository()
    await characters.save(char)
    schedules = InMemoryScheduleRepository()

    reviewer = _StaticReviewer(
        CurrentIntentReview(action="keep", self_silencing=True)
    )
    reconciler = _make_reconciler(reviewer, characters, schedules, clock=_Clock(NOW))

    await _set_reviewing(characters, char, state)
    await reconciler._run_review(
        character_id=char.id,
        expected_intent="等她先開口吧",
        expected_updated_at=old_enough,
        reviewed_at=NOW,
        schedule_summary="（沒有可用行程）",
    )

    updated = await characters.get(char.id)
    assert updated is not None
    assert updated.state.current_intent is None
    assert updated.state.current_intent_status == "expired"


@pytest.mark.asyncio
async def test_self_silencing_young_intent_keeps():
    """Age < 6h + keep + self_silencing=True → keep (too young to expire)."""
    young = NOW - timedelta(hours=3)
    state = CharacterState(
        emotion="neutral",
        affection=50,
        fatigue=0,
        trust=50,
        energy=100,
        current_intent="等她先開口吧",
        current_intent_updated_at=young,
        current_intent_status="needs_review",
        current_intent_source="post_turn",
        current_intent_candidate_at=None,
        current_intent_candidate_key="",
        current_intent_reviewed_at=None,
        current_intent_checked_at=young,
    )
    char = _character(state=state)
    characters = InMemoryCharacterRepository()
    await characters.save(char)
    schedules = InMemoryScheduleRepository()

    reviewer = _StaticReviewer(
        CurrentIntentReview(action="keep", self_silencing=True)
    )
    reconciler = _make_reconciler(reviewer, characters, schedules, clock=_Clock(NOW))

    await _set_reviewing(characters, char, state)
    await reconciler._run_review(
        character_id=char.id,
        expected_intent="等她先開口吧",
        expected_updated_at=young,
        reviewed_at=NOW,
        schedule_summary="（沒有可用行程）",
    )

    updated = await characters.get(char.id)
    assert updated is not None
    assert updated.state.current_intent == "等她先開口吧"
    assert updated.state.current_intent_status == "valid"


@pytest.mark.asyncio
async def test_old_non_silencing_intent_keeps():
    """Age >= 6h + keep + self_silencing=False → keep."""
    old = NOW - _AUTO_REVIEW_MIN_AGE - timedelta(minutes=1)
    state = CharacterState(
        emotion="neutral",
        affection=50,
        fatigue=0,
        trust=50,
        energy=100,
        current_intent="想找機會問問她最近怎麼樣",
        current_intent_updated_at=old,
        current_intent_status="needs_review",
        current_intent_source="post_turn",
        current_intent_candidate_at=None,
        current_intent_candidate_key="",
        current_intent_reviewed_at=None,
        current_intent_checked_at=old,
    )
    char = _character(state=state)
    characters = InMemoryCharacterRepository()
    await characters.save(char)
    schedules = InMemoryScheduleRepository()

    reviewer = _StaticReviewer(
        CurrentIntentReview(action="keep", self_silencing=False)
    )
    reconciler = _make_reconciler(reviewer, characters, schedules, clock=_Clock(NOW))

    await _set_reviewing(characters, char, state)
    await reconciler._run_review(
        character_id=char.id,
        expected_intent="想找機會問問她最近怎麼樣",
        expected_updated_at=old,
        reviewed_at=NOW,
        schedule_summary="（沒有可用行程）",
    )

    updated = await characters.get(char.id)
    assert updated is not None
    assert updated.state.current_intent == "想找機會問問她最近怎麼樣"
    assert updated.state.current_intent_status == "valid"


@pytest.mark.asyncio
async def test_no_conversation_repository_passes_empty_dialogue():
    """When conversation_repository=None, recent_dialogue="" and no crash."""
    old = NOW - _AUTO_REVIEW_MIN_AGE - timedelta(minutes=1)
    state = CharacterState(
        emotion="neutral",
        affection=50,
        fatigue=0,
        trust=50,
        energy=100,
        current_intent="等她先開口吧",
        current_intent_updated_at=old,
        current_intent_status="needs_review",
        current_intent_source="post_turn",
        current_intent_candidate_at=None,
        current_intent_candidate_key="",
        current_intent_reviewed_at=None,
        current_intent_checked_at=old,
    )
    char = _character(state=state)
    characters = InMemoryCharacterRepository()
    await characters.save(char)
    schedules = InMemoryScheduleRepository()

    reviewer = _StaticReviewer(CurrentIntentReview(action="keep", self_silencing=False))
    # conversation_repository not passed → defaults to None
    reconciler = CurrentIntentReconciler(
        character_repository=characters,
        schedule_repository=schedules,
        reviewer=reviewer,
        clock=_Clock(NOW),
    )

    await _set_reviewing(characters, char, state)
    await reconciler._run_review(
        character_id=char.id,
        expected_intent="等她先開口吧",
        expected_updated_at=old,
        reviewed_at=NOW,
        schedule_summary="（沒有可用行程）",
    )
    assert reviewer.calls == 1
    assert reviewer.last_recent_dialogue == ""
