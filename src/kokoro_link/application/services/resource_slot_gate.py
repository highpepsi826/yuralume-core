"""Cross-process priority resource slot gate (I-49).

Reuses the existing PostgreSQL atomic leader-lease table
(``background_runtime_leases`` via :class:`BackgroundCoordinatorLeasePort`) so
multiple containers (``app``, ``coordinator``, ``worker``, ``connector``)
coordinate bounded concurrency for local LLM / image / embedding providers
without introducing a DB migration or Redis.

Key invariants:
* **Cloud zero-overhead**: callers only enter this gate when a connection has
  ``max_concurrency`` or ``resource_pool`` configured (or via
  :class:`NsfwLocalExecutionGate` for ``local_friendly=True``).
* **Re-entrancy per task**: ``_HELD_POOLS`` prevents self-deadlock when an outer
  service scope (e.g. ``NsfwLocalExecutionGate.foreground``) and an adapter
  wrapper (e.g. ``GatedChatModel``) both acquire the same pool in one task.
* **Crash safety + long-call safety**: leases use a bounded TTL (default 90s)
  with background heartbeat renewal every ``ttl / 3`` seconds. Long local
  generations never lose their lease; crashed processes heal within ``<= TTL``.
* **Shielded release**: release runs under ``asyncio.shield`` in ``finally:``
  so cancellation or upstream errors never leak a slot.
* **Short-transaction discipline**: DB sessions are never held across a model
  call — leases and priority signals use brief point transactions only.
"""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import logging
import os
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncIterator
from uuid import uuid4

from kokoro_link.contracts.background_jobs import BackgroundCoordinatorLeasePort
from kokoro_link.contracts.clock import ClockPort, ensure_utc
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    ResourceSlotPolicy,
    current_resource_priority,
)
from kokoro_link.infrastructure.observability.runtime_diagnostics import event

_LOGGER = logging.getLogger(__name__)

_DEFAULT_LEASE_TTL_SECONDS = 90
_DEFAULT_POLL_INTERVAL_SECONDS = 0.25
_DEFAULT_P2_YIELD_AFTER_P0_SECONDS = 3.0
_DEFAULT_WAITER_SIGNAL_TTL_SECONDS = 15.0
_DEFAULT_REMOTE_CACHE_SECONDS = 0.2

# Per-task re-entrancy guard: tracks pools currently held by this asyncio task.
_HELD_POOLS: ContextVar[frozenset[str]] = ContextVar(
    "yuralume_held_resource_pools",
    default=frozenset(),
)


def _pool_hash(pool_key: str) -> str:
    return hashlib.sha256(pool_key.encode("utf-8")).hexdigest()[:16]


def slot_lease_name(pool_key: str, slot_index: int) -> str:
    """Return a lease name guaranteed to fit ``background_runtime_leases.name`` (String(64))."""
    return f"rslot:{_pool_hash(pool_key)}:{slot_index}"


def waiter_signal_key(pool_key: str) -> str:
    """Return the ``app_runtime_settings`` KV key carrying cross-process priority hints."""
    return f"rwait:{_pool_hash(pool_key)}"


