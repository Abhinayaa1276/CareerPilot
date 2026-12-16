"""Pydantic request and response schemas for Contact Us inquiries."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ContactInquiryCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=5000)

    @field_validator("full_name", "subject", "message", mode="before")
    @classmethod
    def strip_and_require_non_empty(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Must be a text value")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ContactInquiryData(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    subject: str
    message: str
    created_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ContactInquiryResponse(BaseModel):
    success: bool = True
    message: str = "Your inquiry has been submitted successfully."
    data: ContactInquiryData
