"""Agent 3: Gemini-powered Agentic Skill Analysis Agent with deterministic gap verification & fallback."""
from __future__ import annotations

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
    is_gemini_configured,
    run_gemini_function_calling,
)
from app.agents.specialized.job_prep_agent import resolve_job_role, serialize_job_role
from app.agents.student_context import PROFICIENCY_LABELS
from app.models.skill import Skill
from app.models.skill_gap import SkillGap
from app.models.user import User

logger = logging.getLogger("careerpilot.skill_analysis")

_SKILL_ANALYSIS_SYSTEM_INSTRUCTION = """You are the CareerPilot Skill Analysis Agent.
Your task is to conduct an autonomous, evidence-based skill-gap analysis for the authenticated student.

Operating rules:
1. You do NOT have the student's profile, skills, assessment history, or career requirements in advance. You MUST inspect them dynamically using the provided CareerPilot read-only tools.
2. Inspect tool responses carefully after every call before deciding what to call next:
   - Retrieve student profile, academic details, or recorded skills first if the student's skills or target role are unknown.
   - Retrieve career requirements / required skills for the target role (or branch-aligned suggestions if target role is missing).
   - Compare student skills or compute gaps using the career/skill tools.
   - When additional evidence is helpful (for example, checking whether assessment/quiz scores corroborate proficiency or reveal weak areas), call the assessment or quiz performance tools.
3. Never fabricate skills, proficiency levels, role requirements, or scores not observed in tool responses.
4. If a tool returns a validation error or reports found=false, inspect the error/message and adapt cleanly rather than guessing.
5. If essential student information (such as target job role, recorded technical skills, or academic department) is missing from the profile, report those missing fields clearly in `missing_profile_fields` and explain in `ai_summary` instead of inventing student background.

Return ONLY valid JSON (no surrounding markdown prose) matching this structure:
{
  "target_role": "<resolved target career/job role title, or empty string if missing>",
  "ai_summary": "<concise personalized skill-gap summary citing observed skills, priority gaps, assessment/quiz evidence if inspected, and actionable next steps>",
  "skill_recommendations": {
    "<Exact Skill Name>": "<tailored, concrete improvement guidance>"
  },
  "missing_profile_fields": ["<missing profile or skill field if any>"],
  "evidence_used": ["<concise label of tool evidence inspected>"]
}
"""


class _LLMSkillAnalysisSummary(BaseModel):
    target_role: str | None = None
    ai_summary: str = Field(min_length=1)
    skill_recommendations: dict[str, str] | None = None
    missing_profile_fields: list[str] = Field(default_factory=list)
    evidence_used: list[str] = Field(default_factory=list)


def _classify_priority(current_level: int, required_level: int, importance: int) -> str:
    gap = max(0, required_level - current_level)
    if gap == 0:
        return "low"
    if current_level == 0 and importance >= 4:
        return "critical"
    if gap >= 3:
        return "critical"
    if gap == 2 or importance == 5:
        return "high"
    return "medium"


def _can_invoke_gemini(client_override: Any | None) -> bool:
    """Return True when Gemini execution should run, respecting live-LLM disable hooks in tests."""
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    # Respect test harnesses (such as _disable_live_llm) that monkeypatch llm_client.is_llm_configured
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _build_skill_analysis_user_prompt(
    user: User,
    *,
    target_role: str | None,
    job_role_id: int | None,
) -> str:
    request_parts = [
        "Analyze the skill readiness and skill gaps for the authenticated CareerPilot student.",
    ]
    if target_role and target_role.strip():
        request_parts.append(f"Requested target career role: {target_role.strip()}")
    if job_role_id is not None:
        request_parts.append(f"Requested job_role_id: {job_role_id}")
    if not (target_role and target_role.strip()) and job_role_id is None:
        request_parts.append(
            "No explicit target_role was passed in this request. Inspect the student's profile and career goals "
            "to determine their target role (or identify what profile fields are missing)."
        )
    request_parts.append(
        "Use the read-only tools dynamically to gather all required evidence, verify gaps against the target career, "
        "inspect assessment/quiz performance if relevant, and output the structured JSON report."
    )
    return "\n".join(request_parts)


def _parse_agentic_analysis_json(raw_text: str) -> _LLMSkillAnalysisSummary | None:
    """Parse Gemini's final answer into `_LLMSkillAnalysisSummary` if valid JSON is present."""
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
        return _LLMSkillAnalysisSummary.model_validate(payload)
    except ValidationError:
        return None


