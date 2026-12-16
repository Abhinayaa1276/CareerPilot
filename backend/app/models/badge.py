"""Achievement badge catalog and user earned-badge ORM models."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class Badge(TimestampMixin, Base):
    __tablename__ = "badges"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    tier: Mapped[str] = mapped_column(String(20), default="bronze", server_default=text("'bronze'"), nullable=False)
    icon: Mapped[str] = mapped_column(String(40), default="award", server_default=text("'award'"), nullable=False)
    criteria_text: Mapped[str] = mapped_column(String(240), nullable=False)
    target_value: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)

    user_badges: Mapped[list["UserBadge"]] = relationship(
        back_populates="badge", cascade="all, delete-orphan"
    )


class UserBadge(TimestampMixin, Base):
    __tablename__ = "user_badges"
    __table_args__ = (
        UniqueConstraint("user_id", "badge_id", name="uq_user_badges_user_badge"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    badge_id: Mapped[int] = mapped_column(
        ForeignKey("badges.id", ondelete="CASCADE"), index=True, nullable=False
    )
    progress_value: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    earned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship()
    badge: Mapped["Badge"] = relationship(back_populates="user_badges")
