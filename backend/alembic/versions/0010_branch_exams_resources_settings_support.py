"""Add branch exam/resource metadata plus student_settings and support_tickets tables.

Revision ID: 0010_branch_exams_resources_settings_support
Revises: 0009_career_recommendations
Create Date: 2026-12-16 20:30:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0010_branch_exams_resources_settings_support"
down_revision = "0009_career_recommendations"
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

    if "exams" in existing_tables:
        ex_cols = {c["name"] for c in inspector.get_columns("exams")}
        if "exam_code" not in ex_cols:
            op.add_column("exams", sa.Column("exam_code", sa.String(length=24), nullable=True))
            _ensure_index(inspector, "exams", "ix_exams_exam_code", ["exam_code"])
        if "relevant_branches_json" not in ex_cols:
            op.add_column(
                "exams",
                sa.Column("relevant_branches_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            )
        if "is_branch_specific" not in ex_cols:
            op.add_column(
                "exams",
                sa.Column("is_branch_specific", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            )
        if "resources_json" not in ex_cols:
            op.add_column(
                "exams",
                sa.Column("resources_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            )

    if "learning_resources" in existing_tables:
        lr_cols = {c["name"] for c in inspector.get_columns("learning_resources")}
        if "topic" not in lr_cols:
            op.add_column("learning_resources", sa.Column("topic", sa.String(length=120), nullable=True))
            _ensure_index(inspector, "learning_resources", "ix_learning_resources_topic", ["topic"])
        if "related_branch" not in lr_cols:
            op.add_column("learning_resources", sa.Column("related_branch", sa.String(length=40), nullable=True))
            _ensure_index(inspector, "learning_resources", "ix_learning_resources_related_branch", ["related_branch"])
        if "related_role" not in lr_cols:
            op.add_column("learning_resources", sa.Column("related_role", sa.String(length=160), nullable=True))
            _ensure_index(inspector, "learning_resources", "ix_learning_resources_related_role", ["related_role"])
        if "related_exam" not in lr_cols:
            op.add_column("learning_resources", sa.Column("related_exam", sa.String(length=160), nullable=True))
            _ensure_index(inspector, "learning_resources", "ix_learning_resources_related_exam", ["related_exam"])
        if "last_verified_at" not in lr_cols:
            op.add_column("learning_resources", sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True))

    if "student_settings" not in existing_tables:
        op.create_table(
            "student_settings",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("theme", sa.String(length=20), server_default=sa.text("'light'"), nullable=False),
            sa.Column("learning_reminders", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("assessment_reminders", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("quiz_reminders", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("roadmap_notifications", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("account_notifications", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("preferred_learning_language", sa.String(length=40), server_default=sa.text("'Python'"), nullable=False),
            sa.Column("preferred_difficulty", sa.String(length=30), server_default=sa.text("'intermediate'"), nullable=False),
            sa.Column("career_interests", sa.Text(), nullable=True),
            sa.Column("preferred_study_categories_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.UniqueConstraint("user_id", name="uq_student_settings_user_id"),
        )
        _ensure_index(inspector, "student_settings", "ix_student_settings_user_id", ["user_id"], unique=True)

    if "support_tickets" not in existing_tables:
        op.create_table(
            "support_tickets",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("subject", sa.String(length=200), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("attachment_name", sa.String(length=255), nullable=True),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'open'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        )
        _ensure_index(inspector, "support_tickets", "ix_support_tickets_user_id", ["user_id"])
        _ensure_index(inspector, "support_tickets", "ix_support_tickets_category", ["category"])
        _ensure_index(inspector, "support_tickets", "ix_support_tickets_status", ["status"])


def downgrade() -> None:
    op.drop_table("support_tickets")
    op.drop_table("student_settings")
