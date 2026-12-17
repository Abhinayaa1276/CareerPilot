"""Extend practical assessment, quiz, coding, and academic branch columns for branch-wise intelligence.

Revision ID: 0014_branch_practical_quiz_system
Revises: 0013_performance_indexes
Create Date: 2026-12-17 11:00:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0014_branch_practical_quiz_system"
down_revision = "0013_performance_indexes"
branch_labels = None
depends_on = None


def _add_col_if_missing(table: str, col: sa.Column, existing_tables: set[str], cols_cache: dict[str, set[str]]) -> None:
    if table not in existing_tables:
        return
    if col.name not in cols_cache[table]:
        op.add_column(table, col)
        cols_cache[table].add(col.name)


def _add_idx_if_missing(table: str, idx_name: str, cols: list[str], inspector: sa.Inspector, existing_tables: set[str]) -> None:
    if table not in existing_tables:
        return
    existing = {i["name"] for i in inspector.get_indexes(table)}
    if idx_name not in existing:
        op.create_index(idx_name, table, cols, unique=False)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    cols_cache: dict[str, set[str]] = {
        t: {c["name"] for c in inspector.get_columns(t)}
        for t in (
            "academic_branches",
            "assessments",
            "assessment_questions",
            "assessment_answers",
            "assessment_results",
            "quizzes",
            "quiz_questions",
            "quiz_attempts",
            "coding_questions",
        )
        if t in existing_tables
    }

    _add_col_if_missing(
        "academic_branches",
        sa.Column("subjects_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
        existing_tables,
        cols_cache,
    )

    for col in (
        sa.Column("assessment_mode", sa.String(length=40), server_default=sa.text("'practical'"), nullable=False),
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("topic", sa.String(length=160), nullable=True),
        sa.Column("target_role", sa.String(length=160), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), server_default=sa.text("20"), nullable=False),
        sa.Column("total_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_published", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
    ):
        _add_col_if_missing("assessments", col, existing_tables, cols_cache)

    for col in (
        sa.Column("assessment_category", sa.String(length=40), server_default=sa.text("'practical'"), nullable=False),
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("topic", sa.String(length=160), nullable=True),
        sa.Column("related_roles_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("answer_format", sa.String(length=40), server_default=sa.text("'mcq'"), nullable=False),
        sa.Column("programming_required", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("unit", sa.String(length=60), nullable=True),
        sa.Column("expected_numeric", sa.Float(), nullable=True),
        sa.Column("tolerance", sa.Float(), nullable=True),
        sa.Column("rubric_json", sa.Text(), nullable=True),
        sa.Column("min_length", sa.Integer(), nullable=True),
        sa.Column("max_length", sa.Integer(), nullable=True),
        sa.Column("marks", sa.Float(), server_default=sa.text("5"), nullable=False),
        sa.Column("question_source", sa.String(length=30), server_default=sa.text("'curated'"), nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default=sa.text("'verified'"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column("is_bank_item", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    ):
        _add_col_if_missing("assessment_questions", col, existing_tables, cols_cache)

    for col in (
        sa.Column("marks_awarded", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_marks", sa.Float(), server_default=sa.text("1"), nullable=False),
        sa.Column("evaluation_status", sa.String(length=30), server_default=sa.text("'evaluated'"), nullable=False),
        sa.Column("feedback", sa.Text(), nullable=True),
    ):
        _add_col_if_missing("assessment_answers", col, existing_tables, cols_cache)

    for col in (
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("difficulty", sa.String(length=30), nullable=True),
        sa.Column("answer_format", sa.String(length=40), nullable=True),
        sa.Column("obtained_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("needs_review", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    ):
        _add_col_if_missing("assessment_results", col, existing_tables, cols_cache)

    for col in (
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("category", sa.String(length=40), server_default=sa.text("'branch'"), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.Column("negative_marking", sa.Float(), server_default=sa.text("0"), nullable=False),
    ):
        _add_col_if_missing("quizzes", col, existing_tables, cols_cache)

    for col in (
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("category", sa.String(length=40), server_default=sa.text("'branch'"), nullable=False),
        sa.Column("marks", sa.Float(), server_default=sa.text("1"), nullable=False),
        sa.Column("negative_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("question_source", sa.String(length=30), server_default=sa.text("'curated'"), nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default=sa.text("'verified'"), nullable=False),
        sa.Column("related_roles_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("programming_required", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_bank_item", sa.Boolean(), server_default=sa.text("0"), nullable=False),
    ):
        _add_col_if_missing("quiz_questions", col, existing_tables, cols_cache)

    for col in (
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("subject", sa.String(length=120), nullable=True),
        sa.Column("category", sa.String(length=40), nullable=True),
        sa.Column("difficulty", sa.String(length=30), nullable=True),
        sa.Column("correct_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("incorrect_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("obtained_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
    ):
        _add_col_if_missing("quiz_attempts", col, existing_tables, cols_cache)

    for col in (
        sa.Column("branch_code", sa.String(length=40), nullable=True),
        sa.Column("related_roles_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
        sa.Column("question_source", sa.String(length=30), server_default=sa.text("'curated'"), nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default=sa.text("'verified'"), nullable=False),
    ):
        _add_col_if_missing("coding_questions", col, existing_tables, cols_cache)

    _add_idx_if_missing("assessment_questions", "ix_aq_bank_branch_subj", ["is_bank_item", "branch_code", "subject"], inspector, existing_tables)
    _add_idx_if_missing("quiz_questions", "ix_qq_bank_cat_branch_subj", ["is_bank_item", "category", "branch_code", "subject"], inspector, existing_tables)


def downgrade() -> None:
    pass
