"""Model Context Protocol (MCP)-compatible Tool Registry & Autonomous Tool-Calling Agent Loop."""
from __future__ import annotations

import json
import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import _build_chat_model, configure_langsmith_env, is_llm_configured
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
from app.services.recommendation_service import build_personalized_recommendations

logger = logging.getLogger("careerpilot.mcp")


# ---------------- MCP Input Schemas ----------------

class EmptyToolInput(BaseModel):
    pass


class DiscoverRolesInput(BaseModel):
    branch_code: str | None = Field(default=None, description="Optional branch code e.g. CSE, IT, ECE, EEE, ME, CE, AIML")
    search: str | None = Field(default=None, description="Optional keyword filter for job role titles")


class SkillAnalysisInput(BaseModel):
    target_role: str | None = Field(default=None, description="Target job role to analyze gaps against")


class ExamPrepInput(BaseModel):
    exam_name: str = Field(default="GATE", description="Exam name such as GATE, GRE, CAT, or Campus Placement Preparation")


class SkillDevInput(BaseModel):
    skill_name: str = Field(default="Python", description="Skill or technology to learn")
    level: str = Field(default="beginner", description="beginner | intermediate | advanced")


class RoadmapInput(BaseModel):
    roadmap_type: str = Field(default="job_preparation", description="job_preparation or skill_development")
    target: str | None = Field(default=None, description="Target job role or skill name")
    duration_weeks: int = Field(default=8, ge=2, le=16)


class PracticalAssessmentInput(BaseModel):
    topic: str | None = Field(default=None, description="Focus topic or subject")
    job_role: str | None = Field(default=None, description="Optional target role override")
    difficulty: str = Field(default="intermediate", description="beginner | intermediate | advanced")
    question_count: int = Field(default=4, ge=2, le=10)


class DailyQuizInput(BaseModel):
    category: str = Field(default="branch", description="branch or common")
    subject: str | None = Field(default=None, description="Optional branch or common quiz subject")
    difficulty: str = Field(default="medium", description="easy | medium | hard")
    question_count: int = Field(default=5, ge=3, le=10)


_TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "get_student_profile_and_skills",
        "description": "Fetch the authenticated student's academic branch, target job role, career goal, and recorded skill proficiencies.",
        "schema": EmptyToolInput,
    },
    {
        "name": "discover_branch_job_roles",
        "description": "Discover personalized career job roles and match percentages aligned to academic branch and cross-branch interests.",
        "schema": DiscoverRolesInput,
    },
    {
        "name": "analyze_skill_gaps",
        "description": "Compare student skills against a target role's required skills, compute readiness %, and persist SkillGap priorities.",
        "schema": SkillAnalysisInput,
    },
    {
        "name": "get_exam_preparation_plan",
        "description": "Retrieve branch-aligned syllabus, sections, and topic-wise plan for GATE, GRE, CAT, or Campus Placement Prep.",
        "schema": ExamPrepInput,
    },
    {
        "name": "generate_learning_modules",
        "description": "Generate structured learning topics, objectives, exercises, and verified resources for a target skill.",
        "schema": SkillDevInput,
    },
    {
        "name": "create_personalized_roadmap",
        "description": "Create and persist an 8-phase Job Preparation or 6-week Skill Development learning roadmap in the database.",
        "schema": RoadmapInput,
    },
    {
        "name": "create_practical_assessment",
        "description": "Generate a branch- and career-aware Practical Assessment (numerical, written, and coding IDE when role needs programming).",
        "schema": PracticalAssessmentInput,
    },
    {
        "name": "create_daily_quiz",
        "description": "Generate a branch-specific or common aptitude/verbal Daily Quiz (MCQs) with hidden answer keys.",
        "schema": DailyQuizInput,
    },
    {
        "name": "get_learning_progress_analytics",
        "description": "Retrieve real-time Practical Assessment, Daily Quiz, Coding, and Roadmap completion progress metrics.",
        "schema": EmptyToolInput,
    },
]


def list_mcp_tools() -> list[dict[str, Any]]:
    """Return MCP-compatible tool descriptors (name, description, inputSchema)."""
    return [
        {
            "name": spec["name"],
            "description": spec["description"],
            "inputSchema": spec["schema"].model_json_schema(),
        }
        for spec in _TOOL_SPECS
    ]


