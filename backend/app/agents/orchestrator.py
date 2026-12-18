"""Central CareerPilot LangGraph Orchestration Agent coordinating all 8 specialized agents."""
from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, Literal, TypedDict
import uuid

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents import llm_client
from app.agents.gemini_engine import generate_gemini_structured, is_gemini_configured
from app.agents.specialized.daily_assessment_agent import run_daily_assessment_agent
from app.agents.specialized.daily_quiz_agent import run_daily_quiz_agent
from app.agents.specialized.exam_prep_agent import run_exam_preparation_agent
from app.agents.specialized.job_prep_agent import run_job_preparation_agent
from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.specialized.roadmap_agent import run_roadmap_generation_agent
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.specialized.skill_development_agent import run_skill_development_agent
from app.agents.student_context import load_student_context
from app.core.config import settings
from app.models.module2 import AgentExecutionLog
from app.models.user import User

logger = logging.getLogger("careerpilot.orchestrator")

ALL_SPECIALIZED_AGENTS = [
    "job_preparation_agent",
    "exam_preparation_agent",
    "skill_analysis_agent",
    "skill_development_agent",
    "roadmap_generation_agent",
    "daily_assessment_agent",
    "daily_quiz_agent",
    "progress_tracking_agent",
]

MAX_ORCHESTRATED_STEPS = 5


class _LLMRoutingDecision(BaseModel):
    intent: str = Field(min_length=2, max_length=80)
    selected_agents: list[str] = Field(min_length=1, max_length=4)
    rationale: str | None = Field(default=None, max_length=300)


class _LLMSynthesizedGuidance(BaseModel):
    guidance_summary: str = Field(min_length=5, max_length=1200)
    recommended_next_actions: list[str] = Field(min_length=2, max_length=5)


class OrchestratorState(TypedDict, total=False):
    orchestration_id: str
    query: str
    goal_type: str
    target_role: str | None
    target_skill: str | None
    target_exam: str | None
    difficulty: str | None
    student_ctx: dict[str, Any]
    intent: str
    selected_agents: list[str]
    pending_agents: list[str]
    executed_agents: list[str]
    failed_agents: list[str]
    pending_approval: dict[str, Any] | None
    halted_status: str | None
    missing_info: list[str]
    agent_outputs: dict[str, Any]
    execution_trace: list[dict[str, Any]]
    guidance_summary: str
    recommended_next_actions: list[str]
    overall_status: str
    overall_execution_mode: str


def _can_invoke_gemini(client_override: Any | None) -> bool:
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _sanitize_student_snapshot_for_prompt(student_ctx: dict[str, Any]) -> dict[str, Any]:
    """Return PII-free student summary safe to include in Gemini orchestrator prompts."""
    academic = student_ctx.get("academic") or {}
    return {
        "department": academic.get("department"),
        "degree": academic.get("degree"),
        "specialization": academic.get("specialization"),
        "skill_level": student_ctx.get("skill_level"),
        "target_job_role": student_ctx.get("target_job_role"),
        "career_goal": student_ctx.get("career_goal"),
        "preferred_domain": student_ctx.get("preferred_domain"),
        "skills_count": len(student_ctx.get("skills") or []),
        "roadmap_count": student_ctx.get("roadmap_count", 0),
    }


