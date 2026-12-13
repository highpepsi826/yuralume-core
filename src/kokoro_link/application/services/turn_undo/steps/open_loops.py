"""TU6 — remove open loops created during an undone turn."""

from __future__ import annotations

from kokoro_link.application.services.turn_undo.result import UndoTally
from kokoro_link.application.services.turn_undo.step import (
    UndoContext,
    UndoStep,
)


class OpenLoopDeleteStep(UndoStep):
    name = "open-loops"

    async def apply(self, context: UndoContext, tally: UndoTally) -> None:
        repository = context.deps.open_loops
        if repository is None:
            return
        journal = context.journal
        tally.deleted_open_loops = await repository.delete_created_since(
            journal.character_id,
            journal.conversation_id,
            journal.turn_started_at,
        )
