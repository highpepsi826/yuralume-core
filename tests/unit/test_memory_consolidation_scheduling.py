"""Unit tests for scheduled memory consolidation & pgvector HNSW path (PF-28)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from kokoro_link.application.services.auto_consolidation_trigger import (
    DEFAULT_CONTINUATION_COOLDOWN,
    AutoConsolidationTrigger,
    ConsolidationTriggerResult,
)
from kokoro_link.application.services.due_job_handlers import (
    MEMORY_CONSOLIDATION_CONTINUATION_DELAY_SECONDS,
    MEMORY_CONSOLIDATION_MAX_CONTINUATION_BATCHES,
    CharacterKindHandler,
)
from kokoro_link.application.services.due_job_scheduler import NextDueCalculator
from kokoro_link.application.services.memory_consolidation_service import (
    MemoryConsolidationService,
    _cluster_pairs_by_kind,
    _order_clusters_round_robin,
)
from kokoro_link.contracts.due_jobs import (
    MEMORY_CONSOLIDATION_KIND,
    JobCapability,
    character_chain_kinds,
    kind_spec,
)
from kokoro_link.contracts.memory import (
    DecayCandidate,
    NeighborProbeBatch,
    SimilarMemoryPair,
)
from kokoro_link.contracts.memory_consolidator import MergeProposal
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.memory.in_memory import InMemoryMemoryRepository
from kokoro_link.infrastructure.persistence.sa_memory_repository import (
    build_decay_candidates_stmt,
    build_memory_items_no_tags_embedding_stmt,
)
from kokoro_link.infrastructure.repositories.in_memory_characters import (
    InMemoryCharacterRepository,
)


class _StubConsolidator:
    def __init__(self) -> None:
        self.merged_clusters: list[list[str]] = []

    async def merge(self, cluster, **_: object):
        self.merged_clusters.append([item.id for item in cluster])
        return MergeProposal(
            kind=cluster[0].kind,
            content=f"merged {len(cluster)}",
            salience=0.8,
            tags=("merged",),
        )


class _StubEmbedder:
    is_operational = True

    async def embed(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0]

    async def embed_many(self, texts) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in texts]


class _FakePgMemoryRepo:
    def __init__(self, items: dict[str, MemoryItem], batch: NeighborProbeBatch) -> None:
        self._items = items
        self._batch = batch
        self.decay_calls = 0
        self.list_all_calls = 0
        self.get_by_ids_calls: list[tuple[list[str], bool]] = []
        self.deleted_ids: list[str] = []
        self.added_items: list[MemoryItem] = []

    async def list_decay_candidates(self, character_id: str) -> list[DecayCandidate]:
        self.decay_calls += 1
        return [
            DecayCandidate(
                id=it.id,
                salience=it.salience,
                created_at=it.created_at,
                access_count=it.access_count,
            )
            for it in self._items.values()
            if it.character_id == character_id
        ]

    async def list_all_for_character(self, character_id: str, **_: object):
        self.list_all_calls += 1
        return [it for it in self._items.values() if it.character_id == character_id]

    async def find_similar_pairs_for_candidates(
        self, character_id: str, **_: object
    ) -> NeighborProbeBatch | None:
        return self._batch

    async def get_by_ids(
        self, item_ids, *, include_tags_embedding: bool = False
    ) -> list[MemoryItem]:
        self.get_by_ids_calls.append((list(item_ids), include_tags_embedding))
        return [self._items[i] for i in item_ids if i in self._items]

    async def add_many(self, items) -> list[MemoryItem]:
        self.added_items.extend(items)
        return list(items)

    async def delete_many(self, item_ids) -> int:
        ids = list(item_ids)
        self.deleted_ids.extend(ids)
        for i in ids:
            self._items.pop(i, None)
        return len(ids)

    async def count_for_character(self, character_id: str) -> int:
        return sum(1 for it in self._items.values() if it.character_id == character_id)


def _mem(mid: str, kind: MemoryKind, *, created_at: datetime | None = None, salience: float = 0.6) -> MemoryItem:
    return MemoryItem(
        id=mid,
        character_id="c1",
        conversation_id="conv1",
        kind=kind,
        content=f"content {mid}",
        salience=salience,
        tags=(),
        created_at=created_at or datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc),
        last_accessed_at=None,
        access_count=0,
        embedding=(1.0, 0.0, 0.0),
        tags_embedding=(0.0, 1.0, 0.0),
    )


def test_decay_stmt_omits_vector_and_content_columns() -> None:
    stmt = build_decay_candidates_stmt("c1")
    col_names = {col["name"] for col in stmt.column_descriptions}
    assert col_names == {"id", "salience", "created_at", "access_count"}
    assert "embedding" not in col_names
    assert "tags_embedding" not in col_names
    assert "content" not in col_names


def test_get_by_ids_stmt_omits_tags_embedding() -> None:
    stmt = build_memory_items_no_tags_embedding_stmt(["m1", "m2"])
    col_names = {col["name"] for col in stmt.column_descriptions}
    assert "embedding" in col_names
    assert "tags_embedding" not in col_names


def test_round_robin_ordering_prevents_kind_starvation() -> None:
    clusters = {
        "episodic": [["e1", "e2", "e3"], ["e4", "e5"], ["e6", "e7"]],
        "relationship": [["r1", "r2"]],
        "semantic": [["s1", "s2"]],
    }
    ordered = _order_clusters_round_robin(clusters)
    assert [k for k, _ in ordered[:3]] == ["episodic", "relationship", "semantic"]
    assert ordered[0][1] == ["e1", "e2", "e3"]


def test_memory_consolidation_kind_registered_correctly() -> None:
    spec = kind_spec(MEMORY_CONSOLIDATION_KIND)
    assert spec is not None
    assert spec.priority == 5
    assert spec.capability == JobCapability.LLM
    assert spec.base_interval_seconds == 21_600.0
    assert MEMORY_CONSOLIDATION_KIND in character_chain_kinds()


@pytest.mark.asyncio
async def test_pg_neighbor_path_avoids_list_all_and_sets_has_more() -> None:
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    cursor_next = now - timedelta(hours=2)
    items = {
        "e1": _mem("e1", MemoryKind.EPISODIC, created_at=now),
        "e2": _mem("e2", MemoryKind.EPISODIC, created_at=now),
        "e3": _mem("e3", MemoryKind.EPISODIC, created_at=now),
        "e4": _mem("e4", MemoryKind.EPISODIC, created_at=now),
        "r1": _mem("r1", MemoryKind.RELATIONSHIP, created_at=now),
        "r2": _mem("r2", MemoryKind.RELATIONSHIP, created_at=now),
        "old": _mem("old", MemoryKind.EPISODIC, created_at=now - timedelta(days=120), salience=0.1),
    }
    batch = NeighborProbeBatch(
        pairs=[
            SimilarMemoryPair("e1", "e2", MemoryKind.EPISODIC, 0.9),
            SimilarMemoryPair("e3", "e4", MemoryKind.EPISODIC, 0.9),
            SimilarMemoryPair("r1", "r2", MemoryKind.RELATIONSHIP, 0.92),
            SimilarMemoryPair("old", "e1", MemoryKind.EPISODIC, 0.95),
        ],
        probed_count=6,
        has_more_candidates=True,
        next_cursor_created_at=cursor_next,
    )
    repo = _FakePgMemoryRepo(items, batch)
    consolidator = _StubConsolidator()
    service = MemoryConsolidationService(
        memory_repository=repo,  # type: ignore[arg-type]
        consolidator=consolidator,  # type: ignore[arg-type]
        embedder=_StubEmbedder(),  # type: ignore[arg-type]
    )

    report = await service.consolidate(
        "c1", max_clusters=2, max_candidates=100, cursor_created_at=now,
    )

    assert repo.decay_calls == 1
    assert repo.list_all_calls == 0
    assert "old" in repo.deleted_ids
    assert all(include_tags is False for _, include_tags in repo.get_by_ids_calls)
    assert report.clusters_found == 3
    assert report.clusters_merged == 2
    assert report.has_more is True
    # More clusters remain in the same window → re-run same cursor first.
    assert report.next_cursor_created_at == now


@pytest.mark.asyncio
async def test_pg_neighbor_path_advances_cursor_when_all_clusters_merged() -> None:
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    cursor_next = now - timedelta(hours=3)
    items = {
        "e1": _mem("e1", MemoryKind.EPISODIC, created_at=now),
        "e2": _mem("e2", MemoryKind.EPISODIC, created_at=now),
    }
    batch = NeighborProbeBatch(
        pairs=[SimilarMemoryPair("e1", "e2", MemoryKind.EPISODIC, 0.9)],
        probed_count=2,
        has_more_candidates=True,
        next_cursor_created_at=cursor_next,
    )
    repo = _FakePgMemoryRepo(items, batch)
    service = MemoryConsolidationService(
        memory_repository=repo,  # type: ignore[arg-type]
        consolidator=_StubConsolidator(),  # type: ignore[arg-type]
        embedder=_StubEmbedder(),  # type: ignore[arg-type]
    )

    report = await service.consolidate("c1", max_clusters=20, max_candidates=100)
    assert report.clusters_merged == 1
    assert report.has_more is True
    assert report.next_cursor_created_at == cursor_next


@pytest.mark.asyncio
async def test_in_memory_fallback_runs_clustering_in_thread() -> None:
    repo = InMemoryMemoryRepository()
    await repo.add_many([
        _mem("m1", MemoryKind.EPISODIC),
        _mem("m2", MemoryKind.EPISODIC),
    ])
    service = MemoryConsolidationService(
        memory_repository=repo,
        consolidator=_StubConsolidator(),  # type: ignore[arg-type]
        embedder=_StubEmbedder(),  # type: ignore[arg-type]
    )

    with patch(
        "kokoro_link.application.services.memory_consolidation_service.asyncio.to_thread",
        wraps=asyncio.to_thread,
    ) as spy:
        report = await service.consolidate("c1")

    assert spy.await_count == 1
    assert report.clusters_merged == 1


@pytest.mark.asyncio
async def test_trigger_continuation_uses_short_cooldown_and_skips_threshold() -> None:
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    clock_box = [now]
    chars = InMemoryCharacterRepository(clock=lambda: clock_box[0])
    seen_cooldowns: list[timedelta] = []
    orig_claim = chars.claim_consolidation_slot

    async def tracking_claim(char_id: str, *, cooldown: timedelta) -> bool:
        seen_cooldowns.append(cooldown)
        return await orig_claim(char_id, cooldown=cooldown)

    chars.claim_consolidation_slot = tracking_claim  # type: ignore[method-assign]

    service = SimpleNamespace(
        consolidate=AsyncMock(
            return_value=SimpleNamespace(
                decayed=0,
                clusters_merged=5,
                memories_after=10,
                has_more=True,
                next_cursor_created_at=now - timedelta(hours=1),
            )
        )
    )
    mem_repo = SimpleNamespace(count_for_character=AsyncMock(return_value=10))
    trigger = AutoConsolidationTrigger(
        memory_repository=mem_repo,  # type: ignore[arg-type]
        consolidation_service=service,  # type: ignore[arg-type]
        character_repository=chars,
        threshold=200,
        cooldown=timedelta(hours=6),
    )

    res = await trigger.run_scheduled_batch(
        "c1", cursor_created_at=now, is_continuation=True,
    )
    assert res.ran is True
    assert res.has_more is True
    assert seen_cooldowns == [DEFAULT_CONTINUATION_COOLDOWN]
    mem_repo.count_for_character.assert_not_awaited()


class _FakeQueue:
    def __init__(self) -> None:
        self.specs = []

    async def enqueue(self, spec, *, now=None):
        self.specs.append(spec)
        return f"job-{len(self.specs)}"


@pytest.mark.asyncio
async def test_handler_schedules_30s_continuation_and_trips_circuit_breaker() -> None:
    base = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    cursor_dt = base - timedelta(hours=2)
    queue = _FakeQueue()
    calls = []

    class _Executor:
        async def subscription_allows(self, character) -> bool:
            return True

        async def step_memory_consolidation(
            self, character, *, cursor_created_at=None, is_continuation=False
        ):
            calls.append((cursor_created_at, is_continuation))
            return ConsolidationTriggerResult(
                ran=True,
                has_more=True,
                next_cursor_created_at=cursor_dt,
                clusters_merged=20,
            )

    char = SimpleNamespace(
        id="c1",
        user_id="u1",
        frozen=False,
        subscription_locked=False,
        created_at=base - timedelta(days=10),
        state=SimpleNamespace(last_active_at=base),
    )
    from kokoro_link.domain.value_objects.account_runtime_profile import (
        DEFAULT_ACCOUNT_RUNTIME_PROFILE,
    )

    class _PermissiveResolver:
        async def resolve_for_operator(self, operator_id: str):
            return DEFAULT_ACCOUNT_RUNTIME_PROFILE

    handler = CharacterKindHandler(
        executor=_Executor(),  # type: ignore[arg-type]
        queue=queue,  # type: ignore[arg-type]
        next_due_calculator=NextDueCalculator(resolver=_PermissiveResolver()),  # type: ignore[arg-type]
        epoch_provider=lambda: 7,
    )

    # First run with has_more=True → schedules +30s continuation batch 1
    res1 = await handler.handle(
        char,  # type: ignore[arg-type]
        MEMORY_CONSOLIDATION_KIND,
        now=base,
        logical_slot="s1",
        fencing_epoch=7,
        payload={"character_id": "c1"},
    )
    assert res1.executed is True
    assert res1.next_enqueued is True
    assert calls[0] == (None, False)
    spec1 = queue.specs[0]
    assert spec1.due_at == base + timedelta(
        seconds=MEMORY_CONSOLIDATION_CONTINUATION_DELAY_SECONDS
    )
    assert spec1.idempotency_key.endswith(":cont:1")
    assert spec1.payload["continuation_batch"] == 1
    assert spec1.payload["cursor_created_at"] == cursor_dt.isoformat()

    # Final allowed continuation batch → circuit breaker stops burst, returns to 6h cadence
    res2 = await handler.handle(
        char,  # type: ignore[arg-type]
        MEMORY_CONSOLIDATION_KIND,
        now=base,
        logical_slot="s2",
        fencing_epoch=7,
        payload={
            "character_id": "c1",
            "continuation_batch": MEMORY_CONSOLIDATION_MAX_CONTINUATION_BATCHES - 1,
            "cursor_created_at": cursor_dt.isoformat(),
        },
    )
    assert res2.next_enqueued is True
    assert calls[1] == (cursor_dt, True)
    spec2 = queue.specs[1]
    assert "continuation_batch" not in spec2.payload
    assert spec2.due_at == base + timedelta(hours=6)


def test_cluster_pairs_excludes_decayed_ids() -> None:
    pairs = [
        SimilarMemoryPair("a", "b", MemoryKind.EPISODIC, 0.9),
        SimilarMemoryPair("b", "c", MemoryKind.EPISODIC, 0.9),
    ]
    res = _cluster_pairs_by_kind(pairs, excluded_ids={"b"}, min_cluster_size=2)
    assert res == {}


def test_chat_service_maybe_auto_consolidate_is_noop() -> None:
    from kokoro_link.application.services.chat_service import ChatService

    trigger = SimpleNamespace(maybe_trigger=AsyncMock(return_value=True))
    fake_self = SimpleNamespace(
        _auto_consolidation_trigger=trigger,
        _schedule_background=AsyncMock(),
    )
    ChatService._maybe_auto_consolidate(fake_self, "c1")  # type: ignore[arg-type]
    fake_self._schedule_background.assert_not_called()
    trigger.maybe_trigger.assert_not_awaited()