def _detect_missing_profile_fields(
    student_ctx: dict[str, Any],
    *,
    requested_target_role: str | None,
    requested_job_role_id: int | None,
) -> list[str]:
    missing: list[str] = []
    if not student_ctx.get("skills"):
        missing.append("technical_skills")
    if not student_ctx.get("target_job_role") and not (requested_target_role and requested_target_role.strip()) and requested_job_role_id is None:
        missing.append("target_job_role")
    academic = student_ctx.get("academic") or {}
    if not academic.get("department"):
        missing.append("department")
    return missing


def _compute_deterministic_gap_report(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    target_role: str | None,
    job_role_id: int | None,
    fallback_title: str | None,
    persist_gaps: bool,
) -> tuple[Any, list[dict[str, Any]], list[str], list[str], list[str], float]:
    role = resolve_job_role(
        db,
        job_role_id=job_role_id,
        job_title=target_role,
        fallback_title=fallback_title,
    )
    role_data = serialize_job_role(role)
    required_items = role_data["required_skills"]
    skill_level_map: dict[str, int] = student_ctx.get("skill_level_map", {})

    # Refresh SkillGap rows only when explicitly permitted for DB sync
    if persist_gaps and role.career_id is not None:
        db.query(SkillGap).filter(
            SkillGap.user_id == user.id,
            SkillGap.career_id == role.career_id,
        ).delete(synchronize_session=False)

    gap_report: list[dict[str, Any]] = []
    missing_skills: list[str] = []
    needs_improvement: list[str] = []
    strong_skills: list[str] = []
    total_required = 0
    total_achieved = 0

    all_skills_by_name = {s.name.lower(): s for s in db.query(Skill).all()}

    for req in required_items:
        sk_name = req["skill"]
        req_level = int(req.get("required_level", 3))
        importance = int(req.get("importance", 3))
        cur_level = int(skill_level_map.get(sk_name.lower(), 0))
        gap_score = max(0, req_level - cur_level)
        priority = _classify_priority(cur_level, req_level, importance)

        total_required += req_level
        total_achieved += min(cur_level, req_level)

        if cur_level == 0:
            status = "missing"
            missing_skills.append(sk_name)
            rec = f"Start foundational {sk_name} modules (target level {req_level}/5)."
        elif gap_score > 0:
            status = "needs_improvement"
            needs_improvement.append(sk_name)
            rec = f"Advance {sk_name} from level {cur_level}/5 to {req_level}/5 through hands-on practice."
        else:
            status = "meets_target"
            strong_skills.append(sk_name)
            rec = f"Maintain {sk_name} proficiency ({cur_level}/5) with real-world problem solving."

        db_skill = all_skills_by_name.get(sk_name.lower())
        if persist_gaps and db_skill:
            db.add(
                SkillGap(
                    user_id=user.id,
                    career_id=role.career_id,
                    skill_id=db_skill.id,
                    current_level=cur_level,
                    target_level=req_level,
                    gap_score=gap_score,
                    priority=priority,
                    recommendation=rec,
                )
            )

        gap_report.append(
            {
                "skill_id": db_skill.id if db_skill else None,
                "skill_name": sk_name,
                "current_level": cur_level,
                "current_label": PROFICIENCY_LABELS.get(cur_level, "Not Started"),
                "required_level": req_level,
                "required_label": PROFICIENCY_LABELS.get(req_level, "Proficient"),
                "gap_score": gap_score,
                "priority": priority,
                "status": status,
                "recommendation": rec,
            }
        )

    if persist_gaps:
        db.commit()
    readiness_percent = round((total_achieved / total_required) * 100, 1) if total_required else 0.0
    return role, gap_report, missing_skills, needs_improvement, strong_skills, readiness_percent


def _build_deterministic_summary(
    role_title: str,
    readiness_percent: float,
    missing_skills: list[str],
    needs_improvement: list[str],
    missing_profile_fields: list[str],
) -> str:
    parts = [f"Readiness for {role_title} is {readiness_percent}%."]
    if missing_skills:
        parts.append(f"Priority missing skills to learn next: {', '.join(missing_skills)}.")
    else:
        parts.append("No core skills are completely missing.")
    if needs_improvement:
        parts.append(f"Skills requiring deeper practice: {', '.join(needs_improvement)}.")
    if missing_profile_fields:
        parts.append(
            f"Incomplete profile details ({', '.join(missing_profile_fields)}) may limit personalization; "
            "update your profile for more accurate career recommendations."
        )
    return " ".join(parts).strip()


