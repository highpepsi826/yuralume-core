"""Cross-process single-slot execution gate for local NSFW models (I-47 Phase 5B).

Prevents ``app``, ``connector``, and ``worker`` from hammering a single-slot
local GPU model concurrently, while guaranteeing foreground chat turns jump ahead
of background safe-summary and post-turn jobs.

Uses short-transaction lease rows in ``runtime_settings`` (never holds a DB
session or session-level advisory lock across a slow LLM call). Falls back to
an in-process ``asyncio.Lock`` when no ``runtime_settings_repository`` is wired
(unit tests / isolated runners).
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncIterator
from uuid import uuid4

from kokoro_link.contracts.clock import ClockPort, ensure_utc

_LOGGER = logging.getLogger(__name__)

_LEASE_KEY = "nsfw_local_slot:lease"
_FG_ACTIVE_KEY = "nsfw_local_slot:fg_active"
_DEFAULT_BG_DELAY_SECONDS = 4.0
_POLL_INTERVAL_SECONDS = 0.5
_DEFAULT_TIMEOUT_SECONDS = 300.0
_LEASE_GRACE_SECONDS = 30.0


class NsfwLocalExecutionGate:
    """Single-slot lease gate with foreground priority."""

    def __init__(
        self,
        *,
        runtime_settings_repository: Any = None,
        clock: ClockPort | None = None,
        poll_interval_seconds: float = _POLL_INTERVAL_SECONDS,
        default_background_delay_seconds: float = _DEFAULT_BG_DELAY_SECONDS,
    ) -> None:
        self._kv = runtime_settings_repository
        self._clock = clock
        self._poll_interval = max(0.01, float(poll_interval_seconds))
        self._default_bg_delay = max(0.0, float(default_background_delay_seconds))
        self._local_lock = asyncio.Lock()
        self._fg_waiters = 0

    def _now(self) -> datetime:
        value = self._clock.now() if self._clock is not None else datetime.now(timezone.utc)
        return ensure_utc(value)

    async def _get_entry(self, key: str) -> dict[str, Any] | None:
        if self._kv is None:
            return None
        try:
            raw = await self._kv.get(key)
        except Exception:
            _LOGGER.warning("nsfw_local_gate: kv read failed key=%s", key)
            return None
        return raw if isinstance(raw, dict) else None

    async def _set_entry(self, key: str, value: dict[str, Any]) -> None:
        if self._kv is None:
            return
        try:
            await self._kv.set(key, value)
        except Exception:
            _LOGGER.warning("nsfw_local_gate: kv write failed key=%s", key)

    async def _delete_entry(self, key: str) -> None:
        if self._kv is None:
            return
        setter = getattr(self._kv, "delete", None)
        try:
            if callable(setter):
                await setter(key)
            else:
                await self._kv.set(key, {})
        except Exception:
            _LOGGER.warning("nsfw_local_gate: kv delete failed key=%s", key)

    def _is_future(self, iso_value: object, now: datetime) -> bool:
        if not isinstance(iso_value, str) or not iso_value:
            return False
        try:
            dt = ensure_utc(datetime.fromisoformat(iso_value.replace("Z", "+00:00")))
        except ValueError:
            return False
        return dt > now

    async def _is_fg_active(self) -> bool:
        if self._fg_waiters > 0:
            return True
        if self._kv is None:
            return False
        entry = await self._get_entry(_FG_ACTIVE_KEY)
        if not entry:
            return False
        return self._is_future(entry.get("until"), self._now())

    async def _try_acquire_lease(self, owner: str, ttl_seconds: float) -> bool:
        if self._kv is None:
            return True
        now = self._now()
        entry = await self._get_entry(_LEASE_KEY)
        if entry and entry.get("owner") != owner and self._is_future(entry.get("locked_until"), now):
            return False
        locked_until = now + timedelta(seconds=ttl_seconds)
        await self._set_entry(
            _LEASE_KEY,
            {"owner": owner, "locked_until": locked_until.isoformat()},
        )
        # Re-read to reduce races on non-CAS generic KV adapters.
        confirm = await self._get_entry(_LEASE_KEY)
        if confirm and confirm.get("owner") not in (None, owner):
            return False
        return True

    async def _release_lease(self, owner: str) -> None:
        if self._kv is None:
            return
        entry = await self._get_entry(_LEASE_KEY)
        if entry and entry.get("owner") == owner:
            await self._delete_entry(_LEASE_KEY)

    @asynccontextmanager
    async def foreground(
        self,
        *,
        timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
        max_wait_seconds: float | None = None,
    ) -> AsyncIterator[None]:
        owner = f"fg-{uuid4().hex[:12]}"
        ttl = max(30.0, float(timeout_seconds)) + _LEASE_GRACE_SECONDS
        wait_cap = max(30.0, float(max_wait_seconds if max_wait_seconds is not None else timeout_seconds))
        self._fg_waiters += 1
        fg_token = owner
        try:
            await self._set_entry(
                _FG_ACTIVE_KEY,
                {"owner": fg_token, "until": (self._now() + timedelta(seconds=ttl)).isoformat()},
            )
            async with self._local_lock:
                deadline = self._now() + timedelta(seconds=wait_cap)
                while not await self._try_acquire_lease(owner, ttl):
                    if self._now() >= deadline:
                        _LOGGER.warning("nsfw_local_gate: foreground wait timed out; proceeding")
                        break
                    await asyncio.sleep(self._poll_interval)
                try:
                    yield
                finally:
                    await self._release_lease(owner)
        finally:
            self._fg_waiters = max(0, self._fg_waiters - 1)
            entry = await self._get_entry(_FG_ACTIVE_KEY)
            if entry and entry.get("owner") == fg_token:
                await self._delete_entry(_FG_ACTIVE_KEY)

    @asynccontextmanager
    async def background(
        self,
        *,
        delay_seconds: float | None = None,
        timeout_seconds: float = _DEFAULT_TIMEOUT_SECONDS,
        max_wait_seconds: float = 180.0,
    ) -> AsyncIterator[None]:
        delay = self._default_bg_delay if delay_seconds is None else max(0.0, float(delay_seconds))
        if delay > 0:
            await asyncio.sleep(delay)
        owner = f"bg-{uuid4().hex[:12]}"
        ttl = max(30.0, float(timeout_seconds)) + _LEASE_GRACE_SECONDS
        deadline = self._now() + timedelta(seconds=max(10.0, float(max_wait_seconds)))
        acquired = False
        while self._now() < deadline:
            if await self._is_fg_active():
                await asyncio.sleep(self._poll_interval)
                continue
            if self._local_lock.locked():
                await asyncio.sleep(self._poll_interval)
                continue
            if await self._try_acquire_lease(owner, ttl):
                acquired = True
                break
            await asyncio.sleep(self._poll_interval)
        if not acquired:
            _LOGGER.info("nsfw_local_gate: background proceeding after max wait")
        async with self._local_lock:
            try:
                yield
            finally:
                if acquired:
                    await self._release_lease(owner)
