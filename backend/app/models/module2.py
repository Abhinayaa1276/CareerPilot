"""Module 2 SQLAlchemy ORM models for multi-agent orchestration, jobs, exams, skill dev, roadmaps, quizzes, and progress."""
from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.assessment import Assessment, AssessmentAttempt
    from app.models.career import Career
    from app.models.skill import Skill
    from app.models.user import User


class JobRole(TimestampMixin, Base):
    __tablename__ = "job_roles"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    career_id: Mapped[int | None] = mapped_column(
        ForeignKey("careers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    overview: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills_json: Mapped[str] = mapped_column(Text, nullable=False)
    eligibility_requirements: Mapped[str] = mapped_column(Text, nullable=False)
    technical_interview_topics_json: Mapped[str] = mapped_column(Text, nullable=False)
    aptitude_topics_json: Mapped[str] = mapped_column(Text, nullable=False)
    coding_requirements: Mapped[str] = mapped_column(Text, nullable=False)
    communication_requirements: Mapped[str] = mapped_column(Text, nullable=False)
    optional_skills_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    relevant_branches_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    career_growth: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_domain: Mapped[str | None] = mapped_column(String(120), nullable=True)

    career: Mapped["Career | None"] = relationship()


class CareerGoal(TimestampMixin, Base):
    __tablename__ = "career_goals"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_role_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), index=True, nullable=True
    )
    goal_type: Mapped[str] = mapped_column(
        String(40), default="job_preparation", server_default=text("'job_preparation'"), nullable=False
    )
    target_role: Mapped[str | None] = mapped_column(String(160), nullable=True)
    target_skill: Mapped[str | None] = mapped_column(String(160), nullable=True)
    target_exam: Mapped[str | None] = mapped_column(String(160), nullable=True)
    priority: Mapped[str] = mapped_column(String(20), default="high", server_default=text("'high'"), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", server_default=text("'active'"), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship()
    job_role: Mapped["JobRole | None"] = relationship()


class ExamCatalog(TimestampMixin, Base):
    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    exam_code: Mapped[str | None] = mapped_column(String(24), index=True, nullable=True)
    relevant_branches_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    is_branch_specific: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    resources_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    official_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    availability_period: Mapped[str | None] = mapped_column(String(80), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    syllabus_json: Mapped[str] = mapped_column(Text, nullable=False)
    sections_json: Mapped[str] = mapped_column(Text, nullable=False)
    official_notice: Mapped[str] = mapped_column(Text, nullable=False)


class ExamPrepPlan(TimestampMixin, Base):
    __tablename__ = "exam_prep_plans"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    exam_id: Mapped[int | None] = mapped_column(
        ForeignKey("exams.id", ondelete="SET NULL"), index=True, nullable=True
    )
    exam_name: Mapped[str] = mapped_column(String(160), nullable=False)
    plan_json: Mapped[str] = mapped_column(Text, nullable=False)
    weak_subjects_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)

    user: Mapped["User"] = relationship()
    exam: Mapped["ExamCatalog | None"] = relationship()


class SkillDevelopmentModule(TimestampMixin, Base):
    __tablename__ = "skill_development_modules"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[int | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), index=True, nullable=True
    )
    skill_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    difficulty_level: Mapped[str] = mapped_column(String(30), nullable=False)
    topic_title: Mapped[str] = mapped_column(String(180), nullable=False)
    learning_objectives_json: Mapped[str] = mapped_column(Text, nullable=False)
    practice_exercise: Mapped[str] = mapped_column(Text, nullable=False)
    resources_json: Mapped[str] = mapped_column(Text, nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)

    user: Mapped["User"] = relationship()
    skill: Mapped["Skill | None"] = relationship()


