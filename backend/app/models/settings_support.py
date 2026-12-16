"""Student application settings and support request ORM models."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class StudentSettings(TimestampMixin, Base):
    __tablename__ = "student_settings"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    theme: Mapped[str] = mapped_column(String(20), default="light", server_default=text("'light'"), nullable=False)
    learning_reminders: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    assessment_reminders: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    quiz_reminders: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    roadmap_notifications: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    account_notifications: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("1"), nullable=False)
    preferred_learning_language: Mapped[str] = mapped_column(
        String(40), default="Python", server_default=text("'Python'"), nullable=False
    )
    preferred_difficulty: Mapped[str] = mapped_column(
        String(30), default="intermediate", server_default=text("'intermediate'"), nullable=False
    )
    career_interests: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_study_categories_json: Mapped[str] = mapped_column(
        Text, default="[]", server_default=text("'[]'"), nullable=False
    )

    user: Mapped["User"] = relationship()


class SupportTicket(TimestampMixin, Base):
    __tablename__ = "support_tickets"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", server_default=text("'open'"), index=True, nullable=False)
    assigned_to_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    assigned_to: Mapped["User | None"] = relationship(foreign_keys=[assigned_to_id])
