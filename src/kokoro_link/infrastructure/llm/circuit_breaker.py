"""In-memory per-process circuit breaker for LLM and image providers (I-07).

Uses ``time.monotonic()`` exclusively so cooldown windows never jump on
wall-clock / NTP adjustments. Never stores prompts, keys, or user content.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable


@dataclass(slots=True)
class _BreakerState:
    consecutive_failures: int = 0
    open_until: float = 0.0
    last_reason: str = ""
    total_trips: int = 0


class ProviderCircuitBreaker:
    """Short-lived failure tracker with half-open probe recovery."""

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._states: dict[str, _BreakerState] = {}

    @staticmethod
    def key(kind: str, provider_id: str, model_id: str | None = None) -> str:
        return f"{kind}:{provider_id}:{model_id or ''}"

    def is_open(self, key: str) -> bool:
        state = self._states.get(key)
        if state is None or state.open_until <= 0.0:
            return False
        if self._clock() >= state.open_until:
            # Cooldown elapsed -> half-open: allow one probe through.
            return False
        return True

    def record_success(self, key: str) -> None:
        state = self._states.get(key)
        if state is None:
            return
        state.consecutive_failures = 0
        state.open_until = 0.0
        state.last_reason = ""

    def record_failure(
        self,
        key: str,
        *,
        threshold: int = 2,
        cooldown_seconds: float = 60.0,
        reason: str = "",
    ) -> bool:
        """Record one retryable failure. Returns ``True`` if breaker tripped open."""
        now = self._clock()
        state = self._states.get(key)
        if state is None:
            state = _BreakerState()
            self._states[key] = state
        was_open_or_half_open = state.open_until > 0.0
        state.consecutive_failures += 1
        state.last_reason = reason[:64]
        eff_threshold = max(1, int(threshold))
        eff_cooldown = max(1.0, float(cooldown_seconds))
        if was_open_or_half_open or state.consecutive_failures >= eff_threshold:
            state.open_until = now + eff_cooldown
            state.total_trips += 1
            return True
        return False

    def snapshot(self) -> list[dict[str, object]]:
        """Non-sensitive view of currently tracked or open breakers."""
        now = self._clock()
        rows: list[dict[str, object]] = []
        for k, st in sorted(self._states.items()):
            remaining = max(0.0, st.open_until - now) if st.open_until > 0.0 else 0.0
            status = "open" if remaining > 0.0 else ("half_open" if st.open_until > 0.0 else "closed")
            if status == "closed" and st.consecutive_failures == 0 and st.total_trips == 0:
                continue
            rows.append({
                "key": k,
                "status": status,
                "consecutive_failures": st.consecutive_failures,
                "cooldown_remaining_seconds": round(remaining, 1),
                "last_reason": st.last_reason,
                "total_trips": st.total_trips,
            })
        return rows
