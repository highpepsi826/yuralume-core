"""Portable character cards carry the PF-16 conflict posture."""

from __future__ import annotations

from kokoro_link.application.dto.character_card import CharacterCardProfile
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.value_objects.character_state import CharacterState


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
        ),
        conflict_response_style="assertive",
    )
    kwargs.update(overrides)
    return Character.create(**kwargs)


def test_card_profile_carries_the_conflict_response_style() -> None:
    profile = CharacterCardProfile.from_domain(
        _character(), arc_template_ref=None,
    )
    assert profile.conflict_response_style == "assertive"


def test_card_import_request_carries_the_conflict_response_style() -> None:
    profile = CharacterCardProfile.from_domain(
        _character(), arc_template_ref=None,
    )
    request = profile.to_create_request(
        image_urls=[], arc_template_id=None,
    )
    assert request.conflict_response_style == "assertive"


def test_old_cards_without_the_field_default_to_auto() -> None:
    profile = CharacterCardProfile(name="Mio")
    assert profile.conflict_response_style == "auto"
