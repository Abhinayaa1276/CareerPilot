"""Student profile, academic, skill, preference, and career-goal agent tools."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.student_context import load_student_context
from app.agents.tools._common import assert_same_student, resolve_authenticated_user
from app.models.career_recommendation import StudentCareerPreference
from app.models.module2 import CareerGoal
from app.models.settings_support import StudentSettings
from app.models.user import StudentProfile
from app.services.branch_assessment_catalog import resolve_assessment_profile
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.recommendation_service import set_student_target_role


class _StudentScopedInput(BaseModel):
    student_id: int | None = Field(
        default=None,
        description="Optional student ID; must match the authenticated student or call is rejected.",
    )


class _UpdateCareerGoalInput(BaseModel):
    target_role: str = Field(min_length=2, max_length=160, description="New target job role title")
    career_goal: str | None = Field(default=None, max_length=255, description="Updated career goal description")
    preferred_domain: str | None = Field(default=None, max_length=160, description="Optional preferred domain")
    skill_level: str | None = Field(default=None, max_length=60, description="Optional current skill level")


def build_profile_tools(db: Session) -> list[GeminiToolSpec]:
    """Build student profile and preference tools scoped strictly to the authenticated student."""

    def _get_profile(args: _StudentScopedInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        student_ctx = load_student_context(db, user)
        assessment_prof = resolve_assessment_profile(db, student_ctx)
        return {
            "user_id": user.id,
            "degree": profile.degree if profile else None,
            "department": profile.department if profile else None,
            "normalized_branch": normalize_branch_code(profile.department if profile else None),
            "specialization": profile.specialization if profile else None,
            "graduation_year": profile.graduation_year if profile else None,
            "cgpa": profile.cgpa if profile else None,
            "target_job_role": profile.target_job_role if profile else None,
            "career_goal": profile.career_goal if profile else None,
            "preferred_domain": profile.preferred_domain if profile else None,
            "interests": profile.interests if profile else None,
            "skill_level": profile.skill_level if profile else None,
            "profile_incomplete": assessment_prof["profile_incomplete"],
            "profile_completion_prompt": assessment_prof["profile_completion_prompt"],
            "programming_required": assessment_prof["programming_required"],
        }

    def _get_goals(args: _StudentScopedInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        goals = (
            db.query(CareerGoal)
            .filter(CareerGoal.user_id == user.id)
            .order_by(CareerGoal.id.desc())
            .limit(10)
            .all()
        )
        return {
            "profile_target_job_role": profile.target_job_role if profile else None,
            "profile_career_goal": profile.career_goal if profile else None,
            "recorded_goals": [
                {
                    "id": g.id,
                    "goal_type": g.goal_type,
                    "target_role": g.target_role,
                    "target_skill": g.target_skill,
                    "target_exam": g.target_exam,
                    "status": g.status,
                }
                for g in goals
            ],
        }

    def _get_skills(args: _StudentScopedInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        student_ctx = load_student_context(db, user)
        return {
            "recorded_skills": student_ctx.get("skills", []),
            "technical_skills_text": profile.technical_skills if profile else None,
            "non_technical_skills_text": profile.non_technical_skills if profile else None,
        }

    def _get_academic(args: _StudentScopedInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        return {
            "college_name": profile.college_name if profile else None,
            "university": profile.university if profile else None,
            "degree": profile.degree if profile else None,
            "department": profile.department if profile else None,
            "normalized_branch": normalize_branch_code(profile.department if profile else None),
            "specialization": profile.specialization if profile else None,
            "academic_year": profile.academic_year if profile else None,
            "graduation_year": profile.graduation_year if profile else None,
            "cgpa": profile.cgpa if profile else None,
        }

    def _get_preferences(args: _StudentScopedInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()
        settings_row = db.query(StudentSettings).filter(StudentSettings.user_id == user.id).first()
        return {
            "preferred_branch": pref.preferred_branch if pref else normalize_branch_code(profile.department if profile else None),
            "preferred_domain": (pref.preferred_domain if pref else None) or (profile.preferred_domain if profile else None),
            "interests": profile.interests if profile else None,
            "current_skill_level": (pref.current_skill_level if pref else None) or (profile.skill_level if profile else "Beginner"),
            "email_notifications": settings_row.email_notifications if settings_row else True,
            "daily_study_reminder": settings_row.daily_study_reminder if settings_row else True,
        }

    def _update_goal(args: _UpdateCareerGoalInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        updated = set_student_target_role(
            db,
            user,
            target_role=args.target_role.strip(),
            career_goal=args.career_goal,
            preferred_domain=args.preferred_domain,
            skill_level=args.skill_level,
        )
        return {
            "updated": True,
            "student_summary": updated.get("student_summary", {}),
            "target_role": updated.get("skill_gap_analysis", {}).get("target_role"),
        }

    return [
        GeminiToolSpec(
            name="get_authenticated_student_profile",
            description="Retrieve the authenticated student's personal, academic, branch, skill-level, and career profile.",
            input_schema=_StudentScopedInput,
            handler=_get_profile,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_student_career_goals",
            description="Retrieve the authenticated student's active and historical career, skill, and exam goals.",
            input_schema=_StudentScopedInput,
            handler=_get_goals,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_student_skills",
            description="Retrieve the authenticated student's recorded technical and non-technical skills and proficiencies.",
            input_schema=_StudentScopedInput,
            handler=_get_skills,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_student_academic_details",
            description="Retrieve the authenticated student's degree, academic branch, specialization, graduation year, and CGPA.",
            input_schema=_StudentScopedInput,
            handler=_get_academic,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_student_learning_preferences",
            description="Retrieve the authenticated student's preferred domain, interests, skill level, and study notification settings.",
            input_schema=_StudentScopedInput,
            handler=_get_preferences,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="update_student_career_goal",
            description="Change the student's saved target job role and career goal (consequential action requiring student approval).",
            input_schema=_UpdateCareerGoalInput,
            handler=_update_goal,
            permission_level="student_confirm",
            allowed_roles=("student",),
            timeout_seconds=None,
        ),
    ]
