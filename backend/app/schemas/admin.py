"""Pydantic schemas for Admin management, RBAC, Analytics, Resources, Catalogs, Support, Monitoring, and Audit."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def validate_http_url(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc or "." not in parsed.netloc and "localhost" not in parsed.netloc.lower():
        raise ValueError("URL must use a valid http:// or https:// address.")
    return cleaned


class AdminStudentProfileSummary(BaseModel):
    college_name: str | None = None
    university: str | None = None
    degree: str | None = None
    department: str | None = None
    specialization: str | None = None
    academic_year: str | None = None
    graduation_year: int | None = None
    cgpa: float | None = None
    interests: str | None = None
    preferred_domain: str | None = None
    skill_level: str | None = None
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
    admin_role: str | None = None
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
    specialization: str | None = Field(default=None, max_length=120)
    academic_year: str | None = Field(default=None, max_length=40)
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    cgpa: float | None = Field(default=None, ge=0.0, le=10.0)
    preferred_domain: str | None = Field(default=None, max_length=120)
    skill_level: str | None = Field(default=None, max_length=40)
    career_goal: str | None = Field(default=None, max_length=160)
    target_job_role: str | None = Field(default=None, max_length=160)
    interests: str | None = None
    technical_skills: str | None = None
    non_technical_skills: str | None = None
    bio: str | None = None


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
    completed_learning_roadmaps: int = 0
    daily_assessment_completions: int = 0
    coding_assessment_attempts: int = 0
    coding_pass_rate: float = 0.0
    open_support_tickets: int = 0
    ai_agent_executions: int = 0
    ai_fallback_rate: float = 0.0
    total_careers: int
    total_skills: int
    total_resources: int
    department_breakdown: list[BreakdownItem]
    graduation_year_breakdown: list[BreakdownItem]


# --- Support & Contact Inbox ---
class AdminSupportItemOut(BaseModel):
    id: int
    source: Literal["support_ticket", "contact_inquiry"]
    user_id: int | None = None
    requester_name: str
    requester_email: str
    category: str
    subject: str
    description: str
    attachment_name: str | None = None
    status: str
    assigned_to_id: int | None = None
    assigned_to_name: str | None = None
    admin_notes: str | None = None
    created_at: datetime | None = None
    resolved_at: datetime | None = None


class AdminSupportUpdateIn(BaseModel):
    status: Literal["open", "in_progress", "resolved", "closed"] | None = None
    assigned_to_id: int | None = None
    clear_assignee: bool = False
    admin_notes: str | None = Field(default=None, max_length=4000)


# --- Resource Verification Manager ---
class AdminResourceIn(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    url: str = Field(min_length=5, max_length=1000)
    description: str | None = Field(default=None, max_length=2000)
    resource_type: str = Field(default="article", max_length=50)
    skill_id: int | None = None
    related_branch: str | None = Field(default=None, max_length=40)
    related_exam: str | None = Field(default=None, max_length=160)
    related_role: str | None = Field(default=None, max_length=160)
    topic: str | None = Field(default=None, max_length=120)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "beginner"
    provider: str | None = Field(default=None, max_length=120)

    @field_validator("url", mode="before")
    @classmethod
    def check_url_scheme(cls, v: object) -> str:
        if not isinstance(v, str):
            raise ValueError("URL must be a string")
        validated = validate_http_url(v)
        if not validated:
            raise ValueError("Valid HTTP or HTTPS URL is required")
        return validated


class AdminResourceVerifyIn(BaseModel):
    is_verified: bool | None = None
    status: Literal["pending", "verified", "unverified", "broken"] | None = None
    reverify: bool = False
    run_link_check: bool = False
    verification_error: str | None = Field(default=None, max_length=280)


class AdminCareerSkillIn(BaseModel):
    career_id: int
    skill_id: int
    importance: int = Field(default=3, ge=1, le=5)
    required_level: int = Field(default=3, ge=1, le=5)


# --- Branch, Career Mapping, Role Skill, Exam & Quiz Catalog Management ---
class AdminBranchIn(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=140)
    description: str | None = Field(default=None, max_length=1000)
    subjects: list[str] = Field(default_factory=list)
    is_active: bool = True


class AdminBranchStatusIn(BaseModel):
    is_active: bool


class AdminBranchMappingIn(BaseModel):
    branch_id: int
    job_role_id: int
    relevance_weight: int = Field(default=4, ge=1, le=5)
    rationale: str | None = Field(default=None, max_length=280)


class AdminRoleSkillIn(BaseModel):
    job_role_id: int
    skill_name: str = Field(min_length=1, max_length=120)
    skill_group: str = Field(default="Core", max_length=80)
    required_level: int = Field(default=3, ge=1, le=5)
    importance: int = Field(default=3, ge=1, le=5)
    is_optional: bool = False
    learning_order: int = Field(default=1, ge=1, le=100)


class AdminExamIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    category: str = Field(default="GATE Papers", max_length=80)
    exam_code: str | None = Field(default=None, max_length=24)
    relevant_branches: list[str] = Field(default_factory=list)
    is_branch_specific: bool = True
    description: str = Field(min_length=5, max_length=3000)
    sections: list[str] = Field(default_factory=list)
    syllabus: dict[str, list[str]] = Field(default_factory=dict)
    official_url: str | None = Field(default=None, max_length=500)
    availability_period: str | None = Field(default=None, max_length=80)
    official_notice: str = Field(
        default="Verify official exam schedule, pattern, and eligibility on the organizing institute portal.",
        max_length=1000,
    )
    is_active: bool = True

    @field_validator("official_url", mode="before")
    @classmethod
    def check_official_url(cls, v: object) -> str | None:
        if v is None or v == "":
            return None
        if not isinstance(v, str):
            raise ValueError("Official URL must be a string")
        return validate_http_url(v)


class AdminQuizQuestionIn(BaseModel):
    topic: str = Field(min_length=2, max_length=160)
    subject: str | None = Field(default=None, max_length=120)
    branch_code: str | None = Field(default=None, max_length=40)
    category: Literal["branch", "common"] = "branch"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_format: Literal["mcq", "conceptual", "output_prediction"] = "mcq"
    question_text: str = Field(min_length=5, max_length=2000)
    options: list[str] = Field(default_factory=list)
    correct_answer: str = Field(min_length=1, max_length=500)
    explanation: str = Field(min_length=2, max_length=2000)
    marks: float = Field(default=1.0, ge=0.5, le=100.0)
    negative_marks: float = Field(default=0.0, ge=0.0, le=10.0)
    related_roles: list[str] = Field(default_factory=list)
    programming_required: bool = False
    verification_status: Literal["verified", "pending_review", "rejected"] = "verified"
    is_active: bool = True


class AdminPracticalQuestionIn(BaseModel):
    branch_code: str = Field(default="COMMON", min_length=2, max_length=40)
    subject: str = Field(min_length=2, max_length=120)
    topic: str = Field(min_length=2, max_length=160)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    answer_format: Literal["numerical", "written", "mcq", "short_answer"] = "numerical"
    programming_required: bool = False
    question: str = Field(min_length=8, max_length=3000)
    options: list[str] = Field(default_factory=list)
    unit: str | None = Field(default=None, max_length=60)
    expected_numeric: float | None = None
    tolerance: float | None = Field(default=None, ge=0.0)
    rubric: dict | None = None
    min_length: int | None = Field(default=None, ge=10, le=5000)
    max_length: int | None = Field(default=None, ge=20, le=10000)
    correct_answer: str = Field(default="", max_length=1000)
    explanation: str = Field(min_length=2, max_length=3000)
    related_roles: list[str] = Field(default_factory=list)
    marks: float = Field(default=5.0, ge=1.0, le=100.0)
    verification_status: Literal["verified", "pending_review", "rejected"] = "verified"
    is_active: bool = True


class AdminPracticalAssessmentIn(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    branch_code: str | None = Field(default=None, max_length=40)
    subject: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=160)
    target_role: str | None = Field(default=None, max_length=160)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    duration_minutes: int = Field(default=20, ge=5, le=180)
    question_ids: list[int] = Field(default_factory=list)
    is_published: bool = True


class AdminQuestionVerifyIn(BaseModel):
    verification_status: Literal["verified", "pending_review", "rejected"]
    is_active: bool | None = None


class AdminAnswerReviewIn(BaseModel):
    marks_awarded: float = Field(ge=0.0, le=100.0)
    is_correct: bool
    feedback: str | None = Field(default=None, max_length=2000)


class AdminAIQuestionGenerateIn(BaseModel):
    kind: Literal["practical", "quiz"] = "practical"
    branch_code: str = Field(default="CE", max_length=40)
    subject: str = Field(min_length=2, max_length=120)
    topic: str = Field(min_length=2, max_length=160)
    difficulty: str = Field(default="intermediate", max_length=30)
    answer_format: Literal["numerical", "written", "mcq"] = "numerical"
    count: int = Field(default=2, ge=1, le=5)
    programming_required: bool = False


class AdminRoleAssignIn(BaseModel):
    admin_role: Literal[
        "super_admin",
        "content_manager",
        "assessment_manager",
        "support_manager",
        "analytics_viewer",
    ]


class AdminAuditLogOut(BaseModel):
    id: int
    actor_id: int | None = None
    actor_email: str
    actor_admin_role: str
    action: str
    target_type: str
    target_id: str | None = None
    status: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
