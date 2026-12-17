"""Central conversational AI orchestration connecting CareerPilot's 8 specialized agents + general assistant."""
from __future__ import annotations

from collections import defaultdict, deque
import json
import logging
import time
from typing import Any, TypedDict
import uuid

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agents import llm_client as _llm_client
from app.agents.mcp_tools import run_autonomous_tool_agent
from app.agents.specialized.daily_assessment_agent import run_daily_assessment_agent
from app.agents.specialized.daily_quiz_agent import run_daily_quiz_agent
from app.agents.specialized.exam_prep_agent import resolve_exam, run_exam_preparation_agent, serialize_exam
from app.agents.specialized.general_assistant_agent import (
    run_general_assistant_agent,
    stream_general_assistant_agent,
)
from app.agents.specialized.job_prep_agent import resolve_job_role, run_job_preparation_agent, serialize_job_role
from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.specialized.roadmap_agent import run_roadmap_generation_agent
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.specialized.skill_development_agent import run_skill_development_agent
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
)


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

    # Explicit CareerPilot workflow routing
    if any(w in q for w in ("daily quiz", "quiz me", "practice quiz", "mcq quiz")):
        return "daily_quiz", "daily_quiz_agent"

    if any(w in q for w in ("create an assessment", "generate an assessment", "skill assessment", "my assessment", "assessment score", "assessment performance", "assessment history")):
        if any(w in q for w in ("score", "performance", "history", "results", "how did i do")):
            return "progress_tracking", "progress_tracking_agent"
        return "daily_assessment", "daily_assessment_agent"

    if any(w in q for w in ("skill gap", "analyze my skill", "missing skill", "what skills am i missing", "compare my skill")):
        return "skill_analysis", "skill_analysis_agent"

    if any(w in q for w in ("generate roadmap", "create roadmap", "my roadmap", "learning roadmap", "placement roadmap", "roadmap for")):
        return "roadmap_generation", "roadmap_generation_agent"

    if any(w in q for w in ("my progress", "weekly activity", "weak topic", "how am i doing", "overall progress", "what should i learn next")):
        return "progress_tracking", "progress_tracking_agent"

    if any(w in q for w in ("gate", "gre", "cat", "aptitude", "logical reasoning", "verbal ability", "placement prep", "mock test")):
        return "exam_preparation", "exam_preparation_agent"

    if any(w in q for w in ("what does a ", "what does an ", "job role", "career path", "skills are required for", "prepare for", "interview")) and (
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
    answer: str
    execution_mode: str
    error_reason: str | None


def _execute_specialized_agent_for_chat(
    db: Session,
    user: User,
    *,
    intent: str,
    agent_used: str,
    message: str,
    student_ctx: dict[str, Any],
) -> tuple[str, dict[str, Any] | None]:
    """Run the selected existing specialized agent cleanly and return grounded notes for the chatbot."""
    role_match = _extract_role_mention(db, message)
    skill_match = _extract_skill_mention(db, message)

    if agent_used == "job_preparation_agent":
        if "what does" in message.lower() or "skills are required" in message.lower():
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
            return notes, data
        res = run_job_preparation_agent(
            db, user, student_ctx, job_title=role_match, custom_focus=message
        )
        notes = (
            f"Job Preparation Agent ({res['job_role']['title']}):\n"
            f"Readiness: {res['student_readiness_note']}\n"
            f"Plan Steps: {res['preparation_plan']}\n"
            f"Interview Checklist: {res['interview_checklist']}"
        )
        return notes, res

    if agent_used == "exam_preparation_agent":
        if any(w in message.lower() for w in ("create", "plan", "strategy", "prepare")):
            res = run_exam_preparation_agent(db, user, student_ctx, exam_name=message)
            notes = (
                f"Exam Preparation Agent ({res['exam']['name']}):\n"
                f"Guidance: {res['evaluation_guidance']}\n"
                f"Sample Practice Questions: {res['practice_questions'][:2]}"
            )
            return notes, res
        ex = resolve_exam(db, exam_name=message)
        ex_data = serialize_exam(ex)
        return f"Exam Catalog ({ex_data['name']}): Sections={ex_data['sections']}. {ex_data['official_notice']}", ex_data

    if agent_used == "skill_analysis_agent":
        res = run_skill_analysis_agent(db, user, student_ctx, target_role=role_match)
        notes = (
            f"Skill Analysis Agent ({res['target_role']}):\n"
            f"Readiness: {res['readiness_percent']}%\n"
            f"Strong Skills: {res['strong_skills']}\n"
            f"Needs Improvement: {res['skills_needing_improvement']}\n"
            f"Missing Skills: {res['missing_skills']}\n"
            f"Summary: {res['ai_summary']}"
        )
        return notes, res

    if agent_used == "skill_development_agent":
        target_sk = skill_match or "Python"
        res = run_skill_development_agent(db, user, student_ctx, skill_name=target_sk, level="beginner")
        notes = (
            f"Skill Development Agent ({res['skill_name']}):\n"
            f"Modules ({res['total_count']}): {[m['topic_title'] for m in res['modules']]}"
        )
        return notes, res

    if agent_used == "roadmap_generation_agent":
        is_skill = bool(skill_match and not role_match and "skill" in message.lower())
        r_type = "skill_development" if is_skill else "job_preparation"
        target = skill_match if is_skill else role_match
        res = run_roadmap_generation_agent(db, user, student_ctx, roadmap_type=r_type, target=target)
        notes = (
            f"Roadmap Generation Agent created '{res['title']}' ({res['estimated_duration']}):\n"
            f"Phases: {[p['phase_name'] for p in res['phases']]}\n"
            f"Current Active Phase: {res['learning_phase']}"
        )
        return notes, res

    if agent_used == "daily_assessment_agent":
        res = run_daily_assessment_agent(
            db,
            user,
            student_ctx,
            topic=skill_match or role_match,
            job_role=role_match,
            question_count=4,
        )
        notes = (
            f"Daily Assessment Agent prepared '{res['title']}' with {len(res['questions'])} questions. "
            "Student can open Daily Assessments in the dashboard to submit answers and receive evaluation."
        )
        return notes, res

    if agent_used == "daily_quiz_agent":
        res = run_daily_quiz_agent(db, user, student_ctx, topic=skill_match or role_match)
        notes = (
            f"Daily Quiz Agent prepared '{res['title']}' ({len(res['questions'])} questions) on topic '{res['topic']}'."
        )
        return notes, res

    if agent_used == "progress_tracking_agent":
        res = run_progress_tracking_agent(db, user, student_ctx)
        s = res["summary"]
        notes = (
            f"Progress Tracking Agent (Real SQLite Metrics):\n"
            f"- Target Role: {student_ctx.get('target_job_role')}\n"
            f"- Skills Learned: {s['skills_learned_count']} | Remaining Gaps: {s['skills_remaining_count']}\n"
            f"- Assessments Completed: {s['assessments_completed']} (Avg: {s['avg_assessment_score']}%)\n"
            f"- Quizzes Completed: {s['quizzes_completed']} (Avg: {s['avg_quiz_score']}%)\n"
            f"- Roadmap Completion: {s['roadmap_completion_percent']}%\n"
            f"- Strong Topics: {s['strong_topics']} | Weak Topics: {s['weak_topics']}\n"
            f"- Recommendation: {s['recommendation_summary']}\n"
            f"- Next Actions: {res['recommendations']}"
        )
        return notes, res

    return "", None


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


def _run_chat_pipeline(
    db: Session,
    user: User,
    *,
    clean_message: str,
    history: list[dict[str, str]],
    mode: str,
) -> dict[str, Any]:
    """Execute LangGraph orchestration routing + specialized agent + LLM synthesis."""
    started = time.perf_counter()

    def context_and_route_node(state: ChatGraphState) -> ChatGraphState:
        ctx = build_chatbot_student_context(db, user)
        intent, agent_used = _classify_chat_intent(db, state["user_message"], state["history"], state["mode"])
        return {
            "student_ctx": ctx,
            "intent": intent,
            "agent_used": agent_used,
            "agent_notes": "",
        }

    def specialized_agent_node(state: ChatGraphState) -> ChatGraphState:
        # When live LLM is enabled and autonomous tool loop can run directly, defer to respond node first
        if _llm_client.is_llm_configured() and state["mode"] in {"auto", "career", "learning", "assessment"}:
            return {"agent_notes": ""}
        if state["agent_used"] == "general_knowledge_agent":
            return {"agent_notes": ""}
        notes, _ = _execute_specialized_agent_for_chat(
            db,
            user,
            intent=state["intent"],
            agent_used=state["agent_used"],
            message=state["user_message"],
            student_ctx=state["student_ctx"],
        )
        return {"agent_notes": notes}

    def llm_response_node(state: ChatGraphState) -> ChatGraphState:
        agent_notes = state.get("agent_notes") or ""
        if _llm_client.is_llm_configured() and state["mode"] in {"auto", "career", "learning", "assessment"}:
            from app.agents.specialized.general_assistant_agent import build_chatbot_system_prompt

            sys_prompt = build_chatbot_system_prompt(
                student_ctx=state["student_ctx"],
                mode=state["mode"],
                agent_context_notes=agent_notes,
            )
            auto_ans, tools_trace, _, tool_err = run_autonomous_tool_agent(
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
            # If autonomous tool call failed offline/provider error, run deterministic specialized helper for fallback notes
            if state["agent_used"] != "general_knowledge_agent" and not agent_notes:
                agent_notes, _ = _execute_specialized_agent_for_chat(
                    db,
                    user,
                    intent=state["intent"],
                    agent_used=state["agent_used"],
                    message=state["user_message"],
                    student_ctx=state["student_ctx"],
                )
            if tool_err:
                answer = _build_offline_contextual_reply(
                    student_ctx=state["student_ctx"],
                    agent_used=state["agent_used"],
                    agent_notes=agent_notes,
                    error_reason=tool_err,
                )
                return {
                    "answer": answer,
                    "execution_mode": "offline_fallback",
                    "error_reason": tool_err,
                }

        answer, exec_mode, _, err_reason = run_general_assistant_agent(
            student_ctx=state["student_ctx"],
            history=state["history"],
            user_message=state["user_message"],
            mode=state["mode"],
            agent_context_notes=agent_notes,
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
    db.add(
        AgentExecutionLog(
            user_id=user.id,
            orchestration_id=f"chat-{uuid.uuid4().hex[:10]}",
            agent_name=final_state["agent_used"],
            intent=final_state["intent"],
            selected_agents_json=json.dumps([final_state["agent_used"]]),
            execution_mode=final_state["execution_mode"],
            status="completed",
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
        return {"conversation": conv, "user_message": u_msg, "assistant_message": a_msg}

    history = get_conversation_history_dicts(db, conv.id, limit=12)
    result = _run_chat_pipeline(
        db,
        user,
        clean_message=clean_message,
        history=history,
        mode=mode,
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
    return {"conversation": conv, "user_message": u_msg, "assistant_message": a_msg}


def regenerate_last_assistant_message(
    db: Session,
    user: User,
    *,
    conversation_id: int,
    mode: str = "auto",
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
    return {"conversation": conv, "assistant_message": a_msg}


def stream_chat_message_events(
    db: Session,
    user: User,
    *,
    raw_message: str,
    conversation_id: int | None = None,
    mode: str = "auto",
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

    history = get_conversation_history_dicts(db, conv.id, limit=12)
    ctx = build_chatbot_student_context(db, user)
    intent, agent_used = _classify_chat_intent(db, clean_message, history, mode)
    agent_notes = ""
    if agent_used != "general_knowledge_agent":
        agent_notes, _ = _execute_specialized_agent_for_chat(
            db,
            user,
            intent=intent,
            agent_used=agent_used,
            message=clean_message,
            student_ctx=ctx,
        )

    chunks: list[str] = []
    exec_mode = "llm"
    try:
        for piece in stream_general_assistant_agent(
            student_ctx=ctx,
            history=history,
            user_message=clean_message,
            mode=mode,
            agent_context_notes=agent_notes,
        ):
            chunks.append(piece)
            yield {"type": "delta", "content": piece}
        full_answer = "".join(chunks).strip()
        if not full_answer:
            raise RuntimeError("Empty streamed output.")
    except Exception as exc:
        exec_mode = "offline_fallback"
        full_answer = _build_offline_contextual_reply(
            student_ctx=ctx,
            agent_used=agent_used,
            agent_notes=agent_notes,
            error_reason=exc.__class__.__name__,
        )
        yield {"type": "delta", "content": full_answer}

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
