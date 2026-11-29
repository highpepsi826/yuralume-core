"""Migration smoke for the PF-16 contact-policy columns."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any


MIGRATION_PATH = (
    Path(__file__).parents[2]
    / "alembic"
    / "versions"
    / "p16c0n7act10062_contact_policy.py"
)


def _load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "test_character_contact_policy_migration_module",
        MIGRATION_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _RecordingOp:
    def __init__(self) -> None:
        self.added_columns: list[tuple[str, Any]] = []
        self.dropped_columns: list[tuple[str, str]] = []

    def add_column(self, table_name: str, column: Any) -> None:
        self.added_columns.append((table_name, column))

    def drop_column(self, table_name: str, column_name: str) -> None:
        self.dropped_columns.append((table_name, column_name))


def test_revision_chains_onto_the_previous_head() -> None:
    migration = _load_migration()

    assert migration.revision == "p16c0n7act10062"
    assert migration.down_revision == "x3l8n0p10061"


def test_upgrade_adds_the_three_contact_policy_columns(monkeypatch) -> None:  # noqa: ANN001
    migration = _load_migration()
    recorder = _RecordingOp()
    monkeypatch.setattr(migration, "op", recorder)

    migration.upgrade()

    assert [table for table, _column in recorder.added_columns] == [
        "characters",
        "characters",
        "characters",
    ]
    by_name = {column.name: column for _table, column in recorder.added_columns}
    assert set(by_name) == {
        "proactive_pursuit_strength",
        "proactive_max_silence_hours",
        "proactive_carry_over_enabled",
    }
    assert by_name["proactive_pursuit_strength"].nullable is False
    assert by_name["proactive_pursuit_strength"].server_default.arg == "auto"
    assert by_name["proactive_max_silence_hours"].server_default.arg == "6"
    assert by_name["proactive_carry_over_enabled"].nullable is False
    assert by_name["proactive_carry_over_enabled"].server_default is not None


def test_downgrade_drops_the_three_columns(monkeypatch) -> None:  # noqa: ANN001
    migration = _load_migration()
    recorder = _RecordingOp()
    monkeypatch.setattr(migration, "op", recorder)

    migration.downgrade()

    assert recorder.dropped_columns == [
        ("characters", "proactive_carry_over_enabled"),
        ("characters", "proactive_max_silence_hours"),
        ("characters", "proactive_pursuit_strength"),
    ]
