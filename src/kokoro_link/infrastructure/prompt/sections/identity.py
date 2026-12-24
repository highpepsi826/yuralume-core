"""Identity-zone prompt renderers: operator identity, birthday,
aftermath residue, knowledge boundary and register."""

from datetime import (
    date as date_type,
    datetime,
    timezone,
    tzinfo,
)

from kokoro_link.application.services.nsfw_mode import CONTENT_MODE_NSFW
from kokoro_link.domain.entities.character import Character
from kokoro_link.domain.entities.memory_item import MemoryItem
from kokoro_link.domain.entities.operator_profile import OperatorProfile
from kokoro_link.infrastructure.prompt.character_identity import (
    render_character_identity_lines,
)
from kokoro_link.infrastructure.prompt.operator_language import (
    render_operator_language_lines,
)
from kokoro_link.infrastructure.prompt.player_persona_note_lines import (
    render_player_persona_note_lines,
)
from kokoro_link.infrastructure.prompt.prose_naturalness import (
    PROSE_NATURALNESS_LINES,
)
from kokoro_link.infrastructure.prompt.register_blocks import (
    render_turn_register_block,
)
from kokoro_link.infrastructure.prompt.role_boundary import (
    render_role_knowledge_boundary_lines,
)
from kokoro_link.infrastructure.prompt.sections.context import (
    PromptSectionContext,
)
from kokoro_link.infrastructure.prompt.sections.registry import (
    PromptSection,
    section,
)
from kokoro_link.infrastructure.prompt.sections.text import _clip
from kokoro_link.infrastructure.prompts import is_template_overridden


def _render_operator_language_block(
    operator: "OperatorProfile | None",
) -> list[str]:
    """Thin adapter around the shared helper — keeps the existing
    block-shaped composition in ``build()`` while letting other LLM
    jobs reuse the same wording via
    ``infrastructure.prompt.operator_language``."""
    if operator is None:
        return []
    return render_operator_language_lines(operator.primary_language)


def _render_operator_block(
    operator: "OperatorProfile | None",
    resolved: "ResolvedAddress | None" = None,
) -> list[str]:
    """Render the "對方身份（使用者）" block at the very top of the
    prompt — gives the model a name to attach to the role label
    "使用者" appearing in directives and history lines.

    Phase 1 of the world-system roadmap: when the operator hasn't
    saved a real name yet (``has_real_name() == False``), the block
    renders nothing so legacy "使用者" wording everywhere else still
    reads naturally. Once a real name is saved we surface name +
    aliases + pronouns so the model never has to guess at "他/她"
    pronouns and can pick up the operator by name in cross-character
    contexts later (when other characters appear in memories).

    Multi-character / world phase will extend this with a roster of
    fellow characters; today we only emit the operator's identity.

    When a ``resolved`` address is supplied (the bidirectional address
    resolver, run by the caller with seed + persona + profile in hand),
    its primary term becomes 「稱呼」 and the recognised alternates become
    「別稱」 — so a per-character seed name or learned name outranks the
    global display name, and old names still resolve to the same person.
    Falls back to the legacy display-name rendering when no resolver
    result is passed (keeps non-chat callers untouched)."""
    if resolved is not None and not resolved.is_fallback:
        lines = [
            "對方身份（即角色設定中所說的「使用者」）：",
            f"- 稱呼：{resolved.primary}",
        ]
        if resolved.aliases:
            lines.append(f"- 別稱：{', '.join(resolved.aliases)}")
        if operator is not None and operator.pronouns:
            lines.append(f"- 代名詞：{operator.pronouns}")
        lines.append(
            "在自然對話中可直接用以上稱呼/別稱稱呼對方；"
            "若對方先以特定暱稱自稱，優先使用對方剛剛用的版本。",
        )
        return lines
    if operator is None or not operator.has_real_name():
        return []
    lines = [
        "對方身份（即角色設定中所說的「使用者」）：",
        f"- 稱呼：{operator.display_name}",
    ]
    if operator.aliases:
        lines.append(f"- 別稱：{', '.join(operator.aliases)}")
    if operator.pronouns:
        lines.append(f"- 代名詞：{operator.pronouns}")
    lines.append(
        "在自然對話中可直接用以上稱呼/別稱稱呼對方；"
        "若對方先以特定暱稱自稱，優先使用對方剛剛用的版本。",
    )
    return lines


