"""Player-owned contact policy for proactive messages (PF-16).

Adds the three settings §14.4 opens to the player: pursuit strength,
maximum silence, and carry-over when the daily quota is spent. Existing
rows keep the pre-PF-16 behaviour through the server defaults.

Revision ID: p16c0n7act10062
Revises: x3l8n0p10061
Create Date: 2026-11-29
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "p16c0n7act10062"
down_revision = "x3l8n0p10061"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "characters",
        sa.Column(
            "proactive_pursuit_strength",
            sa.String(length=16),
            nullable=False,
            server_default="auto",
        ),
    )
    op.add_column(
        "characters",
        sa.Column(
            "proactive_max_silence_hours",
            sa.Integer(),
            nullable=False,
            server_default="6",
        ),
    )
    op.add_column(
        "characters",
        sa.Column(
            "proactive_carry_over_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("characters", "proactive_carry_over_enabled")
    op.drop_column("characters", "proactive_max_silence_hours")
    op.drop_column("characters", "proactive_pursuit_strength")
