"""Learning progress ORM model."""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.roadmap import RoadmapStep
    from app.models.user import User


class Progress(TimestampMixin, Base):
    __tablename__ = "progress"
    __table_args__ = (
        CheckConstraint("progress_percent >= 0 AND progress_percent <= 100", name="ck_progress_percent_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    roadmap_step_id: Mapped[int | None] = mapped_column(
        ForeignKey("roadmap_steps.id", ondelete="SET NULL"), index=True, nullable=True
    )
    activity: Mapped[str] = mapped_column(String(180), nullable=False)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="in_progress", server_default=text("'in_progress'"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    activity_date: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)

    user: Mapped["User"] = relationship(back_populates="progress_entries")
    roadmap_step: Mapped["RoadmapStep | None"] = relationship(back_populates="progress_entries")
