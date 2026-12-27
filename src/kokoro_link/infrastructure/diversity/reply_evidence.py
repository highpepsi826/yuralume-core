"""Build deterministic diversity evidence for reply generation and gates."""

from __future__ import annotations

import math
import re
import statistics
from collections.abc import Sequence

from kokoro_link.contracts.embedder import EmbedderPort
from kokoro_link.contracts.reply_quality import ReplyDiversityEvidence
from kokoro_link.domain.entities.conversation import Message, MessageRole
from kokoro_link.infrastructure.behavior.llm_phrase_habit_extractor import (
    extract_phrase_habit_tokens,
)

_MAX_ASSISTANT_LINES = 8
_ACTION_SEGMENT_RE = re.compile(r"\*[^*\n]{2,}\*")
_ELLIPSIS_RE = re.compile(r"……|\.{3,}")
_BINARY_CHOICE_RE = re.compile(r"還是[^。！\n]{1,25}[？?]")
_TRACKED_PARTICLES = ("啦", "喔", "哦", "呢", "嘛")
_COOLDOWN_OVERUSE_RATIO = 0.35
_COOLDOWN_MIN_SAMPLES = 3
_MIRROR_MAX_PAIRS = 4
_MIRROR_MIN_USER_CHARS = 7
_MIRROR_LAUGHTER_RE = re.compile(
    r"^(哈{2,}|呵{2,}|嘻{2,}|嘿{2,}|噗+|笑死|欸+|哎呀|唉+|哇+|天啊|不是吧)",
)
_MIRROR_EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
_MIRROR_SWAPPED_STEMS: tuple[tuple[str, str], ...] = (
    ("你這樣", "我這樣"),
    ("妳這樣", "我這樣"),
    ("你怎麼", "我怎麼"),
    ("妳怎麼", "我怎麼"),
    ("你都", "我都"),
    ("妳都", "我都"),
    ("你每次", "我每次"),
    ("妳每次", "我每次"),
    ("你根本", "我根本"),
    ("妳根本", "我根本"),
    ("你竟然", "我竟然"),
    ("妳竟然", "我竟然"),
    ("你居然", "我居然"),
    ("妳居然", "我居然"),
)


async def build_reply_diversity_evidence(
    *,
    recent_messages: Sequence[Message],
    self_repetition_hint: str | None = None,
    embedder: EmbedderPort | None = None,
    operator_address: str = "",
    is_stage: bool = False,
    is_texting: bool = False,
) -> ReplyDiversityEvidence:
    raw_assistant_lines = _recent_raw_assistant_lines(recent_messages)
    assistant_lines = [" ".join(line.split()) for line in raw_assistant_lines]
    cadence_lines = (
        *_cadence_evidence_lines(
            raw_assistant_lines,
            operator_address=operator_address,
            is_stage=is_stage,
            is_texting=is_texting,
        ),
        *_user_mirroring_evidence_lines(recent_messages),
    )
    metadata: dict[str, object] = {}
    max_similarity: float | None = None
    mean_similarity: float | None = None
    if embedder is not None and getattr(embedder, "is_operational", False):
        try:
            vectors = await embedder.embed_many(assistant_lines)
            similarities = _pairwise_cosine([
                vector for vector in vectors if vector is not None
            ])
            if similarities:
                max_similarity = max(similarities)
                mean_similarity = sum(similarities) / len(similarities)
            metadata["embedding_checked"] = True
        except Exception as exc:  # fail-soft evidence path
            metadata["embedding_error"] = repr(exc)
    return ReplyDiversityEvidence(
        assistant_line_count=len(assistant_lines),
        max_self_similarity=max_similarity,
        mean_self_similarity=mean_similarity,
        self_repetition_hint=(self_repetition_hint or "").strip(),
        phrase_frequency_lines=_frequency_lines(self_repetition_hint),
        cadence_evidence_lines=cadence_lines,
        metadata=metadata,
    )


def _recent_raw_assistant_lines(messages: Sequence[Message]) -> list[str]:
    """Preserve paragraph breaks so cadence checks can see 2-para locks."""
    lines: list[str] = []
    for message in reversed(messages):
        if message.role is not MessageRole.ASSISTANT:
            continue
        text = message.content.strip()
        if not text:
            continue
        lines.append(text)
        if len(lines) >= _MAX_ASSISTANT_LINES:
            break
    return list(reversed(lines))


def _strip_leading_actions(text: str) -> str:
    return re.sub(r"^(?:\*[^*\n]+\*\s*)+", "", text.strip()).strip()


