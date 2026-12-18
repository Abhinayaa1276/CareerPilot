"""Read-only exam catalog, syllabus, subject-topic, and student exam-prep progress tools."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads
from app.agents.tools._common import assert_same_student, resolve_authenticated_user
from app.models.module2 import CareerGoal, ExamCatalog, ExamPrepPlan
from app.models.user import StudentProfile
from app.services.branch_exam_resource_seed import resolve_branch_gate_codes
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.personalization_search_service import get_personalized_exams_overview


class _DiscoverExamsInput(BaseModel):
    branch_code: str | None = Field(
        default=None,
        max_length=20,
        description="Optional engineering branch code e.g. CSE, ECE, EEE, ME, CE, IT, AIML",
    )
    category: str | None = Field(
        default=None,
        max_length=80,
        description="Optional category filter e.g. GATE Papers, Technical Examinations, Placement Preparation, Competitive Exams, Recommended",
    )
    search: str | None = Field(
        default=None,
        max_length=120,
        description="Optional keyword filter matching exam name, code, section, or description",
    )
    recommended_only: bool = Field(
        default=False,
        description="If true, return only exams recommended for the student's academic branch",
    )
    limit: int = Field(default=15, ge=1, le=40)


class _ExamDetailInput(BaseModel):
    exam_id: int | None = Field(default=None, ge=1, description="Numeric ExamCatalog ID")
    exam_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=160,
        description="Exam name or code e.g. GATE, GATE EC, CS, GRE, CAT, Placement",
    )
    branch_code: str | None = Field(
        default=None,
        max_length=20,
        description="Optional branch override when disambiguating generic GATE requests",
    )


class _ExamSubjectTopicsInput(BaseModel):
    exam_id: int | None = Field(default=None, ge=1, description="Numeric ExamCatalog ID")
    exam_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=160,
        description="Exam name or exam code",
    )
    subject: str | None = Field(
        default=None,
        max_length=120,
        description="Optional subject/section filter inside the exam syllabus",
    )


class _ExamPrepProgressInput(BaseModel):
    student_id: int | None = Field(
        default=None,
        description="Must match authenticated student ID or cross-student request is rejected.",
    )
    exam_id: int | None = Field(default=None, ge=1, description="Optional filter for a specific exam ID")
    limit: int = Field(default=10, ge=1, le=25)


def _find_exact_or_matching_exam(
    db: Session,
    *,
    exam_id: int | None,
    exam_name: str | None,
    branch_code: str | None,
    raw_department: str | None,
) -> tuple[ExamCatalog | None, str | None]:
    """Locate an active ExamCatalog record honestly without silent unrelated fallback."""
    ensure_catalog_seeded(db)
    if exam_id is not None:
        row = db.query(ExamCatalog).filter(ExamCatalog.id == exam_id, ExamCatalog.is_active.is_(True)).first()
        if row is not None:
            return row, None
        return None, f"Exam id={exam_id} was not found in the active CareerPilot exam catalog."

    all_exams = (
        db.query(ExamCatalog)
        .filter(ExamCatalog.is_active.is_(True))
        .order_by(ExamCatalog.id.asc())
        .all()
    )
    if exam_name and exam_name.strip():
        lowered = exam_name.strip().lower()
        for ex in all_exams:
            if ex.name.lower() == lowered or (ex.exam_code and ex.exam_code.lower() == lowered):
                return ex, None
        if lowered in {"gate", "gate exam", "gate paper"}:
            eff_branch = branch_code or raw_department
            gate_codes = resolve_branch_gate_codes(eff_branch)
            for code in gate_codes:
                match = next((ex for ex in all_exams if ex.exam_code and ex.exam_code.lower() == code.lower()), None)
                if match is not None:
                    return match, None
        # Handle "GATE EC" / "GATE ME" shorthand queries cleanly
        if lowered.startswith("gate ") and len(lowered) <= 16:
            candidate_code = lowered.replace("gate", "", 1).strip()
            for ex in all_exams:
                if ex.exam_code and ex.exam_code.lower() == candidate_code:
                    return ex, None
        for ex in all_exams:
            if lowered in ex.name.lower():
                return ex, None
        return None, f"Exam '{exam_name.strip()}' was not found in the CareerPilot exam catalog."

    return None, "Either exam_id or exam_name must be supplied to look up a specific exam."


def build_exam_tools(db: Session) -> list[GeminiToolSpec]:
    """Build strictly read-only exam discovery, syllabus, subject-topic, and prep-progress tools."""

    def _discover_exams(args: _DiscoverExamsInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        category_filter = "Recommended" if args.recommended_only else args.category
        overview = get_personalized_exams_overview(
            db,
            user,
            branch=args.branch_code,
            category=category_filter,
            search=args.search,
        )
        exams_out = [
            {
                "id": item["id"],
                "name": item["name"],
                "category": item["category"],
                "exam_code": item.get("exam_code"),
                "is_recommended": item.get("is_recommended", False),
                "branch_relevance": item.get("branch_relevance", 1),
                "relevant_branches": item.get("relevant_branches", []),
                "sections": item.get("sections", []),
                "has_syllabus": bool(item.get("syllabus")),
            }
            for item in overview.get("exams", [])[: args.limit]
        ]
        rec_gate = overview.get("recommended_gate_paper")
        return {
            "student_branch": overview.get("student_branch"),
            "raw_department": overview.get("raw_department"),
            "preferred_gate_codes": overview.get("preferred_gate_codes", []),
            "recommended_gate_paper": (
                {
                    "id": rec_gate["id"],
                    "name": rec_gate["name"],
                    "exam_code": rec_gate.get("exam_code"),
                    "category": rec_gate["category"],
                }
                if rec_gate
                else None
            ),
            "total_matching": len(overview.get("exams", [])),
            "exams": exams_out,
        }

    def _get_exam_details_and_syllabus(args: _ExamDetailInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        from app.agents.specialized.exam_prep_agent import serialize_exam

        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        raw_dept = args.branch_code or (profile.department if profile else None)
        norm_branch = normalize_branch_code(raw_dept)
        preferred_codes = resolve_branch_gate_codes(raw_dept or norm_branch)

        exam, not_found_msg = _find_exact_or_matching_exam(
            db,
            exam_id=args.exam_id,
            exam_name=args.exam_name,
            branch_code=args.branch_code,
            raw_department=raw_dept,
        )
        if exam is None:
            overview = get_personalized_exams_overview(db, user, branch=args.branch_code)
            return {
                "found": False,
                "message": not_found_msg or "Requested exam was not found.",
                "student_branch": norm_branch,
                "suggested_exams": [
                    {"id": e["id"], "name": e["name"], "exam_code": e.get("exam_code")}
                    for e in overview.get("exams", [])[:5]
                ],
            }

        serialized = serialize_exam(
            exam,
            student_branch=norm_branch,
            preferred_gate_codes=preferred_codes,
        )
        syllabus = serialized.get("syllabus") or {}
        sections = serialized.get("sections") or []
        return {
            "found": True,
            "exam": serialized,
            "section_count": len(sections),
            "has_syllabus": bool(syllabus),
            "syllabus_missing": not bool(syllabus),
            "message": (
                "Official detailed syllabus entries are not currently populated for this exam."
                if not syllabus
                else None
            ),
        }

    def _get_exam_subject_topics(args: _ExamSubjectTopicsInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        raw_dept = profile.department if profile else None
        exam, not_found_msg = _find_exact_or_matching_exam(
            db,
            exam_id=args.exam_id,
            exam_name=args.exam_name,
            branch_code=None,
            raw_department=raw_dept,
        )
        if exam is None:
            return {"found": False, "message": not_found_msg or "Exam not found."}

        sections = safe_json_loads(exam.sections_json, [])
        syllabus = safe_json_loads(exam.syllabus_json, {})
        if not syllabus:
            return {
                "found": True,
                "exam_id": exam.id,
                "exam_name": exam.name,
                "has_syllabus": False,
                "sections": sections,
                "topics_by_section": {},
                "message": "Syllabus topics are not available in database records for this exam.",
            }

        if args.subject and args.subject.strip():
            subj = args.subject.strip().lower()
            matched_topics: dict[str, list[str]] = {}
            for sec_name, topic_list in syllabus.items():
                if subj in sec_name.lower() or any(subj in str(t).lower() for t in (topic_list or [])):
                    matched_topics[sec_name] = list(topic_list or [])
            return {
                "found": True,
                "exam_id": exam.id,
                "exam_name": exam.name,
                "subject_filter": args.subject.strip(),
                "matched_sections": list(matched_topics.keys()),
                "topics_by_section": matched_topics,
                "subject_found": bool(matched_topics),
            }

        return {
            "found": True,
            "exam_id": exam.id,
            "exam_name": exam.name,
            "has_syllabus": True,
            "sections": sections,
            "topics_by_section": syllabus,
        }

    def _get_exam_prep_progress(args: _ExamPrepProgressInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)

        query = db.query(ExamPrepPlan).filter(ExamPrepPlan.user_id == user.id)
        if args.exam_id is not None:
            query = query.filter(ExamPrepPlan.exam_id == args.exam_id)
        plans = query.order_by(ExamPrepPlan.id.desc()).limit(args.limit).all()

        exam_goals = (
            db.query(CareerGoal)
            .filter(
                CareerGoal.user_id == user.id,
                CareerGoal.goal_type == "exam_preparation",
                CareerGoal.status == "active",
            )
            .order_by(CareerGoal.id.desc())
            .all()
        )
        planned_sections: list[str] = []
        prior_weak_subjects: list[str] = []
        history_items: list[dict[str, Any]] = []
        for row in plans:
            weak_list = safe_json_loads(row.weak_subjects_json, [])
            plan_items = safe_json_loads(row.plan_json, [])
            secs = [str(p.get("section")) for p in plan_items if isinstance(p, dict) and p.get("section")]
            for s in secs:
                if s not in planned_sections:
                    planned_sections.append(s)
            for w in weak_list:
                if str(w) not in prior_weak_subjects:
                    prior_weak_subjects.append(str(w))
            history_items.append(
                {
                    "exam_id": row.exam_id,
                    "exam_name": row.exam_name,
                    "weak_subjects": weak_list,
                    "sections_covered": secs,
                    "created_at": str(row.created_at) if row.created_at else None,
                }
            )

        return {
            "student_branch": normalize_branch_code((student_ctx.get("academic") or {}).get("department")),
            "skill_level": student_ctx.get("skill_level") or "Beginner",
            "active_exam_goals": [g.target_exam for g in exam_goals if g.target_exam],
            "total_saved_exam_plans": len(history_items),
            "prior_weak_subjects": prior_weak_subjects,
            "previously_planned_sections": planned_sections,
            "recent_plans": history_items,
            "recent_assessment_avg": student_ctx.get("recent_assessment_avg", 0.0),
            "recent_quiz_avg": student_ctx.get("recent_quiz_avg", 0.0),
            "overall_progress_percent": student_ctx.get("overall_progress_percent", 0.0),
        }

    return [
        GeminiToolSpec(
            name="discover_exams",
            description="Search and list active exams (all 30 GATE papers, placement, GRE, CAT, technical exams) prioritized by academic branch.",
            input_schema=_DiscoverExamsInput,
            handler=_discover_exams,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_exam_details_and_syllabus",
            description="Retrieve exact catalog details, sections, syllabus topics, resources, and official notices for a specific exam.",
            input_schema=_ExamDetailInput,
            handler=_get_exam_details_and_syllabus,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_exam_subject_topics",
            description="Inspect syllabus topics for an exam overall or filtered to a specific subject or section.",
            input_schema=_ExamSubjectTopicsInput,
            handler=_get_exam_subject_topics,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_exam_prep_progress",
            description="Retrieve the authenticated student's past exam prep plans, declared weak subjects, active exam goals, and baseline progress.",
            input_schema=_ExamPrepProgressInput,
            handler=_get_exam_prep_progress,
            permission_level="read_only",
            timeout_seconds=None,
        ),
    ]
