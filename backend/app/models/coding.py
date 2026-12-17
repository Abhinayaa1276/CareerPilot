"""SQLAlchemy ORM models for the built-in Coding Assessment IDE."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.user import User


class CodingQuestion(TimestampMixin, Base):
    __tablename__ = "coding_questions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    input_format: Mapped[str] = mapped_column(Text, nullable=False)
    output_format: Mapped[str] = mapped_column(Text, nullable=False)
    constraints: Mapped[str] = mapped_column(Text, nullable=False)
    sample_input: Mapped[str] = mapped_column(Text, default="", server_default=text("''"), nullable=False)
    sample_output: Mapped[str] = mapped_column(Text, default="", server_default=text("''"), nullable=False)
    sample_explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(
        String(20), default="easy", server_default=text("'easy'"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(
        String(80), default="Arrays", server_default=text("'Arrays'"), index=True, nullable=False
    )
    marks: Mapped[int] = mapped_column(Integer, default=10, server_default=text("10"), nullable=False)
    time_limit_seconds: Mapped[int] = mapped_column(Integer, default=5, server_default=text("5"), nullable=False)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, default=128, server_default=text("128"), nullable=False)
    attempt_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    starter_code_json: Mapped[str] = mapped_column(Text, nullable=False)
    hints: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("1"), index=True, nullable=False
    )
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    related_roles_json: Mapped[str] = mapped_column(
        Text, default="[]", server_default=text("'[]'"), nullable=False
    )
    question_source: Mapped[str] = mapped_column(
        String(30), default="curated", server_default=text("'curated'"), nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(30), default="verified", server_default=text("'verified'"), nullable=False
    )

    assessment: Mapped["Assessment | None"] = relationship()
    test_cases: Mapped[list["CodingTestCase"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="CodingTestCase.order_index",
    )
    submissions: Mapped[list["CodeSubmission"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
    )


class CodingTestCase(TimestampMixin, Base):
    __tablename__ = "coding_test_cases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("coding_questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    input_data: Mapped[str] = mapped_column(Text, default="", server_default=text("''"), nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, default="", server_default=text("''"), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    marks_weight: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)

    question: Mapped["CodingQuestion"] = relationship(back_populates="test_cases")


class CodeSubmission(TimestampMixin, Base):
    __tablename__ = "code_submissions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("coding_questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    coding_attempt_id: Mapped[int | None] = mapped_column(
        ForeignKey("coding_assessment_attempts.id", ondelete="SET NULL"), index=True, nullable=True
    )
    mode: Mapped[str] = mapped_column(
        String(20), default="practice", server_default=text("'practice'"), nullable=False
    )
    language: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    passed_test_cases: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    total_test_cases: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    max_score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    execution_status: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    execution_time_ms: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    stdout_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    stderr_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    test_results_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship()
    question: Mapped["CodingQuestion"] = relationship(back_populates="submissions")
    coding_attempt: Mapped["CodingAssessmentAttempt | None"] = relationship(
        back_populates="submissions",
        foreign_keys=[coding_attempt_id],
    )


class CodingAssessmentAttempt(TimestampMixin, Base):
    __tablename__ = "coding_assessment_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    default_language: Mapped[str] = mapped_column(
        String(20), default="python", server_default=text("'python'"), nullable=False
    )
    question_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    reuse_policy: Mapped[str] = mapped_column(
        String(40), default="prefer_unseen", server_default=text("'prefer_unseen'"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="in_progress", server_default=text("'in_progress'"), index=True, nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    total_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    obtained_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    percentage: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    solved_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    partial_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    unsolved_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    passed_test_cases: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    total_test_cases: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    linked_assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    linked_attempt_id: Mapped[int | None] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="SET NULL"), index=True, nullable=True
    )

    user: Mapped["User"] = relationship()
    attempt_questions: Mapped[list["CodingAttemptQuestion"]] = relationship(
        back_populates="attempt",
        cascade="all, delete-orphan",
        order_by="CodingAttemptQuestion.order_index",
    )
    submissions: Mapped[list["CodeSubmission"]] = relationship(
        back_populates="coding_attempt",
        foreign_keys="[CodeSubmission.coding_attempt_id]",
    )


class CodingAttemptQuestion(TimestampMixin, Base):
    __tablename__ = "coding_attempt_questions"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_coding_attempt_question"),
        UniqueConstraint("attempt_id", "order_index", name="uq_coding_attempt_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("coding_assessment_attempts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("coding_questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    active_language: Mapped[str] = mapped_column(
        String(20), default="python", server_default=text("'python'"), nullable=False
    )
    code_drafts_json: Mapped[str] = mapped_column(Text, default="{}", server_default=text("'{}'"), nullable=False)
    marked_for_review: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    is_answered: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    latest_submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("code_submissions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    best_score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    max_score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    passed_test_cases: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    total_test_cases: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    execution_status: Mapped[str] = mapped_column(
        String(40), default="unattempted", server_default=text("'unattempted'"), nullable=False
    )

    attempt: Mapped["CodingAssessmentAttempt"] = relationship(back_populates="attempt_questions")
    question: Mapped["CodingQuestion"] = relationship()
    latest_submission: Mapped["CodeSubmission | None"] = relationship(foreign_keys=[latest_submission_id])


class StudentCodingQuestionHistory(TimestampMixin, Base):
    __tablename__ = "student_coding_question_history"
    __table_args__ = (
        UniqueConstraint("user_id", "question_id", name="uq_student_coding_history_user_question"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("coding_questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    difficulty: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    last_attempt_id: Mapped[int | None] = mapped_column(
        ForeignKey("coding_assessment_attempts.id", ondelete="SET NULL"), index=True, nullable=True
    )
    last_attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    best_score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)

    user: Mapped["User"] = relationship()
    question: Mapped["CodingQuestion"] = relationship()
