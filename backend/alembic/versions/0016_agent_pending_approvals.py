"""Add agent_pending_approvals table for secure single-use agent action confirmation.

Revision ID: 0016_agent_pending_approvals
Revises: 0015_ensure_contact_and_revoked_tokens
Create Date: 2026-12-17 14:40:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0016_agent_pending_approvals"
down_revision = "0015_ensure_contact_and_revoked_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "agent_pending_approvals" not in existing_tables:
        op.create_table(
            "agent_pending_approvals",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("execution_id", sa.String(length=64), nullable=False),
            sa.Column("thread_id", sa.String(length=128), nullable=False),
            sa.Column("agent_name", sa.String(length=80), nullable=False),
            sa.Column("tool_name", sa.String(length=120), nullable=False),
            sa.Column("permission_level", sa.String(length=30), nullable=False),
            sa.Column("pending_call_id", sa.String(length=120), nullable=True),
            sa.Column("canonical_args_json", sa.Text(), nullable=False),
            sa.Column("args_hash", sa.String(length=64), nullable=False),
            sa.Column(
                "current_state_summary_json",
                sa.Text(),
                server_default=sa.text("'{}'"),
                nullable=False,
            ),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("idempotency_key", sa.String(length=80), nullable=False),
            sa.Column("status", sa.String(length=24), server_default=sa.text("'pending'"), nullable=False),
            sa.Column("execution_attempt", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("business_applied_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("tool_result_json", sa.Text(), nullable=True),
            sa.Column("result_snapshot_json", sa.Text(), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_agent_pending_approvals_id", "agent_pending_approvals", ["id"], unique=False)
        op.create_index("ix_agent_pending_approvals_user_id", "agent_pending_approvals", ["user_id"], unique=False)
        op.create_index(
            "ix_agent_pending_approvals_execution_id", "agent_pending_approvals", ["execution_id"], unique=False
        )
        op.create_index("ix_agent_pending_approvals_thread_id", "agent_pending_approvals", ["thread_id"], unique=False)
        op.create_index("ix_agent_pending_approvals_token_hash", "agent_pending_approvals", ["token_hash"], unique=True)
        op.create_index(
            "ix_agent_pending_approvals_idempotency_key",
            "agent_pending_approvals",
            ["idempotency_key"],
            unique=True,
        )
        op.create_index("ix_agent_pending_approvals_status", "agent_pending_approvals", ["status"], unique=False)
        op.create_index("ix_agent_pending_approvals_expires_at", "agent_pending_approvals", ["expires_at"], unique=False)
        op.create_index(
            "ix_agent_pending_approvals_user_status",
            "agent_pending_approvals",
            ["user_id", "status"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "agent_pending_approvals" in set(inspector.get_table_names()):
        op.drop_table("agent_pending_approvals")
