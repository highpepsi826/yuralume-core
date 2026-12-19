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
    r"(?:常以|常用|總是|經常|習慣以|習慣用|常叫|喜歡叫).{0,16}(?:稱呼對方|叫對方|喊對方|稱呼使用者|叫使用者)"
    r"|(?:稱呼對方為|稱呼使用者為)",
)
_BARE_PARTICLE_CHARS: Final = frozenset("啦呢吧喔哦啊呀嘛欸咧咯唷喲嘿哈哼嗯")
_QUOTED_TOKEN_RE: Final = re.compile(r'["\']([^"\'\s]{1,12})["\']')
_PARTICLE_HABIT_HINT_RE: Final = re.compile(r"(?:句尾|結尾|尾音|語助詞|語氣詞)")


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
        token = match.strip().strip("~～….")
        if token and token not in seen:
            seen.add(token)
            tokens.append(token)
    return tuple(tokens)


def is_filtered_phrase_habit(text: str) -> bool:
    """Reject habits that belong elsewhere or reinforce generic filler particles.

    - Pure player-address habits belong to ``address_preference`` (repeating them
      in ``phrase_habit`` causes the prompt to demand the nickname every turn).
    - Bare single-character generic sentence-final particles (e.g. 「啦」/「呢」)
      over-reinforce robotic repetition instead of preserving a distinct voice.
    """
    cleaned = canonicalize_phrase_habit(text)
    if not cleaned:
        return True
    if _ADDRESS_HABIT_RE.search(cleaned):
        return True
    tokens = extract_phrase_habit_tokens(cleaned)
    if (
        tokens
        and len(tokens) == 1
        and len(tokens[0]) == 1
        and tokens[0] in _BARE_PARTICLE_CHARS
        and _PARTICLE_HABIT_HINT_RE.search(cleaned)
    ):
        return True
    return False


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
        "- 慣用招呼或開場短語\n"
        "- 反覆出現且具角色特色的動作小癖好。\n"
        "規則：\n"
        "- 只列「至少在兩個不同時點都出現過」的習慣。\n"
        "- 最多 5 條；每條短句（30 字以內）。\n"
        "- 不要列「在某個情境下講過一次」的個案。\n"
        "- **不要列**純稱呼對方的方式（例如「常以『XX』稱呼對方」——稱呼已由獨立欄位管理，重複回灌會導致每輪硬喊名字）。\n"
        "- **不要列**單一泛用句尾助詞（例如裸的「啦」「呢」「吧」「喔」「啊」「呀」「嘛」），除非是該角色獨有且穩定的複合口頭禪。\n"
        "- 只保留內容性、可辨識的複合口頭禪、梗或慣用句式；不要把情緒溫度、安撫姿態、療癒文風或抽象文體質感列成可回灌習慣。\n"
        "- 若某個模式只是『常常很溫柔 / 常常安撫 / 常常抒情』，但不是角色特有短句，請不要輸出。\n"
        "- 若沒有任何足夠穩固的習慣，輸出空陣列。\n"
        "輸出格式：只回傳一個 JSON 陣列，不要 markdown 或註解。\n"
        "範例輸出：[\"猶豫時會先說『等我想一下』\", \"得意時偶爾補一句『就這樣』\"]\n\n"
        "角色近期回覆樣本：\n"
        f"{sample}"
    )
