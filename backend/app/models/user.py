"""User and student profile ORM models."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.assessment import AssessmentAttempt
    from app.models.career import Career
    from app.models.chat import ChatMessage
    from app.models.email_verification import EmailVerificationToken
    from app.models.password_reset import PasswordResetToken
    from app.models.progress import Progress
    from app.models.roadmap import Roadmap
    from app.models.skill import StudentSkill
    from app.models.skill_gap import SkillGap


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(30), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="student", server_default=text("'student'"), nullable=False)
    admin_role: Mapped[str | None] = mapped_column(
        String(40), default="super_admin", server_default=text("'super_admin'"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("0"), nullable=False)

    profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    skills: Mapped[list["StudentSkill"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    assessment_attempts: Mapped[list["AssessmentAttempt"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    skill_gaps: Mapped[list["SkillGap"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    roadmaps: Mapped[list["Roadmap"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    progress_entries: Mapped[list["Progress"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    chat_messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    password_reset_tokens: Mapped[list["PasswordResetToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    email_verification_tokens: Mapped[list["EmailVerificationToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def permissions(self) -> list[str]:
        from app.core.rbac import get_user_permissions

        return get_user_permissions(self)


class StudentProfile(TimestampMixin, Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("cgpa IS NULL OR (cgpa >= 0 AND cgpa <= 10)", name="ck_student_profiles_cgpa_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    target_career_id: Mapped[int | None] = mapped_column(
        ForeignKey("careers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    college_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    university: Mapped[str | None] = mapped_column(String(180), nullable=True)
    degree: Mapped[str | None] = mapped_column(String(120), nullable=True)
    department: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    specialization: Mapped[str | None] = mapped_column(String(120), nullable=True)
    academic_year: Mapped[str | None] = mapped_column(String(40), nullable=True)
    graduation_year: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    cgpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    education: Mapped[str | None] = mapped_column(String(160), nullable=True)
    interests: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_domain: Mapped[str | None] = mapped_column(String(120), nullable=True)
    skill_level: Mapped[str | None] = mapped_column(
        String(40), default="Beginner", server_default=text("'Beginner'"), nullable=True
    )
    career_goal: Mapped[str | None] = mapped_column(String(160), nullable=True)
    target_job_role: Mapped[str | None] = mapped_column(String(160), nullable=True)
    technical_skills: Mapped[str | None] = mapped_column(Text, nullable=True)
    non_technical_skills: Mapped[str | None] = mapped_column(Text, nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="profile")
    target_career: Mapped["Career | None"] = relationship()
