"""Ensure contact_inquiries and revoked_tokens tables exist under Alembic management.

Revision ID: 0015_ensure_contact_and_revoked_tokens
Revises: 0014_branch_practical_quiz_system
Create Date: 2026-12-17 11:46:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0015_ensure_contact_and_revoked_tokens"
down_revision = "0014_branch_practical_quiz_system"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "contact_inquiries" not in existing_tables:
        op.create_table(
            "contact_inquiries",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("full_name", sa.String(length=120), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("subject", sa.String(length=200), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'open'"), nullable=False),
            sa.Column("assigned_to_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("admin_notes", sa.Text(), nullable=True),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_contact_inquiries_id", "contact_inquiries", ["id"], unique=False)
        op.create_index("ix_contact_inquiries_email", "contact_inquiries", ["email"], unique=False)
        op.create_index("ix_contact_inquiries_status", "contact_inquiries", ["status"], unique=False)
        op.create_index("ix_contact_inquiries_assigned_to_id", "contact_inquiries", ["assigned_to_id"], unique=False)

    if "revoked_tokens" not in existing_tables:
        op.create_table(
            "revoked_tokens",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_revoked_tokens_id", "revoked_tokens", ["id"], unique=False)
        op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)
        op.create_index("ix_revoked_tokens_user_id", "revoked_tokens", ["user_id"], unique=False)


def downgrade() -> None:
    pass
