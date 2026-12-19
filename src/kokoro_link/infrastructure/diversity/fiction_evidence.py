"""Deterministic cadence & repetition evidence for Studio fiction critics (I-46 Phase 3).

Pure observation only — never blocks or rewrites prose. Feeds compact,
high-signal counts to ``FusionStoryCritic`` and ``BranchingDramaCritic`` so
the LLM critic catches long-form statistical habits instead of rubber-stamping
93–100% of paragraphs (measured in the 2026-12-19 production sample audit).
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from collections.abc import Sequence
from typing import Final

_MIN_TEXT_CHARS: Final = 150
_SHORT_TEXT_THRESHOLD: Final = 1500
_DIALOGUE_RE: Final = re.compile(r"「[^」]*」|『[^』]*』")
_SENT_SPLIT_RE: Final = re.compile(r"[。！？!?]+")
_PARA_SPLIT_RE: Final = re.compile(r"\n\s*\n")
_PADDING_SIMILE_RE: Final = re.compile(r"像(?:是在|是要|某種)")
_MICRO_BODY_RE: Final = re.compile(
    r"(?:指尖|指腹|指節|掌心|喉結|肩線|鎖骨|眉心|耳尖|下顎)",
)
_TRIPLE_LIST_RE: Final = re.compile(
    r"[^，。！？\n、]{1,10}、[^，。！？\n、]{1,10}、[^，。！？\n、]{1,10}",
)
_ANTITHESIS_RE: Final = re.compile(r"不是[^，。！？\n]{1,18}[，、](?:而)?是")
_ELLIPSIS_RE: Final = re.compile(r"……|…{2,}|\.{3,}")
_EMDASH_RE: Final = re.compile(r"——|--")
_CHINESE_RUN_RE: Final = re.compile(r"[\u4e00-\u9fff]{3,}")
_STOP_NGRAMS: Final[frozenset[str]] = frozenset({
    "的時候", "沒有說", "沒有回", "不知道", "看著他", "看著她", "看了他", "看了她",
    "一點點", "這時候", "那時候", "了一下", "了一口", "了起來", "了下來",
})


def build_fiction_cadence_evidence(
    text: str,
    *,
    character_names: Sequence[str] = (),
    target_max_chars: int | None = None,
) -> tuple[str, ...]:
    """Return compact observation bullets about prose cadence and repetition."""
    stripped = (text or "").strip()
    total_chars = len(stripped)
    if total_chars < _MIN_TEXT_CHARS:
        return ()

    is_short = total_chars < _SHORT_TEXT_THRESHOLD
    observations: list[str] = []

    # 1. Simile 「像」 overload in narration (top culprit in 2026-12-19 audit).
    narration = _DIALOGUE_RE.sub("", stripped)
    like_count = narration.count("像")
    like_per_1k = like_count / max(1, len(narration)) * 1000
    padding_similes = len(_PADDING_SIMILE_RE.findall(narration))
    if (like_count >= 4 and like_per_1k >= 4.5) or padding_similes >= 3:
        observations.append(
            f"旁白「像」出現 {like_count} 次（{like_per_1k:.1f}/千字；其中「像是在／像是要／像某種」{padding_similes} 次），請抽檢並刪改湊數比喻。",
        )

    # 2. Micro-body-part cliché concentration.
    body_hits = Counter(_MICRO_BODY_RE.findall(stripped))
    body_total = sum(body_hits.values())
    top_body_count = body_hits.most_common(1)[0][1] if body_hits else 0
    if (is_short and (body_total >= 4 or top_body_count >= 2)) or (
        not is_short and (body_total >= 10 or top_body_count >= 4)
    ):
        top_str = "、".join(f"{tok}×{cnt}" for tok, cnt in body_hits.most_common(3))
        observations.append(
            f"身體微部位套詞合計 {body_total} 次（{top_str}），請檢查是否反覆使用同一組動作反應。",
        )

    # 3. Triple-list parallelism & 「不是…(而)是…」 formula.
    triple_hits = len(_TRIPLE_LIST_RE.findall(stripped))
    anti_hits = len(_ANTITHESIS_RE.findall(stripped))
    formula_threshold = 2 if is_short else 3
    if triple_hits >= formula_threshold or anti_hits >= formula_threshold:
        observations.append(
            f"句式慣性統計：三連頓號排比 {triple_hits} 次、「不是…(而)是…」句型 {anti_hits} 次，若讀來機械請點出並建議打散。",
        )

    # 4. Consecutive paragraph openers & sentence-length uniformity.
    paras = [p.strip() for p in _PARA_SPLIT_RE.split(stripped) if p.strip()]
    consec = 1
    max_consec = 1
    prev_char = ""
    opener_char = ""
    for p in paras:
        ch = p[0]
        if ch and ch == prev_char and ch not in "「『（(":
            consec += 1
            if consec > max_consec:
                max_consec = consec
                opener_char = ch
        else:
            consec = 1
        prev_char = ch
    if max_consec >= 3:
        observations.append(
            f"存在連續 {max_consec} 段以「{opener_char}」開頭，建議錯落段首切入角度。",
        )

    sents = [s.strip() for s in _SENT_SPLIT_RE.split(narration) if len(s.strip()) >= 2]
    if len(sents) >= 8:
        lens = [len(s) for s in sents]
        mean_l = statistics.mean(lens)
        if mean_l > 0:
            cv = statistics.stdev(lens) / mean_l
            if cv < 0.35:
                observations.append(
                    f"旁白句長過於均勻（平均 {mean_l:.1f} 字，CV={cv:.2f}），建議穿插極短句與中長句拉開呼吸感。",
                )

    # 5. Punctuation density (…… / ——).
    ellip_count = len(_ELLIPSIS_RE.findall(stripped))
    emdash_count = len(_EMDASH_RE.findall(stripped))
    ellip_1k = ellip_count / max(1, total_chars) * 1000
    emdash_1k = emdash_count / max(1, total_chars) * 1000
    if (ellip_count >= 3 and ellip_1k >= 3.0) or (emdash_count >= 3 and emdash_1k >= 2.0):
        observations.append(
            f"標點密度偏高：「……」{ellip_count} 次（{ellip_1k:.1f}/千字）、「——」{emdash_count} 次（{emdash_1k:.1f}/千字），請核對是否戲劇化濫用。",
        )

    # 6. Repeated 3-4 char phrases in longer drafts (excluding character names).
    if total_chars >= 2000:
        clean_names = [n.strip() for n in character_names if n and len(n.strip()) >= 1]
        ngram_counts: Counter[str] = Counter()
        for chunk in _CHINESE_RUN_RE.findall(narration):
            for n in (4, 3):
                for i in range(len(chunk) - n + 1):
                    gram = chunk[i:i + n]
                    if gram in _STOP_NGRAMS:
                        continue
                    if any(name in gram for name in clean_names):
                        continue
                    if n == 4:
                        ngram_counts[gram] += 1
        repeated_4 = [(g, c) for g, c in ngram_counts.most_common(12) if c >= 5]
        if repeated_4:
            top_g = "、".join(f"「{g}」×{c}" for g, c in repeated_4[:4])
            observations.append(
                f"長文重複片語提醒：{top_g}；若非刻意呼應，請檢查是否為無意識重複。",
            )

    # 7. Word-count overshoot relative to story ceiling.
    if target_max_chars and total_chars > int(target_max_chars * 1.12):
        observations.append(
            f"篇幅超標：目前約 {total_chars} 字，高於目標上限 {target_max_chars} 字，請找出冗長注水或重複段落建議收斂。",
        )

    return tuple(observations)


def render_fiction_evidence_block(
    text: str,
    *,
    character_names: Sequence[str] = (),
    target_max_chars: int | None = None,
) -> str:
    """Render observations as a prompt section for critics, or empty string."""
    lines = build_fiction_cadence_evidence(
        text,
        character_names=character_names,
        target_max_chars=target_max_chars,
    )
    if not lines:
        return ""
    bullets = "\n".join(f"- {line}" for line in lines)
    return (
        "確定性節奏與重複統計（純觀測提示，供你對照原文核實；若確認影響閱讀，請開立具體 findings）：\n"
        f"{bullets}\n\n"
    )


__all__ = [
    "build_fiction_cadence_evidence",
    "render_fiction_evidence_block",
]
