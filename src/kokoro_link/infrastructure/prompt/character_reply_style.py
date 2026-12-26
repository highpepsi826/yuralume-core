"""Per-character Author's Note and lightweight reply-preference toggles (I-52).

Rendered into the volatile recency tail (``author_note_and_preferences``,
between ``latest_user_message`` and ``character_voice_anchor``) so enabling or
tweaking preferences never invalidates the ``stable_prefix`` KV cache.

Empty config renders ``[]``, keeping all ``prompt_golden/`` snapshots
byte-identical.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Mapping

MAX_AUTHOR_NOTE_CHARS: Final[int] = 300
NSFW_LOCAL_MAX_AUTHOR_NOTE_CHARS: Final[int] = 120
NSFW_LOCAL_MAX_PREFERENCES: Final[int] = 2


@dataclass(frozen=True, slots=True)
class ReplyPreferenceOption:
    id: str
    label_key: str
    instruction: str
    stage_only: bool = False


REPLY_PREFERENCE_CATALOG: Final[tuple[ReplyPreferenceOption, ...]] = (
    ReplyPreferenceOption(
        id="no_godmoding",
        label_key="replyStyle.prefs.no_godmoding",
        instruction="只寫角色自己的言行與內心反應，絕不代寫對方的台詞、動作或替對方做決定。",
    ),
    ReplyPreferenceOption(
        id="more_dialogue",
        label_key="replyStyle.prefs.more_dialogue",
        instruction="以角色對白與互動反應為主，動作與環境描寫簡短精煉交代即可，避免大段旁白。",
        stage_only=True,
    ),
    ReplyPreferenceOption(
        id="shorter_replies",
        label_key="replyStyle.prefs.shorter_replies",
        instruction="本輪回覆偏向簡短俐落，先回應眼前最重要的一兩件事，不展開冗長鋪陳。",
    ),
    ReplyPreferenceOption(
        id="more_proactive",
        label_key="replyStyle.prefs.more_proactive",
        instruction="主動推進話題、提出具體互動或帶出新變化，同時把選擇權留給對方。",
    ),
    ReplyPreferenceOption(
        id="listen_first",
        label_key="replyStyle.prefs.listen_first",
        instruction="當對方傾訴煩惱或低落時，先接住與回應對方的感受，等對方開口求助再給建議。",
    ),
    ReplyPreferenceOption(
        id="male_focus_otome",
        label_key="replyStyle.prefs.male_focus_otome",
        instruction="描寫角色自身表現與近景感官時，用具體微動作與聲音距離（如停頓的尾音、抬眼視線、俯身靠近的細節）展現魅力，不用空洞形容詞自誇。",
    ),
    ReplyPreferenceOption(
        id="anti_cliche_bias",
        label_key="replyStyle.prefs.anti_cliche_bias",
        instruction="避開機械排比、否定式重定義、為文采而強行比喻與結尾空泛昇華，回歸具體事實與當下自然語感。",
    ),
)

_CATALOG_BY_ID: Final[Mapping[str, ReplyPreferenceOption]] = {
    opt.id: opt for opt in REPLY_PREFERENCE_CATALOG
}
_CANONICAL_ORDER: Final[tuple[str, ...]] = tuple(opt.id for opt in REPLY_PREFERENCE_CATALOG)


def normalize_preferences(raw: object) -> tuple[str, ...]:
    if not isinstance(raw, (list, tuple, set)):
        return ()
    seen = {
        str(item).strip()
        for item in raw
        if isinstance(item, str) and str(item).strip() in _CATALOG_BY_ID
    }
    return tuple(pref_id for pref_id in _CANONICAL_ORDER if pref_id in seen)


def normalize_author_note(raw: object, *, max_chars: int = MAX_AUTHOR_NOTE_CHARS) -> str:
    if not isinstance(raw, str):
        return ""
    return raw.strip()[:max_chars]


@dataclass(frozen=True, slots=True)
class CharacterReplyStyleConfig:
    author_note: str = ""
    preferences: tuple[str, ...] = ()
    applies_to_nsfw: bool = False

    @property
    def is_empty(self) -> bool:
        return not self.author_note.strip() and not self.preferences

    def to_dict(self) -> dict[str, object]:
        return {
            "author_note": normalize_author_note(self.author_note),
            "preferences": list(normalize_preferences(self.preferences)),
            "applies_to_nsfw": bool(self.applies_to_nsfw),
        }

    @classmethod
    def from_dict(cls, raw: object) -> "CharacterReplyStyleConfig":
        if not isinstance(raw, Mapping):
            return cls()
        return cls(
            author_note=normalize_author_note(raw.get("author_note")),
            preferences=normalize_preferences(raw.get("preferences")),
            applies_to_nsfw=bool(raw.get("applies_to_nsfw", False)),
        )


def render_character_reply_style_lines(
    config: CharacterReplyStyleConfig | None,
    *,
    is_stage: bool,
    content_mode: str = "normal",
    nsfw_local_friendly: bool = False,
) -> list[str]:
    """Render Author's Note and preference chips for the volatile prompt tail."""
    if config is None or config.is_empty:
        return []
    is_nsfw = (content_mode or "").strip().lower() == "nsfw"
    if is_nsfw and not config.applies_to_nsfw:
        return []

    active_prefs = [
        _CATALOG_BY_ID[pid]
        for pid in normalize_preferences(config.preferences)
        if not (_CATALOG_BY_ID[pid].stage_only and not is_stage)
    ]
    note = normalize_author_note(config.author_note)

    if is_nsfw and nsfw_local_friendly:
        active_prefs = active_prefs[:NSFW_LOCAL_MAX_PREFERENCES]
        note = note[:NSFW_LOCAL_MAX_AUTHOR_NOTE_CHARS].strip()

    if not active_prefs and not note:
        return []

    lines = [
        "【本角色回覆風格偏好（僅調整表達與互動傾向，不覆寫身分、事實與安全邊界）】",
    ]
    for opt in active_prefs:
        lines.append(f"- {opt.instruction}")
    if note:
        lines.append(f"- 作者註：{note}")
    return lines


__all__ = [
    "CharacterReplyStyleConfig",
    "MAX_AUTHOR_NOTE_CHARS",
    "NSFW_LOCAL_MAX_AUTHOR_NOTE_CHARS",
    "NSFW_LOCAL_MAX_PREFERENCES",
    "REPLY_PREFERENCE_CATALOG",
    "ReplyPreferenceOption",
    "normalize_author_note",
    "normalize_preferences",
    "render_character_reply_style_lines",
]