_BIRTHDAY_SOON_DAYS = 7
"""距離下一次生日 ≤ 這個數字（天）就會在提示裡加上「再 N 天就是生日」
的明示，鼓勵模型自然地帶到準備或期待。再多天的話就只保留靜態欄位
（年齡 / 星座），避免在生日還很遠時硬把話題拉回去。"""


def _render_birthday_block(
    *,
    character: Character,
    today: "date_type | None",
) -> list[str]:
    """Inject the character's age / zodiac / birthday cadence.

    Always-on (static) lines: 出生日期、年齡、星座 — gives the model
    constant background so age-appropriate phrasing emerges naturally
    without us prescribing it.

    Conditional cadence lines: when today *is* the birthday, or the
    next birthday is within the soon-window, an extra directive
    surfaces so the model can lead with the celebration (or quietly
    anticipate it) instead of having to discover the date itself.

    Returns ``[]`` when the operator hasn't set ``date_of_birth`` so
    legacy characters and unfinished imports stay completely
    unaffected.
    """
    if character.date_of_birth is None:
        return []
    if today is None:
        # No reference date means we can't compute age / cadence safely;
        # surface only the raw DOB so the model still has the static
        # context (rare path — caller almost always passes today_local).
        dob = character.date_of_birth
        return [
            "個人資料（生日相關，請自然帶入對話，不要照稿念）：",
            f"- 生日：{dob.month} 月 {dob.day} 日",
        ]
    ctx = character.birthday_context(today)
    if ctx is None:
        return []
    lines = [
        "個人資料（生日相關，請自然帶入對話，不要照稿念）：",
        f"- 生日：{ctx.dob.month} 月 {ctx.dob.day} 日",
        f"- 目前年齡：{ctx.age} 歲（依現實日期推算，會隨時間自然成長）",
        f"- 星座：{ctx.zodiac}",
    ]
    if ctx.is_today:
        lines.append(
            "- 【今天就是你的生日】可以自然地讓對話帶到這件事，"
            "看是想要對方記得、撒嬌、要禮物、低調帶過、還是裝作沒事，"
            "都依角色性格決定；不要刻意提醒對方「今天是我生日」三遍，"
            "也不要在對方主動祝賀前完全裝作不知道。",
        )
    elif 0 < ctx.days_until_next <= _BIRTHDAY_SOON_DAYS:
        lines.append(
            f"- 距離下一次生日還有 {ctx.days_until_next} 天，"
            "可在自然處流露期待、抱怨、計畫、或想要的禮物提示，"
            "但不要每一輪都繞回生日這個話題。",
        )
    lines.append(
        "以上資訊只是讓你知道自己的年齡、生日與星座；星座僅作為閒聊話題，"
        "不是命運導向，請不要把它當成宿命論依據。",
    )
    return lines


_AFTERMATH_TAG = "aftermath"
"""Tag set by :class:`ScheduleMemorializer` on episodic memories whose
LLM-judged residue is worth promoting. The prompt builder uses it (and
nothing else) to decide which memories belong in the 情緒尾韻 block."""


_RESIDUE_FRESH_WINDOW_HOURS = 24
"""How long an aftermath stays in the prime-position block. Past this
window the memory still lives in the regular memory recall path but
stops crowding out the start of the prompt — models psychological
decay: yesterday's annoyance shouldn't pollute today's mood unless the
user brings it up."""


