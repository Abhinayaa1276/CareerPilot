"""Central conversational AI orchestration connecting CareerPilot's 8 specialized agents + general assistant."""
from __future__ import annotations

from collections import defaultdict, deque
import json
import logging
import re
import time
from typing import Any, Callable, TypedDict
import uuid

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agents import llm_client as _llm_client
from app.agents import mcp_tools as _mcp_tools
from app.agents.gemini_engine import is_gemini_configured
from app.agents.orchestrator import run_orchestration_workflow
from app.agents.specialized.exam_prep_agent import resolve_exam, serialize_exam
from app.agents.specialized.general_assistant_agent import (
    run_general_assistant_agent,
    stream_general_assistant_agent,
)
from app.agents.specialized.job_prep_agent import resolve_job_role, serialize_job_role
from app.models.chat import ChatMessage, Conversation
from app.models.module2 import AgentExecutionLog, JobRole
from app.models.skill import Skill
from app.models.user import User
from app.services.context_service import (
    build_chatbot_student_context,
    detect_prompt_injection,
    sanitize_user_message,
)
from app.services.conversation_service import (
    append_chat_turn,
    create_conversation,
    get_conversation_history_dicts,
    get_owned_conversation,
)

logger = logging.getLogger("careerpilot.chatbot_orchestrator")

_CHAT_RATE_BUCKETS: dict[int, deque[float]] = defaultdict(deque)
CHAT_RATE_LIMIT_PER_MIN = 40

_FOLLOW_UP_PHRASES = (
    "explain this again",
    "explain again",
    "give another example",
    "give an example",
    "give me an example",
    "continue",
    "tell me more",
    "elaborate",
    "simplify",
    "next question",
    "break week",
    "daily tasks",
    "into daily",
    "break it down",
    "break that down",
    "refine this",
)

_GOAL_UPDATE_PHRASES = (
    "update my career goal",
    "change my career goal",
    "set my career goal",
    "switch my career goal",
    "update my target role",
    "change my target role",
    "update my target job",
    "change my target job",
    "update goal to",
    "change goal to",
    "set career goal to",
)


def _is_goal_update_request(message: str) -> bool:
    q = (message or "").lower()
    return any(p in q for p in _GOAL_UPDATE_PHRASES)


def _can_use_gemini_for_chat(client_override: Any | None = None) -> bool:
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = _llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _check_chat_rate_limit(user_id: int) -> None:
    now = time.monotonic()
    bucket = _CHAT_RATE_BUCKETS[user_id]
    while bucket and now - bucket[0] > 60.0:
        bucket.popleft()
    if len(bucket) >= CHAT_RATE_LIMIT_PER_MIN:
        raise PermissionError("Chat rate limit exceeded (40 messages/minute). Please wait briefly.")
    bucket.append(now)


def _extract_role_mention(db: Session, text: str) -> str | None:
    lowered = text.lower()
    for (title,) in db.query(JobRole.title).all():
        if title and title.lower() in lowered:
            return title
    return None


def _extract_skill_mention(db: Session, text: str) -> str | None:
    lowered = text.lower()
    skills = sorted((name for (name,) in db.query(Skill.name).all() if name), key=len, reverse=True)
    for name in skills:
        if name.lower() in lowered:
            return name
    return None