def _paragraph_count(text: str) -> int:
    return len([p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()])


def _cadence_evidence_lines(
    assistant_lines: Sequence[str],
    *,
    operator_address: str = "",
    is_stage: bool = False,
    is_texting: bool = False,
) -> tuple[str, ...]:
    """Descriptive syntax/rhythm observations (evidence only, never blocks)."""
    count = len(assistant_lines)
    if count < 3:
        return ()
    notes: list[str] = []
    flat_lines = [" ".join(line.split()) for line in assistant_lines]

    # Existing check 1: consecutive question endings
    question_flags = [
        bool(re.search(r"[？?][*」』\"'）)….\s]*$", line.rstrip()))
        for line in flat_lines
    ]
    question_total = sum(1 for flag in question_flags if flag)
    last_three_questions = all(question_flags[-3:])
    if last_three_questions:
        notes.append(
            f"近期 {count} 則回覆中有 {question_total} 則以問句收尾（含最近連續 3 則）。",
        )
    elif count >= 4 and (question_total / count) >= 0.75:
        notes.append(
            f"近期 {count} 則回覆中有 {question_total} 則以問句收尾，結尾節奏偏單一。",
        )

    # Existing check 2: consecutive identical opening signatures
    opening_kinds = [_opening_signature(line) for line in flat_lines[-3:]]
    if opening_kinds[0] is not None and len(set(opening_kinds)) == 1:
        notes.append("最近連續 3 則回覆都採用相似的開場形式起頭。")

    # Existing check 3: uniform reply lengths
    if count >= 4:
        lengths = [len(line) for line in flat_lines]
        mean_len = statistics.fmean(lengths)
        if mean_len >= 25.0:
            cv = statistics.pstdev(lengths) / mean_len
            if cv < 0.15:
                notes.append(
                    f"近期 {count} 則回覆字數高度均勻（約 {round(mean_len)} 字，"
                    f"變異係數 {cv:.2f}），句長與段數節奏偏平滑。",
                )

    # I-45 C1.1: consecutive exact 2-paragraph lock
    para_counts = [_paragraph_count(line) for line in assistant_lines[-3:]]
    if len(para_counts) == 3 and all(p == 2 for p in para_counts):
        notes.append(
            "最近連續 3 則回覆皆固定為恰好 2 段（空白行分段）；這輪可改用單段直回或調整段數。",
        )

    # I-45 C1.2: stage multi-action interleaving lock
    if is_stage:
        action_counts = [
            len(_ACTION_SEGMENT_RE.findall(line)) for line in assistant_lines[-3:]
        ]
        if len(action_counts) == 3 and all(c >= 2 for c in action_counts):
            notes.append(
                "同場最近連續 3 則都含 2 組以上 *動作* 交錯；本輪可改用純口語短回或單一動作。",
            )

    # I-45 C1.3: overused particle or ellipsis in last 5 replies
    window5 = flat_lines[-5:]
    if len(window5) >= 3:
        ellipsis_hits = sum(1 for line in window5 if _ELLIPSIS_RE.search(line))
        if ellipsis_hits >= 3:
            notes.append(
                f"近 {len(window5)} 則回覆中有 {ellipsis_hits} 則含省略號「……」，"
                "下輪改用乾淨的逗號與句號。",
            )
        for particle in _TRACKED_PARTICLES:
            hits = sum(1 for line in window5 if particle in line)
            if hits >= 3:
                notes.append(
                    f"近 {len(window5)} 則回覆中有 {hits} 則出現語助詞「{particle}」，"
                    "下輪請換掉此語尾慣性。",
                )
                break

    # I-45 C1.4: consecutive replies opening with the player address
    addr = (operator_address or "").strip()
    if addr and len(flat_lines) >= 3:
        if all(_strip_leading_actions(line).startswith(addr) for line in flat_lines[-3:]):
            notes.append(
                f"最近連續 3 則都以「{addr}」起手；本輪不要先喊稱呼，直接開口接話。",
            )

    # I-45 C1.5 / Phase F: zero-question texting drift (threshold 8 -> 6, neutral wording)
    if is_texting and count >= 6 and question_total == 0:
        notes.append(
            f"近期文字聊天連續 {count} 則皆無問句收尾；若符合角色性格且對方仍在互動，可視語境偶爾自然對對方表現好奇。",
        )

    # I-45 Phase F: soft balance note when texting replies become clipped dead-ends
    if is_texting and len(flat_lines) >= 3:
        tail3_raw = assistant_lines[-3:]
        tail3_flat = flat_lines[-3:]
        tail3_q = question_flags[-3:]
        if (
            all(len(line) <= 22 for line in tail3_flat)
            and all(_paragraph_count(raw) == 1 for raw in tail3_raw)
            and not any(tail3_q)
        ):
            notes.append(
                "最近連續 3 則文字回覆偏短且無問句或延伸；若角色設定並非冷淡省話型且對方仍在主動聊，"
                "本輪可依角色性格多給一點具體反應或留出延續空間。",
            )

    return tuple(notes)


