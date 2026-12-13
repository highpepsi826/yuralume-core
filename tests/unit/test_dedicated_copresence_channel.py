"""Unit & migration roundtrip tests for I-40 dedicated co-presence channel."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from kokoro_link.application.dto.character import CreateCharacterRequest
from kokoro_link.application.services.messaging_account_service import (
    MessagingAccountConflictError,
    MessagingAccountService,
)
from kokoro_link.application.services.outbound_message_segments import (
    normalize_whatsapp_stage_italics,
    prepare_stage_outbound_messages,
    segment_outbound_message,
)
from kokoro_link.application.services.proactive_delivery.eligible_binding import (
    find_eligible_proactive_binding,
    list_eligible_proactive_bindings,
)
from kokoro_link.application.services.telegram_polling_service import (
    TelegramPollingService,
)
from kokoro_link.contracts.messaging import OutboundAttachment, OutboundMessage
from kokoro_link.contracts.outbound_deliveries import (
    deserialize_outbound_message,
    serialize_outbound_message,
)
from kokoro_link.domain.entities.channel_binding import ChannelBinding
from kokoro_link.domain.entities.messaging_account import (
    INTERACTION_MODE_MESSAGING,
    INTERACTION_MODE_STAGE,
    MessagingAccount,
)
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.infrastructure.llm.fake import FakeChatModel
from kokoro_link.infrastructure.messaging.telegram.adapter import TelegramAdapter
from kokoro_link.infrastructure.messaging.telegram.parser import parse_update
from kokoro_link.infrastructure.persistence.models import Base
from kokoro_link.infrastructure.persistence.sa_messaging_account_repository import (
    SAMessagingAccountRepository,
)
from tests.unit._messaging_harness import (
    build_messaging_app_client,
    build_messaging_harness,
    create_character,
    make_inbound,
)

_ROOT = Path(__file__).resolve().parents[2]
_MIGRATION_PATH = (
    _ROOT
    / "alembic"
    / "versions"
    / "c4p0s7ag10065_messaging_account_interaction_mode.py"
)


async def _noop_photo_downloader(**_: object) -> str | None:
    return None


class _DualBotPollingClient:
    def __init__(self, updates_by_token: dict[str, list[dict]]) -> None:
        self._updates_by_token = updates_by_token
        self.calls: list[tuple[str, int | None]] = []

    async def get_updates(
        self,
        *,
        bot_token: str,
        offset: int | None = None,
        timeout_seconds: int = 25,
        limit: int = 100,
    ) -> dict:
        self.calls.append((bot_token, offset))
        queue = self._updates_by_token.get(bot_token)
        if queue:
            return queue.pop(0)
        return {"ok": True, "result": []}

    async def delete_webhook(
        self,
        *,
        bot_token: str,
        drop_pending_updates: bool = False,
    ) -> dict:
        return {"ok": True, "result": True}


def _load_migration_module():
    spec = importlib.util.spec_from_file_location("i40_migration", _MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_service_allows_messaging_and_stage_accounts_per_platform() -> None:
    harness = build_messaging_harness()
    character = await create_character(harness)

    tg_msg = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        credentials={"bot_token": "tg-token-msg"},
        display_name="TG Phone",
    )
    tg_stage = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        interaction_mode=INTERACTION_MODE_STAGE,
        credentials={"bot_token": "tg-token-stage"},
        display_name="TG Stage",
    )
    assert tg_msg.interaction_mode == INTERACTION_MODE_MESSAGING
    assert not tg_msg.is_stage
    assert tg_stage.interaction_mode == INTERACTION_MODE_STAGE
    assert tg_stage.is_stage

    # Duplicate stage on the same platform conflicts.
    with pytest.raises(MessagingAccountConflictError):
        await harness.account_service.create(
            character_id=character.id,
            platform=Platform.TELEGRAM,
            interaction_mode="stage",
            credentials={"bot_token": "tg-token-other"},
        )

    # Global bot_token uniqueness across messaging vs stage still holds.
    await harness.account_service.create(
        character_id=character.id,
        platform=Platform.DISCORD,
        interaction_mode="messaging",
        credentials={"bot_token": "discord-msg-1"},
    )
    with pytest.raises(MessagingAccountConflictError):
        await harness.account_service.create(
            character_id=character.id,
            platform=Platform.DISCORD,
            interaction_mode="stage",
            credentials={"bot_token": "discord-msg-1"},
        )

    # WhatsApp default session_id diverges cleanly by mode without colliding.
    wa_msg = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.WHATSAPP,
        interaction_mode="messaging",
        credentials={},
    )
    wa_stage = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.WHATSAPP,
        interaction_mode="stage",
        credentials={},
    )
    assert not wa_msg.credentials["session_id"].endswith("-stage")
    assert wa_stage.credentials["session_id"] == f"{wa_msg.credentials['session_id']}-stage"

    with pytest.raises(ValueError, match="interaction_mode"):
        MessagingAccount.create(
            character_id=character.id,
            platform=Platform.TELEGRAM,
            credentials={"bot_token": "x"},
            interaction_mode="invalid-mode",
        )


def test_alembic_single_head_and_sqlite_upgrade_downgrade_roundtrip(
    tmp_path: Path,
) -> None:
    cfg = Config(str(_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_ROOT / "alembic"))
    heads = ScriptDirectory.from_config(cfg).get_heads()
    assert heads == ["c4p0s7ag10065"]

    migration = _load_migration_module()
    assert migration.down_revision == "a2o9p3n10064"

    db_path = tmp_path / "i40_roundtrip.sqlite"
    engine = sa.create_engine(f"sqlite:///{db_path}")

    # Seed pre-migration messaging_accounts schema & existing row.
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                """
                CREATE TABLE messaging_accounts (
                    id VARCHAR(36) PRIMARY KEY,
                    character_id VARCHAR(36) NOT NULL,
                    platform VARCHAR(32) NOT NULL,
                    display_name TEXT NOT NULL DEFAULT '',
                    webhook_slug VARCHAR(64) NOT NULL,
                    credentials_json TEXT NOT NULL DEFAULT '{}',
                    allowed_sender_refs_json TEXT NOT NULL DEFAULT '[]',
                    enabled BOOLEAN NOT NULL DEFAULT 1,
                    delivery_mode VARCHAR(16) NOT NULL DEFAULT 'webhook',
                    polling_offset BIGINT,
                    polling_last_update_at DATETIME,
                    polling_last_error TEXT,
                    polling_lock_owner VARCHAR(64),
                    polling_lock_until DATETIME,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    CONSTRAINT uq_messaging_accounts_platform_character UNIQUE (platform, character_id),
                    CONSTRAINT uq_messaging_accounts_webhook_slug UNIQUE (webhook_slug)
                )
                """,
            ),
        )
        conn.execute(
            sa.text(
                """
                INSERT INTO messaging_accounts (
                    id, character_id, platform, display_name, webhook_slug,
                    credentials_json, allowed_sender_refs_json, enabled,
                    delivery_mode, created_at, updated_at
                ) VALUES (
                    'acc-1', 'char-1', 'telegram', 'Legacy Bot', 'slug-1',
                    '{}', '[]', 1, 'polling', '2026-12-13T00:00:00', '2026-12-13T00:00:00'
                )
                """,
            ),
        )

    def _run_upgrade() -> None:
        with engine.begin() as conn:
            ctx = MigrationContext.configure(conn)
            with Operations.context(ctx):
                migration.upgrade()

    def _run_downgrade() -> None:
        with engine.begin() as conn:
            ctx = MigrationContext.configure(conn)
            with Operations.context(ctx):
                migration.downgrade()

    _run_upgrade()

    with engine.begin() as conn:
        mode = conn.execute(
            sa.text("SELECT interaction_mode FROM messaging_accounts WHERE id = 'acc-1'"),
        ).scalar_one()
        assert mode == "messaging"

        # Same (platform, character_id) with stage succeeds now.
        conn.execute(
            sa.text(
                """
                INSERT INTO messaging_accounts (
                    id, character_id, platform, display_name, webhook_slug,
                    credentials_json, allowed_sender_refs_json, enabled,
                    interaction_mode, delivery_mode, created_at, updated_at
                ) VALUES (
                    'acc-2', 'char-1', 'telegram', 'Stage Bot', 'slug-2',
                    '{}', '[]', 1, 'stage', 'polling', '2026-12-13T00:00:00', '2026-12-13T00:00:00'
                )
                """,
            ),
        )
        # Duplicate (platform, character_id, messaging) is still rejected.
        with pytest.raises(sa.exc.IntegrityError):
            conn.execute(
                sa.text(
                    """
                    INSERT INTO messaging_accounts (
                        id, character_id, platform, display_name, webhook_slug,
                        credentials_json, allowed_sender_refs_json, enabled,
                        interaction_mode, delivery_mode, created_at, updated_at
                    ) VALUES (
                        'acc-3', 'char-1', 'telegram', 'Dup', 'slug-3',
                        '{}', '[]', 1, 'messaging', 'polling', '2026-12-13T00:00:00', '2026-12-13T00:00:00'
                    )
                    """,
                ),
            )

    # Remove stage row before clean downgrade, then re-upgrade.
    with engine.begin() as conn:
        conn.execute(sa.text("DELETE FROM messaging_accounts WHERE id = 'acc-2'"))

    _run_downgrade()
    insp = sa.inspect(engine)
    cols = {c["name"] for c in insp.get_columns("messaging_accounts")}
    assert "interaction_mode" not in cols

    _run_upgrade()
    insp = sa.inspect(engine)
    cols = {c["name"] for c in insp.get_columns("messaging_accounts")}
    assert "interaction_mode" in cols


@pytest.mark.asyncio
async def test_sa_repository_persists_and_queries_by_interaction_mode(
    tmp_path: Path,
) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'sa_i40.sqlite'}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False,
    )
    repo = SAMessagingAccountRepository(session_factory)
    msg_acc = MessagingAccount.create(
        character_id="char-1",
        platform=Platform.TELEGRAM,
        credentials={"bot_token": "t-msg"},
        interaction_mode="messaging",
    )
    stage_acc = MessagingAccount.create(
        character_id="char-1",
        platform=Platform.TELEGRAM,
        credentials={"bot_token": "t-stage"},
        interaction_mode="stage",
    )
    await repo.save(msg_acc)
    await repo.save(stage_acc)

    loaded_msg = await repo.find_for_character(
        Platform.TELEGRAM, "char-1", interaction_mode="messaging",
    )
    loaded_stage = await repo.find_for_character(
        Platform.TELEGRAM, "char-1", interaction_mode="stage",
    )
    assert loaded_msg is not None and loaded_msg.id == msg_acc.id
    assert not loaded_msg.is_stage
    assert loaded_stage is not None and loaded_stage.id == stage_acc.id
    assert loaded_stage.is_stage
    await engine.dispose()


def test_telegram_parser_reconstructs_utf16_italic_entities() -> None:
    # "😀 " -> emoji is 2 UTF-16 code units + 1 space = offset 3
    text = "😀 悄悄走近 你好呀  微笑點頭 "
    prefix = "😀 "
    italic1 = "悄悄走近"
    offset1 = len(prefix.encode("utf-16-le")) // 2
    length1 = len(italic1.encode("utf-16-le")) // 2
    italic2_raw = " 微笑點頭 "
    idx2 = text.index(italic2_raw)
    offset2 = len(text[:idx2].encode("utf-16-le")) // 2
    length2 = len(italic2_raw.encode("utf-16-le")) // 2

    parsed = parse_update(
        {
            "message": {
                "message_id": 10,
                "chat": {"id": 99},
                "from": {"id": 77},
                "date": 1700000000,
                "text": text,
                "entities": [
                    {"type": "italic", "offset": offset1, "length": length1},
                    {"type": "italic", "offset": offset2, "length": length2},
                ],
            },
        },
    )
    assert parsed is not None
    assert parsed.text == "😀 *悄悄走近* 你好呀  *微笑點頭* "

    # Photo caption_entities preserve italic too.
    caption_parsed = parse_update(
        {
            "message": {
                "message_id": 11,
                "chat": {"id": 99},
                "from": {"id": 77},
                "date": 1700000001,
                "photo": [{"file_id": "p1"}],
                "caption": "  推門進來 你看這個",
                "caption_entities": [{"type": "italic", "offset": 2, "length": 4}],
            },
        },
    )
    assert caption_parsed is not None
    assert caption_parsed.text == "[使用者傳來一張圖片] *推門進來* 你看這個"

    # Already wrapped *...* stays single-asterisk.
    already = parse_update(
        {
            "message": {
                "message_id": 12,
                "chat": {"id": 99},
                "from": {"id": 77},
                "date": 1700000002,
                "text": "*微笑* 早安",
                "entities": [{"type": "italic", "offset": 0, "length": 4}],
            },
        },
    )
    assert already is not None
    assert already.text == "*微笑* 早安"


def test_whatsapp_inbound_italic_normalization() -> None:
    assert (
        normalize_whatsapp_stage_italics('_他走進廚房_ "早安"\n\n_遞出咖啡_')
        == '*他走進廚房* "早安"\n\n*遞出咖啡*'
    )
    # URLs and snake_case identifiers stay intact.
    untouched = "看 https://example.com/a_b_c 和 user_account_id 以及 __init__"
    assert normalize_whatsapp_stage_italics(untouched) == untouched


def test_stage_outbound_formatting_and_chunking_across_platforms() -> None:
    sample = (
        '*他看向窗外，說<早> & "走吧"*\n\n'
        "*走近一步* 你要喝水嗎？ *（微笑）*\n\n"
        "*伸手拿杯子*"
    )

    tg_out = prepare_stage_outbound_messages(
        OutboundMessage(
            platform=Platform.TELEGRAM,
            chat_ref="42",
            text=sample,
            credentials={"bot_token": "tok"},
        ),
    )
    assert len(tg_out) == 1
    assert tg_out[0].parse_mode == "HTML"
    assert tg_out[0].text == (
        '<blockquote><i>他看向窗外，說&lt;早&gt; &amp; "走吧"</i></blockquote>\n\n'
        "<i>（走近一步）</i> 你要喝水嗎？ <i>（微笑）</i>\n\n"
        "<blockquote><i>伸手拿杯子</i></blockquote>"
    )

    wa_out = prepare_stage_outbound_messages(
        OutboundMessage(
            platform=Platform.WHATSAPP,
            chat_ref="42@s.whatsapp.net",
            text=sample,
            credentials={"sidecar_url": "http://wa", "session_id": "s"},
        ),
    )
    assert len(wa_out) == 1
    assert wa_out[0].parse_mode is None
    assert wa_out[0].text == (
        '_他看向窗外，說<早> & "走吧"_\n\n'
        "_走近一步_ 你要喝水嗎？ _（微笑）_\n\n"
        "_伸手拿杯子_"
    )

    for plat in (Platform.DISCORD, Platform.LINE):
        other_out = prepare_stage_outbound_messages(
            OutboundMessage(
                platform=plat,
                chat_ref="42",
                text=sample,
                credentials={},
            ),
        )
        assert len(other_out) == 1
        assert other_out[0].parse_mode is None
        assert other_out[0].text == sample

    #Messaging mode baseline still strips *action* and splits on blank lines.
    msg_segments = segment_outbound_message(
        OutboundMessage(
            platform=Platform.TELEGRAM,
            chat_ref="42",
            text="*走近* 早安\n\n吃飯了嗎？",
            credentials={"bot_token": "tok"},
        ),
    )
    assert [s.text for s in msg_segments] == ["早安", "吃飯了嗎？"]

    # Oversized stage text (>4096 chars) chunks cleanly on paragraph boundaries.
    long_para = "*低頭翻書* " + ("今天天氣真好。" * 180)
    long_text = f"{long_para}\n\n{long_para}\n\n{long_para}"
    chunked = prepare_stage_outbound_messages(
        OutboundMessage(
            platform=Platform.TELEGRAM,
            chat_ref="42",
            text=long_text,
            credentials={"bot_token": "tok"},
        ),
    )
    assert len(chunked) >= 2
    for chunk in chunked:
        assert len(chunk.text) <= 4096
        assert chunk.parse_mode == "HTML"
        assert chunk.text.count("<i>") == chunk.text.count("</i>")
        assert chunk.text.count("<blockquote>") == chunk.text.count("</blockquote>")


@pytest.mark.asyncio
async def test_telegram_adapter_sends_html_and_falls_back_on_400() -> None:
    sent_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode())
        sent_payloads.append(body)
        if body.get("parse_mode") == "HTML":
            return httpx.Response(
                400,
                json={"ok": False, "description": "Bad Request: can't parse entities"},
            )
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 55}})

    adapter = TelegramAdapter(transport=httpx.MockTransport(handler))
    await adapter.send(
        OutboundMessage(
            platform=Platform.TELEGRAM,
            chat_ref="42",
            text="<blockquote><i>起身</i></blockquote>\n<i>（微笑）</i> A &amp; B &lt;3",
            credentials={"bot_token": "TOKEN"},
            parse_mode="HTML",
        ),
    )

    assert len(sent_payloads) == 2
    assert sent_payloads[0]["parse_mode"] == "HTML"
    assert "parse_mode" not in sent_payloads[1]
    assert sent_payloads[1]["text"] == "起身\n（微笑） A & B <3"


def test_outbound_delivery_serialization_roundtrips_parse_mode() -> None:
    msg = OutboundMessage(
        platform=Platform.TELEGRAM,
        chat_ref="42",
        text="<i>微笑</i> 你好",
        credentials={"bot_token": "SECRET"},
        parse_mode="HTML",
    )
    raw = serialize_outbound_message(msg)
    assert "SECRET" not in raw
    restored = deserialize_outbound_message(raw, credentials={"bot_token": "FRESH"})
    assert restored.parse_mode == "HTML"
    assert restored.text == "<i>微笑</i> 你好"

    legacy_json = json.dumps(
        {"platform": "telegram", "chat_ref": "42", "text": "hi"},
    )
    legacy = deserialize_outbound_message(
        legacy_json, credentials={"bot_token": "FRESH"},
    )
    assert legacy.parse_mode is None


@pytest.mark.asyncio
async def test_dispatcher_stage_turn_uses_stage_prompt_skips_busy_defer_and_keeps_action(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_prompts: list[tuple[str, str | None]] = []

    async def fake_generate(
        self: FakeChatModel,
        prompt: str,
        *,
        image_urls=(),
        model: str | None = None,
        system_prompt: str | None = None,
    ) -> str:
        captured_prompts.append((prompt, system_prompt))
        return "*他把熱茶放在桌上* 你回來了。"

    monkeypatch.setattr(FakeChatModel, "generate", fake_generate)

    harness = build_messaging_harness()
    character = await create_character(harness)
    # Stage account must construct external_stage frame, render stage prompt,
    # tag conversation as telegram_stage, and deliver HTML italic cleanly.
    stage_account = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        interaction_mode="stage",
        credentials={"bot_token": "tg-stage"},
        allowed_sender_refs=("user-1",),
    )

    await harness.dispatcher.handle_inbound(
        make_inbound(
            platform=Platform.TELEGRAM,
            account_id=stage_account.id,
            chat_ref="tg-stage-chat",
            text="*推開門* 我回來了",
            sender_ref="user-1",
            message_id="m-stage-1",
        ),
    )

    # Prompt received external stage framing (web_stage surface + telegram channel).
    assert captured_prompts
    combined_prompt = "\n".join(p for p in captured_prompts[-1] if p)
    assert "web_stage / telegram" in combined_prompt
    assert "這是文字訊息對話：你收到的是對方傳來的訊息，不是面對面場景。" not in combined_prompt

    # Conversation tagged as telegram_stage and DB retains canonical *action* for I-39.
    binding = await harness.binding_repository.find(stage_account.id, "tg-stage-chat")
    assert binding is not None and binding.conversation_id is not None
    conv = await harness.conversation_repository.get(binding.conversation_id)
    assert conv is not None
    assert conv.source == "telegram_stage"
    assert conv.messages[-1].content == "*他把熱茶放在桌上* 你回來了。"

    # Outbound includes both replies: standalone/inline blockquote+italic stage HTML.
    assert len(harness.telegram_adapter.sent) == 1
    sent = harness.telegram_adapter.sent[0]
    assert sent.parse_mode == "HTML"
    assert sent.text == "<i>（他把熱茶放在桌上）</i> 你回來了。"


@pytest.mark.asyncio
async def test_proactive_eligible_bindings_strictly_exclude_stage_accounts() -> None:
    harness = build_messaging_harness()
    character = await create_character(harness)
    msg_acc = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        interaction_mode="messaging",
        credentials={"bot_token": "t-msg"},
    )
    stage_acc = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        interaction_mode="stage",
        credentials={"bot_token": "t-stage"},
    )
    msg_binding = ChannelBinding.create(
        account_id=msg_acc.id, chat_ref="chat-msg", enabled=True, accepts_proactive=True,
    )
    stage_binding = ChannelBinding.create(
        account_id=stage_acc.id, chat_ref="chat-stage", enabled=True, accepts_proactive=True,
    )
    await harness.binding_repository.save(msg_binding)
    await harness.binding_repository.save(stage_binding)

    eligible = await list_eligible_proactive_bindings(
        account_repository=harness.account_repository,
        binding_repository=harness.binding_repository,
        character_id=character.id,
    )
    assert len(eligible) == 1
    assert eligible[0][0].id == msg_binding.id
    assert eligible[0][1].id == msg_acc.id

    winner = await find_eligible_proactive_binding(
        account_repository=harness.account_repository,
        binding_repository=harness.binding_repository,
        character_id=character.id,
    )
    assert winner is not None and winner[1].id == msg_acc.id


@pytest.mark.asyncio
async def test_dual_telegram_bots_poll_independently_for_same_character(
    tmp_path: Path,
) -> None:
    harness = build_messaging_harness()
    character = await create_character(harness)
    msg_acc = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        interaction_mode="messaging",
        credentials={"bot_token": "BOT-MSG"},
    )
    stage_acc = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        interaction_mode="stage",
        credentials={"bot_token": "BOT-STAGE"},
    )
    client = _DualBotPollingClient(
        {
            "BOT-MSG": [
                {
                    "ok": True,
                    "result": [
                        {
                            "update_id": 100,
                            "message": {
                                "message_id": 1,
                                "chat": {"id": 111},
                                "from": {"id": 1},
                                "date": 1700000000,
                                "text": "早安",
                            },
                        },
                    ],
                },
            ],
            "BOT-STAGE": [
                {
                    "ok": True,
                    "result": [
                        {
                            "update_id": 200,
                            "message": {
                                "message_id": 2,
                                "chat": {"id": 222},
                                "from": {"id": 1},
                                "date": 1700000001,
                                "text": "推門進屋",
                                "entities": [{"type": "italic", "offset": 0, "length": 4}],
                            },
                        },
                    ],
                },
            ],
        },
    )
    polling = TelegramPollingService(
        account_repository=harness.account_repository,
        character_repository=harness.character_repository,
        polling_client=client,
        dispatcher=harness.dispatcher,
        update_parser=parse_update,
        photo_downloader=_noop_photo_downloader,
        uploads_dir=tmp_path,
        owner_id="worker-1",
        long_poll_timeout_seconds=0,
    )
    await polling.poll_once()

    updated_msg = await harness.account_repository.get(msg_acc.id)
    updated_stage = await harness.account_repository.get(stage_acc.id)
    assert updated_msg is not None and updated_msg.polling_offset == 101
    assert updated_stage is not None and updated_stage.polling_offset == 201
    # Outbound includes both replies: plain messaging + HTML stage italic.
    assert any(m.chat_ref == "222" and m.parse_mode == "HTML" for m in harness.telegram_adapter.sent)


@pytest.mark.asyncio
async def test_api_routes_create_and_list_interaction_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_delete_webhook(
        self: TelegramAdapter, *, bot_token: str, drop_pending_updates: bool = False,
    ) -> dict:
        return {"ok": True, "result": True}

    monkeypatch.setattr(TelegramAdapter, "delete_webhook", fake_delete_webhook)

    harness = build_messaging_harness()
    character = await create_character(harness)
    client = build_messaging_app_client(harness)

    bad = client.post(
        "/api/v1/messaging/accounts",
        json={
            "character_id": character.id,
            "platform": "telegram",
            "interaction_mode": "unknown",
            "credentials": {"bot_token": "T0"},
        },
    )
    assert bad.status_code == 400

    res_msg = client.post(
        "/api/v1/messaging/accounts",
        json={
            "character_id": character.id,
            "platform": "telegram",
            "interaction_mode": "messaging",
            "credentials": {"bot_token": "T1"},
        },
    )
    assert res_msg.status_code == 201
    assert res_msg.json()["interaction_mode"] == "messaging"

    res_stage = client.post(
        "/api/v1/messaging/accounts",
        json={
            "character_id": character.id,
            "platform": "telegram",
            "interaction_mode": "stage",
            "credentials": {"bot_token": "T2"},
        },
    )
    assert res_stage.status_code == 201
    assert res_stage.json()["interaction_mode"] == "stage"

    dup_stage = client.post(
        "/api/v1/messaging/accounts",
        json={
            "character_id": character.id,
            "platform": "telegram",
            "interaction_mode": "stage",
            "credentials": {"bot_token": "T3"},
        },
    )
    assert dup_stage.status_code == 409

    listed = client.get(
        "/api/v1/messaging/accounts", params={"character_id": character.id},
    )
    assert listed.status_code == 200
    assert {item["interaction_mode"] for item in listed.json()} == {
        "messaging", "stage",
    }


@pytest.mark.asyncio
async def test_telegram_adapter_get_updates_timeout_and_transport_error_formatting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_timeouts: list[float] = []

    class _TimeoutAsyncClient:
        def __init__(self, *, transport=None, timeout=None) -> None:
            del transport
            captured_timeouts.append(float(timeout))

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args) -> None:
            return None

        async def post(self, url: str, json: dict):
            del url, json
            raise httpx.ReadTimeout("")

    monkeypatch.setattr(httpx, "AsyncClient", _TimeoutAsyncClient)
    adapter = TelegramAdapter()
    result = await adapter.get_updates(bot_token="TOK", timeout_seconds=25)

    assert captured_timeouts == [40.0]
    assert result["ok"] is False
    assert result["transport_error"] is True
    assert result["error"] == "ReadTimeout"


@pytest.mark.asyncio
async def test_polling_suppresses_first_transient_transport_blip_then_reports(
    tmp_path: Path,
) -> None:
    class _TransportBlipClient:
        def __init__(self) -> None:
            self.responses = [
                {"ok": False, "error": "ReadTimeout", "transport_error": True},
                {"ok": False, "error": "ReadTimeout", "transport_error": True},
                {"ok": True, "result": []},
            ]

        async def get_updates(
            self,
            *,
            bot_token: str,
            offset: int | None = None,
            timeout_seconds: int = 25,
            limit: int = 100,
        ) -> dict:
            del bot_token, offset, timeout_seconds, limit
            return self.responses.pop(0)

        async def delete_webhook(
            self, *, bot_token: str, drop_pending_updates: bool = False,
        ) -> dict:
            return {"ok": True, "result": True}

    harness = build_messaging_harness()
    character = await create_character(harness)
    account = await harness.account_service.create(
        character_id=character.id,
        platform=Platform.TELEGRAM,
        credentials={"bot_token": "BOT-BLIP"},
    )
    polling = TelegramPollingService(
        account_repository=harness.account_repository,
        character_repository=harness.character_repository,
        polling_client=_TransportBlipClient(),
        dispatcher=harness.dispatcher,
        update_parser=parse_update,
        photo_downloader=_noop_photo_downloader,
        uploads_dir=tmp_path,
        owner_id="worker-1",
        long_poll_timeout_seconds=0,
    )

    # 1st blip: warning only, no DB polling_last_error written.
    await polling.poll_once()
    after_first = await harness.account_repository.get(account.id)
    assert after_first is not None
    assert after_first.polling_last_error is None

    # 2nd consecutive blip: persisted into polling_last_error.
    await polling.poll_once()
    after_second = await harness.account_repository.get(account.id)
    assert after_second is not None
    assert after_second.polling_last_error == "ReadTimeout"

    # Next successful sweep clears polling_last_error and resets streak.
    await polling.poll_once()
    after_recover = await harness.account_repository.get(account.id)
    assert after_recover is not None
    assert after_recover.polling_last_error is None