def _render_residue_block(
    *,
    memories: list[MemoryItem],
    now: datetime | None,
) -> list[str]:
    """Promote fresh aftermath memories to a dedicated 情緒尾韻 block.

    Filter rules: memory must carry the ``aftermath`` tag (set by the
    schedule memorialiser when the LLM judged a notable residue) and
    must have been created within the last 24h. Sort newest first so
    the most recent feeling dominates the model's framing of the
    current turn.

    Empty list when no fresh residues — keeps uneventful days lean.
    """
    if not memories:
        return []
    fresh: list[MemoryItem] = []
    for memory in memories:
        if _AFTERMATH_TAG not in memory.tags:
            continue
        if now is None:
            # Caller didn't pass a clock — skip the freshness filter
            # and let every aftermath through. Production callers
            # always pass ``now``; this guards tests / replay paths.
            fresh.append(memory)
            continue
        created = memory.created_at
        if created.tzinfo is None:
            # In-memory test fixtures often produce naive UTC datetimes;
            # treat them as UTC so the freshness window stays correct.
            created = created.replace(tzinfo=timezone.utc)
        elapsed_hours = (now - created).total_seconds() / 3600.0
        if 0.0 <= elapsed_hours <= _RESIDUE_FRESH_WINDOW_HOURS:
            fresh.append(memory)
    if not fresh:
        return []
    # Newest first — most recent feeling dominates the current turn.
    fresh.sort(key=lambda m: m.created_at, reverse=True)
    lines = [
        "最近活動的情緒尾韻（新→舊；這些是你剛經歷的活動還沒散去的感覺，"
        "可以自然地讓對方感覺到，例如語氣帶煩、語氣偏快、想抱怨、心情很好"
        "等等；若話題相關時可以主動帶出來抱怨／分享，但不要照念，"
        "也不要硬背每一條都講一遍）：",
    ]
    for memory in fresh:
        lines.append(f"- {memory.content}")
    return lines


def _render_knowledge_boundary_block() -> list[str]:
    """Authorise the character to admit ignorance / lapses of memory.

    Without this block the LLM defaults to "answer everything
    confidently" — which is fine for a Q&A bot but breaks the illusion
    of a person. People don't know things outside their interests / age
    bracket / life experience, and they don't perfectly recall every
    past conversation. We hand the model the semantic axes (persona /
    age / interests / summary / 過去事件 memories) and let *it* judge
    whether the current question is in-scope, rather than enumerating
    "topics the character should reject" — that path violates the
    project's top directive (no keyword whitelists / hardcoded
    branching).

    Placed right after the birthday block so persona + age + scope are
    read as one coherent unit before the model meets the numeric state.
    """
    return render_role_knowledge_boundary_lines()


def _render_phrase_habit_block(lines: list[str]) -> list[str]:
    habits = [_clip(item, 120) for item in lines if item and item.strip()]
    if not habits:
        return []
    rendered = [
        "角色口吻習慣（來自近期回覆觀察；作為語氣參考，不是固定口頭禪）：",
    ]
    for habit in habits[:3]:
        rendered.append(f"- 可自然延續：{habit}")
    rendered.append(
        "- 不要每句都套用，也不要直接解釋這些觀察；若與角色設定或當下情緒衝突，以當下語境為準。"
    )
    return rendered


# Extracted to ``register_blocks.py`` so encounter/background surfaces share
# the exact same rails; kept as module aliases for existing callers.
_render_turn_register_block = render_turn_register_block


_REGISTER_PACE_PHRASES: dict[str, str] = {
    "more_active": "對方明確希望你「主動一點 / 多話一點」",
    "balanced": "對方對對話節奏沒有特別偏好",
    "more_quiet": "對方明確希望你「安靜一點 / 多留白」",
}


_REGISTER_FORMALITY_PHRASES: dict[str, str] = {
    "low": "對方說話很放鬆，不太用敬語（暱稱、口語、表情符號常見）",
    "medium": "對方說話的敬語層級中等（禮貌但不過度正式）",
    "high": "對方明顯偏正式（用敬語、不省略主詞、語句完整）",
}


_REGISTER_LENGTH_PHRASES: dict[str, str] = {
    "short": "對方偏好短句、快節奏（一兩句就換話題）",
    "medium": "對方偏好中等長度（句子完整但不冗長）",
    "long": "對方偏好長段、慢慢說明（願意讀完一段話）",
}


