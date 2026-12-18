"""Agent 1: Gemini-powered Agentic Job Preparation Agent with server-controlled approval & LangGraph resume."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable
import uuid

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.agents import llm_client
from app.agents.gemini_engine import GeminiEngineResult, is_gemini_configured
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads
from app.models.module2 import JobRole
from app.models.user import User
from app.services.approval_service import start_job_prep_checkpointed

logger = logging.getLogger("careerpilot.job_prep")

_JOB_PREP_SYSTEM_INSTRUCTION = """You are the CareerPilot Job Preparation Agent.
Your task is to generate an evidence-based, personalized job preparation plan and interview readiness strategy for the authenticated student.

Operating rules:
1. You do NOT have the student's profile, skills, skill gaps, career goals, role details, assessment history, or verified resources in advance. You MUST discover them dynamically using the provided CareerPilot tools.
2. Inspect tool responses carefully after each step before deciding your next action:
   - Inspect `get_authenticated_student_profile`, `get_student_career_goals`, or `get_student_skills` when you need the student's background, academic branch, recorded skills, or active target role.
   - Retrieve role requirements and interview/coding expectations using `get_career_requirements` and `get_career_required_skills`.
   - Identify missing or weak competencies using `identify_skill_gaps`.
   - Retrieve curated CareerPilot study resources using `get_job_preparation_resources` when recommending concrete materials.
   - Inspect `get_assessment_performance_summary` or `get_quiz_performance` when practical coding/aptitude evidence would sharpen your interview & preparation recommendations.
3. Never overwrite or modify the student's saved target job role (`update_student_career_goal`) unless the user request explicitly asks to save/update their career goal. Calling `update_student_career_goal` pauses execution for explicit student confirmation.
4. Never fabricate student skills, qualifications, assessment/quiz scores, job role requirements, or external URLs. Cite only facts observed in tool results.
5. If a requested job role is not found in the catalog (`found=false`) or student profile details are missing, explain that clearly in `student_readiness_note` and `missing_info` rather than inventing role requirements.

