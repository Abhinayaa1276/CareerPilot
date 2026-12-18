"""Agent 7: Branch-Aware Daily Quiz Agent (Branch-Specific & Common MCQ Knowledge Quizzes)."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import logging
import random
import re
from typing import Any, Callable
import uuid

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.agents import llm_client
from app.agents.gemini_engine import (
    GeminiEngineResult,
    GeminiExecutionContext,
    is_gemini_configured,
    run_gemini_function_calling,
)
from app.agents.student_context import safe_json_loads
from app.models.module2 import Quiz, QuizAttempt, QuizQuestion
from app.models.user import StudentProfile, User
from app.services.branch_assessment_catalog import (
    COMMON_QUIZ_SUBJECTS,
    resolve_assessment_profile,
    validate_generated_question_item,
)
from app.services.branch_question_bank_seed import ensure_branch_question_banks_seeded
from app.services.career_recommendation_seed import normalize_branch_code

logger = logging.getLogger("careerpilot.daily_quiz")


class _LLMQuizItem(BaseModel):
    question_format: str = "mcq"
    subject: str = ""
    topic: str = ""
    question_text: str
    options: list[str] = Field(min_length=4, max_length=4)
    correct_answer: str
    explanation: str


class _LLMQuizBlueprint(BaseModel):
    selected_subject: str = Field(min_length=1, max_length=120)
    selected_topic: str = Field(min_length=1, max_length=160)
    recommended_difficulty: str = Field(default="medium", max_length=20)
    selection_rationale: str = Field(min_length=3, max_length=500)
    supplemental_questions: list[_LLMQuizItem] = Field(default_factory=list, max_length=8)
    evidence_used: list[str] = Field(default_factory=list, max_length=12)


_QUIZ_SYSTEM_INSTRUCTION = """You are the CareerPilot Daily Quiz Agent.
Your task is to inspect the authenticated student's branch, goals, skills, skill gaps, prior quiz performance, and verified MCQ bank coverage, then calibrate a non-repetitive daily MCQ quiz targeting weak/unpracticed topics.

Operating rules:
1. Dynamically inspect student context (`get_skill_learning_context`, `get_student_skills`, `identify_skill_gaps`, `get_quiz_performance`, `inspect_quiz_question_bank`, `evaluate_quiz_coverage`) before deciding.
2. Respect branch vs common category isolation and any explicit subject/topic/difficulty constraints in the request.
3. Never invent past quiz scores, and never expose hidden answer keys.
4. Only provide `supplemental_questions` when `evaluate_quiz_coverage` shows fewer fresh bank items than requested.

