"""Career ORM model."""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.skill import CareerSkill


class Career(TimestampMixin, Base):
    __tablename__ = "careers"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(80), index=True, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    responsibilities: Mapped[str | None] = mapped_column(Text, nullable=True)

    career_skills: Mapped[list["CareerSkill"]] = relationship(
        back_populates="career", cascade="all, delete-orphan"
    )
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="career")
