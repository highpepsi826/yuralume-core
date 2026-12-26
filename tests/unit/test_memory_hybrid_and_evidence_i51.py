"""Tests for I-51 hybrid memory recall, embed timeout/cache, hard-fact evidence guard, and NSFW-safe pinned excerpts."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kokoro_link.api.dependencies import get_container, get_current_user_id
from kokoro_link.api.routes.pinned_excerpts import router as pinned_excerpts_router
from kokoro_link.application.services import chat_service as chat_service_mod
from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.application.services.pinned_memory_store import (
    MAX_PINNED_EXCERPT_CHARS,
    MAX_PINNED_EXCERPTS,
    PinnedMemoryExcerpt,
    add_pinned_excerpt,
    delete_pinned_excerpt,
    filter_pinned_excerpts_for_tolerance,
    read_pinned_excerpts,
    render_pinned_memory_lines,
)
from kokoro_link.contracts.memory import ScoredMemory
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.value_objects.content_flow import (
    CONTENT_TOLERANCE_COMMUNITY,
    CONTENT_TOLERANCE_FRONTIER,
)
from kokoro_link.domain.value_objects.memory_kind import MemoryKind
from kokoro_link.infrastructure.memory.lexical_ranker import (
    extract_terms,
    score_lexical_candidates,
)
from kokoro_link.infrastructure.memory.ranker import (
    rank_hybrid,
    rank_lexical_fallback,
)
from kokoro_link.infrastructure.post_turn import llm_processor as llm_proc_mod
from kokoro_link.infrastructure.prompt.sections.state import _memory


def _make_memory(
    mem_id: str,
    content: str,
    *,
    salience: float = 0.5,
    hours_ago: float = 48.0,
    tags: tuple[str, ...] = (),
    now: datetime | None = None,
) -> MemoryItem:
    ref = now or datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    return MemoryItem(
        id=mem_id,
        character_id="char-1",
        conversation_id="conv-1",
        kind=MemoryKind.EPISODIC,
        content=content,
        salience=salience,
        created_at=ref - timedelta(hours=hours_ago),
        tags=list(tags),
    )


class _FakeKVRepo:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str) -> None:
        self.data[key] = value


# ---------------------------------------------------------------------------
# (a) _embed_query 2.5s timeout + 120s LRU cache
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_embed_query_caches_and_times_out(monkeypatch):
    monkeypatch.setattr(chat_service_mod, "_QUERY_EMBED_TIMEOUT_SECONDS", 0.05)
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        chat_service_mod,
        "event",
        lambda name, **kw: events.append((name, kw)),
    )

    calls = 0

    class _CountingEmbedder:
        async def embed(self, text: str) -> list[float]:
            nonlocal calls
            calls += 1
            return [1.0, 2.0, float(calls)]

    svc = object.__new__(ChatService)
    svc._embedder = _CountingEmbedder()
    svc._query_embed_cache = OrderedDict()

    first = await svc._embed_query("  Hello   World ")
    second = await svc._embed_query("hello world")
    assert first == second == [1.0, 2.0, 1.0]
    assert calls == 1

    class _SlowEmbedder:
        async def embed(self, text: str) -> list[float]:
            await asyncio.sleep(0.5)
            return [9.0]

    svc._embedder = _SlowEmbedder()
    timed_out = await svc._embed_query("slow query")
    assert timed_out is None
    assert any(name == "memory.query_embed_timeout" for name, _ in events)


# ---------------------------------------------------------------------------
# (b) lexical_ranker: Han 2-grams, ASCII codes, synonym expansion, stopwords
# ---------------------------------------------------------------------------


def test_lexical_ranker_tokens_synonyms_and_scoring():
    terms = extract_terms("我們記得暗號是 K9427 嗎", expand_synonyms=True)
    assert "我們" not in terms  # stopword filtered
    assert "k9427" in terms
    assert "暗號" in terms
    assert "口令" in terms  # synonym expanded

    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    m_code = _make_memory("m-code", "約定的口令是 K9427，不要忘記", now=now)
    m_noise = _make_memory("m-noise", "今天天氣不錯，一起散步喝咖啡", now=now)
    scores, ranks = score_lexical_candidates([m_noise, m_code], "請問暗號 K9427 是什麼")
    assert ranks["m-code"] == 0
    assert scores["m-code"] > scores.get("m-noise", 0.0)


# ---------------------------------------------------------------------------
# (c) rank_hybrid lexical RRF boost preserving F-31 24h reserve + fallback
# ---------------------------------------------------------------------------


def test_rank_hybrid_lexical_boost_preserves_f31_reserve():
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    # 4 filler semantic candidates that outrank the passcode without lexical boost
    cands: list[ScoredMemory | MemoryItem] = [
        ScoredMemory(
            item=_make_memory(f"sem-{i}", f"泛泛的聊天回憶 {i}", salience=0.5, hours_ago=72, now=now),
            similarity=0.50 - i * 0.02,
        )
        for i in range(4)
    ]
    # 1 exact passcode memory that is a semantic near-miss
    exact = _make_memory("exact-code", "保險箱編號 ZQ-8841 放在抽屜裡", salience=0.45, hours_ago=120, now=now)
    cands.append(ScoredMemory(item=exact, similarity=0.30))
    # 1 recent high-salience F-31 reserve item (within 24h, salience >= 0.70)
    recent_hi = _make_memory("recent-hi", "剛說好明早去醫院複診", salience=0.90, hours_ago=2, now=now)
    cands.append(recent_hi)

    picked = rank_hybrid(
        cands,
        top_k=4,
        now=now,
        reserved_recent_slots=1,
        recent_window_hours=24.0,
        recent_min_salience=0.70,
        query_text="保險箱編號 ZQ-8841 在哪",
    )
    ids = [m.id for m in picked]
    assert "recent-hi" in ids  # F-31 reserve preserved
    assert "exact-code" in ids  # lexical RRF boost (0.12) lifted exact passcode


def test_rank_lexical_fallback_prefers_exact_match():
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    m_hit = _make_memory("hit", "密碼是 A7-319 記在藍皮書", salience=0.4, hours_ago=200, now=now)
    m_hi_unrelated = _make_memory("other", "去海邊看夕陽很開心", salience=0.8, hours_ago=48, now=now)
    ranked = rank_lexical_fallback(
        [m_hi_unrelated, m_hit],
        query_text="請問密碼 A7-319",
        top_k=2,
        now=now,
    )
    assert ranked[0].id == "hit"


# ---------------------------------------------------------------------------
# (d) post_turn hard_fact verbatim evidence guard
# ---------------------------------------------------------------------------


def test_post_turn_hard_fact_evidence_guard(monkeypatch):
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        llm_proc_mod,
        "diag_event",
        lambda name, **kw: events.append((name, kw)),
    )

    user_msg = "我的門禁卡編號是 B-204"
    assistant_msg = "好，我記住了 B-204。"

    # Verified hard_fact keeps salience
    verified_item = llm_proc_mod._payload_to_item(
        {
            "kind": "semantic",
            "content": "門禁卡編號是 B-204",
            "salience": 0.9,
            "fact_type": "hard_fact",
            "evidence_quote": "B-204",
        },
        character_id="char-1",
        conversation_id="conv-1",
        user_message=user_msg,
        assistant_message=assistant_msg,
    )
    assert verified_item is not None
    assert verified_item.salience == pytest.approx(0.9)

    # Unverified hard_fact is capped to <= 0.45 and emits event
    unverified_item = llm_proc_mod._payload_to_item(
        {
            "kind": "semantic",
            "content": "門禁卡編號是 X-999",
            "salience": 0.92,
            "fact_type": "hard_fact",
            "evidence_quote": "X-999",
        },
        character_id="char-1",
        conversation_id="conv-1",
        user_message=user_msg,
        assistant_message=assistant_msg,
    )
    assert unverified_item is not None
    assert unverified_item.salience <= 0.45
    assert any(name == "memory.evidence_unverified" for name, _ in events)

    # Episodic without evidence_quote keeps salience untouched
    episodic_item = llm_proc_mod._payload_to_item(
        {
            "kind": "episodic",
            "content": "我們輕鬆聊了一下今天的計畫",
            "salience": 0.72,
            "fact_type": "event",
        },
        character_id="char-1",
        conversation_id="conv-1",
        user_message=user_msg,
        assistant_message=assistant_msg,
    )
    assert episodic_item is not None
    assert episodic_item.salience == pytest.approx(0.72)


# ---------------------------------------------------------------------------
# (e) pinned_excerpts CRUD, cap 3 / 200 chars, STRICT NSFW isolation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pinned_excerpts_store_caps_and_nsfw_isolation():
    repo = _FakeKVRepo()
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)

    for i in range(MAX_PINNED_EXCERPTS):
        _, items = await add_pinned_excerpt(
            repo,
            "char-1",
            content=f"safe note {i}" + ("x" * 250),
            source_message_id=f"m-{i}",
            content_mode="nsfw" if i == 1 else "normal",
            now=now,
        )
    assert len(items) == MAX_PINNED_EXCERPTS
    assert all(len(x.content) <= MAX_PINNED_EXCERPT_CHARS for x in items)

    # 4th insert rejected
    with pytest.raises(ValueError):
        await add_pinned_excerpt(repo, "char-1", content="fourth", now=now)

    # Strict NSFW isolation on frontier/NORMAL turns
    loaded = await read_pinned_excerpts(repo, "char-1")
    frontier_visible = filter_pinned_excerpts_for_tolerance(
        loaded, content_tolerance=CONTENT_TOLERANCE_FRONTIER,
    )
    assert len(frontier_visible) == 2
    assert all(x.content_mode != "nsfw" for x in frontier_visible)

    community_visible = filter_pinned_excerpts_for_tolerance(
        loaded, content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
    )
    assert len(community_visible) == 3

    frontier_lines = render_pinned_memory_lines(
        loaded, content_tolerance=CONTENT_TOLERANCE_FRONTIER,
    )
    assert not any("safe note 1" in line for line in frontier_lines)

    community_lines = render_pinned_memory_lines(
        loaded, content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
    )
    assert any("safe note 1" in line for line in community_lines)

    # Delete works
    removed, remaining = await delete_pinned_excerpt(repo, "char-1", items[0].id)
    assert removed is True
    assert len(remaining) == 2


def test_render_memory_appends_pinned_lines_without_touching_reserve():
    ctx = SimpleNamespace(
        state=SimpleNamespace(
            memories=(),
            pinned_memory_lines=("【玩家收藏的重要回憶】", "- 約定明年春天去看櫻花"),
        ),
        time=SimpleNamespace(now=None),
    )
    lines = _memory(ctx)
    assert any("約定明年春天去看櫻花" in line for line in lines)


def test_pinned_excerpts_api_auth_and_source_mode_resolution():
    repo = _FakeKVRepo()

    class _FakeCharacterService:
        async def get_character_entity(self, character_id: str, *, user_id: str | None = None):
            if character_id == "char-owned" and user_id == "user-a":
                return SimpleNamespace(id=character_id)
            return None

    class _FakeConvRepo:
        async def list_for_character(self, character_id: str):
            msg = SimpleNamespace(id="msg-nsfw", content_mode=SimpleNamespace(value="nsfw"))
            return [SimpleNamespace(messages=[msg])]

    fake_container = SimpleNamespace(
        runtime_settings_repository=repo,
        character_service=_FakeCharacterService(),
        conversation_repository=_FakeConvRepo(),
        nsfw_mode_service=None,
        clock=None,
    )

    app = FastAPI()
    app.include_router(pinned_excerpts_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: fake_container
    app.dependency_overrides[get_current_user_id] = lambda: "user-a"

    client = TestClient(app)

    # Non-owned character returns 404
    assert client.get("/api/v1/characters/char-other/pinned-excerpts").status_code == 404

    # Creating from NSFW source message preserves immutable content_mode='nsfw'
    resp = client.post(
        "/api/v1/characters/char-owned/pinned-excerpts",
        json={"content": "秘密回憶", "source_message_id": "msg-nsfw"},
    )
    assert resp.status_code == 201
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["content_mode"] == "nsfw"

    # Delete
    del_resp = client.delete(
        f"/api/v1/characters/char-owned/pinned-excerpts/{items[0]['id']}",
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["items"] == []


@pytest.mark.asyncio
async def test_load_pinned_memory_lines_blocks_nsfw_on_normal_turn_with_community_model():
    repo = _FakeKVRepo()
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    await add_pinned_excerpt(
        repo,
        "char-1",
        content="一般約定",
        content_mode="normal",
        now=now,
    )
    await add_pinned_excerpt(
        repo,
        "char-1",
        content="成人限定秘密",
        content_mode="nsfw",
        now=now,
    )
    svc = object.__new__(ChatService)
    svc._runtime_settings_repository = repo

    # Custom/community main model on a NORMAL turn: must STILL exclude NSFW excerpt.
    normal_lines = await svc._load_pinned_memory_lines(
        "char-1",
        content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
        routing_content_tolerance=CONTENT_TOLERANCE_FRONTIER,
    )
    assert any("一般約定" in line for line in normal_lines)
    assert not any("成人限定秘密" in line for line in normal_lines)

    # NSFW turn routed to community model: allowed.
    nsfw_lines = await svc._load_pinned_memory_lines(
        "char-1",
        content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
        routing_content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
    )
    assert any("成人限定秘密" in line for line in nsfw_lines)

    # NSFW turn routed to frontier model: blocked.
    frontier_nsfw_lines = await svc._load_pinned_memory_lines(
        "char-1",
        content_tolerance=CONTENT_TOLERANCE_FRONTIER,
        routing_content_tolerance=CONTENT_TOLERANCE_COMMUNITY,
    )
    assert not any("成人限定秘密" in line for line in frontier_nsfw_lines)

