"""Unit tests for I-45 (F-34): speech diversity, sampling controls, and AI-prose detox."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from kokoro_link.application.services.proactive_dispatcher import (
    _collect_used_story_event_ids_today,
    _proactive_diversity_evidence,
)
from kokoro_link.application.services.self_repetition_store import (
    read_shared_self_repetition_hint,
    write_shared_self_repetition_hint,
)
from kokoro_link.contracts.llm import (
    SamplingOverrides,
    bind_sampling_overrides,
)
from kokoro_link.contracts.proactive import ProactiveContext
from kokoro_link.contracts.reply_quality import ReplyDiversityEvidence
from kokoro_link.domain.entities.conversation import Message, MessageKind, MessageRole
from kokoro_link.domain.entities.proactive_attempt import ProactiveAttempt
from kokoro_link.domain.entities.story_event import StoryEvent
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.domain.value_objects.presence_frame import (
    AccessContext,
    ChatChannel,
    ChatSurface,
    PresenceFrame,
    VisibilityMode,
)
from kokoro_link.domain.value_objects.proactive_outcome import ProactiveOutcome
from kokoro_link.domain.value_objects.proactive_trigger import ProactiveTrigger
from kokoro_link.infrastructure.behavior.llm_phrase_habit_extractor import (
    canonicalize_phrase_habit,
    extract_phrase_habit_tokens,
    is_filtered_phrase_habit,
)
from kokoro_link.infrastructure.diversity.reply_evidence import (
    _cadence_evidence_lines,
    build_proactive_opener_rotation_hints,
    detect_overused_phrase_habits,
)
from kokoro_link.infrastructure.llm.anthropic import AnthropicChatModel
from kokoro_link.infrastructure.llm.openai_compatible import OpenAICompatibleChatModel
from kokoro_link.infrastructure.llm.script_normalizer import ScriptNormalizingChatModel
from kokoro_link.infrastructure.prompt.prose_naturalness import PROSE_NATURALNESS_LINES
from kokoro_link.infrastructure.prompt.register_blocks import (
    render_diversity_evidence_block,
)
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _fingerprint_self_line,
    _render_recent_self_lines_block,
    _render_response_format_instruction,
    _render_retry_directive_block,
    _render_self_repetition_hint_block,
)
from kokoro_link.infrastructure.prompt.sections.order import SECTION_ORDER


def _asst(text: str) -> Message:
    return Message(role=MessageRole.ASSISTANT, kind=MessageKind.CHAT, content=text)


# ---- Phase A1: phrase_habit canonical dedup, filter & volatile cooldown ----

def test_phrase_habit_canonicalization_and_filter() -> None:
    assert canonicalize_phrase_habit("句尾常加「啦」") == canonicalize_phrase_habit(
        "句尾常加『啦』",
    )
    assert is_filtered_phrase_habit("常以『桃桃』稱呼對方") is True
    assert is_filtered_phrase_habit("句尾常加「啦」") is True
    assert is_filtered_phrase_habit("結尾常加『呢』") is True
    # Distinct multi-char catchphrase stays allowed.
    assert is_filtered_phrase_habit("猶豫時會先說『等我想一下』") is False
    assert extract_phrase_habit_tokens("猶豫時會先說『等我想一下』") == ("等我想一下",)


def test_detect_overused_phrase_habits_by_frequency_and_hint() -> None:
    msgs = [
        _asst("等我想一下再回你。"),
        _asst("好，我知道了。"),
        _asst("等我想一下，先去倒水。"),
        _asst("今天有點忙。"),
        _asst("等我想一下，晚點說。"),
    ]
    cooled = detect_overused_phrase_habits(
        ("猶豫時會先說『等我想一下』", "得意時補一句『就這樣』"),
        msgs,
        self_repetition_hint="",
    )
    assert cooled == ("猶豫時會先說『等我想一下』",)

    hint_cooled = detect_overused_phrase_habits(
        ("得意時補一句『就這樣』",),
        [_asst("早安"), _asst("吃飽了")],
        self_repetition_hint="最近老用「就這樣」收尾。",
    )
    assert hint_cooled == ("得意時補一句『就這樣』",)


def test_self_repetition_block_renders_cooldown_override() -> None:
    lines = _render_self_repetition_hint_block(
        hint="別再用兩段報備。",
        cooled_habits=("句尾常加『啦』",),
    )
    joined = "\n".join(lines)
    assert "口吻冷卻覆寫" in joined
    assert "句尾常加『啦』" in joined


# ---- Phase A2: retry_directive order, dynamic axes & format guidance ----

def test_retry_directive_sits_after_instructions_footer() -> None:
    assert SECTION_ORDER.index("instructions_footer") < SECTION_ORDER.index(
        "retry_directive",
    )


def test_retry_directive_tail_depends_on_lacks_novelty_axis() -> None:
    formulaic_only = "\n".join(
        _render_retry_directive_block(
            "拿掉微動作三明治", retry_axes=("formulaic", "imagery_relapse"),
        ),
    )
    assert "務必帶出至少一件具體的新事" not in formulaic_only
    assert "不要硬塞近況報備或動作套路" in formulaic_only

    novelty = "\n".join(
        _render_retry_directive_block(
            "沒新東西", retry_axes=("lacks_novelty",),
        ),
    )
    assert "務必帶出至少一件具體的新事" in novelty


def test_response_format_instructions_drop_template_triggers() -> None:
    texting = _render_response_format_instruction(
        PresenceFrame(
            surface=ChatSurface.MESSAGING,
            channel=ChatChannel.TELEGRAM,
            visibility=VisibilityMode.TEXT_ONLY,
            display_name="Telegram",
            access_context=AccessContext.TEXT_MESSAGE_ONLY,
        ),
    )
    assert "我剛剛在整理相簿" not in texting
    assert "不要每輪都剛好拆成兩段" in texting

    stage = _render_response_format_instruction(PresenceFrame.web_stage())
    assert "不要只用一個動詞帶過" not in stage
    assert "三明治" in stage


# ---- Phase A3: dedup hint & 5-turn structural fingerprints ----

def test_diversity_evidence_skips_duplicate_hint_when_requested() -> None:
    ev = ReplyDiversityEvidence(
        assistant_line_count=5,
        self_repetition_hint="重複兩段報備體",
    )
    with_hint = "\n".join(render_diversity_evidence_block(ev, include_hint_text=True))
    without_hint = "\n".join(render_diversity_evidence_block(ev, include_hint_text=False))
    assert "重複兩段報備體" in with_hint
    assert "重複兩段報備體" not in without_hint


def test_recent_self_lines_uses_compact_five_turn_fingerprints() -> None:
    msgs = [
        _asst(f"第{i}句開頭是一些日常對話內容，結尾停在這裡。\n\n第二段內容在這裡收尾。")
        for i in range(1, 7)
    ]
    lines = _render_recent_self_lines_block(recent_messages=msgs)
    assert "結構指紋" in lines[0]
    assert len(lines) == 6  # header + 5 newest
    assert "2段" in lines[1]
    assert "第6句" in lines[1]
    assert "第1句" not in "\n".join(lines)
    fp = _fingerprint_self_line("*我靠在門邊看你*\n\n怎麼了？……")
    assert "含*動作*" in fp
    assert "問句尾" in fp
    assert "含省略號" in fp


# ---- Phase B: proactive opener rotation & same-day story event dedup ----

def test_proactive_opener_rotation_hints_detect_templates() -> None:
    repeated = [
        "桃桃，我剛看到一件有趣的事……妳會選哪個？",
        "桃桃，剛煮好湯……妳喜歡清淡還是濃一點？",
        "桃桃，剛整理完書桌……妳週末會出門還是耍廢？",
    ]
    hints = build_proactive_opener_rotation_hints(repeated, player_address="桃桃")
    assert len(hints) >= 2
    joined = "\n".join(hints)
    assert "桃桃" in joined
    assert "二選一" in joined or "陳述句" in joined

    varied = [
        "外面開始起風了，記得帶件外套。",
        "剛想起上次聊的那家店。",
        "今天那盤煎豆腐意外成功。",
    ]
    assert build_proactive_opener_rotation_hints(varied, player_address="桃桃") == ()


def test_used_story_event_ids_today_and_proactive_evidence() -> None:
    now = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
    ev = StoryEvent(
        id="ev-1",
        character_id="c1",
        date=now.date().isoformat(),
        seed_id="seed-1",
        narrative="今天常去的小店換了新菜單，老闆推薦了新的麵。",
        emotional_tone="curious",
    )
    att = ProactiveAttempt(
        id="a1",
        character_id="c1",
        trigger=ProactiveTrigger.TICK,
        outcome=ProactiveOutcome.SENT,
        reason="share",
        message="今天常去的小店換了菜單，老闆推薦了一道新餐點。",
        decided_at=now,
    )
    used = _collect_used_story_event_ids_today(
        recent_sent_attempts=(att,),
        story_events=(ev,),
        now=now,
        local_tz=timezone.utc,
    )
    assert "ev-1" in used

    ctx = ProactiveContext(
        character=SimpleNamespace(id="c1", name="Jc"),  # type: ignore[arg-type]
        trigger=ProactiveTrigger.TICK,
        now=now,
        current_activity=None,
        upcoming_activities=[],
        schedule=None,
        idle_minutes=60.0,
        sent_today=1,
        last_proactive_at=now,
        recent_sent_attempts=(att,),
        self_repetition_hint="避開小店菜單重複。",
    )
    ev_out = _proactive_diversity_evidence(ctx)
    assert ev_out.self_repetition_hint == "避開小店菜單重複。"


# ---- Phase C: expanded cadence evidence & cross-process hint store ----

def test_cadence_evidence_new_signals() -> None:
    two_para = [
        "第一段話啦。\n\n第二段報備……",
        "另一個第一段啦。\n\n第二段還是報備……",
        "再來第一段啦。\n\n第二段依然報備……",
    ]
    notes = _cadence_evidence_lines(two_para)
    joined = "\n".join(notes)
    assert "恰好 2 段" in joined
    assert "省略號" in joined
    assert "「啦」" in joined

    stage = [
        "*低頭看* 嗯 *停了一下* 好",
        "*靠過去* 沒事 *抬眼* 走吧",
        "*拉住手* 別急 *偏頭* 等等",
    ]
    assert any("2 組以上 *動作*" in n for n in _cadence_evidence_lines(stage, is_stage=True))

    addr_open = ["桃桃，早安。", "桃桃，吃飯了。", "桃桃，休息一下。"]
    assert any("「桃桃」起手" in n for n in _cadence_evidence_lines(addr_open, operator_address="桃桃"))

    zero_q = [f"陳述句第{i}句，沒有問號。" for i in range(6)]
    assert any("連續 6 則皆無問句" in n for n in _cadence_evidence_lines(zero_q, is_texting=True))


@pytest.mark.asyncio
async def test_shared_self_repetition_hint_store_roundtrip() -> None:
    store: dict[str, str] = {}

    class _FakeRepo:
        async def get(self, key: str) -> str | None:
            return store.get(key)

        async def set(self, key: str, value: str) -> None:
            store[key] = value

        async def all(self) -> dict[str, str]:
            return dict(store)

    repo = _FakeRepo()
    assert await read_shared_self_repetition_hint(repo, "char-1") is None
    await write_shared_self_repetition_hint(repo, "char-1", "少用兩段報備。")
    assert await read_shared_self_repetition_hint(repo, "char-1", consume=True) == "少用兩段報備。"
    assert await read_shared_self_repetition_hint(repo, "char-1", consume=True) == "少用兩段報備。"
    assert await read_shared_self_repetition_hint(repo, "char-1", consume=True) is None


# ---- Phase D: SamplingOverrides, adapters & retry bump ----

def test_sampling_overrides_payload_and_retry_bump() -> None:
    base = SamplingOverrides(temperature=0.90, presence_penalty=0.35, frequency_penalty=0.20)
    bumped = base.with_retry_bump(
        temperature_bump=0.10, max_temperature=1.15, min_presence_penalty=0.45,
    )
    assert bumped.temperature == 1.0
    assert bumped.presence_penalty == 0.45
    assert bumped.frequency_penalty == 0.20

    model = OpenAICompatibleChatModel(
        provider_id="custom",
        base_url="https://example.com/v1",
        api_key="test-key",
        model="demo",
    )
    default_payload = model._build_payload("hi")
    assert "temperature" not in default_payload
    assert "presence_penalty" not in default_payload

    tuned = bind_sampling_overrides(model, base)
    payload = tuned._build_payload("hi")  # type: ignore[attr-defined]
    assert payload["temperature"] == 0.90
    assert payload["presence_penalty"] == 0.35
    assert payload["frequency_penalty"] == 0.20

    # Extra request params still win, and dropped_params auto-strip.
    model._extra_request_params = {"temperature": 0.55}
    tuned2 = model.with_sampling_overrides(base)
    assert tuned2._build_payload("hi")["temperature"] == 0.55
    model._quirks_for("demo").dropped_params.add("presence_penalty")
    assert "presence_penalty" not in tuned2._build_payload("hi")

    # ScriptNormalizingChatModel preserves wrapper on sampling clone.
    wrapped = ScriptNormalizingChatModel(model)
    wrapped_clone = bind_sampling_overrides(wrapped, base)
    assert isinstance(wrapped_clone, ScriptNormalizingChatModel)

    # Anthropic forwards temperature only when extended thinking is off.
    ant = AnthropicChatModel(api_key="k", model="claude-test", max_tokens=200)
    ant_tuned = ant.with_sampling_overrides(
        SamplingOverrides(temperature=0.85, top_p=0.9, presence_penalty=0.4),
    )
    ap = ant_tuned._build_payload("hi")
    assert ap["temperature"] == 0.85
    assert ap["top_p"] == 0.9
    assert "presence_penalty" not in ap
    ant_think = AnthropicChatModel(
        api_key="k", model="claude-test", max_tokens=2000, thinking_budget_tokens=1024,
    ).with_sampling_overrides(SamplingOverrides(temperature=0.85))
    assert "temperature" not in ant_think._build_payload("hi")


# ---- Phase E: shared prose naturalness lines present ----

def test_prose_naturalness_lines_cover_key_detox_rules() -> None:
    joined = "\n".join(PROSE_NATURALNESS_LINES)
    assert "物理常理與直白動詞" in joined
    assert "緊張與保護罐頭詞" in joined
    assert "對偶數值公式句" in joined
    assert "官僚系統拼裝詞" in joined
    assert "抽象空殼詞" in joined
    assert "硬抖機靈" in joined