def _spoken_compact(text: str) -> str:
    return "".join(ch for ch in text if ch.isalnum())


def _mirror_bigrams(text: str) -> set[str]:
    compact = _spoken_compact(text)
    if len(compact) < 2:
        return set()
    return {compact[i : i + 2] for i in range(len(compact) - 1)}


def _swap_pronouns(text: str) -> str:
    return text.translate(str.maketrans({"你": "我", "妳": "我", "我": "你"}))


def _extract_mirror_opener(text: str) -> str | None:
    stripped = _strip_leading_actions(text).lstrip()
    match = _MIRROR_LAUGHTER_RE.match(stripped)
    if match:
        token = match.group(1)
        if token[0] in ("哈", "呵", "嘻", "嘿", "噗", "欸", "唉", "哇"):
            return f"laugh:{token[0]}"
        return f"interj:{token}"
    compact = _spoken_compact(stripped)
    if len(compact) >= 3:
        return f"prefix:{compact[:3]}"
    return None


def _extract_emojis(text: str) -> set[str]:
    cleaned = text.replace("\ufe0f", "")
    return set(_MIRROR_EMOJI_RE.findall(cleaned))


def _user_mirroring_evidence_lines(
    recent_messages: Sequence[Message],
) -> tuple[str, ...]:
    """Detect repeated parroting of the user's opener, clause skeleton, or emojis.

    Conservative anti-contraction policy (I-45 Phase H, Option A):
    - Inspects up to the latest 4 adjacent ``(USER, ASSISTANT)`` pairs.
    - Skips short user turns (``<= 6`` compact alnum/CJK chars).
    - Emits neutral, positive-first guidance ONLY when at least 2 pairs hit.
    """
    pairs: list[tuple[str, str]] = []
    idx = len(recent_messages) - 1
    while idx >= 1 and len(pairs) < _MIRROR_MAX_PAIRS:
        curr = recent_messages[idx]
        prev = recent_messages[idx - 1]
        if curr.role is MessageRole.ASSISTANT and prev.role is MessageRole.USER:
            u_text = (prev.content or "").strip()
            a_text = (curr.content or "").strip()
            if u_text and a_text and len(_spoken_compact(u_text)) >= _MIRROR_MIN_USER_CHARS:
                pairs.append((u_text, a_text))
            idx -= 2
            continue
        idx -= 1
    if len(pairs) < 2:
        return ()

    opener_hits = 0
    skeleton_hits = 0
    emoji_hits = 0
    for u_text, a_text in pairs:
        a_spoken = _strip_leading_actions(a_text).lstrip()
        u_opener = _extract_mirror_opener(u_text)
        a_opener = _extract_mirror_opener(a_spoken)
        if u_opener is not None and u_opener == a_opener:
            opener_hits += 1

        u_emojis = _extract_emojis(u_text)
        a_emojis = _extract_emojis(a_spoken)
        if u_emojis and (u_emojis & a_emojis):
            emoji_hits += 1

        u_bigrams = _mirror_bigrams(u_text)
        if len(u_bigrams) >= 5:
            a_swapped_bigrams = _mirror_bigrams(_swap_pronouns(a_spoken))
            overlap = len(u_bigrams & a_swapped_bigrams) / len(u_bigrams)
            u_head = _spoken_compact(u_text)[:18]
            a_head = _spoken_compact(a_spoken)[:18]
            stem_hit = any(
                u_stem in u_head and a_stem in a_head
                for u_stem, a_stem in _MIRROR_SWAPPED_STEMS
            )
            if overlap >= 0.45 or (stem_hit and overlap >= 0.25):
                skeleton_hits += 1

    notes: list[str] = []
    if opener_hits >= 2 or skeleton_hits >= 2:
        notes.append(
            "近期連續多輪回覆與對方當輪的開場詞或句式骨架高度相近；"
            "本輪維持原本熱度與篇幅，直接用角色自己的反應、吐槽或延伸切入，"
            "不要像回音一樣照搬對方的開頭或換主詞複述原句。",
        )
    if emoji_hits >= 2:
        notes.append(
            "近期連續多輪複製了對方剛用過的同款 emoji；"
            "本輪維持原本對話熱度，依角色自身習慣決定是否使用或改用角色自己的表達方式。",
        )
    return tuple(notes)


