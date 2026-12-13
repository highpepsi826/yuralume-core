"""Add interaction_mode to messaging_accounts for I-40 dedicated co-presence channel.

Revision ID: c4p0s7ag10065
Revises: a2o9p3n10064
Create Date: 2026-12-13
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "c4p0s7ag10065"
down_revision = "a2o9p3n10064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("messaging_accounts", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "interaction_mode",
                sa.String(length=24),
                nullable=False,
                server_default="messaging",
            ),
        )
        batch_op.drop_constraint(
            "uq_messaging_accounts_platform_character",
            type_="unique",
        )
        batch_op.create_unique_constraint(
            "uq_messaging_accounts_platform_character_mode",
            ["platform", "character_id", "interaction_mode"],
        )


def downgrade() -> None:
    with op.batch_alter_table("messaging_accounts", schema=None) as batch_op:
        batch_op.drop_constraint(
            "uq_messaging_accounts_platform_character_mode",
            type_="unique",
        )
        batch_op.create_unique_constraint(
            "uq_messaging_accounts_platform_character",
            ["platform", "character_id"],
        )
        batch_op.drop_column("interaction_mode")
