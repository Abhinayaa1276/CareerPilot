"""Module 2 API routes: Multi-Agent Orchestrator, Jobs, Exams, and Skills."""
from __future__ import annotations

import json
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.agents.llm_client import configure_langsmith_env, is_llm_configured
from app.agents.mcp_tools import call_mcp_tool, list_mcp_tools
from app.agents.orchestrator import ALL_SPECIALIZED_AGENTS, run_orchestration_workflow
from app.agents.specialized.exam_prep_agent import run_exam_preparation_agent, serialize_exam
from app.agents.specialized.job_prep_agent import run_job_preparation_agent, serialize_job_role
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.specialized.skill_development_agent import run_skill_development_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads
from app.core.config import settings
from app.core.database import get_db
from app.services.approval_service import (
    ApprovalConflictError,
    ApprovalForbiddenError,
    ApprovalGoneError,
    ApprovalNotFoundError,
    confirm_agent_approval,
    list_pending_approvals_for_user,
)
from app.services.personalization_search_service import (
    get_personalized_exams_overview,
    list_personalized_resources,
    search_skills_and_roles,
)
from app.services.recommendation_service import list_catalog_roles_personalized
from app.models.module2 import (
    AgentExecutionLog,
    ExamCatalog,
    JobRole,
    SkillDevelopmentModule,
)
from app.models.skill import Skill
from app.models.user import User
from app.schemas.module2 import (
    AgentApprovalConfirmOut,
    AgentApprovalConfirmRequest,
    AgentStatusOut,
    ExamCatalogOut,
    ExamPreparationPlanOut,
    ExamPrepareRequest,
    JobPreparationPlanOut,
    JobPrepareRequest,
    JobRoleOut,
    MCPCallRequest,
    MCPCallResponse,
    OrchestrateRequest,
    OrchestrateResponse,
    PendingApprovalSummaryOut,
    SkillAnalysisReportOut,
    SkillAnalyzeRequest,
    SkillDevelopmentOut,
    SkillDevelopRequest,
)

router = APIRouter()


def _log_single_agent_call(
    db: Session,
    user_id: int,
    agent_name: str,
    intent: str,
    result: dict[str, Any],
    started_at: float,
    input_summary: str,
) -> None:
    latency_ms = int((time.perf_counter() - started_at) * 1000)
    try:
        db.add(
            AgentExecutionLog(
                user_id=user_id,
                orchestration_id=f"direct-{agent_name}",
                agent_name=agent_name,
                intent=intent,
                selected_agents_json=json.dumps([agent_name]),
                execution_mode=result.get("execution_mode", "structured_fallback"),
                status="completed",
                latency_ms=latency_ms,
                input_summary=input_summary[:300],
                output_summary=f"Completed {intent}",
                langsmith_run_id=result.get("langsmith_run_id"),
            )
        )
        db.commit()
    except Exception:
        db.rollback()


# --- Orchestration ---
@router.post("/agents/orchestrate", response_model=OrchestrateResponse, tags=["Module 2 Orchestration"])
def orchestrate_agents(
    data: OrchestrateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_orchestration_workflow(
        db,
        user,
        query=data.query,
        goal_type=data.goal_type,
        target_role=data.target_role,
        target_skill=data.target_skill,
        target_exam=data.target_exam,
        difficulty=data.difficulty,
        require_approval=data.require_approval,
    )


@router.get("/agents/status", response_model=AgentStatusOut, tags=["Module 2 Orchestration"])
def get_agents_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.user_id == user.id)
        .order_by(AgentExecutionLog.id.desc())
        .limit(12)
        .all()
    )
    return {
        "orchestrator_ready": True,
        "llm_configured": is_llm_configured(),
        "llm_model": settings.LLM_MODEL,
        "langsmith_enabled": configure_langsmith_env(),
        "langsmith_project": settings.LANGSMITH_PROJECT,
        "registered_agents": ALL_SPECIALIZED_AGENTS,
        "mcp_tools": list_mcp_tools(),
        "recent_executions": [
            {
                "id": log.id,
                "orchestration_id": log.orchestration_id,
                "agent_name": log.agent_name,
                "intent": log.intent,
                "selected_agents": safe_json_loads(log.selected_agents_json, []),
                "execution_mode": log.execution_mode,
                "status": log.status,
                "latency_ms": log.latency_ms,
                "created_at": log.created_at,
            }
            for log in logs
        ],
    }


@router.get("/agents/mcp/tools", tags=["Module 2 Orchestration"])
def get_mcp_tools_catalog(
    _: User = Depends(get_current_user),
):
    """List Model Context Protocol (MCP) tool schemas available to CareerPilot agents."""
    return {"tools": list_mcp_tools()}


