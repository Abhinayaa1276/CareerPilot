"""Central CareerPilot LangGraph Orchestration Agent coordinating all 8 specialized agents."""
from __future__ import annotations

import json
import time
from typing import Any, Literal, TypedDict
import uuid

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import configure_langsmith_env, invoke_structured_llm, is_llm_configured
from app.agents.specialized.daily_assessment_agent import run_daily_assessment_agent
from app.agents.specialized.daily_quiz_agent import run_daily_quiz_agent
from app.agents.specialized.exam_prep_agent import run_exam_preparation_agent
from app.agents.specialized.job_prep_agent import run_job_preparation_agent
from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.specialized.roadmap_agent import run_roadmap_generation_agent
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.specialized.skill_development_agent import run_skill_development_agent
from app.agents.student_context import load_student_context
from app.models.module2 import AgentExecutionLog
from app.models.user import User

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


class _LLMRoutingDecision(BaseModel):
    intent: str
    selected_agents: list[str] = Field(min_length=1, max_length=4)


class _LLMSynthesizedGuidance(BaseModel):
    guidance_summary: str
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
    agent_outputs: dict[str, Any]
    execution_trace: list[dict[str, Any]]
    guidance_summary: str
    recommended_next_actions: list[str]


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
    if any(k in q for k in ("quiz", "daily practice", "mcq")):
        return "daily_quiz", ["daily_quiz_agent"]
    if any(k in q for k in ("assessment", "evaluate", "mock test", "test me")):
        return "daily_assessment", ["daily_assessment_agent"]
    if any(k in q for k in ("gate", "gre", "cat", "exam", "aptitude", "placement test")):
        return "exam_preparation", ["exam_preparation_agent", "progress_tracking_agent"]
    if any(k in q for k in ("gap", "missing skill", "compare skill", "skill analysis")):
        return "skill_analysis", ["skill_analysis_agent", "progress_tracking_agent"]
    if any(k in q for k in ("learn ", "develop ", "tutorial", "topic", "practice exercise")):
        return "skill_development", ["skill_analysis_agent", "skill_development_agent"]
    if any(k in q for k in ("roadmap", "study plan", "week", "phase")):
        return "roadmap_generation", ["skill_analysis_agent", "roadmap_generation_agent", "progress_tracking_agent"]
    if any(k in q for k in ("progress", "analytics", "weak", "score", "momentum")):
        return "progress_tracking", ["progress_tracking_agent"]
    if any(k in q for k in ("job", "developer", "engineer", "analyst", "scientist", "interview", "career")):
        return "job_preparation", ["job_preparation_agent", "skill_analysis_agent", "progress_tracking_agent"]

    # Balanced career guidance fallback without triggering heavy generation agents unnecessarily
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
) -> dict[str, Any]:
    """Execute the LangGraph central orchestration agent and log every specialized step."""
    langsmith_enabled = configure_langsmith_env()
    orchestration_id = f"orch-{uuid.uuid4().hex[:12]}"

    def load_context_node(state: OrchestratorState) -> OrchestratorState:
        ctx = load_student_context(db, user)
        return {"student_ctx": ctx, "agent_outputs": {}, "execution_trace": []}

    def route_intent_node(state: OrchestratorState) -> OrchestratorState:
        det_intent, det_agents = _select_agents_deterministic(state["query"], state["goal_type"])

        # Let LLM refine routing for free-form queries while enforcing explicit goal_type overrides
        if state["goal_type"] == "auto":
            llm_route, _, _ = invoke_structured_llm(
                system_prompt=(
                    "You are the CareerPilot Orchestration Router. Pick ONLY the minimal subset of "
                    f"agents needed from {ALL_SPECIALIZED_AGENTS} (1 to 3 agents max)."
                ),
                user_prompt=(
                    f"Student Goal: {state['student_ctx'].get('target_job_role')}\n"
                    f"Query: {state['query']}\n"
                    "Return intent and selected_agents."
                ),
                schema_model=_LLMRoutingDecision,
                run_name="orchestrator_routing",
            )
            if llm_route is not None:
                valid_agents = [a for a in llm_route.selected_agents if a in ALL_SPECIALIZED_AGENTS]
                if valid_agents:
                    return {
                        "intent": llm_route.intent,
                        "selected_agents": valid_agents,
                        "pending_agents": list(valid_agents),
                    }

        return {
            "intent": det_intent,
            "selected_agents": det_agents,
            "pending_agents": list(det_agents),
        }

    def _run_and_record(
        state: OrchestratorState,
        agent_name: str,
        fn,
    ) -> OrchestratorState:
        started = time.perf_counter()
        outputs = dict(state.get("agent_outputs") or {})
        trace = list(state.get("execution_trace") or [])
        pending = [a for a in (state.get("pending_agents") or []) if a != agent_name]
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
            summary = f"{agent_name} completed ({mode})."
        except Exception as exc:
            status = "failed"
            err_msg = str(exc)
            outputs[agent_name] = {"error": err_msg}
            summary = f"{agent_name} failed: {exc.__class__.__name__}"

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
        db.add(
            AgentExecutionLog(
                user_id=user.id,
                orchestration_id=state["orchestration_id"],
                agent_name=agent_name,
                intent=state.get("intent", "auto"),
                selected_agents_json=json.dumps(state.get("selected_agents", [])),
                execution_mode=mode,
                status=status,
                latency_ms=latency_ms,
                input_summary=state["query"][:400],
                output_summary=summary,
                error_message=err_msg,
                langsmith_run_id=run_id,
            )
        )
        db.commit()
        return {
            "agent_outputs": outputs,
            "execution_trace": trace,
            "pending_agents": pending,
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
                use_llm=is_llm_configured(),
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
            ),
        )

    def progress_node(state: OrchestratorState) -> OrchestratorState:
        return _run_and_record(
            state,
            "progress_tracking_agent",
            lambda: run_progress_tracking_agent(db, user, state["student_ctx"]),
        )

    def synthesize_node(state: OrchestratorState) -> OrchestratorState:
        outputs = state.get("agent_outputs") or {}
        selected = state.get("selected_agents") or []

        compact_facts: list[str] = []
        next_actions: list[str] = []
        if "job_preparation_agent" in outputs:
            jp = outputs["job_preparation_agent"]
            compact_facts.append(jp.get("student_readiness_note", ""))
            next_actions.extend((jp.get("preparation_plan") or [])[:2])
        if "exam_preparation_agent" in outputs:
            ep = outputs["exam_preparation_agent"]
            compact_facts.append(ep.get("evaluation_guidance", ""))
            next_actions.append(f"Review topic plan for {ep.get('exam', {}).get('name', 'target exam')}.")
        if "skill_analysis_agent" in outputs:
            sa = outputs["skill_analysis_agent"]
            compact_facts.append(sa.get("ai_summary", ""))
            if sa.get("missing_skills"):
                next_actions.append(f"Close top missing skills: {', '.join(sa['missing_skills'][:3])}.")
        if "skill_development_agent" in outputs:
            sd = outputs["skill_development_agent"]
            compact_facts.append(f"Prepared {sd.get('total_count', 0)} learning modules for {sd.get('skill_name')}.")
            next_actions.append(f"Complete module 1 for {sd.get('skill_name')} and mark it done.")
        if "roadmap_generation_agent" in outputs:
            rm = outputs["roadmap_generation_agent"]
            compact_facts.append(f"Generated roadmap: {rm.get('title')} ({len(rm.get('phases', []))} phases).")
            next_actions.append(f"Start {rm.get('learning_phase', 'Phase 1')} tasks in Personalized Roadmap.")
        if "daily_assessment_agent" in outputs:
            da = outputs["daily_assessment_agent"]
            compact_facts.append(f"Prepared assessment '{da.get('title')}' with {len(da.get('questions', []))} questions.")
            next_actions.append("Submit the Daily Assessment to record your baseline score.")
        if "daily_quiz_agent" in outputs:
            dq = outputs["daily_quiz_agent"]
            compact_facts.append(f"Generated quiz '{dq.get('title')}' on {dq.get('topic')}.")
            next_actions.append("Complete today's Daily Quiz for instant explanations.")
        if "progress_tracking_agent" in outputs:
            pt = outputs["progress_tracking_agent"]
            compact_facts.append(pt.get("summary", {}).get("recommendation_summary", ""))
            next_actions.extend((pt.get("recommendations") or [])[:2])

        llm_syn, syn_mode, syn_run_id = invoke_structured_llm(
            system_prompt=(
                "You are the CareerPilot Orchestration Agent synthesizing specialized agent findings "
                "for an authenticated student. Keep guidance factual, cohesive, and concise."
            ),
            user_prompt=(
                f"Student: {state['student_ctx']['student_name']}\n"
                f"Intent: {state.get('intent')} | Agents Executed: {selected}\n"
                f"Findings: {compact_facts}\n"
                "Return guidance_summary and 2-4 recommended_next_actions."
            ),
            schema_model=_LLMSynthesizedGuidance,
            run_name="orchestrator_synthesis",
        )

        if llm_syn is not None:
            summary_text = llm_syn.guidance_summary
            final_actions = llm_syn.recommended_next_actions
        else:
            summary_text = " ".join(f for f in compact_facts if f).strip() or (
                f"Coordinated {', '.join(selected)} for {state['student_ctx']['student_name']}."
            )
            final_actions = list(dict.fromkeys(a for a in next_actions if a))[:4] or [
                "Review your active Skill Analysis and Roadmap tabs."
            ]

        db.add(
            AgentExecutionLog(
                user_id=user.id,
                orchestration_id=state["orchestration_id"],
                agent_name="orchestration_agent",
                intent=state.get("intent", "auto"),
                selected_agents_json=json.dumps(selected),
                execution_mode=syn_mode,
                status="completed",
                latency_ms=0,
                input_summary=state["query"][:400],
                output_summary=summary_text[:400],
                langsmith_run_id=syn_run_id,
            )
        )
        db.commit()
        return {
            "guidance_summary": summary_text,
            "recommended_next_actions": final_actions,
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
        "selected_agents": final_state.get("selected_agents", []),
        "student_snapshot": final_state.get("student_ctx", {}),
        "guidance_summary": final_state.get("guidance_summary", ""),
        "recommended_next_actions": final_state.get("recommended_next_actions", []),
        "agent_outputs": final_state.get("agent_outputs", {}),
        "execution_trace": final_state.get("execution_trace", []),
        "langsmith_enabled": langsmith_enabled,
    }