def _select_agents_deterministic(
    query: str,
    goal_type: str,
) -> tuple[str, list[str]]:
    """Select only the specialized agents needed for the student's request."""
    if goal_type != "auto":
        mapping: dict[str, tuple[str, list[str]]] = {
            "job_preparation": (
                "job_preparation",
                ["job_preparation_agent", "skill_analysis_agent", "roadmap_generation_agent", "progress_tracking_agent"],
            ),
            "exam_preparation": (
                "exam_preparation",
                ["exam_preparation_agent", "progress_tracking_agent"],
            ),
            "skill_analysis": (
                "skill_analysis",
                ["skill_analysis_agent", "progress_tracking_agent"],
            ),
            "skill_development": (
                "skill_development",
                ["skill_analysis_agent", "skill_development_agent", "roadmap_generation_agent"],
            ),
            "roadmap_generation": (
                "roadmap_generation",
                ["skill_analysis_agent", "roadmap_generation_agent", "progress_tracking_agent"],
            ),
            "daily_assessment": (
                "daily_assessment",
                ["daily_assessment_agent"],
            ),
            "daily_quiz": (
                "daily_quiz",
                ["daily_quiz_agent"],
            ),
            "progress_tracking": (
                "progress_tracking",
                ["progress_tracking_agent"],
            ),
        }
        if goal_type in mapping:
            return mapping[goal_type]

    q = query.lower()
    has_quiz = any(k in q for k in ("quiz", "daily practice", "mcq"))
    has_assess = any(k in q for k in ("assessment", "evaluate", "mock test", "test me"))
    if has_quiz and has_assess:
        return "assessment_and_quiz", ["daily_assessment_agent", "daily_quiz_agent"]
    if has_quiz:
        return "daily_quiz", ["daily_quiz_agent"]
    if has_assess:
        return "daily_assessment", ["daily_assessment_agent"]

    has_gap = any(k in q for k in ("gap", "missing skill", "compare skill", "skill analysis"))
    has_roadmap = any(k in q for k in ("roadmap", "study plan", "week", "phase"))
    if has_gap and has_roadmap:
        return "roadmap_generation", ["skill_analysis_agent", "roadmap_generation_agent"]
    if any(k in q for k in ("gate", "gre", "cat", "exam", "aptitude", "placement test")):
        return "exam_preparation", ["exam_preparation_agent", "progress_tracking_agent"]
    if has_gap:
        return "skill_analysis", ["skill_analysis_agent", "progress_tracking_agent"]
    if any(k in q for k in ("learn ", "develop ", "learning plan", "weak skill", "tutorial", "topic", "practice exercise")):
        return "skill_development", ["skill_analysis_agent", "skill_development_agent"]
    if has_roadmap:
        return "roadmap_generation", ["skill_analysis_agent", "roadmap_generation_agent", "progress_tracking_agent"]
    if any(k in q for k in ("progress", "analytics", "weak", "score", "momentum", "how much")):
        return "progress_tracking", ["progress_tracking_agent"]
    if any(k in q for k in ("job", "developer", "engineer", "analyst", "scientist", "interview", "career")):
        return "job_preparation", ["job_preparation_agent", "skill_analysis_agent", "progress_tracking_agent"]

    return "career_guidance", ["skill_analysis_agent", "progress_tracking_agent"]


