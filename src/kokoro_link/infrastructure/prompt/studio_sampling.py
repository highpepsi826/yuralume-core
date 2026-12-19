"""Conservative sampling helper for Studio prose generation (I-46 Phase 4B).

Isolated from chat/proactive ``site.llm_sampling``. Applied strictly to
fiction prose generation/polish paths — never to structured JSON planners,
critics, classifiers, or scene-interaction JSON responses.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from kokoro_link.application.services.model_resolver import ModelResolver
from kokoro_link.contracts.llm import SamplingOverrides, bind_sampling_overrides


def resolve_studio_sampling_overrides(
    provider: Callable[[], Any] | None,
) -> SamplingOverrides | None:
    """Project a ``StudioSamplingSettings`` snapshot into ``SamplingOverrides``."""
    if provider is None:
        return None
    settings = provider()
    if settings is None or not getattr(settings, "enabled", False):
        return None
    overrides = SamplingOverrides(
        temperature=getattr(settings, "temperature", None),
        top_p=getattr(settings, "top_p", None),
        presence_penalty=getattr(settings, "presence_penalty", None),
        frequency_penalty=getattr(settings, "frequency_penalty", None),
    )
    return None if overrides.is_empty else overrides


async def generate_with_studio_sampling(
    resolver: ModelResolver,
    prompt: str,
    sampling_settings_provider: Callable[[], Any] | None = None,
) -> str:
    """Resolve the model, bind conservative Studio sampling if enabled, and generate."""
    overrides = resolve_studio_sampling_overrides(sampling_settings_provider)
    if overrides is None:
        return await resolver.generate(prompt)
    model, model_id = await resolver.resolve()
    bound = bind_sampling_overrides(model, overrides)
    if model_id is not None:
        return await bound.generate(prompt, model=model_id)
    return await bound.generate(prompt)


__all__ = [
    "generate_with_studio_sampling",
    "resolve_studio_sampling_overrides",
]
