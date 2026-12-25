"""Unit tests for I-49 unified ResourceSlotGate and scheduling consolidation."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import pytest

from kokoro_link.application.services.background_shadow_worker import (
    ShadowDryRunWorker,
)
from kokoro_link.application.services.chat_turn_aux import load_turn_aux_context
from kokoro_link.application.services.execution_mode_runner import (
    ExecutionDisposition,
)
from kokoro_link.application.services.nsfw_local_gate import (
    NsfwLocalExecutionGate,
)
from kokoro_link.application.services.provider_connection_service import (
    ProviderConnectionError,
    ProviderConnectionService,
)
from kokoro_link.application.services.resource_slot_gate import (
    ResourceSlotGate,
    slot_lease_name,
)
from kokoro_link.contracts.background_jobs import BackgroundJobSpec
from kokoro_link.contracts.due_jobs import POST_TURN_KIND
from kokoro_link.contracts.execution_mode import MODE_DISTRIBUTED
from kokoro_link.contracts.image_profile import (
    ExternalImageApiProfileConfig,
    ImageProfile,
)
from kokoro_link.contracts.llm import ReasoningOverrides, SamplingOverrides
from kokoro_link.contracts.provider_settings import ProviderConnection
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    ResourceSlotPolicy,
    current_resource_priority,
    resolve_pool_key,
    resource_priority_scope,
)
from kokoro_link.infrastructure.embedder.gated_embedder import GatedEmbedder
from kokoro_link.infrastructure.image.gated_provider import GatedImageProvider
from kokoro_link.infrastructure.image.profile_registry import ImageProfileRegistry
from kokoro_link.infrastructure.llm.gated_model import GatedChatModel
from kokoro_link.infrastructure.provider_settings import adapter_builders
from kokoro_link.infrastructure.repositories.in_memory_background_jobs import (
    InMemoryBackgroundCoordinatorLease,
    InMemoryBackgroundJobQueue,
)
from kokoro_link.infrastructure.repositories.in_memory_runtime_settings import (
    InMemoryRuntimeSettingsRepository,
)


class _ManualClock:
    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 12, 25, 12, 0, 0, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now = self._now + timedelta(seconds=seconds)


class _FakeInnerChatModel:
    def __init__(self, *, provider_id: str = "local_openai_compatible") -> None:
        self.provider_id = provider_id
        self.supports_vision = True
        self.prefers_public_image_urls = False
        self.last_request_id: str | None = "req-1"
        self.sampling_overrides: SamplingOverrides | None = None
        self.reasoning_overrides: ReasoningOverrides | None = None
        self.runtime_overrides: tuple[int | None, float | None] = (None, None)
        self.stream_started = False
        self.stream_closed = False
        self.events: list[str] = []

    def with_sampling_overrides(self, overrides: SamplingOverrides | None):
        clone = _FakeInnerChatModel(provider_id=self.provider_id)
        clone.sampling_overrides = overrides
        return clone

    def with_reasoning_overrides(self, overrides: ReasoningOverrides | None):
        clone = _FakeInnerChatModel(provider_id=self.provider_id)
        clone.reasoning_overrides = overrides
        return clone

    def with_runtime_overrides(
        self,
        *,
        max_tokens: int | None = None,
        read_timeout_seconds: float | None = None,
    ):
        clone = _FakeInnerChatModel(provider_id=self.provider_id)
        clone.runtime_overrides = (max_tokens, read_timeout_seconds)
        return clone

    def with_supports_vision(self, supports_vision: bool):
        clone = _FakeInnerChatModel(provider_id=self.provider_id)
        clone.supports_vision = supports_vision
        return clone

    async def generate(self, prompt: str, **kwargs) -> str:
        self.events.append(f"generate:{prompt}")
        return f"ok:{prompt}"

    async def generate_stream(self, prompt: str, **kwargs):
        self.stream_started = True
        self.events.append("stream_open")
        try:
            yield "chunk-1"
            if prompt == "boom-mid":
                raise RuntimeError("upstream mid-stream failure")
            yield "chunk-2"
        finally:
            self.stream_closed = True
            self.events.append("stream_close")


def test_default_priority_is_p4_and_scope_restores() -> None:
    assert current_resource_priority() == ResourcePriority.P4_BACKGROUND_MAINTENANCE
    with resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT):
        assert current_resource_priority() == ResourcePriority.P0_INTERACTIVE_CHAT
        with resource_priority_scope(ResourcePriority.P2_TURN_FOLLOWUP):
            assert current_resource_priority() == ResourcePriority.P2_TURN_FOLLOWUP
        assert current_resource_priority() == ResourcePriority.P0_INTERACTIVE_CHAT
    assert current_resource_priority() == ResourcePriority.P4_BACKGROUND_MAINTENANCE


@pytest.mark.asyncio
async def test_memory_single_and_multi_slot_mutual_exclusion() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    active = 0
    peak = 0

    async def _worker(pool: str, cap: int) -> None:
        nonlocal active, peak
        async with gate.acquire(pool_key=pool, max_concurrency=cap):
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.03)
            active -= 1

    # max_concurrency=1
    active = peak = 0
    await asyncio.gather(*(_worker("provider:local-a", 1) for _ in range(3)))
    assert peak == 1

    # max_concurrency=2
    active = peak = 0
    await asyncio.gather(*(_worker("provider:local-b", 2) for _ in range(4)))
    assert peak == 2


@pytest.mark.asyncio
async def test_independent_pools_do_not_block_and_shared_pool_excludes() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    both_entered = asyncio.Event()
    entered_count = 0

    async def _indep(pool: str) -> None:
        nonlocal entered_count
        async with gate.acquire(pool_key=pool, max_concurrency=1):
            entered_count += 1
            if entered_count == 2:
                both_entered.set()
            await asyncio.wait_for(both_entered.wait(), timeout=0.5)

    await asyncio.gather(
        _indep(resolve_pool_key(runtime_provider_id="strata", resource_pool=None)),
        _indep(resolve_pool_key(runtime_provider_id="colab-comfy", resource_pool=None)),
    )
    assert both_entered.is_set()

    # Shared pool across LLM + Image enforces mutual exclusion
    shared = resolve_pool_key(runtime_provider_id="strata", resource_pool="local-4080")
    assert shared == resolve_pool_key(runtime_provider_id="comfy", resource_pool="local-4080")
    shared_active = 0
    shared_peak = 0

    async def _shared_job() -> None:
        nonlocal shared_active, shared_peak
        async with gate.acquire(pool_key=shared, max_concurrency=1):
            shared_active += 1
            shared_peak = max(shared_peak, shared_active)
            await asyncio.sleep(0.02)
            shared_active -= 1

    await asyncio.gather(_shared_job(), _shared_job())
    assert shared_peak == 1


@pytest.mark.asyncio
async def test_priority_preemption_p0_before_p4() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    order: list[str] = []
    holder_entered = asyncio.Event()
    release_holder = asyncio.Event()

    async def _holder() -> None:
        async with gate.acquire(
            pool_key="provider:strata",
            max_concurrency=1,
            priority=ResourcePriority.P2_TURN_FOLLOWUP,
        ):
            holder_entered.set()
            await release_holder.wait()

    async def _waiter(label: str, prio: ResourcePriority) -> None:
        async with gate.acquire(
            pool_key="provider:strata",
            max_concurrency=1,
            priority=prio,
        ):
            order.append(label)

    t_holder = asyncio.create_task(_holder())
    await holder_entered.wait()
    t_p4 = asyncio.create_task(_waiter("p4", ResourcePriority.P4_BACKGROUND_MAINTENANCE))
    await asyncio.sleep(0.01)
    t_p2 = asyncio.create_task(_waiter("p2", ResourcePriority.P2_TURN_FOLLOWUP))
    await asyncio.sleep(0.01)
    t_p0 = asyncio.create_task(_waiter("p0", ResourcePriority.P0_INTERACTIVE_CHAT))
    await asyncio.sleep(0.01)
    release_holder.set()
    await asyncio.gather(t_holder, t_p4, t_p2, t_p0)
    assert order == ["p0", "p2", "p4"]


@pytest.mark.asyncio
async def test_reentrancy_prevents_self_deadlock() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    policy = ResourceSlotPolicy(pool_key="provider:strata", max_concurrency=1)
    inner = _FakeInnerChatModel(provider_id="strata")
    model = GatedChatModel(inner, gate=gate, policy=policy)
    nsfw_gate = NsfwLocalExecutionGate(
        default_background_delay_seconds=0.0,
        resource_slot_gate=gate,
    )
    gate.record_provider_policy("strata", policy)

    async def _run() -> str:
        async with nsfw_gate.foreground(provider_id="strata"):
            return await model.generate("hello")

    result = await asyncio.wait_for(_run(), timeout=1.0)
    assert result == "ok:hello"


@pytest.mark.asyncio
async def test_lease_backend_heartbeat_renewal_and_crash_recovery() -> None:
    clock = _ManualClock()
    lease = InMemoryBackgroundCoordinatorLease()
    kv = InMemoryRuntimeSettingsRepository()
    gate = ResourceSlotGate(
        lease_port=lease,
        runtime_settings_repository=kv,
        clock=clock,
        lease_ttl_seconds=3,
        poll_interval_seconds=0.02,
        p2_yield_after_p0_seconds=0.0,
    )

    slot_name = slot_lease_name("provider:strata", 0)
    assert len(slot_name) <= 64

    async with gate.acquire(
        pool_key="provider:strata",
        max_concurrency=1,
        priority=ResourcePriority.P0_INTERACTIVE_CHAT,
    ):
        before = await lease.current(slot_name)
        assert before is not None
        first_until = before[2]
        clock.advance(1.5)
        await asyncio.sleep(1.3)  # heartbeat runs at ttl/3 = 1.0s
        after = await lease.current(slot_name)
        assert after is not None
        assert after[2] > first_until

    # Simulate crashed owner leaving an expired lease -> new caller takes over
    await lease.acquire(slot_name, "crashed-proc", ttl_seconds=1, now=clock.now())
    clock.advance(5)

    async def _takeover() -> str:
        async with gate.acquire(
            pool_key="provider:strata",
            max_concurrency=1,
            priority=ResourcePriority.P0_INTERACTIVE_CHAT,
        ):
            cur = await lease.current(slot_name)
            assert cur is not None
            return cur[0]

    new_owner = await asyncio.wait_for(_takeover(), timeout=1.0)
    assert new_owner != "crashed-proc"


@pytest.mark.asyncio
async def test_gated_chat_model_stream_timing_and_override_preservation() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    policy = ResourceSlotPolicy(pool_key="provider:strata", max_concurrency=1)
    inner = _FakeInnerChatModel(provider_id="strata")
    model = GatedChatModel(inner, gate=gate, policy=policy)

    # Overrides preserve wrapper
    s_model = model.with_sampling_overrides(SamplingOverrides(temperature=0.8))
    r_model = s_model.with_reasoning_overrides(ReasoningOverrides(disable_reasoning=True))
    rt_model = r_model.with_runtime_overrides(max_tokens=512, read_timeout_seconds=120.0)
    v_model = rt_model.with_supports_vision(False)
    for wrapped in (s_model, r_model, rt_model, v_model):
        assert isinstance(wrapped, GatedChatModel)
        assert wrapped.is_single_slot is True
        assert wrapped.resource_pool_key == "provider:strata"

    # Stream acquires slot BEFORE upstream opens and releases after completion
    chunks = []
    async for chunk in model.generate_stream("hello"):
        chunks.append(chunk)
        assert await gate.has_high_priority_pressure(pool_key="provider:strata", max_priority=ResourcePriority.P4_BACKGROUND_MAINTENANCE)
    assert chunks == ["chunk-1", "chunk-2"]
    assert inner.stream_closed is True
    assert not await gate.has_high_priority_pressure(pool_key="provider:strata", max_priority=ResourcePriority.P4_BACKGROUND_MAINTENANCE)

    # Mid-stream error releases slot
    with pytest.raises(RuntimeError, match="mid-stream"):
        async for _ in model.generate_stream("boom-mid"):
            pass
    assert not await gate.has_high_priority_pressure(pool_key="provider:strata", max_priority=ResourcePriority.P4_BACKGROUND_MAINTENANCE)

    # Early close releases slot
    gen = model.generate_stream("hello")
    first = await anext(gen)
    assert first == "chunk-1"
    await gen.aclose()
    assert not await gate.has_high_priority_pressure(pool_key="provider:strata", max_priority=ResourcePriority.P4_BACKGROUND_MAINTENANCE)


def test_cloud_zero_overhead_unwrapped() -> None:
    now = datetime(2026, 12, 25, 12, 0, 0, tzinfo=timezone.utc)
    cloud_row = ProviderConnection(
        id="c1",
        provider="openai",
        label="OpenAI Cloud",
        enabled=True,
        capabilities=("llm",),
        config={"default_model": "gpt-4o-mini"},
        encrypted_secret="",
        secret_fingerprint="",
        created_at=now,
        updated_at=now,
    )
    assert adapter_builders.extract_resource_slot_policy(cloud_row) is None

    local_row = ProviderConnection(
        id="l1",
        provider="local_openai_compatible",
        label="Local Strata",
        enabled=True,
        capabilities=("llm",),
        config={
            "base_url": "http://127.0.0.1:8080/v1",
            "default_model": "qwen-local",
            "max_concurrency": 1,
            "timeout_seconds": 360,
        },
        encrypted_secret="",
        secret_fingerprint="",
        created_at=now,
        updated_at=now,
    )
    pol = adapter_builders.extract_resource_slot_policy(local_row)
    assert pol is not None
    assert pol.is_single_slot is True
    assert pol.pool_key == "provider:local_openai_compatible"
    assert pol.request_timeout_seconds == 360

    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    cloud_img = ImageProfile(
        id="cloud_img",
        label="Cloud Image",
        kind="external_api",
        api=ExternalImageApiProfileConfig(
            base_url="https://api.example.com/v1",
            api_key="k",
            model="m",
        ),
    )
    local_img = ImageProfile(
        id="local_img",
        label="Local Image",
        kind="external_api",
        api=ExternalImageApiProfileConfig(
            base_url="http://127.0.0.1:8188/v1",
            api_key="k",
            model="m",
        ),
        max_concurrency=1,
        resource_pool="local-4080",
    )
    reg = ImageProfileRegistry([cloud_img, local_img], resource_slot_gate=gate)
    assert not isinstance(reg.resolve("cloud_img"), GatedImageProvider)
    resolved_local = reg.resolve("local_img")
    assert isinstance(resolved_local, GatedImageProvider)
    assert resolved_local.resource_pool_key == "pool:local-4080"


def test_provider_config_validation_bounds() -> None:
    svc = ProviderConnectionService(repository=None, cipher=None)  # type: ignore[arg-type]
    entry = svc._require_catalog("local_openai_compatible")
    cleaned = svc._clean_config(
        entry,
        {
            "max_concurrency": "1",
            "resource_pool": " Local-GPU_1 ",
            "timeout_seconds": "360",
        },
        fields=entry.config_fields,
        payload_name="config",
    )
    assert cleaned["max_concurrency"] == 1
    assert cleaned["resource_pool"] == "local-gpu_1"
    assert cleaned["timeout_seconds"] == 360

    with pytest.raises(ProviderConnectionError, match="max_concurrency"):
        svc._clean_config(entry, {"max_concurrency": 0}, fields=entry.config_fields, payload_name="config")
    with pytest.raises(ProviderConnectionError, match="max_concurrency"):
        svc._clean_config(entry, {"max_concurrency": 99}, fields=entry.config_fields, payload_name="config")
    with pytest.raises(ProviderConnectionError, match="resource_pool"):
        svc._clean_config(entry, {"resource_pool": "bad pool!"}, fields=entry.config_fields, payload_name="config")
    with pytest.raises(ProviderConnectionError, match="timeout_seconds"):
        svc._clean_config(entry, {"timeout_seconds": 5}, fields=entry.config_fields, payload_name="config")


@pytest.mark.asyncio
async def test_worker_defers_p4_when_pool_busy_without_attempt_penalty() -> None:
    clock = _ManualClock()
    lease = InMemoryBackgroundCoordinatorLease()
    queue = InMemoryBackgroundJobQueue(lease=lease)
    kv = InMemoryRuntimeSettingsRepository()
    epoch = await lease.acquire("background-coordinator", "coord-1", ttl_seconds=60, now=clock.now())
    assert epoch is not None

    gate = ResourceSlotGate(
        lease_port=lease,
        runtime_settings_repository=kv,
        clock=clock,
        p2_yield_after_p0_seconds=0.0,
    )
    gate.record_provider_policy(
        "strata",
        ResourceSlotPolicy(pool_key="provider:strata", max_concurrency=1),
    )

    p4_job_id = await queue.enqueue(
        BackgroundJobSpec(
            kind="memory_consolidation",
            idempotency_key="mc:1",
            due_at=clock.now(),
            fencing_epoch=epoch,
            priority=4,
            character_id="char-1",
        ),
        now=clock.now(),
    )
    p2_job_id = await queue.enqueue(
        BackgroundJobSpec(
            kind=POST_TURN_KIND,
            idempotency_key="pt:1",
            due_at=clock.now(),
            fencing_epoch=epoch,
            priority=1,
            character_id="char-1",
        ),
        now=clock.now(),
    )
    assert p4_job_id is not None and p2_job_id is not None

    class _Ownership:
        async def get(self):
            return (MODE_DISTRIBUTED, 1)

    executed: list[str] = []

    class _Runner:
        async def execute(self, job, **kwargs):
            executed.append(job.kind)
            return ExecutionDisposition(action="complete", outcome={"executed": True})

    class _Chars:
        async def get(self, cid):
            return SimpleNamespace(
                id=cid,
                user_id="u1",
                frozen=False,
                subscription_locked=False,
                tenant_id=None,
            )

    worker = ShadowDryRunWorker(
        queue=queue,
        character_repository=_Chars(),  # type: ignore[arg-type]
        worker_id="w1",
        clock=clock,
        runtime_ownership=_Ownership(),  # type: ignore[arg-type]
        execution_runner=_Runner(),  # type: ignore[arg-type]
        resource_slot_gate=gate,
        defer_on_busy_seconds=30,
        dry_run_hold_seconds=0.0,
    )

    # While P0 holds the constrained pool, P4 is deferred +30s with 0 net attempt charge
    # while P2 (post_turn) still executes.
    async with gate.acquire(
        pool_key="provider:strata",
        max_concurrency=1,
        priority=ResourcePriority.P0_INTERACTIVE_CHAT,
    ):
        await worker.run_once(now=clock.now())

    assert POST_TURN_KIND in executed
    assert "memory_consolidation" not in executed
    deferred_row = await queue.get(p4_job_id)
    assert deferred_row is not None
    assert deferred_row.status.value == "queued"
    assert deferred_row.attempt_count == 0
    assert deferred_row.due_at == clock.now() + timedelta(seconds=30)

    # Once pressure clears and 30s passes, P4 executes normally.
    clock.advance(31)
    await worker.run_once(now=clock.now())
    assert "memory_consolidation" in executed


@pytest.mark.asyncio
async def test_chat_turn_aux_wave2_serial_when_single_slot() -> None:
    events: list[str] = []

    class _Loaders:
        async def _build_image_recognition_context(self, **kwargs):
            return ""

        async def _load_operator_persona(self, cid, op):
            return None

        def _render_operator_persona_lines(self, persona):
            return []

        async def _load_player_persona_note(self, cid, op, *, enabled):
            return ""

        async def _load_peer_roster_lines(self, cid):
            return []

        async def _load_initial_relationship_lines(self, cid, op):
            return []

        async def _load_recent_emotion_events(self, **kwargs):
            return []

        async def _load_self_reflections(self, **kwargs):
            return []

        async def _load_cached_prompt_material_digest(self, **kwargs):
            return None

        async def _load_phrase_habit_lines(self, cid):
            return []

        async def _load_persona_curiosity_plan(self, **kwargs):
            events.append("curiosity_start")
            await asyncio.sleep(0.03)
            events.append("curiosity_end")
            return None

        async def _load_register_profile(self, **kwargs):
            events.append("register_start")
            await asyncio.sleep(0.03)
            events.append("register_end")
            return None

    single_slot_model = SimpleNamespace(is_single_slot=True)
    await load_turn_aux_context(
        _Loaders(),  # type: ignore[arg-type]
        character=SimpleNamespace(id="c1"),  # type: ignore[arg-type]
        operator=None,
        conversation_id="conv1",
        now=datetime(2026, 12, 25, tzinfo=timezone.utc),
        main_model=single_slot_model,
        vision_urls=(),
        recognition_content_tolerance="safe",
        content_tolerance="safe",
        persona_enabled=True,
        load_operator_persona=False,
        latest_user_message="hi",
        recent_dialogue_summary="",
        diversity_messages=[],
        self_repetition_hint=None,
        embedder=None,
        script_mix_decorator=lambda ev, **kw: ev,
    )
    assert events == ["curiosity_start", "curiosity_end", "register_start", "register_end"]


@pytest.mark.asyncio
async def test_nsfw_local_gate_implicit_single_slot_fallback() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    nsfw_gate = NsfwLocalExecutionGate(
        default_background_delay_seconds=0.0,
        resource_slot_gate=gate,
    )
    # No explicit policy registered for "unconfigured-local" -> implicit max_concurrency=1
    active = 0
    peak = 0

    async def _call() -> None:
        nonlocal active, peak
        async with nsfw_gate.foreground(provider_id="unconfigured-local"):
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1

    await asyncio.gather(_call(), _call())
    assert peak == 1


@pytest.mark.asyncio
async def test_gated_embedder_enforces_slot_and_forwards_properties() -> None:
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    active = 0
    peak = 0

    class _FakeEmbedder:
        dimension = 1024
        is_operational = True

        async def embed(self, text: str):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1
            return (0.1,) * 4

        async def embed_many(self, texts):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1
            return [(0.2,) * 4 for _ in texts]

    wrapped = GatedEmbedder(
        _FakeEmbedder(),  # type: ignore[arg-type]
        gate=gate,
        policy=ResourceSlotPolicy(pool_key="pool:local-4080", max_concurrency=1),
    )
    assert wrapped.dimension == 1024
    assert wrapped.is_operational is True
    assert wrapped.is_single_slot is True
    assert wrapped.resource_pool_key == "pool:local-4080"

    await asyncio.gather(wrapped.embed("a"), wrapped.embed_many(["b", "c"]))
    assert peak == 1