Return ONLY valid JSON (no surrounding markdown prose) matching this exact structure:
{
  "resolved_role_title": "<exact catalog job role title used, or empty string if unknown>",
  "student_readiness_note": "<concise personalized readiness summary grounded in observed skills, gaps, and any inspected assessment/quiz evidence>",
  "preparation_plan": [
    "<4 to 8 actionable, role-specific preparation steps prioritized around observed gaps and resources>"
  ],
  "interview_checklist": [
    "<4 to 8 concrete technical, coding, aptitude, and communication checklist items>"
  ],
  "missing_info": ["<missing profile fields or unmatched role warnings if any>"],
  "evidence_used": ["<tool/evidence names inspected>"]
}
"""


class _LLMJobPlan(BaseModel):
    resolved_role_title: str | None = None
    student_readiness_note: str = Field(min_length=1)
    preparation_plan: list[str] = Field(min_length=4, max_length=8)
    interview_checklist: list[str] = Field(min_length=4, max_length=8)
    missing_info: list[str] = Field(default_factory=list)
    evidence_used: list[str] = Field(default_factory=list)


def serialize_job_role(jr: JobRole) -> dict[str, Any]:
    return {
        "id": jr.id,
        "title": jr.title,
        "category": jr.category,
        "overview": jr.overview,
        "required_skills": safe_json_loads(jr.required_skills_json, []),
        "eligibility_requirements": jr.eligibility_requirements,
        "technical_interview_topics": safe_json_loads(jr.technical_interview_topics_json, []),
        "aptitude_topics": safe_json_loads(jr.aptitude_topics_json, []),
        "coding_requirements": jr.coding_requirements,
        "communication_requirements": jr.communication_requirements,
    }


def _match_role_by_title(all_roles: list[JobRole], title: str) -> JobRole | None:
    lowered = title.strip().lower()
    if not lowered:
        return None
    for role in all_roles:
        if role.title.lower() == lowered:
            return role
    for role in all_roles:
        if lowered in role.title.lower() or role.title.lower() in lowered:
            return role
    return None


def resolve_job_role(
    db: Session,
    *,
    job_role_id: int | None = None,
    job_title: str | None = None,
    fallback_title: str | None = None,
) -> JobRole:
    ensure_catalog_seeded(db)
    if job_role_id is not None:
        role = db.get(JobRole, job_role_id)
        if role:
            return role

    all_roles = db.query(JobRole).order_by(JobRole.id.asc()).all()
    for term in (job_title, fallback_title):
        if term and term.strip():
            matched = _match_role_by_title(all_roles, term)
            if matched is not None:
                return matched

    return all_roles[0]


def _inspect_role_resolution(
    db: Session,
    *,
    job_role_id: int | None,
    job_title: str | None,
    fallback_title: str | None,
    agent_suggested_title: str | None = None,
) -> tuple[JobRole, bool, list[str]]:
    """Resolve a catalog JobRole while recording unmatched requested roles or missing student targets."""
    ensure_catalog_seeded(db)
    all_roles = db.query(JobRole).order_by(JobRole.id.asc()).all()
    warnings: list[str] = []

    if job_role_id is not None:
        exact_by_id = db.get(JobRole, job_role_id)
        if exact_by_id is not None:
            return exact_by_id, True, warnings
        warnings.append(f"Requested job_role_id={job_role_id} was not found in the CareerPilot catalog.")

    if job_title and job_title.strip():
        matched = _match_role_by_title(all_roles, job_title)
        if matched is not None:
            return matched, True, warnings
        warnings.append(f"Requested job_title='{job_title.strip()}' did not match any catalog role.")

    for term in (fallback_title, agent_suggested_title):
        if term and term.strip():
            matched = _match_role_by_title(all_roles, term)
            if matched is not None:
                return matched, False if warnings else True, warnings

    if not fallback_title and not (job_title and job_title.strip()) and job_role_id is None:
        warnings.append("No target job role was configured in the student profile; defaulting to a baseline catalog role.")

    return all_roles[0], False if warnings else True, warnings


def _can_invoke_gemini(client_override: Any | None) -> bool:
    """Return True when Gemini execution should run, respecting live-LLM disable hooks in tests."""
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _build_job_prep_user_prompt(
    user: User,
    *,
    job_role_id: int | None,
    job_title: str | None,
    custom_focus: str | None,
) -> str:
    parts = [
        "Create a tailored job preparation plan and interview readiness strategy for the authenticated CareerPilot student.",
    ]
    if job_role_id is not None:
        parts.append(f"Requested job_role_id: {job_role_id}")
    if job_title and job_title.strip():
        parts.append(f"Requested job_title: {job_title.strip()}")
    if job_role_id is None and not (job_title and job_title.strip()):
        parts.append(
            "No explicit job role was supplied in this request. Inspect the student's profile and career goals first "
            "to determine their target career or recommend branch-aligned catalog roles."
        )
    if custom_focus and custom_focus.strip():
        parts.append(f"Student custom preparation focus: {custom_focus.strip()}")
    parts.append(
        "Use the provided tools dynamically to inspect the student's profile, skills, gaps, target career requirements, "
        "relevant resources, and assessment/quiz evidence where helpful, then return the structured JSON plan."
    )
    return "\n".join(parts)


def _parse_agentic_job_plan_json(raw_text: str) -> _LLMJobPlan | None:
    """Parse Gemini's final answer into `_LLMJobPlan` when valid JSON is returned."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()

    candidate = cleaned
    if not candidate.startswith("{"):
        match = re.search(r"\{.*\}", candidate, flags=re.DOTALL)
        if match:
            candidate = match.group(0)

    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    try:
        return _LLMJobPlan.model_validate(payload)
    except ValidationError:
        return None


def _detect_missing_student_info(student_ctx: dict[str, Any], role_warnings: list[str]) -> list[str]:
    missing: list[str] = []
    if not student_ctx.get("skills"):
        missing.append("technical_skills")
    if not student_ctx.get("explicit_target_role"):
        missing.append("target_job_role")
    academic = student_ctx.get("academic") or {}
    if not academic.get("department"):
        missing.append("department")
    missing.extend(role_warnings)
    return missing