def run_orchestration_workflow(
    db: Session,
    user: User,
    *,
    query: str,
    goal_type: str = "auto",
    target_role: str | None = None,
    target_skill: str | None = None,
    target_exam: str | None = None,
    difficulty: str | None = None,
    require_approval: bool = False,
    use_llm: bool = True,
    client_override: Any | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
    checkpoint_db_path: str | None = None,
) -> dict[str, Any]:
    """Execute the LangGraph central orchestration agent across CareerPilot's 8 specialized agents."""
    langsmith_enabled = llm_client.configure_langsmith_env() and bool(settings.LANGSMITH_API_KEY)
    orchestration_id = f"orch-{uuid.uuid4().hex[:12]}"
    deadline = time.monotonic() + float(
        max_duration_seconds if max_duration_seconds is not None else settings.AGENT_EXECUTION_TIMEOUT_SECONDS
    )

    def load_context_node(state: OrchestratorState) -> OrchestratorState:
        ctx = load_student_context(db, user)
        missing: list[str] = []
        acad = ctx.get("academic") or {}
        if not acad.get("department"):
            missing.append("department")
        if not (ctx.get("explicit_target_role") or target_role):
            missing.append("target_job_role")
        if not (ctx.get("skills") or []):
            missing.append("recorded_skills")
        return {
            "student_ctx": ctx,
            "agent_outputs": {},
            "execution_trace": [],
            "executed_agents": [],
            "failed_agents": [],
            "pending_approval": None,
            "halted_status": None,
            "missing_info": missing,
        }

    def route_intent_node(state: OrchestratorState) -> OrchestratorState:
        if cancelled_check and cancelled_check():
            return {
                "intent": state.get("goal_type", "auto"),
                "selected_agents": [],
                "pending_agents": [],
                "halted_status": "cancelled",
            }

        det_intent, det_agents = _select_agents_deterministic(state["query"], state["goal_type"])

        # For free-form ("auto") queries, allow Gemini structured routing while preserving bounds & deduplication
        if state["goal_type"] == "auto" and use_llm and _can_invoke_gemini(client_override):
            safe_snap = _sanitize_student_snapshot_for_prompt(state["student_ctx"])
            gem_res = generate_gemini_structured(
                system_instruction=(
                    "You are the CareerPilot Multi-Agent Orchestrator Router. "
                    f"Select ONLY the minimal ordered subset of agents (1 to 4 agents) from {ALL_SPECIALIZED_AGENTS} "
                    "needed to answer the student's request cleanly."
                ),
                user_prompt=(
                    f"Academic Profile Summary: {json.dumps(safe_snap)}\n"
                    f"Explicit Target Role: {state.get('target_role') or 'None'}\n"
                    f"Explicit Target Skill: {state.get('target_skill') or 'None'}\n"
                    f"Explicit Target Exam: {state.get('target_exam') or 'None'}\n"
                    f"Student Request: {state['query']}\n"
                    "Return JSON with intent and ordered selected_agents."
                ),
                schema_model=_LLMRoutingDecision,
                client_override=client_override,
            )
            if gem_res.ok and gem_res.structured_output:
                raw_list = gem_res.structured_output.get("selected_agents") or []
                deduped = list(dict.fromkeys(a for a in raw_list if a in ALL_SPECIALIZED_AGENTS))[:MAX_ORCHESTRATED_STEPS]
                if deduped:
                    return {
                        "intent": str(gem_res.structured_output.get("intent") or det_intent),
                        "selected_agents": deduped,
                        "pending_agents": list(deduped),
                    }

        deduped_det = list(dict.fromkeys(det_agents))[:MAX_ORCHESTRATED_STEPS]
        return {
            "intent": det_intent,
            "selected_agents": deduped_det,
            "pending_agents": list(deduped_det),
        }

    def _run_and_record(
        state: OrchestratorState,
        agent_name: str,
        fn: Callable[[], dict[str, Any]],
    ) -> OrchestratorState:
        started = time.perf_counter()
        outputs = dict(state.get("agent_outputs") or {})
        trace = list(state.get("execution_trace") or [])
        executed = list(state.get("executed_agents") or [])
        failed = list(state.get("failed_agents") or [])
        pending = [a for a in (state.get("pending_agents") or []) if a != agent_name]
        selected = list(state.get("selected_agents") or [])
        pending_approval = state.get("pending_approval")
        halted_status = state.get("halted_status")

        # Duplicate execution prevention
        if agent_name in executed:
            return {"pending_agents": pending}

        if cancelled_check and cancelled_check():
            return {"pending_agents": [], "halted_status": "cancelled"}

        if time.monotonic() >= deadline:
            return {"pending_agents": [], "halted_status": "partial" if outputs else "failed"}

        status = "completed"
        err_msg = None
        mode = "structured_fallback"
        run_id = None
        summary = ""

        try:
            result = fn()
            outputs[agent_name] = result
            mode = result.get("execution_mode", "structured_fallback")
            run_id = result.get("langsmith_run_id")

            # Preserve LangGraph/approval pauses cleanly without marking overall task completed
            if mode == "approval_required" and result.get("pending_approval"):
                status = "waiting_for_approval"
                pending_approval = result["pending_approval"]
                halted_status = "waiting_for_approval"
                pending = []  # Halt remaining downstream steps until confirmation completes
                summary = f"{agent_name} paused pending student approval."
            else:
                summary = f"{agent_name} completed ({mode})."
        except Exception as exc:
            status = "failed"
            err_msg = f"{exc.__class__.__name__}: {exc}"
            outputs[agent_name] = {"error": err_msg}
            failed.append(agent_name)
            summary = f"{agent_name} failed: {exc.__class__.__name__}"

        executed.append(agent_name)
        latency_ms = int((time.perf_counter() - started) * 1000)
        trace.append(
            {
                "agent_name": agent_name,
                "status": status,
                "execution_mode": mode,
                "latency_ms": latency_ms,
                "summary": summary,
            }
        )

        # Dynamic adaptive coordination on auto queries: if skill_analysis revealed a missing skill
        # and student requested learning/practice without skill_development_agent scheduled, schedule it once.
        if (
            agent_name == "skill_analysis_agent"
            and status == "completed"
            and not halted_status
            and state.get("goal_type") == "auto"
            and "skill_development_agent" not in executed
            and "skill_development_agent" not in pending
            and len(executed) + len(pending) < MAX_ORCHESTRATED_STEPS
            and any(k in state["query"].lower() for k in ("learn", "improve", "close gap", "weak skill"))
            and (outputs[agent_name].get("missing_skills") or [])
        ):
            pending.insert(0, "skill_development_agent")
            if "skill_development_agent" not in selected:
                selected.append("skill_development_agent")

        try:
            db.add(
                AgentExecutionLog(
                    user_id=user.id,
                    orchestration_id=state["orchestration_id"],
                    agent_name=agent_name,
                    intent=state.get("intent", "auto"),
                    selected_agents_json=json.dumps(selected),
                    execution_mode=mode,
                    status=status,
                    latency_ms=latency_ms,
                    input_summary=state["query"][:400],
                    output_summary=summary[:400],
                    error_message=err_msg[:300] if err_msg else None,
                    langsmith_run_id=run_id,
                )
            )
            db.commit()
        except Exception:
            db.rollback()

        return {
            "selected_agents": selected,
            "agent_outputs": outputs,
            "execution_trace": trace,
            "executed_agents": executed,
            "failed_agents": failed,
            "pending_agents": pending,
            "pending_approval": pending_approval,
            "halted_status": halted_status,
        }

    def job_prep_node(state: OrchestratorState) -> OrchestratorState:
        gap_out = (state.get("agent_outputs") or {}).get("skill_analysis_agent", {})
        missing = gap_out.get("missing_skills") or []
        focus = state["query"]
        if missing:
            focus = f"{focus} | Priority gaps: {', '.join(missing[:4])}"
        return _run_and_record(
            state,
            "job_preparation_agent",
            lambda: run_job_preparation_agent(
                db,
                user,
                state["student_ctx"],
                job_title=state.get("target_role"),
                custom_focus=focus,
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
                checkpoint_db_path=checkpoint_db_path,
            ),
        )

    def exam_prep_node(state: OrchestratorState) -> OrchestratorState:
        return _run_and_record(
            state,
            "exam_preparation_agent",
            lambda: run_exam_preparation_agent(
                db,
                user,
                state["student_ctx"],
                exam_name=state.get("target_exam") or state["query"],
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
            ),
        )

    def skill_analysis_node(state: OrchestratorState) -> OrchestratorState:
        return _run_and_record(
            state,
            "skill_analysis_agent",
            lambda: run_skill_analysis_agent(
                db,
                user,
                state["student_ctx"],
                target_role=state.get("target_role"),
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
            ),
        )

    def skill_dev_node(state: OrchestratorState) -> OrchestratorState:
        skill = state.get("target_skill")
        if not skill:
            gap_out = (state.get("agent_outputs") or {}).get("skill_analysis_agent", {})
            missing = gap_out.get("missing_skills") or []
            skill = missing[0] if missing else "Python"
        diff = state.get("difficulty") if state.get("difficulty") in {"beginner", "intermediate", "advanced"} else "beginner"
        return _run_and_record(
            state,
            "skill_development_agent",
            lambda: run_skill_development_agent(
                db,
                user,
                state["student_ctx"],
                skill_name=skill,
                level=diff,
                target_role=state.get("target_role"),
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
            ),
        )

    def roadmap_node(state: OrchestratorState) -> OrchestratorState:
        is_skill = state.get("goal_type") == "skill_development" or bool(state.get("target_skill") and not state.get("target_role"))
        r_type = "skill_development" if is_skill else "job_preparation"
        target = state.get("target_skill") if is_skill else state.get("target_role")
        return _run_and_record(
            state,
            "roadmap_generation_agent",
            lambda: run_roadmap_generation_agent(
                db,
                user,
                state["student_ctx"],
                roadmap_type=r_type,
                target=target,
                use_llm=use_llm,
                require_approval=require_approval,
                client_override=client_override,
                cancelled_check=cancelled_check,
                checkpoint_db_path=checkpoint_db_path,
            ),
        )

    def daily_assessment_node(state: OrchestratorState) -> OrchestratorState:
        diff = state.get("difficulty") if state.get("difficulty") in {"beginner", "intermediate", "advanced"} else "intermediate"
        return _run_and_record(
            state,
            "daily_assessment_agent",
            lambda: run_daily_assessment_agent(
                db,
                user,
                state["student_ctx"],
                topic=state.get("target_skill") or state.get("target_role"),
                job_role=state.get("target_role") or state["student_ctx"].get("target_job_role"),
                difficulty=diff,
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
            ),
        )

    def daily_quiz_node(state: OrchestratorState) -> OrchestratorState:
        diff = state.get("difficulty") if state.get("difficulty") in {"easy", "medium", "hard"} else "medium"
        return _run_and_record(
            state,
            "daily_quiz_agent",
            lambda: run_daily_quiz_agent(
                db,
                user,
                state["student_ctx"],
                topic=state.get("target_skill") or state.get("target_role"),
                difficulty=diff,
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
            ),
        )

    def progress_node(state: OrchestratorState) -> OrchestratorState:
        return _run_and_record(
            state,
            "progress_tracking_agent",
            lambda: run_progress_tracking_agent(
                db,
                user,
                state["student_ctx"],
                use_llm=use_llm,
                client_override=client_override,
                cancelled_check=cancelled_check,
            ),
        )

    def synthesize_node(state: OrchestratorState) -> OrchestratorState:
        outputs = state.get("agent_outputs") or {}
        selected = state.get("selected_agents") or []
        executed = state.get("executed_agents") or []
        failed = state.get("failed_agents") or []
        pending_approval = state.get("pending_approval")
        halted_status = state.get("halted_status")

        # Determine honest completion state
        if halted_status == "cancelled":
            overall_status = "cancelled"
        elif pending_approval is not None or halted_status == "waiting_for_approval":
            overall_status = "waiting_for_approval"
        elif executed and len(failed) == len(executed):
            overall_status = "failed"
        elif failed or halted_status == "partial":
            overall_status = "partial"
        else:
            overall_status = "completed"

        compact_facts: list[str] = []
        next_actions: list[str] = []
        if "job_preparation_agent" in outputs and "error" not in outputs["job_preparation_agent"]:
            jp = outputs["job_preparation_agent"]
            compact_facts.append(jp.get("student_readiness_note", ""))
            next_actions.extend((jp.get("preparation_plan") or [])[:2])
        if "exam_preparation_agent" in outputs and "error" not in outputs["exam_preparation_agent"]:
            ep = outputs["exam_preparation_agent"]
            compact_facts.append(ep.get("evaluation_guidance", ""))
            next_actions.append(f"Review topic plan for {ep.get('exam', {}).get('name', 'target exam')}.")
        if "skill_analysis_agent" in outputs and "error" not in outputs["skill_analysis_agent"]:
            sa = outputs["skill_analysis_agent"]
            compact_facts.append(sa.get("ai_summary", ""))
            if sa.get("missing_skills"):
                next_actions.append(f"Close top missing skills: {', '.join(sa['missing_skills'][:3])}.")
        if "skill_development_agent" in outputs and "error" not in outputs["skill_development_agent"]:
            sd = outputs["skill_development_agent"]
            compact_facts.append(f"Prepared {sd.get('total_count', 0)} learning modules for {sd.get('skill_name')}.")
            next_actions.append(f"Complete module 1 for {sd.get('skill_name')} and mark it done.")
        if "roadmap_generation_agent" in outputs and "error" not in outputs["roadmap_generation_agent"]:
            rm = outputs["roadmap_generation_agent"]
            compact_facts.append(f"Prepared roadmap: {rm.get('title')} ({len(rm.get('phases', []))} phases).")
            next_actions.append(f"Start {rm.get('learning_phase', 'Phase 1')} tasks in Personalized Roadmap.")
        if "daily_assessment_agent" in outputs and "error" not in outputs["daily_assessment_agent"]:
            da = outputs["daily_assessment_agent"]
            compact_facts.append(f"Prepared assessment '{da.get('title')}' with {len(da.get('questions', []))} questions.")
            next_actions.append("Submit the Daily Assessment to record your baseline score.")
        if "daily_quiz_agent" in outputs and "error" not in outputs["daily_quiz_agent"]:
            dq = outputs["daily_quiz_agent"]
            compact_facts.append(f"Generated quiz '{dq.get('title')}' on {dq.get('topic')}.")
            next_actions.append("Complete today's Daily Quiz for instant explanations.")
        if "progress_tracking_agent" in outputs and "error" not in outputs["progress_tracking_agent"]:
            pt = outputs["progress_tracking_agent"]
            compact_facts.append(pt.get("summary", {}).get("recommendation_summary", ""))
            next_actions.extend((pt.get("recommendations") or [])[:2])

        if pending_approval:
            action_lbl = pending_approval.get("action_label") or pending_approval.get("tool_name")
            compact_facts.append(f"Confirmation required before applying: {action_lbl}.")
            next_actions.insert(0, f"Confirm or reject pending action '{action_lbl}' to continue.")

        syn_mode = "structured_fallback"
        summary_text = ""
        final_actions: list[str] = []

        if overall_status not in {"cancelled", "failed", "waiting_for_approval"} and use_llm and _can_invoke_gemini(client_override):
            gem_syn = generate_gemini_structured(
                system_instruction=(
                    "You are the CareerPilot Orchestration Agent synthesizing specialized agent findings "
                    "for the authenticated student. Keep guidance factual, cohesive, and grounded in executed findings."
                ),
                user_prompt=(
                    f"Academic Snapshot: {json.dumps(_sanitize_student_snapshot_for_prompt(state['student_ctx']))}\n"
                    f"Intent: {state.get('intent')} | Agents Executed: {executed} | Failed: {failed}\n"
                    f"Findings: {compact_facts}\n"
                    "Return guidance_summary and 2-4 recommended_next_actions."
                ),
                schema_model=_LLMSynthesizedGuidance,
                client_override=client_override,
            )
            if gem_syn.ok and gem_syn.structured_output:
                syn_mode = gem_syn.execution_mode
                summary_text = str(gem_syn.structured_output.get("guidance_summary") or "").strip()
                final_actions = list(gem_syn.structured_output.get("recommended_next_actions") or [])

        if not summary_text:
            summary_text = " ".join(f for f in compact_facts if f).strip() or (
                f"Orchestration status '{overall_status}' for {', '.join(executed) or 'requested workflow'}."
            )
        if not final_actions:
            final_actions = list(dict.fromkeys(a for a in next_actions if a))[:4] or [
                "Review your active Skill Analysis and Roadmap tabs."
            ]

        agent_modes = [tr.get("execution_mode") for tr in (state.get("execution_trace") or [])]
        if overall_status == "waiting_for_approval":
            overall_mode = "approval_required"
        elif overall_status == "cancelled":
            overall_mode = "cancelled"
        elif overall_status == "failed":
            overall_mode = "failed"
        elif overall_status == "partial":
            overall_mode = "partial"
        elif any(m == "gemini_agentic" for m in agent_modes):
            overall_mode = "gemini_agentic"
        elif syn_mode == "gemini_single_shot" or any(m == "gemini_single_shot" for m in agent_modes):
            overall_mode = "gemini_single_shot"
        else:
            overall_mode = "structured_fallback"

        try:
            db.add(
                AgentExecutionLog(
                    user_id=user.id,
                    orchestration_id=state["orchestration_id"],
                    agent_name="orchestration_agent",
                    intent=state.get("intent", "auto"),
                    selected_agents_json=json.dumps(selected),
                    execution_mode=overall_mode,
                    status=overall_status,
                    latency_ms=0,
                    input_summary=state["query"][:400],
                    output_summary=summary_text[:400],
                )
            )
            db.commit()
        except Exception:
            db.rollback()

        return {
            "guidance_summary": summary_text,
            "recommended_next_actions": final_actions,
            "overall_status": overall_status,
            "overall_execution_mode": overall_mode,
        }

    def dispatch_next(
        state: OrchestratorState,
    ) -> Literal[
        "job_preparation_agent",
        "exam_preparation_agent",
        "skill_analysis_agent",
        "skill_development_agent",
        "roadmap_generation_agent",
        "daily_assessment_agent",
        "daily_quiz_agent",
        "progress_tracking_agent",
        "synthesize",
    ]:
        if state.get("halted_status") or state.get("pending_approval") is not None:
            return "synthesize"
        if len(state.get("executed_agents") or []) >= MAX_ORCHESTRATED_STEPS:
            return "synthesize"
        pending = state.get("pending_agents") or []
        if not pending:
            return "synthesize"
        nxt = pending[0]
        if nxt in ALL_SPECIALIZED_AGENTS:
            return nxt  # type: ignore[return-value]
        return "synthesize"

    workflow = StateGraph(OrchestratorState)
    workflow.add_node("load_context", load_context_node)
    workflow.add_node("route_intent", route_intent_node)
    workflow.add_node("job_preparation_agent", job_prep_node)
    workflow.add_node("exam_preparation_agent", exam_prep_node)
    workflow.add_node("skill_analysis_agent", skill_analysis_node)
    workflow.add_node("skill_development_agent", skill_dev_node)
    workflow.add_node("roadmap_generation_agent", roadmap_node)
    workflow.add_node("daily_assessment_agent", daily_assessment_node)
    workflow.add_node("daily_quiz_agent", daily_quiz_node)
    workflow.add_node("progress_tracking_agent", progress_node)
    workflow.add_node("synthesize", synthesize_node)

    workflow.set_entry_point("load_context")
    workflow.add_edge("load_context", "route_intent")
    routing_map = {name: name for name in ALL_SPECIALIZED_AGENTS}
    routing_map["synthesize"] = "synthesize"

    workflow.add_conditional_edges("route_intent", dispatch_next, routing_map)
    for agent_name in ALL_SPECIALIZED_AGENTS:
        workflow.add_conditional_edges(agent_name, dispatch_next, routing_map)
    workflow.add_edge("synthesize", END)

    compiled = workflow.compile()
    final_state = compiled.invoke(
        {
            "orchestration_id": orchestration_id,
            "query": query.strip(),
            "goal_type": goal_type,
            "target_role": target_role,
            "target_skill": target_skill,
            "target_exam": target_exam,
            "difficulty": difficulty,
        }
    )

    return {
        "orchestration_id": orchestration_id,
        "intent": final_state.get("intent", goal_type),
        "status": final_state.get("overall_status", "completed"),
        "execution_mode": final_state.get("overall_execution_mode", "structured_fallback"),
        "selected_agents": final_state.get("selected_agents", []),
        "student_snapshot": final_state.get("student_ctx", {}),
        "guidance_summary": final_state.get("guidance_summary", ""),
        "recommended_next_actions": final_state.get("recommended_next_actions", []),
        "agent_outputs": final_state.get("agent_outputs", {}),
        "execution_trace": final_state.get("execution_trace", []),
        "pending_approval": final_state.get("pending_approval"),
        "missing_info": final_state.get("missing_info", []),
        "telemetry": {
            "executed_agents": final_state.get("executed_agents", []),
            "failed_agents": final_state.get("failed_agents", []),
            "langsmith_enabled": langsmith_enabled,
        },
        "langsmith_enabled": langsmith_enabled,
    }
