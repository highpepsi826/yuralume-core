"""Add character_operator_relationship_states table for I-44 origin/state split.

Revision ID: r3l4ev0l10066
Revises: c4p0s7ag10065
Create Date: 2026-12-19
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "r3l4ev0l10066"
down_revision = "c4p0s7ag10065"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "character_operator_relationship_states",
        sa.Column("character_id", sa.String(length=36), nullable=False),
        sa.Column("operator_id", sa.String(length=64), nullable=False),
        sa.Column(
            "current_relationship_label",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "current_tone_distance",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "current_familiarity_boundary",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "current_living_arrangement",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "evolution_summary",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "evidence_note",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column(
            "source",
            sa.String(length=24),
            nullable=False,
            server_default="auto_dream",
        ),
        sa.Column(
            "manual_lock",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["operator_id"],
            ["operator_profiles.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("character_id", "operator_id"),
    )


def downgrade() -> None:
    op.drop_table("character_operator_relationship_states")
