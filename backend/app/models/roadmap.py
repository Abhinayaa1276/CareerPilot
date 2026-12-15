"""Personalized learning roadmap and step ORM models."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.career import Career
    from app.models.progress import Progress
    from app.models.resource import LearningResource
    from app.models.skill import Skill
    from app.models.user import User


class Roadmap(TimestampMixin, Base):
    __tablename__ = "roadmaps"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    career_id: Mapped[int | None] = mapped_column(
        ForeignKey("careers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    career_goal: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", server_default=text("'active'"), nullable=False)

    user: Mapped["User"] = relationship(back_populates="roadmaps")
    career: Mapped["Career | None"] = relationship()
    steps: Mapped[list["RoadmapStep"]] = relationship(
        back_populates="roadmap",
        cascade="all, delete-orphan",
        order_by="RoadmapStep.sequence",
    )


class RoadmapStep(TimestampMixin, Base):
    __tablename__ = "roadmap_steps"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    roadmap_id: Mapped[int] = mapped_column(
        ForeignKey("roadmaps.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[int | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), index=True, nullable=True
    )
    phase: Mapped[str | None] = mapped_column(String(80), nullable=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    milestone: Mapped[str | None] = mapped_column(String(200), nullable=True)
    project_idea: Mapped[str | None] = mapped_column(Text, nullable=True)
    prerequisites: Mapped[str | None] = mapped_column(Text, nullable=True)
    estimated_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sequence: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)

    roadmap: Mapped["Roadmap"] = relationship(back_populates="steps")
    skill: Mapped["Skill | None"] = relationship()
    resources: Mapped[list["LearningResource"]] = relationship(back_populates="roadmap_step")
    progress_entries: Mapped[list["Progress"]] = relationship(back_populates="roadmap_step")
