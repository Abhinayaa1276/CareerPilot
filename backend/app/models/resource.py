"""Learning resource ORM model."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.roadmap import RoadmapStep
    from app.models.skill import Skill


class LearningResource(TimestampMixin, Base):
    __tablename__ = "learning_resources"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    skill_id: Mapped[int | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), index=True, nullable=True
    )
    roadmap_step_id: Mapped[int | None] = mapped_column(
        ForeignKey("roadmap_steps.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    resource_type: Mapped[str] = mapped_column(
        String(50), default="article", server_default=text("'article'"), index=True, nullable=False
    )
    difficulty: Mapped[str] = mapped_column(
        String(30), default="beginner", server_default=text("'beginner'"), index=True, nullable=False
    )
    provider: Mapped[str | None] = mapped_column(String(120), nullable=True)
    topic: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    related_branch: Mapped[str | None] = mapped_column(String(40), index=True, nullable=True)
    related_role: Mapped[str | None] = mapped_column(String(160), index=True, nullable=True)
    related_exam: Mapped[str | None] = mapped_column(String(160), index=True, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(30), default="pending", server_default=text("'pending'"), index=True, nullable=False
    )
    last_check_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verification_error: Mapped[str | None] = mapped_column(String(280), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    skill: Mapped["Skill | None"] = relationship(back_populates="resources")
    roadmap_step: Mapped["RoadmapStep | None"] = relationship(back_populates="resources")