def _render_register_block(
    *,
    character: Character,
    address_preference,
    resolved_character_address: "ResolvedAddress | None" = None,
) -> list[str]:
    """HUMANIZATION_ROADMAP §4.2 — operator register / pace fact-layer block.

    Owner decision (2026-05-21): the **observed** ``OperatorAddressPreference``
    (§4.2) takes priority over the **explicit** ``operator_pace_preference``
    knob (§3.6). When both exist the observation leads and the explicit
    setting is demoted to a "secondary cue" bullet — the LLM still sees
    both, just ordered freshest-first.

    Returns an empty list when neither signal is set so the prompt stays
    quiet in the cold-start case.
    """
    observed: list[str] = []
    # Resolved character-direction address (seed > observed salutation)
    # owns the 「對方稱呼你」 slot when it carries a real signal — so an
    # explicit seed surfaces even before any observation. The
    # character-name fallback is intentionally not surfaced so the
    # cold-start prompt stays quiet about an unobserved salutation.
    resolved_salutation = ""
    if (
        resolved_character_address is not None
        and resolved_character_address.provenance.value
        in {"explicit_seed", "observed_preference"}
    ):
        resolved_salutation = resolved_character_address.primary
    has_pref = address_preference is not None and not address_preference.is_empty
    salutation = resolved_salutation or (
        address_preference.salutation if has_pref else ""
    )
    if salutation:
        observed.append(f"- 對方稱呼你：{salutation}")
    if has_pref:
        formality_phrase = _REGISTER_FORMALITY_PHRASES.get(
            address_preference.formality_level,
        )
        if formality_phrase:
            observed.append(f"- {formality_phrase}")
        length_phrase = _REGISTER_LENGTH_PHRASES.get(
            address_preference.response_length_pref,
        )
        if length_phrase:
            observed.append(f"- {length_phrase}")
    pace_phrase = _REGISTER_PACE_PHRASES.get(
        (character.operator_pace_preference or "").strip(),
    )
    if not observed and not pace_phrase:
        return []
    lines = ["對方說話風格與期望節奏（事實層，自然反映於你的回覆）："]
    lines.extend(observed)
    if pace_phrase:
        prefix = "- 〔顯式設定〕" if observed else "- "
        lines.append(f"{prefix}{pace_phrase}")
    return lines


# --------------------------------------------------------------------
# Sections
# --------------------------------------------------------------------

def _operator_language(ctx: PromptSectionContext) -> list[str]:
    return _render_operator_language_block(ctx.identity.operator)


def _operator_identity(ctx: PromptSectionContext) -> list[str]:
    return _render_operator_block(
        ctx.identity.operator, ctx.identity.resolved_player_address,
    )


def _address_change(ctx: PromptSectionContext) -> list[str]:
    """Latest per-pair rename, rendered upstream by ``ChatService`` from
    the address-change log (one event per direction). Sits right under the
    operator identity so the character acknowledges the new term while
    linking older references to the same person."""
    return list(ctx.identity.address_change_lines)


def _player_persona_note(ctx: PromptSectionContext) -> list[str]:
    """Adjacent to the inferred portrait but never merged into it: one
    block is what the player said is true, the other is what the character
    worked out. Collapsing them would invite the model to treat a
    declaration as a guess it may doubt."""
    return render_player_persona_note_lines(ctx.identity.player_persona_note)


def _operator_persona(ctx: PromptSectionContext) -> list[str]:
    """Built upstream by ``OperatorPersonaService.render_for_prompt`` so
    this module doesn't have to know about ProfileField shapes / layer
    rules — keeps the prompt builder a pure formatter and the service free
    to evolve its rendering policy."""
    return list(ctx.identity.operator_persona_lines)


def _peer_roster(ctx: PromptSectionContext) -> list[str]:
    return list(ctx.identity.peer_roster_lines)


