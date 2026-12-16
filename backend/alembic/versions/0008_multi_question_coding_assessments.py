"""Add multi-question dynamic coding assessment tables and attempt history.

Revision ID: 0008_multi_question_coding_assessments
Revises: 0007_achievement_badges
Create Date: 2026-12-16 14:15:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0008_multi_question_coding_assessments"
down_revision = "0007_achievement_badges"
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

    if "coding_assessment_attempts" not in existing_tables:
        op.create_table(
            "coding_assessment_attempts",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("difficulty", sa.String(length=20), nullable=False),
            sa.Column("default_language", sa.String(length=20), server_default=sa.text("'python'"), nullable=False),
            sa.Column("question_count", sa.Integer(), nullable=False),
            sa.Column("duration_minutes", sa.Integer(), nullable=False),
            sa.Column("reuse_policy", sa.String(length=40), server_default=sa.text("'prefer_unseen'"), nullable=False),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'in_progress'"), nullable=False),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("time_taken_seconds", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("total_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("obtained_marks", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("percentage", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("solved_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("partial_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("unsolved_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("passed_test_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("total_test_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("linked_assessment_id", sa.Integer(), nullable=True),
            sa.Column("linked_attempt_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["linked_assessment_id"], ["assessments.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["linked_attempt_id"], ["assessment_attempts.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "coding_assessment_attempts", "ix_coding_assessment_attempts_id", ["id"])
        _ensure_index(inspector, "coding_assessment_attempts", "ix_coding_assessment_attempts_user_id", ["user_id"])
        _ensure_index(inspector, "coding_assessment_attempts", "ix_coding_assessment_attempts_difficulty", ["difficulty"])
        _ensure_index(inspector, "coding_assessment_attempts", "ix_coding_assessment_attempts_status", ["status"])

    if "code_submissions" in existing_tables:
        sub_cols = {col["name"] for col in inspector.get_columns("code_submissions")}
        if "coding_attempt_id" not in sub_cols:
            op.add_column("code_submissions", sa.Column("coding_attempt_id", sa.Integer(), nullable=True))
            _ensure_index(inspector, "code_submissions", "ix_code_submissions_coding_attempt_id", ["coding_attempt_id"])

    if "coding_attempt_questions" not in existing_tables:
        op.create_table(
            "coding_attempt_questions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("attempt_id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("order_index", sa.Integer(), nullable=False),
            sa.Column("active_language", sa.String(length=20), server_default=sa.text("'python'"), nullable=False),
            sa.Column("code_drafts_json", sa.Text(), server_default=sa.text("'{}'"), nullable=False),
            sa.Column("marked_for_review", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("is_answered", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("latest_submission_id", sa.Integer(), nullable=True),
            sa.Column("best_score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("max_score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("passed_test_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("total_test_cases", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("execution_status", sa.String(length=40), server_default=sa.text("'unattempted'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["attempt_id"], ["coding_assessment_attempts.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["question_id"], ["coding_questions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["latest_submission_id"], ["code_submissions.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("attempt_id", "question_id", name="uq_coding_attempt_question"),
            sa.UniqueConstraint("attempt_id", "order_index", name="uq_coding_attempt_order"),
        )
        _ensure_index(inspector, "coding_attempt_questions", "ix_coding_attempt_questions_id", ["id"])
        _ensure_index(inspector, "coding_attempt_questions", "ix_coding_attempt_questions_attempt_id", ["attempt_id"])
        _ensure_index(inspector, "coding_attempt_questions", "ix_coding_attempt_questions_question_id", ["question_id"])

    if "student_coding_question_history" not in existing_tables:
        op.create_table(
            "student_coding_question_history",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("difficulty", sa.String(length=20), nullable=False),
            sa.Column("attempt_count", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("last_attempt_id", sa.Integer(), nullable=True),
            sa.Column("last_attempted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("best_score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["question_id"], ["coding_questions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["last_attempt_id"], ["coding_assessment_attempts.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("user_id", "question_id", name="uq_student_coding_history_user_question"),
        )
        _ensure_index(inspector, "student_coding_question_history", "ix_student_coding_question_history_id", ["id"])
        _ensure_index(inspector, "student_coding_question_history", "ix_student_coding_question_history_user_id", ["user_id"])
        _ensure_index(inspector, "student_coding_question_history", "ix_student_coding_question_history_question_id", ["question_id"])
        _ensure_index(inspector, "student_coding_question_history", "ix_student_coding_question_history_difficulty", ["difficulty"])


def downgrade() -> None:
    op.drop_table("student_coding_question_history")
    op.drop_table("coding_attempt_questions")
    op.drop_table("coding_assessment_attempts")
