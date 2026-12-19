"""SQLAlchemy-backed ``MemoryRepositoryPort`` implementation."""

from collections.abc import Sequence
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import delete, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker

from kokoro_link.contracts.memory import (
    DecayCandidate,
    MemoryRepositoryPort,
    MemorySummary,
    NeighborProbeBatch,
    ScoredMemory,
    SimilarMemoryPair,
    WorldScope,
)
from kokoro_link.domain.entities.memory_item import (
    PLAYER_KNOWLEDGE_DISCLOSED,
    PLAYER_KNOWLEDGE_PRIVATE,
    MemoryItem,
)
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.persistence.models import MemoryItemRow
from kokoro_link.infrastructure.persistence.sa_memory_mapping import (
    item_to_row,
    row_to_item,
    row_to_item_without_tags_embedding,
    row_to_summary,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from kokoro_link.domain.value_objects.actor import ParticipantRef


def _apply_world_filter(stmt, world_scope: WorldScope):
    """Append the world-isolation predicate to a SELECT.

    See :data:`kokoro_link.contracts.memory.WorldScope` for the three
    sentinel values. Centralised here so query / query_semantic /
    list_all_for_character apply identical rules — divergence between
    them is exactly the kind of leak the review surfaced."""
    if world_scope == "all":
        return stmt
    if world_scope is None:
        return stmt.where(MemoryItemRow.world_id.is_(None))
    return stmt.where(
        or_(
            MemoryItemRow.world_id == world_scope,
            MemoryItemRow.world_id.is_(None),
        )
    )


def build_decay_candidates_stmt(character_id: str):
    """Build the lightweight SELECT used by memory decay screening.

    Selects only the four fields ``plan_decay`` inspects — never ``embedding``,
    ``tags_embedding``, or ``content`` — so decay never transfers vectors out
    of PostgreSQL.
    """
    return select(
        MemoryItemRow.id,
        MemoryItemRow.salience,
        MemoryItemRow.created_at,
        MemoryItemRow.access_count,
    ).where(MemoryItemRow.character_id == character_id)


def build_memory_items_no_tags_embedding_stmt(item_ids: Sequence[str]):
    """Build a SELECT for ``MemoryItem`` hydration omitting ``tags_embedding``."""
    return select(
        MemoryItemRow.id,
        MemoryItemRow.character_id,
        MemoryItemRow.conversation_id,
        MemoryItemRow.kind,
        MemoryItemRow.content,
        MemoryItemRow.salience,
        MemoryItemRow.tags,
        MemoryItemRow.created_at,
        MemoryItemRow.last_accessed_at,
        MemoryItemRow.access_count,
        MemoryItemRow.embedding,
        MemoryItemRow.participants_json,
        MemoryItemRow.world_id,
        MemoryItemRow.location,
        MemoryItemRow.audience,
        MemoryItemRow.player_knowledge,
    ).where(MemoryItemRow.id.in_(list(item_ids)))


def build_memory_page_stmt(
    character_id: str,
    *,
    kinds: Sequence[MemoryKind] | None = None,
    world_scope: WorldScope = "all",
    limit: int,
    before: datetime | None = None,
):
    """Build the SELECT behind the operator-facing memory browser.

    Two things about this statement are load-bearing.

    **It is a column list, not** ``select(MemoryItemRow)``. The entity
    carries ``embedding`` and ``tags_embedding``, two ``Vector(1024)``
    columns that the browse response never emits — it emits one boolean
    saying whether the first is populated. Selecting the entity meant
    Postgres serialising, and the driver plus ``_coerce_vector``
    deserialising, 2048 floats per row for a value the caller discards.
    On a character with 1567 memories that is ~3.2 million floats per
    listing. ``embedding IS NOT NULL`` answers the same question in the
    engine, so the vectors never move.

    **The cursor is keyset, not offset**: ``before`` is the ``created_at``
    of the last row the caller already holds, matched strictly older.
    Same convention as the feed (plan D8), so the ordering column and the
    cursor column are the same one and paging cannot drift under
    concurrent writes. Ties on ``created_at`` would still straddle a page
    boundary; ``MemoryItem.create`` stamps microsecond-precision UTC per
    row, so this is the feed's accepted trade-off rather than a new one.

    Kept module-level and side-effect-free so the column list can be
    asserted without a database.
    """
    stmt = select(
        MemoryItemRow.id,
        MemoryItemRow.character_id,
        MemoryItemRow.conversation_id,
        MemoryItemRow.kind,
        MemoryItemRow.content,
        MemoryItemRow.salience,
        MemoryItemRow.tags,
        MemoryItemRow.created_at,
        MemoryItemRow.last_accessed_at,
        MemoryItemRow.access_count,
        MemoryItemRow.embedding.is_not(None).label("has_embedding"),
    ).where(MemoryItemRow.character_id == character_id)
    if kinds:
        stmt = stmt.where(MemoryItemRow.kind.in_([k.value for k in kinds]))
    stmt = _apply_world_filter(stmt, world_scope)
    if before is not None:
        stmt = stmt.where(MemoryItemRow.created_at < before)
    return stmt.order_by(MemoryItemRow.created_at.desc()).limit(limit)


class SAMemoryRepository(MemoryRepositoryPort):
    def __init__(self, session_factory: sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def add(self, item: MemoryItem) -> MemoryItem:
        async with self._session_factory() as session:
            session.add(item_to_row(item))
            await session.commit()
        return item

    async def add_many(self, items: Sequence[MemoryItem]) -> list[MemoryItem]:
        if not items:
            return []
        async with self._session_factory() as session:
            session.add_all([item_to_row(item) for item in items])
            await session.commit()
        return list(items)

    async def query(
        self,
        character_id: str,
        *,
        kinds: Sequence[MemoryKind] | None = None,
        limit: int = 20,
        min_salience: float = 0.0,
        world_scope: WorldScope = "all",
    ) -> list[MemoryItem]:
        async with self._session_factory() as session:
            stmt = select(MemoryItemRow).where(MemoryItemRow.character_id == character_id)
            if kinds:
                stmt = stmt.where(MemoryItemRow.kind.in_([k.value for k in kinds]))
            if min_salience > 0.0:
                stmt = stmt.where(MemoryItemRow.salience >= min_salience)
            stmt = _apply_world_filter(stmt, world_scope)
            stmt = stmt.order_by(MemoryItemRow.created_at.desc()).limit(limit)
            result = await session.execute(stmt)
            rows = list(result.scalars().all())
        return [row_to_item(row) for row in rows]

    async def query_semantic(
        self,
        character_id: str,
        query_embedding: Sequence[float],
        *,
        kinds: Sequence[MemoryKind] | None = None,
        limit: int = 20,
        min_salience: float = 0.0,
        world_scope: WorldScope = "all",
    ) -> list[ScoredMemory]:
        vector = list(query_embedding)
        if not vector:
            return []
        async with self._session_factory() as session:
            # Two HNSW-backed queries (content + tags), merged in
            # Python by ``max(content_sim, tag_sim)`` per memory id.
            # Doing this as one SQL with ``GREATEST(content, tags)``
            # would force a sequential scan because neither HNSW
            # index can serve a non-monotonic ORDER BY — running them
            # separately keeps each query O(log n) at the cost of one
            # extra round-trip.
            content_dist = MemoryItemRow.embedding.cosine_distance(vector)
            content_stmt = (
                select(MemoryItemRow, content_dist.label("distance"))
                .where(
                    MemoryItemRow.character_id == character_id,
                    MemoryItemRow.embedding.is_not(None),
                )
            )
            tags_dist = MemoryItemRow.tags_embedding.cosine_distance(vector)
            tags_stmt = (
                select(MemoryItemRow, tags_dist.label("distance"))
                .where(
                    MemoryItemRow.character_id == character_id,
                    MemoryItemRow.tags_embedding.is_not(None),
                )
            )
            if kinds:
                kind_values = [k.value for k in kinds]
                content_stmt = content_stmt.where(
                    MemoryItemRow.kind.in_(kind_values)
                )
                tags_stmt = tags_stmt.where(
                    MemoryItemRow.kind.in_(kind_values)
                )
            if min_salience > 0.0:
                content_stmt = content_stmt.where(
                    MemoryItemRow.salience >= min_salience
                )
                tags_stmt = tags_stmt.where(
                    MemoryItemRow.salience >= min_salience
                )
            content_stmt = _apply_world_filter(content_stmt, world_scope)
            tags_stmt = _apply_world_filter(tags_stmt, world_scope)
            content_stmt = content_stmt.order_by(content_dist.asc()).limit(limit)
            tags_stmt = tags_stmt.order_by(tags_dist.asc()).limit(limit)
            content_rows = list((await session.execute(content_stmt)).all())
            tags_rows = list((await session.execute(tags_stmt)).all())

        # Merge by id, take max similarity. The first time we see a
        # row we capture it (both queries select the same row shape so
        # either copy is fine for ``row_to_item``); subsequent hits
        # only update the recorded similarity.
        merged: dict[str, tuple[MemoryItemRow, float]] = {}
        for row, dist in content_rows:
            merged[row.id] = (row, _similarity(dist))
        for row, dist in tags_rows:
            sim = _similarity(dist)
            existing = merged.get(row.id)
            if existing is None or sim > existing[1]:
                merged[row.id] = (existing[0] if existing else row, sim)
        ordered = sorted(merged.values(), key=lambda pair: pair[1], reverse=True)
        return [
            ScoredMemory(item=row_to_item(row), similarity=sim)
            for row, sim in ordered[:limit]
        ]

    async def list_all_for_character(
        self,
        character_id: str,
        *,
        kinds: Sequence[MemoryKind] | None = None,
        world_scope: WorldScope = "all",
    ) -> list[MemoryItem]:
        async with self._session_factory() as session:
            stmt = select(MemoryItemRow).where(
                MemoryItemRow.character_id == character_id
            )
            if kinds:
                stmt = stmt.where(
                    MemoryItemRow.kind.in_([k.value for k in kinds])
                )
            stmt = _apply_world_filter(stmt, world_scope)
            stmt = stmt.order_by(MemoryItemRow.created_at.desc())
            result = await session.execute(stmt)
            rows = list(result.scalars().all())
        return [row_to_item(row) for row in rows]

    async def list_page_for_character(
        self,
        character_id: str,
        *,
        kinds: Sequence[MemoryKind] | None = None,
        world_scope: WorldScope = "all",
        limit: int = 50,
        before: datetime | None = None,
    ) -> list[MemorySummary]:
        stmt = build_memory_page_stmt(
            character_id,
            kinds=kinds,
            world_scope=world_scope,
            limit=limit,
            before=before,
        )
        async with self._session_factory() as session:
            rows = list((await session.execute(stmt)).all())
        return [row_to_summary(row) for row in rows]

    async def count_for_character(self, character_id: str) -> int:
        from sqlalchemy import func

        async with self._session_factory() as session:
            stmt = select(func.count(MemoryItemRow.id)).where(
                MemoryItemRow.character_id == character_id
            )
            result = await session.execute(stmt)
            return int(result.scalar_one() or 0)

    async def delete_many(self, item_ids: Sequence[str]) -> int:
        ids = list(item_ids)
        if not ids:
            return 0
        async with self._session_factory() as session:
            count_stmt = select(MemoryItemRow.id).where(MemoryItemRow.id.in_(ids))
            existing = list((await session.execute(count_stmt)).scalars().all())
            if not existing:
                return 0
            await session.execute(
                delete(MemoryItemRow).where(MemoryItemRow.id.in_(existing))
            )
            await session.commit()
            return len(existing)

    async def delete_created_since(
        self, conversation_id: str, since,
    ) -> int:
        async with self._session_factory() as session:
            result = await session.execute(
                delete(MemoryItemRow).where(
                    MemoryItemRow.conversation_id == conversation_id,
                    MemoryItemRow.created_at >= since,
                )
            )
            await session.commit()
            return result.rowcount or 0

    async def items_without_embedding(
        self,
        *,
        limit: int = 100,
        character_id: str | None = None,
    ) -> list[MemoryItem]:
        async with self._session_factory() as session:
            stmt = select(MemoryItemRow).where(MemoryItemRow.embedding.is_(None))
            if character_id is not None:
                stmt = stmt.where(MemoryItemRow.character_id == character_id)
            stmt = stmt.order_by(MemoryItemRow.created_at.asc()).limit(limit)
            result = await session.execute(stmt)
            rows = list(result.scalars().all())
        return [row_to_item(row) for row in rows]

    async def update_embedding(
        self,
        item_id: str,
        embedding: Sequence[float],
    ) -> None:
        values = list(embedding)
        if not values:
            return
        async with self._session_factory() as session:
            stmt = (
                update(MemoryItemRow)
                .where(MemoryItemRow.id == item_id)
                .values(embedding=values)
            )
            await session.execute(stmt)
            await session.commit()

    async def update_tags_embedding(
        self,
        item_id: str,
        embedding: Sequence[float],
    ) -> None:
        values = list(embedding)
        if not values:
            return
        async with self._session_factory() as session:
            stmt = (
                update(MemoryItemRow)
                .where(MemoryItemRow.id == item_id)
                .values(tags_embedding=values)
            )
            await session.execute(stmt)
            await session.commit()

    async def items_pending_tag_embedding(
        self,
        *,
        limit: int = 100,
        character_id: str | None = None,
    ) -> list[MemoryItem]:
        async with self._session_factory() as session:
            # ``tags`` is a JSON-encoded text column. The ``tags_embedding``
            # backfill skips rows where the JSON parses to ``[]`` — those
            # have nothing to embed. Cheap server-side check via the
            # JSONB-style ``::jsonb`` cast and array length, falling back
            # to a Python-side filter for portability across the
            # in-memory repo's behaviour.
            stmt = (
                select(MemoryItemRow)
                .where(
                    MemoryItemRow.tags_embedding.is_(None),
                    MemoryItemRow.tags != "[]",
                    MemoryItemRow.tags != "",
                )
            )
            if character_id is not None:
                stmt = stmt.where(MemoryItemRow.character_id == character_id)
            stmt = stmt.order_by(MemoryItemRow.created_at.asc()).limit(limit)
            result = await session.execute(stmt)
            rows = list(result.scalars().all())
        return [row_to_item(row) for row in rows]

    async def delete_for_character(self, character_id: str) -> int:
        async with self._session_factory() as session:
            count_stmt = select(MemoryItemRow.id).where(MemoryItemRow.character_id == character_id)
            count = len(list((await session.execute(count_stmt)).scalars().all()))
            if count == 0:
                return 0
            await session.execute(delete(MemoryItemRow).where(MemoryItemRow.character_id == character_id))
            await session.commit()
            return count

    async def get(self, item_id: str) -> MemoryItem | None:
        async with self._session_factory() as session:
            row = await session.get(MemoryItemRow, item_id)
            if row is None:
                return None
            return row_to_item(row)

    async def update_fields(
        self,
        item_id: str,
        *,
        content: str | None = None,
        salience: float | None = None,
        tags: Sequence[str] | None = None,
        participants: Sequence["ParticipantRef"] | None = None,
    ) -> MemoryItem | None:
        import json

        async with self._session_factory() as session:
            row = await session.get(MemoryItemRow, item_id)
            if row is None:
                return None
            if content is not None:
                trimmed = content.strip()
                if not trimmed:
                    raise ValueError("Memory content must be non-empty")
                if trimmed != row.content:
                    row.content = trimmed
                    # Stale embedding — clear so re-embed happens later.
                    row.embedding = None
            if salience is not None:
                row.salience = max(0.0, min(1.0, float(salience)))
            if tags is not None:
                row.tags = json.dumps(list(tags))
            if participants is not None:
                # Structural reconcile only — the coherence self-heal fixes
                # an operator ref's display name without touching content.
                row.participants_json = json.dumps(
                    [p.to_dict() for p in participants], ensure_ascii=False,
                )
            await session.commit()
            await session.refresh(row)
            return row_to_item(row)

    async def mark_disclosed(
        self, character_id: str, item_ids: Sequence[str],
    ) -> tuple[str, ...]:
        """KB8 flip — see :meth:`MemoryRepositoryPort.mark_disclosed`.

        One conditional UPDATE, and the condition is the whole point:
        ``player_knowledge == 'private'`` in the WHERE clause makes the
        transition atomic against a concurrent flip from another channel
        (the same memory can be told in chat and shown on a viewed feed
        post in the same minute). Whichever statement lands first matches
        the predicate and reports the id; the loser matches nothing and
        reports nothing, so the returned ids are the real transitions
        rather than both callers each claiming one.

        ``RETURNING`` gives that answer without a second read. It is
        supported by Postgres (production) and by SQLite ≥ 3.35 (the
        test/self-host path), which are the only two backends this
        repository is wired against.
        """
        wanted = [item_id for item_id in item_ids if item_id]
        if not wanted:
            return ()
        async with self._session_factory() as session:
            stmt = (
                update(MemoryItemRow)
                .where(
                    MemoryItemRow.id.in_(wanted),
                    MemoryItemRow.character_id == character_id,
                    MemoryItemRow.player_knowledge == PLAYER_KNOWLEDGE_PRIVATE,
                )
                .values(player_knowledge=PLAYER_KNOWLEDGE_DISCLOSED)
                .returning(MemoryItemRow.id)
            )
            result = await session.execute(stmt)
            flipped = tuple(result.scalars().all())
            await session.commit()
            return flipped

    async def touch(self, item_id: str) -> None:
        async with self._session_factory() as session:
            stmt = (
                update(MemoryItemRow)
                .where(MemoryItemRow.id == item_id)
                .values(
                    last_accessed_at=datetime.now(timezone.utc),
                    access_count=MemoryItemRow.access_count + 1,
                )
            )
            await session.execute(stmt)
            await session.commit()

    async def list_decay_candidates(
        self, character_id: str,
    ) -> list[DecayCandidate]:
        stmt = build_decay_candidates_stmt(character_id)
        async with self._session_factory() as session:
            result = await session.execute(stmt)
            rows = result.all()
        candidates: list[DecayCandidate] = []
        for row in rows:
            created_at = row.created_at
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            candidates.append(
                DecayCandidate(
                    id=row.id,
                    salience=float(row.salience),
                    created_at=created_at,
                    access_count=int(row.access_count),
                )
            )
        return candidates

    async def get_by_ids(
        self,
        item_ids: Sequence[str],
        *,
        include_tags_embedding: bool = False,
    ) -> list[MemoryItem]:
        wanted = [item_id for item_id in item_ids if item_id]
        if not wanted:
            return []
        async with self._session_factory() as session:
            if include_tags_embedding:
                stmt = select(MemoryItemRow).where(MemoryItemRow.id.in_(wanted))
                result = await session.execute(stmt)
                return [row_to_item(row) for row in result.scalars().all()]
            stmt = build_memory_items_no_tags_embedding_stmt(wanted)
            result = await session.execute(stmt)
            return [row_to_item_without_tags_embedding(row) for row in result.all()]

    async def find_similar_pairs_for_candidates(
        self,
        character_id: str,
        *,
        similarity_threshold: float,
        max_candidates: int | None = None,
        cursor_created_at: datetime | None = None,
        k_neighbors: int = 15,
    ) -> NeighborProbeBatch | None:
        """Probe PostgreSQL ``pgvector`` HNSW index with bound parameters.

        Uses one bound-parameter query per candidate rather than a correlated
        ``CROSS JOIN LATERAL`` because live ``EXPLAIN ANALYZE`` on pgvector
        0.8.7 showed correlated LATERAL falls back to ``Seq Scan`` (~82 ms/row)
        whereas bound-parameter ``ORDER BY embedding <=> :vec LIMIT :k`` uses
        ``ix_memory_items_embedding_hnsw`` (~47 ms/probe).
        """
        async with self._session_factory() as session:
            bind = session.get_bind()
            if bind is None or bind.dialect.name != "postgresql":
                return None

            cand_stmt = select(
                MemoryItemRow.id,
                MemoryItemRow.kind,
                MemoryItemRow.created_at,
                MemoryItemRow.embedding,
            ).where(
                MemoryItemRow.character_id == character_id,
                MemoryItemRow.embedding.is_not(None),
            )
            if cursor_created_at is not None:
                cursor_utc = (
                    cursor_created_at
                    if cursor_created_at.tzinfo is not None
                    else cursor_created_at.replace(tzinfo=timezone.utc)
                )
                cand_stmt = cand_stmt.where(
                    MemoryItemRow.created_at < cursor_utc,
                )
            cand_stmt = cand_stmt.order_by(
                MemoryItemRow.created_at.desc(),
                MemoryItemRow.id.desc(),
            )
            if max_candidates is not None:
                cand_stmt = cand_stmt.limit(max_candidates + 1)

            cand_result = await session.execute(cand_stmt)
            rows = list(cand_result.all())
            has_more = max_candidates is not None and len(rows) > max_candidates
            if max_candidates is not None:
                rows = rows[:max_candidates]
            if not rows:
                return NeighborProbeBatch(
                    pairs=[],
                    probed_count=0,
                    has_more_candidates=False,
                    next_cursor_created_at=None,
                )

            next_cursor = rows[-1].created_at
            if next_cursor.tzinfo is None:
                next_cursor = next_cursor.replace(tzinfo=timezone.utc)

            try:
                async with session.begin_nested():
                    await session.execute(
                        text("SET LOCAL hnsw.iterative_scan = relaxed_order"),
                    )
            except Exception:
                # Older pgvector versions without iterative_scan stay functional.
                pass

            seen_edges: set[tuple[str, str]] = set()
            pairs: list[SimilarMemoryPair] = []
            max_distance = 1.0 - float(similarity_threshold)
            probe_limit = max(2, int(k_neighbors))

            for cand in rows:
                dist_expr = MemoryItemRow.embedding.cosine_distance(cand.embedding)
                probe_stmt = (
                    select(MemoryItemRow.id, dist_expr.label("distance"))
                    .where(
                        MemoryItemRow.character_id == character_id,
                        MemoryItemRow.kind == cand.kind,
                        MemoryItemRow.embedding.is_not(None),
                    )
                    .order_by(dist_expr)
                    .limit(probe_limit)
                )
                probe_result = await session.execute(probe_stmt)
                kind_enum = MemoryKind.from_string(cand.kind)
                for neighbor_id, distance in probe_result.all():
                    if neighbor_id == cand.id or distance is None:
                        continue
                    dist_val = float(distance)
                    if dist_val > max_distance:
                        continue
                    edge_key = (
                        (cand.id, neighbor_id)
                        if cand.id < neighbor_id
                        else (neighbor_id, cand.id)
                    )
                    if edge_key in seen_edges:
                        continue
                    seen_edges.add(edge_key)
                    pairs.append(
                        SimilarMemoryPair(
                            id_a=edge_key[0],
                            id_b=edge_key[1],
                            kind=kind_enum,
                            similarity=1.0 - dist_val,
                        )
                    )

            return NeighborProbeBatch(
                pairs=pairs,
                probed_count=len(rows),
                has_more_candidates=has_more,
                next_cursor_created_at=next_cursor,
            )


def _similarity(distance: float | None) -> float:
    """Convert pgvector cosine distance (0-2) to similarity (-1..1)."""
    if distance is None:
        return 0.0
    try:
        return 1.0 - float(distance)
    except (TypeError, ValueError):
        return 0.0
