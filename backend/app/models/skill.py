"""Skill and student/career skill mapping ORM models."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.career import Career
    from app.models.resource import LearningResource
    from app.models.user import User


class Skill(TimestampMixin, Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    student_skills: Mapped[list["StudentSkill"]] = relationship(
        back_populates="skill", cascade="all, delete-orphan"
    )
    career_skills: Mapped[list["CareerSkill"]] = relationship(
        back_populates="skill", cascade="all, delete-orphan"
    )
    resources: Mapped[list["LearningResource"]] = relationship(back_populates="skill")


class StudentSkill(TimestampMixin, Base):
    __tablename__ = "student_skills"
    __table_args__ = (
        UniqueConstraint("user_id", "skill_id", name="uq_student_skills_user_skill"),
        CheckConstraint("proficiency >= 1 AND proficiency <= 5", name="ck_student_skills_proficiency_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    proficiency: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)

    user: Mapped["User"] = relationship(back_populates="skills")
    skill: Mapped["Skill"] = relationship(back_populates="student_skills")


class CareerSkill(TimestampMixin, Base):
    __tablename__ = "career_skills"
    __table_args__ = (
        UniqueConstraint("career_id", "skill_id", name="uq_career_skills_career_skill"),
        CheckConstraint("importance >= 1 AND importance <= 5", name="ck_career_skills_importance_range"),
        CheckConstraint("required_level >= 1 AND required_level <= 5", name="ck_career_skills_required_level_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    career_id: Mapped[int] = mapped_column(
        ForeignKey("careers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    importance: Mapped[int] = mapped_column(Integer, default=3, server_default=text("3"), nullable=False)
    required_level: Mapped[int] = mapped_column(Integer, default=3, server_default=text("3"), nullable=False)

    career: Mapped["Career"] = relationship(back_populates="career_skills")
    skill: Mapped["Skill"] = relationship(back_populates="career_skills")
