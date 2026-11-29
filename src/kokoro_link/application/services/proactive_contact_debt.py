"""Contact debt — the player's cadence decision outranks the judge's veto.

PF-16 §13.3 / §14. The proactive intention judge used to hold the last
word on whether a character may reach out: one "對方說過不要聯絡" verdict
could skip every tick forever, no matter how high the player had set the
cadence or how long it had been. The player's switch, daily quota and
cooldown were mechanical, but the semantic layer could still say no.

This module turns "the player asked for contact and has not received it"
into a computable quantity instead of trusting the model's restraint:

- The player must have started interacting (the pre-message window has
  its own TR2-A budget and is not a cadence the player chose).
- There must be quota left today.
- The cooldown must have passed (the dispatcher's gate already checked
  it; passing ``in_quiet_hours`` here keeps the two layers consistent).
- The last **actual** proactive send must be older than the threshold
  derived from the character's pursuit strength.

A due debt does not send anything by itself. It only means the judge may
no longer veto for a non-safety reason; the decider still chooses the
moment, the angle, and whether there is anything worth saying.

The module is pure: no I/O, no clock, no repository. The dispatcher owns
the facts and the prompt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from kokoro_link.domain.entities.character import Character

#: Hours since the last actual send before the debt is due, by resolved
#: pursuit strength. Owner decision 2026-11-29: a full day of silence is
#: already the point where a player considers leaving, so ``standard``
#: reaches out at 12h rather than 24h, and every tier moved down by the
#: same factor. These are "how long the character is willing to stay
#: quiet on its own", not a legal limit: the decider still writes the
#: message, and the safety red lines still veto.
DEBT_THRESHOLD_HOURS: dict[str, float] = {
    "gentle": 24.0,
    "standard": 12.0,
    "intense": 6.0,
}

_PURSUIT_VALUES = frozenset({"auto", "gentle", "standard", "intense"})

#: ``operator_pace_preference`` is the existing identity knob (HUMANIZATION
#: §3.6). It is not a proactive setting, but it is the closest thing a
#: character card already carries, so ``auto`` uses it as the card's
#: suggestion. An explicit ``proactive_pursuit_strength`` always wins.
_PACE_TO_STRENGTH: dict[str, str] = {
    "more_quiet": "gentle",
    "balanced": "standard",
    "more_active": "intense",
}


@dataclass(frozen=True, slots=True)
class ContactDebt:
    """One tick's debt evaluation, pre-rendered for the judge."""

    due: bool
    strength: str
    threshold_hours: float
    hours_since_last_contact: float | None
    remaining_today: int


def normalise_pursuit_strength(value: object) -> str:
    """Coerce a stored value to ``auto|gentle|standard|intense``."""
    if not isinstance(value, str):
        return "auto"
    cleaned = value.strip().lower()
    return cleaned if cleaned in _PURSUIT_VALUES else "auto"


def resolve_pursuit_strength(character: Character) -> str:
    """The effective strength: explicit setting, else the card's pace hint."""
    raw = getattr(character, "proactive_pursuit_strength", "auto")
    cleaned = normalise_pursuit_strength(raw)
    if cleaned != "auto":
        return cleaned
    pace = (character.operator_pace_preference or "").strip().lower()
    return _PACE_TO_STRENGTH.get(pace, "standard")


def debt_threshold_hours(strength: str) -> float:
    return DEBT_THRESHOLD_HOURS.get(
        normalise_pursuit_strength(strength),
        DEBT_THRESHOLD_HOURS["standard"],
    )


def effective_threshold_hours(character: Character) -> float:
    """The debt threshold, floored by the player's maximum silence.

    Owner decision 2026-11-29: the player's ``proactive_max_silence_hours``
    is a promise that the character may stay quiet that long. A shorter
    pursuit threshold must not turn it into a broken promise, so the
    larger of the two wins — ``intense`` (6h) with a 12h maximum silence
    still waits 12h.
    """
    strength = resolve_pursuit_strength(character)
    max_silence = float(
        getattr(character, "proactive_max_silence_hours", 6) or 6,
    )
    return max(debt_threshold_hours(strength), max_silence)


def evaluate_contact_debt(
    *,
    character: Character,
    sent_today: int,
    now: datetime,
    last_contact_at: datetime | None,
    in_quiet_hours: bool,
    player_has_spoken: bool,
) -> ContactDebt:
    """Whether the character is owed a chance to reach out.

    ``last_contact_at`` is the last SENT proactive attempt, not any
    attempt: gate-blocked ticks are not contact, and the anchor is meant
    to answer "how long has the player actually heard from this
    character?".

    A character that has never sent anything anchors on its own creation
    instant. Before the player's first message the pre-message budget
    governs instead, so ``player_has_spoken=False`` is never a debt.
    """
    strength = resolve_pursuit_strength(character)
    threshold = effective_threshold_hours(character)
    remaining = max(0, character.proactive_daily_limit - sent_today)
    if not player_has_spoken or in_quiet_hours or remaining <= 0:
        return ContactDebt(
            due=False,
            strength=strength,
            threshold_hours=threshold,
            hours_since_last_contact=None,
            remaining_today=remaining,
        )
    anchor = last_contact_at or character.created_at
    hours = None
    if anchor is not None:
        hours = max(0.0, (now - anchor).total_seconds() / 3600.0)
    return ContactDebt(
        due=hours is not None and hours >= threshold,
        strength=strength,
        threshold_hours=threshold,
        hours_since_last_contact=hours,
        remaining_today=remaining,
    )