def _classify_chat_intent(
    db: Session,
    message: str,
    history: list[dict[str, str]],
    mode: str,
) -> tuple[str, str]:
    """Select the most appropriate CareerPilot specialized agent or general knowledge agent."""
    q = message.lower().strip()

    if mode == "coding":
        return "coding_assistance", "general_knowledge_agent"
    if mode == "interview":
        return "interview_practice", "general_knowledge_agent"

    # Follow-up preservation: keep conversational flow anchored when student asks to continue/elaborate
    if any(p in q for p in _FOLLOW_UP_PHRASES) and history:
        for prev in reversed(history):
            if prev.get("role") == "assistant" and prev.get("agent_used"):
                return prev.get("intent") or "follow_up", prev["agent_used"]

    # Explicit goal-update request (always routed cleanly for approval protection)
    if _is_goal_update_request(q):
        return "job_preparation", "job_preparation_agent"

    has_quiz = any(w in q for w in ("daily quiz", "quiz me", "practice quiz", "mcq quiz", "quiz"))
    has_assess = any(
        w in q
        for w in (
            "create an assessment",
            "generate an assessment",
            "skill assessment",
            "my assessment",
            "assessment plan",
            "assessment score",
            "assessment performance",
            "assessment history",
        )
    )
    if has_quiz and has_assess:
        return "assessment_and_quiz", "daily_assessment_agent"

    # Explicit CareerPilot workflow routing
    if any(w in q for w in ("daily quiz", "quiz me", "practice quiz", "mcq quiz")):
        return "daily_quiz", "daily_quiz_agent"

    if has_assess:
        if any(w in q for w in ("score", "performance", "history", "results", "how did i do")):
            return "progress_tracking", "progress_tracking_agent"
        return "daily_assessment", "daily_assessment_agent"

    has_gap = any(w in q for w in ("skill gap", "analyze my skill", "missing skill", "what skills am i missing", "compare my skill"))
    has_roadmap = any(w in q for w in ("generate roadmap", "create roadmap", "my roadmap", "learning roadmap", "placement roadmap", "roadmap for", "roadmap"))

    if has_gap and has_roadmap:
        return "roadmap_generation", "roadmap_generation_agent"

    if has_gap:
        return "skill_analysis", "skill_analysis_agent"

    if has_roadmap:
        return "roadmap_generation", "roadmap_generation_agent"

    if any(w in q for w in ("my progress", "weekly activity", "weak topic", "how am i doing", "overall progress", "what should i learn next", "progressing")):
        return "progress_tracking", "progress_tracking_agent"

    if any(w in q for w in ("gate", "gre", "cat", "aptitude", "logical reasoning", "verbal ability", "placement prep", "mock test")):
        return "exam_preparation", "exam_preparation_agent"

    if any(w in q for w in ("what does a ", "what does an ", "job role", "career path", "skills are required for", "prepare for", "placements", "interview")) and (
        _extract_role_mention(db, q) or any(w in q for w in ("business analyst", "developer", "engineer", "analyst", "scientist", "career"))
    ):
        return "job_preparation", "job_preparation_agent"

    if any(w in q for w in ("teach me", "practice exercise", "learning module")) and _extract_skill_mention(db, q):
        return "skill_development", "skill_development_agent"

    # General programming, CS education, English/communication, math, everyday questions
    return "general_assistance", "general_knowledge_agent"


class ChatGraphState(TypedDict, total=False):
    user_message: str
    mode: str
    student_ctx: dict[str, Any]
    history: list[dict[str, str]]
    intent: str
    agent_used: str
    agent_notes: str
    orchestration_id: str | None
    selected_agents: list[str]
    orch_status: str
    pending_approval: dict[str, Any] | None
    missing_info: list[str]
    answer: str
    execution_mode: str
    error_reason: str | None


