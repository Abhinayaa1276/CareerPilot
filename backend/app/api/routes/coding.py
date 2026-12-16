"""FastAPI routes for the built-in Coding Assessment IDE (Student + Admin)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.services.audit_service import record_admin_audit
from app.core.database import get_db
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.coding import (
    CodeSubmission,
    CodingAssessmentAttempt,
    CodingAttemptQuestion,
    CodingQuestion,
    CodingTestCase,
)
from app.models.module2 import AssessmentResult
from app.models.user import User
from app.schemas.coding import (
    AdminBulkImportIn,
    AdminBulkImportOut,
    AdminCodingQuestionIn,
    AdminCodingQuestionOut,
    AdminPublishToggleIn,
    AssessmentStartRequest,
    AttemptConfigOut,
    AttemptDraftSaveIn,
    AttemptFinalSubmitIn,
    AttemptQuestionStateOut,
    AttemptRunCodeIn,
    AttemptSubmitCodeIn,
    AttemptSubmitCodeOut,
    CodingAttemptDetailOut,
    CodingAttemptResultOut,
    CodingAttemptSummaryOut,
    CodingQuestionDetailOut,
    CodingQuestionSummaryOut,
    CodingRunRequest,
    CodingRunResponse,
    CodingSubmissionOut,
    CodingSubmitRequest,
)
from app.services.code_executor import (
    compare_outputs,
    execute_code_in_sandbox,
    get_engine_capabilities,
)
from app.services.coding_assessment_service import (
    DEFAULT_STARTER_CODE,
    ensure_coding_bank_seeded,
    finalize_coding_assessment,
    get_attempt_result,
    get_coding_assessment_config,
    get_owned_attempt,
    parse_starter_code,
    run_attempt_code,
    save_question_draft,
    serialize_attempt_detail,
    serialize_attempt_question,
    serialize_attempt_summary,
    serialize_submission_safe,
    start_coding_assessment,
    submit_attempt_question_code,
)

logger = logging.getLogger("careerpilot.coding")
router = APIRouter()
admin_coding_router = APIRouter()


def _ensure_seeded(db: Session) -> None:
    ensure_coding_bank_seeded(db)


def _slugify(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.strip().lower()).strip("-")
    return base or "coding-question"


def _parse_starter_code(raw: str | None) -> dict[str, str]:
    return parse_starter_code(raw)


def _serialize_question_detail(q: CodingQuestion) -> dict[str, Any]:
    public_cases = [tc for tc in q.test_cases if not tc.is_hidden]
    hidden_count = sum(1 for tc in q.test_cases if tc.is_hidden)
    return {
        "id": q.id,
        "title": q.title,
        "slug": q.slug,
        "difficulty": q.difficulty,
        "category": q.category,
        "marks": q.marks,
        "time_limit_seconds": q.time_limit_seconds,
        "memory_limit_mb": q.memory_limit_mb,
        "attempt_limit": q.attempt_limit,
        "assessment_id": q.assessment_id,
        "is_published": q.is_published,
        "description": q.description,
        "input_format": q.input_format,
        "output_format": q.output_format,
        "constraints": q.constraints,
        "sample_input": q.sample_input,
        "sample_output": q.sample_output,
        "sample_explanation": q.sample_explanation,
        "starter_code": _parse_starter_code(q.starter_code_json),
        "hints": q.hints,
        "sample_test_cases": [
            {
                "id": tc.id,
                "order_index": tc.order_index,
                "input_data": tc.input_data,
                "expected_output": tc.expected_output,
            }
            for tc in public_cases
        ],
        "hidden_test_cases_count": hidden_count,
    }


def _compute_usage_stats(q: CodingQuestion, db: Session | None = None) -> dict[str, Any]:
    attempts_assigned = (
        db.query(CodingAttemptQuestion.id)
        .filter(CodingAttemptQuestion.question_id == q.id)
        .count()
        if db is not None
        else 0
    )
    subs = list(q.submissions or [])
    total_submissions = len(subs)
    passed_submissions = sum(1 for s in subs if s.execution_status == "passed")
    pass_rate = round((passed_submissions / total_submissions) * 100, 1) if total_submissions else 0.0
    avg_score_pct = (
        round(
            sum((s.score / s.max_score) * 100 for s in subs if s.max_score > 0) / total_submissions,
            1,
        )
        if total_submissions
        else 0.0
    )
    return {
        "attempts_assigned": attempts_assigned,
        "total_submissions": total_submissions,
        "passed_submissions": passed_submissions,
        "pass_rate_percent": pass_rate,
        "avg_score_percent": avg_score_pct,
    }


def _serialize_admin_question(q: CodingQuestion, db: Session | None = None) -> dict[str, Any]:
    return {
        "id": q.id,
        "title": q.title,
        "slug": q.slug,
        "description": q.description,
        "input_format": q.input_format,
        "output_format": q.output_format,
        "constraints": q.constraints,
        "sample_input": q.sample_input,
        "sample_output": q.sample_output,
        "sample_explanation": q.sample_explanation,
        "difficulty": q.difficulty,
        "category": q.category,
        "marks": q.marks,
        "time_limit_seconds": q.time_limit_seconds,
        "memory_limit_mb": q.memory_limit_mb,
        "attempt_limit": q.attempt_limit,
        "assessment_id": q.assessment_id,
        "starter_code": _parse_starter_code(q.starter_code_json),
        "hints": q.hints,
        "is_published": q.is_published,
        "test_cases": [
            {
                "id": tc.id,
                "input_data": tc.input_data,
                "expected_output": tc.expected_output,
                "is_sample": tc.is_sample,
                "is_hidden": tc.is_hidden,
                "marks_weight": tc.marks_weight,
                "order_index": tc.order_index,
            }
            for tc in q.test_cases
        ],
        "usage_stats": _compute_usage_stats(q, db),
    }


def _serialize_submission(sub: CodeSubmission) -> dict[str, Any]:
    return serialize_submission_safe(sub)


# --- Student Coding IDE Endpoints ---
@router.get("/engine/status", tags=["Coding IDE"])
def coding_engine_status(_: User = Depends(get_current_user)):
    return get_engine_capabilities()


@router.get("/questions", response_model=list[CodingQuestionSummaryOut], tags=["Coding IDE"])
def list_coding_questions(
    difficulty: str | None = None,
    category: str | None = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_seeded(db)
    query = db.query(CodingQuestion).filter(CodingQuestion.is_published.is_(True))
    if difficulty:
        query = query.filter(CodingQuestion.difficulty == difficulty.strip().lower())
    if category:
        query = query.filter(CodingQuestion.category.ilike(f"%{category.strip()}%"))
    return query.order_by(CodingQuestion.id.asc()).all()


@router.get("/questions/{question_id}", response_model=CodingQuestionDetailOut, tags=["Coding IDE"])
def get_coding_question(
    question_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_seeded(db)
    q = db.get(CodingQuestion, question_id)
    if not q or (not q.is_published and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Coding question not found")
    return _serialize_question_detail(q)


@router.post("/run", response_model=CodingRunResponse, tags=["Coding IDE"])
def run_code(
    data: CodingRunRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_seeded(db)
    q = db.get(CodingQuestion, data.question_id)
    if not q or (not q.is_published and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Coding question not found")

    run_input = data.custom_input if data.use_custom_input else q.sample_input
    run_input = run_input or ""

    try:
        outcome = execute_code_in_sandbox(
            user_id=user.id,
            language=data.language,
            source_code=data.source_code,
            stdin_data=run_input,
            time_limit_seconds=q.time_limit_seconds,
            memory_limit_mb=q.memory_limit_mb,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    logger.info(
        "coding_run user_id=%s question_id=%s language=%s status=%s time_ms=%s",
        user.id,
        q.id,
        data.language,
        outcome.execution_status,
        outcome.execution_time_ms,
    )

    sample_passed: bool | None = None
    expected_sample: str | None = None
    if not data.use_custom_input:
        expected_sample = q.sample_output
        sample_passed = outcome.execution_status == "completed" and compare_outputs(
            outcome.stdout, q.sample_output
        )

    return CodingRunResponse(
        question_id=q.id,
        language=data.language,
        execution_status=outcome.execution_status,
        stdout=outcome.stdout,
        stderr=outcome.stderr,
        compile_output=outcome.compile_output,
        execution_time_ms=outcome.execution_time_ms,
        engine=outcome.engine,
        error_message=outcome.error_message,
        used_input=run_input,
        expected_sample_output=expected_sample,
        sample_passed=sample_passed,
    )


@router.post("/submit", response_model=CodingSubmissionOut, tags=["Coding IDE"])
def submit_solution(
    data: CodingSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_seeded(db)
    q = db.get(CodingQuestion, data.question_id)
    if not q or (not q.is_published and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Coding question not found")

    if data.mode == "assessment":
        existing_attempts = (
            db.query(CodeSubmission)
            .filter(
                CodeSubmission.user_id == user.id,
                CodeSubmission.question_id == q.id,
                CodeSubmission.mode == "assessment",
            )
            .count()
        )
        max_allowed = q.attempt_limit if q.attempt_limit is not None else 1
        if existing_attempts >= max_allowed:
            raise HTTPException(
                status_code=409,
                detail=f"Assessment submission limit ({max_allowed}) already reached for this problem.",
            )

    test_cases = list(q.test_cases)
    if not test_cases:
        raise HTTPException(status_code=400, detail="No test cases configured for this question")

    results_for_storage: list[dict[str, Any]] = []
    passed_count = 0
    total_weight = sum(max(1, tc.marks_weight) for tc in test_cases)
    earned_weight = 0
    total_time_ms = 0
    first_stdout = ""
    first_stderr = ""
    overall_status = "passed"

    for idx, tc in enumerate(test_cases, start=1):
        try:
            outcome = execute_code_in_sandbox(
                user_id=user.id,
                language=data.language,
                source_code=data.source_code,
                stdin_data=tc.input_data,
                time_limit_seconds=q.time_limit_seconds,
                memory_limit_mb=q.memory_limit_mb,
                skip_rate_limit=(idx > 1),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        total_time_ms += outcome.execution_time_ms
        if idx == 1:
            first_stdout = outcome.stdout[:1000]
            first_stderr = (outcome.compile_output or outcome.stderr or outcome.error_message or "")[:1000]

        if outcome.execution_status == "engine_unavailable":
            raise HTTPException(status_code=503, detail=outcome.error_message or "Execution sandbox unavailable.")

        if outcome.execution_status in {"compile_error"}:
            overall_status = "compile_error"
            for rem_idx in range(idx, len(test_cases) + 1):
                rem_tc = test_cases[rem_idx - 1]
                results_for_storage.append(
                    {
                        "case_number": rem_idx,
                        "is_hidden": rem_tc.is_hidden,
                        "passed": False,
                        "execution_status": "compile_error",
                        "execution_time_ms": outcome.execution_time_ms if rem_idx == idx else 0,
                        "input_data": None if rem_tc.is_hidden else rem_tc.input_data,
                        "expected_output": None if rem_tc.is_hidden else rem_tc.expected_output,
                        "actual_output": "",
                        "error": outcome.compile_output or outcome.stderr,
                    }
                )
            break

        case_passed = outcome.execution_status == "completed" and compare_outputs(
            outcome.stdout, tc.expected_output
        )
        if case_passed:
            passed_count += 1
            earned_weight += max(1, tc.marks_weight)
        elif outcome.execution_status in {"timeout", "runtime_error"} and overall_status == "passed":
            overall_status = outcome.execution_status

        results_for_storage.append(
            {
                "case_number": idx,
                "is_hidden": tc.is_hidden,
                "passed": case_passed,
                "execution_status": "passed" if case_passed else (
                    outcome.execution_status if outcome.execution_status != "completed" else "wrong_answer"
                ),
                "execution_time_ms": outcome.execution_time_ms,
                "input_data": None if tc.is_hidden else tc.input_data,
                "expected_output": None if tc.is_hidden else tc.expected_output,
                "actual_output": None if tc.is_hidden else outcome.stdout,
                "error": None if tc.is_hidden else (outcome.stderr or outcome.error_message),
            }
        )

    total_cases = len(test_cases)
    if overall_status == "passed":
        if passed_count == total_cases:
            overall_status = "passed"
        elif passed_count > 0:
            overall_status = "partial"
        else:
            overall_status = "failed"

    max_score = float(q.marks)
    score = round((earned_weight / total_weight) * max_score, 2) if total_weight else 0.0
    now = datetime.now(timezone.utc)

    linked_assessment_id = data.assessment_id or q.assessment_id
    sub = CodeSubmission(
        user_id=user.id,
        question_id=q.id,
        assessment_id=linked_assessment_id,
        mode=data.mode,
        language=data.language,
        source_code=data.source_code,
        passed_test_cases=passed_count,
        total_test_cases=total_cases,
        score=score,
        max_score=max_score,
        execution_status=overall_status,
        execution_time_ms=total_time_ms,
        stdout_preview=first_stdout,
        stderr_preview=first_stderr,
        test_results_json=json.dumps(results_for_storage),
        submitted_at=now,
    )
    db.add(sub)
    db.flush()

    # Record into Daily Assessment history/analytics when submitted in assessment mode
    if data.mode == "assessment":
        assess_obj = db.get(Assessment, linked_assessment_id) if linked_assessment_id else None
        if assess_obj is None:
            assess_obj = Assessment(
                title=f"Coding Assessment — {q.title}",
                description=f"Automated {data.language.upper()} coding evaluation for {q.category}.",
                difficulty=q.difficulty,
            )
            db.add(assess_obj)
            db.flush()
            sub.assessment_id = assess_obj.id

        attempt = AssessmentAttempt(
            user_id=user.id,
            assessment_id=assess_obj.id,
            score=passed_count,
            total_questions=total_cases,
            status="submitted",
            submitted_at=now,
        )
        db.add(attempt)
        db.flush()

        pct = round((score / max_score) * 100, 1) if max_score > 0 else 0.0
        weak_topics = [] if passed_count == total_cases else [q.category]
        db.add(
            AssessmentResult(
                user_id=user.id,
                assessment_id=assess_obj.id,
                attempt_id=attempt.id,
                assessment_category="coding",
                topic=f"{q.title} ({data.language.upper()})",
                score=passed_count,
                total_questions=total_cases,
                percentage=pct,
                time_taken_seconds=data.time_taken_seconds,
                weak_topics_json=json.dumps(weak_topics),
                feedback_summary=(
                    f"Passed {passed_count}/{total_cases} test cases in {data.language.upper()} "
                    f"({score}/{max_score} marks, status: {overall_status})."
                ),
            )
        )

    db.commit()
    db.refresh(sub)
    logger.info(
        "coding_submit user_id=%s question_id=%s mode=%s lang=%s status=%s passed=%s/%s",
        user.id,
        q.id,
        data.mode,
        data.language,
        overall_status,
        passed_count,
        total_cases,
    )
    return _serialize_submission(sub)


@router.get("/submissions", response_model=list[CodingSubmissionOut], tags=["Coding IDE"])
def list_my_submissions(
    question_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(CodeSubmission).filter(CodeSubmission.user_id == user.id)
    if question_id is not None:
        query = query.filter(CodeSubmission.question_id == question_id)
    rows = query.order_by(CodeSubmission.id.desc()).limit(30).all()
    return [_serialize_submission(s) for s in rows]


@router.get("/submissions/{submission_id}", response_model=CodingSubmissionOut, tags=["Coding IDE"])
def get_my_submission(
    submission_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = (
        db.query(CodeSubmission)
        .filter(CodeSubmission.id == submission_id, CodeSubmission.user_id == user.id)
        .first()
    )
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")
    return _serialize_submission(sub)


# --- Dynamic Multi-Question Coding Assessment Endpoints ---
@router.get("/assessment/configuration", response_model=AttemptConfigOut, tags=["Coding IDE"])
def get_coding_assessment_configuration(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_coding_assessment_config(db, user)


@router.post("/assessment/start", response_model=CodingAttemptDetailOut, status_code=201, tags=["Coding IDE"])
def start_multi_question_coding_assessment(
    data: AssessmentStartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return start_coding_assessment(
        db,
        user,
        difficulty=data.difficulty,
        default_language=data.language,
        question_count=data.question_count,
        duration_minutes=data.duration_minutes,
        reuse_policy=data.reuse_policy,
    )


@router.get("/assessment/attempts", response_model=list[CodingAttemptSummaryOut], tags=["Coding IDE"])
def list_my_coding_attempts(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(CodingAssessmentAttempt)
        .filter(CodingAssessmentAttempt.user_id == user.id)
        .order_by(CodingAssessmentAttempt.id.desc())
        .limit(30)
        .all()
    )
    return [serialize_attempt_summary(r) for r in rows]


@router.get("/assessment/{attempt_id}", response_model=CodingAttemptDetailOut, tags=["Coding IDE"])
def get_coding_assessment_attempt(
    attempt_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = get_owned_attempt(db, user, attempt_id, auto_finalize_expired=True)
    return serialize_attempt_detail(attempt)


@router.get("/assessment/{attempt_id}/questions", response_model=list[AttemptQuestionStateOut], tags=["Coding IDE"])
def get_coding_assessment_questions(
    attempt_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = get_owned_attempt(db, user, attempt_id, auto_finalize_expired=True)
    return [serialize_attempt_question(aq) for aq in attempt.attempt_questions]


@router.put(
    "/assessment/{attempt_id}/questions/{question_id}/draft",
    response_model=AttemptQuestionStateOut,
    tags=["Coding IDE"],
)
def autosave_attempt_question_draft(
    attempt_id: int,
    question_id: int,
    data: AttemptDraftSaveIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return save_question_draft(
        db,
        user,
        attempt_id=attempt_id,
        question_id=question_id,
        language=data.language,
        source_code=data.source_code,
        marked_for_review=data.marked_for_review,
    )


@router.post("/assessment/{attempt_id}/run", response_model=CodingRunResponse, tags=["Coding IDE"])
def run_attempt_question_code(
    attempt_id: int,
    data: AttemptRunCodeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_attempt_code(
        db,
        user,
        attempt_id=attempt_id,
        question_id=data.question_id,
        language=data.language,
        source_code=data.source_code,
        use_custom_input=data.use_custom_input,
        custom_input=data.custom_input,
    )


@router.post("/assessment/{attempt_id}/submit-code", response_model=AttemptSubmitCodeOut, tags=["Coding IDE"])
def submit_attempt_question_solution(
    attempt_id: int,
    data: AttemptSubmitCodeIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return submit_attempt_question_code(
        db,
        user,
        attempt_id=attempt_id,
        question_id=data.question_id,
        language=data.language,
        source_code=data.source_code,
    )


@router.post("/assessment/{attempt_id}/final-submit", response_model=CodingAttemptResultOut, tags=["Coding IDE"])
def final_submit_coding_assessment(
    attempt_id: int,
    data: AttemptFinalSubmitIn | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = get_owned_attempt(db, user, attempt_id, auto_finalize_expired=False)
    auto_flag = bool(data.auto_submitted) if data else False
    return finalize_coding_assessment(db, user, attempt, auto_submitted=auto_flag)


@router.get("/assessment/{attempt_id}/result", response_model=CodingAttemptResultOut, tags=["Coding IDE"])
def get_coding_assessment_result(
    attempt_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_attempt_result(db, user, attempt_id)


# --- Admin Coding Question & Test Case CRUD ---
def _create_question_record(
    db: Session,
    *,
    admin_id: int,
    data: AdminCodingQuestionIn,
) -> CodingQuestion:
    base_slug = _slugify(data.title)
    slug = base_slug
    counter = 2
    while db.query(CodingQuestion).filter(CodingQuestion.slug == slug).first():
        slug = f"{base_slug}-{counter}"
        counter += 1

    starter = dict(DEFAULT_STARTER_CODE)
    if data.starter_code:
        for k, v in data.starter_code.items():
            if k in starter and v:
                starter[k] = v

    q = CodingQuestion(
        assessment_id=data.assessment_id,
        created_by=admin_id,
        title=data.title.strip(),
        slug=slug,
        description=data.description.strip(),
        input_format=data.input_format.strip(),
        output_format=data.output_format.strip(),
        constraints=data.constraints.strip(),
        sample_input=data.sample_input,
        sample_output=data.sample_output,
        sample_explanation=data.sample_explanation,
        difficulty=data.difficulty,
        category=data.category.strip(),
        marks=data.marks,
        time_limit_seconds=data.time_limit_seconds,
        memory_limit_mb=data.memory_limit_mb,
        attempt_limit=data.attempt_limit,
        starter_code_json=json.dumps(starter),
        hints=data.hints,
        is_published=data.is_published,
    )
    db.add(q)
    db.flush()

    for idx, tc in enumerate(data.test_cases, start=1):
        db.add(
            CodingTestCase(
                question_id=q.id,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                is_sample=tc.is_sample,
                is_hidden=tc.is_hidden,
                marks_weight=tc.marks_weight,
                order_index=tc.order_index or idx,
            )
        )
    return q


@admin_coding_router.get("/questions", response_model=list[AdminCodingQuestionOut], tags=["Admin Coding IDE"])
def admin_list_coding_questions(
    _: User = Depends(require_permission("assessments:read")),
    db: Session = Depends(get_db),
):
    _ensure_seeded(db)
    rows = db.query(CodingQuestion).order_by(CodingQuestion.id.desc()).all()
    return [_serialize_admin_question(q, db) for q in rows]


@admin_coding_router.post("/questions", response_model=AdminCodingQuestionOut, status_code=201, tags=["Admin Coding IDE"])
def admin_create_coding_question(
    data: AdminCodingQuestionIn,
    admin: User = Depends(require_permission("assessments:write")),
    db: Session = Depends(get_db),
):
    q = _create_question_record(db, admin_id=admin.id, data=data)
    db.flush()
    record_admin_audit(
        db,
        actor=admin,
        action="create_coding_question",
        target_type="coding_question",
        target_id=q.id,
        metadata={"title": q.title, "difficulty": q.difficulty},
    )
    db.commit()
    db.refresh(q)
    return _serialize_admin_question(q, db)


@admin_coding_router.post("/questions/bulk-import", response_model=AdminBulkImportOut, status_code=201, tags=["Admin Coding IDE"])
def admin_bulk_import_coding_questions(
    data: AdminBulkImportIn,
    admin: User = Depends(require_permission("assessments:write")),
    db: Session = Depends(get_db),
):
    existing_titles = {row[0].strip().lower() for row in db.query(CodingQuestion.title).all()}
    created: list[CodingQuestion] = []
    skipped_titles: list[str] = []

    for item in data.questions:
        norm_title = item.title.strip().lower()
        if norm_title in existing_titles:
            skipped_titles.append(item.title.strip())
            continue
        q = _create_question_record(db, admin_id=admin.id, data=item)
        existing_titles.add(norm_title)
        created.append(q)

    if created:
        db.flush()
        record_admin_audit(
            db,
            actor=admin,
            action="bulk_import_coding_questions",
            target_type="coding_question",
            metadata={"created_count": len(created), "skipped_count": len(skipped_titles)},
        )
        db.commit()
        for q in created:
            db.refresh(q)

    return AdminBulkImportOut(
        created_count=len(created),
        skipped_titles=skipped_titles,
        questions=[_serialize_admin_question(q, db) for q in created],
    )


@admin_coding_router.put("/questions/{question_id}", response_model=AdminCodingQuestionOut, tags=["Admin Coding IDE"])
def admin_update_coding_question(
    question_id: int,
    data: AdminCodingQuestionIn,
    actor: User = Depends(require_permission("assessments:write")),
    db: Session = Depends(get_db),
):
    q = db.get(CodingQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Coding question not found")

    q.title = data.title.strip()
    q.description = data.description.strip()
    q.input_format = data.input_format.strip()
    q.output_format = data.output_format.strip()
    q.constraints = data.constraints.strip()
    q.sample_input = data.sample_input
    q.sample_output = data.sample_output
    q.sample_explanation = data.sample_explanation
    q.difficulty = data.difficulty
    q.category = data.category.strip()
    q.marks = data.marks
    q.time_limit_seconds = data.time_limit_seconds
    q.memory_limit_mb = data.memory_limit_mb
    q.attempt_limit = data.attempt_limit
    q.assessment_id = data.assessment_id
    q.hints = data.hints
    q.is_published = data.is_published
    if data.starter_code:
        starter = _parse_starter_code(q.starter_code_json)
        for k, v in data.starter_code.items():
            if k in starter and v:
                starter[k] = v
        q.starter_code_json = json.dumps(starter)

    db.query(CodingTestCase).filter(CodingTestCase.question_id == q.id).delete(synchronize_session=False)
    for idx, tc in enumerate(data.test_cases, start=1):
        db.add(
            CodingTestCase(
                question_id=q.id,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                is_sample=tc.is_sample,
                is_hidden=tc.is_hidden,
                marks_weight=tc.marks_weight,
                order_index=tc.order_index or idx,
            )
        )

    record_admin_audit(
        db,
        actor=actor,
        action="update_coding_question",
        target_type="coding_question",
        target_id=q.id,
        metadata={"title": q.title, "difficulty": q.difficulty, "is_published": q.is_published},
    )
    db.commit()
    db.refresh(q)
    return _serialize_admin_question(q, db)


@admin_coding_router.patch("/questions/{question_id}/publish", response_model=AdminCodingQuestionOut, tags=["Admin Coding IDE"])
def admin_toggle_publish_coding_question(
    question_id: int,
    data: AdminPublishToggleIn,
    actor: User = Depends(require_permission("assessments:write")),
    db: Session = Depends(get_db),
):
    q = db.get(CodingQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Coding question not found")
    q.is_published = data.is_published
    record_admin_audit(
        db,
        actor=actor,
        action="toggle_coding_question_publish",
        target_type="coding_question",
        target_id=q.id,
        metadata={"title": q.title, "is_published": q.is_published},
    )
    db.commit()
    db.refresh(q)
    return _serialize_admin_question(q, db)


@admin_coding_router.delete("/questions/{question_id}", tags=["Admin Coding IDE"])
def admin_delete_coding_question(
    question_id: int,
    actor: User = Depends(require_permission("assessments:write")),
    db: Session = Depends(get_db),
):
    q = db.get(CodingQuestion, question_id)
    if not q:
        raise HTTPException(status_code=404, detail="Coding question not found")
    title = q.title
    db.delete(q)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_coding_question",
        target_type="coding_question",
        target_id=question_id,
        metadata={"title": title},
    )
    db.commit()
    return {"message": "Coding question deleted"}