@router.post("/agents/mcp/call", response_model=MCPCallResponse, tags=["Module 2 Orchestration"])
def invoke_mcp_tool_endpoint(
    data: MCPCallRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute a registered CareerPilot MCP tool strictly scoped to the authenticated student."""
    try:
        out = call_mcp_tool(db, user, data.tool_name, data.arguments)
        return MCPCallResponse(tool_name=data.tool_name, status="completed", result=out)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Jobs (Agent 1) ---
@router.get("/jobs", response_model=list[JobRoleOut], tags=["Module 2 Jobs"])
def list_job_roles(
    category: str | None = None,
    include_all: bool = False,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.module2_seed import JOB_ROLE_CATALOG

    ensure_catalog_seeded(db)
    query = db.query(JobRole)
    if category:
        query = query.filter(JobRole.category.ilike(f"%{category.strip()}%"))
    elif not include_all:
        core_titles = [j["title"] for j in JOB_ROLE_CATALOG]
        query = query.filter(JobRole.title.in_(core_titles))
    roles = query.order_by(JobRole.category.asc(), JobRole.id.asc()).all()
    return [serialize_job_role(r) for r in roles]


@router.get("/jobs/{job_id}", response_model=JobRoleOut, tags=["Module 2 Jobs"])
def get_job_role(
    job_id: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_catalog_seeded(db)
    role = db.get(JobRole, job_id)
    if not role:
        raise HTTPException(status_code=404, detail="Job role not found")
    return serialize_job_role(role)


@router.post("/jobs/prepare", response_model=JobPreparationPlanOut, tags=["Module 2 Jobs"])
def prepare_for_job(
    data: JobPrepareRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_job_preparation_agent(
        db,
        user,
        ctx,
        job_role_id=data.job_role_id,
        job_title=data.job_title,
        custom_focus=data.custom_focus,
    )
    _log_single_agent_call(
        db,
        user.id,
        "job_preparation_agent",
        "job_preparation",
        res,
        started,
        data.job_title or str(data.job_role_id or ctx.get("target_job_role")),
    )
    return res


@router.get(
    "/agents/approvals/pending",
    response_model=list[PendingApprovalSummaryOut],
    tags=["Module 2 Orchestration"],
)
def get_pending_agent_approvals(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return active non-expired pending approvals for the authenticated student (without secrets)."""
    return list_pending_approvals_for_user(db, user)


@router.post(
    "/agents/approvals/confirm",
    response_model=AgentApprovalConfirmOut,
    tags=["Module 2 Orchestration"],
)
def confirm_pending_agent_approval(
    data: AgentApprovalConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirm or reject a server-issued single-use agent approval token and resume LangGraph."""
    started = time.perf_counter()
    try:
        outcome = confirm_agent_approval(
            db,
            user,
            approval_token=data.approval_token,
            decision=data.decision,
        )
    except ApprovalNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ApprovalForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ApprovalGoneError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ApprovalConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if outcome.get("result"):
        _log_single_agent_call(
            db,
            user.id,
            outcome["agent_name"],
            "job_preparation_approval_resume",
            outcome["result"],
            started,
            f"approval_resume:{outcome['execution_id']}",
        )
    return outcome


# --- Exams (Agent 2) ---
@router.get("/exams", response_model=list[ExamCatalogOut], tags=["Module 2 Exams"])
def list_exams(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    overview = get_personalized_exams_overview(db, user)
    return overview["exams"]


@router.get("/exam-preparation/exams", tags=["Module 2 Exams"])
def get_branch_personalized_exams(
    branch: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return branch-personalized GATE recommendations, all 30 GATE papers, placement/competitive exams, and prep history."""
    return get_personalized_exams_overview(db, user, branch=branch, category=category, search=search)


@router.get("/exam-preparation/resources", tags=["Module 2 Exams"])
def get_exam_prep_resources(
    branch: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    exam: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return verified and branch-filtered learning resources for Exam Preparation."""
    return list_personalized_resources(
        db,
        user,
        branch=branch,
        topic=topic,
        exam=exam,
        resource_type=resource_type,
        difficulty=difficulty,
        verified_only=verified_only,
        search=search,
    )


@router.get("/job-preparation/roles", tags=["Module 2 Jobs"])
def get_branch_job_prep_roles(
    branch: str | None = Query(default=None),
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return branch-prioritized job roles with target career alignment while keeping all roles explorable."""
    roles = list_catalog_roles_personalized(db, user, branch=branch, category=category, search=search)
    ctx = load_student_context(db, user)
    return {
        "student_branch": ctx.get("academic", {}).get("department"),
        "target_job_role": ctx.get("explicit_target_role"),
        "roles": roles,
    }


@router.get("/job-preparation/resources", tags=["Module 2 Jobs"])
def get_job_prep_resources(
    branch: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    role: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return verified and branch/role-filtered learning resources for Job Preparation."""
    return list_personalized_resources(
        db,
        user,
        branch=branch,
        topic=topic,
        role=role,
        resource_type=resource_type,
        difficulty=difficulty,
        verified_only=verified_only,
        search=search,
    )


@router.get("/resources/personalized", tags=["Learning Resources"])
def get_all_personalized_resources(
    branch: str | None = Query(default=None),
    topic: str | None = Query(default=None),
    role: str | None = Query(default=None),
    exam: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    search: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Unified branch/role/exam/topic filterable verified learning resources endpoint."""
    return list_personalized_resources(
        db,
        user,
        branch=branch,
        topic=topic,
        role=role,
        exam=exam,
        resource_type=resource_type,
        difficulty=difficulty,
        verified_only=verified_only,
        search=search,
    )


@router.post("/exams/prepare", response_model=ExamPreparationPlanOut, tags=["Module 2 Exams"])
def prepare_for_exam(
    data: ExamPrepareRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_exam_preparation_agent(
        db,
        user,
        ctx,
        exam_id=data.exam_id,
        exam_name=data.exam_name,
        weak_subjects=data.weak_subjects,
        hours_per_day=data.hours_per_day,
        preparation_level=data.preparation_level,
    )
    _log_single_agent_call(
        db,
        user.id,
        "exam_preparation_agent",
        "exam_preparation",
        res,
        started,
        data.exam_name or str(data.exam_id or "Placement Preparation"),
    )
    return res


# --- Skills (Agents 3 & 4) ---
@router.get("/skills", tags=["Module 2 Skills"])
def list_module2_skills(
    category: str | None = None,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_catalog_seeded(db)
    query = db.query(Skill)
    if category:
        query = query.filter(Skill.category.ilike(f"%{category.strip()}%"))
    rows = query.order_by(Skill.category.asc(), Skill.name.asc()).all()
    return [
        {"id": s.id, "name": s.name, "category": s.category, "description": s.description}
        for s in rows
    ]


@router.post("/skills/analyze", response_model=SkillAnalysisReportOut, tags=["Module 2 Skills"])
def analyze_student_skills(
    data: SkillAnalyzeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_skill_analysis_agent(
        db,
        user,
        ctx,
        target_role=data.target_role,
        job_role_id=data.job_role_id,
    )
    _log_single_agent_call(
        db,
        user.id,
        "skill_analysis_agent",
        "skill_analysis",
        res,
        started,
        data.target_role or str(data.job_role_id or ctx.get("target_job_role")),
    )
    return res


@router.post("/skills/develop", response_model=SkillDevelopmentOut, tags=["Module 2 Skills"])
def develop_student_skill(
    data: SkillDevelopRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_skill_development_agent(
        db,
        user,
        ctx,
        skill_name=data.skill_name,
        level=data.level,
        hours_per_week=data.hours_per_week,
        target_role=data.target_role,
    )
    _log_single_agent_call(
        db,
        user.id,
        "skill_development_agent",
        "skill_development",
        res,
        started,
        f"{data.skill_name} ({data.level})",
    )
    return res


@router.patch("/skills/modules/{module_id}", tags=["Module 2 Skills"])
def toggle_skill_module_completion(
    module_id: int,
    completed: bool = True,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mod = (
        db.query(SkillDevelopmentModule)
        .filter(SkillDevelopmentModule.id == module_id, SkillDevelopmentModule.user_id == user.id)
        .first()
    )
    if not mod:
        raise HTTPException(status_code=404, detail="Skill development module not found")
    mod.completed = completed
    db.commit()
    return {"id": mod.id, "completed": mod.completed, "topic_title": mod.topic_title}


@router.get("/skills/search", tags=["Module 2 Skills"])
def search_skills_and_job_roles(
    q: str = Query(default="", max_length=120),
    kind: str = Query(default="all"),
    branch: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Branch-prioritized search across ALL existing and newly added skills, topics, and job roles."""
    return search_skills_and_roles(db, user, q=q, kind=kind, branch=branch)


@router.get("/skills/analysis", response_model=SkillAnalysisReportOut, tags=["Module 2 Skills"])
def get_skill_analysis_summary(
    target_role: str | None = Query(default=None),
    job_role_id: int | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """GET alias to run/retrieve the deterministic Skill Analysis Agent report."""
    ctx = load_student_context(db, user)
    return run_skill_analysis_agent(db, user, ctx, target_role=target_role, job_role_id=job_role_id)


@router.get("/skills/development", tags=["Module 2 Skills"])
def get_skill_development_overview(
    q: str = Query(default="", max_length=120),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve student's existing Skill Development modules plus searchable branch-aware topics."""
    search_data = search_skills_and_roles(db, user, q=q, kind="skill")
    saved_modules = (
        db.query(SkillDevelopmentModule)
        .filter(SkillDevelopmentModule.user_id == user.id)
        .order_by(SkillDevelopmentModule.id.desc())
        .all()
    )
    return {
        "student_branch": search_data["student_branch"],
        "skills": search_data["skills"],
        "topics": search_data["topics"],
        "saved_modules": [
            {
                "id": m.id,
                "skill_name": m.skill_name,
                "category": m.category,
                "difficulty_level": m.difficulty_level,
                "topic_title": m.topic_title,
                "completed": m.completed,
            }
            for m in saved_modules
        ],
    }