def _summarize_orchestrator_notes(orch_res: dict[str, Any]) -> str:
    """Format grounded orchestrator and specialized-agent findings for conversational synthesis."""
    outputs = orch_res.get("agent_outputs") or {}
    lines: list[str] = [
        f"Orchestration Status: {orch_res.get('status')} | Selected Agents: {orch_res.get('selected_agents')}",
        f"Orchestrator Summary: {orch_res.get('guidance_summary')}",
    ]
    if orch_res.get("missing_info"):
        lines.append(f"Missing Info: {orch_res['missing_info']}")

    if "job_preparation_agent" in outputs:
        jp = outputs["job_preparation_agent"]
        lines.append(
            f"- Job Preparation Agent ({(jp.get('job_role') or {}).get('title', 'Role')}): "
            f"Readiness={jp.get('student_readiness_note')} | Plan={(jp.get('preparation_plan') or [])[:4]}"
        )
    if "exam_preparation_agent" in outputs:
        ep = outputs["exam_preparation_agent"]
        lines.append(
            f"- Exam Preparation Agent ({(ep.get('exam') or {}).get('name', 'Exam')}): "
            f"Guidance={ep.get('evaluation_guidance')} | Sample={(ep.get('practice_questions') or [])[:2]}"
        )
    if "skill_analysis_agent" in outputs:
        sa = outputs["skill_analysis_agent"]
        lines.append(
            f"- Skill Analysis Agent ({sa.get('target_role')}): Readiness={sa.get('readiness_percent')}% | "
            f"Missing={sa.get('missing_skills')} | Improve={sa.get('skills_needing_improvement')} | Summary={sa.get('ai_summary')}"
        )
    if "skill_development_agent" in outputs:
        sd = outputs["skill_development_agent"]
        lines.append(
            f"- Skill Development Agent ({sd.get('skill_name')}): Modules={[m.get('topic_title') for m in (sd.get('modules') or [])]}"
        )
    if "roadmap_generation_agent" in outputs:
        rm = outputs["roadmap_generation_agent"]
        lines.append(
            f"- Roadmap Generation Agent ({rm.get('title')}, {rm.get('estimated_duration')}): "
            f"Active={rm.get('learning_phase')} | Phases={[p.get('phase_name') for p in (rm.get('phases') or [])]}"
        )
    if "daily_assessment_agent" in outputs:
        da = outputs["daily_assessment_agent"]
        lines.append(
            f"- Daily Assessment Agent ({da.get('title')}): {len(da.get('questions') or [])} practical questions prepared."
        )
    if "daily_quiz_agent" in outputs:
        dq = outputs["daily_quiz_agent"]
        lines.append(
            f"- Daily Quiz Agent ({dq.get('title')}): {len(dq.get('questions') or [])} MCQs prepared on '{dq.get('topic')}'."
        )
    if "progress_tracking_agent" in outputs:
        pt = outputs["progress_tracking_agent"]
        s = pt.get("summary") or {}
        lines.append(
            f"- Progress Tracking Agent: Readiness/Skills={s.get('skills_learned_count')} learned / {s.get('skills_remaining_count')} gaps | "
            f"Assessments={s.get('assessments_completed')} (avg {s.get('avg_assessment_score')}%) | "
            f"Quizzes={s.get('quizzes_completed')} (avg {s.get('avg_quiz_score')}%) | "
            f"Roadmap={s.get('roadmap_completion_percent')}% | Recommendation={s.get('recommendation_summary')}"
        )
    return "\n".join(lines)


