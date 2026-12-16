"""Add admin RBAC, append-only audit log table, and support/resource/catalog admin metadata.

Revision ID: 0011_admin_rbac_audit_enhancements
Revises: 0010_branch_exams_resources_settings_support
Create Date: 2026-12-16 21:25:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0011_admin_rbac_audit_enhancements"
down_revision = "0010_branch_exams_resources_settings_support"
branch_labels = None
depends_on = None


def _ensure_index(
    inspector: sa.Inspector,
    table_name: str,
    index_name: str,
    columns: list[str],
    unique: bool = False,
) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "users" in existing_tables:
        u_cols = {c["name"] for c in inspector.get_columns("users")}
        if "admin_role" not in u_cols:
            op.add_column(
                "users",
                sa.Column("admin_role", sa.String(length=40), server_default=sa.text("'super_admin'"), nullable=True),
            )
        # Ensure existing administrators default cleanly to super_admin
        op.execute("UPDATE users SET admin_role = 'super_admin' WHERE role = 'admin' AND (admin_role IS NULL OR admin_role = '')")

    if "support_tickets" in existing_tables:
        st_cols = {c["name"] for c in inspector.get_columns("support_tickets")}
        if "assigned_to_id" not in st_cols:
            op.add_column("support_tickets", sa.Column("assigned_to_id", sa.Integer(), nullable=True))
            _ensure_index(inspector, "support_tickets", "ix_support_tickets_assigned_to_id", ["assigned_to_id"])
        if "admin_notes" not in st_cols:
            op.add_column("support_tickets", sa.Column("admin_notes", sa.Text(), nullable=True))
        if "resolved_at" not in st_cols:
            op.add_column("support_tickets", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True))

    if "contact_inquiries" in existing_tables:
        ci_cols = {c["name"] for c in inspector.get_columns("contact_inquiries")}
        if "status" not in ci_cols:
            op.add_column(
                "contact_inquiries",
                sa.Column("status", sa.String(length=30), server_default=sa.text("'open'"), nullable=False),
            )
            _ensure_index(inspector, "contact_inquiries", "ix_contact_inquiries_status", ["status"])
        if "assigned_to_id" not in ci_cols:
            op.add_column("contact_inquiries", sa.Column("assigned_to_id", sa.Integer(), nullable=True))
            _ensure_index(inspector, "contact_inquiries", "ix_contact_inquiries_assigned_to_id", ["assigned_to_id"])
        if "admin_notes" not in ci_cols:
            op.add_column("contact_inquiries", sa.Column("admin_notes", sa.Text(), nullable=True))
        if "resolved_at" not in ci_cols:
            op.add_column("contact_inquiries", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True))

    if "learning_resources" in existing_tables:
        lr_cols = {c["name"] for c in inspector.get_columns("learning_resources")}
        if "verified_by_id" not in lr_cols:
            op.add_column("learning_resources", sa.Column("verified_by_id", sa.Integer(), nullable=True))
            _ensure_index(inspector, "learning_resources", "ix_learning_resources_verified_by_id", ["verified_by_id"])

    if "academic_branches" in existing_tables:
        ab_cols = {c["name"] for c in inspector.get_columns("academic_branches")}
        if "is_active" not in ab_cols:
            op.add_column(
                "academic_branches",
                sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            )

    if "exams" in existing_tables:
        ex_cols = {c["name"] for c in inspector.get_columns("exams")}
        if "official_url" not in ex_cols:
            op.add_column("exams", sa.Column("official_url", sa.String(length=500), nullable=True))
        if "availability_period" not in ex_cols:
            op.add_column("exams", sa.Column("availability_period", sa.String(length=80), nullable=True))
        if "is_active" not in ex_cols:
            op.add_column(
                "exams",
                sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            )

    if "quiz_questions" in existing_tables:
        qq_cols = {c["name"] for c in inspector.get_columns("quiz_questions")}
        if "is_active" not in qq_cols:
            op.add_column(
                "quiz_questions",
                sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            )

    if "admin_audit_logs" not in existing_tables:
        op.create_table(
            "admin_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("actor_email", sa.String(length=255), nullable=False),
            sa.Column("actor_admin_role", sa.String(length=40), nullable=False),
            sa.Column("action", sa.String(length=100), nullable=False),
            sa.Column("target_type", sa.String(length=80), nullable=False),
            sa.Column("target_id", sa.String(length=80), nullable=True),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'success'"), nullable=False),
            sa.Column("metadata_json", sa.Text(), server_default=sa.text("'{}'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        )
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_actor_id", ["actor_id"])
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_actor_email", ["actor_email"])
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_action", ["action"])
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_target_type", ["target_type"])
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_target_id", ["target_id"])
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_status", ["status"])
        _ensure_index(inspector, "admin_audit_logs", "ix_admin_audit_logs_created_at", ["created_at"])


def downgrade() -> None:
    op.drop_table("admin_audit_logs")
