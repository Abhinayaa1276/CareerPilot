"""Add verification_status, last_check_http_status, and verification_error to learning_resources.

Revision ID: 0012_resource_verification_status
Revises: 0011_admin_rbac_audit_enhancements
Create Date: 2026-12-17 10:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0012_resource_verification_status"
down_revision = "0011_admin_rbac_audit_enhancements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "learning_resources" not in set(inspector.get_table_names()):
        return

    cols = {c["name"] for c in inspector.get_columns("learning_resources")}
    if "verification_status" not in cols:
        op.add_column(
            "learning_resources",
            sa.Column(
                "verification_status",
                sa.String(length=30),
                server_default=sa.text("'pending'"),
                nullable=False,
            ),
        )
        op.execute(
            "UPDATE learning_resources SET verification_status = 'verified' WHERE is_verified = 1"
        )
    if "last_check_http_status" not in cols:
        op.add_column(
            "learning_resources",
            sa.Column("last_check_http_status", sa.Integer(), nullable=True),
        )
    if "verification_error" not in cols:
        op.add_column(
            "learning_resources",
            sa.Column("verification_error", sa.String(length=280), nullable=True),
        )

    existing_idx = {idx["name"] for idx in inspector.get_indexes("learning_resources")}
    if "ix_learning_resources_verification_status" not in existing_idx:
        op.create_index(
            "ix_learning_resources_verification_status",
            "learning_resources",
            ["verification_status"],
            unique=False,
        )


def downgrade() -> None:
    pass
