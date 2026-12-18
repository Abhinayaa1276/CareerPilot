"""Student progress, skill development history, quiz analytics, and assessment summary tools."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.student_context import load_student_context
from app.agents.tools._common import assert_same_student, resolve_authenticated_user
from app.models.module2 import SkillDevelopmentModule


class _ProgressReadInput(BaseModel):
    student_id: int | None = Field(default=None, description="Must match authenticated student")


def build_progress_tools(db: Session) -> list[GeminiToolSpec]:
    """Build student-isolated progress tracking tools powered by real SQLite metrics."""

    def _get_student_progress(args: _ProgressReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        return run_progress_tracking_agent(db, user, student_ctx, use_llm=False)

    def _get_progress_analytics_overview(args: _ProgressReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        res = run_progress_tracking_agent(db, user, student_ctx, use_llm=False)
        return {
            "summary": {k: v for k, v in res["summary"].items() if k != "user_id"},
            "roadmap_progress": res.get("roadmap_progress", []),
            "delayed_milestones": res.get("delayed_milestones", []),
            "incomplete_activities": res.get("incomplete_activities", {}),
            "performance_trends": res.get("performance_trends", {}),
            "missing_data": res.get("missing_data", []),
            "recommendations": res.get("recommendations", []),
        }

    def _get_skill_dev_history(args: _ProgressReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        rows = (
            db.query(SkillDevelopmentModule)
            .filter(SkillDevelopmentModule.user_id == user.id)
            .order_by(SkillDevelopmentModule.id.desc())
            .limit(30)
            .all()
        )
        completed = sum(1 for r in rows if r.completed)
        return {
            "total_modules": len(rows),
            "completed_modules": completed,
            "modules": [
                {
                    "id": r.id,
                    "skill_name": r.skill_name,
                    "level": r.difficulty_level,
                    "topic_title": r.topic_title,
                    "completed": r.completed,
                }
                for r in rows
            ],
        }

    def _get_quiz_perf(args: _ProgressReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        res = run_progress_tracking_agent(db, user, student_ctx, use_llm=False)
        return {
            "quizzes_completed": res["summary"]["quizzes_completed"],
            "avg_quiz_score": res["summary"]["avg_quiz_score"],
            "quiz_analytics": res["summary"].get("quiz_analytics", {}),
            "recent_quizzes": res.get("recent_quizzes", []),
        }

    def _get_assessment_summary(args: _ProgressReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        res = run_progress_tracking_agent(db, user, student_ctx, use_llm=False)
        return {
            "assessments_completed": res["summary"]["assessments_completed"],
            "avg_assessment_score": res["summary"]["avg_assessment_score"],
            "practical_analytics": res["summary"].get("practical_analytics", {}),
            "recent_assessments": res.get("recent_assessments", []),
        }

    def _calculate_progress(args: _ProgressReadInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        res = run_progress_tracking_agent(db, user, student_ctx, use_llm=False)
        return {
            "summary": {k: v for k, v in res["summary"].items() if k != "user_id"},
            "recommendations": res["recommendations"],
            "roadmap_progress": res.get("roadmap_progress", []),
            "performance_trends": res.get("performance_trends", {}),
            "missing_data": res.get("missing_data", []),
        }

    return [
        GeminiToolSpec(
            name="get_student_progress",
            description="Retrieve comprehensive real-time progress summary, recent assessments, quizzes, and recommendations.",
            input_schema=_ProgressReadInput,
            handler=_get_student_progress,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_progress_analytics_overview",
            description="Retrieve PII-free progress summary, delayed milestones, incomplete activities, trends, and missing data.",
            input_schema=_ProgressReadInput,
            handler=_get_progress_analytics_overview,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_skill_development_history",
            description="Retrieve the student's skill-development modules and completion history.",
            input_schema=_ProgressReadInput,
            handler=_get_skill_dev_history,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_quiz_performance",
            description="Retrieve MCQ Daily Quiz accuracy, subject breakdown, and recent quiz attempts.",
            input_schema=_ProgressReadInput,
            handler=_get_quiz_perf,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_assessment_performance_summary",
            description="Retrieve Practical Assessment scores across numerical, written, and coding formats.",
            input_schema=_ProgressReadInput,
            handler=_get_assessment_summary,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="calculate_learning_progress",
            description="Recompute weighted learning progress metrics from stored CareerPilot database records.",
            input_schema=_ProgressReadInput,
            handler=_calculate_progress,
            permission_level="read_only",
            timeout_seconds=None,
        ),
    ]
