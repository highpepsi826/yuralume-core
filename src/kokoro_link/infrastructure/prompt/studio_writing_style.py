"""Studio writing-style presets, player custom rules & style anchor (I-46 / I-50).

Shared by Fusion Story (writer + polisher) and Branching Drama (narrate +
scene_response + polisher). Extends I-46 with a 2x2 matrix distilled from
female-oriented AIRP craft (``CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md``):

- **SFW vs NSFW split**: SFW keeps ``web_novel`` as default and adds
  ``jinjiang_portrait`` + ``literary_sensual``; NSFW defaults to
  ``po18_intense`` with 3 PO18 presets and 3 independent toggles
  (``explicit_lexicon``, ``onomatopoeia``, ``dirty_talk_and_inner``).
- **Cloud LLM vs Local Single-Slot auto-tiering**: ``model_tier="cloud"``
  renders full female-oriented portraiture / fishbone deepening / sensory
  nuance; ``model_tier="local"`` renders compact high-density instructions
  and auto-downgrades heavy classical synesthesia (preventing pretentious
  hallucinations on quantized local models).

Zero migration: persisted via ``studio_writing_style_store.py`` in the existing
``app_runtime_settings`` table under the isolated ``studio_style:`` prefix.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Final, Mapping

DEFAULT_STUDIO_STYLE_PRESET: Final = "web_novel"
DEFAULT_NSFW_STUDIO_STYLE_PRESET: Final = "po18_intense"

VALID_SFW_STUDIO_STYLE_PRESETS: Final[tuple[str, ...]] = (
    "web_novel",
    "balanced",
    "plain_literary",
    "visual_novel",
    "jinjiang_portrait",
    "literary_sensual",
    "custom",
)
VALID_NSFW_STUDIO_STYLE_PRESETS: Final[tuple[str, ...]] = (
    "po18_intense",
    "po18_sweet",
    "po18_dark_tension",
    "custom",
)
VALID_STUDIO_STYLE_PRESETS: Final[tuple[str, ...]] = tuple(
    dict.fromkeys((*VALID_SFW_STUDIO_STYLE_PRESETS, *VALID_NSFW_STUDIO_STYLE_PRESETS)),
)
MAX_CUSTOM_STYLE_CHARS: Final = 500
MAX_STYLE_SAMPLE_CHARS: Final = 800

_PO18_LEXICON_LINE: Final = (
    "裹、絞、含、嘬、擠、嵌、剮蹭、撐、頂、撞、吮、吸嘬、顫抖、痙攣、"
    "緊致溫軟、濕漉漉、滾燙、軟白、臀瓣、肉壁、穴口、花穴、乳頭、淫水、精液"
)
_PO18_ONOMATOPOEIA_LINE: Final = "啪啪、噗嗤、咕唧、啾噗、滋滋、嗯啊、唔"

# (label, cloud_guidance, local_guidance)
_PRESET_GUIDANCE: Final[dict[str, tuple[str, str, str]]] = {
    "web_novel": (
        "明快網文節奏",
        "段落輕快俐落、節奏推進明快；多用具體強動詞與白描直接交代動作與衝突，少空轉鋪陳；對白幹脆有力帶互動張力；每幕或小節尾可自然停在轉折、反差或懸念鉤子上（不要硬塞偽哲理總結）。",
        "段落輕快俐落、節奏推進明快；多用具體強動詞與白描直接交代動作與衝突，少空轉鋪陳；對白幹脆有力帶互動張力；每幕或小節尾可自然停在轉折、反差或懸念鉤子上（不要硬塞偽哲理總結）。",
    ),
    "balanced": (
        "中性均衡",
        "現代短篇小說自然質感；描寫與對白比例均衡，長短句自然起伏，情緒克制而不冷硬。",
        "現代短篇小說自然質感；描寫與對白比例均衡，長短句自然起伏，情緒克制而不冷硬。",
    ),
    "plain_literary": (
        "克制白描",
        "極少使用修飾性形容詞，靠精準物件、動作與空間距離推進敘事；保留大量留白，避免直接點破或總結人物情緒。",
        "極少使用修飾性形容詞，靠精準物件、動作與空間距離推進敘事；保留大量留白，避免直接點破或總結人物情緒。",
    ),
    "visual_novel": (
        "細膩視覺小說",
        "注重鏡頭距離、五感細節與人物互動微張力；畫面有層次但克制俐落，嚴禁生理反應罐頭詞、比喻堆砌與偽哲理昇華。",
        "注重鏡頭距離、五感細節與人物互動微張力；畫面有層次但克制俐落，嚴禁生理反應罐頭詞、比喻堆砌與偽哲理昇華。",
    ),
    "jinjiang_portrait": (
        "晉江美型・魚骨細描",
        "融入女性向精品言情筆法：為出場角色保留獨立的視覺美型特寫（五官輪廓、眼型眸色、髮絲光澤與濕度、身形比例、衣料垂墜褶皺與光影角度變化）；以魚骨寫法深化當下這一刻的空間、材質、心理暗湧與互動張力，不靠拉長無關時間軸水劇情。維持男主迷人魅力與平等拉扯感，拒絕油膩粗糙、崩人設成木偶或說教腔。",
        "聚焦關鍵的女性向美型細節（眼神、髮絲、姿態、衣料與光影反差），以魚骨寫法把當下互動寫厚，不靠拉長無關日常水劇情；維持角色魅力與張力，句式乾淨自然，嚴禁油膩崩人設與裝酷偽文青。",
    ),
    "literary_sensual": (
        "東方細膩文學感",
        "追求優雅精準的現代中文質感：善用色彩、光澤、溫度、材質肌理與具體物件間的呼應營造氛圍，長短句交錯帶出克制而迷人的韻律感；避免空洞抽象堆砌、英譯長定語與裝酷偽文青怪話。",
        "（本地模型自動精簡）改以俐落精準的現代白描呈現色彩、溫度與材質觸感，句子清楚直白、少用複雜通感與華麗長定語，絕不寫裝酷偽文青怪話。",
    ),
    "po18_intense": (
        "PO18 濃烈肉文",
        "台灣 PO18 高分女性向 R18 筆法：同時寫足美型視覺張力（神態、微濕髮絲、肌理光影）與魚骨深化當下情慾；節奏緊湊火辣、直白露骨不淡出，該脫衣與進入抽插高潮就層層寫透。聚焦滾燙濕滑、脹滿酸麻、失控急喘與平等拉扯感，拒絕男主油膩崩人設、推拿說明書式報備與裝酷偽文青怪話。",
        "台灣 PO18 緊湊濃烈 R18 筆法：直白露骨不淡出，寫足褪衣、胸乳與私處花穴愛撫、實質進入抽插與痙攣高潮；直接寫快感刺激、脹滿撞擊與失控急喘，禁推拿說明書、禁報時、禁水字數與偽文青怪話。",
    ),
    "po18_sweet": (
        "PO18 甜蜜哄寵",
        "台灣 PO18 甜寵纏綿 R18 筆法：保留完整成人親密與實質高潮，絕不退回純愛不脫衣；以溫柔細膩的美型鏡頭與魚骨感官描寫放大體溫、呼吸、擁抱包覆感與耳畔軟聲哄愛，讓主導角色邊哄邊愛、動作不停，寫出濃情蜜意與被珍視的軟綿高潮，拒絕油膩與偽文青。",
        "台灣 PO18 甜寵 R18 筆法：保留完整褪衣、前戲愛撫與實質交合高潮，絕不寫成蓋棉被純聊天；主導角色邊軟聲哄愛邊主動推進動作，寫足體溫包覆、濕熱貼合與溫柔纏綿的快感，禁推拿流水帳與偽文青。",
    ),
    "po18_dark_tension": (
        "強佔拉扯・斯文敗類",
        "台灣 PO18 強佔拉扯 R18 筆法：刻畫衣冠楚楚與失控佔有之間的極致反差，善用眼神壓迫、距離逼近、聲線轉啞與心理拉扯放大張力；直白寫透強勢主導的褪衣、挑逗與激烈交合高潮。維持角色既有性格與女性向審美魅力，嚴禁醜化侮辱或油膩暴戾，僅在明確拒絕且身體退開時停下。",
        "台灣 PO18 強佔拉扯 R18 筆法：凸顯篤定掌控與失控佔有的反差，強勢主導褪衣、前戲與激烈交合高潮；台詞冷沉帶壓迫卻不崩人設、不油膩醜化，僅在明確拒絕且身體退開時停下。",
    ),
    "custom": (
        "自訂文風",
        "以玩家填寫的自訂文風指引與參考樣本為最高文風準則；若皆未填寫，則維持自然俐落、去 AI 腔的現代敘事。",
        "以玩家填寫的自訂文風指引與參考樣本為最高文風準則；若皆未填寫，則維持自然俐落、去 AI 腔的現代敘事。",
    ),
}


def normalise_studio_style_preset(raw: str | None) -> str:
    value = (raw or "").strip().lower()
    if value in _PRESET_GUIDANCE:
        return value
    if not value:
        return DEFAULT_STUDIO_STYLE_PRESET
    raise ValueError(
        f"writing style preset must be one of {sorted(VALID_STUDIO_STYLE_PRESETS)}",
    )


def _clamp_text(raw: str | None, limit: int) -> str:
    return (raw or "").strip()[:limit]


@dataclass(frozen=True, slots=True)
class StudioNsfwStyleOptions:
    """Fine-grained NSFW flavor toggles distilled from ChocoChip 1.5 (I-50)."""

    explicit_lexicon: bool = True
    onomatopoeia: bool = True
    dirty_talk_and_inner: bool = False

    def to_dict(self) -> dict[str, bool]:
        return {
            "explicit_lexicon": bool(self.explicit_lexicon),
            "onomatopoeia": bool(self.onomatopoeia),
            "dirty_talk_and_inner": bool(self.dirty_talk_and_inner),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "StudioNsfwStyleOptions":
        if not isinstance(data, Mapping):
            return cls()
        return cls(
            explicit_lexicon=bool(data.get("explicit_lexicon", True)),
            onomatopoeia=bool(data.get("onomatopoeia", True)),
            dirty_talk_and_inner=bool(data.get("dirty_talk_and_inner", False)),
        )


@dataclass(frozen=True, slots=True)
class StudioWritingStyle:
    """Resolved writing-style preference / per-work snapshot."""

    preset: str = DEFAULT_STUDIO_STYLE_PRESET
    custom_instructions: str = ""
    style_sample: str = ""
    nsfw_options: StudioNsfwStyleOptions = field(default_factory=StudioNsfwStyleOptions)

    def to_dict(self) -> dict[str, Any]:
        return {
            "preset": self.preset,
            "custom_instructions": self.custom_instructions,
            "style_sample": self.style_sample,
            "nsfw_options": self.nsfw_options.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any] | None) -> "StudioWritingStyle":
        if not isinstance(data, Mapping):
            return cls()
        raw_preset = str(data.get("preset") or DEFAULT_STUDIO_STYLE_PRESET)
        try:
            preset = normalise_studio_style_preset(raw_preset)
        except ValueError:
            preset = DEFAULT_STUDIO_STYLE_PRESET
        raw_opts = data.get("nsfw_options")
        opts = StudioNsfwStyleOptions.from_dict(
            raw_opts if isinstance(raw_opts, Mapping) else None,
        )
        return cls(
            preset=preset,
            custom_instructions=_clamp_text(
                str(data.get("custom_instructions") or ""),
                MAX_CUSTOM_STYLE_CHARS,
            ),
            style_sample=_clamp_text(
                str(data.get("style_sample") or ""),
                MAX_STYLE_SAMPLE_CHARS,
            ),
            nsfw_options=opts,
        )


def default_nsfw_studio_writing_style() -> StudioWritingStyle:
    return StudioWritingStyle(preset=DEFAULT_NSFW_STUDIO_STYLE_PRESET)


def normalise_studio_writing_style(
    *,
    preset: str | None = None,
    custom_instructions: str | None = None,
    style_sample: str | None = None,
    nsfw_options: StudioNsfwStyleOptions | Mapping[str, Any] | None = None,
) -> StudioWritingStyle:
    if isinstance(nsfw_options, StudioNsfwStyleOptions):
        resolved_opts = nsfw_options
    elif isinstance(nsfw_options, Mapping):
        resolved_opts = StudioNsfwStyleOptions.from_dict(nsfw_options)
    else:
        resolved_opts = StudioNsfwStyleOptions()
    return StudioWritingStyle(
        preset=normalise_studio_style_preset(preset),
        custom_instructions=_clamp_text(custom_instructions, MAX_CUSTOM_STYLE_CHARS),
        style_sample=_clamp_text(style_sample, MAX_STYLE_SAMPLE_CHARS),
        nsfw_options=resolved_opts,
    )


def render_studio_writing_style_block(
    style: StudioWritingStyle | None,
    *,
    content_mode: str = "normal",
    model_tier: str = "cloud",
) -> str:
    """Render prompt instructions for the active Studio writing style.

    ``model_tier`` is ``"cloud"`` (default) or ``"local"``; local tier trims
    heavy literary synesthesia and keeps instructions dense and concrete.
    """
    is_nsfw = content_mode == "nsfw"
    if style is None:
        resolved = default_nsfw_studio_writing_style() if is_nsfw else StudioWritingStyle()
    else:
        resolved = style

    label, cloud_guidance, local_guidance = _PRESET_GUIDANCE.get(
        resolved.preset,
        _PRESET_GUIDANCE[
            DEFAULT_NSFW_STUDIO_STYLE_PRESET if is_nsfw else DEFAULT_STUDIO_STYLE_PRESET
        ],
    )
    guidance = local_guidance if model_tier == "local" else cloud_guidance
    lines = [
        f"敘事文風設定（預設模式：{label}）：",
        f"- {guidance}",
    ]

    if is_nsfw or resolved.preset in ("po18_intense", "po18_sweet", "po18_dark_tension"):
        opts = resolved.nsfw_options
        if opts.explicit_lexicon:
            lines.append(
                f"- 直白色氣詞庫參考（自然融入，杜絕醫學報告腔）：{_PO18_LEXICON_LINE}。",
            )
        if opts.onomatopoeia:
            lines.append(
                f"- 擬聲詞自然融入（直接寫進段落正文，**嚴禁使用 `#` / `##` 標題語法獨立成段**）：{_PO18_ONOMATOPOEIA_LINE}。",
            )
        if opts.dirty_talk_and_inner:
            lines.append(
                "- 色氣粗口與內心獨白：情動失控時允許依角色性格吐出直白情慾粗口，並偶爾穿插簡短內心反差（不可長篇說教或崩人設）。",
            )
        if model_tier == "cloud":
            lines.append(
                "- 女性向品質底線：維持生理描寫準確合理、角色魅力不油膩不崩塌、拒絕重複套路與侮辱女主。",
            )

    if resolved.custom_instructions:
        lines.append(
            f"- 玩家自訂文風指引（在不違反角色人設與去 AI 腔底線前提下優先遵循）：{resolved.custom_instructions}",
        )
    if resolved.style_sample:
        lines.extend([
            "- 文風參考樣本（Few-Shot Style Anchor）：僅學習下段文字的**句長節奏、敘述距離、留白克制度與標點風格**；**嚴禁**抄襲樣本中的情節、角色、道具或原句：",
            "<<<",
            resolved.style_sample,
            ">>>",
        ])
    return "\n".join(lines)


__all__ = [
    "DEFAULT_NSFW_STUDIO_STYLE_PRESET",
    "DEFAULT_STUDIO_STYLE_PRESET",
    "MAX_CUSTOM_STYLE_CHARS",
    "MAX_STYLE_SAMPLE_CHARS",
    "StudioNsfwStyleOptions",
    "StudioWritingStyle",
    "VALID_NSFW_STUDIO_STYLE_PRESETS",
    "VALID_SFW_STUDIO_STYLE_PRESETS",
    "VALID_STUDIO_STYLE_PRESETS",
    "default_nsfw_studio_writing_style",
    "normalise_studio_style_preset",
    "normalise_studio_writing_style",
    "render_studio_writing_style_block",
]
