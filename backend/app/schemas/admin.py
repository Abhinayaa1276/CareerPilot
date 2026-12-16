"""Pydantic schemas for Admin student management and analytics."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class AdminStudentProfileSummary(BaseModel):
    college_name: str | None = None
    university: str | None = None
    degree: str | None = None
    department: str | None = None
    academic_year: str | None = None
    graduation_year: int | None = None
    cgpa: float | None = None
    interests: str | None = None
    career_goal: str | None = None
    target_job_role: str | None = None
    technical_skills: str | None = None
    non_technical_skills: str | None = None
    bio: str | None = None
    model_config = ConfigDict(from_attributes=True)


class AdminStudentOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    phone_number: str | None = None
    role: str
    is_active: bool
    created_at: datetime | None = None
    profile: AdminStudentProfileSummary | None = None
    model_config = ConfigDict(from_attributes=True)


class AdminStudentUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None
    college_name: str | None = Field(default=None, max_length=180)
    university: str | None = Field(default=None, max_length=180)
    degree: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    academic_year: str | None = Field(default=None, max_length=40)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    career_goal: str | None = Field(default=None, max_length=160)
    target_job_role: str | None = Field(default=None, max_length=160)
    interests: str | None = None
    technical_skills: str | None = None
    non_technical_skills: str | None = None


class AdminStatusUpdateIn(BaseModel):
    is_active: bool


class BreakdownItem(BaseModel):
    label: str
    count: int


class AdminDashboardStatsOut(BaseModel):
    total_registered_students: int
    active_students: int
    inactive_students: int
    total_career_goals: int
    total_assessments: int
    completed_roadmaps: int
    total_careers: int
    total_skills: int
    total_resources: int
    department_breakdown: list[BreakdownItem]
    graduation_year_breakdown: list[BreakdownItem]
