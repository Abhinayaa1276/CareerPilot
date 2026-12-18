"""Agent 6: Branch-Aware Practical Assessment Agent (Coding, Numerical, Written Technical & Evaluation)."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import re
from typing import Any, Callable
import uuid

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.agents import llm_client
from app.agents.gemini_engine import (
    GeminiEngineResult,
    GeminiExecutionContext,
    generate_gemini_structured,
    is_gemini_configured,
    run_gemini_function_calling,
)
from app.agents.student_context import safe_json_loads
from app.models.assessment import Assessment, AssessmentAnswer, AssessmentAttempt, AssessmentQuestion
from app.models.coding import CodingQuestion
from app.models.module2 import AssessmentResult
from app.models.skill import Skill
from app.models.user import StudentProfile, User
from app.services.branch_assessment_catalog import (
    FOUNDATION_PRACTICAL_SUBJECTS,
    resolve_assessment_profile,
    validate_generated_question_item,
)
from app.services.branch_question_bank_seed import ensure_branch_question_banks_seeded
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.coding_seed import seed_coding_questions

logger = logging.getLogger("careerpilot.daily_assessment")


class _LLMAssessmentQuestion(BaseModel):
    question: str
    question_type: str = "written"
    answer_format: str = "written"
    subject: str = ""
    topic: str = ""
    options: list[str] = Field(default_factory=list)
    expected_numeric: float | None = None
    tolerance: float | None = None
    unit: str | None = None
    correct_answer: str
    explanation: str


class _LLMAssessmentBlueprint(BaseModel):
    selected_subject: str = Field(min_length=1, max_length=120)
    selected_topic: str = Field(min_length=1, max_length=160)
    recommended_difficulty: str = Field(default="intermediate", max_length=30)
    preferred_answer_format: str | None = Field(default=None, max_length=30)
    selection_rationale: str = Field(min_length=3, max_length=500)
    supplemental_questions: list[_LLMAssessmentQuestion] = Field(default_factory=list, max_length=8)
    evidence_used: list[str] = Field(default_factory=list, max_length=12)


_ASSESSMENT_SYSTEM_INSTRUCTION = """You are the CareerPilot Daily Practical Assessment Agent.
Your task is to inspect the authenticated student's branch, career goal, skills, skill gaps, prior assessment performance, and verified bank coverage, then plan and calibrate an accurate practical assessment.

Operating rules:
1. Dynamically inspect the student's context (`get_skill_learning_context`, `get_student_skills`, `identify_skill_gaps`, `get_assessment_performance`, `inspect_practical_question_bank`, `evaluate_assessment_coverage`) before deciding.
2. Target weak topics and uncovered skill gaps while respecting the student's academic branch, programming requirement, and any explicit category/subject/topic/difficulty/format constraints in the request.
3. NEVER invent assessment results, past scores, or programming questions when `programming_required` is false.
4. Answer keys and rubrics in the question bank are confidential — never attempt to expose or guess hidden answers.
5. Only include `supplemental_questions` if `evaluate_assessment_coverage` reports fewer fresh bank questions than requested.

