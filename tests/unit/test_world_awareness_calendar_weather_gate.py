"""Unit tests for I-36: world_awareness_enabled gating calendar & weather.

Verifies that ChatService._describe_calendar and _describe_weather mirror
_load_world_event_context / _load_world_event_recall by returning "" and
skipping the schedule service when character.world_awareness_enabled is False,
while preserving normal pass-through behavior when enabled.
"""

from __future__ import annotations

from datetime import date

import pytest

from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.operator_profile import OperatorProfile
from kokoro_link.domain.value_objects.character_state import CharacterState

_TODAY = date(2026, 12, 12)


def _character(*, world_awareness: bool) -> Character:
    return Character.create(
        name="Mio",
        summary="",
        personality=[],
        interests=[],
        speaking_style="",
        boundaries=[],
        state=CharacterState(
            emotion="neutral", affection=50, fatigue=0, trust=50, energy=100,
        ),
        world_awareness_enabled=world_awareness,
    )


class _StubScheduleService:
    def __init__(self) -> None:
        self.calendar_calls: list[tuple[date, OperatorProfile | None]] = []
        self.weather_calls: list[tuple[date, OperatorProfile | None]] = []

    def describe_calendar(
        self, today_local: date, *, operator: OperatorProfile | None = None,
    ) -> str:
        self.calendar_calls.append((today_local, operator))
        return "2026-12-12 星期六｜香港公眾假期參考"

    async def describe_weather(
        self, today_local: date, *, operator: OperatorProfile | None = None,
    ) -> str:
        self.weather_calls.append((today_local, operator))
        return "香港多雲 20°C"


def _service(schedule_service: _StubScheduleService) -> ChatService:
    service = ChatService.__new__(ChatService)
    service._schedule_service = schedule_service  # noqa: SLF001
    return service


def test_describe_calendar_gated_on_world_awareness() -> None:
    schedule = _StubScheduleService()
    service = _service(schedule)
    operator = OperatorProfile(id="op-1", display_name="Op", country_code="HK")

    off = service._describe_calendar(  # noqa: SLF001
        _TODAY, character=_character(world_awareness=False), operator=operator,
    )
    assert off == ""
    assert schedule.calendar_calls == []

    on = service._describe_calendar(  # noqa: SLF001
        _TODAY, character=_character(world_awareness=True), operator=operator,
    )
    assert "星期六" in on
    assert schedule.calendar_calls == [(_TODAY, operator)]


@pytest.mark.asyncio
async def test_describe_weather_gated_on_world_awareness() -> None:
    schedule = _StubScheduleService()
    service = _service(schedule)
    operator = OperatorProfile(
        id="op-1", display_name="Op", latitude=22.3, longitude=114.1,
    )

    off = await service._describe_weather(  # noqa: SLF001
        _TODAY, character=_character(world_awareness=False), operator=operator,
    )
    assert off == ""
    assert schedule.weather_calls == []

    on = await service._describe_weather(  # noqa: SLF001
        _TODAY, character=_character(world_awareness=True), operator=operator,
    )
    assert "多雲" in on
    assert schedule.weather_calls == [(_TODAY, operator)]
