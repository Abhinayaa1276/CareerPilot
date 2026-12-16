"""Service layer for Dynamic Multi-Question Coding Assessments and selection engine."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
import secrets
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.student_context import load_student_context
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.coding import (
    CodeSubmission,
    CodingAssessmentAttempt,
    CodingAttemptQuestion,
    CodingQuestion,
    StudentCodingQuestionHistory,
)
from app.models.module2 import AssessmentResult
from app.models.user import User
from app.services.code_executor import compare_outputs, execute_code_in_sandbox, get_engine_capabilities
from app.services.coding_seed import seed_coding_questions

logger = logging.getLogger("careerpilot.coding_assessment")
_RNG = secrets.SystemRandom()

DEFAULT_STARTER_CODE: dict[str, str] = {
    "python": (
        "import sys\n\n"
        "def solve():\n"
        "    data = sys.stdin.read()\n"
        "    # Write your solution here\n\n"
        "if __name__ == '__main__':\n"
        "    solve()\n"
    ),
    "c": (
        "#include <stdio.h>\n\n"
        "int main(void) {\n"
        "    // Write your solution here\n"
        "    return 0;\n"
        "}\n"
    ),
    "java": (
        "import java.util.*;\n\n"
        "public class Main {\n"
        "    public static void main(String[] args) {\n"
        "        Scanner sc = new Scanner(System.in);\n"
        "        // Write your solution here\n"
        "    }\n"
        "}\n"
    ),
}

QUESTION_COUNT_OPTIONS = [5, 10, 15]

DURATION_MATRIX: dict[str, dict[int, int]] = {
    "easy": {5: 25, 10: 50, 15: 75},
    "medium": {5: 35, 10: 70, 15: 105},
    "hard": {5: 50, 10: 100, 15: 150},
}


def ensure_coding_bank_seeded(db: Session) -> None:
    if db.query(CodingQuestion.id).first() is None:
        seed_coding_questions(db)


def parse_starter_code(raw: str | None) -> dict[str, str]:
    if not raw:
        return dict(DEFAULT_STARTER_CODE)
    try:
        parsed = json.loads(raw)
        merged = dict(DEFAULT_STARTER_CODE)
        for lang in ("c", "python", "java"):
            if isinstance(parsed.get(lang), str) and parsed[lang].strip():
                merged[lang] = parsed[lang]
        return merged
    except (TypeError, ValueError):
        return dict(DEFAULT_STARTER_CODE)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_duration_minutes(difficulty: str, question_count: int) -> int:
    diff = difficulty.strip().lower()
    matrix = DURATION_MATRIX.get(diff, DURATION_MATRIX["easy"])
    if question_count in matrix:
        return matrix[question_count]
    per_q = {"easy": 5, "medium": 7, "hard": 10}.get(diff, 6)
    return question_count * per_q


def serialize_submission_safe(sub: CodeSubmission) -> dict[str, Any]:
    try:
        raw_results = json.loads(sub.test_results_json) if sub.test_results_json else []
    except (TypeError, ValueError):
        raw_results = []

    safe_results = []
    for item in raw_results:
        is_hidden = bool(item.get("is_hidden", True))
        safe_results.append(
            {
                "case_number": int(item.get("case_number", 1)),
                "is_hidden": is_hidden,
                "passed": bool(item.get("passed", False)),
                "execution_status": str(item.get("execution_status", "unknown")),
                "execution_time_ms": int(item.get("execution_time_ms", 0)),
                "input_data": None if is_hidden else item.get("input_data"),
                "expected_output": None if is_hidden else item.get("expected_output"),
                "actual_output": None if is_hidden else item.get("actual_output"),
                "error": None if is_hidden else item.get("error"),
            }
        )

    return {
        "id": sub.id,
        "user_id": sub.user_id,
        "question_id": sub.question_id,
        "question_title": sub.question.title if sub.question else f"Question #{sub.question_id}",
        "assessment_id": sub.assessment_id,
        "mode": sub.mode,
        "language": sub.language,
        "source_code": sub.source_code,
        "passed_test_cases": sub.passed_test_cases,
        "total_test_cases": sub.total_test_cases,
        "score": sub.score,
        "max_score": sub.max_score,
        "execution_status": sub.execution_status,
        "execution_time_ms": sub.execution_time_ms,
        "stdout_preview": sub.stdout_preview,
        "stderr_preview": sub.stderr_preview,
        "test_results": safe_results,
        "submitted_at": sub.submitted_at,
    }


def _parse_code_drafts(raw: str | None, starter_map: dict[str, str]) -> dict[str, str]:
    merged = dict(starter_map)
    if not raw:
        return merged
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            for lang in ("c", "python", "java"):
                if isinstance(parsed.get(lang), str):
                    merged[lang] = parsed[lang]
    except (TypeError, ValueError):
        pass
    return merged


def serialize_attempt_question(aq: CodingAttemptQuestion) -> dict[str, Any]:
    q = aq.question
    starter_map = parse_starter_code(q.starter_code_json)
    drafts = _parse_code_drafts(aq.code_drafts_json, starter_map)
    public_cases = [tc for tc in q.test_cases if not tc.is_hidden]
    hidden_count = sum(1 for tc in q.test_cases if tc.is_hidden)
    return {
        "attempt_question_id": aq.id,
        "order_index": aq.order_index,
        "question_id": q.id,
        "title": q.title,
        "difficulty": q.difficulty,
        "category": q.category,
        "marks": q.marks,
        "time_limit_seconds": q.time_limit_seconds,
        "memory_limit_mb": q.memory_limit_mb,
        "description": q.description,
        "input_format": q.input_format,
        "output_format": q.output_format,
        "constraints": q.constraints,
        "sample_input": q.sample_input,
        "sample_output": q.sample_output,
        "sample_explanation": q.sample_explanation,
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
        "starter_code": starter_map,
        "active_language": aq.active_language,
        "code_drafts": drafts,
        "marked_for_review": aq.marked_for_review,
        "is_answered": aq.is_answered,
        "best_score": aq.best_score,
        "max_score": aq.max_score,
        "passed_test_cases": aq.passed_test_cases,
        "total_test_cases": aq.total_test_cases,
        "execution_status": aq.execution_status,
        "latest_submission": (
            serialize_submission_safe(aq.latest_submission) if aq.latest_submission else None
        ),
    }


def serialize_attempt_summary(attempt: CodingAssessmentAttempt) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    expires = _ensure_utc(attempt.expires_at)
    remaining = max(0, int((expires - now).total_seconds())) if attempt.status == "in_progress" else 0
    answered_count = sum(1 for aq in attempt.attempt_questions if aq.is_answered)
    return {
        "id": attempt.id,
        "title": attempt.title,
        "difficulty": attempt.difficulty,
        "default_language": attempt.default_language,
        "question_count": attempt.question_count,
        "duration_minutes": attempt.duration_minutes,
        "reuse_policy": attempt.reuse_policy,
        "status": attempt.status,
        "started_at": attempt.started_at,
        "expires_at": attempt.expires_at,
        "submitted_at": attempt.submitted_at,
        "remaining_seconds": remaining,
        "time_taken_seconds": attempt.time_taken_seconds,
        "total_marks": attempt.total_marks,
        "obtained_marks": attempt.obtained_marks,
        "percentage": attempt.percentage,
        "solved_count": attempt.solved_count,
        "partial_count": attempt.partial_count,
        "unsolved_count": attempt.unsolved_count,
        "passed_test_cases": attempt.passed_test_cases,
        "total_test_cases": attempt.total_test_cases,
        "answered_count": answered_count,
    }


def serialize_attempt_detail(attempt: CodingAssessmentAttempt) -> dict[str, Any]:
    base = serialize_attempt_summary(attempt)
    base["questions"] = [serialize_attempt_question(aq) for aq in attempt.attempt_questions]
    return base


def _select_dynamic_questions(
    db: Session,
    *,
    user_id: int,
    difficulty: str,
    question_count: int,
    reuse_policy: str,
) -> list[CodingQuestion]:
    """Select unique, non-repeating questions matching difficulty using student history."""
    eligible = (
        db.query(CodingQuestion)
        .filter(
            CodingQuestion.is_published.is_(True),
            CodingQuestion.difficulty == difficulty,
        )
        .order_by(CodingQuestion.id.asc())
        .all()
    )
    if len(eligible) < question_count:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Insufficient published '{difficulty}' coding questions in the bank "
                f"(available: {len(eligible)}, requested: {question_count}). "
                "Please choose a smaller question count or ask an administrator to publish more questions."
            ),
        )

    history_rows = (
        db.query(StudentCodingQuestionHistory)
        .filter(
            StudentCodingQuestionHistory.user_id == user_id,
            StudentCodingQuestionHistory.difficulty == difficulty,
        )
        .all()
    )
    history_map = {h.question_id: h for h in history_rows}

    last_attempt = (
        db.query(CodingAssessmentAttempt)
        .filter(
            CodingAssessmentAttempt.user_id == user_id,
            CodingAssessmentAttempt.difficulty == difficulty,
        )
        .order_by(CodingAssessmentAttempt.id.desc())
        .first()
    )
    previous_qids = (
        {aq.question_id for aq in last_attempt.attempt_questions} if last_attempt else set()
    )

    unseen: list[CodingQuestion] = []
    non_consecutive_seen: list[CodingQuestion] = []
    consecutive_prev: list[CodingQuestion] = []

    for q in eligible:
        if q.id not in history_map:
            unseen.append(q)
        elif q.id not in previous_qids:
            non_consecutive_seen.append(q)
        else:
            consecutive_prev.append(q)

    _RNG.shuffle(unseen)

    # Sort older non-consecutive questions by least attempts & oldest timestamp, shuffling within ties
    if non_consecutive_seen:
        non_consecutive_seen.sort(
            key=lambda q: (
                history_map[q.id].attempt_count,
                _ensure_utc(history_map[q.id].last_attempted_at),
                _RNG.random(),
            )
        )
    if consecutive_prev:
        _RNG.shuffle(consecutive_prev)

    if reuse_policy == "strict_unseen" and len(unseen) < question_count:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Strict no-repeat policy enabled: only {len(unseen)} unseen '{difficulty}' "
                f"questions remain in your history out of {question_count} requested. "
                "Switch reuse policy or ask an admin to expand the bank."
            ),
        )

    if reuse_policy == "avoid_consecutive" and (len(unseen) + len(non_consecutive_seen)) < question_count:
        non_consec_avail = len(unseen) + len(non_consecutive_seen)
        raise HTTPException(
            status_code=409,
            detail=(
                f"Cannot assemble {question_count} '{difficulty}' questions without repeating questions "
                f"from your immediately preceding attempt (non-consecutive available: {non_consec_avail})."
            ),
        )

    selected: list[CodingQuestion] = []
    seen_ids: set[int] = set()
    for pool in (unseen, non_consecutive_seen, consecutive_prev):
        for q in pool:
            if q.id in seen_ids:
                continue
            selected.append(q)
            seen_ids.add(q.id)
            if len(selected) == question_count:
                break
        if len(selected) == question_count:
            break

    if len(selected) != question_count:
        raise HTTPException(
            status_code=409,
            detail=f"Unable to select {question_count} unique '{difficulty}' questions.",
        )

    # Shuffle final presentation order cleanly so unseen/older pools mix naturally
    _RNG.shuffle(selected)
    return selected


def get_coding_assessment_config(db: Session, user: User) -> dict[str, Any]:
    ensure_coding_bank_seeded(db)

    published = db.query(CodingQuestion).filter(CodingQuestion.is_published.is_(True)).all()
    available_counts = {"easy": 0, "medium": 0, "hard": 0}
    topics_by_difficulty: dict[str, set[str]] = {"easy": set(), "medium": set(), "hard": set()}
    published_ids_by_diff: dict[str, set[int]] = {"easy": set(), "medium": set(), "hard": set()}

    for q in published:
        diff = (q.difficulty or "easy").lower()
        if diff in available_counts:
            available_counts[diff] += 1
            topics_by_difficulty[diff].add(q.category)
            published_ids_by_diff[diff].add(q.id)

    seen_rows = (
        db.query(StudentCodingQuestionHistory)
        .filter(StudentCodingQuestionHistory.user_id == user.id)
        .all()
    )
    seen_ids_by_diff: dict[str, set[int]] = {"easy": set(), "medium": set(), "hard": set()}
    for row in seen_rows:
        if row.difficulty in seen_ids_by_diff:
            seen_ids_by_diff[row.difficulty].add(row.question_id)

    unseen_counts = {
        diff: len(published_ids_by_diff[diff] - seen_ids_by_diff[diff])
        for diff in ("easy", "medium", "hard")
    }

    # Check active attempt and auto-finalize if already expired
    active_row = (
        db.query(CodingAssessmentAttempt)
        .filter(
            CodingAssessmentAttempt.user_id == user.id,
            CodingAssessmentAttempt.status == "in_progress",
        )
        .order_by(CodingAssessmentAttempt.id.desc())
        .first()
    )
    if active_row and datetime.now(timezone.utc) >= _ensure_utc(active_row.expires_at):
        finalize_coding_assessment(db, user, active_row, auto_submitted=True)
        active_row = None

    recent_rows = (
        db.query(CodingAssessmentAttempt)
        .filter(CodingAssessmentAttempt.user_id == user.id)
        .order_by(CodingAssessmentAttempt.id.desc())
        .limit(10)
        .all()
    )

    return {
        "difficulties": [
            {
                "id": "easy",
                "label": "Easy",
                "description": "Basic I/O, conditionals, loops, number problems, arrays, strings & simple math.",
                "available_questions": available_counts["easy"],
                "unseen_questions": unseen_counts["easy"],
            },
            {
                "id": "medium",
                "label": "Medium",
                "description": "Array/string manipulation, searching, sorting, hash maps, recursion & stacks.",
                "available_questions": available_counts["medium"],
                "unseen_questions": unseen_counts["medium"],
            },
            {
                "id": "hard",
                "label": "Hard",
                "description": "Dynamic programming, graphs, trees/BST, backtracking, greedy & advanced structures.",
                "available_questions": available_counts["hard"],
                "unseen_questions": unseen_counts["hard"],
            },
        ],
        "languages": [
            {"id": "python", "label": "Python 3", "badge": "PY"},
            {"id": "c", "label": "C (C11)", "badge": "C"},
            {"id": "java", "label": "Java (JDK)", "badge": "JAVA"},
        ],
        "question_count_options": QUESTION_COUNT_OPTIONS,
        "duration_matrix": DURATION_MATRIX,
        "reuse_policies": [
            {
                "id": "prefer_unseen",
                "label": "Smart Non-Repeating (Recommended)",
                "description": "Prioritizes unseen questions and avoids consecutive repeats; falls back to oldest solved questions only if bank is exhausted.",
            },
            {
                "id": "avoid_consecutive",
                "label": "Strict No Consecutive Repeats",
                "description": "Never repeats any question from your immediately previous attempt at this difficulty.",
            },
            {
                "id": "strict_unseen",
                "label": "Strict Unseen Only",
                "description": "Only allows questions you have never attempted before; notifies cleanly if unseen pool is exhausted.",
            },
        ],
        "available_counts": available_counts,
        "unseen_counts": unseen_counts,
        "topics_by_difficulty": {k: sorted(v) for k, v in topics_by_difficulty.items()},
        "engine_capabilities": get_engine_capabilities(),
        "active_attempt": serialize_attempt_summary(active_row) if active_row else None,
        "recent_attempts": [serialize_attempt_summary(r) for r in recent_rows],
    }


def start_coding_assessment(
    db: Session,
    user: User,
    *,
    difficulty: str,
    default_language: str,
    question_count: int,
    duration_minutes: int | None,
    reuse_policy: str,
) -> dict[str, Any]:
    ensure_coding_bank_seeded(db)

    diff = difficulty.strip().lower()
    lang = default_language.strip().lower()
    resolved_duration = duration_minutes or compute_duration_minutes(diff, question_count)

    selected = _select_dynamic_questions(
        db,
        user_id=user.id,
        difficulty=diff,
        question_count=question_count,
        reuse_policy=reuse_policy,
    )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=resolved_duration)
    total_marks = float(sum(q.marks for q in selected))
    total_cases = sum(len(q.test_cases) for q in selected)

    attempt = CodingAssessmentAttempt(
        user_id=user.id,
        title=f"Coding Assessment — {diff.title()} ({question_count} Questions)",
        difficulty=diff,
        default_language=lang,
        question_count=question_count,
        duration_minutes=resolved_duration,
        reuse_policy=reuse_policy,
        status="in_progress",
        started_at=now,
        expires_at=expires_at,
        time_taken_seconds=0,
        total_marks=total_marks,
        obtained_marks=0.0,
        percentage=0.0,
        solved_count=0,
        partial_count=0,
        unsolved_count=question_count,
        passed_test_cases=0,
        total_test_cases=total_cases,
    )
    db.add(attempt)
    db.flush()

    existing_history = {
        h.question_id: h
        for h in db.query(StudentCodingQuestionHistory)
        .filter(
            StudentCodingQuestionHistory.user_id == user.id,
            StudentCodingQuestionHistory.question_id.in_([q.id for q in selected]),
        )
        .all()
    }

    for idx, q in enumerate(selected, start=1):
        starters = parse_starter_code(q.starter_code_json)
        db.add(
            CodingAttemptQuestion(
                attempt_id=attempt.id,
                question_id=q.id,
                order_index=idx,
                active_language=lang,
                code_drafts_json=json.dumps(starters),
                marked_for_review=False,
                is_answered=False,
                best_score=0.0,
                max_score=float(q.marks),
                passed_test_cases=0,
                total_test_cases=len(q.test_cases),
                execution_status="unattempted",
            )
        )
        hist = existing_history.get(q.id)
        if hist is None:
            db.add(
                StudentCodingQuestionHistory(
                    user_id=user.id,
                    question_id=q.id,
                    difficulty=diff,
                    attempt_count=1,
                    last_attempt_id=attempt.id,
                    last_attempted_at=now,
                    best_score=0.0,
                )
            )
        else:
            hist.attempt_count += 1
            hist.last_attempt_id = attempt.id
            hist.last_attempted_at = now

    db.commit()
    db.refresh(attempt)
    logger.info(
        "coding_assessment_started attempt_id=%s user_id=%s diff=%s count=%s lang=%s qids=%s",
        attempt.id,
        user.id,
        diff,
        question_count,
        lang,
        [q.id for q in selected],
    )
    return serialize_attempt_detail(attempt)


def get_owned_attempt(
    db: Session,
    user: User,
    attempt_id: int,
    *,
    auto_finalize_expired: bool = True,
) -> CodingAssessmentAttempt:
    attempt = (
        db.query(CodingAssessmentAttempt)
        .filter(
            CodingAssessmentAttempt.id == attempt_id,
            CodingAssessmentAttempt.user_id == user.id,
        )
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Coding assessment attempt not found")

    if (
        auto_finalize_expired
        and attempt.status == "in_progress"
        and datetime.now(timezone.utc) >= _ensure_utc(attempt.expires_at)
    ):
        finalize_coding_assessment(db, user, attempt, auto_submitted=True)
        db.refresh(attempt)

    return attempt


def save_question_draft(
    db: Session,
    user: User,
    *,
    attempt_id: int,
    question_id: int,
    language: str,
    source_code: str,
    marked_for_review: bool | None = None,
) -> dict[str, Any]:
    attempt = get_owned_attempt(db, user, attempt_id)
    if attempt.status != "in_progress":
        raise HTTPException(status_code=409, detail="This assessment attempt has already been submitted.")

    aq = (
        db.query(CodingAttemptQuestion)
        .filter(
            CodingAttemptQuestion.attempt_id == attempt.id,
            CodingAttemptQuestion.question_id == question_id,
        )
        .first()
    )
    if not aq:
        raise HTTPException(status_code=404, detail="Question does not belong to this attempt")

    starter_map = parse_starter_code(aq.question.starter_code_json)
    drafts = _parse_code_drafts(aq.code_drafts_json, starter_map)
    drafts[language] = source_code
    aq.active_language = language
    aq.code_drafts_json = json.dumps(drafts)
    if marked_for_review is not None:
        aq.marked_for_review = marked_for_review

    db.commit()
    db.refresh(aq)
    return serialize_attempt_question(aq)


def run_attempt_code(
    db: Session,
    user: User,
    *,
    attempt_id: int,
    question_id: int,
    language: str,
    source_code: str,
    use_custom_input: bool,
    custom_input: str | None,
) -> dict[str, Any]:
    attempt = get_owned_attempt(db, user, attempt_id)
    if attempt.status != "in_progress":
        raise HTTPException(status_code=409, detail="Assessment time has expired or attempt is already submitted.")

    aq = (
        db.query(CodingAttemptQuestion)
        .filter(
            CodingAttemptQuestion.attempt_id == attempt.id,
            CodingAttemptQuestion.question_id == question_id,
        )
        .first()
    )
    if not aq:
        raise HTTPException(status_code=404, detail="Question does not belong to this attempt")

    q = aq.question
    starter_map = parse_starter_code(q.starter_code_json)
    drafts = _parse_code_drafts(aq.code_drafts_json, starter_map)
    drafts[language] = source_code
    aq.active_language = language
    aq.code_drafts_json = json.dumps(drafts)
    db.commit()

    run_input = (custom_input or "") if use_custom_input else (q.sample_input or "")
    try:
        outcome = execute_code_in_sandbox(
            user_id=user.id,
            language=language,
            source_code=source_code,
            stdin_data=run_input,
            time_limit_seconds=q.time_limit_seconds,
            memory_limit_mb=q.memory_limit_mb,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    sample_passed: bool | None = None
    expected_sample: str | None = None
    if not use_custom_input:
        expected_sample = q.sample_output
        sample_passed = outcome.execution_status == "completed" and compare_outputs(
            outcome.stdout, q.sample_output
        )

    return {
        "question_id": q.id,
        "language": language,
        "execution_status": outcome.execution_status,
        "stdout": outcome.stdout,
        "stderr": outcome.stderr,
        "compile_output": outcome.compile_output,
        "execution_time_ms": outcome.execution_time_ms,
        "engine": outcome.engine,
        "error_message": outcome.error_message,
        "used_input": run_input,
        "expected_sample_output": expected_sample,
        "sample_passed": sample_passed,
    }


def submit_attempt_question_code(
    db: Session,
    user: User,
    *,
    attempt_id: int,
    question_id: int,
    language: str,
    source_code: str,
) -> dict[str, Any]:
    attempt = get_owned_attempt(db, user, attempt_id)
    if attempt.status != "in_progress":
        raise HTTPException(status_code=409, detail="Assessment attempt is already finalized.")

    aq = (
        db.query(CodingAttemptQuestion)
        .filter(
            CodingAttemptQuestion.attempt_id == attempt.id,
            CodingAttemptQuestion.question_id == question_id,
        )
        .first()
    )
    if not aq:
        raise HTTPException(status_code=404, detail="Question does not belong to this attempt")

    q = aq.question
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
                language=language,
                source_code=source_code,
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

        if outcome.execution_status == "compile_error":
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

    sub = CodeSubmission(
        user_id=user.id,
        question_id=q.id,
        coding_attempt_id=attempt.id,
        mode="assessment",
        language=language,
        source_code=source_code,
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

    starter_map = parse_starter_code(q.starter_code_json)
    drafts = _parse_code_drafts(aq.code_drafts_json, starter_map)
    drafts[language] = source_code

    aq.active_language = language
    aq.code_drafts_json = json.dumps(drafts)
    aq.is_answered = True
    aq.latest_submission_id = sub.id
    if score >= aq.best_score:
        aq.best_score = score
        aq.passed_test_cases = passed_count
        aq.total_test_cases = total_cases
        aq.execution_status = overall_status

    hist = (
        db.query(StudentCodingQuestionHistory)
        .filter(
            StudentCodingQuestionHistory.user_id == user.id,
            StudentCodingQuestionHistory.question_id == q.id,
        )
        .first()
    )
    if hist and score > hist.best_score:
        hist.best_score = score

    db.commit()
    db.refresh(sub)
    db.refresh(aq)

    return {
        "submission": serialize_submission_safe(sub),
        "attempt_question": serialize_attempt_question(aq),
    }


def _build_result_payload(attempt: CodingAssessmentAttempt, progress_updated: bool = True) -> dict[str, Any]:
    question_results: list[dict[str, Any]] = []
    topic_buckets: dict[str, dict[str, Any]] = {}

    for aq in attempt.attempt_questions:
        q = aq.question
        max_s = aq.max_score or float(q.marks)
        obt_s = aq.best_score
        pct = round((obt_s / max_s) * 100, 1) if max_s > 0 else 0.0
        if obt_s >= max_s and max_s > 0:
            label = "solved"
        elif obt_s > 0:
            label = "partial"
        else:
            label = "unsolved"

        question_results.append(
            {
                "order_index": aq.order_index,
                "question_id": q.id,
                "title": q.title,
                "topic": q.category,
                "difficulty": q.difficulty,
                "language": aq.active_language,
                "execution_status": aq.execution_status,
                "passed_test_cases": aq.passed_test_cases,
                "total_test_cases": aq.total_test_cases,
                "obtained_marks": obt_s,
                "max_score": max_s,
                "percentage": pct,
                "status_label": label,
            }
        )

        bucket = topic_buckets.setdefault(
            q.category,
            {
                "topic": q.category,
                "questions_count": 0,
                "solved_count": 0,
                "obtained_marks": 0.0,
                "total_marks": 0.0,
            },
        )
        bucket["questions_count"] += 1
        if label == "solved":
            bucket["solved_count"] += 1
        bucket["obtained_marks"] += obt_s
        bucket["total_marks"] += max_s

    topic_performance: list[dict[str, Any]] = []
    strong_topics: list[str] = []
    weak_topics: list[str] = []

    for topic_name, b in sorted(topic_buckets.items()):
        tpct = round((b["obtained_marks"] / b["total_marks"]) * 100, 1) if b["total_marks"] > 0 else 0.0
        topic_performance.append(
            {
                "topic": topic_name,
                "questions_count": b["questions_count"],
                "solved_count": b["solved_count"],
                "obtained_marks": round(b["obtained_marks"], 2),
                "total_marks": round(b["total_marks"], 2),
                "percentage": tpct,
            }
        )
        if tpct >= 70.0:
            strong_topics.append(topic_name)
        else:
            weak_topics.append(topic_name)

    suggested_topics = list(weak_topics) if weak_topics else [
        f"Next difficulty: {'Medium' if attempt.difficulty == 'easy' else 'Hard'}"
    ]

    return {
        "attempt_id": attempt.id,
        "title": attempt.title,
        "difficulty": attempt.difficulty,
        "default_language": attempt.default_language,
        "status": attempt.status,
        "started_at": attempt.started_at,
        "submitted_at": attempt.submitted_at,
        "time_taken_seconds": attempt.time_taken_seconds,
        "duration_minutes": attempt.duration_minutes,
        "total_marks": attempt.total_marks,
        "obtained_marks": attempt.obtained_marks,
        "overall_percentage": attempt.percentage,
        "solved_count": attempt.solved_count,
        "partial_count": attempt.partial_count,
        "unsolved_count": attempt.unsolved_count,
        "passed_test_cases": attempt.passed_test_cases,
        "total_test_cases": attempt.total_test_cases,
        "question_results": question_results,
        "topic_performance": topic_performance,
        "strong_topics": strong_topics,
        "weak_topics": weak_topics,
        "suggested_topics": suggested_topics,
        "progress_updated": progress_updated,
    }


def finalize_coding_assessment(
    db: Session,
    user: User,
    attempt: CodingAssessmentAttempt,
    *,
    auto_submitted: bool = False,
) -> dict[str, Any]:
    """Finalize and score an assessment attempt idempotently, and sync Progress Tracking."""
    if attempt.status in {"submitted", "auto_submitted"}:
        return _build_result_payload(attempt, progress_updated=True)

    now = datetime.now(timezone.utc)
    max_duration_secs = attempt.duration_minutes * 60
    elapsed = max(0, int((now - _ensure_utc(attempt.started_at)).total_seconds()))
    time_taken = min(max_duration_secs, elapsed)

    obtained_marks = 0.0
    total_marks = 0.0
    solved_count = 0
    partial_count = 0
    unsolved_count = 0
    passed_cases = 0
    total_cases = 0

    for aq in attempt.attempt_questions:
        max_s = aq.max_score or float(aq.question.marks)
        total_marks += max_s
        obtained_marks += aq.best_score
        passed_cases += aq.passed_test_cases
        total_cases += aq.total_test_cases or len(aq.question.test_cases)
        if aq.best_score >= max_s and max_s > 0:
            solved_count += 1
        elif aq.best_score > 0:
            partial_count += 1
        else:
            unsolved_count += 1

    obtained_marks = round(obtained_marks, 2)
    total_marks = round(total_marks, 2)
    pct = round((obtained_marks / total_marks) * 100, 1) if total_marks > 0 else 0.0

    attempt.status = "auto_submitted" if auto_submitted else "submitted"
    attempt.submitted_at = now
    attempt.time_taken_seconds = time_taken
    attempt.total_marks = total_marks
    attempt.obtained_marks = obtained_marks
    attempt.percentage = pct
    attempt.solved_count = solved_count
    attempt.partial_count = partial_count
    attempt.unsolved_count = unsolved_count
    attempt.passed_test_cases = passed_cases
    attempt.total_test_cases = total_cases

    payload = _build_result_payload(attempt, progress_updated=True)

    # Persist into Assessment + AssessmentAttempt + AssessmentResult for unified analytics
    assess_obj = Assessment(
        title=attempt.title,
        description=(
            f"Multi-question {attempt.difficulty.upper()} coding assessment "
            f"({attempt.question_count} questions, default {attempt.default_language.upper()})."
        ),
        difficulty=attempt.difficulty,
    )
    db.add(assess_obj)
    db.flush()

    base_attempt = AssessmentAttempt(
        user_id=user.id,
        assessment_id=assess_obj.id,
        score=solved_count,
        total_questions=attempt.question_count,
        status="submitted",
        submitted_at=now,
    )
    db.add(base_attempt)
    db.flush()

    attempt.linked_assessment_id = assess_obj.id
    attempt.linked_attempt_id = base_attempt.id

    db.add(
        AssessmentResult(
            user_id=user.id,
            assessment_id=assess_obj.id,
            attempt_id=base_attempt.id,
            assessment_category="coding",
            topic=f"Coding ({attempt.difficulty.title()} • {attempt.question_count}Q)",
            score=int(round(obtained_marks)),
            total_questions=int(round(total_marks)) or attempt.question_count,
            percentage=pct,
            time_taken_seconds=time_taken,
            weak_topics_json=json.dumps(payload["weak_topics"]),
            feedback_summary=(
                f"Solved {solved_count}/{attempt.question_count} questions "
                f"({partial_count} partial), {obtained_marks}/{total_marks} marks ({pct}%), "
                f"{passed_cases}/{total_cases} test cases passed."
            ),
        )
    )
    db.commit()
    db.refresh(attempt)

    # Refresh Progress Tracking Agent metrics
    try:
        ctx = load_student_context(db, user)
        run_progress_tracking_agent(db, user, ctx)
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.warning("progress_refresh_after_coding_failed attempt_id=%s err=%s", attempt.id, exc)
        payload["progress_updated"] = False

    return payload


def get_attempt_result(db: Session, user: User, attempt_id: int) -> dict[str, Any]:
    attempt = get_owned_attempt(db, user, attempt_id, auto_finalize_expired=True)
    if attempt.status not in {"submitted", "auto_submitted"}:
        raise HTTPException(
            status_code=409,
            detail="Assessment attempt is still in progress. Final submit first to view results.",
        )
    return _build_result_payload(attempt, progress_updated=True)
