"""Pydantic schemas for Settings, Change Password, and Student Support Tickets."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_new_password: str = Field(min_length=8, max_length=128)

    @field_validator("confirm_new_password")
    @classmethod
    def check_passwords_match(cls, v: str, info):
        if "new_password" in info.data and v != info.data["new_password"]:
            raise ValueError("New passwords do not match")
        return v


class StudentSettingsOut(BaseModel):
    theme: Literal["light", "dark", "system"] = "light"
    learning_reminders: bool = True
    assessment_reminders: bool = True
    quiz_reminders: bool = True
    roadmap_notifications: bool = True
    account_notifications: bool = True
    preferred_learning_language: str = "Python"
    preferred_difficulty: str = "intermediate"
    career_interests: str | None = None
    preferred_study_categories: list[str] = Field(default_factory=list)


class StudentSettingsUpdateIn(BaseModel):
    theme: Literal["light", "dark", "system"] | None = None
    learning_reminders: bool | None = None
    assessment_reminders: bool | None = None
    quiz_reminders: bool | None = None
    roadmap_notifications: bool | None = None
    account_notifications: bool | None = None
    preferred_learning_language: str | None = Field(default=None, max_length=40)
    preferred_difficulty: Literal["beginner", "intermediate", "advanced"] | None = None
    career_interests: str | None = Field(default=None, max_length=1000)
    preferred_study_categories: list[str] | None = None


SUPPORT_CATEGORIES = Literal[
    "Technical Issue",
    "Login or Account Problem",
    "Assessment Issue",
    "Learning Resources",
    "AI Chatbot",
    "General Feedback",
    "Other",
]


class SupportTicketCreateIn(BaseModel):
    subject: str = Field(min_length=2, max_length=200)
    category: SUPPORT_CATEGORIES = "Technical Issue"
    description: str = Field(min_length=5, max_length=5000)
    attachment_name: str | None = Field(default=None, max_length=255)

    @field_validator("subject", "description", mode="before")
    @classmethod
    def require_non_empty(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Must be a text value")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned


class SupportTicketOut(BaseModel):
    id: int
    user_id: int
    subject: str
    category: str
    description: str
    attachment_name: str | None = None
    status: str
    created_at: datetime | None = None
