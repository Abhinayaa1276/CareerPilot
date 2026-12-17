"""Assessment, question, attempt, and answer ORM models."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.career import Career
    from app.models.skill import Skill
    from app.models.user import User


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    career_id: Mapped[int | None] = mapped_column(
        ForeignKey("careers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    difficulty: Mapped[str] = mapped_column(
        String(30), default="intermediate", server_default=text("'intermediate'"), nullable=False
    )
    assessment_mode: Mapped[str] = mapped_column(
        String(40), default="practical", server_default=text("'practical'"), index=True, nullable=False
    )
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    topic: Mapped[str | None] = mapped_column(String(160), nullable=True)
    target_role: Mapped[str | None] = mapped_column(String(160), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(
        Integer, default=20, server_default=text("20"), nullable=False
    )
    total_marks: Mapped[float] = mapped_column(
        Float, default=0.0, server_default=text("0"), nullable=False
    )
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("1"), nullable=False
    )
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)

    career: Mapped["Career | None"] = relationship(back_populates="assessments")
    questions: Mapped[list["AssessmentQuestion"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    attempts: Mapped[list["AssessmentAttempt"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class AssessmentQuestion(TimestampMixin, Base):
    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(
        String(30), default="mcq", server_default=text("'mcq'"), nullable=False
    )
    difficulty: Mapped[str] = mapped_column(
        String(30), default="intermediate", server_default=text("'intermediate'"), nullable=False
    )
    options_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    correct_answer: Mapped[str | None] = mapped_column(String(500), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    skill_id: Mapped[int | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), index=True, nullable=True
    )
    assessment_category: Mapped[str] = mapped_column(
        String(40), default="practical", server_default=text("'practical'"), nullable=False
    )
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    topic: Mapped[str | None] = mapped_column(String(160), index=True, nullable=True)
    related_roles_json: Mapped[str] = mapped_column(
        Text, default="[]", server_default=text("'[]'"), nullable=False
    )
    answer_format: Mapped[str] = mapped_column(
        String(40), default="mcq", server_default=text("'mcq'"), nullable=False
    )
    programming_required: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("0"), nullable=False
    )
    unit: Mapped[str | None] = mapped_column(String(60), nullable=True)
    expected_numeric: Mapped[float | None] = mapped_column(Float, nullable=True)
    tolerance: Mapped[float | None] = mapped_column(Float, nullable=True)
    rubric_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    min_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_length: Mapped[int | None] = mapped_column(Integer, nullable=True)
    marks: Mapped[float] = mapped_column(
        Float, default=5.0, server_default=text("5"), nullable=False
    )
    question_source: Mapped[str] = mapped_column(
        String(30), default="curated", server_default=text("'curated'"), nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(30), default="verified", server_default=text("'verified'"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("1"), nullable=False
    )
    is_bank_item: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("0"), index=True, nullable=False
    )

    assessment: Mapped["Assessment"] = relationship(back_populates="questions")
    skill: Mapped["Skill | None"] = relationship()
    answers: Mapped[list["AssessmentAnswer"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )


class AssessmentAttempt(TimestampMixin, Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="submitted", server_default=text("'submitted'"), nullable=False
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="assessment_attempts")
    assessment: Mapped["Assessment"] = relationship(back_populates="attempts")
    answers: Mapped[list["AssessmentAnswer"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )


class AssessmentAnswer(TimestampMixin, Base):
    __tablename__ = "assessment_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uq_assessment_answers_attempt_question"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    marks_awarded: Mapped[float] = mapped_column(
        Float, default=0.0, server_default=text("0"), nullable=False
    )
    max_marks: Mapped[float] = mapped_column(
        Float, default=1.0, server_default=text("1"), nullable=False
    )
    evaluation_status: Mapped[str] = mapped_column(
        String(30), default="evaluated", server_default=text("'evaluated'"), nullable=False
    )
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)

    attempt: Mapped["AssessmentAttempt"] = relationship(back_populates="answers")
    question: Mapped["AssessmentQuestion"] = relationship(back_populates="answers")