def call_mcp_tool(
    db: Session,
    user: User,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    *,
    student_ctx: dict[str, Any] | None = None,
    record_log: bool = True,
) -> dict[str, Any]:
    """Execute a registered CareerPilot MCP tool scoped strictly to the authenticated student."""
    args = arguments or {}
    ctx = student_ctx or load_student_context(db, user)
    started = time.perf_counter()

    spec = next((s for s in _TOOL_SPECS if s["name"] == tool_name), None)
    if spec is None:
        raise ValueError(f"Unknown MCP tool: {tool_name}")

    validated = spec["schema"].model_validate(args)

    if tool_name == "get_student_profile_and_skills":
        result = {
            "student_name": ctx.get("student_name"),
            "academic": ctx.get("academic"),
            "target_job_role": ctx.get("target_job_role"),
            "career_goal": ctx.get("career_goal"),
            "preferred_domain": ctx.get("preferred_domain"),
            "skills": ctx.get("skills", []),
        }
    elif tool_name == "discover_branch_job_roles":
        recs = build_personalized_recommendations(
            db,
            user,
            branch_filter=validated.branch_code,
            search=validated.search,
            include_cross_branch=True,
            sync_snapshot=False,
        )
        roles = recs.get("recommended_job_roles", [])[:6]
        result = {
            "student_summary": recs.get("student_summary"),
            "recommended_roles": [
                {
                    "id": r.get("id"),
                    "title": r.get("title"),
                    "category": r.get("category"),
                    "skill_match_percent": r.get("skill_match_percent"),
                    "missing_skills": r.get("missing_skills", [])[:5],
                    "cross_branch": r.get("cross_branch"),
                }
                for r in roles
            ],
        }
    elif tool_name == "analyze_skill_gaps":
        out = run_skill_analysis_agent(
            db, user, ctx, target_role=validated.target_role, use_llm=False
        )
        result = {
            "target_role": out["target_role"],
            "readiness_percent": out["readiness_percent"],
            "strong_skills": out["strong_skills"],
            "skills_needing_improvement": out["skills_needing_improvement"],
            "missing_skills": out["missing_skills"],
            "ai_summary": out["ai_summary"],
        }
    elif tool_name == "get_exam_preparation_plan":
        out = run_exam_preparation_agent(db, user, ctx, exam_name=validated.exam_name)
        result = {
            "exam": {
                "name": out["exam"]["name"],
                "exam_code": out["exam"].get("exam_code"),
                "sections": out["exam"].get("sections", []),
            },
            "evaluation_guidance": out["evaluation_guidance"],
            "topic_wise_plan": out["topic_wise_plan"][:4],
        }
    elif tool_name == "generate_learning_modules":
        out = run_skill_development_agent(
            db, user, ctx, skill_name=validated.skill_name, level=validated.level
        )
        result = {
            "skill_name": out["skill_name"],
            "level": out["level"],
            "modules": [
                {"topic_title": m["topic_title"], "practice_exercise": m["practice_exercise"]}
                for m in out.get("modules", [])[:4]
            ],
        }
    elif tool_name == "create_personalized_roadmap":
        out = run_roadmap_generation_agent(
            db,
            user,
            ctx,
            roadmap_type=validated.roadmap_type,
            target=validated.target,
            duration_weeks=validated.duration_weeks,
            use_llm=False,
        )
        result = {
            "roadmap_id": out["id"],
            "title": out["title"],
            "estimated_duration": out["estimated_duration"],
            "learning_phase": out["learning_phase"],
            "phases": [p["phase_name"] for p in out.get("phases", [])],
        }
    elif tool_name == "create_practical_assessment":
        out = run_daily_assessment_agent(
            db,
            user,
            ctx,
            topic=validated.topic,
            job_role=validated.job_role or ctx.get("target_job_role"),
            difficulty=validated.difficulty,
            question_count=validated.question_count,
            use_llm=False,
        )
        result = {
            "assessment_id": out["id"],
            "title": out["title"],
            "branch_code": out.get("branch_code"),
            "programming_required": out.get("programming_required"),
            "question_count": len(out.get("questions", [])),
        }
    elif tool_name == "create_daily_quiz":
        out = run_daily_quiz_agent(
            db,
            user,
            ctx,
            category=validated.category,
            subject=validated.subject,
            difficulty=validated.difficulty,
            question_count=validated.question_count,
        )
        result = {
            "quiz_id": out["id"],
            "title": out["title"],
            "category": out.get("category"),
            "branch_code": out.get("branch_code"),
            "topic": out.get("topic"),
            "question_count": len(out.get("questions", [])),
        }
    else:  # get_learning_progress_analytics
        out = run_progress_tracking_agent(db, user, ctx, use_llm=False)
        result = {
            "summary": out["summary"],
            "practical_analytics": out["summary"].get("practical_analytics", {}),
            "quiz_analytics": out["summary"].get("quiz_analytics", {}),
            "recommendations": out.get("recommendations", []),
        }

    if record_log:
        latency_ms = int((time.perf_counter() - started) * 1000)
        db.add(
            AgentExecutionLog(
                user_id=user.id,
                orchestration_id=f"mcp-{tool_name}",
                agent_name=f"mcp:{tool_name}",
                intent="mcp_tool_call",
                selected_agents_json=json.dumps([tool_name]),
                execution_mode="mcp_tool",
                status="completed",
                latency_ms=latency_ms,
                input_summary=json.dumps(args)[:300],
                output_summary=json.dumps(result, default=str)[:300],
            )
        )
        db.commit()

    return result