Return ONLY valid JSON:
{
  "selected_subject": "<subject>",
  "selected_topic": "<focused topic>",
  "recommended_difficulty": "<beginner|intermediate|advanced>",
  "preferred_answer_format": "<numerical|written|short_answer|mcq|null>",
  "selection_rationale": "<brief grounded explanation citing gaps, prior scores, or bank coverage>",
  "supplemental_questions": [],
  "evidence_used": ["<tools inspected>"]
}
"""


class _LLMAssessmentSet(BaseModel):
    title: str
    description: str
    questions: list[_LLMAssessmentQuestion] = Field(min_length=3, max_length=12)


class _LLMWrittenGrade(BaseModel):
    score_ratio: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    feedback: str
    missing_points: list[str] = Field(default_factory=list)


_NUMERIC_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _extract_numeric_value(raw: str) -> float | None:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip().replace(",", "")
    match = _NUMERIC_RE.search(cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _select_bank_practical_questions(
    db: Session,
    user: User,
    *,
    effective_branch: str,
    subject: str | None,
    topic: str | None,
    target_role: str | None,
    difficulty: str,
    programming_required: bool,
    requested_format: str | None,
    count: int,
) -> list[AssessmentQuestion]:
    """Select verified practical bank questions aligned to branch, subject, career role, and difficulty."""
    ensure_branch_question_banks_seeded(db)

    # Recent attempted question prompt texts for anti-repetition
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

    candidates = (
        db.query(AssessmentQuestion)
        .filter(
            AssessmentQuestion.is_bank_item.is_(True),
            AssessmentQuestion.is_active.is_(True),
            AssessmentQuestion.verification_status == "verified",
        )
        .all()
    )

    # Strictly guard against serving programming questions when target career/branch doesn't require coding
    eligible = [
        q
        for q in candidates
        if (programming_required or (not q.programming_required and q.answer_format not in {"coding", "programming"}))
    ]
    if requested_format and requested_format in {"numerical", "written", "mcq", "short_answer"}:
        fmt_filtered = [q for q in eligible if q.answer_format == requested_format]
        if fmt_filtered:
            eligible = fmt_filtered

    subj_l = (subject or "").strip().lower()
    topic_l = (topic or "").strip().lower()
    role_l = (target_role or "").strip().lower()
    diff_l = (difficulty or "intermediate").strip().lower()

    def _score_question(q: AssessmentQuestion) -> tuple[int, int, int, int, int, int]:
        branch_match = 2 if (q.branch_code or "").upper() == effective_branch.upper() else (
            1 if (q.branch_code or "").upper() == "COMMON" else 0
        )
        roles = [str(r).lower() for r in safe_json_loads(q.related_roles_json, [])]
        role_match = 1 if (role_l and any(role_l in r or r in role_l for r in roles)) else 0
        subj_match = 1 if (subj_l and q.subject and (subj_l in q.subject.lower() or q.subject.lower() in subj_l)) else 0
        topic_match = 1 if (
            topic_l and (
                (q.topic and (topic_l in q.topic.lower() or q.topic.lower() in topic_l))
                or (q.subject and (topic_l in q.subject.lower() or q.subject.lower() in topic_l))
            )
        ) else 0
        diff_match = 1 if (q.difficulty or "").lower() == diff_l else 0
        fresh_score = 0 if q.question.strip().lower() in recent_prompts else 1
        return (branch_match, role_match + subj_match + topic_match, fresh_score, diff_match, subj_match, q.id)

    # Prefer strict branch matches + explicit topic/subject matches; backfill remaining slots safely
    strict_pool = [
        q
        for q in eligible
        if (q.branch_code or "").upper() in {effective_branch.upper(), "COMMON"}
        or (role_l and any(role_l in str(r).lower() or str(r).lower() in role_l for r in safe_json_loads(q.related_roles_json, [])))
        or (topic_l and ((q.topic and topic_l in q.topic.lower()) or (q.subject and topic_l in q.subject.lower())))
        or (subj_l and q.subject and subj_l in q.subject.lower())
    ]
    ranked_strict = sorted(strict_pool, key=_score_question, reverse=True)
    if len(ranked_strict) >= count:
        return ranked_strict[:count]
    used_ids = {q.id for q in ranked_strict}
    backfill = [
        q
        for q in sorted(eligible, key=_score_question, reverse=True)
        if q.id not in used_ids
    ]
    return (ranked_strict + backfill)[:count]


def _pick_recommended_coding(
    db: Session,
    *,
    effective_branch: str,
    target_role: str | None,
    topic: str | None,
    programming_required: bool,
) -> list[dict[str, Any]]:
    if not programming_required:
        return []
    if db.query(CodingQuestion.id).first() is None:
        seed_coding_questions(db)
    coding_rows = (
        db.query(CodingQuestion)
        .filter(
            CodingQuestion.is_published.is_(True),
            CodingQuestion.verification_status == "verified",
        )
        .order_by(CodingQuestion.id.asc())
        .all()
    )
    role_l = (target_role or "").lower()
    topic_l = (topic or "").lower()

    def _rank(cq: CodingQuestion) -> tuple[int, int, int]:
        branch_hit = 1 if (cq.branch_code or "").upper() in {effective_branch.upper(), ""} else 0
        roles = [str(r).lower() for r in safe_json_loads(cq.related_roles_json, [])]
        role_hit = 1 if (role_l and any(role_l in r or r in role_l for r in roles)) else 0
        topic_hit = 1 if (topic_l and (topic_l in cq.category.lower() or topic_l in cq.title.lower())) else 0
        return (role_hit, branch_hit, topic_hit)

    ordered = sorted(coding_rows, key=_rank, reverse=True)[:4]
    return [
        {
            "id": cq.id,
            "title": cq.title,
            "difficulty": cq.difficulty,
            "category": cq.category,
            "marks": cq.marks,
        }
        for cq in ordered
    ]


def serialize_assessment_package(
    assessment: Assessment,
    questions: list[AssessmentQuestion],
    *,
    category: str,
    topic: str,
    duration_minutes: int,
    execution_mode: str = "stored",
    profile_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize an assessment package for students without revealing expected answers, numerics, or rubrics."""
    meta = profile_meta or {}
    return {
        "id": assessment.id,
        "title": assessment.title,
        "description": assessment.description,
        "category": category,
        "assessment_mode": getattr(assessment, "assessment_mode", "practical"),
        "branch_code": getattr(assessment, "branch_code", None) or meta.get("effective_branch"),
        "subject": getattr(assessment, "subject", None),
        "topic": topic,
        "difficulty": assessment.difficulty,
        "duration_minutes": getattr(assessment, "duration_minutes", duration_minutes) or duration_minutes,
        "total_marks": round(sum(float(getattr(q, "marks", 5.0) or 5.0) for q in questions), 1),
        "programming_required": meta.get("programming_required"),
        "programming_reason": meta.get("programming_reason"),
        "profile_incomplete": meta.get("profile_incomplete", False),
        "profile_completion_prompt": meta.get("profile_completion_prompt"),
        "supported_answer_formats": meta.get("recommended_answer_formats", ["numerical", "written"]),
        "questions": [
            {
                "id": q.id,
                "assessment_id": q.assessment_id,
                "question": q.question,
                "question_type": q.question_type,
                "answer_format": getattr(q, "answer_format", q.question_type) or q.question_type,
                "difficulty": q.difficulty,
                "branch_code": getattr(q, "branch_code", None),
                "subject": getattr(q, "subject", None),
                "topic": getattr(q, "topic", None),
                "unit": getattr(q, "unit", None),
                "min_length": getattr(q, "min_length", None),
                "max_length": getattr(q, "max_length", None),
                "marks": float(getattr(q, "marks", 5.0) or 5.0),
                "options": safe_json_loads(q.options_json, []),
                "skill_id": q.skill_id,
            }
            for q in questions
        ],
        "execution_mode": execution_mode,
    }


