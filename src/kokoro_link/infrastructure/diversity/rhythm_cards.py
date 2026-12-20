"""World- and species-agnostic 20-card proactive Roll-Card deck (I-45 Phase F).

Proactive messages lack an immediate user message as an anchor, so without
positive variety levers models settle into a single opener skeleton. This module
draws one lightweight, positive rhythm/angle inspiration card per proactive
evaluation while avoiding the last 4 drawn cards for that character (persisted
fail-soft in ``app_runtime_settings`` under ``rhythm_deck:``, outside ``site.*``
— zero DB migration).

Design rules (strictly enforced):
- **Character / world / species agnostic:** zero hardcoded character names,
  pets, modern-human-only assumptions, or fixed persona tropes. Works equally
  well for modern humans, fantasy/isekai characters, non-humans, and AI.
- **LLM-first red line:** never reads or branches on ``CharacterDisposition``
  fields.
- **Adaptive world news / fictional lore (card #5):**
  - ``world_awareness_enabled and has_world_event_seed`` -> real injected news
    (own perspective, never invent unseen news).
  - ``world_frame != "modern"`` -> light fictional-world rumor/observation
    consistent with the character's setting (never rewrites canon or invents
    permanent fake NPCs / unagreed commitments).
  - Otherwise (modern with news disabled or no seed) -> card excluded.
- **Proactive only:** live chat deliberately does NOT use roll-cards.
"""

from __future__ import annotations

import json
import logging
import random
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from kokoro_link.contracts.runtime_settings import RuntimeSettingsRepositoryPort

_LOGGER = logging.getLogger(__name__)
_KEY_PREFIX: Final = "rhythm_deck:"
DEFAULT_AVOID_RECENT: Final = 4

SOFT_GUARDRAIL: Final = (
    "軟護欄：不限話題；完全依角色自身的世界觀、種族／身份、性格、說話風格與當下狀態自然演繹。"
    "若當下有更迫切的情緒、行程或劇情動機，一律以真實情境優先，不硬套牌面。"
)

_REAL_NEWS_GUIDANCE: Final = (
    "從上方系統提供的外界消息素材中挑一條有感觸的，用自己的觀點或情緒輕鬆聊起"
    "（不要當記者讀稿，也不要捏造沒提供的現實新聞）。"
)

_FICTIONAL_LORE_GUIDANCE: Final = (
    "順手聊一則貼合你自身世界觀與身處環境的輕量傳聞、街坊見聞或小異象，"
    "帶出你的看法或反應（保持輕量氛圍感，不製造改寫主線的重大災變、永久新 NPC 或未約定的長期承諾）。"
)


@dataclass(frozen=True, slots=True)
class RhythmCard:
    id: str
    category: str
    label: str
    guidance: str
    conditional_kind: str | None = None


PROACTIVE_RHYTHM_CARDS: Final[tuple[RhythmCard, ...]] = (
    # A. 眼前當下與環境感官 (4)
    RhythmCard(
        "moment_and_gap", "A", "眼前細節＋留縫",
        "從此刻身邊一個具體動靜或正在做的事切入，帶一點自己的感受，留一個對方隨口就能接的縫。",
    ),
    RhythmCard(
        "sensory_scene", "A", "感官氛圍切入",
        "先從此刻最鮮明的一種感官（聲音、氣味、溫度、光影或觸感，貼合角色自身感官方式）切入，再自然轉向對方。",
    ),
    RhythmCard(
        "mid_activity_twist", "A", "進行中的小插曲",
        "分享手邊剛發生的一件意外小插曲或小狀況（輕量有趣，不捏造重大危機），看對方會有什麼反應。",
    ),
    RhythmCard(
        "quiet_pause_thought", "A", "剛停下來的空檔",
        "趁剛結束一件事或放空的片刻，說出這一瞬間最先浮上心頭的念頭。",
    ),
    # B. 外界資訊與世界見聞 (3)
    RhythmCard(
        "world_news_or_lore", "B", "外界時事／世界見聞",
        _REAL_NEWS_GUIDANCE,
        conditional_kind="world_news_or_lore",
    ),
    RhythmCard(
        "interest_or_craft_tidbit", "B", "專長／興趣小發現",
        "分享一個貼合角色設定裡興趣、專長或知識領域中突然想到或注意到的小趣點。",
    ),
    RhythmCard(
        "ambient_observation", "B", "身邊環境微觀察",
        "聊一個剛剛路過、周遭或已知環境裡注意到的有趣小細節（不憑空編造長期事實）。",
    ),
    # C. 輕快互動與玩心 (4)
    RhythmCard(
        "crisp_hook", "C", "輕快短鉤",
        "用俐落的一兩句輕快節奏，拋出一個讓對方想吐槽、好奇或追問的引子，細節留到對方問再說。",
    ),
    RhythmCard(
        "playful_tease", "C", "輕度打趣／試探",
        "依角色本性輕輕逗對方一下、開個小玩笑或展現一點反差。",
    ),
    RhythmCard(
        "passing_odd_thought", "C", "靈光一閃的怪念頭",
        "突然冒出一個有點跳躍、奇特或天馬行空的念頭，丟給對方看反應。",
    ),
    RhythmCard(
        "light_vent", "C", "小小吐槽／微抱怨",
        "對眼前某件無傷大雅的小事發一點可愛或反差的小牢騷，自然引發對方接話。",
    ),
    # D. 雙向好奇與共同連結 (5)
    RhythmCard(
        "memory_callback", "D", "舊事新聯想",
        "自然勾起先前聊過的一件事或對方提過的細節，帶出此刻的新聯想（不是把舊問題重問一次）。",
    ),
    RhythmCard(
        "specific_curiosity", "D", "具體好奇",
        "簡短帶過自己當下狀態，對對方那邊的近況或想法拋出一個具體好答的小問題（避開二選一考題）。",
    ),
    RhythmCard(
        "small_opinion_ask", "D", "徵詢對方小意見",
        "拿一件輕鬆的小事問對方的看法或偏好，讓對方有參與感。",
    ),
    RhythmCard(
        "small_invitation", "D", "輕量邀約／提議",
        "順口提一個之後想一起做的事或想給對方看的東西，輕鬆不施壓。",
    ),
    RhythmCard(
        "reminded_of_you", "D", "想到合對方胃口的東西",
        "看到或想到某個東西直覺聯想到對方，隨口分享給對方。",
    ),
    # E. 溫度、延伸與自由呼吸 (4)
    RhythmCard(
        "extended_share", "E", "多說一點",
        "比平時多帶一點前因後果與想法（篇幅與是否自然拆兩則依角色本性決定）。",
    ),
    RhythmCard(
        "quiet_presence", "E", "低壓陪伴／想念",
        "單純表達此刻的在意、想念或靠近，不催回覆，但附帶一個屬於當下語境的具體細節。",
    ),
    RhythmCard(
        "candid_glimpse", "E", "坦白小情緒／反差面",
        "偶爾流露一點平時不太常直接講的真實小心緒或反差感。",
    ),
    RhythmCard(
        "free_flow", "E", "自由發揮",
        "本輪不設特定切入角度框架，完全順著當下最真實的動機與角色本性開口。",
    ),
)


