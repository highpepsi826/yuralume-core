"""Player-owned conflict response style for relationship conflicts (PF-16).

Adds the last §14.4 decision: how the character behaves when the two of
them are actually fighting — soothe, assert, or cool off. ``auto`` keeps
the choice with the persona and the moment. Existing rows default to
``auto``, which is the pre-PF-16 behaviour.

Revision ID: p16c0n7act10063
Revises: p16c0n7act10062
Create Date: 2026-11-29
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "p16c0n7act10063"
down_revision = "p16c0n7act10062"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "characters",
        sa.Column(
            "conflict_response_style",
            sa.String(length=16),
            nullable=False,
            server_default="auto",
        ),
    )


def downgrade() -> None:
    op.drop_column("characters", "conflict_response_style")
