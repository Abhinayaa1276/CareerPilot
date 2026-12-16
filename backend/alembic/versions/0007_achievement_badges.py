"""Add achievement badges and user_badges tables.

Revision ID: 0007_achievement_badges
Revises: 0006_chatbot_conversations
Create Date: 2026-12-16 14:06:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0007_achievement_badges"
down_revision = "0006_chatbot_conversations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "badges" not in existing_tables:
        op.create_table(
            "badges",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("code", sa.String(length=80), nullable=False),
            sa.Column("title", sa.String(length=120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("category", sa.String(length=60), nullable=False),
            sa.Column("tier", sa.String(length=20), server_default=sa.text("'bronze'"), nullable=False),
            sa.Column("icon", sa.String(length=40), server_default=sa.text("'award'"), nullable=False),
            sa.Column("criteria_text", sa.String(length=240), nullable=False),
            sa.Column("target_value", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("sort_order", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_badges_id", "badges", ["id"], unique=False)
        op.create_index("ix_badges_code", "badges", ["code"], unique=True)
        op.create_index("ix_badges_category", "badges", ["category"], unique=False)

    if "user_badges" not in existing_tables:
        op.create_table(
            "user_badges",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("badge_id", sa.Integer(), nullable=False),
            sa.Column("progress_value", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("earned_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["badge_id"], ["badges.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("user_id", "badge_id", name="uq_user_badges_user_badge"),
        )
        op.create_index("ix_user_badges_id", "user_badges", ["id"], unique=False)
        op.create_index("ix_user_badges_user_id", "user_badges", ["user_id"], unique=False)
        op.create_index("ix_user_badges_badge_id", "user_badges", ["badge_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_user_badges_badge_id", table_name="user_badges")
    op.drop_index("ix_user_badges_user_id", table_name="user_badges")
    op.drop_index("ix_user_badges_id", table_name="user_badges")
    op.drop_table("user_badges")
    op.drop_index("ix_badges_category", table_name="badges")
    op.drop_index("ix_badges_code", table_name="badges")
    op.drop_index("ix_badges_id", table_name="badges")
    op.drop_table("badges")
