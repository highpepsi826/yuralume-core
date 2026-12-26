"""Shared DTO for Studio writing-style settings (I-46 Phase 4A / I-50)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from kokoro_link.infrastructure.prompt.studio_writing_style import (
    DEFAULT_STUDIO_STYLE_PRESET,
    MAX_CUSTOM_STYLE_CHARS,
    MAX_STYLE_SAMPLE_CHARS,
    StudioNsfwStyleOptions,
    StudioWritingStyle,
    normalise_studio_style_preset,
    normalise_studio_writing_style,
)


class StudioNsfwStyleOptionsPayload(BaseModel):
    explicit_lexicon: bool = True
    onomatopoeia: bool = True
    dirty_talk_and_inner: bool = False

    def to_domain(self) -> StudioNsfwStyleOptions:
        return StudioNsfwStyleOptions(
            explicit_lexicon=self.explicit_lexicon,
            onomatopoeia=self.onomatopoeia,
            dirty_talk_and_inner=self.dirty_talk_and_inner,
        )

    @classmethod
    def from_domain(
        cls, options: StudioNsfwStyleOptions,
    ) -> "StudioNsfwStyleOptionsPayload":
        return cls(
            explicit_lexicon=options.explicit_lexicon,
            onomatopoeia=options.onomatopoeia,
            dirty_talk_and_inner=options.dirty_talk_and_inner,
        )


class StudioWritingStylePayload(BaseModel):
    preset: str = Field(default=DEFAULT_STUDIO_STYLE_PRESET, max_length=32)
    custom_instructions: str = Field(default="", max_length=MAX_CUSTOM_STYLE_CHARS)
    style_sample: str = Field(default="", max_length=MAX_STYLE_SAMPLE_CHARS)
    nsfw_options: StudioNsfwStyleOptionsPayload | None = None

    @field_validator("preset")
    @classmethod
    def _check_preset(cls, value: str) -> str:
        return normalise_studio_style_preset(value)

    def to_domain(self) -> StudioWritingStyle:
        return normalise_studio_writing_style(
            preset=self.preset,
            custom_instructions=self.custom_instructions,
            style_sample=self.style_sample,
            nsfw_options=(
                self.nsfw_options.to_domain()
                if self.nsfw_options is not None
                else None
            ),
        )

    @classmethod
    def from_domain(cls, style: StudioWritingStyle) -> "StudioWritingStylePayload":
        return cls(
            preset=style.preset,
            custom_instructions=style.custom_instructions,
            style_sample=style.style_sample,
            nsfw_options=StudioNsfwStyleOptionsPayload.from_domain(style.nsfw_options),
        )


__all__ = ["StudioNsfwStyleOptionsPayload", "StudioWritingStylePayload"]