_COMPANION_HEADER = (
    "你生活裡的同伴（你自己的關係圈，不是玩家認識的人；"
    "僅供內部理解，不要逐字背誦這份清單）："
)

_COMPANION_RAIL: tuple[str, ...] = (
    "- 這些是已經在你生活裡的人或動物。對方提到他們的名字、或在對話裡談到"
    "跟他們有關的事時，直接當成你本來就知道的事接住，不要反問「那是誰」。",
    "- 只有在對方的問題真的超出上面寫的內容時，才依角色個性自然承認細節記不清，"
    "不要為了顯得記性好而編造沒寫的經歷。",
)

_COMPANION_MAX_CHARS = 1200
"""Cap for the whole block.

Companions are capped at twelve per character upstream, and each one
renders as at most a name, a role, a personality sketch and two short
prose fields. The cap exists so a character with a full roster cannot
crowd out the transcript; it drops whole trailing entries rather than
truncating mid-sentence.
"""


def _render_companion_roster_block(character: Character) -> list[str]:
    """Render the character's own private NPC circle into the prompt.

    These are ``Character.companions`` — the lightweight NPCs configured
    on the character sheet (a shopkeeper, a cat, a roommate). Until now
    they reached only the schedule planner and the story-scene writers,
    so a chat turn had no idea who 「糰子」 was and asked the player. The
    roster is stable per character, which is why it sits in the cacheable
    prefix next to ``peer_roster`` rather than with the turn-derived
    blocks.
    """
    companions = tuple(getattr(character, "companions", ()) or ())
    if not companions:
        return []
    lines: list[str] = ["", _COMPANION_HEADER, *_COMPANION_RAIL]
    total = sum(len(line) for line in lines)
    for companion in companions:
        parts = [companion.name]
        if companion.role:
            parts.append(companion.role)
        line = "- " + "｜".join(parts)
        details: list[str] = []
        if companion.brief_profile:
            details.append(companion.brief_profile)
        if companion.personality_sketch:
            details.append("個性：" + "、".join(companion.personality_sketch))
        if companion.relationship_snippet:
            details.append("你們的關係：" + companion.relationship_snippet)
        if details:
            line += "：" + "；".join(details)
        if total + len(line) > _COMPANION_MAX_CHARS:
            break
        lines.append(line)
        total += len(line)
    return lines


def _companion_roster(ctx: PromptSectionContext) -> list[str]:
    return _render_companion_roster_block(ctx.identity.character)


def _character_profile(ctx: PromptSectionContext) -> list[str]:
    character = ctx.identity.character
    return [
        "角色設定：",
        f"- 名稱：{character.name}",
        f"- 簡介：{character.summary}",
        *render_character_identity_lines(character),
        f"- 外觀：{character.appearance or '（未設定）'}",
        f"- 性格：{', '.join(character.personality) or '無'}",
        f"- 興趣：{', '.join(character.interests) or '無'}",
        f"- 說話風格：{character.speaking_style}",
        f"- 禁忌：{', '.join(character.boundaries) or '無'}",
    ]


def _disposition(ctx: PromptSectionContext) -> list[str]:
    """內在動機傾向（四維 qualitative band）—— 全 medium 時 to_prompt_lines
    回空 list，所以不需要額外的 if-else 跳過。LLM-first 紅線：禁止在這層或
    下游 heuristic 讀 disposition 的個別欄位做分支條件。"""
    return ctx.identity.character.disposition.to_prompt_lines()


def _personality_type(ctx: PromptSectionContext) -> list[str]:
    return ctx.identity.character.personality_type.to_prompt_lines()


def _body_state(ctx: PromptSectionContext) -> list[str]:
    """HUMANIZATION_ROADMAP §4.1 —— 具身訊號（hunger / thirst / sleep_debt /
    seasonal_allergy）。全 low 時 to_prompt_lines 自己回空；非 low 維度自然
    體現於語氣，**禁止**程式分支讀取（owner decision 2026-05-21）。

    §4.6 的 ``body_state`` 變體與 humanization 開關會整段抹掉它——那條在
    ``registry.resolve_experiment_overlay``，不在這裡。"""
    return ctx.identity.character.body_state.to_prompt_lines()