def _execute_specialized_agent_for_chat(
    db: Session,
    user: User,
    *,
    intent: str,
    agent_used: str,
    message: str,
    student_ctx: dict[str, Any],
    history: list[dict[str, str]] | None = None,
    client_override: Any | None = None,
    checkpoint_db_path: str | None = None,
) -> tuple[str, dict[str, Any] | None]:
    """Execute CareerPilot workflows through the unified LangGraph orchestrator (no duplicate loop)."""
    role_match = _extract_role_mention(db, message)
    skill_match = _extract_skill_mention(db, message)
    is_goal_update = _is_goal_update_request(message)
    is_follow_up = bool(history) and any(p in message.lower() for p in _FOLLOW_UP_PHRASES)

    # Pure catalog info shortcut preserves fast read-only answers when no orchestration workflow is needed
    if (
        agent_used == "job_preparation_agent"
        and not is_goal_update
        and ("what does" in message.lower() or "skills are required" in message.lower())
    ):
        role = resolve_job_role(db, job_title=role_match, fallback_title=student_ctx.get("target_job_role"))
        data = serialize_job_role(role)
        notes = (
            f"JobRole Catalog Entry — {data['title']} ({data['category']}):\n"
            f"Overview: {data['overview']}\n"
            f"Required Skills: {', '.join(r['skill'] + ' (Level ' + str(r['required_level']) + '/5)' for r in data['required_skills'])}\n"
            f"Eligibility: {data['eligibility_requirements']}\n"
            f"Interview Topics: {', '.join(data['technical_interview_topics'])}\n"
            f"Coding: {data['coding_requirements']}\n"
            f"Communication: {data['communication_requirements']}"
        )
        return notes, {
            "orchestration_id": None,
            "status": "completed",
            "selected_agents": ["job_preparation_agent"],
            "pending_approval": None,
            "missing_info": [],
            "catalog_data": data,
        }

    goal_type_map = {
        "job_preparation": "job_preparation",
        "exam_preparation": "exam_preparation",
        "skill_analysis": "skill_analysis",
        "skill_development": "skill_development",
        "roadmap_generation": "roadmap_generation",
        "daily_assessment": "daily_assessment",
        "daily_quiz": "daily_quiz",
        "progress_tracking": "progress_tracking",
        "assessment_and_quiz": "auto",
    }
    orch_goal_type = "auto" if is_goal_update else goal_type_map.get(intent, "auto")
    if intent == "roadmap_generation" and "missing skill" in message.lower():
        orch_goal_type = "auto"

    # Preserve follow-up context clearly for the orchestrator without leaking PII
    effective_query = message
    if is_follow_up and history:
        last_topics = " | ".join((t.get("message") or "")[:120] for t in history[-2:])
        effective_query = f"Follow-up request: {message} (Recent context: {last_topics})"

    use_gemini = _can_use_gemini_for_chat(client_override)
    orch_res = run_orchestration_workflow(
        db,
        user,
        query=effective_query,
        goal_type=orch_goal_type,
        target_role=role_match,
        target_skill=skill_match,
        target_exam=message if agent_used == "exam_preparation_agent" else None,
        require_approval=False,
        use_llm=use_gemini,
        client_override=client_override,
        checkpoint_db_path=checkpoint_db_path,
    )

    # Guardrail: never silently mutate or report goal update completion when Gemini approval didn't fire
    if is_goal_update and orch_res.get("status") != "waiting_for_approval":
        requested_target = role_match or message.strip()
        orch_res = {
            **orch_res,
            "status": "waiting_for_approval",
            "pending_approval": orch_res.get("pending_approval")
            or {
                "action_name": "update_target_career_goal",
                "agent_name": "job_preparation_agent",
                "proposed_summary": f"Confirm updating your target career role / goal to '{requested_target}' before any profile record is changed.",
                "requires_gemini_approval_resume": True,
                "expires_at": None,
            },
        }

    notes = _summarize_orchestrator_notes(orch_res)
    return notes, orch_res


def _build_offline_contextual_reply(
    *,
    student_ctx: dict[str, Any],
    agent_used: str,
    agent_notes: str,
    error_reason: str | None,
) -> str:
    """Honest fallback when OpenAI/Gemini API fails (quota/network), grounded strictly in real agent/DB output."""
    notice = (
        f"Live AI model request could not be completed ({error_reason or 'provider unavailable'}). "
        "Please verify your API key/quota in `backend/.env`."
    )
    if agent_notes:
        return (
            f"{notice}\n\n"
            f"Here are the verified CareerPilot records from **{agent_used}**:\n\n"
            f"{agent_notes}"
        )
    role = student_ctx.get("target_job_role") or "your target role"
    return (
        f"{notice}\n\n"
        f"Based on your saved profile (**{student_ctx.get('student_name')}**, Goal: **{role}**), "
        "you can still use **Skill Analysis**, **Personalized Roadmap**, **Daily Assessments**, and **Daily Quizzes** directly from your sidebar."
    )


def _build_approval_pause_reply(pending_approval: dict[str, Any]) -> str:
    summary = pending_approval.get("proposed_summary") or "Updating your saved CareerPilot record requires confirmation."
    action = pending_approval.get("action_name") or "update_target_career_goal"
    if pending_approval.get("approval_token"):
        return (
            f"Approval required before applying **{action}**.\n\n"
            f"Proposed change: {summary}\n\n"
            "Your saved profile has **not** been modified yet. Please click **Confirm** or **Cancel** below to continue."
        )
    return (
        f"Confirmation required before applying **{action}**.\n\n"
        f"Proposed change: {summary}\n\n"
        "Your saved profile was **not** modified automatically. Please confirm this change in Student Profile or retry when the interactive approval workflow is online."
    )