class LearningRoadmap(TimestampMixin, Base):
    __tablename__ = "learning_roadmaps"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    roadmap_type: Mapped[str] = mapped_column(
        String(40), default="job_preparation", server_default=text("'job_preparation'"), nullable=False
    )
    target_job_or_skill: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    learning_phase: Mapped[str] = mapped_column(String(120), nullable=False)
    daily_tasks_summary: Mapped[str] = mapped_column(Text, nullable=False)
    learning_topics_summary: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_duration: Mapped[str] = mapped_column(String(80), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="high", server_default=text("'high'"), nullable=False)
    completion_status: Mapped[str] = mapped_column(
        String(30), default="in_progress", server_default=text("'in_progress'"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    target_completion_date: Mapped[date] = mapped_column(Date, nullable=False)

    user: Mapped["User"] = relationship()
    phases: Mapped[list["RoadmapPhase"]] = relationship(
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="RoadmapPhase.phase_number",
    )
    tasks: Mapped[list["RoadmapTask"]] = relationship(
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="RoadmapTask.sequence",
    )


class RoadmapPhase(TimestampMixin, Base):
    __tablename__ = "roadmap_phases"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    roadmap_id: Mapped[int] = mapped_column(
        ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    phase_number: Mapped[int] = mapped_column(Integer, nullable=False)
    phase_name: Mapped[str] = mapped_column(String(180), nullable=False)
    learning_topics_json: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_duration: Mapped[str] = mapped_column(String(80), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="high", server_default=text("'high'"), nullable=False)
    completion_status: Mapped[str] = mapped_column(
        String(30), default="pending", server_default=text("'pending'"), nullable=False
    )

    roadmap: Mapped["LearningRoadmap"] = relationship(back_populates="phases")
    tasks: Mapped[list["RoadmapTask"]] = relationship(
        back_populates="phase",
        cascade="all, delete-orphan",
        order_by="RoadmapTask.sequence",
    )


class RoadmapTask(TimestampMixin, Base):
    __tablename__ = "roadmap_tasks"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    roadmap_id: Mapped[int] = mapped_column(
        ForeignKey("learning_roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    phase_id: Mapped[int] = mapped_column(
        ForeignKey("roadmap_phases.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    learning_topic: Mapped[str] = mapped_column(String(180), nullable=False)
    daily_task_description: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_duration: Mapped[str] = mapped_column(String(60), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", server_default=text("'medium'"), nullable=False)
    completion_status: Mapped[str] = mapped_column(
        String(30), default="pending", server_default=text("'pending'"), nullable=False
    )
    completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    roadmap: Mapped["LearningRoadmap"] = relationship(back_populates="tasks")
    phase: Mapped["RoadmapPhase"] = relationship(back_populates="tasks")
    user: Mapped["User"] = relationship()


class AssessmentResult(TimestampMixin, Base):
    __tablename__ = "assessment_results"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assessment_category: Mapped[str] = mapped_column(
        String(40), default="daily", server_default=text("'daily'"), nullable=False
    )
    topic: Mapped[str] = mapped_column(String(160), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, nullable=False)
    time_taken_seconds: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    weak_topics_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    feedback_summary: Mapped[str] = mapped_column(Text, nullable=False)
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(120), nullable=True)
    difficulty: Mapped[str | None] = mapped_column(String(30), nullable=True)
    answer_format: Mapped[str | None] = mapped_column(String(40), nullable=True)
    obtained_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)

    user: Mapped["User"] = relationship()
    assessment: Mapped["Assessment"] = relationship()
    attempt: Mapped["AssessmentAttempt"] = relationship()


class Quiz(TimestampMixin, Base):
    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    topic: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", server_default=text("'medium'"), nullable=False)
    quiz_type: Mapped[str] = mapped_column(String(30), default="daily", server_default=text("'daily'"), nullable=False)
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="ready", server_default=text("'ready'"), nullable=False)
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[str] = mapped_column(String(40), default="branch", server_default=text("'branch'"), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=10, server_default=text("10"), nullable=False)
    negative_marking: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)

    user: Mapped["User"] = relationship()
    questions: Mapped[list["QuizQuestion"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan"
    )
    attempts: Mapped[list["QuizAttempt"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan"
    )


class QuizQuestion(TimestampMixin, Base):
    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    quiz_id: Mapped[int] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_format: Mapped[str] = mapped_column(
        String(40), default="mcq", server_default=text("'mcq'"), nullable=False
    )
    difficulty: Mapped[str] = mapped_column(String(30), default="medium", server_default=text("'medium'"), nullable=False)
    topic: Mapped[str] = mapped_column(String(160), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    correct_answer: Mapped[str] = mapped_column(String(500), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    category: Mapped[str] = mapped_column(String(40), default="branch", server_default=text("'branch'"), nullable=False)
    marks: Mapped[float] = mapped_column(Float, default=1.0, server_default=text("1"), nullable=False)
    negative_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    question_source: Mapped[str] = mapped_column(String(30), default="curated", server_default=text("'curated'"), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(30), default="verified", server_default=text("'verified'"), nullable=False)
    related_roles_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    programming_required: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    is_bank_item: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), index=True, nullable=False)

    quiz: Mapped["Quiz"] = relationship(back_populates="questions")


class QuizAttempt(TimestampMixin, Base):
    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    quiz_id: Mapped[int] = mapped_column(
        ForeignKey("quizzes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False)
    percentage: Mapped[float] = mapped_column(Float, nullable=False)
    answers_json: Mapped[str] = mapped_column(Text, nullable=False)
    feedback_json: Mapped[str] = mapped_column(Text, nullable=False)
    weak_topics_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    branch_code: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    subject: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[str | None] = mapped_column(String(40), nullable=True)
    difficulty: Mapped[str | None] = mapped_column(String(30), nullable=True)
    correct_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    incorrect_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    obtained_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    max_marks: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)

    quiz: Mapped["Quiz"] = relationship(back_populates="attempts")
    user: Mapped["User"] = relationship()


class StudentProgress(TimestampMixin, Base):
    __tablename__ = "student_progress"
    __table_args__ = (
        CheckConstraint(
            "overall_progress_percent >= 0 AND overall_progress_percent <= 100",
            name="ck_student_progress_overall_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    skills_learned_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    skills_remaining_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    assessments_completed: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    avg_assessment_score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    quizzes_completed: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    avg_quiz_score: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    roadmap_completion_percent: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    weekly_activity_count: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    strong_topics_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    weak_topics_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    overall_progress_percent: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    recommendation_summary: Mapped[str] = mapped_column(Text, default="", server_default=text("''"), nullable=False)

    user: Mapped["User"] = relationship()


class AgentExecutionLog(TimestampMixin, Base):
    __tablename__ = "agent_execution_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    orchestration_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_name: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    intent: Mapped[str] = mapped_column(String(80), nullable=False)
    selected_agents_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    execution_mode: Mapped[str] = mapped_column(
        String(40), default="structured_fallback", server_default=text("'structured_fallback'"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), default="completed", server_default=text("'completed'"), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    langsmith_run_id: Mapped[str | None] = mapped_column(String(120), nullable=True)

    user: Mapped["User"] = relationship()
