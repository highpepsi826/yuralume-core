"""Build deterministic diversity evidence for reply generation and gates."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence

from kokoro_link.contracts.embedder import EmbedderPort
from kokoro_link.contracts.reply_quality import ReplyDiversityEvidence
from kokoro_link.domain.entities.conversation import Message, MessageRole

_MAX_ASSISTANT_LINES = 8


async def build_reply_diversity_evidence(
    *,
    recent_messages: Sequence[Message],
    self_repetition_hint: str | None = None,
    embedder: EmbedderPort | None = None,
) -> ReplyDiversityEvidence:
    assistant_lines = _recent_assistant_lines(recent_messages)
    cadence_lines = _cadence_evidence_lines(assistant_lines)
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


def _recent_assistant_lines(messages: Sequence[Message]) -> list[str]:
    lines: list[str] = []
    for message in reversed(messages):
        if message.role is not MessageRole.ASSISTANT:
            continue
        text = " ".join(message.content.strip().split())
        if not text:
            continue
        lines.append(text)
        if len(lines) >= _MAX_ASSISTANT_LINES:
            break
    return list(reversed(lines))


def _cadence_evidence_lines(assistant_lines: Sequence[str]) -> tuple[str, ...]:
    """Descriptive syntax/rhythm observations (evidence only, never blocks)."""
    count = len(assistant_lines)
    if count < 3:
        return ()
    notes: list[str] = []

    question_flags = [line.rstrip().endswith(("？", "?")) for line in assistant_lines]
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

    opening_kinds = [_opening_signature(line) for line in assistant_lines[-3:]]
    if opening_kinds[0] is not None and len(set(opening_kinds)) == 1:
        notes.append("最近連續 3 則回覆都採用相似的開場形式起頭。")

    if count >= 4:
        lengths = [len(line) for line in assistant_lines]
        mean_len = statistics.fmean(lengths)
        if mean_len >= 25.0:
            cv = statistics.pstdev(lengths) / mean_len
            if cv < 0.15:
                notes.append(
                    f"近期 {count} 則回覆字數高度均勻（約 {round(mean_len)} 字，"
                    f"變異係數 {cv:.2f}），句長與段數節奏偏平滑。",
                )
    return tuple(notes)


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