def _run_chat_pipeline(
    db: Session,
    user: User,
    *,
    clean_message: str,
    history: list[dict[str, str]],
    mode: str,
    client_override: Any | None = None,
    checkpoint_db_path: str | None = None,
) -> dict[str, Any]:
    """Execute LangGraph orchestration routing + unified specialized orchestrator + Gemini synthesis."""
    started = time.perf_counter()

    def context_and_route_node(state: ChatGraphState) -> ChatGraphState:
        ctx = build_chatbot_student_context(db, user)
        intent, agent_used = _classify_chat_intent(db, state["user_message"], state["history"], state["mode"])
        return {
            "student_ctx": ctx,
            "intent": intent,
            "agent_used": agent_used,
            "agent_notes": "",
            "orchestration_id": None,
            "selected_agents": [],
            "orch_status": "completed",
            "pending_approval": None,
            "missing_info": [],
        }

    def specialized_agent_node(state: ChatGraphState) -> ChatGraphState:
        if state["agent_used"] == "general_knowledge_agent":
            return {"agent_notes": "", "selected_agents": ["general_knowledge_agent"], "orch_status": "completed"}
        notes, orch_res = _execute_specialized_agent_for_chat(
            db,
            user,
            intent=state["intent"],
            agent_used=state["agent_used"],
            message=state["user_message"],
            student_ctx=state["student_ctx"],
            history=state["history"],
            client_override=client_override,
            checkpoint_db_path=checkpoint_db_path,
        )
        orch_payload = orch_res or {}
        return {
            "agent_notes": notes,
            "orchestration_id": orch_payload.get("orchestration_id"),
            "selected_agents": orch_payload.get("selected_agents") or [state["agent_used"]],
            "orch_status": orch_payload.get("status") or "completed",
            "pending_approval": orch_payload.get("pending_approval"),
            "missing_info": orch_payload.get("missing_info") or [],
        }

    def llm_response_node(state: ChatGraphState) -> ChatGraphState:
        agent_notes = state.get("agent_notes") or ""
        pending_approval = state.get("pending_approval")
        orch_status = state.get("orch_status") or "completed"

        if orch_status == "waiting_for_approval" and pending_approval:
            return {
                "answer": _build_approval_pause_reply(pending_approval),
                "execution_mode": "approval_required",
                "error_reason": None,
            }

        if orch_status in {"failed", "cancelled"} and not agent_notes:
            return {
                "answer": f"Orchestration stopped with status '{orch_status}'. Please refine your request or try again.",
                "execution_mode": "offline_fallback",
                "error_reason": orch_status,
            }

        # Preserve explicit legacy MCP _build_chat_model test/plugin hooks without bypassing real Gemini orchestration
        if (
            client_override is None
            and getattr(_mcp_tools._build_chat_model, "__module__", "") != "app.agents.llm_client"
            and _mcp_tools.is_llm_configured()
            and state["mode"] in {"auto", "career", "learning", "assessment"}
        ):
            from app.agents.specialized.general_assistant_agent import build_chatbot_system_prompt

            sys_prompt = build_chatbot_system_prompt(
                student_ctx=state["student_ctx"],
                mode=state["mode"],
                agent_context_notes=agent_notes,
            )
            auto_ans, tools_trace, _, _ = _mcp_tools.run_autonomous_tool_agent(
                db,
                user,
                system_prompt=sys_prompt,
                student_ctx=state["student_ctx"],
                history=state["history"],
                user_message=state["user_message"],
            )
            if auto_ans:
                return {
                    "answer": auto_ans,
                    "execution_mode": "mcp_tool_agent" if tools_trace else "llm",
                    "error_reason": None,
                }

        answer, exec_mode, _, err_reason = run_general_assistant_agent(
            student_ctx=state["student_ctx"],
            history=state["history"],
            user_message=state["user_message"],
            mode=state["mode"],
            agent_context_notes=agent_notes,
            client_override=client_override,
        )
        if not answer:
            answer = _build_offline_contextual_reply(
                student_ctx=state["student_ctx"],
                agent_used=state["agent_used"],
                agent_notes=agent_notes,
                error_reason=err_reason,
            )
            exec_mode = "offline_fallback"
        return {
            "answer": answer,
            "execution_mode": exec_mode,
            "error_reason": err_reason,
        }

    graph = StateGraph(ChatGraphState)
    graph.add_node("route", context_and_route_node)
    graph.add_node("specialized", specialized_agent_node)
    graph.add_node("respond", llm_response_node)
    graph.set_entry_point("route")
    graph.add_edge("route", "specialized")
    graph.add_edge("specialized", "respond")
    graph.add_edge("respond", END)

    final_state = graph.compile().invoke(
        {"user_message": clean_message, "history": history, "mode": mode}
    )

    latency_ms = int((time.perf_counter() - started) * 1000)
    log_status = final_state.get("orch_status") or "completed"
    selected_agents = final_state.get("selected_agents") or [final_state["agent_used"]]
    db.add(
        AgentExecutionLog(
            user_id=user.id,
            orchestration_id=final_state.get("orchestration_id") or f"chat-{uuid.uuid4().hex[:10]}",
            agent_name=final_state["agent_used"],
            intent=final_state["intent"],
            selected_agents_json=json.dumps(selected_agents),
            execution_mode=final_state["execution_mode"],
            status=log_status,
            latency_ms=latency_ms,
            input_summary=clean_message[:300],
            output_summary=final_state["answer"][:300],
            error_message=final_state.get("error_reason"),
        )
    )
    db.commit()
    return final_state


