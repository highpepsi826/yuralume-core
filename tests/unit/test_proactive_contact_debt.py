"""PF-16 §13.3 — the contact-debt calculation.

The debt turns "the player asked for contact and has not received it" into
a computable fact, so the judge's semantic hold can be downgraded to advice
without letting a character disappear. These tests pin the threshold map,
the ``auto`` derivation, and the four conditions that must all hold.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from kokoro_link.application.services.proactive_contact_debt import (
    DEBT_THRESHOLD_HOURS,
    debt_threshold_hours,
    evaluate_contact_debt,
    normalise_pursuit_strength,
    resolve_pursuit_strength,
)
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState


_NOW = datetime(2026, 5, 21, 12, 0, tzinfo=timezone.utc)


def _character(**overrides) -> Character:
    kwargs = dict(
        name="Mio",
        summary="咖啡店打工的大學生",
        personality=["溫柔"],
        interests=[],
        speaking_style="自然",
        boundaries=[],
        state=CharacterState(
            emotion="平靜",
            affection=60,
            fatigue=20,
            trust=60,
            energy=80,
            last_active_at=_NOW - timedelta(hours=1),
        ),
        proactive_daily_limit=3,
    )
    kwargs.update(overrides)
    return Character.create(**kwargs)


def _evaluate(character: Character, **overrides):
    kwargs = dict(
        character=character,
        sent_today=0,
        now=_NOW,
        last_contact_at=_NOW - timedelta(hours=25),
        in_quiet_hours=False,
        player_has_spoken=True,
    )
    kwargs.update(overrides)
    return evaluate_contact_debt(**kwargs)


def test_auto_derives_from_the_existing_pace_preference() -> None:
    assert resolve_pursuit_strength(
        _character(operator_pace_preference="more_quiet"),
    ) == "gentle"
    assert resolve_pursuit_strength(
        _character(operator_pace_preference="more_active"),
    ) == "intense"
    assert resolve_pursuit_strength(_character()) == "standard"


def test_an_explicit_strength_wins_over_the_pace_hint() -> None:
    assert resolve_pursuit_strength(
        _character(
            operator_pace_preference="more_quiet",
            proactive_pursuit_strength="intense",
        ),
    ) == "intense"


def test_unknown_values_collapse_to_auto_then_standard() -> None:
    assert normalise_pursuit_strength("sometimes") == "auto"
    assert resolve_pursuit_strength(
        _character(proactive_pursuit_strength="sometimes"),
    ) == "standard"


def test_thresholds_are_the_descent_speed_of_each_strength() -> None:
    assert debt_threshold_hours("gentle") == 24.0
    assert debt_threshold_hours("standard") == 12.0
    assert debt_threshold_hours("intense") == 6.0
    assert set(DEBT_THRESHOLD_HOURS) == {"gentle", "standard", "intense"}


def test_no_debt_before_the_player_has_ever_spoken() -> None:
    debt = _evaluate(_character(), player_has_spoken=False)
    assert debt.due is False


def test_no_debt_while_the_player_is_in_quiet_hours() -> None:
    debt = _evaluate(_character(), in_quiet_hours=True)
    assert debt.due is False


def test_no_debt_when_the_daily_quota_is_spent() -> None:
    debt = _evaluate(_character(proactive_daily_limit=2), sent_today=2)
    assert debt.due is False


def test_debt_becomes_due_at_the_standard_threshold() -> None:
    just_before = _evaluate(
        _character(), last_contact_at=_NOW - timedelta(hours=11),
    )
    at_the_line = _evaluate(
        _character(), last_contact_at=_NOW - timedelta(hours=12),
    )
    assert just_before.due is False
    assert at_the_line.due is True
    assert at_the_line.hours_since_last_contact == 12.0


def test_gentle_tolerates_longer_silence() -> None:
    gentle = _character(proactive_pursuit_strength="gentle")
    assert _evaluate(gentle, last_contact_at=_NOW - timedelta(hours=18)).due is False
    assert _evaluate(gentle, last_contact_at=_NOW - timedelta(hours=24)).due is True


def test_intense_reaches_out_sooner() -> None:
    intense = _character(proactive_pursuit_strength="intense")
    assert _evaluate(intense, last_contact_at=_NOW - timedelta(hours=5)).due is False
    assert _evaluate(intense, last_contact_at=_NOW - timedelta(hours=6)).due is True


def test_max_silence_floors_a_shorter_pursuit_threshold() -> None:
    """The player's maximum silence is a promise; ``intense`` must not
    break it by reaching out earlier."""
    promised = _character(
        proactive_pursuit_strength="intense",
        proactive_max_silence_hours=12,
    )
    assert _evaluate(
        promised, last_contact_at=_NOW - timedelta(hours=8),
    ).due is False
    assert _evaluate(
        promised, last_contact_at=_NOW - timedelta(hours=12),
    ).due is True


def test_a_long_max_silence_also_stretches_a_short_tier() -> None:
    patient = _character(
        proactive_pursuit_strength="gentle",
        proactive_max_silence_hours=48,
    )
    debt = _evaluate(patient, last_contact_at=_NOW - timedelta(hours=30))
    assert debt.threshold_hours == 48.0
    assert debt.due is False


def test_never_sent_anchors_on_the_character_creation_instant() -> None:
    character = replace(
        _character(),
        created_at=_NOW - timedelta(hours=30),
    )
    debt = _evaluate(character, last_contact_at=None)
    assert debt.hours_since_last_contact == 30.0
    assert debt.due is True


def test_missing_anchor_is_not_treated_as_immediate_debt() -> None:
    character = replace(_character(), created_at=None)
    debt = _evaluate(character, last_contact_at=None)
    assert debt.hours_since_last_contact is None
    assert debt.due is False
