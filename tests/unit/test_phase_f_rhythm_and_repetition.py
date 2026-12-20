"""Unit tests for I-45 Phase F: live chat momentum, self_rep TTL, and 20-card proactive rhythm deck."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from kokoro_link.application.services.self_repetition_store import (
    DEFAULT_HINT_MAX_USES,
    DEFAULT_HINT_TTL_SECONDS,
    read_shared_self_repetition_hint,
    self_repetition_hint_key,
    write_shared_self_repetition_hint,
)
from kokoro_link.contracts.proactive import ProactiveContext
from kokoro_link.domain.entities.conversation import Message, MessageKind, MessageRole
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.infrastructure.diversity.reply_evidence import (
    _cadence_evidence_lines,
    build_proactive_opener_rotation_hints,
)
from kokoro_link.infrastructure.diversity.rhythm_cards import (
    PROACTIVE_RHYTHM_CARDS,
    read_recent_proactive_card_ids,
    record_proactive_card_id,
    select_proactive_rhythm_card,
)
from kokoro_link.infrastructure.proactive.llm_decider import _build_prompt as build_proactive_prompt
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _render_self_repetition_hint_block,
)
from kokoro_link.infrastructure.self_repetition.llm_extractor import _build_prompt as build_extractor_prompt


class _FakeKVRepo:
    def __init__(self, initial: dict[str, str] | None = None) -> None:
        self.store: dict[str, str] = dict(initial or {})

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str) -> None:
        self.store[key] = value

    async def all(self) -> dict[str, str]:
        return dict(self.store)


# ---- F1: self_repetition TTL, consumption decay & legacy plain-text ignore ----


@pytest.mark.asyncio
async def test_self_repetition_store_ttl_decay_and_legacy_ignore() -> None:
    base_time = datetime(2026, 12, 20, 4, 0, tzinfo=timezone.utc)
    repo = _FakeKVRepo({self_repetition_hint_key("c-legacy"): "20字內單句，不要提貓"})

    # Legacy plain-text hint is ignored automatically without DB migration.
    assert await read_shared_self_repetition_hint(repo, "c-legacy", now=base_time) is None

    # JSON envelope decays after DEFAULT_HINT_MAX_USES (2) consumptions.
    await write_shared_self_repetition_hint(repo, "c-1", "換一種起手式", now=base_time)
    assert DEFAULT_HINT_MAX_USES == 2
    assert await read_shared_self_repetition_hint(repo, "c-1", now=base_time, consume=True) == "換一種起手式"
    assert await read_shared_self_repetition_hint(repo, "c-1", now=base_time, consume=True) == "換一種起手式"
    assert await read_shared_self_repetition_hint(repo, "c-1", now=base_time, consume=True) is None

    # TTL expires after 45 minutes even if unused.
    await write_shared_self_repetition_hint(repo, "c-2", "避免官僚詞", now=base_time)
    still_fresh = base_time + timedelta(seconds=DEFAULT_HINT_TTL_SECONDS - 10)
    expired = base_time + timedelta(seconds=DEFAULT_HINT_TTL_SECONDS + 10)
    assert await read_shared_self_repetition_hint(repo, "c-2", now=still_fresh) == "避免官僚詞"
    assert await read_shared_self_repetition_hint(repo, "c-2", now=expired) is None


def test_self_repetition_extractor_uses_paired_turns_and_drops_topic_bans() -> None:
    msgs = [
        Message(role=MessageRole.USER, kind=MessageKind.CHAT, content="給你看我朋友的貓"),
        Message(role=MessageRole.ASSISTANT, kind=MessageKind.CHAT, content="牠躲在被窩裡看起來超暖。"),
    ]
    prompt = build_extractor_prompt(
        character_name="測試角色",
        speaking_style="簡潔溫柔，自然口語",
        assistant_messages=[msgs[1]],
        recent_messages=msgs,
    )
    assert "使用者：給你看我朋友的貓" in prompt
    assert "角色：牠躲在被窩裡看起來超暖。" in prompt
    assert "簡潔溫柔，自然口語" in prompt
    assert "禁止封殺任何話題" in prompt
    assert "禁止下字數上限" in prompt
    assert "不提寵物" not in prompt
    assert "固定配角（如寵物）" not in prompt
    assert "不超過 25 字" not in prompt


# ---- F2: 20-card proactive Roll-Card deck & adaptive world news/lore ----


def test_proactive_rhythm_deck_has_20_agnostic_cards_and_avoids_recent_4() -> None:
    assert len(PROACTIVE_RHYTHM_CARDS) == 20
    ids = {c.id for c in PROACTIVE_RHYTHM_CARDS}
    assert len(ids) == 20
    categories = {}
    for c in PROACTIVE_RHYTHM_CARDS:
        categories[c.category] = categories.get(c.category, 0) + 1
    assert categories == {"A": 4, "B": 3, "C": 4, "D": 5, "E": 4}

    # No single-character or pet hardcoding anywhere in deck text.
    all_text = " ".join(f"{c.label} {c.guidance}" for c in PROACTIVE_RHYTHM_CARDS)
    assert "Jc" not in all_text
    assert "桃桃" not in all_text
    assert "墨墨" not in all_text
    assert "寵物" not in all_text

    # Avoids recent 4 card IDs.
    recent_4 = ("moment_and_gap", "sensory_scene", "mid_activity_twist", "quiet_pause_thought")
    rng = random.Random(42)
    for _ in range(40):
        card, block = select_proactive_rhythm_card(
            recent_card_ids=recent_4,
            world_awareness_enabled=False,
            world_frame="modern",
            has_world_event_seed=False,
            rng=rng,
        )
        assert card.id not in recent_4
        assert card.id != "world_news_or_lore"  # modern + news disabled excludes card #5
        assert "軟護欄" in block


def test_world_news_or_lore_card_adapts_across_three_modes() -> None:
    all_other_ids = tuple(c.id for c in PROACTIVE_RHYTHM_CARDS if c.id != "world_news_or_lore")

    # 1. Modern + news enabled + seed present -> real news perspective card
    real_card, real_block = select_proactive_rhythm_card(
        recent_card_ids=all_other_ids,
        avoid_recent=len(all_other_ids),
        world_awareness_enabled=True,
        world_frame="modern",
        has_world_event_seed=True,
    )
    assert real_card.id == "world_news_or_lore"
    assert real_card.label == "外界時事觀點"
    assert "外界消息素材" in real_block

    # 2. Fantasy/isekai without real news -> fictional lore card
    lore_card, lore_block = select_proactive_rhythm_card(
        recent_card_ids=all_other_ids,
        avoid_recent=len(all_other_ids),
        world_awareness_enabled=False,
        world_frame="fantasy",
        has_world_event_seed=False,
    )
    assert lore_card.id == "world_news_or_lore"
    assert lore_card.label == "世界見聞／傳聞"
    assert "貼合你自身世界觀" in lore_block
    assert "永久新 NPC" in lore_block

    # 3. Modern + news disabled (or enabled without seed) -> excluded
    optout_card, _ = select_proactive_rhythm_card(
        recent_card_ids=all_other_ids,
        avoid_recent=len(all_other_ids),
        world_awareness_enabled=False,
        world_frame="modern",
        has_world_event_seed=False,
    )
    assert optout_card.id != "world_news_or_lore"

    no_seed_card, _ = select_proactive_rhythm_card(
        recent_card_ids=all_other_ids,
        avoid_recent=len(all_other_ids),
        world_awareness_enabled=True,
        world_frame="modern",
        has_world_event_seed=False,
    )
    assert no_seed_card.id != "world_news_or_lore"


@pytest.mark.asyncio
async def test_rhythm_deck_kv_roundtrip_caps_at_4() -> None:
    repo = _FakeKVRepo()
    assert await read_recent_proactive_card_ids(repo, "c1") == ()
    for cid in ("c1", "c2", "c3", "c4", "c5"):
        await record_proactive_card_id(repo, "c1", cid)
    assert await read_recent_proactive_card_ids(repo, "c1") == ("c2", "c3", "c4", "c5")


def test_proactive_prompt_decouples_chat_hint_and_injects_rhythm_card() -> None:
    from kokoro_link.domain.entities.character import Character
    from kokoro_link.domain.value_objects.character_state import CharacterState

    char = Character.create(
        name="Aria",
        summary="旅法師",
        personality=["冷靜", "好奇"],
        interests=["星象"],
        speaking_style="語氣平緩但偶爾有幽默感",
        boundaries=[],
        state=CharacterState(emotion="平靜", affection=50, fatigue=10, trust=60, energy=80),
        world_frame="fantasy",
        world_awareness_enabled=False,
    )
    ctx = ProactiveContext(
        character=char,  # type: ignore[arg-type]
        trigger=ProactiveTrigger.TICK,
        now=datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc),
        current_activity=None,
        upcoming_activities=[],
        schedule=None,
        idle_minutes=90.0,
        sent_today=0,
        last_proactive_at=None,
        self_repetition_hint="POISON_20_CHAR_LIMIT",
        rhythm_card_id="sensory_scene",
        rhythm_card_line="本則主動訊息的節奏與切角靈感牌（感官氛圍切入）：\n- 測試內容",
    )
    prompt = build_proactive_prompt(ctx)
    assert "POISON_20_CHAR_LIMIT" not in prompt
    assert "感官氛圍切入" in prompt


# ---- F3 & F4: prompt priority, opener rotation & short-streak balance ----


def test_self_repetition_block_states_response_priority() -> None:
    lines = _render_self_repetition_hint_block(hint="換個開場句構。")
    joined = "\n".join(lines)
    assert "永遠優先於本段提示" in joined
    assert "不要因避開提示而迴避" in joined


def test_cadence_evidence_short_streak_and_question_threshold_6() -> None:
    short_dead_ends = [
        "我聽了也心軟了。",
        "所以我現在很開心。",
        "洋蔥丼飯和青菜。",
    ]
    notes = _cadence_evidence_lines(short_dead_ends, is_texting=True)
    assert any("偏短且無問句或延伸" in n for n in notes)
    assert any("並非冷淡省話型" in n for n in notes)

    # Not triggered when at least one message asks a question or has length > 22.
    mixed = [
        "我聽了也心軟了。",
        "洋蔥豬肉蛋丼飯配一小盤青菜，你午餐吃了沒？",
        "剛吃完心情不錯。",
    ]
    assert not any("偏短且無問句或延伸" in n for n in _cadence_evidence_lines(mixed, is_texting=True))

    # Zero-question triggers at 6 (not waiting for 8).
    six_statements = [f"這是一句比較長的日常陳述內容，編號第 {i} 則。" for i in range(6)]
    assert any("連續 6 則皆無問句" in n for n in _cadence_evidence_lines(six_statements, is_texting=True))

    five_statements = six_statements[:5]
    assert not any("皆無問句" in n for n in _cadence_evidence_lines(five_statements, is_texting=True))


def test_proactive_opener_rotation_no_longer_pushes_short_fragments() -> None:
    uniform_55 = [
        "今天天氣突然轉涼，我在窗邊看了一會兒街上的行人，突然很想聽你說說今天過得怎麼樣。",
        "剛泡好一壺溫熱的茶，手邊的書也剛好翻到一半，忍不住停下來想你此刻正在忙什麼呢。",
        "晚上走過巷口的時候聞到熟悉的香味，突然想起上次聊到的小攤，不知道這週有沒有開。",
    ]
    hints = build_proactive_opener_rotation_hints(uniform_55, player_address="桃桃")
    joined = "\n".join(hints)
    assert "15–25 字碎片短句" not in joined