def _can_invoke_gemini_assessment(client_override: Any | None) -> bool:
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _parse_assessment_blueprint(raw_text: str) -> _LLMAssessmentBlueprint | None:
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
        return _LLMAssessmentBlueprint.model_validate(data) if isinstance(data, dict) else None
    except (ValueError, ValidationError):
        return None


def run_daily_assessment_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    category: str = "practical",
    topic: str | None = None,
    subject: str | None = None,
    branch_code: str | None = None,
    job_role: str | None = None,
    difficulty: str = "intermediate",
    answer_format: str | None = None,
    question_count: int = 5,
    duration_minutes: int = 20,
    use_llm: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Generate and persist a branch- and career-aware Practical Assessment without exposing answers."""
    llm_client.configure_langsmith_env()
    profile_row = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    norm_branch = normalize_branch_code(branch_code or (profile_row.department if profile_row else None))

    engine_res: GeminiEngineResult | None = None
    blueprint: _LLMAssessmentBlueprint | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini_assessment(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        read_only_tools = [
            t
            for t in get_tools_for_agent("daily_assessment_agent", db=db, role=user.role)
            if t.permission_level == "read_only"
            and t.name not in {"generate_practical_assessment", "generate_branch_specific_questions", "evaluate_assessment_submission"}
        ]
        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=f"assess-{uuid.uuid4().hex[:12]}",
            agent_name="daily_assessment_agent",
            cancelled_check=cancelled_check,
        )
        run_id = exec_ctx.execution_id
        prompt_parts = [
            "Plan and calibrate a practical assessment for the authenticated student.",
            f"Requested category: {category} | Requested difficulty: {difficulty} | Question count: {question_count}",
        ]
        if norm_branch:
            prompt_parts.append(f"Branch context: {norm_branch}")
        if subject:
            prompt_parts.append(f"Requested subject filter: {subject}")
        if topic:
            prompt_parts.append(f"Requested topic filter: {topic}")
        if job_role:
            prompt_parts.append(f"Target role context: {job_role}")
        if answer_format:
            prompt_parts.append(f"Requested answer_format: {answer_format}")
        prompt_parts.append("Inspect student context, gaps, performance, and bank coverage before returning JSON.")

        engine_res = run_gemini_function_calling(
            system_instruction=_ASSESSMENT_SYSTEM_INSTRUCTION,
            user_prompt="\n".join(prompt_parts),
            tools=read_only_tools,
            context=exec_ctx,
            max_iterations=max_iterations,
            max_tool_calls=max_tool_calls,
            max_duration_seconds=max_duration_seconds,
            client_override=client_override,
        )
        if engine_res.ok:
            blueprint = _parse_assessment_blueprint(engine_res.answer or "")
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
    eff_diff = (
        difficulty
        if difficulty in {"beginner", "intermediate", "advanced"}
        else "intermediate"
    )
    if blueprint and not subject and not topic and blueprint.recommended_difficulty in {"beginner", "intermediate", "advanced"}:
        # Honor calibrated difficulty when caller did not constrain topic/subject tightly
        pass
    eff_format = answer_format or (
        blueprint.preferred_answer_format
        if blueprint and blueprint.preferred_answer_format in {"numerical", "written", "mcq", "short_answer"}
        else None
    )

    profile_info = resolve_assessment_profile(
        db,
        student_ctx,
        override_branch=branch_code,
        override_subject=eff_subject_in,
        override_topic=eff_topic_in,
        job_role_override=job_role,
    )
    eff_branch = profile_info["effective_branch"]
    programming_req = profile_info["programming_required"]
    resolved_subject = (
        (eff_subject_in or "").strip()
        or (profile_info["practical_subjects"][0] if profile_info["practical_subjects"] else FOUNDATION_PRACTICAL_SUBJECTS[0])
    )
    resolved_topic = (
        (eff_topic_in or "").strip()
        or (eff_subject_in or "").strip()
        or profile_info.get("target_job_role")
        or resolved_subject
    )
    skill_obj = db.query(Skill).filter(Skill.name.ilike(resolved_topic)).first()

    selected_bank = _select_bank_practical_questions(
        db,
        user,
        effective_branch=eff_branch,
        subject=eff_subject_in,
        topic=eff_topic_in,
        target_role=profile_info.get("target_job_role"),
        difficulty=eff_diff,
        programming_required=programming_req,
        requested_format=eff_format,
        count=question_count,
    )

    ai_validated_specs: list[dict[str, Any]] = []
    if blueprint and blueprint.supplemental_questions and len(selected_bank) < question_count:
        existing_set = {q.question.strip().lower() for q in selected_bank}
        for raw_q in blueprint.supplemental_questions:
            q_dict = raw_q.model_dump()
            valid, _reason, ver_status = validate_generated_question_item(
                q_dict,
                kind="practical",
                programming_required=programming_req,
                existing_prompts=existing_set,
            )
            if valid and ver_status == "verified":
                existing_set.add(raw_q.question.strip().lower())
                ai_validated_specs.append(q_dict)
            if len(selected_bank) + len(ai_validated_specs) >= question_count:
                break

    branch_label = profile_info["branch_name"]
    if profile_info["profile_incomplete"]:
        title = f"General Foundation — Practical Assessment ({eff_diff.title()})"
        desc = (
            "General engineering problem-solving and quantitative calculations. "
            "Complete your academic branch & career goal for branch-tailored sets."
        )
    else:
        subj_disp = (eff_subject_in or "").strip() or (eff_topic_in or "").strip() or profile_info.get("target_job_role") or branch_label
        title = f"{eff_branch}: {subj_disp} — Practical Assessment ({eff_diff.title()})"
        desc = (
            f"Timed {duration_minutes}-minute branch-aware practical assessment for {branch_label}"
            + (f" ({profile_info['target_job_role']})" if profile_info.get("target_job_role") else "")
            + "."
        )

    assessment = Assessment(
        title=title[:160],
        description=desc,
        difficulty=eff_diff,
        assessment_mode="practical",
        branch_code=eff_branch,
        subject=resolved_subject[:120] if resolved_subject else None,
        topic=resolved_topic[:160] if resolved_topic else None,
        target_role=profile_info.get("target_job_role"),
        duration_minutes=duration_minutes,
        is_published=True,
        created_by=user.id,
    )
    db.add(assessment)
    db.flush()

    created_questions: list[AssessmentQuestion] = []
    for bq in selected_bank:
        q_row = AssessmentQuestion(
            assessment_id=assessment.id,
            question=bq.question,
            question_type=bq.question_type,
            difficulty=bq.difficulty or eff_diff,
            options_json=bq.options_json or "[]",
            correct_answer=bq.correct_answer,
            explanation=bq.explanation or f"Practical application in {resolved_subject}",
            skill_id=bq.skill_id or (skill_obj.id if skill_obj else None),
            assessment_category=category,
            branch_code=bq.branch_code or eff_branch,
            subject=bq.subject or resolved_subject,
            topic=bq.topic or resolved_topic,
            related_roles_json=bq.related_roles_json,
            answer_format=bq.answer_format,
            programming_required=bq.programming_required,
            unit=bq.unit,
            expected_numeric=bq.expected_numeric,
            tolerance=bq.tolerance,
            rubric_json=bq.rubric_json,
            min_length=bq.min_length,
            max_length=bq.max_length,
            marks=bq.marks,
            question_source=bq.question_source,
            verification_status="verified",
            is_active=True,
            is_bank_item=False,
        )
        db.add(q_row)
        created_questions.append(q_row)

    for spec in ai_validated_specs:
        fmt = spec.get("answer_format", "written").lower()
        q_row = AssessmentQuestion(
            assessment_id=assessment.id,
            question=spec["question"],
            question_type=spec.get("question_type", fmt),
            difficulty=eff_diff,
            options_json=json.dumps(spec.get("options", [])),
            correct_answer=spec["correct_answer"],
            explanation=spec.get("explanation", ""),
            skill_id=skill_obj.id if skill_obj else None,
            assessment_category=category,
            branch_code=eff_branch,
            subject=spec.get("subject") or resolved_subject,
            topic=spec.get("topic") or resolved_topic,
            related_roles_json=json.dumps([profile_info["target_job_role"]] if profile_info.get("target_job_role") else []),
            answer_format=fmt,
            programming_required=bool(programming_req and fmt == "coding"),
            unit=spec.get("unit"),
            expected_numeric=spec.get("expected_numeric"),
            tolerance=spec.get("tolerance"),
            min_length=40 if fmt == "written" else None,
            max_length=1200 if fmt == "written" else None,
            marks=5.0 if fmt == "numerical" else 10.0,
            question_source="ai_generated",
            verification_status="verified",
            is_active=True,
            is_bank_item=False,
        )
        db.add(q_row)
        created_questions.append(q_row)

    assessment.total_marks = round(sum(float(q.marks or 5.0) for q in created_questions), 1)
    db.commit()
    for q_row in created_questions:
        db.refresh(q_row)

    pkg = serialize_assessment_package(
        assessment,
        created_questions,
        category=category,
        topic=resolved_topic,
        duration_minutes=duration_minutes,
        execution_mode=mode,
        profile_meta=profile_info,
    )
    pkg["recommended_coding_questions"] = _pick_recommended_coding(
        db,
        effective_branch=eff_branch,
        target_role=profile_info.get("target_job_role"),
        topic=resolved_topic,
        programming_required=programming_req,
    )
    pkg["selection_rationale"] = (
        blueprint.selection_rationale
        if blueprint
        else f"Selected {len(created_questions)} branch-aligned practical items for {resolved_subject} ({eff_branch})."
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
            else ["student_profile", "question_bank"]
        ),
    }
    return pkg


def _evaluate_written_answer(
    question: AssessmentQuestion,
    submitted: str,
    *,
    allow_llm: bool = True,
) -> tuple[bool, float, str, str]:
    """Evaluate written technical response using rubric keywords/length + safe AI grading fallback."""
    max_marks = float(question.marks or 10.0)
    text = submitted.strip()
    min_len = question.min_length or 40
    max_len = question.max_length or 2500
    rubric = safe_json_loads(question.rubric_json, {})
    key_concepts = [str(k).strip().lower() for k in (rubric.get("key_concepts") or []) if str(k).strip()]
    if not key_concepts and question.correct_answer:
        key_concepts = [tok.strip().lower() for tok in re.split(r"[;,]+", question.correct_answer) if len(tok.strip()) >= 3]

    if (question.correct_answer or "").strip().casefold() == text.casefold():
        return True, max_marks, "evaluated", "Matched expected reference concepts accurately."

    if len(text) < max(15, min_len // 2):
        return (
            False,
            0.0,
            "evaluated",
            f"Answer is too brief ({len(text)} chars; expected at least {min_len} chars explaining technical reasoning).",
        )

    lowered = text.lower()
    matched = [kc for kc in key_concepts if kc in lowered]
    concept_ratio = (len(matched) / len(key_concepts)) if key_concepts else 0.5
    length_ratio = 1.0 if concept_ratio >= 0.85 else min(1.0, len(text) / max(min_len, 80))
    if len(text) > max_len:
        length_ratio = max(0.7, length_ratio - 0.15)
    rubric_ratio = 1.0 if concept_ratio >= 0.99 else min(1.0, round(0.75 * concept_ratio + 0.25 * length_ratio, 2))
    rubric_marks = round(max_marks * rubric_ratio, 1)

    eval_status = "evaluated"
    feedback_parts: list[str] = []

    if allow_llm and _can_invoke_gemini(None):
        gem_grade = generate_gemini_structured(
            system_instruction=(
                "You are an engineering practical grader. Evaluate the student's written response against the "
                "question and rubric. Return conservative score_ratio (0..1), confidence (0..1), and concise feedback."
            ),
            user_prompt=(
                f"Question: {question.question}\n"
                f"Key Concepts Required: {key_concepts}\n"
                f"Reference Solution: {question.explanation}\n"
                f"Student Answer: {text[:1800]}\n"
            ),
            schema_model=_LLMWrittenGrade,
        )
        if gem_grade.ok and gem_grade.structured_output:
            try:
                llm_grade = _LLMWrittenGrade.model_validate(gem_grade.structured_output)
                if llm_grade.confidence >= 0.65:
                    final_ratio = max(0.0, min(1.0, (llm_grade.score_ratio * 0.7) + (rubric_ratio * 0.3)))
                    awarded = round(max_marks * final_ratio, 1)
                    return (
                        final_ratio >= 0.5,
                        awarded,
                        "evaluated",
                        llm_grade.feedback,
                    )
                eval_status = "needs_review"
                feedback_parts.append("Flagged for admin review due to uncertain automated grading confidence.")
            except ValidationError:
                pass

    if not matched and len(text) >= min_len:
        # Written answer was substantive in length but missed rubric terms -> queue for admin check safely
        eval_status = "needs_review"
        feedback_parts.append("Submitted technical explanation is flagged for instructor review against expected concepts.")
    elif matched:
        missing = [kc for kc in key_concepts if kc not in lowered][:4]
        feedback_parts.append(
            f"Covered {len(matched)}/{len(key_concepts)} core concepts ({', '.join(matched[:4])})."
            + (f" Consider addressing: {', '.join(missing)}." if missing else "")
        )
    else:
        feedback_parts.append(question.explanation or "Review core engineering principles.")

    return rubric_ratio >= 0.5, rubric_marks, eval_status, " ".join(feedback_parts)


def _evaluate_single_question(
    q: AssessmentQuestion,
    submitted: str,
    *,
    allow_llm_grading: bool = True,
) -> dict[str, Any]:
    fmt = (getattr(q, "answer_format", None) or q.question_type or "mcq").lower()
    max_marks = float(getattr(q, "marks", 5.0) or 5.0)

    if fmt == "numerical" or q.expected_numeric is not None:
        actual_num = _extract_numeric_value(submitted)
        expected_num = q.expected_numeric if q.expected_numeric is not None else _extract_numeric_value(q.correct_answer or "")
        tol = float(q.tolerance) if q.tolerance is not None else (abs(expected_num) * 0.02 if expected_num else 0.05)
        if actual_num is None or expected_num is None:
            return {
                "is_correct": False,
                "marks_awarded": 0.0,
                "max_marks": max_marks,
                "evaluation_status": "evaluated",
                "feedback": f"Could not parse a numeric value. Expected {expected_num} {q.unit or ''} (+/- {tol}).".strip(),
            }
        diff = abs(actual_num - expected_num)
        is_ok = diff <= tol + 1e-9
        return {
            "is_correct": is_ok,
            "marks_awarded": max_marks if is_ok else 0.0,
            "max_marks": max_marks,
            "evaluation_status": "evaluated",
            "feedback": (
                f"Correct ({actual_num} {q.unit or ''} within +/-{tol} tolerance)."
                if is_ok
                else f"Submitted {actual_num} {q.unit or ''}; expected {expected_num} {q.unit or ''} (+/-{tol})."
            ).strip(),
        }

    if fmt == "written":
        is_ok, awarded, ev_status, fb = _evaluate_written_answer(q, submitted, allow_llm=allow_llm_grading)
        return {
            "is_correct": is_ok,
            "marks_awarded": awarded,
            "max_marks": max_marks,
            "evaluation_status": ev_status,
            "feedback": fb,
        }

    # MCQ / short_answer backward-compatible evaluation
    expected = (q.correct_answer or "").strip().casefold()
    actual = submitted.strip().casefold()
    if fmt == "short_answer" or q.question_type == "short_answer":
        is_ok = bool(expected and actual and (expected == actual or expected in actual))
    else:
        is_ok = bool(expected and actual and expected == actual)
    return {
        "is_correct": is_ok,
        "marks_awarded": max_marks if is_ok else 0.0,
        "max_marks": max_marks,
        "evaluation_status": "evaluated",
        "feedback": "Correct answer." if is_ok else f"Expected answer: {q.correct_answer}",
    }


def evaluate_assessment_submission(
    db: Session,
    user: User,
    *,
    assessment_id: int,
    answers: list[dict[str, Any]],
    time_taken_seconds: int = 0,
    category: str | None = None,
) -> dict[str, Any]:
    """Deterministically score Practical Assessments (numerical tolerance, rubric written, MCQ/short answer)."""
    assessment = db.get(Assessment, assessment_id)
    if not assessment:
        raise ValueError("Assessment not found")

    attempt = AssessmentAttempt(
        user_id=user.id,
        assessment_id=assessment_id,
        total_questions=len(answers),
        status="submitted",
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(attempt)
    db.flush()

    score = 0
    obtained_marks = 0.0
    max_marks_total = 0.0
    needs_review_any = False
    formats_seen: set[str] = set()
    weak_topics: list[str] = []
    breakdown: list[dict[str, Any]] = []

    for ans in answers:
        q = db.get(AssessmentQuestion, ans["question_id"])
        if not q or q.assessment_id != assessment_id:
            raise ValueError(f"Question {ans['question_id']} does not belong to assessment {assessment_id}")
        fmt = (getattr(q, "answer_format", None) or q.question_type or "mcq").lower()
        formats_seen.add(fmt)

        # Avoid calling external LLM during standard offline/fast deterministic grading unless configured
        res = _evaluate_single_question(q, ans["answer"], allow_llm_grading=False)
        is_correct = res["is_correct"]
        score += int(is_correct)
        obtained_marks += float(res["marks_awarded"])
        max_marks_total += float(res["max_marks"])
        if res["evaluation_status"] == "needs_review":
            needs_review_any = True

        if not is_correct:
            topic_label = getattr(q, "topic", None) or getattr(q, "subject", None) or q.question_type.replace("_", " ").title()
            if q.skill and q.skill.name:
                topic_label = q.skill.name
            if topic_label not in weak_topics:
                weak_topics.append(topic_label)

        db.add(
            AssessmentAnswer(
                attempt_id=attempt.id,
                question_id=q.id,
                answer=ans["answer"],
                is_correct=is_correct,
                marks_awarded=float(res["marks_awarded"]),
                max_marks=float(res["max_marks"]),
                evaluation_status=res["evaluation_status"],
                feedback=res["feedback"],
            )
        )
        breakdown.append(
            {
                "question_id": q.id,
                "question": q.question,
                "answer_format": fmt,
                "subject": getattr(q, "subject", None),
                "topic": getattr(q, "topic", None),
                "unit": getattr(q, "unit", None),
                "submitted_answer": ans["answer"],
                "correct_answer": q.correct_answer,
                "expected_numeric": getattr(q, "expected_numeric", None),
                "tolerance": getattr(q, "tolerance", None),
                "is_correct": is_correct,
                "marks_awarded": float(res["marks_awarded"]),
                "max_marks": float(res["max_marks"]),
                "evaluation_status": res["evaluation_status"],
                "feedback": res["feedback"],
                "explanation": q.explanation or "Review core engineering fundamentals for this topic.",
            }
        )

    attempt.score = score
    total = len(answers)
    percentage = round((obtained_marks / max_marks_total) * 100, 1) if max_marks_total > 0 else (
        round((score / total) * 100, 1) if total else 0.0
    )
    topic_name = assessment.title.split("—")[0].strip()
    resolved_cat = category or getattr(assessment, "assessment_mode", None) or "practical"
    answer_fmt_summary = next(iter(formats_seen)) if len(formats_seen) == 1 else "mixed"

    if percentage >= 80:
        feedback = f"Strong practical performance ({round(obtained_marks, 1)}/{round(max_marks_total, 1)} marks, {percentage}%)."
    elif weak_topics:
        feedback = (
            f"Scored {round(obtained_marks, 1)}/{round(max_marks_total, 1)} marks ({percentage}%). "
            f"Practice recommended in: {', '.join(weak_topics)}."
        )
    else:
        feedback = f"Scored {round(obtained_marks, 1)}/{round(max_marks_total, 1)} marks ({percentage}%)."
    if needs_review_any:
        feedback += " Written responses queued for instructor review."

    res_row = AssessmentResult(
        user_id=user.id,
        assessment_id=assessment_id,
        attempt_id=attempt.id,
        assessment_category=resolved_cat,
        topic=topic_name,
        score=score,
        total_questions=total,
        percentage=percentage,
        time_taken_seconds=time_taken_seconds,
        weak_topics_json=json.dumps(weak_topics),
        feedback_summary=feedback,
        branch_code=getattr(assessment, "branch_code", None),
        subject=getattr(assessment, "subject", None),
        difficulty=assessment.difficulty,
        answer_format=answer_fmt_summary,
        obtained_marks=round(obtained_marks, 2),
        max_marks=round(max_marks_total, 2),
        needs_review=needs_review_any,
    )
    db.add(res_row)
    db.commit()
    db.refresh(res_row)

    return {
        "result_id": res_row.id,
        "attempt_id": attempt.id,
        "assessment_id": assessment_id,
        "topic": topic_name,
        "branch_code": res_row.branch_code,
        "subject": res_row.subject,
        "answer_format": answer_fmt_summary,
        "score": score,
        "total_questions": total,
        "obtained_marks": res_row.obtained_marks,
        "max_marks": res_row.max_marks,
        "needs_review": res_row.needs_review,
        "percentage": percentage,
        "time_taken_seconds": time_taken_seconds,
        "weak_topics": weak_topics,
        "feedback_summary": feedback,
        "question_breakdown": breakdown,
        "created_at": res_row.created_at,
    }