Return ONLY valid JSON:
{
  "selected_subject": "<subject>",
  "selected_topic": "<focused topic>",
  "recommended_difficulty": "<easy|medium|hard>",
  "selection_rationale": "<brief grounded explanation citing weak topics, skills, or bank availability>",
  "supplemental_questions": [],
  "evidence_used": ["<tools inspected>"]
}
"""


class _LLMQuizPayload(BaseModel):
    title: str
    questions: list[_LLMQuizItem] = Field(min_length=4, max_length=8)


def _is_common_topic_or_subject(subject: str | None, topic: str | None) -> bool:
    combined = f"{subject or ''} {topic or ''}".strip().lower()
    if not combined:
        return False
    return any(cs.lower() in combined or combined in cs.lower() for cs in COMMON_QUIZ_SUBJECTS)


def _pick_quiz_questions(
    db: Session,
    user: User,
    *,
    category: str,
    branch_code: str,
    subject: str | None,
    topic: str | None,
    difficulty: str,
    count: int = 8,
) -> list[dict[str, Any]]:
    """Select verified MCQs avoiding recent repetition, respecting branch vs common quiz isolation."""
    ensure_branch_question_banks_seeded(db)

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

    candidates = (
        db.query(QuizQuestion)
        .filter(
            QuizQuestion.is_bank_item.is_(True),
            QuizQuestion.is_active.is_(True),
            QuizQuestion.verification_status == "verified",
        )
        .all()
    )

    cat_l = category.lower()
    branch_u = branch_code.upper()
    subj_l = (subject or "").strip().lower()
    topic_l = (topic or "").strip().lower()
    diff_l = (difficulty or "medium").strip().lower()

    if cat_l == "common" or branch_u == "COMMON":
        cat_pool = [q for q in candidates if (q.category or "branch") == "common" or (q.branch_code or "").upper() == "COMMON"]
    else:
        branch_pool = [q for q in candidates if (q.category or "branch") == "branch" and (q.branch_code or "").upper() == branch_u]
        if branch_u == "IT" and len(branch_pool) < count:
            # IT shares core CS fundamentals alongside IT-specific subjects
            branch_pool = branch_pool + [
                q for q in candidates if (q.category or "branch") == "branch" and (q.branch_code or "").upper() == "CSE"
            ]
        elif branch_u == "AIML" and len(branch_pool) < count:
            branch_pool = branch_pool + [
                q for q in candidates if (q.category or "branch") == "branch" and (q.branch_code or "").upper() == "CSE"
            ]
        cat_pool = branch_pool if branch_pool else [
            q for q in candidates if (q.category or "branch") == "common"
        ]

    fresh_pool = [q for q in cat_pool if q.question_text.strip().lower() not in recent_texts]
    active_pool = fresh_pool if len(fresh_pool) >= min(count, len(cat_pool)) else cat_pool

    def _rank_item(q: QuizQuestion) -> tuple[int, int, int, int, float]:
        q_subj = (q.subject or "").lower()
        q_topic = (q.topic or "").lower()
        subj_hit = 1 if (subj_l and (subj_l in q_subj or q_subj in subj_l)) else 0
        topic_hit = 1 if (topic_l and (topic_l in q_topic or q_topic in topic_l or topic_l in q_subj or q_subj in topic_l)) else 0
        diff_hit = 1 if (q.difficulty or "").lower() == diff_l else 0
        fresh_hit = 0 if q.question_text.strip().lower() in recent_texts else 1
        return (subj_hit, topic_hit, fresh_hit, diff_hit, random.random())

    ranked = sorted(active_pool, key=_rank_item, reverse=True)[:count]

    # Top up from same category if subject filter returned fewer than requested count
    if len(ranked) < min(count, len(cat_pool)):
        seen_ids = {q.id for q in ranked}
        for q in cat_pool:
            if q.id not in seen_ids:
                ranked.append(q)
                seen_ids.add(q.id)
            if len(ranked) >= min(count, len(cat_pool)):
                break

    selected: list[dict[str, Any]] = []
    for q in ranked:
        opts = list(safe_json_loads(q.options_json, []))
        random.shuffle(opts)
        selected.append(
            {
                "question_format": q.question_format or "mcq",
                "difficulty": q.difficulty or diff_l,
                "branch_code": q.branch_code or branch_u,
                "subject": q.subject or subject or "General",
                "topic": q.topic or topic or q.subject or "General",
                "category": q.category or cat_l,
                "question_text": q.question_text,
                "options": opts,
                "correct_answer": q.correct_answer,
                "explanation": q.explanation,
                "marks": float(getattr(q, "marks", 1.0) or 1.0),
                "negative_marks": float(getattr(q, "negative_marks", 0.0) or 0.0),
                "question_source": q.question_source or "curated",
                "verification_status": "verified",
            }
        )
    return selected


def serialize_quiz_package(
    db: Session,
    quiz: Quiz,
    *,
    execution_mode: str = "stored",
) -> dict[str, Any]:
    """Serialize quiz package for students strictly hiding correct_answer and explanation prior to submit."""
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == quiz.user_id)
        .order_by(QuizAttempt.id.desc())
        .limit(10)
        .all()
    )
    return {
        "id": quiz.id,
        "title": quiz.title,
        "topic": quiz.topic,
        "branch_code": getattr(quiz, "branch_code", None),
        "subject": getattr(quiz, "subject", None),
        "category": getattr(quiz, "category", "branch"),
        "difficulty": quiz.difficulty,
        "quiz_type": quiz.quiz_type,
        "duration_minutes": getattr(quiz, "duration_minutes", 10) or 10,
        "negative_marking": float(getattr(quiz, "negative_marking", 0.0) or 0.0),
        "scheduled_date": quiz.scheduled_date,
        "status": quiz.status,
        "questions": [
            {
                "id": q.id,
                "question_format": q.question_format,
                "difficulty": q.difficulty,
                "branch_code": getattr(q, "branch_code", None),
                "subject": getattr(q, "subject", None),
                "category": getattr(q, "category", "branch"),
                "topic": q.topic,
                "marks": float(getattr(q, "marks", 1.0) or 1.0),
                "negative_marks": float(getattr(q, "negative_marks", 0.0) or 0.0),
                "question_text": q.question_text,
                "options": safe_json_loads(q.options_json, []),
            }
            for q in quiz.questions
        ],
        "recent_attempts": [
            {
                "id": a.id,
                "quiz_id": a.quiz_id,
                "branch_code": getattr(a, "branch_code", None),
                "subject": getattr(a, "subject", None),
                "category": getattr(a, "category", None),
                "difficulty": getattr(a, "difficulty", None),
                "score": a.score,
                "total_questions": a.total_questions,
                "correct_count": getattr(a, "correct_count", a.score),
                "incorrect_count": getattr(a, "incorrect_count", max(0, a.total_questions - a.score)),
                "obtained_marks": float(getattr(a, "obtained_marks", a.score) or a.score),
                "max_marks": float(getattr(a, "max_marks", a.total_questions) or a.total_questions),
                "percentage": a.percentage,
                "weak_topics": safe_json_loads(a.weak_topics_json, []),
                "completed_at": a.completed_at,
            }
            for a in attempts
        ],
        "execution_mode": execution_mode,
    }


def _can_invoke_gemini_quiz(client_override: Any | None) -> bool:
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _parse_quiz_blueprint(raw_text: str) -> _LLMQuizBlueprint | None:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()
    if not cleaned.startswith("{"):
        m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if m:
            cleaned = m.group(0)
    try:
        data = json.loads(cleaned)
        return _LLMQuizBlueprint.model_validate(data) if isinstance(data, dict) else None
    except (ValueError, ValidationError):
        return None


def run_daily_quiz_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    topic: str | None = None,
    subject: str | None = None,
    branch_code: str | None = None,
    category: str = "auto",
    difficulty: str = "medium",
    quiz_type: str = "daily",
    question_count: int = 8,
    negative_marking: float = 0.0,
    use_llm: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Generate a branch-specific or common MCQ quiz without repeating recent questions."""
    llm_client.configure_langsmith_env()
    profile_row = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    norm_branch = normalize_branch_code(branch_code or (profile_row.department if profile_row else None))

    engine_res: GeminiEngineResult | None = None
    blueprint: _LLMQuizBlueprint | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini_quiz(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        read_only_tools = [
            t
            for t in get_tools_for_agent("daily_quiz_agent", db=db, role=user.role)
            if t.permission_level == "read_only"
            and t.name not in {"get_daily_quiz_questions", "generate_branch_specific_questions"}
        ]
        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=f"quiz-{uuid.uuid4().hex[:12]}",
            agent_name="daily_quiz_agent",
            cancelled_check=cancelled_check,
        )
        run_id = exec_ctx.execution_id
        prompt_parts = [
            "Plan and calibrate a non-repetitive daily MCQ quiz for the authenticated student.",
            f"Requested category: {category} | Difficulty: {difficulty} | Question count: {question_count}",
        ]
        if norm_branch:
            prompt_parts.append(f"Branch context: {norm_branch}")
        if subject:
            prompt_parts.append(f"Requested subject filter: {subject}")
        if topic:
            prompt_parts.append(f"Requested topic filter: {topic}")
        prompt_parts.append("Inspect skills, gaps, quiz history, and MCQ bank coverage before returning JSON.")

        engine_res = run_gemini_function_calling(
            system_instruction=_QUIZ_SYSTEM_INSTRUCTION,
            user_prompt="\n".join(prompt_parts),
            tools=read_only_tools,
            context=exec_ctx,
            max_iterations=max_iterations,
            max_tool_calls=max_tool_calls,
            max_duration_seconds=max_duration_seconds,
            client_override=client_override,
        )
        if engine_res.ok:
            blueprint = _parse_quiz_blueprint(engine_res.answer or "")
            if blueprint is not None:
                mode = engine_res.execution_mode
            else:
                fallback_reason = "unparseable_gemini_output"
        else:
            fallback_reason = engine_res.error_reason or engine_res.execution_mode
    else:
        fallback_reason = "llm_disabled" if not use_llm else "gemini_not_configured"

    eff_subject_in = subject or (blueprint.selected_subject if blueprint else None)
    eff_topic_in = topic or (blueprint.selected_topic if blueprint else None)
    eff_diff = difficulty if difficulty in {"easy", "medium", "hard"} else "medium"

    profile_info = resolve_assessment_profile(
        db,
        student_ctx,
        override_branch=branch_code,
        override_subject=eff_subject_in,
        override_topic=eff_topic_in,
    )

    if category == "common" or _is_common_topic_or_subject(eff_subject_in, eff_topic_in) or profile_info["effective_branch"] == "COMMON":
        resolved_category = "common"
        eff_branch = "COMMON"
        resolved_subject = (
            (eff_subject_in or "").strip()
            or (eff_topic_in or "").strip()
            or COMMON_QUIZ_SUBJECTS[0]
        )
    else:
        resolved_category = "branch"
        eff_branch = profile_info["effective_branch"]
        resolved_subject = (
            (eff_subject_in or "").strip()
            or (profile_info["quiz_subjects"][0] if profile_info["quiz_subjects"] else COMMON_QUIZ_SUBJECTS[0])
        )

    resolved_topic = (eff_topic_in or "").strip() or (eff_subject_in or "").strip() or resolved_subject
    today = date.today()

    q_specs = _pick_quiz_questions(
        db,
        user,
        category=resolved_category,
        branch_code=eff_branch,
        subject=eff_subject_in or (resolved_subject if eff_topic_in is None else None),
        topic=resolved_topic,
        difficulty=eff_diff,
        count=question_count,
    )

    if blueprint and blueprint.supplemental_questions and len(q_specs) < question_count:
        seen_texts = {q["question_text"].strip().lower() for q in q_specs}
        for item in blueprint.supplemental_questions:
            item_dict = item.model_dump()
            valid, _reason, ver_status = validate_generated_question_item(
                item_dict,
                kind="quiz",
                programming_required=profile_info["programming_required"],
                existing_prompts=seen_texts,
            )
            if valid and ver_status == "verified":
                opts = list(item.options)
                random.shuffle(opts)
                seen_texts.add(item.question_text.strip().lower())
                q_specs.append(
                    {
                        "question_format": "mcq",
                        "difficulty": eff_diff,
                        "branch_code": eff_branch,
                        "subject": item.subject or resolved_subject,
                        "topic": item.topic or resolved_topic,
                        "category": resolved_category,
                        "question_text": item.question_text,
                        "options": opts,
                        "correct_answer": item.correct_answer,
                        "explanation": item.explanation,
                        "marks": 1.0,
                        "negative_marks": float(negative_marking or 0.0),
                        "question_source": "ai_generated",
                        "verification_status": "verified",
                    }
                )
            if len(q_specs) >= question_count:
                break

    cat_label = "Common Career Quiz" if resolved_category == "common" else f"{eff_branch} Quiz"
    title = f"{cat_label}: {resolved_topic} ({eff_diff.title()})"

    quiz = Quiz(
        user_id=user.id,
        title=title[:180],
        topic=resolved_topic[:160],
        difficulty=eff_diff,
        quiz_type=quiz_type,
        branch_code=eff_branch,
        subject=resolved_subject[:120],
        category=resolved_category,
        duration_minutes=max(5, len(q_specs) * 2),
        negative_marking=float(negative_marking or 0.0),
        scheduled_date=today,
        status="ready",
    )
    db.add(quiz)
    db.flush()

    for q in q_specs:
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                question_format=q.get("question_format", "mcq"),
                difficulty=q.get("difficulty", eff_diff),
                topic=q.get("topic", resolved_topic),
                question_text=q["question_text"],
                options_json=json.dumps(q.get("options", [])),
                correct_answer=q["correct_answer"],
                explanation=q.get("explanation", ""),
                is_active=True,
                branch_code=q.get("branch_code", eff_branch),
                subject=q.get("subject", resolved_subject),
                category=q.get("category", resolved_category),
                marks=float(q.get("marks", 1.0)),
                negative_marks=float(q.get("negative_marks", negative_marking or 0.0)),
                question_source=q.get("question_source", "curated"),
                verification_status=q.get("verification_status", "verified"),
                is_bank_item=False,
            )
        )

    db.commit()
    db.refresh(quiz)
    pkg = serialize_quiz_package(db, quiz, execution_mode=mode)
    pkg["selection_rationale"] = (
        blueprint.selection_rationale
        if blueprint
        else f"Selected {len(q_specs)} non-repeating MCQs for {resolved_topic} ({eff_branch})."
    )
    pkg["langsmith_run_id"] = run_id
    tool_trace_payload = [
        {
            "iteration": item.iteration,
            "call_index": item.call_index,
            "tool_name": item.tool_name,
            "arguments": item.arguments,
            "status": item.status,
            "duration_ms": item.duration_ms,
            "error_message": item.error_message,
        }
        for item in (engine_res.tool_trace if engine_res else [])
    ]
    pkg["agent_telemetry"] = {
        "execution_mode": mode,
        "engine_execution_mode": engine_res.execution_mode if engine_res else "deterministic_fallback",
        "is_agentic": mode == "gemini_agentic",
        "student_branch": eff_branch,
        "model": engine_res.model if engine_res else None,
        "iterations": engine_res.iterations if engine_res else 0,
        "tool_calls_count": engine_res.tool_calls_count if engine_res else 0,
        "tools_called": [item["tool_name"] for item in tool_trace_payload],
        "tool_trace": tool_trace_payload,
        "retry_count": engine_res.retry_count if engine_res else 0,
        "duration_ms": engine_res.duration_ms if engine_res else 0,
        "token_usage": engine_res.token_usage if engine_res else {},
        "fallback_reason": fallback_reason,
        "evidence_used": (
            blueprint.evidence_used
            if blueprint and blueprint.evidence_used
            else ["student_profile", "quiz_bank"]
        ),
    }
    return pkg


