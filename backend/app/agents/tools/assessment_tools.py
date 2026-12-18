"""Assessment, branch practical question, daily quiz, and admin question-bank tools."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiExecutionContext, GeminiToolSpec
from app.agents.specialized.daily_assessment_agent import (
    evaluate_assessment_submission as run_evaluate_assessment_submission,
    run_daily_assessment_agent,
)
from app.agents.specialized.daily_quiz_agent import run_daily_quiz_agent
from app.agents.student_context import load_student_context, safe_json_loads
from app.agents.tools._common import (
    assert_admin_permission,
    assert_same_student,
    resolve_authenticated_user,
)
from app.models.assessment import Assessment, AssessmentAnswer, AssessmentAttempt, AssessmentQuestion
from app.models.coding import CodingAssessmentAttempt
from app.models.module2 import AssessmentResult, Quiz, QuizAttempt, QuizQuestion
from app.services.audit_service import record_admin_audit
from app.services.branch_assessment_catalog import (
    get_branch_catalog_with_subjects,
    resolve_assessment_profile,
)
from app.services.branch_question_bank_seed import ensure_branch_question_banks_seeded


class _ScopedAssessmentQuery(BaseModel):
    student_id: int | None = Field(default=None, description="Must match authenticated student")
    attempt_id: int | None = Field(default=None, ge=1, description="Optional specific attempt ID owned by student")
    limit: int = Field(default=10, ge=1, le=25)


class _GeneratePracticalInput(BaseModel):
    branch_code: str | None = Field(default=None, max_length=20)
    subject: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=160)
    job_role: str | None = Field(default=None, max_length=160)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    answer_format: Literal["numerical", "written", "mcq", "short_answer"] | None = None
    question_count: int = Field(default=4, ge=1, le=10)


class _BranchQuestionsInput(BaseModel):
    mode: Literal["practical", "quiz"] = "practical"
    category: Literal["branch", "common"] = "branch"
    branch_code: str | None = Field(default=None, max_length=20)
    subject: str | None = Field(default=None, max_length=120)
    difficulty: str = Field(default="intermediate", max_length=30)
    question_count: int = Field(default=4, ge=1, le=10)


class _AnswerPairInput(BaseModel):
    question_id: int = Field(ge=1)
    answer: str = Field(min_length=1, max_length=8000)


class _EvaluateSubmissionInput(BaseModel):
    assessment_id: int = Field(ge=1)
    answers: list[_AnswerPairInput] = Field(min_length=1, max_length=25)
    time_taken_seconds: int = Field(default=0, ge=0, le=14400)


class _DailyQuizInput(BaseModel):
    category: Literal["branch", "common"] = "branch"
    branch_code: str | None = Field(default=None, max_length=20)
    subject: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=160)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_count: int = Field(default=5, ge=1, le=15)


class _InspectBankInput(BaseModel):
    branch_code: str | None = Field(default=None, max_length=20)
    subject: str | None = Field(default=None, max_length=120)
    difficulty: str | None = Field(default=None, max_length=30)
    category: str | None = Field(default=None, max_length=30)


class _EvaluateCoverageBlueprintInput(BaseModel):
    branch_code: str | None = Field(default=None, max_length=20)
    subject: str = Field(min_length=1, max_length=120)
    topic: str = Field(min_length=1, max_length=160)
    difficulty: str = Field(default="intermediate", max_length=30)
    question_count: int = Field(default=5, ge=1, le=20)
    answer_format: str | None = Field(default=None, max_length=30)


class _AdminQuestionStatusInput(BaseModel):
    question_id: int = Field(ge=1)
    verification_status: Literal["verified", "pending_review", "rejected"] = "verified"
    is_active: bool = True


def _sanitize_practical_payload(pkg: dict[str, Any]) -> dict[str, Any]:
    """Ensure answer keys, expected numeric targets, and rubrics are stripped before returning to model."""
    sanitized_questions = []
    for q in pkg.get("questions", []):
        sanitized_questions.append(
            {
                "id": q.get("id"),
                "assessment_id": q.get("assessment_id"),
                "question": q.get("question"),
                "question_type": q.get("question_type"),
                "answer_format": q.get("answer_format"),
                "difficulty": q.get("difficulty"),
                "branch_code": q.get("branch_code"),
                "subject": q.get("subject"),
                "topic": q.get("topic"),
                "unit": q.get("unit"),
                "min_length": q.get("min_length"),
                "max_length": q.get("max_length"),
                "marks": q.get("marks"),
                "options": q.get("options", []),
            }
        )
    return {
        "assessment_id": pkg.get("id"),
        "title": pkg.get("title"),
        "assessment_mode": pkg.get("assessment_mode"),
        "branch_code": pkg.get("branch_code"),
        "subject": pkg.get("subject"),
        "difficulty": pkg.get("difficulty"),
        "duration_minutes": pkg.get("duration_minutes"),
        "total_marks": pkg.get("total_marks"),
        "programming_required": pkg.get("programming_required"),
        "programming_reason": pkg.get("programming_reason"),
        "profile_incomplete": pkg.get("profile_incomplete"),
        "profile_completion_prompt": pkg.get("profile_completion_prompt"),
        "supported_answer_formats": pkg.get("supported_answer_formats", []),
        "questions": sanitized_questions,
        "recommended_coding_questions": pkg.get("recommended_coding_questions", []),
    }


def _sanitize_quiz_payload(pkg: dict[str, Any]) -> dict[str, Any]:
    return {
        "quiz_id": pkg.get("id"),
        "title": pkg.get("title"),
        "topic": pkg.get("topic"),
        "branch_code": pkg.get("branch_code"),
        "subject": pkg.get("subject"),
        "category": pkg.get("category"),
        "difficulty": pkg.get("difficulty"),
        "duration_minutes": pkg.get("duration_minutes"),
        "questions": [
            {
                "id": q.get("id"),
                "question_format": q.get("question_format"),
                "difficulty": q.get("difficulty"),
                "subject": q.get("subject"),
                "topic": q.get("topic"),
                "marks": q.get("marks"),
                "question_text": q.get("question_text"),
                "options": q.get("options", []),
            }
            for q in pkg.get("questions", [])
        ],
    }


def build_assessment_tools(db: Session) -> list[GeminiToolSpec]:
    """Build strictly isolated practical assessment, daily quiz, and admin bank governance tools."""

    def _get_performance(args: _ScopedAssessmentQuery, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        results = (
            db.query(AssessmentResult)
            .filter(AssessmentResult.user_id == user.id)
            .order_by(AssessmentResult.id.desc())
            .limit(args.limit)
            .all()
        )
        coding_attempts = (
            db.query(CodingAssessmentAttempt)
            .filter(CodingAssessmentAttempt.user_id == user.id)
            .order_by(CodingAssessmentAttempt.id.desc())
            .limit(args.limit)
            .all()
        )
        avg_pct = round(sum(r.percentage for r in results) / len(results), 1) if results else 0.0
        return {
            "total_results": len(results),
            "average_percentage": avg_pct,
            "recent_results": [
                {
                    "id": r.id,
                    "topic": r.topic,
                    "branch_code": r.branch_code,
                    "subject": r.subject,
                    "answer_format": r.answer_format,
                    "score": r.score,
                    "total_questions": r.total_questions,
                    "obtained_marks": r.obtained_marks,
                    "max_marks": r.max_marks,
                    "percentage": r.percentage,
                    "needs_review": r.needs_review,
                    "weak_topics": safe_json_loads(r.weak_topics_json, []),
                }
                for r in results
            ],
            "coding_attempts": [
                {
                    "id": ca.id,
                    "difficulty": ca.difficulty,
                    "language": ca.language,
                    "percentage_score": ca.percentage_score,
                    "status": ca.status,
                }
                for ca in coding_attempts
            ],
        }

    def _get_previous_attempts(args: _ScopedAssessmentQuery, ctx: GeminiExecutionContext) -> dict[str, Any]:
        assert_same_student(ctx, args.student_id)
        user = resolve_authenticated_user(db, ctx)
        if args.attempt_id is not None:
            att = db.get(AssessmentAttempt, args.attempt_id)
            if not att:
                raise LookupError(f"Assessment attempt id={args.attempt_id} not found.")
            if att.user_id != user.id:
                raise PermissionError("Cannot access another student's assessment attempt.")
            return {
                "attempt": {
                    "id": att.id,
                    "assessment_id": att.assessment_id,
                    "score": att.score,
                    "total_questions": att.total_questions,
                    "percentage": round((att.score / att.total_questions) * 100, 1) if att.total_questions else 0.0,
                    "status": att.status,
                    "submitted_at": str(att.submitted_at) if att.submitted_at else None,
                }
            }
        rows = (
            db.query(AssessmentAttempt)
            .filter(AssessmentAttempt.user_id == user.id)
            .order_by(AssessmentAttempt.id.desc())
            .limit(args.limit)
            .all()
        )
        return {
            "attempts": [
                {
                    "id": a.id,
                    "assessment_id": a.assessment_id,
                    "score": a.score,
                    "total_questions": a.total_questions,
                    "percentage": round((a.score / a.total_questions) * 100, 1) if a.total_questions else 0.0,
                    "status": a.status,
                }
                for a in rows
            ]
        }

    def _gen_practical(args: _GeneratePracticalInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        pkg = run_daily_assessment_agent(
            db,
            user,
            student_ctx,
            category="practical",
            topic=args.topic,
            subject=args.subject,
            branch_code=args.branch_code,
            job_role=args.job_role,
            difficulty=args.difficulty,
            answer_format=args.answer_format,
            question_count=args.question_count,
            use_llm=False,
        )
        return _sanitize_practical_payload(pkg)

    def _gen_branch_questions(args: _BranchQuestionsInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        profile_info = resolve_assessment_profile(
            db,
            student_ctx,
            override_branch=args.branch_code,
            override_subject=args.subject,
        )
        branches = get_branch_catalog_with_subjects(db)
        if args.mode == "quiz":
            q_diff = args.difficulty if args.difficulty in {"easy", "medium", "hard"} else "medium"
            pkg = run_daily_quiz_agent(
                db,
                user,
                student_ctx,
                category=args.category,
                branch_code=args.branch_code,
                subject=args.subject,
                difficulty=q_diff,
                question_count=args.question_count,
                use_llm=False,
            )
            out = _sanitize_quiz_payload(pkg)
            out["profile_context"] = profile_info
            return out

        p_diff = args.difficulty if args.difficulty in {"beginner", "intermediate", "advanced"} else "intermediate"
        pkg = run_daily_assessment_agent(
            db,
            user,
            student_ctx,
            category="practical",
            subject=args.subject,
            branch_code=args.branch_code,
            difficulty=p_diff,
            question_count=args.question_count,
            use_llm=False,
        )
        out = _sanitize_practical_payload(pkg)
        out["available_branches"] = [b["code"] for b in branches]
        return out

    def _evaluate_submission(args: _EvaluateSubmissionInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        assessment = db.get(Assessment, args.assessment_id)
        if not assessment or assessment.assessment_mode == "question_bank":
            raise LookupError("Assessment not found or is an internal question bank.")
        return run_evaluate_assessment_submission(
            db,
            user,
            assessment_id=args.assessment_id,
            answers=[{"question_id": a.question_id, "answer": a.answer} for a in args.answers],
            time_taken_seconds=args.time_taken_seconds,
        )

    def _get_daily_quiz(args: _DailyQuizInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        student_ctx = load_student_context(db, user)
        pkg = run_daily_quiz_agent(
            db,
            user,
            student_ctx,
            category=args.category,
            branch_code=args.branch_code,
            subject=args.subject,
            topic=args.topic,
            difficulty=args.difficulty,
            question_count=args.question_count,
            use_llm=False,
        )
        return _sanitize_quiz_payload(pkg)

    def _inspect_practical_bank(args: _InspectBankInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_branch_question_banks_seeded(db)
        student_ctx = load_student_context(db, user)
        profile_info = resolve_assessment_profile(
            db,
            student_ctx,
            override_branch=args.branch_code,
            override_subject=args.subject,
        )
        eff_branch = (args.branch_code or profile_info["effective_branch"]).upper()
        prog_req = bool(profile_info["programming_required"])

        recent_prompts = {
            row[0].strip().lower()
            for row in (
                db.query(AssessmentQuestion.question)
                .join(AssessmentAnswer, AssessmentAnswer.question_id == AssessmentQuestion.id)
                .join(AssessmentAttempt, AssessmentAttempt.id == AssessmentAnswer.attempt_id)
                .filter(AssessmentAttempt.user_id == user.id)
                .order_by(AssessmentAnswer.id.desc())
                .limit(40)
                .all()
            )
            if row[0]
        }

        rows = (
            db.query(AssessmentQuestion)
            .filter(
                AssessmentQuestion.is_bank_item.is_(True),
                AssessmentQuestion.is_active.is_(True),
                AssessmentQuestion.verification_status == "verified",
            )
            .all()
        )
        subjects: dict[str, int] = {}
        topics: list[str] = []
        formats: dict[str, int] = {}
        fresh_matching = 0
        for q in rows:
            if not prog_req and (q.programming_required or (q.answer_format or "").lower() in {"coding", "programming"}):
                continue
            q_branch = (q.branch_code or "").upper()
            if q_branch not in {eff_branch, "COMMON"}:
                continue
            if args.difficulty and (q.difficulty or "").lower() != args.difficulty.strip().lower():
                continue
            if args.subject and q.subject and args.subject.strip().lower() not in q.subject.lower():
                continue
            subj = q.subject or "General"
            subjects[subj] = subjects.get(subj, 0) + 1
            fmt = q.answer_format or q.question_type or "written"
            formats[fmt] = formats.get(fmt, 0) + 1
            if q.topic and q.topic not in topics:
                topics.append(q.topic)
            if q.question.strip().lower() not in recent_prompts:
                fresh_matching += 1

        # Strictly exclude correct_answer, expected_numeric, tolerance, rubric_json, and explanation
        return {
            "effective_branch": eff_branch,
            "programming_required": prog_req,
            "fresh_available_count": fresh_matching,
            "subjects_available": subjects,
            "formats_available": formats,
            "sample_topics": topics[:12],
            "recommended_subjects": profile_info.get("practical_subjects", [])[:8],
        }

    def _evaluate_assessment_coverage(args: _EvaluateCoverageBlueprintInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        bank_info = _inspect_practical_bank(
            _InspectBankInput(
                branch_code=args.branch_code,
                subject=args.subject,
                difficulty=args.difficulty,
            ),
            ctx,
        )
        warnings: list[str] = []
        if bank_info["fresh_available_count"] < args.question_count:
            warnings.append(
                f"Only {bank_info['fresh_available_count']} fresh bank items match '{args.subject}' ({args.difficulty}); "
                "agent may supplement with validated items or broader branch items."
            )
        if not bank_info["programming_required"] and (args.answer_format or "").lower() == "coding":
            warnings.append("Target branch/career does not require programming; coding format excluded.")
        return {
            "subject": args.subject,
            "topic": args.topic,
            "difficulty": args.difficulty,
            "requested_count": args.question_count,
            "fresh_bank_count": bank_info["fresh_available_count"],
            "coverage_adequate": len(warnings) == 0,
            "warnings": warnings,
        }

    def _inspect_quiz_bank(args: _InspectBankInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        user = resolve_authenticated_user(db, ctx)
        ensure_branch_question_banks_seeded(db)
        student_ctx = load_student_context(db, user)
        profile_info = resolve_assessment_profile(
            db,
            student_ctx,
            override_branch=args.branch_code,
            override_subject=args.subject,
        )
        cat = (args.category or "branch").strip().lower()
        eff_branch = "COMMON" if cat == "common" else (args.branch_code or profile_info["effective_branch"]).upper()

        recent_texts = {
            row[0].strip().lower()
            for row in (
                db.query(QuizQuestion.question_text)
                .join(Quiz, Quiz.id == QuizQuestion.quiz_id)
                .filter(Quiz.user_id == user.id, Quiz.quiz_type != "question_bank")
                .order_by(QuizQuestion.id.desc())
                .limit(36)
                .all()
            )
            if row[0]
        }

        rows = (
            db.query(QuizQuestion)
            .filter(
                QuizQuestion.is_bank_item.is_(True),
                QuizQuestion.is_active.is_(True),
                QuizQuestion.verification_status == "verified",
            )
            .all()
        )
        subjects: dict[str, int] = {}
        topics: list[str] = []
        fresh_matching = 0
        for q in rows:
            q_branch = (q.branch_code or "").upper()
            q_cat = (q.category or "branch").lower()
            if cat == "common":
                if q_cat != "common" and q_branch != "COMMON":
                    continue
            elif q_branch != eff_branch and not (eff_branch in {"IT", "AIML"} and q_branch == "CSE"):
                continue
            if args.difficulty and (q.difficulty or "").lower() != args.difficulty.strip().lower():
                continue
            if args.subject and q.subject and args.subject.strip().lower() not in q.subject.lower():
                continue
            subj = q.subject or "General"
            subjects[subj] = subjects.get(subj, 0) + 1
            if q.topic and q.topic not in topics:
                topics.append(q.topic)
            if q.question_text.strip().lower() not in recent_texts:
                fresh_matching += 1

        # Strictly exclude correct_answer, options, and explanation
        return {
            "category": cat,
            "effective_branch": eff_branch,
            "fresh_available_count": fresh_matching,
            "subjects_available": subjects,
            "sample_topics": topics[:12],
            "recommended_subjects": profile_info.get("quiz_subjects", [])[:8],
        }

    def _evaluate_quiz_coverage(args: _EvaluateCoverageBlueprintInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        bank_info = _inspect_quiz_bank(
            _InspectBankInput(
                branch_code=args.branch_code,
                subject=args.subject,
                difficulty=args.difficulty,
                category="common" if (args.branch_code or "").upper() == "COMMON" else "branch",
            ),
            ctx,
        )
        return {
            "subject": args.subject,
            "topic": args.topic,
            "difficulty": args.difficulty,
            "requested_count": args.question_count,
            "fresh_bank_count": bank_info["fresh_available_count"],
            "coverage_adequate": bank_info["fresh_available_count"] >= args.question_count,
            "subjects_available": bank_info["subjects_available"],
        }

    def _admin_manage_bank(args: _AdminQuestionStatusInput, ctx: GeminiExecutionContext) -> dict[str, Any]:
        admin_user = assert_admin_permission(db, ctx, "assessments:write")
        q = db.get(AssessmentQuestion, args.question_id)
        if not q or not q.is_bank_item:
            raise LookupError(f"Practical question bank item id={args.question_id} not found.")
        q.verification_status = args.verification_status
        q.is_active = args.is_active
        record_admin_audit(
            db,
            actor=admin_user,
            action="verify_practical_question_tool",
            target_type="assessment_question",
            target_id=q.id,
            metadata={"verification_status": q.verification_status, "is_active": q.is_active},
        )
        db.commit()
        return {
            "question_id": q.id,
            "verification_status": q.verification_status,
            "is_active": q.is_active,
        }

    return [
        GeminiToolSpec(
            name="get_assessment_performance",
            description="Retrieve the authenticated student's practical and coding assessment scores and weak topics.",
            input_schema=_ScopedAssessmentQuery,
            handler=_get_performance,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_previous_assessment_attempts",
            description="Retrieve the authenticated student's previous assessment attempts (enforces strict student ownership).",
            input_schema=_ScopedAssessmentQuery,
            handler=_get_previous_attempts,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="generate_practical_assessment",
            description="Generate a branch- and career-aware Practical Assessment (numerical, written, and coding IDE when programming is required; answers hidden).",
            input_schema=_GeneratePracticalInput,
            handler=_gen_practical,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="generate_branch_specific_questions",
            description="Generate branch-specific Practical or Daily Quiz questions tailored to the student's department without exposing answer keys.",
            input_schema=_BranchQuestionsInput,
            handler=_gen_branch_questions,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="evaluate_assessment_submission",
            description="Evaluate a student's submitted answers for a generated assessment and record the result.",
            input_schema=_EvaluateSubmissionInput,
            handler=_evaluate_submission,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="get_daily_quiz_questions",
            description="Generate a branch-specific or common aptitude/verbal Daily Quiz (MCQs with hidden correct answers).",
            input_schema=_DailyQuizInput,
            handler=_get_daily_quiz,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="inspect_practical_question_bank",
            description="Inspect verified practical question bank subjects, topics, and fresh unattempted counts without exposing answers or rubrics.",
            input_schema=_InspectBankInput,
            handler=_inspect_practical_bank,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="evaluate_assessment_coverage",
            description="Validate an assessment plan's subject, topic, difficulty, and format against fresh bank availability.",
            input_schema=_EvaluateCoverageBlueprintInput,
            handler=_evaluate_assessment_coverage,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="inspect_quiz_question_bank",
            description="Inspect verified MCQ quiz bank subjects, topics, and unattempted counts without exposing correct answers or explanations.",
            input_schema=_InspectBankInput,
            handler=_inspect_quiz_bank,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="evaluate_quiz_coverage",
            description="Validate a daily quiz blueprint against fresh MCQ bank availability and non-repetition.",
            input_schema=_EvaluateCoverageBlueprintInput,
            handler=_evaluate_quiz_coverage,
            permission_level="read_only",
            timeout_seconds=None,
        ),
        GeminiToolSpec(
            name="admin_manage_question_bank_status",
            description="Admin-only governance tool to verify or activate/deactivate a practical question bank item.",
            input_schema=_AdminQuestionStatusInput,
            handler=_admin_manage_bank,
            permission_level="admin_only",
            allowed_roles=("admin",),
            timeout_seconds=None,
        ),
    ]
