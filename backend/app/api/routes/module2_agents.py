"""Module 2 API routes: Multi-Agent Orchestrator, Jobs, Exams, and Skills."""
from __future__ import annotations

import json
import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.agents.llm_client import configure_langsmith_env, is_llm_configured
from app.agents.orchestrator import ALL_SPECIALIZED_AGENTS, run_orchestration_workflow
from app.agents.specialized.exam_prep_agent import run_exam_preparation_agent, serialize_exam
from app.agents.specialized.job_prep_agent import run_job_preparation_agent, serialize_job_role
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.specialized.skill_development_agent import run_skill_development_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads
from app.core.config import settings
from app.core.database import get_db
from app.models.module2 import (
    AgentExecutionLog,
    ExamCatalog,
    JobRole,
    SkillDevelopmentModule,
)
from app.models.skill import Skill
from app.models.user import User
from app.schemas.module2 import (
    AgentStatusOut,
    ExamCatalogOut,
    ExamPreparationPlanOut,
    ExamPrepareRequest,
    JobPreparationPlanOut,
    JobPrepareRequest,
    JobRoleOut,
    OrchestrateRequest,
    OrchestrateResponse,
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


# --- Exams (Agent 2) ---
@router.get("/exams", response_model=list[ExamCatalogOut], tags=["Module 2 Exams"])
def list_exams(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_catalog_seeded(db)
    exams = db.query(ExamCatalog).order_by(ExamCatalog.id.asc()).all()
    return [serialize_exam(e) for e in exams]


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
