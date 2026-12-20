"""LLM-backed phrase-habit extractor (HUMANIZATION_ROADMAP §3.3).

Run from the dream pass. Reads the character's most recent assistant
lines and asks the model to name verbal habits the character keeps
reusing — 口頭禪 / 結尾語助詞 / 招呼開場 / 慣用句式. The output is fed
to ``BehavioralPatternObserverService`` which upserts them into the
``behavioral_patterns`` table keyed by ``(character_id, "phrase_habit",
description)``.

LLM-first: we do not regex / count tokens; the model judges what counts
as a habit. The Python side only clamps the result count (≤5) and rejects
empty / overly long strings.

The raw-text-to-JSON step lives in ``kokoro_link.llm_output``; this
module owns only the count clamp and the string-length filter.
"""

from __future__ import annotations

import logging
import re
from typing import Final

from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.contracts.active_llm import ActiveLLMProviderPort
from kokoro_link.contracts.llm import ChatModelPort
from kokoro_link.contracts.phrase_habit import PhraseHabitExtractorPort
from kokoro_link.llm_output import extract_array_outcome, log_parse_outcome

_LOGGER = logging.getLogger(__name__)
_MAX_HABITS: Final = 5
_MAX_HABIT_CHARS: Final = 80
_MIN_LINES_FOR_EXTRACTION: Final = 6

# Normalize quotation marks so 「啦」 and 『啦』 collapse to the same key.
_QUOTE_TRANS: Final = str.maketrans({
    "「": '"',
    "」": '"',
    "『": '"',
    "』": '"',
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
})
_ADDRESS_HABIT_RE: Final = re.compile(
    r"(?:常以|常用|總是|經常|習慣以|習慣用|常叫|喜歡叫|會暱稱).{0,16}(?:稱呼對方|叫對方|喊對方|稱呼使用者|叫使用者|暱稱對方)"
    r"|(?:稱呼對方|叫對方|喊對方|暱稱對方|喚對方|稱呼使用者|叫使用者|喊使用者|暱稱使用者)"
    r"|(?:以|用).{0,16}(?:稱呼|叫|喊|暱稱)(?:對方|使用者)",
)
_BARE_PARTICLE_CHARS: Final = frozenset("啦呢吧喔哦啊呀嘛欸咧咯唷喲嘿哈哼嗯耶誒噢哇呃唉喂嗨")
_PARTICLE_COMPOSED_CHARS: Final = _BARE_PARTICLE_CHARS | frozenset("了")
_FILLER_TOKENS: Final = frozenset(
    set(_BARE_PARTICLE_CHARS)
    | {
        "了啦", "好吧", "好啦", "對吧", "是吧", "嗯哼", "嗯嗯",
        "哈哈", "呵呵", "嘿嘿", "唉呀", "哎呀", "喔喔", "哦哦",
        "好喔", "好哦", "行吧", "算啦", "算了",
        "不過", "其實", "反正", "然後", "就是", "那個", "總之",
        "順便", "所以", "可是", "但是", "而且", "只是", "應該",
        "好像", "大概", "可能",
    }
)
_QUOTED_TOKEN_RE: Final = re.compile(r'["\']([^"\'\s]{1,12})["\']')
_PARTICLE_HABIT_HINT_RE: Final = re.compile(
    r"(?:句尾|結尾|收尾|尾音|語助詞|語氣詞|嘆詞|感嘆詞|開口|開場|轉折|連接詞|起手)",
)
_AI_FORMULA_HABIT_RE: Final = re.compile(
    r"不是[…\.・—\-，,\s]{0,6}(?:而是|是)"
    r"|越.{1,4}越"
    r"|多一(?:次|點|分).{0,8}多一(?:次|點|分)"
    r"|(?:不準|不准|別想跑|別想走|只準|只准)"
    r"|(?:你|妳)這樣.{0,6}我(?:會|就)"
    r"|(?:你|妳).{0,4}誇.{0,6}我.{0,4}會"
    r"|(?:好不好|可以嗎|對不對)[？?]?[\"']?\s*(?:收尾|結尾|問句)"
    r"|(?:我收下了|先收下|簽收|驗收|歸位|額度|補考)",
)
_ACTION_HABIT_RE: Final = re.compile(
    r"動作描寫|肢體動作|身體動作|肢體習慣|表情描寫"
    r"|把下巴抵|抵在對方頭頂|揉.{0,4}頭頂|摸.{0,4}頭"
    r"|嘴角(?:收不回來|壓不住|下不來|勾起|上揚)"
    r"|耳尖發紅|喉結滾動|指節收緊|呼吸一滯",
)
_EMOJI_HABIT_HINT_RE: Final = re.compile(r"(?:表情符號|emoji|常用.{1,4}表達)", re.IGNORECASE)
_ALNUM_OR_CJK_RE: Final = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
_EMOJI_EXTRACT_RE: Final = re.compile(r"(?:常用|愛用|習慣用|喜歡用)\s*([^\s\"'，。]{1,4})\s*表達")
_RELATIONSHIP_SELF_TITLE_RE: Final = re.compile(
    r"(?:自稱|稱自己|叫自己).{0,10}(?:男朋友|女朋友|男友|女友|老公|老婆|丈夫|妻子|伴侶|愛人)"
    r"|(?:以|用).{0,4}[\"']?(?:男朋友|女朋友|男友|女友|老公|老婆|丈夫|妻子|伴侶|愛人)[\"']?.{0,4}(?:自稱|稱自己)",
)


