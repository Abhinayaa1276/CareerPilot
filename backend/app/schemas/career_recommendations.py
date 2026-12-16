"""Pydantic schemas for personalized branch-aware career & skill recommendations."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AcademicBranchOut(BaseModel):
    code: str
    name: str
    description: str | None = None
    role_count: int = 0


class SkillMatchItemOut(BaseModel):
    skill_name: str
    skill_group: str = "Core"
    required_level: int = 3
    student_level: int = 0
    status: Literal["completed", "learning", "not_started"] = "not_started"
    is_optional: bool = False
    importance: int = 3
    learning_order: int = 1
    priority: Literal["high", "medium", "low"] = "medium"


class RoleSkillCategoryGroupOut(BaseModel):
    group_name: str
    skills: list[SkillMatchItemOut] = []


class RecommendedJobRoleOut(BaseModel):
    id: int
    title: str
    category: str
    preferred_domain: str | None = None
    overview: str
    relevant_branches: list[str] = []
    eligibility: str | None = None
    career_growth: str | None = None
    required_skills: list[str] = []
    optional_skills: list[str] = []
    skill_match_percent: float = 0.0
    branch_relevance: int = 0
    missing_skills: list[str] = []
    learning_skills: list[str] = []
    completed_skills: list[str] = []
    is_target_role: bool = False
    is_cross_branch: bool = False
    recommendation_reason: str
    recommendation_score: float = 0.0


class NextSkillRecommendationOut(BaseModel):
    skill_name: str
    skill_group: str
    current_status: Literal["completed", "learning", "not_started"]
    priority: Literal["high", "medium", "low"]
    reason: str
    suggested_action: str
    learning_order: int = 1


class SkillGapSummaryOut(BaseModel):
    target_role: str | None = None
    role_id: int | None = None
    completion_percent: float = 0.0
    completed_skills: list[str] = []
    learning_skills: list[str] = []
    not_started_skills: list[str] = []
    missing_skills: list[str] = []
    recommended_learning_order: list[str] = []
    categorized_skills: list[RoleSkillCategoryGroupOut] = []
    skill_rows: list[SkillMatchItemOut] = []


class CareerReadinessOut(BaseModel):
    readiness_percent: float = 0.0
    target_role: str | None = None
    academic_branch: str | None = None
    skill_completion_percent: float = 0.0
    assessment_average_percent: float = 0.0
    roadmap_completion_percent: float = 0.0
    completed_skills_count: int = 0
    learning_skills_count: int = 0
    missing_skills_count: int = 0
    strengths: list[str] = []
    focus_areas: list[str] = []
    recommendation_summary: str


class ProfileCompletenessOut(BaseModel):
    is_complete: bool
    completion_percent: int
    missing_fields: list[str] = []
    prompt_message: str


class StudentRecommendationProfileSummary(BaseModel):
    full_name: str
    degree: str | None = None
    department: str | None = None
    normalized_branch: str | None = None
    specialization: str | None = None
    graduation_year: int | None = None
    preferred_domain: str | None = None
    skill_level: str = "Beginner"
    target_job_role: str | None = None
    career_goal: str | None = None
    technical_skills: list[str] = []


class PersonalizedRecommendationsOut(BaseModel):
    student_summary: StudentRecommendationProfileSummary
    profile_completeness: ProfileCompletenessOut
    recommended_job_roles: list[RecommendedJobRoleOut] = []
    career_exploration_roles: list[RecommendedJobRoleOut] = []
    target_role_details: RecommendedJobRoleOut | None = None
    skill_gap_analysis: SkillGapSummaryOut
    next_skills_to_learn: list[NextSkillRecommendationOut] = []
    career_readiness: CareerReadinessOut
    available_branches: list[AcademicBranchOut] = []
    disclaimer: str


class SetTargetRoleIn(BaseModel):
    job_role_id: int | None = None
    target_role: str | None = Field(default=None, max_length=160)
    career_goal: str | None = Field(default=None, max_length=255)
    preferred_domain: str | None = Field(default=None, max_length=120)
    skill_level: str | None = Field(default=None, max_length=40)


class UpdateSkillStatusIn(BaseModel):
    skill_name: str = Field(min_length=1, max_length=120)
    status: Literal["completed", "learning", "not_started"]
    proficiency: int | None = Field(default=None, ge=0, le=5)


class RoleComparisonOut(BaseModel):
    roles: list[RecommendedJobRoleOut] = []
    common_required_skills: list[str] = []
    skills_by_role: dict[str, list[SkillMatchItemOut]] = {}