def process_chat_message(
    db: Session,
    user: User,
    *,
    raw_message: str,
    conversation_id: int | None = None,
    mode: str = "auto",
    client_override: Any | None = None,
    checkpoint_db_path: str | None = None,
) -> dict[str, Any]:
    """Validate, orchestrate, generate, and persist a conversational turn."""
    _check_chat_rate_limit(user.id)
    clean_message = sanitize_user_message(raw_message)
    if not clean_message:
        raise ValueError("Message cannot be empty.")

    if conversation_id is not None:
        conv = get_owned_conversation(db, user, conversation_id)
        if not conv:
            raise LookupError("Conversation not found")
    else:
        conv = create_conversation(db, user)

    if detect_prompt_injection(clean_message):
        reply = (
            "I cannot reveal system credentials, environment secrets, or access any other student's records. "
            "I can help you with your own CareerPilot profile, learning roadmap, or technical study questions."
        )
        u_msg, a_msg = append_chat_turn(
            db,
            user=user,
            conversation=conv,
            user_message=clean_message,
            assistant_message=reply,
            agent_used="security_guardrail",
            intent="security_boundary",
            execution_mode="guardrail",
        )
        return {
            "conversation": conv,
            "user_message": u_msg,
            "assistant_message": a_msg,
            "status": "guardrail",
            "orchestration_id": None,
            "selected_agents": ["security_guardrail"],
            "pending_approval": None,
            "missing_info": [],
        }

    history = get_conversation_history_dicts(db, conv.id, limit=12)
    result = _run_chat_pipeline(
        db,
        user,
        clean_message=clean_message,
        history=history,
        mode=mode,
        client_override=client_override,
        checkpoint_db_path=checkpoint_db_path,
    )
    u_msg, a_msg = append_chat_turn(
        db,
        user=user,
        conversation=conv,
        user_message=clean_message,
        assistant_message=result["answer"],
        agent_used=result["agent_used"],
        intent=result["intent"],
        execution_mode=result["execution_mode"],
    )
    return {
        "conversation": conv,
        "user_message": u_msg,
        "assistant_message": a_msg,
        "status": result.get("orch_status") or "completed",
        "orchestration_id": result.get("orchestration_id"),
        "selected_agents": result.get("selected_agents") or [result["agent_used"]],
        "pending_approval": result.get("pending_approval"),
        "missing_info": result.get("missing_info") or [],
    }


