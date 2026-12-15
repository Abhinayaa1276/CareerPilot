"""Skill gap ORM model."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.career import Career
    from app.models.skill import Skill
    from app.models.user import User


class SkillGap(TimestampMixin, Base):
    __tablename__ = "skill_gaps"
    __table_args__ = (
        CheckConstraint("current_level >= 0 AND current_level <= 5", name="ck_skill_gaps_current_level_range"),
        CheckConstraint("target_level >= 1 AND target_level <= 5", name="ck_skill_gaps_target_level_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    career_id: Mapped[int | None] = mapped_column(
        ForeignKey("careers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    current_level: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    target_level: Mapped[int] = mapped_column(Integer, default=5, server_default=text("5"), nullable=False)
    gap_score: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", server_default=text("'medium'"), nullable=False)
    recommendation: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="skill_gaps")
    career: Mapped["Career | None"] = relationship()
    skill: Mapped["Skill"] = relationship()
