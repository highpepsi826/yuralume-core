"""NSFW-mode writing direction: the ``intimacy_directive`` section.

Gating reads ``ctx.rails.content_mode``, the **write-time fact** the
conversation already records (``normal`` / ``nsfw``). It is not content
detection: nothing here inspects message text, so the project's
"no content scanning" stance in ``ContentFlow`` is untouched.

In NSFW mode (I-47), wording is loaded from external templates under
``data/prompts/chat/`` so operators can tune it via Prompt Customization
without redeploying, and splits cleanly between face-to-face ``stage``
(``chat/nsfw_intimacy_stage``) and phone-texting ``messaging``
(``chat/nsfw_intimacy_messaging``).

Zero-regression contract: in NORMAL mode the renderer returns ``[]``,
so the assembled prompt stays byte-identical and every prompt golden
still passes unchanged.
"""

from kokoro_link.application.services.nsfw_mode import CONTENT_MODE_NSFW
from kokoro_link.domain.value_objects.presence_frame import PresenceFrame
from kokoro_link.infrastructure.prompt.sections.context import (
    PromptSectionContext,
)
from kokoro_link.infrastructure.prompt.sections.dialogue import (
    _presence_frame_uses_texting_style,
)
from kokoro_link.infrastructure.prompt.sections.registry import (
    PromptSection,
    section,
)
from kokoro_link.infrastructure.prompts import get_default_loader


def _intimacy_directive(ctx: PromptSectionContext) -> list[str]:
    if ctx.rails.content_mode != CONTENT_MODE_NSFW:
        return []
    frame = ctx.dialogue.presence_frame or PresenceFrame.web_stage()
    if _presence_frame_uses_texting_style(frame):
        template_name = "chat/nsfw_intimacy_messaging"
    elif ctx.rails.nsfw_local_friendly:
        template_name = "chat/nsfw_intimacy_stage_local"
    else:
        template_name = "chat/nsfw_intimacy_stage"
    return list(get_default_loader().render_lines(template_name))


SECTIONS: tuple[PromptSection, ...] = (
    section("intimacy_directive", _intimacy_directive),
)
