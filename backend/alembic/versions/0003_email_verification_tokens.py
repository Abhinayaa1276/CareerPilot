"""Add user.email_verified and email_verification_tokens table

Revision ID: 0003_email_verification_tokens
Revises: 0002_module1_auth_profiles
Create Date: 2026-12-15 20:42:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_email_verification_tokens"
down_revision = "0002_module1_auth_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    user_cols = {c["name"] for c in inspector.get_columns("users")}

    if "email_verified" not in user_cols:
        with op.batch_alter_table("users") as batch_op:
            # Preserve existing registered users as verified, while new registrations explicitly set False
            batch_op.add_column(
                sa.Column("email_verified", sa.Boolean(), server_default=sa.text("1"), nullable=False)
            )

    if "email_verification_tokens" not in existing_tables:
        op.create_table(
            "email_verification_tokens",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("is_used", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_email_verification_tokens_id", "email_verification_tokens", ["id"], unique=False)
        op.create_index("ix_email_verification_tokens_user_id", "email_verification_tokens", ["user_id"], unique=False)
        op.create_index(
            "ix_email_verification_tokens_token_hash",
            "email_verification_tokens",
            ["token_hash"],
            unique=True,
        )


def downgrade() -> None:
    op.drop_index("ix_email_verification_tokens_token_hash", table_name="email_verification_tokens")
    op.drop_index("ix_email_verification_tokens_user_id", table_name="email_verification_tokens")
    op.drop_index("ix_email_verification_tokens_id", table_name="email_verification_tokens")
    op.drop_table("email_verification_tokens")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("email_verified")