def get_or_create_daily_quiz(db: Session, user: User, student_ctx: dict[str, Any]) -> dict[str, Any]:
    """Retrieve today's active branch/profile-aligned quiz for the student, or generate one cleanly."""
    today = date.today()
    existing = (
        db.query(Quiz)
        .filter(
            Quiz.user_id == user.id,
            Quiz.scheduled_date == today,
            Quiz.quiz_type == "daily",
        )
        .order_by(Quiz.id.desc())
        .first()
    )
    if existing and existing.questions:
        return serialize_quiz_package(db, existing, execution_mode="stored")
    return run_daily_quiz_agent(db, user, student_ctx, quiz_type="daily", difficulty="medium", category="auto")


def evaluate_quiz_submission(
    db: Session,
    user: User,
    *,
    quiz_id: int,
    answers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Deterministically grade quiz submission, apply optional negative marking, and persist QuizAttempt."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == user.id).first()
    if not quiz:
        raise ValueError("Quiz not found")

    q_map = {q.id: q for q in quiz.questions}
    score = 0
    incorrect = 0
    obtained_marks = 0.0
    max_marks = 0.0
    weak_topics: list[str] = []
    feedback: list[dict[str, Any]] = []
    quiz_neg = float(getattr(quiz, "negative_marking", 0.0) or 0.0)

    for ans in answers:
        q = q_map.get(ans["question_id"])
        if not q:
            raise ValueError(f"Question {ans['question_id']} does not belong to quiz {quiz_id}")
        q_marks = float(getattr(q, "marks", 1.0) or 1.0)
        q_neg = float(getattr(q, "negative_marks", 0.0) or quiz_neg)
        max_marks += q_marks

        is_correct = q.correct_answer.strip().casefold() == ans["answer"].strip().casefold()
        if is_correct:
            score += 1
            obtained_marks += q_marks
        else:
            incorrect += 1
            obtained_marks = max(0.0, obtained_marks - q_neg)
            topic_lbl = getattr(q, "subject", None) or q.topic
            if topic_lbl and topic_lbl not in weak_topics:
                weak_topics.append(topic_lbl)

        feedback.append(
            {
                "question_id": q.id,
                "question_format": q.question_format,
                "subject": getattr(q, "subject", None),
                "topic": q.topic,
                "question_text": q.question_text,
                "submitted_answer": ans["answer"],
                "correct_answer": q.correct_answer,
                "is_correct": is_correct,
                "marks_awarded": q_marks if is_correct else (-q_neg if q_neg else 0.0),
                "explanation": q.explanation,
            }
        )

    total = len(answers)
    percentage = round((obtained_marks / max_marks) * 100, 1) if max_marks > 0 else (
        round((score / total) * 100, 1) if total else 0.0
    )
    now = datetime.now(timezone.utc)
    quiz.status = "completed"

    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=user.id,
        score=score,
        total_questions=total,
        percentage=percentage,
        answers_json=json.dumps(answers),
        feedback_json=json.dumps(feedback),
        weak_topics_json=json.dumps(weak_topics),
        completed_at=now,
        branch_code=getattr(quiz, "branch_code", None),
        subject=getattr(quiz, "subject", None),
        category=getattr(quiz, "category", "branch"),
        difficulty=quiz.difficulty,
        correct_count=score,
        incorrect_count=incorrect,
        obtained_marks=round(obtained_marks, 2),
        max_marks=round(max_marks, 2),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return {
        "attempt_id": attempt.id,
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        "branch_code": attempt.branch_code,
        "subject": attempt.subject,
        "category": attempt.category,
        "difficulty": attempt.difficulty,
        "score": score,
        "total_questions": total,
        "correct_count": score,
        "incorrect_count": incorrect,
        "obtained_marks": attempt.obtained_marks,
        "max_marks": attempt.max_marks,
        "percentage": percentage,
        "weak_topics": weak_topics,
        "feedback": feedback,
        "completed_at": attempt.completed_at,
    }