class ResourceSlotGate:
    """Cross-process priority slot gate with dual lease/in-memory backends."""

    def __init__(
        self,
        *,
        lease_port: BackgroundCoordinatorLeasePort | None = None,
        runtime_settings_repository: Any = None,
        clock: ClockPort | None = None,
        lease_ttl_seconds: int = _DEFAULT_LEASE_TTL_SECONDS,
        poll_interval_seconds: float = _DEFAULT_POLL_INTERVAL_SECONDS,
        p2_yield_after_p0_seconds: float = _DEFAULT_P2_YIELD_AFTER_P0_SECONDS,
        waiter_signal_ttl_seconds: float = _DEFAULT_WAITER_SIGNAL_TTL_SECONDS,
        owner_prefix: str | None = None,
    ) -> None:
        self._lease_port = lease_port
        self._kv = runtime_settings_repository
        self._clock = clock
        self._lease_ttl_seconds = max(3, int(lease_ttl_seconds))
        self._heartbeat_interval_seconds = max(0.5, self._lease_ttl_seconds / 3.0)
        self._poll_interval = max(0.01, float(poll_interval_seconds))
        self._p2_yield_seconds = max(0.0, float(p2_yield_after_p0_seconds))
        self._waiter_ttl_seconds = max(2.0, float(waiter_signal_ttl_seconds))
        self._owner_prefix = owner_prefix or f"pid{os.getpid()}-{uuid4().hex[:6]}"
        self._token_seq = itertools.count(1)

        # Registered policies per runtime provider id (used by worker + NSFW compat).
        self._provider_policies: dict[str, ResourceSlotPolicy] = {}
        self._known_pools: set[str] = set()

        # Per-process tracking for priority ordering and pressure reporting.
        self._local_waiters: dict[str, dict[int, int]] = {}
        self._local_active: dict[str, dict[int, int]] = {}
        self._last_p0_until: dict[str, datetime] = {}

        # Small read cache to avoid hammering app_runtime_settings while polling.
        self._remote_hint_cache: dict[str, tuple[float, dict[str, Any] | None]] = {}

        # In-memory-only backend coordination (used when lease_port is None).
        self._memory_conditions: dict[str, asyncio.Condition] = {}

    def _now(self) -> datetime:
        value = self._clock.now() if self._clock is not None else datetime.now(timezone.utc)
        return ensure_utc(value)

    def _condition_for(self, pool_key: str) -> asyncio.Condition:
        cond = self._memory_conditions.get(pool_key)
        if cond is None:
            cond = asyncio.Condition()
            self._memory_conditions[pool_key] = cond
        return cond

    def record_provider_policy(
        self,
        runtime_provider_id: str,
        policy: ResourceSlotPolicy | None,
    ) -> None:
        pid = (runtime_provider_id or "").strip()
        if not pid:
            return
        if policy is None:
            self._provider_policies.pop(pid, None)
            return
        self._provider_policies[pid] = policy
        self._known_pools.add(policy.pool_key)

    def get_provider_policy(
        self,
        runtime_provider_id: str,
    ) -> ResourceSlotPolicy | None:
        pid = (runtime_provider_id or "").strip()
        if not pid:
            return None
        return self._provider_policies.get(pid)

    def _parse_iso(self, raw: object) -> datetime | None:
        if not isinstance(raw, str) or not raw:
            return None
        try:
            return ensure_utc(datetime.fromisoformat(raw.replace("Z", "+00:00")))
        except ValueError:
            return None

    async def _read_remote_hint(
        self,
        pool_key: str,
        *,
        use_cache: bool = True,
    ) -> dict[str, Any] | None:
        if self._kv is None:
            return None
        now_mono = time.monotonic()
        if use_cache:
            cached = self._remote_hint_cache.get(pool_key)
            if cached is not None and (now_mono - cached[0]) < _DEFAULT_REMOTE_CACHE_SECONDS:
                return cached[1]
        key = waiter_signal_key(pool_key)
        try:
            raw = await self._kv.get(key)
        except Exception:
            _LOGGER.warning("resource_slot_gate: kv read failed pool=%s", pool_key)
            return None
        data = raw if isinstance(raw, dict) else None
        self._remote_hint_cache[pool_key] = (now_mono, data)
        return data

    async def _publish_local_signal(self, pool_key: str) -> None:
        """Publish this process's highest-priority waiter/active state to KV."""
        if self._kv is None:
            return
        waiters = self._local_waiters.get(pool_key) or {}
        actives = self._local_active.get(pool_key) or {}
        now = self._now()
        last_p0_until = self._last_p0_until.get(pool_key)
        has_p0_grace = last_p0_until is not None and last_p0_until > now

        key = waiter_signal_key(pool_key)
        if not waiters and not actives and not has_p0_grace:
            try:
                existing = await self._read_remote_hint(pool_key, use_cache=False)
                if existing and existing.get("owner") == self._owner_prefix:
                    deleter = getattr(self._kv, "delete", None)
                    if callable(deleter):
                        await deleter(key)
                    else:
                        await self._kv.set(key, {})
                    self._remote_hint_cache.pop(pool_key, None)
            except Exception:
                _LOGGER.debug("resource_slot_gate: kv clear failed pool=%s", pool_key)
            return

        min_waiter = min(waiters.values()) if waiters else None
        active_p0_p1 = any(p <= int(ResourcePriority.P1_INTERACTIVE_MEDIA) for p in actives.values())
        min_active = min(actives.values()) if actives else None
        candidates = [v for v in (min_waiter, min_active) if v is not None]
        effective_min = min(candidates) if candidates else int(ResourcePriority.P4_BACKGROUND_MAINTENANCE)

        payload: dict[str, Any] = {
            "owner": self._owner_prefix,
            "min_priority": effective_min,
            "active_p0_p1": active_p0_p1,
            "until": (now + timedelta(seconds=self._waiter_ttl_seconds)).isoformat(),
        }
        if has_p0_grace and last_p0_until is not None:
            payload["last_p0_until"] = last_p0_until.isoformat()
        try:
            # Preserve an unexpired higher-priority signal written by another process.
            existing = await self._read_remote_hint(pool_key, use_cache=False)
            if existing and existing.get("owner") != self._owner_prefix:
                ext_until = self._parse_iso(existing.get("until"))
                if ext_until is not None and ext_until > now:
                    ext_min = existing.get("min_priority")
                    if isinstance(ext_min, int) and ext_min < payload["min_priority"]:
                        payload["min_priority"] = ext_min
                        payload["owner"] = existing.get("owner", self._owner_prefix)
                    if existing.get("active_p0_p1"):
                        payload["active_p0_p1"] = True
                    ext_p0 = self._parse_iso(existing.get("last_p0_until"))
                    cur_p0 = self._parse_iso(payload.get("last_p0_until"))
                    if ext_p0 is not None and (cur_p0 is None or ext_p0 > cur_p0):
                        payload["last_p0_until"] = ext_p0.isoformat()
            await self._kv.set(key, payload)
            self._remote_hint_cache[pool_key] = (time.monotonic(), payload)
        except Exception:
            _LOGGER.warning("resource_slot_gate: kv write failed pool=%s", pool_key)

    def _has_local_higher_priority_waiter(self, pool_key: str, priority: int) -> bool:
        waiters = self._local_waiters.get(pool_key)
        if not waiters:
            return False
        return any(p < priority for p in waiters.values())

    async def _should_yield_to_remote(self, pool_key: str, priority: int) -> bool:
        if priority <= int(ResourcePriority.P0_INTERACTIVE_CHAT):
            return False
        hint = await self._read_remote_hint(pool_key)
        if not hint:
            return False
        now = self._now()
        until = self._parse_iso(hint.get("until"))
        if until is not None and until > now:
            min_prio = hint.get("min_priority")
            if isinstance(min_prio, int) and min_prio < priority:
                return True
        if priority == int(ResourcePriority.P2_TURN_FOLLOWUP):
            local_p0_until = self._last_p0_until.get(pool_key)
            if local_p0_until is not None and local_p0_until > now:
                return True
            remote_p0_until = self._parse_iso(hint.get("last_p0_until"))
            if remote_p0_until is not None and remote_p0_until > now:
                return True
        return False

    def _should_yield_p2_grace_local(self, pool_key: str, priority: int) -> bool:
        if priority != int(ResourcePriority.P2_TURN_FOLLOWUP):
            return False
        local_p0_until = self._last_p0_until.get(pool_key)
        return local_p0_until is not None and local_p0_until > self._now()

    async def has_high_priority_pressure(
        self,
        *,
        pool_key: str | None = None,
        max_priority: ResourcePriority = ResourcePriority.P1_INTERACTIVE_MEDIA,
    ) -> bool:
        """Check whether a constrained pool has active/waiting work at ``<= max_priority``."""
        threshold = int(max_priority)
        pools = (pool_key,) if pool_key is not None else tuple(self._known_pools)
        if not pools:
            return False
        for pk in pools:
            actives = self._local_active.get(pk) or {}
            waiters = self._local_waiters.get(pk) or {}
            if any(p <= threshold for p in actives.values()):
                return True
            if any(p <= threshold for p in waiters.values()):
                return True
            hint = await self._read_remote_hint(pk, use_cache=False)
            if not hint:
                continue
            until = self._parse_iso(hint.get("until"))
            if until is not None and until > self._now():
                if hint.get("active_p0_p1") and threshold >= int(ResourcePriority.P1_INTERACTIVE_MEDIA):
                    return True
                min_prio = hint.get("min_priority")
                if isinstance(min_prio, int) and min_prio <= threshold:
                    return True
        return False

    @asynccontextmanager
    async def acquire(
        self,
        *,
        pool_key: str,
        max_concurrency: int = 1,
        priority: ResourcePriority | None = None,
        purpose: str = "",
    ) -> AsyncIterator[None]:
        """Acquire one slot on ``pool_key`` with priority ordering and re-entrancy."""
        normalized_pool = (pool_key or "").strip()
        if not normalized_pool:
            yield
            return

        held = _HELD_POOLS.get()
        if normalized_pool in held:
            # Already holding a slot on this pool in this asyncio task.
            yield
            return

        effective_priority = (
            ResourcePriority(priority)
            if priority is not None
            else current_resource_priority()
        )
        capacity = max(1, int(max_concurrency))
        self._known_pools.add(normalized_pool)

        if self._lease_port is None:
            async with self._acquire_memory(
                pool_key=normalized_pool,
                max_concurrency=capacity,
                priority=effective_priority,
                purpose=purpose,
                held=held,
            ):
                yield
            return

        async with self._acquire_lease(
            pool_key=normalized_pool,
            max_concurrency=capacity,
            priority=effective_priority,
            purpose=purpose,
            held=held,
        ):
            yield

    @asynccontextmanager
    async def _acquire_memory(
        self,
        *,
        pool_key: str,
        max_concurrency: int,
        priority: ResourcePriority,
        purpose: str,
        held: frozenset[str],
    ) -> AsyncIterator[None]:
        token = next(self._token_seq)
        prio_val = int(priority)
        cond = self._condition_for(pool_key)
        wait_started = time.monotonic()
        outcome = "ok"

        async with cond:
            self._local_waiters.setdefault(pool_key, {})[token] = prio_val
            try:
                while True:
                    active_count = len(self._local_active.get(pool_key) or {})
                    higher_waiting = self._has_local_higher_priority_waiter(pool_key, prio_val)
                    grace_yield = self._should_yield_p2_grace_local(pool_key, prio_val)
                    if active_count < max_concurrency and not higher_waiting and not grace_yield:
                        break
                    if grace_yield and active_count < max_concurrency and not higher_waiting:
                        remaining = (
                            self._last_p0_until[pool_key] - self._now()
                        ).total_seconds()
                        try:
                            await asyncio.wait_for(
                                cond.wait(),
                                timeout=max(0.01, remaining),
                            )
                        except asyncio.TimeoutError:
                            pass
                    else:
                        await cond.wait()
            except BaseException:
                self._local_waiters.get(pool_key, {}).pop(token, None)
                cond.notify_all()
                raise

            self._local_waiters.get(pool_key, {}).pop(token, None)
            self._local_active.setdefault(pool_key, {})[token] = prio_val

        wait_ms = int((time.monotonic() - wait_started) * 1000)
        hold_started = time.monotonic()
        event(
            "resource_gate.acquired",
            pool_key=pool_key,
            priority=prio_val,
            wait_ms=wait_ms,
            purpose=purpose,
        )
        pool_token = _HELD_POOLS.set(held | {pool_key})
        try:
            yield
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except BaseException:
            outcome = "error"
            raise
        finally:
            _HELD_POOLS.reset(pool_token)
            hold_ms = int((time.monotonic() - hold_started) * 1000)
            async with cond:
                self._local_active.get(pool_key, {}).pop(token, None)
                if priority == ResourcePriority.P0_INTERACTIVE_CHAT and self._p2_yield_seconds > 0:
                    self._last_p0_until[pool_key] = self._now() + timedelta(
                        seconds=self._p2_yield_seconds,
                    )
                cond.notify_all()
            event(
                "resource_gate.released",
                pool_key=pool_key,
                priority=prio_val,
                hold_ms=hold_ms,
                outcome=outcome,
                purpose=purpose,
            )

    @asynccontextmanager
    async def _acquire_lease(
        self,
        *,
        pool_key: str,
        max_concurrency: int,
        priority: ResourcePriority,
        purpose: str,
        held: frozenset[str],
    ) -> AsyncIterator[None]:
        assert self._lease_port is not None
        token = next(self._token_seq)
        prio_val = int(priority)
        holder_id = f"{self._owner_prefix}:{token}"
        wait_started = time.monotonic()
        last_signal_at = 0.0
        acquired_slot_name: str | None = None
        outcome = "ok"

        self._local_waiters.setdefault(pool_key, {})[token] = prio_val
        try:
            while True:
                now_mono = time.monotonic()
                if (now_mono - last_signal_at) >= max(0.5, self._waiter_ttl_seconds / 3.0):
                    await self._publish_local_signal(pool_key)
                    last_signal_at = now_mono

                if self._has_local_higher_priority_waiter(pool_key, prio_val):
                    await asyncio.sleep(self._poll_interval)
                    continue
                if await self._should_yield_to_remote(pool_key, prio_val):
                    await asyncio.sleep(self._poll_interval)
                    continue
                if self._should_yield_p2_grace_local(pool_key, prio_val):
                    await asyncio.sleep(self._poll_interval)
                    continue

                now = self._now()
                for idx in range(max_concurrency):
                    candidate = slot_lease_name(pool_key, idx)
                    epoch = await self._lease_port.acquire(
                        candidate,
                        holder_id,
                        ttl_seconds=self._lease_ttl_seconds,
                        now=now,
                    )
                    if epoch is not None:
                        acquired_slot_name = candidate
                        break
                if acquired_slot_name is not None:
                    break
                await asyncio.sleep(self._poll_interval)
        except BaseException:
            self._local_waiters.get(pool_key, {}).pop(token, None)
            await asyncio.shield(self._publish_local_signal(pool_key))
            raise

        self._local_waiters.get(pool_key, {}).pop(token, None)
        self._local_active.setdefault(pool_key, {})[token] = prio_val
        await self._publish_local_signal(pool_key)

        wait_ms = int((time.monotonic() - wait_started) * 1000)
        hold_started = time.monotonic()
        event(
            "resource_gate.acquired",
            pool_key=pool_key,
            priority=prio_val,
            wait_ms=wait_ms,
            purpose=purpose,
        )

        stop_heartbeat = asyncio.Event()
        heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(
                pool_key=pool_key,
                slot_name=acquired_slot_name,
                holder_id=holder_id,
                stop_event=stop_heartbeat,
            ),
            name=f"rslot-hb-{_pool_hash(pool_key)}-{token}",
        )
        pool_token = _HELD_POOLS.set(held | {pool_key})
        try:
            yield
        except asyncio.CancelledError:
            outcome = "cancelled"
            raise
        except BaseException:
            outcome = "error"
            raise
        finally:
            _HELD_POOLS.reset(pool_token)
            stop_heartbeat.set()
            heartbeat_task.cancel()
            try:
                await asyncio.shield(heartbeat_task)
            except (asyncio.CancelledError, Exception):
                pass
            hold_ms = int((time.monotonic() - hold_started) * 1000)
            await asyncio.shield(
                self._release_lease_slot(
                    pool_key=pool_key,
                    slot_name=acquired_slot_name,
                    holder_id=holder_id,
                    token=token,
                    priority=priority,
                ),
            )
            event(
                "resource_gate.released",
                pool_key=pool_key,
                priority=prio_val,
                hold_ms=hold_ms,
                outcome=outcome,
                purpose=purpose,
            )

    async def _heartbeat_loop(
        self,
        *,
        pool_key: str,
        slot_name: str,
        holder_id: str,
        stop_event: asyncio.Event,
    ) -> None:
        assert self._lease_port is not None
        try:
            while not stop_event.is_set():
                try:
                    await asyncio.wait_for(
                        stop_event.wait(),
                        timeout=self._heartbeat_interval_seconds,
                    )
                    return
                except asyncio.TimeoutError:
                    pass
                try:
                    epoch = await self._lease_port.renew(
                        slot_name,
                        holder_id,
                        ttl_seconds=self._lease_ttl_seconds,
                        now=self._now(),
                    )
                    if epoch is None:
                        _LOGGER.warning(
                            "resource_slot_gate: lease renewal lost pool=%s slot=%s owner=%s",
                            pool_key,
                            slot_name,
                            holder_id,
                        )
                        return
                except Exception:
                    _LOGGER.warning(
                        "resource_slot_gate: lease renewal error pool=%s slot=%s",
                        pool_key,
                        slot_name,
                        exc_info=True,
                    )
                await self._publish_local_signal(pool_key)
        except asyncio.CancelledError:
            return

    async def _release_lease_slot(
        self,
        *,
        pool_key: str,
        slot_name: str,
        holder_id: str,
        token: int,
        priority: ResourcePriority,
    ) -> None:
        assert self._lease_port is not None
        try:
            await self._lease_port.release(slot_name, holder_id)
        except Exception:
            _LOGGER.warning(
                "resource_slot_gate: lease release failed pool=%s slot=%s owner=%s "
                "(TTL expiry is the backstop)",
                pool_key,
                slot_name,
                holder_id,
                exc_info=True,
            )
        finally:
            self._local_active.get(pool_key, {}).pop(token, None)
            if priority == ResourcePriority.P0_INTERACTIVE_CHAT and self._p2_yield_seconds > 0:
                self._last_p0_until[pool_key] = self._now() + timedelta(
                    seconds=self._p2_yield_seconds,
                )
            await self._publish_local_signal(pool_key)

    def known_pool_keys(self) -> tuple[str, ...]:
        """Return sorted pool keys configured on or seen by this gate instance."""
        return tuple(sorted(self._known_pools))

    def registered_policies(self) -> dict[str, ResourceSlotPolicy]:
        """Return a shallow copy of provider_id -> ResourceSlotPolicy mappings."""
        return dict(self._provider_policies)

    async def snapshot_pool(
        self,
        pool_key: str,
        *,
        max_concurrency: int = 1,
    ) -> dict[str, Any]:
        """Return a bounded, read-only snapshot of one pool's live slots and pressure."""
        normalized_pool = (pool_key or "").strip()
        capacity = max(1, int(max_concurrency))
        now = self._now()
        slots: list[dict[str, Any]] = []
        occupied_slots = 0

        if self._lease_port is not None:
            for idx in range(capacity):
                slot_name = slot_lease_name(normalized_pool, idx)
                cur = None
                try:
                    cur = await self._lease_port.current(slot_name)
                except Exception:
                    _LOGGER.warning(
                        "resource_slot_gate: snapshot lease read failed pool=%s slot=%s",
                        normalized_pool,
                        idx,
                    )
                if cur is not None:
                    owner_id, epoch, lease_until = cur
                    until_utc = ensure_utc(lease_until)
                    occupied = bool(owner_id) and until_utc > now
                    if occupied:
                        occupied_slots += 1
                    slots.append({
                        "slot_index": idx,
                        "occupied": occupied,
                        "owner_id": owner_id if occupied else None,
                        "epoch": epoch,
                        "lease_until": until_utc.isoformat() if occupied else None,
                    })
                else:
                    slots.append({
                        "slot_index": idx,
                        "occupied": False,
                        "owner_id": None,
                        "epoch": None,
                        "lease_until": None,
                    })
        else:
            local_active_count = len(self._local_active.get(normalized_pool) or {})
            occupied_slots = min(capacity, local_active_count)
            for idx in range(capacity):
                slots.append({
                    "slot_index": idx,
                    "occupied": idx < occupied_slots,
                    "owner_id": self._owner_prefix if idx < occupied_slots else None,
                    "epoch": None,
                    "lease_until": None,
                })

        local_actives = self._local_active.get(normalized_pool) or {}
        local_waiters = self._local_waiters.get(normalized_pool) or {}
        local_candidates = [*local_actives.values(), *local_waiters.values()]
        min_priority: int | None = min(local_candidates) if local_candidates else None
        active_p0_p1 = any(
            p <= int(ResourcePriority.P1_INTERACTIVE_MEDIA) for p in local_actives.values()
        )
        signal_until: str | None = None
        last_p0_until: str | None = None

        local_p0 = self._last_p0_until.get(normalized_pool)
        if local_p0 is not None and local_p0 > now:
            last_p0_until = local_p0.isoformat()

        hint = await self._read_remote_hint(normalized_pool, use_cache=False)
        if hint:
            hint_until = self._parse_iso(hint.get("until"))
            if hint_until is not None and hint_until > now:
                signal_until = hint_until.isoformat()
                if hint.get("active_p0_p1"):
                    active_p0_p1 = True
                hint_min = hint.get("min_priority")
                if isinstance(hint_min, int):
                    min_priority = hint_min if min_priority is None else min(min_priority, hint_min)
            hint_p0 = self._parse_iso(hint.get("last_p0_until"))
            if hint_p0 is not None and hint_p0 > now:
                if last_p0_until is None or hint_p0 > ensure_utc(datetime.fromisoformat(last_p0_until)):
                    last_p0_until = hint_p0.isoformat()

        return {
            "pool_key": normalized_pool,
            "max_concurrency": capacity,
            "occupied_slots": occupied_slots,
            "slots": slots,
            "active_p0_p1": active_p0_p1,
            "min_priority": min_priority,
            "signal_until": signal_until,
            "last_p0_until": last_p0_until,
            "local_active_count": len(local_actives),
            "local_waiter_count": len(local_waiters),
        }