def canonicalize_phrase_habit(text: str) -> str:
    """Canonical key for deduplicating observed phrase habits across quote styles."""
    collapsed = " ".join((text or "").translate(_QUOTE_TRANS).strip().split())
    return collapsed.rstrip("。；;、，,.")


def extract_phrase_habit_tokens(text: str) -> tuple[str, ...]:
    """Extract quoted cue tokens from a habit description for cooldown checks."""
    normalized = (text or "").translate(_QUOTE_TRANS)
    tokens: list[str] = []
    seen: set[str] = set()
    for match in _QUOTED_TOKEN_RE.findall(normalized):
        token = match.strip().strip("~～….，,、！!？?")
        if token and token not in seen:
            seen.add(token)
            tokens.append(token)
    return tuple(tokens)


def _classify_phrase_habit_filter(text: str) -> str | None:
    """Return the filter category if *text* must be rejected, else ``None``."""
    cleaned = canonicalize_phrase_habit(text)
    if not cleaned:
        return "empty"
    if _ADDRESS_HABIT_RE.search(cleaned):
        return "address"
    if _RELATIONSHIP_SELF_TITLE_RE.search(cleaned):
        return "relationship_self_title"
    if _AI_FORMULA_HABIT_RE.search(cleaned):
        return "ai_formula"
    if _ACTION_HABIT_RE.search(cleaned):
        return "action_or_emoji"
    tokens = extract_phrase_habit_tokens(cleaned)
    if _EMOJI_HABIT_HINT_RE.search(cleaned):
        if tokens and all(not _ALNUM_OR_CJK_RE.search(tok) for tok in tokens):
            return "action_or_emoji"
        emoji_match = _EMOJI_EXTRACT_RE.search(cleaned)
        if emoji_match and not _ALNUM_OR_CJK_RE.search(emoji_match.group(1)):
            return "action_or_emoji"
        if not tokens and re.search(r"(?:表情符號|emoji)", cleaned, re.IGNORECASE):
            return "action_or_emoji"
    if tokens and _PARTICLE_HABIT_HINT_RE.search(cleaned):
        if all(
            tok in _FILLER_TOKENS
            or (1 <= len(tok) <= 2 and all(ch in _PARTICLE_COMPOSED_CHARS for ch in tok))
            for tok in tokens
        ):
            return "filler_or_transition"
    return None


def is_filtered_phrase_habit(text: str) -> bool:
    """Reject habits that belong elsewhere or reinforce generic/AI-cliché patterns.

    Categories (character/world/species-agnostic):
    1. Player-address habits (owned by ``address_preference``).
    2. Single, compound, or listed generic filler particles / interjections / transitions.
    3. AI formula / cliché sentence templates.
    4. Physical action / expression descriptions and pure-emoji habits.
    5. Generic relationship-role self-titles (e.g. boyfriend/girlfriend/husband/wife).
    """
    return _classify_phrase_habit_filter(text) is not None