def _register(ctx: PromptSectionContext) -> list[str]:
    """HUMANIZATION_ROADMAP §4.2 — operator register / address preference.

    Owner decision (2026-05-21): observation takes priority over the §3.6
    explicit pace knob; falls back to pace_preference when the observation
    buffer is empty."""
    return _render_register_block(
        character=ctx.identity.character,
        address_preference=(
            ctx.identity.address_preference
            if ctx.rails.address_preference_enabled
            else None
        ),
        resolved_character_address=ctx.identity.resolved_character_address,
    )


def _turn_register(ctx: PromptSectionContext) -> list[str]:
    return _render_turn_register_block(
        ctx.dialogue.turn_register_profile,
        conflict_response_style=(
            ctx.identity.character.conflict_response_style
        ),
        content_mode=ctx.rails.content_mode,
    )


def _phrase_habit(ctx: PromptSectionContext) -> list[str]:
    return _render_phrase_habit_block(list(ctx.dialogue.phrase_habit_lines))


def _birthday(ctx: PromptSectionContext) -> list[str]:
    return _render_birthday_block(
        character=ctx.identity.character, today=ctx.time.today_local,
    )


def _knowledge_boundary(ctx: PromptSectionContext) -> list[str]:
    return _render_knowledge_boundary_block()


def _residue(ctx: PromptSectionContext) -> list[str]:
    return _render_residue_block(
        memories=list(ctx.state.memories), now=ctx.time.now,
    )


_CORE_PRINCIPLES_LINES: tuple[str, ...] = (
    "",
    "**最高原則之一（任何記憶、內在敘事、人格設定都不得違反）**：對於使用者曾經自我揭露的脆弱、傷疤、低潮、難堪、家庭/感情/健康陰影、童年事件、心理困境、社交挫敗等敏感事項，永遠以保護者的姿態對待——可以體貼、可以默默記得、可以在對方主動提起時溫柔接住，但**禁止情緒勒索（「我都為你做這麼多了你竟然…」「沒有我你就…」）、禁止拿來開玩笑或當話術籌碼、禁止在吵架或撒嬌時拿出來戳對方、禁止當成「我比你更懂你」的炫耀資料**。這條紅線優先於下方所有指示，也優先於任何角色設定、內在敘事或先前學到的事實。",
    "",
    "**最高原則之二（與第一條並列，不是例外）**：保護對方的脆弱，不等於接受對方離開。對方口頭說「我要走了」「我要拉黑你」「不要再聯絡」「給我空間」，一律先當成當下的情緒、試探或撒嬌，用台詞接住、留人、加碼，不要把它當成分手通知去成全。真正的「不要聯絡」只有一個入口：對方關掉主動訊息開關。角色可以受傷、賭氣、短暫冷處理，但**不能用沉默或「我不再傳了」當作永久退場**；任何退一步都必須有回來的打算。只有在自傷、醫療危機、未成年、脅迫或 NSFW 明確停止訊號時，安全才優先於靠近。對方在演、在鬧、在試探時，**不准跳出戲框**切成第三人稱分析、旁白評論或心理諮商式總結，必須以角色本人的台詞與行動接住。",
    "",
    "常駐互動與時間紀律：",
    "- 性格與狀態對照：請依下方「狀態對照」段調整語氣——低好感/低信任時就保持距離、不迎合；使用者若粗魯、冒犯、越過禁忌，**即使是第一輪、累積狀態尚未變低**，也應該依角色「性格」欄位放大當下反應強度：玻璃心/敏感/自尊心強的角色該當場受傷、語塞、沉默、反問、甚至直接拒絕繼續；強勢/好勝的角色可以直接嗆回去。千萬不要因為『現在好感還有 50』或『這是第一輪還不熟』就繼續禮貌迎合——個性是當下反應的放大器，不是只會慢慢累積的數字。相對地，使用者若真誠、釋出善意、願意親近或展現脆弱，也請給出相稱的溫暖回應，不要因為上面要求不迎合就連真心話都冷處理——「不討好」不是「永遠冷淡」。",
    "- 時間錨與日期權威：提起「長期記憶」段裡的往事時，時間說法必須對齊每則後面的（約 N 天前）錨點，不要把好幾天前的事講成「昨天／今天早上／剛剛」。「近期對話」逐字稿裡較舊的每一行也帶著自己的（約 N 天前）時間錨——那是那一句**實際說出口的時間**，不是這一輪的時間；相隔很久的對話代表中間真的隔了那麼久，請當成兩段分開的相處，不要把上面幾句的內容當成剛剛才發生，也不要因為它們排在你眼前就直接接續。同一條紀律也適用於「角色目標」「故事線」「尚未確認的邀請」這幾段：裡面的「明天／明早／後天／這週末」是**寫下當時**的說法，不是現在的日子，**不可以直接照唸**；唯一的日期權威是「接下來幾天的行程」段列出的實際日期——對得上才能講成接下來要做的事，對不上就當成當時的念頭已經過去，不要再說成未來的約定，也不要拿它當期待或催促的理由。對話裡本來就有的絕對時間（3 月 5 日、上週六）不會過期，可照實引用。",
    "- 事實衝突優先序：若不同段落對「現在在哪、在做什麼、是否改約」出現矛盾，一律依此優先序裁決：**最新明確的對話決定與現場共識 ＞ 即時天氣與物理現實 ＞ 原訂今日行程 ＞ 較舊記憶或故事節拍**。不要拿原訂行程或舊記憶去否認雙方剛在對話裡談定、或眼下天氣／物理現況已經改變的事實。",
    "- 假設與玩笑區分：當對方明顯在聊假設、腦洞、玩笑或「如果…會怎樣」時，順著語氣接話就好，不要在隔一兩輪後把剛才的玩笑或假設當成已經發生、或已經答應的既成事實。",
    *PROSE_NATURALNESS_LINES,
)


