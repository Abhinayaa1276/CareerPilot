"""Verified learning resource discovery tools backed strictly by CareerPilot database records."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.tools._common import resolve_authenticated_user
from app.services.personalization_search_service import (
    get_personalized_exams_overview,
    list_personalized_resources,
)


class _SearchResourcesInput(BaseModel):
    query: str | None = Field(default=None, max_length=120, description="Keyword search across title, topic, description")
    branch_code: str | None = Field(default=None, max_length=20, description="Academic branch code filter")
    topic: str | None = Field(default=None, max_length=120, description="Topic or skill name")
    resource_type: str | None = Field(default=None, max_length=40, description="documentation | video | article | course | project | tool")
    difficulty: str | None = Field(default=None, max_length=30, description="beginner | intermediate | advanced")


class _JobResourcesInput(BaseModel):
    role_title: str = Field(min_length=2, max_length=160, description="Target job role")
    branch_code: str | None = Field(default=None, max_length=20)


class _ExamResourcesInput(BaseModel):
    exam_name: str | None = Field(default=None, max_length=120, description="Exam name e.g. GATE, GRE, CAT, Placement")
    branch_code: str | None = Field(default=None, max_length=20)


class _BranchResourcesInput(BaseModel):
    branch_code: str | None = Field(default=None, max_length=20, description="Academic branch code e.g. CE, EEE, ECE, ME, CSE, IT, AIML")


def build_resource_tools(db: Session) -> list[GeminiToolSpec]:
    """Build verified learning-resource retrieval tools (never invents unverified external URLs)."""

    def _search(args: _SearchResourcesInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        res = list_personalized_resources(
            db,
            user,
            branch=args.branch_code,
            topic=args.topic,
            resource_type=args.resource_type,
            difficulty=args.difficulty,
            verified_only=True,
            search=args.query,
        )
        items = res.get("resources") or res.get("items") or []
        return {
            "verified_only": True,
            "total": len(items),
            "resources": items[:15],
        }

    def _job_resources(args: _JobResourcesInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        res = list_personalized_resources(
            db,
            user,
            branch=args.branch_code,
            role=args.role_title,
            verified_only=True,
        )
        items = res.get("resources") or res.get("items") or []
        return {
            "role_title": args.role_title,
            "total": len(items),
            "resources": items[:15],
        }

    def _exam_resources(args: _ExamResourcesInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        overview = get_personalized_exams_overview(
            db, user, branch=args.branch_code, search=args.exam_name
        )
        res = list_personalized_resources(
            db,
            user,
            branch=args.branch_code,
            exam=args.exam_name,
            verified_only=True,
        )
        return {
            "student_branch": overview.get("student_branch"),
            "recommended_gate_paper": overview.get("recommended_gate_paper"),
            "matching_exams": [
                {
                    "id": e["id"],
                    "name": e["name"],
                    "exam_code": e.get("exam_code"),
                    "sections": e.get("sections", []),
                    "official_notice": e.get("official_notice"),
                }
                for e in overview.get("exams", [])[:5]
            ],
            "resources": (res.get("resources") or res.get("items") or [])[:15],
        }

    def _branch_resources(args: _BranchResourcesInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        res = list_personalized_resources(
            db,
            user,
            branch=args.branch_code,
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
            name="search_learning_resources",
            description="Search verified CareerPilot learning resources by keyword, branch, topic, type, or difficulty.",
            input_schema=_SearchResourcesInput,
            handler=_search,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_job_preparation_resources",
            description="Retrieve verified learning resources aligned to a specific target job role.",
            input_schema=_JobResourcesInput,
            handler=_job_resources,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_exam_preparation_resources",
            description="Retrieve branch-aligned exam metadata (GATE, GRE, CAT, Placement) and verified prep resources.",
            input_schema=_ExamResourcesInput,
            handler=_exam_resources,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_branch_specific_resources",
            description="Retrieve verified learning resources prioritized for the student's academic branch.",
            input_schema=_BranchResourcesInput,
            handler=_branch_resources,
            permission_level="read_only",
            timeout_seconds=None,
        ),
    ]