def run_skill_analysis_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    target_role: str | None = None,
    job_role_id: int | None = None,
    use_llm: bool = True,
    persist_gaps: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run Gemini-powered agentic skill analysis with tool calling and deterministic fallback."""
    llm_client.configure_langsmith_env()

    engine_res: GeminiEngineResult | None = None
    parsed_summary: _LLMSkillAnalysisSummary | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        tools = get_tools_for_agent("skill_analysis_agent", db=db, role=user.role)
        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=f"skill-analysis-{uuid.uuid4().hex[:12]}",
            agent_name="skill_analysis_agent",
            cancelled_check=cancelled_check,
        )
        engine_res = run_gemini_function_calling(
            system_instruction=_SKILL_ANALYSIS_SYSTEM_INSTRUCTION,
            user_prompt=_build_skill_analysis_user_prompt(
                user,
                target_role=target_role,
                job_role_id=job_role_id,
            ),
            tools=tools,
            context=exec_ctx,
            max_iterations=max_iterations,
            max_tool_calls=max_tool_calls,
            max_duration_seconds=max_duration_seconds,
            client_override=client_override,
        )
        run_id = exec_ctx.execution_id

        if engine_res.ok:
            parsed_summary = _parse_agentic_analysis_json(engine_res.answer)
            if parsed_summary is not None:
                mode = engine_res.execution_mode
            elif engine_res.tool_calls_count > 0 and engine_res.answer.strip():
                parsed_summary = _LLMSkillAnalysisSummary(
                    ai_summary=engine_res.answer.strip(),
                    evidence_used=[t.tool_name for t in engine_res.tool_trace if t.status == "completed"],
                )
                mode = engine_res.execution_mode
            else:
                mode = "structured_fallback"
                fallback_reason = "unparseable_gemini_output"
        else:
            mode = "structured_fallback"
            fallback_reason = engine_res.error_reason or engine_res.execution_mode
    else:
        fallback_reason = "llm_disabled" if not use_llm else "gemini_not_configured"

    # Resolve target career conservatively from explicit input, profile context, or validated agent output
    effective_fallback_title = student_ctx.get("target_job_role") or (
        parsed_summary.target_role if parsed_summary and parsed_summary.target_role else None
    )
    role, gap_report, missing_skills, needs_improvement, strong_skills, readiness_percent = (
        _compute_deterministic_gap_report(
            db,
            user,
            student_ctx,
            target_role=target_role,
            job_role_id=job_role_id,
            fallback_title=effective_fallback_title,
            persist_gaps=persist_gaps,
        )
    )

    missing_profile_fields = _detect_missing_profile_fields(
        student_ctx,
        requested_target_role=target_role,
        requested_job_role_id=job_role_id,
    )

    if mode in {"gemini_agentic", "gemini_single_shot"} and parsed_summary is not None:
        ai_summary = parsed_summary.ai_summary
        if parsed_summary.skill_recommendations:
            rec_by_lower = {k.lower(): v for k, v in parsed_summary.skill_recommendations.items() if v}
            for item in gap_report:
                custom_rec = rec_by_lower.get(item["skill_name"].lower())
                if custom_rec:
                    item["recommendation"] = custom_rec
        if parsed_summary.missing_profile_fields:
            for field in parsed_summary.missing_profile_fields:
                if field not in missing_profile_fields:
                    missing_profile_fields.append(field)
    else:
        ai_summary = _build_deterministic_summary(
            role.title,
            readiness_percent,
            missing_skills,
            needs_improvement,
            missing_profile_fields,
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
        "model": engine_res.model if engine_res else None,
        "iterations": engine_res.iterations if engine_res else 0,
        "tool_calls_count": engine_res.tool_calls_count if engine_res else 0,
        "tools_called": [item["tool_name"] for item in tool_trace_payload],
        "tool_trace": tool_trace_payload,
        "retry_count": engine_res.retry_count if engine_res else 0,
        "duration_ms": engine_res.duration_ms if engine_res else 0,
        "token_usage": engine_res.token_usage if engine_res else {},
        "fallback_reason": fallback_reason,
        "missing_profile_fields": missing_profile_fields,
        "evidence_used": (
            parsed_summary.evidence_used
            if parsed_summary and parsed_summary.evidence_used
            else ["student_context_skills", "job_role_catalog"]
        ),
    }

    logger.info(
        "skill_analysis_agent completed user_id=%s role=%s mode=%s tool_calls=%s iterations=%s fallback_reason=%s",
        user.id,
        role.title,
        mode,
        agent_telemetry["tool_calls_count"],
        agent_telemetry["iterations"],
        fallback_reason,
    )

    return {
        "target_role": role.title,
        "existing_skills": student_ctx.get("skills", []),
        "missing_skills": missing_skills,
        "skills_needing_improvement": needs_improvement,
        "strong_skills": strong_skills,
        "gap_report": gap_report,
        "readiness_percent": readiness_percent,
        "ai_summary": ai_summary,
        "execution_mode": mode,
        "langsmith_run_id": run_id,
        "agent_telemetry": agent_telemetry,
    }
