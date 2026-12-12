"""Tests for I-39: unified cross-channel chat history read & pagination."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from kokoro_link.api.dependencies import (
    ensure_owned_character_id,
    get_container,
)
from kokoro_link.api.routes.chat import router as chat_router
from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.domain.entities.conversation import (
    Conversation,
    Message,
    MessageAttachment,
    MessageKind,
    MessageRole,
)
from kokoro_link.infrastructure.persistence.engine import build_session_factory
from kokoro_link.infrastructure.persistence.models import (
    ConversationRow,
    MessageRow,
)
from kokoro_link.infrastructure.persistence.sa_conversation_repository import (
    SAConversationRepository,
)
from kokoro_link.infrastructure.repositories.in_memory_conversations import (
    InMemoryConversationRepository,
)

UTC = timezone.utc
_T0 = datetime(2026, 12, 12, 10, 0, 0, tzinfo=UTC)


@pytest_asyncio.fixture
async def sa_repo():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: ConversationRow.__table__.create(sync_conn),
        )
        await conn.run_sync(
            lambda sync_conn: MessageRow.__table__.create(sync_conn),
        )
    try:
        yield SAConversationRepository(build_session_factory(engine))
    finally:
        await engine.dispose()


def _msg(
    role: MessageRole,
    content: str,
    offset_seconds: int,
    *,
    kind: MessageKind = MessageKind.CHAT,
    attachments: tuple[MessageAttachment, ...] = (),
) -> Message:
    return Message(
        role=role,
        content=content,
        kind=kind,
        attachments=attachments,
        created_at=_T0 + timedelta(seconds=offset_seconds),
    )


async def _seed_cross_channel(repo) -> tuple[str, str]:
    web = Conversation.start(character_id="char-1", source="web")
    web = web.append(_msg(MessageRole.USER, "web-1", 0))
    web = web.append(_msg(MessageRole.ASSISTANT, "web-2", 10))
    web = web.append(_msg(MessageRole.USER, "web-5", 40))

    tg = Conversation.start(character_id="char-1", source="telegram")
    tg = tg.append(_msg(MessageRole.USER, "tg-3", 20))
    tg = tg.append(_msg(MessageRole.ASSISTANT, "tg-4", 30))

    wa = Conversation.start(character_id="char-1", source="whatsapp")
    wa = wa.append(_msg(MessageRole.USER, "wa-6", 50))

    await repo.save(web)
    await repo.save(tg)
    await repo.save(wa)
    return web.id, tg.id


@pytest.mark.asyncio
@pytest.mark.parametrize("repo_kind", ["sa", "memory"])
async def test_merges_cross_channel_messages_chronologically(
    repo_kind: str,
    sa_repo: SAConversationRepository,
) -> None:
    repo = sa_repo if repo_kind == "sa" else InMemoryConversationRepository()
    web_id, _ = await _seed_cross_channel(repo)

    page = await repo.unified_page_for_character("char-1", limit=10)
    assert page is not None
    assert page.web_conversation_id == web_id
    assert page.has_more is False
    assert page.next_before_cursor is None
    assert [(it.message.content, it.source) for it in page.items] == [
        ("web-1", "web"),
        ("web-2", "web"),
        ("tg-3", "telegram"),
        ("tg-4", "telegram"),
        ("web-5", "web"),
        ("wa-6", "whatsapp"),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("repo_kind", ["sa", "memory"])
async def test_unified_pagination_tiebreaks_and_never_skips_or_duplicates(
    repo_kind: str,
    sa_repo: SAConversationRepository,
) -> None:
    repo = sa_repo if repo_kind == "sa" else InMemoryConversationRepository()
    web = Conversation.start(character_id="char-2", source="web")
    tg = Conversation.start(character_id="char-2", source="telegram")
    # Same created_at timestamp on two messages across channels + distinct ones
    same_ts = _T0 + timedelta(seconds=100)
    web = web.append(Message(role=MessageRole.USER, content="w-a", created_at=_T0))
    web = web.append(Message(role=MessageRole.ASSISTANT, content="w-tie", created_at=same_ts))
    tg = tg.append(Message(role=MessageRole.USER, content="t-tie", created_at=same_ts))
    tg = tg.append(Message(role=MessageRole.ASSISTANT, content="t-b", created_at=_T0 + timedelta(seconds=200)))
    web = web.append(Message(role=MessageRole.USER, content="w-c", created_at=_T0 + timedelta(seconds=300)))
    await repo.save(web)
    await repo.save(tg)

    collected: list[str] = []
    cursor: str | None = None
    pages = 0
    while True:
        page = await repo.unified_page_for_character(
            "char-2", limit=2, before_cursor=cursor,
        )
        assert page is not None
        pages += 1
        collected = [it.message.content for it in page.items] + collected
        if not page.has_more:
            assert page.next_before_cursor is None
            break
        assert page.next_before_cursor is not None
        cursor = page.next_before_cursor

    assert pages == 3
    assert len(collected) == 5
    assert set(collected) == {"w-a", "w-tie", "t-tie", "t-b", "w-c"}


@pytest.mark.asyncio
@pytest.mark.parametrize("repo_kind", ["sa", "memory"])
async def test_fanout_dedup_prefers_web_copy_and_preserves_older_repeats(
    repo_kind: str,
    sa_repo: SAConversationRepository,
) -> None:
    repo = sa_repo if repo_kind == "sa" else InMemoryConversationRepository()
    tg = Conversation.start(character_id="char-3", source="telegram")
    web = Conversation.start(character_id="char-3", source="web")

    # Telegram copy saved 5s earlier than Web copy within 10-min mirror window
    tg = tg.append(_msg(MessageRole.ASSISTANT, "早安，記得吃早餐。", 10))
    web = web.append(_msg(MessageRole.ASSISTANT, "早安，記得吃早餐。", 15))
    # Same text repeated 20 minutes later must NOT collapse
    tg = tg.append(_msg(MessageRole.ASSISTANT, "早安，記得吃早餐。", 1220))

    await repo.save(tg)
    await repo.save(web)

    page = await repo.unified_page_for_character("char-3", limit=10)
    assert page is not None
    assert [(it.message.content, it.source) for it in page.items] == [
        ("早安，記得吃早餐。", "web"),
        ("早安，記得吃早餐。", "telegram"),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("repo_kind", ["sa", "memory"])
async def test_external_only_character_returns_none_web_conversation_id(
    repo_kind: str,
    sa_repo: SAConversationRepository,
) -> None:
    repo = sa_repo if repo_kind == "sa" else InMemoryConversationRepository()
    tg = Conversation.start(character_id="char-tg-only", source="telegram")
    tg = tg.append(_msg(MessageRole.USER, "hello from tg", 0))
    await repo.save(tg)

    page = await repo.unified_page_for_character("char-tg-only", limit=10)
    assert page is not None
    assert page.web_conversation_id is None
    assert [(it.message.content, it.source) for it in page.items] == [
        ("hello from tg", "telegram"),
    ]
    assert await repo.unified_page_for_character("no-such-char", limit=10) is None


class _FakeContainer:
    def __init__(self, chat_service: ChatService) -> None:
        self.chat_service = chat_service


def _route_client(repo: InMemoryConversationRepository) -> TestClient:
    service = ChatService.__new__(ChatService)
    service._conversation_repository = repo  # noqa: SLF001

    app = FastAPI()
    app.include_router(chat_router, prefix="/api/v1")
    app.dependency_overrides[get_container] = lambda: _FakeContainer(service)
    app.dependency_overrides[ensure_owned_character_id] = (
        lambda character_id: character_id
    )
    return TestClient(app)


@pytest.mark.asyncio
async def test_route_backwards_compatibility_and_unified_mode() -> None:
    repo = InMemoryConversationRepository()
    web = Conversation.start(character_id="char-r", source="web")
    web = web.append(_msg(MessageRole.USER, "web-msg", 0))
    tg = Conversation.start(character_id="char-r", source="telegram")
    tg = tg.append(_msg(MessageRole.USER, "tg-msg", 10))
    await repo.save(web)
    await repo.save(tg)

    tg_only = Conversation.start(character_id="char-tg", source="telegram")
    tg_only = tg_only.append(_msg(MessageRole.USER, "only-tg", 5))
    await repo.save(tg_only)

    client = _route_client(repo)

    # Legacy default (unified=false) keeps web-only thread
    legacy = client.get("/api/v1/characters/char-r/conversations/latest")
    assert legacy.status_code == 200
    legacy_json = legacy.json()
    assert legacy_json["id"] == web.id
    assert [m["content"] for m in legacy_json["messages"]] == ["web-msg"]

    # Unified mode returns both with source tags and keeps web id
    uni = client.get(
        "/api/v1/characters/char-r/conversations/latest",
        params={"unified": "true", "limit": 10},
    )
    assert uni.status_code == 200
    uni_json = uni.json()
    assert uni_json["id"] == web.id
    assert [(m["content"], m["source"]) for m in uni_json["messages"]] == [
        ("web-msg", "web"),
        ("tg-msg", "telegram"),
    ]

    # Telegram-only character returns id=None in unified mode
    uni_tg = client.get(
        "/api/v1/characters/char-tg/conversations/latest",
        params={"unified": "true", "limit": 10},
    )
    assert uni_tg.status_code == 200
    assert uni_tg.json()["id"] is None
    assert [(m["content"], m["source"]) for m in uni_tg.json()["messages"]] == [
        ("only-tg", "telegram"),
    ]

    # Malformed before_cursor fails cleanly with 422
    bad = client.get(
        "/api/v1/characters/char-r/conversations/latest",
        params={"unified": "true", "before_cursor": "not-a-cursor"},
    )
    assert bad.status_code == 422
