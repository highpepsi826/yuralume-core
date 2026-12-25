"""Unit tests for I-49 Phase 2 scheduling & resource slot observability API."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container, get_current_user, require_admin
from kokoro_link.domain.entities.operator_profile import OperatorProfile
from kokoro_link.api.routes.observability import router as obs_router
from kokoro_link.application.services.resource_slot_gate import ResourceSlotGate
from kokoro_link.contracts.resource_gate import ResourcePriority, ResourceSlotPolicy
from kokoro_link.infrastructure.observability.persistent_diagnostics import (
    get_diagnostic_collector,
)
from kokoro_link.infrastructure.repositories.in_memory_background_jobs import (
    InMemoryBackgroundCoordinatorLease,
)
from kokoro_link.infrastructure.repositories.in_memory_runtime_settings import (
    InMemoryRuntimeSettingsRepository,
)


@pytest.mark.asyncio
async def test_snapshot_pool_lease_and_memory_backends() -> None:
    # In-memory backend
    mem_gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    idle = await mem_gate.snapshot_pool("provider:strata", max_concurrency=2)
    assert idle["occupied_slots"] == 0
    assert len(idle["slots"]) == 2
    assert idle["active_p0_p1"] is False

    async with mem_gate.acquire(
        pool_key="provider:strata",
        max_concurrency=2,
        priority=ResourcePriority.P0_INTERACTIVE_CHAT,
    ):
        busy = await mem_gate.snapshot_pool("provider:strata", max_concurrency=2)
        assert busy["occupied_slots"] == 1
        assert busy["active_p0_p1"] is True
        assert busy["min_priority"] == 0

    # Lease-backed backend
    lease = InMemoryBackgroundCoordinatorLease()
    kv = InMemoryRuntimeSettingsRepository()
    lease_gate = ResourceSlotGate(
        lease_port=lease,
        runtime_settings_repository=kv,
        p2_yield_after_p0_seconds=0.0,
    )
    async with lease_gate.acquire(
        pool_key="pool:local-4080",
        max_concurrency=1,
        priority=ResourcePriority.P0_INTERACTIVE_CHAT,
    ):
        snap = await lease_gate.snapshot_pool("pool:local-4080", max_concurrency=1)
        assert snap["occupied_slots"] == 1
        assert snap["slots"][0]["occupied"] is True
        assert snap["slots"][0]["owner_id"] is not None
        assert snap["active_p0_p1"] is True

    after = await lease_gate.snapshot_pool("pool:local-4080", max_concurrency=1)
    assert after["occupied_slots"] == 0
    assert after["slots"][0]["occupied"] is False


def test_scheduling_status_endpoint_auth_and_payload() -> None:
    now = datetime.now(timezone.utc)
    gate = ResourceSlotGate(p2_yield_after_p0_seconds=0.0)
    gate.record_provider_policy(
        "local_openai_compatible",
        ResourceSlotPolicy(
            pool_key="provider:local_openai_compatible",
            max_concurrency=1,
            request_timeout_seconds=360,
        ),
    )

    get_diagnostic_collector().emit(
        "resource_gate.acquired",
        pool_key="provider:local_openai_compatible",
        priority=0,
        wait_ms=12,
        purpose="llm.generate",
    )

    class _FakeConnService:
        async def list_connections(self):
            return [
                SimpleNamespace(
                    id="c-local",
                    runtime_provider_id="local_openai_compatible",
                    provider="local_openai_compatible",
                    label="Strata Local",
                    enabled=True,
                    capabilities=("llm",),
                    config={"max_concurrency": 1, "timeout_seconds": 360, "api_key": "SHOULD-NOT-APPEAR"},
                    created_at=now,
                    updated_at=now,
                ),
                SimpleNamespace(
                    id="c-cloud",
                    runtime_provider_id="openai",
                    provider="openai",
                    label="OpenAI Cloud",
                    enabled=True,
                    capabilities=("llm",),
                    config={"default_model": "gpt-4o-mini"},
                    created_at=now,
                    updated_at=now,
                ),
            ]

    container = SimpleNamespace(
        resource_slot_gate=gate,
        provider_connection_service=_FakeConnService(),
        db_session_factory=None,
    )

    app = FastAPI()
    app.include_router(obs_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: container

    client = TestClient(app)
    # Non-admin user is forbidden by router-level require_admin dependency
    app.dependency_overrides[get_current_user] = lambda: OperatorProfile(
        id="nonadmin", display_name="Not Admin", is_admin=False,
    )
    unauth = client.get("/api/v1/admin/observability/scheduling-status")
    assert unauth.status_code == 403

    # With admin override, returns safe snapshot with no-store header
    app.dependency_overrides[require_admin] = lambda: SimpleNamespace(id="admin-1", is_admin=True)
    resp = client.get("/api/v1/admin/observability/scheduling-status")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    assert "SHOULD-NOT-APPEAR" not in resp.text

    data = resp.json()
    assert len(data["resource_pools"]) == 1
    pool = data["resource_pools"][0]
    assert pool["pool_key"] == "provider:local_openai_compatible"
    assert pool["max_concurrency"] == 1
    assert pool["connections"][0]["label"] == "Strata Local"
    assert any(ev["name"] == "resource_gate.acquired" for ev in data["recent_gate_events"])
    assert data["queued_jobs"] == []
    assert data["heartbeats"] == []


def test_scheduling_status_dedupes_heartbeats_and_orders_queued_jobs() -> None:
    from datetime import timedelta

    from kokoro_link.infrastructure.persistence.models import (
        BackgroundJobRow,
        RuntimeProcessHeartbeatRow,
    )

    now = datetime.now(timezone.utc)
    hb_rows = [
        RuntimeProcessHeartbeatRow(
            instance_id="conn-new", process_role="connector", service_name="connector",
            health_state="healthy", build_commit_sha="06346ef", build_tag="local",
            background_coordinator_alive=False, durable_worker_alive=False,
            connector_runtime_state="running", started_at=now, last_seen_at=now - timedelta(seconds=2),
        ),
        RuntimeProcessHeartbeatRow(
            instance_id="api-new", process_role="api", service_name="api",
            health_state="healthy", build_commit_sha="06346ef", build_tag="local",
            background_coordinator_alive=False, durable_worker_alive=False,
            connector_runtime_state="", started_at=now, last_seen_at=now - timedelta(seconds=1),
        ),
        RuntimeProcessHeartbeatRow(
            instance_id="api-old", process_role="api", service_name="api",
            health_state="healthy", build_commit_sha="240e9e5", build_tag="local",
            background_coordinator_alive=False, durable_worker_alive=False,
            connector_runtime_state="", started_at=now, last_seen_at=now - timedelta(seconds=300),
        ),
        RuntimeProcessHeartbeatRow(
            instance_id="coord-new", process_role="coordinator", service_name="coordinator",
            health_state="healthy", build_commit_sha="06346ef", build_tag="local",
            background_coordinator_alive=True, durable_worker_alive=False,
            connector_runtime_state="", started_at=now, last_seen_at=now - timedelta(seconds=3),
        ),
        RuntimeProcessHeartbeatRow(
            instance_id="worker-new", process_role="worker", service_name="worker",
            health_state="healthy", build_commit_sha="06346ef", build_tag="local",
            background_coordinator_alive=False, durable_worker_alive=True,
            connector_runtime_state="", started_at=now, last_seen_at=now - timedelta(seconds=4),
        ),
    ]
    job_rows = [
        BackgroundJobRow(
            id="j-later", kind="persona_dream", status="queued", priority=3,
            character_id="c1", due_at=now + timedelta(minutes=30),
            attempt_count=0, max_attempts=5, lease_owner=None, lease_until=None,
            idempotency_key="k1", fencing_epoch=1, payload_version=1, payload_json="{}",
            created_at=now, updated_at=now,
        ),
        BackgroundJobRow(
            id="j-claimed", kind="post_turn", status="claimed", priority=1,
            character_id="c1", due_at=now + timedelta(minutes=5),
            attempt_count=1, max_attempts=5, lease_owner="w1", lease_until=now + timedelta(seconds=60),
            idempotency_key="k2", fencing_epoch=1, payload_version=1, payload_json="{}",
            created_at=now, updated_at=now,
        ),
    ]

    class _FakeScalars:
        def __init__(self, items):
            self._items = items

        def scalars(self):
            return self._items

    class _FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def execute(self, stmt):
            text = str(stmt)
            if "background_jobs" in text:
                return _FakeScalars(list(job_rows))
            if "runtime_process_heartbeats" in text:
                return _FakeScalars(list(hb_rows))
            return _FakeScalars([])

    class _FakeCharRepo:
        async def list(self):
            return [SimpleNamespace(id="c1", name="Jc")]

    container = SimpleNamespace(
        resource_slot_gate=None,
        provider_connection_service=None,
        character_repository=_FakeCharRepo(),
        turn_record_repository=SimpleNamespace(_session_factory=lambda: _FakeSession()),
    )

    app = FastAPI()
    app.include_router(obs_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: container
    app.dependency_overrides[require_admin] = lambda: SimpleNamespace(id="admin-1", is_admin=True)

    client = TestClient(app)
    resp = client.get("/api/v1/admin/observability/scheduling-status")
    assert resp.status_code == 200
    data = resp.json()

    assert [h["process_role"] for h in data["heartbeats"]] == ["api", "coordinator", "worker", "connector"]
    assert all(h["build_commit_sha"] == "06346ef" for h in data["heartbeats"])

    assert [j["id"] for j in data["queued_jobs"]] == ["j-claimed", "j-later"]
    assert data["queued_jobs"][0]["character_name"] == "Jc"
    assert data["queued_jobs"][0]["status"] == "claimed"


def test_background_jobs_admin_mounted_for_postgres_backend() -> None:
    from kokoro_link.api.app import create_app
    from kokoro_link.bootstrap.settings import AppSettings, ProcessSettings

    app = create_app(
        AppSettings(
            database_url="",
            process=ProcessSettings(
                role="api",
                background_shadow="",
                background_backend="postgres",
            ),
        ),
    )
    paths = {getattr(route, "path", "") for route in app.routes}
    assert "/api/v1/admin/background-jobs/stats" in paths
    assert "/api/v1/admin/background-jobs/dead" in paths
    assert "/api/v1/admin/background-jobs/{job_id}/redrive" in paths
