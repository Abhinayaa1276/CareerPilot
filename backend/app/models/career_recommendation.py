"""ORM models for branch-based career mappings, role skill requirements, preferences, and snapshots."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.module2 import JobRole
    from app.models.skill import Skill
    from app.models.user import User


class AcademicBranch(TimestampMixin, Base):
    __tablename__ = "academic_branches"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    subjects_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)

    career_mappings: Mapped[list["BranchCareerMapping"]] = relationship(
        back_populates="branch", cascade="all, delete-orphan"
    )


class BranchCareerMapping(TimestampMixin, Base):
    __tablename__ = "branch_career_mappings"
    __table_args__ = (
        UniqueConstraint("branch_id", "job_role_id", name="uq_branch_career_mapping"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    branch_id: Mapped[int] = mapped_column(
        ForeignKey("academic_branches.id", ondelete="CASCADE"), index=True, nullable=False
    )
    job_role_id: Mapped[int] = mapped_column(
        ForeignKey("job_roles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    relevance_weight: Mapped[int] = mapped_column(Integer, default=4, server_default=text("4"), nullable=False)
    rationale: Mapped[str | None] = mapped_column(String(280), nullable=True)

    branch: Mapped["AcademicBranch"] = relationship(back_populates="career_mappings")
    job_role: Mapped["JobRole"] = relationship()


class JobRoleSkill(TimestampMixin, Base):
    __tablename__ = "job_role_skills"
    __table_args__ = (
        UniqueConstraint("job_role_id", "skill_name", name="uq_job_role_skill_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    job_role_id: Mapped[int] = mapped_column(
        ForeignKey("job_roles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[int | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), index=True, nullable=True
    )
    skill_name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    skill_group: Mapped[str] = mapped_column(String(80), default="Core", server_default=text("'Core'"), nullable=False)
    required_level: Mapped[int] = mapped_column(Integer, default=3, server_default=text("3"), nullable=False)
    importance: Mapped[int] = mapped_column(Integer, default=3, server_default=text("3"), nullable=False)
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)
    learning_order: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)

    job_role: Mapped["JobRole"] = relationship()
    skill: Mapped["Skill | None"] = relationship()


class StudentCareerPreference(TimestampMixin, Base):
    __tablename__ = "student_career_preferences"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    preferred_branch: Mapped[str | None] = mapped_column(String(80), nullable=True)
    specialization: Mapped[str | None] = mapped_column(String(120), nullable=True)
    preferred_domain: Mapped[str | None] = mapped_column(String(120), nullable=True)
    current_skill_level: Mapped[str] = mapped_column(
        String(40), default="Beginner", server_default=text("'Beginner'"), nullable=False
    )
    target_job_role_id: Mapped[int | None] = mapped_column(
        ForeignKey("job_roles.id", ondelete="SET NULL"), index=True, nullable=True
    )
    explore_outside_branch: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    weekly_study_hours: Mapped[int] = mapped_column(Integer, default=10, server_default=text("10"), nullable=False)

    user: Mapped["User"] = relationship()
    target_job_role: Mapped["JobRole | None"] = relationship()


class RecommendationSnapshot(TimestampMixin, Base):
    __tablename__ = "recommendation_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    academic_branch: Mapped[str | None] = mapped_column(String(80), nullable=True)
    target_role: Mapped[str | None] = mapped_column(String(160), nullable=True)
    readiness_percent: Mapped[float] = mapped_column(Float, default=0.0, server_default=text("0"), nullable=False)
    top_roles_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    missing_skills_json: Mapped[str] = mapped_column(Text, default="[]", server_default=text("'[]'"), nullable=False)
    ai_summary: Mapped[str] = mapped_column(Text, default="", server_default=text("''"), nullable=False)

    user: Mapped["User"] = relationship()