def build_langchain_mcp_tools(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    call_trace: list[dict[str, Any]],
) -> list[StructuredTool]:
    """Bind MCP tools as LangChain StructuredTools for autonomous LLM tool calling."""
    tools: list[StructuredTool] = []
    for spec in _TOOL_SPECS:
        t_name = spec["name"]

        def _make_runner(tool_name: str):
            def _runner(**kwargs: Any) -> str:
                res = call_mcp_tool(
                    db,
                    user,
                    tool_name,
                    kwargs,
                    student_ctx=student_ctx,
                    record_log=False,
                )
                call_trace.append({"tool": tool_name, "arguments": kwargs})
                return json.dumps(res, default=str)

            return _runner

        tools.append(
            StructuredTool.from_function(
                func=_make_runner(t_name),
                name=t_name,
                description=spec["description"],
                args_schema=spec["schema"],
            )
        )
    return tools


def run_autonomous_tool_agent(
    db: Session,
    user: User,
    *,
    system_prompt: str,
    student_ctx: dict[str, Any],
    history: list[dict[str, str]],
    user_message: str,
    max_iterations: int = 4,
) -> tuple[str | None, list[dict[str, Any]], str | None, str | None]:
    """Run an autonomous LLM tool-calling loop over CareerPilot MCP tools.

    Returns (answer_text, tools_invoked, langsmith_run_id, error_reason).
    Gracefully returns (None, [], ...) if LLM is unavailable or bind_tools fails.
    """
    if not is_llm_configured():
        return None, [], None, "LLM API key is not configured."

    langsmith_on = configure_langsmith_env()
    import uuid

    run_id = str(uuid.uuid4()) if langsmith_on else None
    call_trace: list[dict[str, Any]] = []

    try:
        tools = build_langchain_mcp_tools(db, user, student_ctx, call_trace)
        tool_map = {t.name: t for t in tools}
        llm = _build_chat_model(temperature=0.3).bind_tools(tools)

        messages: list[Any] = [
            SystemMessage(
                content=(
                    f"{system_prompt}\n\n"
                    "You have live CareerPilot MCP tools to inspect the student's profile, discover "
                    "branch-specific or cross-branch roles, analyze skill gaps, fetch exam plans, "
                    "create roadmaps/assessments/quizzes, and inspect progress metrics. "
                    "Call tools whenever factual student records or database actions are needed, "
                    "and synthesize a clear, accurate Markdown answer from tool results."
                )
            )
        ]
        for turn in history[-10:]:
            content = (turn.get("message") or "").strip()
            if not content:
                continue
            messages.append(
                AIMessage(content=content) if turn.get("role") == "assistant" else HumanMessage(content=content)
            )
        messages.append(HumanMessage(content=user_message))

        config: dict[str, Any] = {"run_name": "careerpilot_autonomous_mcp_agent"}
        if run_id:
            config["run_id"] = run_id

        for _ in range(max_iterations):
            ai_msg = llm.invoke(messages, config=config)
            messages.append(ai_msg)
            tool_calls = getattr(ai_msg, "tool_calls", None) or []
            if not tool_calls:
                text = ai_msg.content if isinstance(ai_msg.content, str) else str(ai_msg.content)
                text = text.strip()
                if text:
                    return text, call_trace, run_id, None
                return None, call_trace, run_id, "Empty response from tool agent."

            for tc in tool_calls:
                t_name = tc.get("name", "")
                t_args = tc.get("args") or {}
                t_id = tc.get("id") or f"call_{len(call_trace)}"
                tool_obj = tool_map.get(t_name)
                if tool_obj is None:
                    obs = json.dumps({"error": f"Unknown tool: {t_name}"})
                else:
                    try:
                        obs = tool_obj.invoke(t_args)
                    except Exception as tool_exc:
                        obs = json.dumps({"error": str(tool_exc)})
                messages.append(ToolMessage(content=obs, tool_call_id=t_id))

        # Final synthesis pass if loop exhausted max tool hops
        final_msg = llm.invoke(messages, config=config)
        final_text = final_msg.content if isinstance(final_msg.content, str) else str(final_msg.content)
        return (final_text.strip() or None), call_trace, run_id, None
    except Exception as exc:
        logger.info("autonomous_tool_agent_fallback reason=%s", exc.__class__.__name__)
        return None, call_trace, run_id, exc.__class__.__name__
