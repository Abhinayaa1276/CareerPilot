"""Pydantic schemas for student profile and dashboard statistics."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, min_length=7, max_length=30)
    college_name: str | None = Field(default=None, max_length=180)
    university: str | None = Field(default=None, max_length=180)
    degree: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    specialization: str | None = Field(default=None, max_length=120)
    academic_year: str | None = Field(default=None, max_length=40)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    education: str | None = Field(default=None, max_length=160)
    interests: str | None = None
    preferred_domain: str | None = Field(default=None, max_length=120)
    skill_level: str | None = Field(default=None, max_length=40)
    career_goal: str | None = Field(default=None, max_length=160)
    target_job_role: str | None = Field(default=None, max_length=160)
    technical_skills: str | None = None
    non_technical_skills: str | None = None
    bio: str | None = None


class ProfileOut(BaseModel):
    id: int
    user_id: int
    full_name: str | None = None
    email: EmailStr | None = None
    phone_number: str | None = None
    college_name: str | None = None
    university: str | None = None
    degree: str | None = None
    department: str | None = None
    specialization: str | None = None
    academic_year: str | None = None
    graduation_year: int | None = None
    cgpa: float | None = None
    education: str | None = None
    interests: str | None = None
    preferred_domain: str | None = None
    skill_level: str | None = None
    career_goal: str | None = None
    target_job_role: str | None = None
    technical_skills: str | None = None
    non_technical_skills: str | None = None
    bio: str | None = None
    model_config = ConfigDict(from_attributes=True)


class StudentDashboardSummaryOut(BaseModel):
    student_name: str
    total_skills: int
    completed_assessments: int
    identified_skill_gaps: int
    roadmap_completion_percent: int
    total_roadmaps: int
    completed_roadmap_steps: int
    total_roadmap_steps: int