def _build_deterministic_job_plan(
    role: JobRole,
    role_data: dict[str, Any],
    student_ctx: dict[str, Any],
    *,
    custom_focus: str | None,
    missing_info: list[str],
    approval_note: str | None = None,
) -> tuple[str, list[str], list[str]]:
    required_names = [r["skill"] for r in role_data["required_skills"]]
    student_skill_map = student_ctx.get("skill_level_map", {})
    matched = [s for s in required_names if s.lower() in student_skill_map]
    missing = [s for s in required_names if s.lower() not in student_skill_map]

    note_parts: list[str] = []
    if approval_note:
        note_parts.append(approval_note)
    note_parts.append(
        f"For {role.title}, you currently cover {len(matched)}/{len(required_names)} core skills"
        + (f" ({', '.join(matched)})." if matched else ".")
        + (
            f" Focus next on missing skills: {', '.join(missing)}."
            if missing
            else " You already meet baseline skill coverage—prioritize coding speed and mock interviews."
        )
    )
    if missing_info:
        note_parts.append(f"Notes: {' '.join(missing_info)}")
    readiness_note = " ".join(note_parts).strip()

    prep_plan = [
        f"Master core role foundations: {', '.join(missing[:3] or required_names[:3])}.",
        f"Study technical interview topics: {', '.join(role_data['technical_interview_topics'][:3])}.",
        f"Practice coding expectations: {role.coding_requirements}",
        f"Complete daily aptitude drills on: {', '.join(role_data['aptitude_topics'])}.",
        f"Build 1 portfolio project demonstrating {role.title} production architecture.",
        f"Rehearse communication rounds: {role.communication_requirements}",
    ]
    if custom_focus and custom_focus.strip():
        prep_plan.append(f"Dedicated custom focus block: {custom_focus.strip()}.")

    interview_checklist = [
        f"Review eligibility baseline: {role.eligibility_requirements}",
        *[
            f"Prepare concise explanations & examples for {topic}"
            for topic in role_data["technical_interview_topics"][:4]
        ],
    ]
    return readiness_note, prep_plan, interview_checklist


def _assemble_job_prep_response(
    *,
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    engine_res: GeminiEngineResult | None,
    mode: str,
    fallback_reason: str | None,
    pending_approval: dict[str, Any] | None,
    run_id: str | None,
    parsed_plan: _LLMJobPlan | None,
    job_role_id: int | None,
    job_title: str | None,
    custom_focus: str | None,
    goal_updated: bool,
) -> dict[str, Any]:
    fallback_title = student_ctx.get("explicit_target_role")
    if goal_updated and parsed_plan and parsed_plan.resolved_role_title:
        fallback_title = parsed_plan.resolved_role_title

    role, requested_role_found, role_warnings = _inspect_role_resolution(
        db,
        job_role_id=job_role_id,
        job_title=job_title,
        fallback_title=fallback_title or student_ctx.get("target_job_role"),
        agent_suggested_title=parsed_plan.resolved_role_title if parsed_plan else None,
    )
    role_data = serialize_job_role(role)
    missing_info = _detect_missing_student_info(student_ctx, role_warnings)

    if mode in {"gemini_agentic", "gemini_single_shot"} and parsed_plan is not None:
        readiness_note = parsed_plan.student_readiness_note
        prep_plan = list(parsed_plan.preparation_plan)
        interview_checklist = list(parsed_plan.interview_checklist)
        for note in parsed_plan.missing_info:
            if note and note not in missing_info:
                missing_info.append(note)
        if not requested_role_found and role_warnings:
            warning_prefix = " ".join(role_warnings)
            if warning_prefix.lower() not in readiness_note.lower():
                readiness_note = f"{warning_prefix} {readiness_note}".strip()
    else:
        approval_note = (
            "Student confirmation is required before updating your saved career goal."
            if mode == "approval_required"
            else None
        )
        readiness_note, prep_plan, interview_checklist = _build_deterministic_job_plan(
            role,
            role_data,
            student_ctx,
            custom_focus=custom_focus,
            missing_info=missing_info,
            approval_note=approval_note,
        )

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

    agent_telemetry: dict[str, Any] = {
        "execution_mode": mode,
        "engine_execution_mode": engine_res.execution_mode if engine_res else "deterministic_fallback",
        "is_agentic": mode == "gemini_agentic",
        "approval_required": mode == "approval_required",
        "goal_updated": goal_updated,
        "requested_role_found": requested_role_found,
        "model": engine_res.model if engine_res else None,
        "iterations": engine_res.iterations if engine_res else 0,
        "tool_calls_count": engine_res.tool_calls_count if engine_res else 0,
        "tools_called": [item["tool_name"] for item in tool_trace_payload],
        "tool_trace": tool_trace_payload,
        "retry_count": engine_res.retry_count if engine_res else 0,
        "duration_ms": engine_res.duration_ms if engine_res else 0,
        "token_usage": engine_res.token_usage if engine_res else {},
        "fallback_reason": fallback_reason,
        "missing_info": missing_info,
        "evidence_used": (
            parsed_plan.evidence_used
            if parsed_plan and parsed_plan.evidence_used
            else ["student_context", "job_role_catalog"]
        ),
    }

    logger.info(
        "job_preparation_agent completed user_id=%s role=%s mode=%s tool_calls=%s iterations=%s goal_updated=%s fallback_reason=%s",
        user.id,
        role.title,
        mode,
        agent_telemetry["tool_calls_count"],
        agent_telemetry["iterations"],
        goal_updated,
        fallback_reason,
    )

    return {
        "job_role": role_data,
        "student_readiness_note": readiness_note,
        "preparation_plan": prep_plan,
        "interview_checklist": interview_checklist,
        "execution_mode": mode,
        "langsmith_run_id": run_id,
        "pending_approval": pending_approval,
        "agent_telemetry": agent_telemetry,
    }