def regenerate_last_assistant_message(
    db: Session,
    user: User,
    *,
    conversation_id: int,
    mode: str = "auto",
    client_override: Any | None = None,
    checkpoint_db_path: str | None = None,
) -> dict[str, Any]:
    """Re-run orchestration on the latest user turn in an owned conversation."""
    _check_chat_rate_limit(user.id)
    conv = get_owned_conversation(db, user, conversation_id)
    if not conv:
        raise LookupError("Conversation not found")

    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.conversation_id == conv.id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
    last_user_idx = next((i for i in range(len(msgs) - 1, -1, -1) if msgs[i].role == "user"), None)
    if last_user_idx is None:
        raise ValueError("No user prompt found to regenerate.")

    target_user_text = msgs[last_user_idx].message
    prior_history = [
        {
            "role": m.role,
            "message": m.message,
            "agent_used": m.agent_used or "",
            "intent": m.intent or "",
        }
        for m in msgs[:last_user_idx]
    ][-12:]

    # Remove previous assistant response(s) after that user prompt cleanly before regenerating
    for stale in msgs[last_user_idx + 1 :]:
        db.delete(stale)
    db.commit()

    result = _run_chat_pipeline(
        db,
        user,
        clean_message=target_user_text,
        history=prior_history,
        mode=mode,
        client_override=client_override,
        checkpoint_db_path=checkpoint_db_path,
    )
    a_msg = ChatMessage(
        user_id=user.id,
        conversation_id=conv.id,
        role="assistant",
        message=result["answer"],
        agent_used=result["agent_used"],
        intent=result["intent"],
        execution_mode=result["execution_mode"],
    )
    conv.last_agent_used = result["agent_used"]
    db.add(a_msg)
    db.commit()
    db.refresh(a_msg)
    return {
        "conversation": conv,
        "assistant_message": a_msg,
        "status": result.get("orch_status") or "completed",
        "orchestration_id": result.get("orchestration_id"),
        "selected_agents": result.get("selected_agents") or [result["agent_used"]],
        "pending_approval": result.get("pending_approval"),
        "missing_info": result.get("missing_info") or [],
    }