def rhythm_deck_key(character_id: str) -> str:
    return f"{_KEY_PREFIX}{character_id}"


def _resolve_card_for_context(
    card: RhythmCard,
    *,
    world_awareness_enabled: bool,
    world_frame: str,
    has_world_event_seed: bool,
) -> RhythmCard | None:
    if card.conditional_kind != "world_news_or_lore":
        return card
    if world_awareness_enabled and has_world_event_seed:
        return RhythmCard(
            id=card.id,
            category=card.category,
            label="外界時事觀點",
            guidance=_REAL_NEWS_GUIDANCE,
            conditional_kind=card.conditional_kind,
        )
    frame = (world_frame or "modern").strip().lower()
    if frame and frame != "modern":
        return RhythmCard(
            id=card.id,
            category=card.category,
            label="世界見聞／傳聞",
            guidance=_FICTIONAL_LORE_GUIDANCE,
            conditional_kind=card.conditional_kind,
        )
    return None


def select_proactive_rhythm_card(
    *,
    recent_card_ids: Sequence[str] = (),
    world_awareness_enabled: bool = False,
    world_frame: str = "modern",
    has_world_event_seed: bool = False,
    avoid_recent: int = DEFAULT_AVOID_RECENT,
    rng: random.Random | None = None,
) -> tuple[RhythmCard, str]:
    """Select one eligible proactive rhythm card avoiding the recent window."""
    eligible: list[RhythmCard] = []
    for raw_card in PROACTIVE_RHYTHM_CARDS:
        resolved = _resolve_card_for_context(
            raw_card,
            world_awareness_enabled=world_awareness_enabled,
            world_frame=world_frame,
            has_world_event_seed=has_world_event_seed,
        )
        if resolved is not None:
            eligible.append(resolved)
    recent_set = set(recent_card_ids[-avoid_recent:]) if avoid_recent > 0 else set()
    candidates = [card for card in eligible if card.id not in recent_set] or eligible
    chooser = rng if rng is not None else random
    chosen = chooser.choice(candidates)
    prompt_block = (
        f"本則主動訊息的節奏與切角靈感牌（{chosen.label}）：\n"
        f"- {chosen.guidance}\n"
        f"- {SOFT_GUARDRAIL}"
    )
    return chosen, prompt_block


async def read_recent_proactive_card_ids(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
) -> tuple[str, ...]:
    if repo is None or not character_id:
        return ()
    try:
        raw = await repo.get(rhythm_deck_key(character_id))
    except Exception:
        _LOGGER.debug("rhythm_cards: read failed character=%s", character_id, exc_info=True)
        return ()
    if not raw or not raw.strip():
        return ()
    try:
        data = json.loads(raw)
    except Exception:
        return ()
    if not isinstance(data, list):
        return ()
    return tuple(item for item in data if isinstance(item, str) and item)


async def record_proactive_card_id(
    repo: RuntimeSettingsRepositoryPort | None,
    character_id: str,
    card_id: str,
    *,
    max_history: int = DEFAULT_AVOID_RECENT,
) -> tuple[str, ...]:
    if not card_id:
        return ()
    current = await read_recent_proactive_card_ids(repo, character_id)
    updated = (*current, card_id)[-max(1, int(max_history)):]
    if repo is None or not character_id:
        return updated
    try:
        await repo.set(
            rhythm_deck_key(character_id),
            json.dumps(list(updated), ensure_ascii=False),
        )
    except Exception:
        _LOGGER.debug("rhythm_cards: write failed character=%s", character_id, exc_info=True)
    return updated


__all__ = [
    "DEFAULT_AVOID_RECENT",
    "PROACTIVE_RHYTHM_CARDS",
    "RhythmCard",
    "SOFT_GUARDRAIL",
    "read_recent_proactive_card_ids",
    "record_proactive_card_id",
    "rhythm_deck_key",
    "select_proactive_rhythm_card",
]
