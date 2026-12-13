"""Add conversation_open_loops table for I-35 Phase 2B (A2) open-loop tracking.

Revision ID: a2o9p3n10064
Revises: p16c0n7act10063
Create Date: 2026-12-13
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "a2o9p3n10064"
down_revision = "p16c0n7act10063"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversation_open_loops",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("character_id", sa.String(length=36), nullable=False),
        sa.Column("operator_id", sa.String(length=64), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=True),
        sa.Column("source_turn_id", sa.String(length=64), nullable=True),
        sa.Column("topic", sa.String(length=80), nullable=False),
        sa.Column("context_note", sa.String(length=280), nullable=False),
        sa.Column("follow_up_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.String(length=24),
            nullable=False,
            server_default="open",
        ),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("asked_surface", sa.String(length=24), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("close_reason", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["character_id"],
            ["characters.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_open_loops_due_lookup",
        "conversation_open_loops",
        ["character_id", "operator_id", "status", "follow_up_after"],
        unique=False,
    )
    op.create_index(
        "ix_open_loops_source_turn",
        "conversation_open_loops",
        ["source_turn_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_open_loops_source_turn", table_name="conversation_open_loops")
    op.drop_index("ix_open_loops_due_lookup", table_name="conversation_open_loops")
    op.drop_table("conversation_open_loops")