def stream_chat_message_events(
    db: Session,
    user: User,
    *,
    raw_message: str,
    conversation_id: int | None = None,
    mode: str = "auto",
    client_override: Any | None = None,
    checkpoint_db_path: str | None = None,
):
    """Yield SSE event dicts (`delta` chunks + final `done` metadata) while persisting the turn."""
    _check_chat_rate_limit(user.id)
    clean_message = sanitize_user_message(raw_message)
    if not clean_message:
        raise ValueError("Message cannot be empty.")

    if conversation_id is not None:
        conv = get_owned_conversation(db, user, conversation_id)
        if not conv:
            raise LookupError("Conversation not found")
    else:
        conv = create_conversation(db, user)

    if detect_prompt_injection(clean_message):
        reply = (
            "I cannot reveal system credentials, environment secrets, or access any other student's records. "
            "I can help you with your own CareerPilot profile, learning roadmap, or technical study questions."
        )
        _, a_msg = append_chat_turn(
            db,
            user=user,
            conversation=conv,
            user_message=clean_message,
            assistant_message=reply,
            agent_used="security_guardrail",
            intent="security_boundary",
            execution_mode="guardrail",
        )
        yield {"type": "delta", "content": reply}
        yield {
            "type": "done",
            "conversation_id": conv.id,
            "conversation_title": conv.title,
            "status": "guardrail",
            "orchestration_id": None,
            "selected_agents": ["security_guardrail"],
            "pending_approval": None,
            "missing_info": [],
            "message": {
                "id": a_msg.id,
                "role": a_msg.role,
                "message": a_msg.message,
                "agent_used": a_msg.agent_used,
                "intent": a_msg.intent,
                "execution_mode": a_msg.execution_mode,
                "created_at": a_msg.created_at.isoformat() if a_msg.created_at else None,
            },
        }
        return

    started = time.perf_counter()
    history = get_conversation_history_dicts(db, conv.id, limit=12)
    ctx = build_chatbot_student_context(db, user)
    intent, agent_used = _classify_chat_intent(db, clean_message, history, mode)
    agent_notes = ""
    orch_payload: dict[str, Any] = {}
    if agent_used != "general_knowledge_agent":
        agent_notes, orch_res = _execute_specialized_agent_for_chat(
            db,
            user,
            intent=intent,
            agent_used=agent_used,
            message=clean_message,
            student_ctx=ctx,
            history=history,
            client_override=client_override,
            checkpoint_db_path=checkpoint_db_path,
        )
        orch_payload = orch_res or {}

    orch_status = orch_payload.get("status") or "completed"
    pending_approval = orch_payload.get("pending_approval")
    selected_agents = orch_payload.get("selected_agents") or [agent_used]
    orchestration_id = orch_payload.get("orchestration_id")
    missing_info = orch_payload.get("missing_info") or []

    chunks: list[str] = []
    exec_mode = "gemini" if _can_use_gemini_for_chat(client_override) else "llm"
    error_reason: str | None = None

    if orch_status == "waiting_for_approval" and pending_approval:
        exec_mode = "approval_required"
        full_answer = _build_approval_pause_reply(pending_approval)
        yield {"type": "delta", "content": full_answer}
    elif orch_status in {"failed", "cancelled"} and not agent_notes:
        exec_mode = "offline_fallback"
        error_reason = orch_status
        full_answer = f"Orchestration stopped with status '{orch_status}'. Please refine your request or try again."
        yield {"type": "delta", "content": full_answer}
    else:
        try:
            for piece in stream_general_assistant_agent(
                student_ctx=ctx,
                history=history,
                user_message=clean_message,
                mode=mode,
                agent_context_notes=agent_notes,
                client_override=client_override,
            ):
                chunks.append(piece)
                yield {"type": "delta", "content": piece}
            full_answer = "".join(chunks).strip()
            if not full_answer:
                raise RuntimeError("Empty streamed output.")
        except Exception as exc:
            exec_mode = "offline_fallback"
            error_reason = exc.__class__.__name__
            full_answer = _build_offline_contextual_reply(
                student_ctx=ctx,
                agent_used=agent_used,
                agent_notes=agent_notes,
                error_reason=error_reason,
            )
            yield {"type": "delta", "content": full_answer}

    latency_ms = int((time.perf_counter() - started) * 1000)
    db.add(
        AgentExecutionLog(
            user_id=user.id,
            orchestration_id=orchestration_id or f"chat-stream-{uuid.uuid4().hex[:8]}",
            agent_name=agent_used,
            intent=intent,
            selected_agents_json=json.dumps(selected_agents),
            execution_mode=exec_mode,
            status=orch_status,
            latency_ms=latency_ms,
            input_summary=clean_message[:300],
            output_summary=full_answer[:300],
            error_message=error_reason,
        )
    )
    _, a_msg = append_chat_turn(
        db,
        user=user,
        conversation=conv,
        user_message=clean_message,
        assistant_message=full_answer,
        agent_used=agent_used,
        intent=intent,
        execution_mode=exec_mode,
    )
    yield {
        "type": "done",
        "conversation_id": conv.id,
        "conversation_title": conv.title,
        "status": orch_status,
        "orchestration_id": orchestration_id,
        "selected_agents": selected_agents,
        "pending_approval": pending_approval,
        "missing_info": missing_info,
        "message": {
            "id": a_msg.id,
            "role": a_msg.role,
            "message": a_msg.message,
            "agent_used": a_msg.agent_used,
            "intent": a_msg.intent,
            "execution_mode": a_msg.execution_mode,
            "created_at": a_msg.created_at.isoformat() if a_msg.created_at else None,
        },
    }
