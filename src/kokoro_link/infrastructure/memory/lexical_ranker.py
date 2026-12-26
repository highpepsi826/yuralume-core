"""Pure Chinese bigram TF-IDF lexical ranker for hybrid memory recall (I-51).

No I/O or database access. Designed to score bounded in-memory candidate
pools (e.g. semantic pool + recent 120 rows from the indexed
``(character_id, created_at DESC)`` scan) without ever loading the full
``memory_items`` table.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from kokoro_link.domain.entities.memory_item import MemoryItem

_STOPWORDS: Final[frozenset[str]] = frozenset({
    "我們", "你們", "他們", "她們", "什麼", "哪裡", "現在", "之前", "以後",
    "多少", "時候", "請用", "一句", "回答", "記錄", "是否", "記得", "那個",
    "這個", "如何", "怎麼", "是誰", "的是", "一下", "可以", "沒有", "不是",
    "覺得", "知道", "因為", "所以", "但是", "如果", "真的", "還是", "就是",
    "今天", "明天", "昨天", "應該", "需要", "喜歡", "東西", "事情", "問題",
})

_SYNONYM_GROUPS: Final[tuple[tuple[str, ...], ...]] = (
    ("暗號", "口令", "密語", "密碼"),
    ("過敏", "忌口", "不能吃"),
    ("約定", "說好", "碰面", "見面", "相約"),
    ("號碼", "編號"),
    ("保管", "持有", "歸屬", "交給", "歸還"),
)

_ASCII_WORD_RE = re.compile(r"[a-z0-9_]{2,}")
_HAN_RUN_RE = re.compile(r"[\u3400-\u9fff]+")
_NOISE_RE = re.compile(r"不超過\d+字|最多\d+字|請.{0,3}回答")


def _expand_query_synonyms(text: str) -> str:
    lowered = text.lower()
    extras: list[str] = []
    for group in _SYNONYM_GROUPS:
        if any(term in lowered for term in group):
            extras.append(" ".join(group))
    return f"{lowered} {' '.join(extras)}" if extras else lowered


def extract_terms(text: str, *, expand_synonyms: bool = False) -> set[str]:
    """Extract lowercase ASCII tokens + Han bigrams with stopword filtering."""
    if not text:
        return set()
    cleaned = _NOISE_RE.sub("", text)
    if expand_synonyms:
        cleaned = _expand_query_synonyms(cleaned)
    else:
        cleaned = cleaned.lower()

    terms: set[str] = set()
    for match in _ASCII_WORD_RE.finditer(cleaned):
        terms.add(match.group(0))

    for match in _HAN_RUN_RE.finditer(cleaned):
        run = match.group(0)
        if len(run) == 1:
            terms.add(run)
        else:
            bigrams = [
                run[i : i + 2]
                for i in range(len(run) - 1)
                if run[i : i + 2] not in _STOPWORDS
            ]
            if bigrams:
                terms.update(bigrams)
    return terms


def _item_searchable_text(item: MemoryItem) -> str:
    parts = [item.content]
    if item.tags:
        parts.append(" ".join(item.tags))
    if item.location:
        parts.append(item.location)
    return " ".join(parts).lower()


def score_lexical_candidates(
    items: Sequence[MemoryItem] | Iterable[MemoryItem],
    query: str,
) -> tuple[dict[str, float], dict[str, int]]:
    """Score candidate memories against *query* using IDF + length damping.

    Returns ``(normalized_scores, zero_based_ranks)`` containing ONLY items
    with at least one lexical term match.
    """
    query_terms = extract_terms(query, expand_synonyms=True)
    if not query_terms:
        return {}, {}

    pool = list(items)
    if not pool:
        return {}, {}

    docs: dict[str, str] = {item.id: _item_searchable_text(item) for item in pool}
    doc_freq: dict[str, int] = {
        term: sum(1 for text in docs.values() if term in text)
        for term in query_terms
    }
    n_docs = len(pool)

    raw_scores: list[tuple[str, float]] = []
    for item_id, doc_text in docs.items():
        matched_weight = 0.0
        for term in query_terms:
            df = doc_freq[term]
            if df <= 0 or term not in doc_text:
                continue
            idf = math.log(1.0 + (n_docs + 1.0) / (1.0 + df))
            matched_weight += idf
        if matched_weight <= 0.0:
            continue
        length_damp = 1.0 + math.log(1.0 + len(doc_text) / 100.0)
        raw_scores.append((item_id, matched_weight / length_damp))

    if not raw_scores:
        return {}, {}

    raw_scores.sort(key=lambda pair: pair[1], reverse=True)
    max_score = raw_scores[0][1]
    normalized: dict[str, float] = {}
    ranks: dict[str, int] = {}
    for rank_idx, (item_id, val) in enumerate(raw_scores):
        normalized[item_id] = val / max_score if max_score > 0.0 else 0.0
        ranks[item_id] = rank_idx
    return normalized, ranks


def rrf_lexical_boost(
    rank_by_id: Mapping[str, int],
    item_id: str,
    *,
    weight: float = 0.12,
    k: float = 31.0,
) -> float:
    """Bounded RRF-like boost in ``(0, weight]`` for lexically matched items."""
    rank_idx = rank_by_id.get(item_id)
    if rank_idx is None or weight <= 0.0:
        return 0.0
    return weight * (k / (k + float(rank_idx)))


__all__ = [
    "extract_terms",
    "rrf_lexical_boost",
    "score_lexical_candidates",
]