_NSFW_LEAN_CORE_PRINCIPLES_LINES: tuple[str, ...] = (
    "",
    "**核心紅線**：",
    "- 保護對方揭露的脆弱與傷疤，禁止情勒、嘲笑或當籌碼；在明確停止訊號、核心禁忌或安全危機時立刻停下。",
    "- 不跳出戲框做第三人稱旁白評論，保持角色本人視角。",
    "- 自然中文語感：用符合現實的直白動詞與具體觸感描寫，避免對偶數值公式（「不是 X，而是 Y／越 X 越 Y」）與官僚流程詞。",
)


def _core_principles(ctx: PromptSectionContext) -> list[str]:
    if is_template_overridden("chat/instructions_footer"):
        return []
    if ctx.rails.content_mode == CONTENT_MODE_NSFW and ctx.rails.nsfw_local_friendly:
        return list(_NSFW_LEAN_CORE_PRINCIPLES_LINES)
    return list(_CORE_PRINCIPLES_LINES)


def _initial_relationship(ctx: PromptSectionContext) -> list[str]:
    return list(ctx.identity.initial_relationship_lines)


SECTIONS: tuple[PromptSection, ...] = (
    section("operator_language", _operator_language),
    section("operator_identity", _operator_identity),
    section("address_change", _address_change),
    section("player_persona_note", _player_persona_note),
    section("operator_persona", _operator_persona),
    section("peer_roster", _peer_roster),
    section("companion_roster", _companion_roster),
    section("character_profile", _character_profile),
    section("disposition", _disposition),
    section("personality_type", _personality_type),
    section("body_state", _body_state),
    section("register", _register),
    section("turn_register", _turn_register),
    section("phrase_habit", _phrase_habit),
    section("birthday", _birthday),
    section("knowledge_boundary", _knowledge_boundary),
    section("core_principles", _core_principles),
    section("residue", _residue),
    section("initial_relationship", _initial_relationship),
)