class LLMPhraseHabitExtractor(PhraseHabitExtractorPort):
    def __init__(
        self,
        model: ChatModelPort | None = None,
        *,
        provider: ActiveLLMProviderPort | None = None,
        feature_key: str | None = None,
    ) -> None:
        self._resolver = ModelResolver(
            provider=provider, model=model, feature_key=feature_key,
        )

    async def extract(
        self, *, character_name: str, recent_lines: list[str],
    ) -> list[str]:
        if len(recent_lines) < _MIN_LINES_FOR_EXTRACTION:
            return []
        if await self._resolver.is_fake():
            return []

        prompt = _build_prompt(
            character_name=character_name, recent_lines=recent_lines,
        )
        try:
            raw = await self._resolver.generate(prompt)
        except Exception:
            _LOGGER.exception(
                "phrase_habit extractor LLM call failed character=%s",
                character_name,
            )
            return []

        # The prompt unconditionally asks for one JSON array (empty when
        # there's nothing stable to report), so a cut reply is worth
        # repairing and any non-clean parse is worth a log line.
        outcome = extract_array_outcome(raw)
        log_parse_outcome(_LOGGER, outcome, site="behavior.llm_phrase_habit_extractor")
        parsed = outcome.value
        if parsed is None:
            return []

        out: list[str] = []
        seen: set[str] = set()
        for entry in parsed:
            if not isinstance(entry, str):
                continue
            text = entry.strip()
            if not text or len(text) > _MAX_HABIT_CHARS:
                continue
            if is_filtered_phrase_habit(text):
                continue
            canonical = canonicalize_phrase_habit(text)
            if canonical in seen:
                continue
            seen.add(canonical)
            out.append(text)
            if len(out) >= _MAX_HABITS:
                break
        return out


def _build_prompt(*, character_name: str, recent_lines: list[str]) -> str:
    sample = "\n".join(f"- {line.strip()}" for line in recent_lines[-40:])
    return (
        f"以下是角色「{character_name}」最近的回覆片段。\n"
        "請以觀察者視角，指出該角色在語言上反覆出現、且具有辨識度的個人習慣，例如：\n"
        "- 標誌性的短句或複合口頭禪\n"
        "- 慣用招呼或開場短語。\n"
        "規則（寧缺勿濫）：\n"
        "- 寧缺勿濫：若近期對話未出現真正能區分角色個人聲線的獨特口頭禪，請直接輸出空陣列 `[]`。\n"
        "- 只列「至少在兩個不同時點都出現過」的習慣。\n"
        "- 最多 5 條；每條短句（30 字以內）。\n"
        "- 不要列「在某個情境下講過一次」的個案。\n"
        "- **不要列**純稱呼對方的方式（例如「常以『XX』稱呼對方」「常叫對方『XX』」——稱呼已由獨立欄位管理，重複回灌會導致每輪硬喊名字）。\n"
        "- **不要列**單字、複合或並列的泛用語助詞、嘆詞、開場詞或轉折詞（例如「啦」「了啦」「呢」「吧」「好吧」「喔」「欸」「嗯」「不過」「其實」）。\n"
        "- **不要列**動作或表情描寫（例如把下巴抵在頭頂、嘴角壓不住）、純 emoji 習慣、泛用關係角色自稱（男朋友／女朋友／老公／老婆）、AI 公式／管教／簽收套路（「不是……是……」「不準……」「你這樣……我會……」「先收下」），以及單純呼叫同伴或寵物本名。\n"
        "- 只保留內容性、可辨識的複合口頭禪或慣用短句；不要把情緒溫度、安撫姿態、療癒文風或抽象文體質感列成可回灌習慣。\n"
        "- 若某個模式只是『常常很溫柔 / 常常安撫 / 常常抒情』，但不是角色特有短句，請不要輸出。\n"
        "- 若沒有任何足夠穩固且具個人辨識度的習慣，輸出空陣列。\n"
        "輸出格式：只回傳一個 JSON 陣列，不要 markdown 或註解。\n"
        "範例輸出：[\"猶豫時會先說『等我想一下』\", \"得意時偶爾補一句『就這樣』\"]\n\n"
        "角色近期回覆樣本：\n"
        f"{sample}"
    )
