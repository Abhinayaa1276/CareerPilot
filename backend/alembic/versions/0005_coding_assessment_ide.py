"""Add Coding Assessment IDE tables (coding_questions, coding_test_cases, code_submissions).

Revision ID: 0005_coding_assessment_ide
Revises: 0004_module2_multi_agent_tables
Create Date: 2026-12-16 11:55:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0005_coding_assessment_ide"
down_revision = "0004_module2_multi_agent_tables"
branch_labels = None
depends_on = None


def _ensure_index(inspector: sa.Inspector, table_name: str, index_name: str, columns: list[str], unique: bool = False) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "coding_questions" not in existing_tables:
        op.create_table(
            "coding_questions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("assessment_id", sa.Integer(), nullable=True),
            sa.Column("created_by", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("slug", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("input_format", sa.Text(), nullable=False),
            sa.Column("output_format", sa.Text(), nullable=False),
            sa.Column("constraints", sa.Text(), nullable=False),
            sa.Column("sample_input", sa.Text(), server_default=sa.text("''"), nullable=False),
            sa.Column("sample_output", sa.Text(), server_default=sa.text("''"), nullable=False),
            sa.Column("sample_explanation", sa.Text(), nullable=True),
            sa.Column("difficulty", sa.String(length=20), server_default=sa.text("'easy'"), nullable=False),
            sa.Column("category", sa.String(length=80), server_default=sa.text("'Arrays'"), nullable=False),
            sa.Column("marks", sa.Integer(), server_default=sa.text("10"), nullable=False),
            sa.Column("time_limit_seconds", sa.Integer(), server_default=sa.text("5"), nullable=False),
            sa.Column("memory_limit_mb", sa.Integer(), server_default=sa.text("128"), nullable=False),
            sa.Column("attempt_limit", sa.Integer(), nullable=True),
            sa.Column("starter_code_json", sa.Text(), nullable=False),
            sa.Column("hints", sa.Text(), nullable=True),
            sa.Column("is_published", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "coding_questions", "ix_coding_questions_id", ["id"])
        _ensure_index(inspector, "coding_questions", "ix_coding_questions_slug", ["slug"], unique=True)
        _ensure_index(inspector, "coding_questions", "ix_coding_questions_difficulty", ["difficulty"])
        _ensure_index(inspector, "coding_questions", "ix_coding_questions_category", ["category"])
        _ensure_index(inspector, "coding_questions", "ix_coding_questions_is_published", ["is_published"])

    if "coding_test_cases" not in existing_tables:
        op.create_table(
            "coding_test_cases",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("input_data", sa.Text(), server_default=sa.text("''"), nullable=False),
            sa.Column("expected_output", sa.Text(), server_default=sa.text("''"), nullable=False),
            sa.Column("is_sample", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("is_hidden", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("marks_weight", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("order_index", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["question_id"], ["coding_questions.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "coding_test_cases", "ix_coding_test_cases_id", ["id"])
        _ensure_index(inspector, "coding_test_cases", "ix_coding_test_cases_question_id", ["question_id"])

    if "code_submissions" not in existing_tables:
        op.create_table(
            "code_submissions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("assessment_id", sa.Integer(), nullable=True),
            sa.Column("mode", sa.String(length=20), server_default=sa.text("'practice'"), nullable=False),
            sa.Column("language", sa.String(length=20), nullable=False),
            sa.Column("source_code", sa.Text(), nullable=False),
            sa.Column("passed_test_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("total_test_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("max_score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("execution_status", sa.String(length=40), nullable=False),
            sa.Column("execution_time_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("stdout_preview", sa.Text(), nullable=True),
            sa.Column("stderr_preview", sa.Text(), nullable=True),
            sa.Column("test_results_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["question_id"], ["coding_questions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "code_submissions", "ix_code_submissions_id", ["id"])
        _ensure_index(inspector, "code_submissions", "ix_code_submissions_user_id", ["user_id"])
        _ensure_index(inspector, "code_submissions", "ix_code_submissions_question_id", ["question_id"])
        _ensure_index(inspector, "code_submissions", "ix_code_submissions_language", ["language"])
        _ensure_index(inspector, "code_submissions", "ix_code_submissions_execution_status", ["execution_status"])


def downgrade() -> None:
    op.drop_table("code_submissions")
    op.drop_table("coding_test_cases")
    op.drop_table("coding_questions")
