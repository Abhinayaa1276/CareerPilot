"""Pydantic schemas for student/admin authentication and password recovery."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class StudentRegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone_number: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    college_name: str = Field(min_length=2, max_length=180)
    university: str = Field(min_length=2, max_length=180)
    degree: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=120)
    academic_year: str = Field(min_length=1, max_length=40)
    graduation_year: int = Field(ge=2000, le=2100)
    cgpa: float = Field(ge=0.0, le=10.0)

    @field_validator(
        "full_name",
        "phone_number",
        "college_name",
        "university",
        "degree",
        "department",
        "academic_year",
        mode="before",
    )
    @classmethod
    def strip_required_strings(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Must be a text value")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty")
        return cleaned

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "StudentRegisterIn":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm password do not match")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class AdminLoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

    @model_validator(mode="after")
    def verify_passwords_match(self) -> "ResetPasswordIn":
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirm password do not match")
        return self


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    phone_number: str | None = None
    role: str
    admin_role: str | None = None
    permissions: list[str] = Field(default_factory=list)
    is_active: bool = True
    email_verified: bool = True
    model_config = ConfigDict(from_attributes=True)


class VerifyEmailOut(BaseModel):
    message: str
    email: EmailStr


class ResetTokenValidateOut(BaseModel):
    valid: bool
    masked_email: str
    role: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut | None = None


class LogoutOut(BaseModel):
    message: str


class MessageOut(BaseModel):
    message: str
