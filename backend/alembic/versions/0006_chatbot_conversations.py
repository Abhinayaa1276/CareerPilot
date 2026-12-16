"""Add conversations table and conversational metadata columns to chat_messages.

Revision ID: 0006_chatbot_conversations
Revises: 0005_coding_assessment_ide
Create Date: 2026-12-16 13:45:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0006_chatbot_conversations"
down_revision = "0005_coding_assessment_ide"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "conversations" not in existing_tables:
        op.create_table(
            "conversations",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("topic_summary", sa.String(length=300), nullable=True),
            sa.Column("last_agent_used", sa.String(length=100), nullable=True),
            sa.Column("last_message_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_conversations_id", "conversations", ["id"], unique=False)
        op.create_index("ix_conversations_user_id", "conversations", ["user_id"], unique=False)

    chat_cols = {c["name"] for c in inspector.get_columns("chat_messages")}
    with op.batch_alter_table("chat_messages") as batch_op:
        if "conversation_id" not in chat_cols:
            batch_op.add_column(sa.Column("conversation_id", sa.Integer(), nullable=True))
            batch_op.create_index("ix_chat_messages_conversation_id", ["conversation_id"], unique=False)
        if "agent_used" not in chat_cols:
            batch_op.add_column(sa.Column("agent_used", sa.String(length=100), nullable=True))
        if "intent" not in chat_cols:
            batch_op.add_column(sa.Column("intent", sa.String(length=80), nullable=True))
        if "execution_mode" not in chat_cols:
            batch_op.add_column(sa.Column("execution_mode", sa.String(length=40), nullable=True))
        if "feedback" not in chat_cols:
            batch_op.add_column(sa.Column("feedback", sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("chat_messages") as batch_op:
        batch_op.drop_column("feedback")
        batch_op.drop_column("execution_mode")
        batch_op.drop_column("intent")
        batch_op.drop_column("agent_used")
        batch_op.drop_index("ix_chat_messages_conversation_id")
        batch_op.drop_column("conversation_id")

    op.drop_index("ix_conversations_user_id", table_name="conversations")
    op.drop_index("ix_conversations_id", table_name="conversations")
    op.drop_table("conversations")
