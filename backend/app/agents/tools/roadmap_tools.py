"""Personalized learning roadmap inspection, adjustment, and creation tools."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, selectinload

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.specialized.roadmap_agent import (
    run_roadmap_generation_agent,
    serialize_learning_roadmap,
)
from app.agents.student_context import load_student_context
from app.agents.tools._common import assert_same_student, resolve_authenticated_user
from app.models.module2 import LearningRoadmap, RoadmapPhase, StudentProgress
from app.models.skill_gap import SkillGap


class _RoadmapReadInput(BaseModel):
    student_id: int | None = Field(default=None, description="Must match authenticated student")
    roadmap_id: int | None = Field(default=None, ge=1, description="Optional specific roadmap ID owned by student")


class _EvaluateRoadmapCoverageInput(BaseModel):
    roadmap_type: Literal["job_preparation", "skill_development"] = "job_preparation"
    target: str = Field(min_length=1, max_length=160, description="Target job role or skill")
    planned_phases: list[str] = Field(default_factory=list, max_length=12, description="Ordered phase names")
    planned_topics: list[str] = Field(default_factory=list, max_length=40, description="Planned topic titles across phases")
    duration_weeks: int = Field(default=8, ge=1, le=24)
    hours_per_week: int | None = Field(default=None, ge=1, le=70)


class _GenerateRoadmapInput(BaseModel):
    roadmap_type: Literal["job_preparation", "skill_development"] = "job_preparation"
    target: str | None = Field(default=None, max_length=160, description="Target job role or skill name")
    duration_weeks: int = Field(default=8, ge=2, le=16)
    force_new: bool = Field(default=False, description="Set True only to create another roadmap when one for target exists")


def build_roadmap_tools(db: Session) -> list[GeminiToolSpec]:
    """Build student-owned roadmap inspection and controlled roadmap generation tools."""

    def _get_existing_roadmap(args: _RoadmapReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        if args.roadmap_id is not None:
            rm = (
                db.query(LearningRoadmap)
                .options(selectinload(LearningRoadmap.phases).selectinload(RoadmapPhase.tasks))
                .filter(LearningRoadmap.id == args.roadmap_id)
                .first()
            )
            if not rm:
                raise LookupError(f"Learning roadmap id={args.roadmap_id} not found.")
            if rm.user_id != user.id:
                raise PermissionError("Cannot access another student's learning roadmap.")
            return {"found": True, "roadmap": serialize_learning_roadmap(rm)}

        rows = (
            db.query(LearningRoadmap)
            .options(selectinload(LearningRoadmap.phases).selectinload(RoadmapPhase.tasks))
            .filter(LearningRoadmap.user_id == user.id)
            .order_by(LearningRoadmap.id.desc())
            .limit(5)
            .all()
        )
        return {
            "found": bool(rows),
            "count": len(rows),
            "roadmaps": [serialize_learning_roadmap(rm) for rm in rows],
        }

    def _get_roadmap_progress(args: _RoadmapReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        data = _get_existing_roadmap(args, ctx)
        if not data.get("found"):
            return {"found": False, "roadmaps": []}
        rms = [data["roadmap"]] if "roadmap" in data else data["roadmaps"]
        summaries = []
        for rm in rms:
            pending_tasks = []
            for ph in rm.get("phases", []):
                for t in ph.get("tasks", []):
                    if not t.get("completed"):
                        pending_tasks.append({"phase": ph["phase_name"], "title": t["title"], "priority": t["priority"]})
            summaries.append(
                {
                    "id": rm["id"],
                    "title": rm["title"],
                    "target": rm["target_job_or_skill"],
                    "learning_phase": rm["learning_phase"],
                    "completion_status": rm["completion_status"],
                    "completion_percent": rm["completion_percent"],
                    "next_pending_tasks": pending_tasks[:5],
                }
            )
        return {"found": True, "roadmap_progress": summaries}

    def _suggest_adjustments(args: _RoadmapReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        roadmaps = (
            db.query(LearningRoadmap)
            .options(selectinload(LearningRoadmap.phases).selectinload(RoadmapPhase.tasks))
            .filter(LearningRoadmap.user_id == user.id)
            .order_by(LearningRoadmap.id.desc())
            .limit(3)
            .all()
        )
        if not roadmaps:
            return {
                "has_roadmap": False,
                "suggestions": ["Create an initial Job Preparation or Skill Development roadmap aligned to your target career."],
            }
        gaps = (
            db.query(SkillGap)
            .filter(SkillGap.user_id == user.id, SkillGap.gap_score > 0)
            .order_by(SkillGap.gap_score.desc())
            .limit(5)
            .all()
        )
        progress = db.query(StudentProgress).filter(StudentProgress.user_id == user.id).first()
        from app.agents.student_context import safe_json_loads

        weak_topics = safe_json_loads(progress.weak_topics_json, []) if progress else []
        top_gaps = [g.skill.name for g in gaps if g.skill]
        suggestions = []
        if weak_topics:
            suggestions.append(f"Insert extra practice drills targeting recorded weak topics: {', '.join(weak_topics[:3])}.")
        if top_gaps:
            suggestions.append(f"Prioritize high-gap competencies ({', '.join(top_gaps[:3])}) ahead of optional phases.")
        active_rm = serialize_learning_roadmap(roadmaps[0])
        if active_rm["completion_percent"] < 25:
            suggestions.append(f"Focus on completing Phase 1 tasks in '{active_rm['title']}' before expanding scope.")
        if not suggestions:
            suggestions.append(f"Stay on track with '{active_rm['title']}' ({active_rm['completion_percent']}% completed).")
        return {
            "has_roadmap": True,
            "active_roadmap_id": active_rm["id"],
            "active_roadmap_title": active_rm["title"],
            "completion_percent": active_rm["completion_percent"],
            "priority_gaps": top_gaps,
            "weak_topics": weak_topics,
            "suggestions": suggestions,
        }

    def _evaluate_roadmap_coverage(args: _EvaluateRoadmapCoverageInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)

        # Check existing roadmaps for conflicts or duplicates
        existing_rms = (
            db.query(LearningRoadmap)
            .filter(LearningRoadmap.user_id == user.id)
            .order_by(LearningRoadmap.id.desc())
            .all()
        )
        t_low = args.target.strip().lower()
        conflicting_active = [
            {"id": rm.id, "title": rm.title, "roadmap_type": rm.roadmap_type, "completion_status": rm.completion_status}
            for rm in existing_rms
            if rm.roadmap_type == args.roadmap_type
            and rm.target_job_or_skill
            and rm.target_job_or_skill.strip().lower() == t_low
            and rm.completion_status != "completed"
        ]

        # Check uncovered missing skills against JobRoleSkill if job_preparation
        uncovered_gaps: list[str] = []
        identified_gaps: list[str] = []
        joined_plan = " | ".join(
            [p.strip().lower() for p in args.planned_phases if p and p.strip()]
            + [t.strip().lower() for t in args.planned_topics if t and t.strip()]
        )
        if args.roadmap_type == "job_preparation":
            from app.models.module2 import JobRole
            from app.services.recommendation_service import get_role_detail_personalized

            roles = db.query(JobRole).all()
            matched = next((r for r in roles if r.title.lower() == t_low), None) or next(
                (r for r in roles if t_low in r.title.lower() or r.title.lower() in t_low), None
            )
            if matched:
                detail = get_role_detail_personalized(db, user, matched.id)
                if detail:
                    for row in detail.get("skill_rows", []):
                        if not row.get("is_optional") and row.get("status") != "completed":
                            identified_gaps.append(row["skill_name"])
                            if row["skill_name"].lower() not in joined_plan:
                                uncovered_gaps.append(row["skill_name"])

        from app.services.personalization_search_service import list_personalized_resources

        res = list_personalized_resources(
            db,
            user,
            role=args.target if args.roadmap_type == "job_preparation" else None,
            topic=args.target if args.roadmap_type == "skill_development" else None,
            verified_only=True,
        )
        verified_resources = [
            item
            for item in res.get("resources", [])
            if str(item.get("resource_type") or "").lower() != "project"
        ]

        weekly_hours = args.hours_per_week or 8
        min_phases = 5
        cleaned_phases = [p.strip() for p in args.planned_phases if p and p.strip()]
        revision_reasons: list[str] = []
        if len(cleaned_phases) < min_phases:
            revision_reasons.append(f"Planned phases ({len(cleaned_phases)}) below minimum {min_phases} ordered stages.")
        if len(set(p.lower() for p in cleaned_phases)) != len(cleaned_phases):
            revision_reasons.append("Duplicate phase names detected in planned sequence.")
        if uncovered_gaps:
            revision_reasons.append(f"Identified skill gaps not covered by planned topics: {', '.join(uncovered_gaps[:5])}.")
        if args.duration_weeks < 4 and len(cleaned_phases) >= 6:
            revision_reasons.append("Duration under 4 weeks is too compressed for 6+ phases at current pace.")
        if not verified_resources:
            revision_reasons.append(f"No verified learning resources found in catalog for '{args.target}'.")

        return {
            "target": args.target,
            "roadmap_type": args.roadmap_type,
            "phases_count": len(cleaned_phases),
            "topics_count": len([t for t in args.planned_topics if t and t.strip()]),
            "identified_gap_skills": identified_gaps[:12],
            "uncovered_gaps": uncovered_gaps[:10],
            "existing_active_conflicts": conflicting_active,
            "verified_resources_count": len(verified_resources),
            "recommended_weekly_hours": weekly_hours,
            "estimated_total_hours": args.duration_weeks * weekly_hours,
            "coverage_ok": len(revision_reasons) == 0,
            "revision_needed": len(revision_reasons) > 0,
            "revision_reasons": revision_reasons,
        }

    def _generate_roadmap(args: _GenerateRoadmapInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        target_label = (args.target or student_ctx.get("explicit_target_role") or student_ctx.get("target_job_role") or "").strip()

        if not args.force_new and target_label:
            existing = (
                db.query(LearningRoadmap)
                .options(selectinload(LearningRoadmap.phases).selectinload(RoadmapPhase.tasks))
                .filter(
                    LearningRoadmap.user_id == user.id,
                    LearningRoadmap.roadmap_type == args.roadmap_type,
                )
                .order_by(LearningRoadmap.id.desc())
                .all()
            )
            matched = next(
                (rm for rm in existing if (rm.target_job_or_skill or "").strip().lower() == target_label.lower()),
                None,
            )
            if matched:
                ser = serialize_learning_roadmap(matched)
                ser["reused_existing"] = True
                return ser

        created = run_roadmap_generation_agent(
            db,
            user,
            student_ctx,
            roadmap_type=args.roadmap_type,
            target=args.target,
            duration_weeks=args.duration_weeks,
            use_llm=False,
        )
        created["reused_existing"] = False
        return created

    return [
        GeminiToolSpec(
            name="get_existing_roadmap",
            description="Retrieve the authenticated student's saved learning roadmaps, phases, and tasks.",
            input_schema=_RoadmapReadInput,
            handler=_get_existing_roadmap,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_roadmap_progress",
            description="Retrieve completion percentage, active phase, and pending tasks for the student's roadmaps.",
            input_schema=_RoadmapReadInput,
            handler=_get_roadmap_progress,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="suggest_roadmap_adjustments",
            description="Analyze skill gaps and weak assessment topics to recommend non-destructive roadmap adjustments.",
            input_schema=_RoadmapReadInput,
            handler=_suggest_adjustments,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="evaluate_roadmap_coverage",
            description="Validate a candidate phased roadmap against skill gaps, duplicate milestones/conflicts, study timeline, and verified resources.",
            input_schema=_EvaluateRoadmapCoverageInput,
            handler=_evaluate_roadmap_coverage,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="generate_learning_roadmap",
            description="Generate and persist a personalized Job Preparation or Skill Development roadmap (requires student confirmation).",
            input_schema=_GenerateRoadmapInput,
            handler=_generate_roadmap,
            permission_level="student_confirm",
            allowed_roles=("student",),
            timeout_seconds=None,
        ),
    ]
