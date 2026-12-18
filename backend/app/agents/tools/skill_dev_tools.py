"""Read-only, PII-free Skill Development Agent tools grounded in CareerPilot SQLite records."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.student_context import ensure_catalog_seeded, load_student_context
from app.agents.tools._common import assert_same_student, resolve_authenticated_user
from app.models.career import Career
from app.models.career_recommendation import StudentCareerPreference
from app.models.module2 import CareerGoal, JobRole
from app.models.resource import LearningResource
from app.models.skill import Skill
from app.models.skill_gap import SkillGap
from app.models.user import StudentProfile
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.personalization_search_service import list_personalized_resources
from app.services.recommendation_service import get_role_detail_personalized


class _StudentContextInput(BaseModel):
    student_id: int | None = Field(default=None, description="Must match authenticated student ID if supplied")


class _StoredGapsInput(BaseModel):
    student_id: int | None = Field(default=None, description="Must match authenticated student ID if supplied")
    target_role: str | None = Field(default=None, max_length=160, description="Optional target role filter")
    skill_name: str | None = Field(default=None, max_length=120, description="Optional skill filter")


class _SkillResourceSearchInput(BaseModel):
    skill_name: str | None = Field(default=None, max_length=120, description="Primary skill or topic to learn")
    query: str | None = Field(default=None, max_length=120, description="Additional search keyword")
    branch_code: str | None = Field(default=None, max_length=20, description="Academic branch code filter")
    role_title: str | None = Field(default=None, max_length=160, description="Target career role filter")
    resource_type: str | None = Field(
        default=None,
        max_length=40,
        description="documentation | video | article | course | tool",
    )
    difficulty: str | None = Field(default=None, max_length=30, description="beginner | intermediate | advanced")
    verified_only: bool = Field(
        default=True,
        description="When true, return strictly verified resources only.",
    )


class _ResourceDetailInput(BaseModel):
    resource_id: int | None = Field(default=None, ge=1, description="Optional numeric LearningResource ID")
    title_or_topic: str | None = Field(default=None, max_length=160, description="Optional resource title or skill topic")


class _EvaluatePlanCoverageInput(BaseModel):
    skill_name: str = Field(min_length=1, max_length=120, description="Primary skill being planned")
    planned_topics: list[str] = Field(default_factory=list, max_length=10, description="Proposed ordered learning topic titles")
    target_role: str | None = Field(default=None, max_length=160, description="Target career role if applicable")
    level: str = Field(default="beginner", max_length=30, description="beginner | intermediate | advanced")
    hours_per_week: int | None = Field(default=None, ge=1, le=70, description="Available study hours per week")


def _is_strictly_verified(row: LearningResource) -> bool:
    status = str(getattr(row, "verification_status", "verified") or "verified").strip().lower()
    return bool(row.is_verified) and status == "verified"


def build_skill_dev_tools(db: Session) -> list[GeminiToolSpec]:
    """Build scoped read-only tools for Skill Development Agent without leaking PII."""

    def _get_skill_learning_context(args: _StudentContextInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)

        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()
        goals = (
            db.query(CareerGoal)
            .filter(CareerGoal.user_id == user.id)
            .order_by(CareerGoal.id.desc())
            .limit(8)
            .all()
        )
        student_ctx = load_student_context(db, user)

        raw_dept = profile.department if profile else None
        norm_branch = normalize_branch_code(raw_dept)
        missing_fields: list[str] = []
        if not raw_dept:
            missing_fields.append("department")
        if not (profile and profile.target_job_role):
            missing_fields.append("target_job_role")
        if not (student_ctx.get("skills") or []):
            missing_fields.append("recorded_skills")

        return {
            "department": raw_dept,
            "normalized_branch": norm_branch,
            "degree": profile.degree if profile else None,
            "specialization": profile.specialization if profile else None,
            "target_job_role": profile.target_job_role if profile else None,
            "career_goal": profile.career_goal if profile else None,
            "preferred_domain": (pref.preferred_domain if pref else None) or (profile.preferred_domain if profile else None),
            "current_skill_level": (pref.current_skill_level if pref else None) or (profile.skill_level if profile else "Beginner"),
            "recorded_skills_count": len(student_ctx.get("skills") or []),
            "active_goals": [
                {
                    "goal_type": g.goal_type,
                    "target_role": g.target_role,
                    "target_skill": g.target_skill,
                    "target_exam": g.target_exam,
                    "priority": g.priority,
                    "status": g.status,
                }
                for g in goals
                if g.status == "active"
            ],
            "missing_profile_fields": missing_fields,
        }

    def _get_stored_skill_gaps(args: _StoredGapsInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)

        rows = (
            db.query(SkillGap)
            .filter(SkillGap.user_id == user.id)
            .order_by(SkillGap.gap_score.desc(), SkillGap.id.desc())
            .all()
        )
        skill_map = {s.id: s for s in db.query(Skill).all()}
        career_map = {c.id: c.title for c in db.query(Career).all()}

        role_filter = (args.target_role or "").strip().lower()
        skill_filter = (args.skill_name or "").strip().lower()

        gaps_out: list[dict[str, Any]] = []
        for row in rows:
            skill_obj = skill_map.get(row.skill_id)
            skill_name = skill_obj.name if skill_obj else f"Skill#{row.skill_id}"
            career_title = career_map.get(row.career_id) if row.career_id else None
            if role_filter and (not career_title or role_filter not in career_title.lower()):
                continue
            if skill_filter and skill_filter not in skill_name.lower():
                continue
            gaps_out.append(
                {
                    "skill_name": skill_name,
                    "category": skill_obj.category if skill_obj else None,
                    "career_title": career_title,
                    "current_level": row.current_level,
                    "target_level": row.target_level,
                    "gap_score": row.gap_score,
                    "priority": row.priority,
                    "recommendation": row.recommendation,
                }
            )

        return {
            "found": len(gaps_out) > 0,
            "total": len(gaps_out),
            "gaps": gaps_out[:15],
        }

    def _search_skill_resources(args: _SkillResourceSearchInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)

        req_type = (args.resource_type or "").strip().lower() or None
        if req_type == "project":
            return {
                "verified_only": True,
                "total": 0,
                "verified_count": 0,
                "unverified_count": 0,
                "missing_verified_resources": True,
                "resources": [],
                "message": "Project recommendation resources are outside CareerPilot scope.",
            }

        # Inspect both verified and unverified counts in DB accurately
        all_res = list_personalized_resources(
            db,
            user,
            branch=args.branch_code,
            topic=args.skill_name,
            role=args.role_title,
            resource_type=req_type,
            difficulty=args.difficulty,
            verified_only=False,
            search=args.query,
        )
        candidate_items = [
            item
            for item in all_res.get("resources", [])
            if str(item.get("resource_type") or "").lower() != "project"
        ]

        # Re-check strict DB verification status on matched IDs
        ids = [item["id"] for item in candidate_items if item.get("id")]
        strict_map: dict[int, bool] = {}
        status_map: dict[int, str] = {}
        if ids:
            for db_row in db.query(LearningResource).filter(LearningResource.id.in_(ids)).all():
                strict_map[db_row.id] = _is_strictly_verified(db_row)
                status_map[db_row.id] = getattr(db_row, "verification_status", "verified") or "verified"

        verified_items: list[dict[str, Any]] = []
        unverified_items: list[dict[str, Any]] = []
        for item in candidate_items:
            rid = item.get("id")
            strict_verified = strict_map.get(rid, bool(item.get("is_verified")))
            raw_status = status_map.get(rid, item.get("verification_status") or "verified")
            cleaned = {
                "id": rid,
                "title": item.get("title"),
                "description": item.get("description") or "",
                "topic": item.get("topic") or "",
                "provider": item.get("provider") or "Catalog Source",
                "url": item.get("url"),
                "resource_type": item.get("resource_type"),
                "difficulty": item.get("difficulty"),
                "related_branch": item.get("related_branch"),
                "related_role": item.get("related_role"),
                "is_verified": strict_verified,
                "verification_status": "verified" if strict_verified else raw_status.lower(),
                "relevance_score": item.get("relevance_score", 0),
            }
            if strict_verified:
                verified_items.append(cleaned)
            else:
                unverified_items.append(cleaned)

        if args.verified_only:
            returned = verified_items[:10]
        else:
            returned = (verified_items + unverified_items)[:10]

        return {
            "student_branch": all_res.get("student_branch"),
            "verified_only": args.verified_only,
            "total": len(returned),
            "verified_count": len(verified_items),
            "unverified_count": len(unverified_items),
            "missing_verified_resources": len(verified_items) == 0,
            "resources": returned,
        }

    def _get_skill_resource_details(args: _ResourceDetailInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)

        row: LearningResource | None = None
        if args.resource_id is not None:
            row = db.get(LearningResource, args.resource_id)
        elif args.title_or_topic and args.title_or_topic.strip():
            term = args.title_or_topic.strip().lower()
            candidates = db.query(LearningResource).order_by(LearningResource.is_verified.desc(), LearningResource.id.desc()).all()
            row = next(
                (
                    r
                    for r in candidates
                    if (r.resource_type or "").lower() != "project"
                    and (
                        term in (r.title or "").lower()
                        or term in (r.topic or "").lower()
                    )
                ),
                None,
            )

        if row is None or (row.resource_type or "").lower() == "project":
            return {"found": False, "message": "Requested learning resource was not found in the database."}

        skill_name = row.skill.name if row.skill else row.topic
        strict_verified = _is_strictly_verified(row)
        return {
            "found": True,
            "resource": {
                "id": row.id,
                "title": row.title,
                "description": row.description or "",
                "topic": skill_name or "",
                "provider": row.provider or "Catalog Source",
                "url": row.url,
                "resource_type": row.resource_type,
                "difficulty": row.difficulty,
                "estimated_minutes": row.estimated_minutes,
                "related_branch": row.related_branch,
                "related_role": row.related_role,
                "is_verified": strict_verified,
                "verification_status": getattr(row, "verification_status", "verified"),
            },
        }

    def _evaluate_learning_plan_coverage(args: _EvaluatePlanCoverageInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_catalog_seeded(db)

        cleaned_topics = [t.strip() for t in args.planned_topics if t and t.strip()]
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        resolved_role = (args.target_role or (profile.target_job_role if profile else None) or "").strip()

        role_obj: JobRole | None = None
        if resolved_role:
            roles = db.query(JobRole).all()
            lowered = resolved_role.lower()
            role_obj = next((r for r in roles if r.title.lower() == lowered), None) or next(
                (r for r in roles if lowered in r.title.lower() or r.title.lower() in lowered),
                None,
            )

        gap_skills: list[str] = []
        uncovered_gaps: list[str] = []
        if role_obj is not None:
            detail = get_role_detail_personalized(db, user, role_obj.id)
            if detail:
                gap_skills = [
                    r["skill_name"]
                    for r in detail.get("skill_rows", [])
                    if not r.get("is_optional") and r.get("status") != "completed"
                ]
                joined_topics = " | ".join(t.lower() for t in cleaned_topics)
                skill_lower = args.skill_name.strip().lower()
                for g in gap_skills:
                    gl = g.lower()
                    if gl not in joined_topics and gl != skill_lower and skill_lower not in gl:
                        uncovered_gaps.append(g)

        res = list_personalized_resources(
            db,
            user,
            topic=args.skill_name,
            role=resolved_role or None,
            verified_only=True,
        )
        verified_resources = [
            item
            for item in res.get("resources", [])
            if str(item.get("resource_type") or "").lower() != "project"
        ]

        # Estimate realistic duration from level + study hours
        base_hours_map = {"beginner": 18, "intermediate": 26, "advanced": 34}
        total_effort_hours = base_hours_map.get(args.level.lower(), 20)
        weekly_hours = args.hours_per_week or 6
        est_weeks = max(1, (total_effort_hours + weekly_hours - 1) // weekly_hours)

        revision_reasons: list[str] = []
        if len(cleaned_topics) < 3:
            revision_reasons.append("Learning sequence has fewer than 3 structured topics.")
        if not verified_resources:
            revision_reasons.append(f"No verified catalog resources found directly for '{args.skill_name}'.")
        if weekly_hours < 3:
            revision_reasons.append("Available study time (<3 hrs/week) requires extending schedule duration or narrowing weekly scope.")

        return {
            "skill_name": args.skill_name,
            "target_role": role_obj.title if role_obj else (resolved_role or None),
            "topics_count": len(cleaned_topics),
            "covers_minimum_topics": len(cleaned_topics) >= 3,
            "identified_gap_skills": gap_skills[:10],
            "additional_role_gaps_outside_single_skill": uncovered_gaps[:8],
            "verified_resource_count": len(verified_resources),
            "has_verified_resources": len(verified_resources) > 0,
            "weekly_hours": weekly_hours,
            "estimated_total_hours": total_effort_hours,
            "estimated_weeks": est_weeks,
            "schedule_feasible": weekly_hours >= 2,
            "revision_needed": len(revision_reasons) > 0,
            "revision_reasons": revision_reasons,
        }

    return [
        GeminiToolSpec(
            name="get_skill_learning_context",
            description="Retrieve authenticated student's branch, degree, specialization, skill level, and active career goals without PII.",
            input_schema=_StudentContextInput,
            handler=_get_skill_learning_context,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_stored_skill_gaps",
            description="Retrieve saved SQLite SkillGap records for the authenticated student ordered by gap score.",
            input_schema=_StoredGapsInput,
            handler=_get_stored_skill_gaps,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="search_skill_learning_resources",
            description="Search CareerPilot database learning resources for a skill/branch/role with explicit verified-status tracking.",
            input_schema=_SkillResourceSearchInput,
            handler=_search_skill_resources,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_skill_resource_details",
            description="Retrieve detailed metadata and verified URL for a specific database LearningResource.",
            input_schema=_ResourceDetailInput,
            handler=_get_skill_resource_details,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="evaluate_learning_plan_coverage",
            description="Evaluate whether a proposed topic sequence and study schedule cover identified skill gaps and verified resources.",
            input_schema=_EvaluatePlanCoverageInput,
            handler=_evaluate_learning_plan_coverage,
            permission_level="read_only",
            timeout_seconds=None,
        ),
    ]