def finalize_resumed_job_prep_plan(
    *,
    db: Session,
    user: User,
    engine_res: GeminiEngineResult,
    execution_id: str,
    job_title: str | None = None,
    goal_updated: bool = True,
) -> dict[str, Any]:
    """Assemble final JobPreparationPlanOut after server-controlled LangGraph resume."""
    refreshed_ctx = load_student_context(db, user)
    parsed_plan: _LLMJobPlan | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None

    if engine_res.ok:
        parsed_plan = _parse_agentic_job_plan_json(engine_res.answer or "")
        if parsed_plan is not None:
            mode = engine_res.execution_mode
        else:
            mode = "structured_fallback"
            fallback_reason = "unparseable_gemini_output"
    else:
        mode = "structured_fallback"
        fallback_reason = engine_res.error_reason or engine_res.execution_mode

    return _assemble_job_prep_response(
        db=db,
        user=user,
        student_ctx=refreshed_ctx,
        engine_res=engine_res,
        mode=mode,
        fallback_reason=fallback_reason,
        pending_approval=None,
        run_id=execution_id,
        parsed_plan=parsed_plan,
        job_role_id=None,
        job_title=job_title,
        custom_focus=None,
        goal_updated=goal_updated,
    )


def run_job_preparation_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    job_role_id: int | None = None,
    job_title: str | None = None,
    custom_focus: str | None = None,
    use_llm: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
    checkpoint_db_path: str | None = None,
) -> dict[str, Any]:
    """Run Gemini-powered agentic job preparation with LangGraph SQLite checkpoint interrupt gating."""
    llm_client.configure_langsmith_env()

    engine_res: GeminiEngineResult | None = None
    parsed_plan: _LLMJobPlan | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    pending_approval: dict[str, Any] | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        tools = get_tools_for_agent("job_preparation_agent", db=db, role=user.role)
        execution_id = f"job-prep-{uuid.uuid4().hex[:12]}"
        run_id = execution_id
        try:
            engine_res, public_pending = start_job_prep_checkpointed(
                db=db,
                user=user,
                tools=tools,
                execution_id=execution_id,
                system_instruction=_JOB_PREP_SYSTEM_INSTRUCTION,
                user_prompt=_build_job_prep_user_prompt(
                    user,
                    job_role_id=job_role_id,
                    job_title=job_title,
                    custom_focus=custom_focus,
                ),
                job_role_id=job_role_id,
                job_title=job_title,
                custom_focus=custom_focus,
                max_iterations=max_iterations,
                max_tool_calls=max_tool_calls,
                max_duration_seconds=max_duration_seconds,
                client_override=client_override,
                cancelled_check=cancelled_check,
                checkpoint_db_path=checkpoint_db_path,
            )
            if engine_res.execution_mode == "approval_required" and public_pending is not None:
                mode = "approval_required"
                pending_approval = public_pending
                fallback_reason = engine_res.error_reason
            elif engine_res.ok:
                parsed_plan = _parse_agentic_job_plan_json(engine_res.answer or "")
                if parsed_plan is not None:
                    mode = engine_res.execution_mode
                else:
                    mode = "structured_fallback"
                    fallback_reason = "unparseable_gemini_output"
            else:
                mode = "structured_fallback"
                fallback_reason = engine_res.error_reason or engine_res.execution_mode
        except Exception as exc:
            db.rollback()
            mode = "structured_fallback"
            pending_approval = None
            fallback_reason = f"checkpoint_persistence_failed:{exc.__class__.__name__}"
            logger.warning(
                "job_preparation_checkpoint_failure user_id=%s execution_id=%s err=%s",
                user.id,
                execution_id,
                exc.__class__.__name__,
            )
    else:
        fallback_reason = "llm_disabled" if not use_llm else "gemini_not_configured"

    return _assemble_job_prep_response(
        db=db,
        user=user,
        student_ctx=student_ctx,
        engine_res=engine_res,
        mode=mode,
        fallback_reason=fallback_reason,
        pending_approval=pending_approval,
        run_id=run_id,
        parsed_plan=parsed_plan,
        job_role_id=job_role_id,
        job_title=job_title,
        custom_focus=custom_focus,
        goal_updated=False,
    )