def detect_overused_phrase_habits(
    phrase_habit_lines: Sequence[str],
    recent_messages: Sequence[Message],
    self_repetition_hint: str | None = None,
) -> tuple[str, ...]:
    """Identify active ``phrase_habit`` lines that are currently overused (Q1=A).

    Used strictly in the volatile prompt zone to override a prefix-cached
    ``phrase_habit`` entry without mutating the cacheable prefix itself.
    """
    if not phrase_habit_lines:
        return ()
    window = _recent_raw_assistant_lines(recent_messages)[-_MAX_ASSISTANT_LINES:]
    hint = (self_repetition_hint or "").strip()
    cooled: list[str] = []
    seen: set[str] = set()
    for habit in phrase_habit_lines:
        text = (habit or "").strip()
        if not text or text in seen:
            continue
        tokens = extract_phrase_habit_tokens(text)
        overused = False
        if tokens and hint and any(tok in hint for tok in tokens):
            overused = True
        if not overused and tokens and len(window) >= _COOLDOWN_MIN_SAMPLES:
            hit_count = sum(
                1 for line in window if any(tok in line for tok in tokens)
            )
            if (hit_count / len(window)) >= _COOLDOWN_OVERUSE_RATIO:
                overused = True
        if overused:
            seen.add(text)
            cooled.append(text)
    return tuple(cooled)


def build_proactive_opener_rotation_hints(
    recent_messages: Sequence[str],
    *,
    player_address: str = "",
) -> tuple[str, ...]:
    """Deterministic positive-framing shape suggestions for proactive openers (I-45 B2).

    Inspects up to the latest 3 sent proactive messages and returns 1–2
    actionable positive alternatives when repetitive templates cluster.
    Never blocks or rewrites messages.
    """
    recent = [msg.strip() for msg in recent_messages[:3] if msg and msg.strip()]
    if len(recent) < 2:
        return ()
    hints: list[str] = []
    addr = (player_address or "").strip()

    if addr:
        addr_hits = sum(1 for m in recent if m.startswith(addr))
        if addr_hits >= 2:
            hints.append(
                f"這則不要用「{addr}」起手，直接丟出一句想法、觀察或短句開場。",
            )

    q_or_binary = sum(
        1 for m in recent
        if _BINARY_CHOICE_RE.search(m)
        or bool(re.search(r"[？?]\s*$", m.rstrip()))
    )
    if q_or_binary >= 2:
        hints.append(
            "這則改用陳述句、半句留白或小吐槽收尾，不要用問句或「A 還是 B？」二選一考題。",
        )

    ellipsis_hits = sum(1 for m in recent if _ELLIPSIS_RE.search(m))
    if ellipsis_hits >= 2:
        hints.append(
            "這則改用乾淨的逗號與句號，不要使用省略號「……」。",
        )

    # I-45 Phase F: length/angle variety is now driven positively by the
    # 20-card proactive Roll-Card deck rather than pushing 15-25 char fragments.
    return tuple(hints[:2])


def _opening_signature(text: str) -> str | None:
    stripped = text.lstrip()
    if not stripped:
        return None
    if stripped[0] in ("*", "（", "(", "【"):
        return f"stage:{stripped[0]}"
    prefix = "".join(ch for ch in stripped[:3] if ch.isalnum())
    if len(prefix) >= 2:
        return f"prefix:{prefix[:2]}"
    return None


def _frequency_lines(self_repetition_hint: str | None) -> tuple[str, ...]:
    hint = (self_repetition_hint or "").strip()
    if not hint:
        return ()
    return (
        "self_repetition extractor 已點名近期模式；請把它當成頻率窗 evidence，而不是禁句清單。",
    )


def _pairwise_cosine(vectors: Sequence[Sequence[float]]) -> list[float]:
    similarities: list[float] = []
    for left_index in range(len(vectors)):
        for right_index in range(left_index + 1, len(vectors)):
            value = _cosine(vectors[left_index], vectors[right_index])
            if value is not None:
                similarities.append(value)
    return similarities


def _cosine(left: Sequence[float], right: Sequence[float]) -> float | None:
    if not left or not right or len(left) != len(right):
        return None
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return None
    return dot / (left_norm * right_norm)
