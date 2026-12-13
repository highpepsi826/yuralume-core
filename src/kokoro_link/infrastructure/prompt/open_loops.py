"""Soft prompt rendering for due conversation open loops (I-35 Phase 2B)."""

from __future__ import annotations

from datetime import tzinfo, timezone

from kokoro_link.domain.entities.open_loop import (
    DEFAULT_MAX_CHAT_DUE_OPEN_LOOPS,
    DEFAULT_MAX_PROACTIVE_DUE_OPEN_LOOPS,
    OpenLoop,
)
from kokoro_link.domain.value_objects.timezone import to_timezone


def render_open_loops_lines(
    due_open_loops: tuple[OpenLoop, ...] | list[OpenLoop] | None,
    *,
    local_tz: tzinfo = timezone.utc,
    surface: str = "chat",
) -> list[str]:
    """Render soft conversational reminders for due player open loops.

    Returns ``[]`` when no open loop is due so prompts stay identical when
    nothing needs follow-up.
    """
    if not due_open_loops:
        return []
    limit = (
        DEFAULT_MAX_PROACTIVE_DUE_OPEN_LOOPS
        if surface == "proactive"
        else DEFAULT_MAX_CHAT_DUE_OPEN_LOOPS
    )
    items = [loop for loop in due_open_loops if loop is not None][:limit]
    if not items:
        return []

    if surface == "proactive":
        lines = [
            "你心裡還記得對方近期提過的一件懸而未決的事（柔和素材，可提可不提）：",
        ]
    else:
        lines = [
            "近期可自然關心的對方待辦／近況（已過追蹤時間；若本輪氣氛自然可順口問一句）：",
        ]
    for loop in items:
        created_local = to_timezone(loop.created_at, local_tz).strftime("%Y-%m-%d")
        lines.append(
            f"- {loop.topic}（約 {created_local} 提到）：{loop.context_note}",
        )
    lines.extend([
        "- 若使用者正在處理其他緊急事或心情沉重，先順著當下聊，不必硬插。",
        "- 不要像查進度表一樣逐條盤問；最多自然帶過其中一件，問過之後不要反覆追問。",
    ])
    return lines
