"""Career catalog, skill comparison, skill-gap analysis, and role resource agent tools."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.specialized.job_prep_agent import resolve_job_role, serialize_job_role
from app.agents.student_context import ensure_catalog_seeded
from app.agents.tools._common import resolve_authenticated_user
from app.models.module2 import JobRole, SkillDevelopmentModule
from app.models.skill import Skill, StudentSkill
from app.services.personalization_search_service import (
    list_personalized_resources,
    search_skills_and_roles,
)
from app.services.recommendation_service import (
    build_personalized_recommendations,
    compare_roles_personalized,
    get_role_detail_personalized,
    list_catalog_roles_personalized,
)


class _CareerQueryInput(BaseModel):
    role_title: str | None = Field(default=None, max_length=160, description="Job role title to inspect")
    job_role_id: int | None = Field(default=None, ge=1, description="Optional numeric JobRole ID")
    branch_code: str | None = Field(default=None, max_length=20, description="Optional branch filter e.g. CSE, ECE, EEE, ME, CE")
    search: str | None = Field(default=None, max_length=100, description="Optional keyword filter")


class _SkillDetailInput(BaseModel):
    skill_name: str = Field(min_length=1, max_length=120, description="Skill name to inspect")


class _CompareSkillsInput(BaseModel):
    role_ids: list[int] | None = Field(default=None, max_length=4, description="Optional 2-4 role IDs to compare")
    target_role: str | None = Field(default=None, max_length=160, description="Target role title to compare against")


class _IdentifyGapsInput(BaseModel):
    target_role: str | None = Field(default=None, max_length=160, description="Target role title (uses student profile target if omitted)")
    branch_code: str | None = Field(default=None, max_length=20, description="Optional branch filter")


class _CareerResourcesInput(BaseModel):
    role_title: str | None = Field(default=None, max_length=160, description="Target job role")
    branch_code: str | None = Field(default=None, max_length=20, description="Academic branch code")
    topic: str | None = Field(default=None, max_length=120, description="Optional skill or topic")


def build_career_skill_tools(db: Session) -> list[GeminiToolSpec]:
    """Build reusable career and skill analysis tools wrapping CareerPilot recommendation services."""

    def _get_career_req(args: _CareerQueryInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)
        if args.job_role_id is not None:
            detail = get_role_detail_personalized(db, user, args.job_role_id)
            if not detail:
                return {"found": False, "message": f"Job role id={args.job_role_id} not found."}
            return {"found": True, **detail}
        if args.role_title and args.role_title.strip():
            role = resolve_job_role(db, job_title=args.role_title.strip())
            if args.role_title.strip().lower() not in role.title.lower() and role.title.lower() not in args.role_title.strip().lower():
                # Avoid silent wrong-role match; return catalog matches instead
                catalog = list_catalog_roles_personalized(db, user, branch=args.branch_code, search=args.role_title.strip())
                if not catalog:
                    return {"found": False, "message": f"No exact catalog match for '{args.role_title}'.", "roles": []}
                return {"found": True, "roles": catalog[:6]}
            detail = get_role_detail_personalized(db, user, role.id)
            return {"found": True, **(detail or {"role": serialize_job_role(role)})}
        catalog = list_catalog_roles_personalized(db, user, branch=args.branch_code, search=args.search)
        return {"found": bool(catalog), "roles": catalog[:10]}

    def _get_career_required_skills(args: _CareerQueryInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)
        role = None
        if args.job_role_id is not None:
            role = db.get(JobRole, args.job_role_id)
        elif args.role_title:
            cleaned = args.role_title.strip().lower()
            roles = db.query(JobRole).all()
            role = next((r for r in roles if r.title.lower() == cleaned), None) or next(
                (r for r in roles if cleaned in r.title.lower() or r.title.lower() in cleaned), None
            )
        if not role:
            return {"found": False, "message": "Target job role not found in CareerPilot catalog."}
        detail = get_role_detail_personalized(db, user, role.id)
        if not detail:
            return {"found": False, "message": "Role details unavailable."}
        return {
            "found": True,
            "role_id": role.id,
            "role_title": role.title,
            "skill_match_percent": detail["role"]["skill_match_percent"],
            "categorized_skills": detail["categorized_skills"],
            "skill_rows": detail["skill_rows"],
        }

    def _get_skill_details(args: _SkillDetailInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)
        cleaned = args.skill_name.strip()
        skill_obj = next((s for s in db.query(Skill).all() if s.name.lower() == cleaned.lower()), None)
        student_row = (
            db.query(StudentSkill)
            .filter(StudentSkill.user_id == user.id, StudentSkill.skill_id == skill_obj.id)
            .first()
            if skill_obj
            else None
        )
        modules = (
            db.query(SkillDevelopmentModule)
            .filter(
                SkillDevelopmentModule.user_id == user.id,
                SkillDevelopmentModule.skill_name.ilike(f"%{cleaned}%"),
            )
            .all()
        )
        search_hits = search_skills_and_roles(db, user, q=cleaned)
        return {
            "found": skill_obj is not None or bool(search_hits.get("skills")),
            "skill": {
                "id": skill_obj.id,
                "name": skill_obj.name,
                "category": skill_obj.category,
                "description": skill_obj.description,
            }
            if skill_obj
            else None,
            "student_proficiency": student_row.proficiency if student_row else 0,
            "student_status": student_row.status if student_row else "not_started",
            "existing_modules": [
                {"id": m.id, "topic_title": m.topic_title, "level": m.difficulty_level, "completed": m.completed}
                for m in modules
            ],
            "matching_catalog_skills": search_hits.get("skills", [])[:5],
        }

    def _compare_skills(args: _CompareSkillsInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)
        if args.role_ids and len(args.role_ids) >= 2:
            return compare_roles_personalized(db, user, args.role_ids)
        if args.target_role:
            cleaned = args.target_role.strip().lower()
            roles = db.query(JobRole).all()
            match = next((r for r in roles if r.title.lower() == cleaned), None) or next(
                (r for r in roles if cleaned in r.title.lower() or r.title.lower() in cleaned), None
            )
            if not match:
                return {"found": False, "message": f"Job role '{args.target_role}' not found."}
            detail = get_role_detail_personalized(db, user, match.id)
            return {"found": True, "role": detail["role"], "skill_rows": detail["skill_rows"], "categorized_skills": detail["categorized_skills"]}
        recs = build_personalized_recommendations(db, user, sync_snapshot=False)
        return {
            "student_summary": recs["student_summary"],
            "profile_completeness": recs["profile_completeness"],
            "skill_gap_analysis": recs["skill_gap_analysis"],
        }

    def _identify_gaps(args: _IdentifyGapsInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)
        if args.target_role:
            cleaned = args.target_role.strip().lower()
            roles = db.query(JobRole).all()
            match = next((r for r in roles if r.title.lower() == cleaned), None) or next(
                (r for r in roles if cleaned in r.title.lower() or r.title.lower() in cleaned), None
            )
            if not match:
                return {"found": False, "message": f"Role '{args.target_role}' not found in catalog."}
            detail = get_role_detail_personalized(db, user, match.id)
            req_rows = [r for r in detail["skill_rows"] if not r["is_optional"]]
            missing = [r["skill_name"] for r in req_rows if r["status"] != "completed"]
            return {
                "found": True,
                "target_role": detail["role"]["title"],
                "readiness_percent": detail["role"]["skill_match_percent"],
                "completed_skills": [r["skill_name"] for r in req_rows if r["status"] == "completed"],
                "learning_skills": [r["skill_name"] for r in req_rows if r["status"] == "learning"],
                "not_started_skills": [r["skill_name"] for r in req_rows if r["status"] == "not_started"],
                "missing_skills": missing,
                "categorized_skills": detail["categorized_skills"],
                "skill_rows": detail["skill_rows"],
            }
        recs = build_personalized_recommendations(db, user, branch_filter=args.branch_code, sync_snapshot=False)
        return {
            "found": True,
            "profile_completeness": recs["profile_completeness"],
            "career_readiness": recs["career_readiness"],
            "skill_gap_analysis": recs["skill_gap_analysis"],
        }

    def _get_career_resources(args: _CareerResourcesInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        res = list_personalized_resources(
            db,
            user,
            branch=args.branch_code,
            role=args.role_title,
            topic=args.topic,
            verified_only=True,
        )
        items = res.get("resources") or res.get("items") or []
        return {
            "student_branch": res.get("student_branch"),
            "total": len(items),
            "resources": items[:15],
        }

    return [
        GeminiToolSpec(
            name="get_career_requirements",
            description="Retrieve role overview, eligibility, technical interview topics, coding expectations, and skill match for career roles.",
            input_schema=_CareerQueryInput,
            handler=_get_career_req,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_career_required_skills",
            description="Retrieve categorized required and optional skills with priority and student match status for a job role.",
            input_schema=_CareerQueryInput,
            handler=_get_career_required_skills,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_skill_details",
            description="Inspect a specific technical or domain skill, student proficiency, and related learning modules.",
            input_schema=_SkillDetailInput,
            handler=_get_skill_details,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="compare_student_skills",
            description="Compare the authenticated student's recorded skills against one or more career job roles.",
            input_schema=_CompareSkillsInput,
            handler=_compare_skills,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="identify_skill_gaps",
            description="Identify missing skills, priority gaps, learning order, and readiness percentage for a target career.",
            input_schema=_IdentifyGapsInput,
            handler=_identify_gaps,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_relevant_career_resources",
            description="Fetch verified CareerPilot learning resources aligned to a student's branch, target role, or topic.",
            input_schema=_CareerResourcesInput,
            handler=_get_career_resources,
            permission_level="read_only",
            timeout_seconds=None,
        ),
    ]
