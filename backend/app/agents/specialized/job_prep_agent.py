"""Agent 1: Job Preparation Agent covering Software, Data/Analytics, and Tech Roles."""
from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.student_context import ensure_catalog_seeded, safe_json_loads, upsert_career_goal
from app.models.module2 import JobRole
from app.models.user import User


class _LLMJobPlan(BaseModel):
    student_readiness_note: str
    preparation_plan: list[str] = Field(min_length=4, max_length=8)
    interview_checklist: list[str] = Field(min_length=4, max_length=8)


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

    search_terms = [t for t in [job_title, fallback_title] if t and t.strip()]
    all_roles = db.query(JobRole).order_by(JobRole.id.asc()).all()
    for term in search_terms:
        lowered = term.strip().lower()
        for role in all_roles:
            if role.title.lower() == lowered:
                return role
        for role in all_roles:
            if lowered in role.title.lower() or role.title.lower() in lowered:
                return role

    return all_roles[0]


def run_job_preparation_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    job_role_id: int | None = None,
    job_title: str | None = None,
    custom_focus: str | None = None,
) -> dict[str, Any]:
    """Generate a personalized job preparation briefing and store career goal in SQLite."""
    role = resolve_job_role(
        db,
        job_role_id=job_role_id,
        job_title=job_title,
        fallback_title=student_ctx.get("target_job_role"),
    )
    upsert_career_goal(
        db,
        user,
        goal_type="job_preparation",
        target_role=role.title,
        job_role_id=role.id,
    )
    role_data = serialize_job_role(role)
    required_names = [r["skill"] for r in role_data["required_skills"]]
    student_skill_map = student_ctx.get("skill_level_map", {})
    matched = [s for s in required_names if s.lower() in student_skill_map]
    missing = [s for s in required_names if s.lower() not in student_skill_map]

    system_prompt = (
        "You are the CareerPilot Job Preparation Agent. Provide concise, accurate, actionable "
        "job preparation guidance strictly grounded in the provided role requirements and student skills."
    )
    user_prompt = (
        f"Student: {student_ctx['student_name']} | Academic: {student_ctx['academic']}\n"
        f"Target Job Role: {role.title} ({role.category})\n"
        f"Role Overview: {role.overview}\n"
        f"Required Skills: {required_names}\n"
        f"Student Matched Skills: {matched} | Missing Skills: {missing}\n"
        f"Technical Topics: {role_data['technical_interview_topics']}\n"
        f"Coding Requirement: {role.coding_requirements}\n"
        f"Focus Note: {custom_focus or 'General readiness'}\n"
        "Return readiness note, 6-step preparation plan, and 5-item interview checklist."
    )

    llm_out, mode, run_id = invoke_structured_llm(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema_model=_LLMJobPlan,
        run_name="job_preparation_agent",
    )

    if llm_out is not None:
        return {
            "job_role": role_data,
            "student_readiness_note": llm_out.student_readiness_note,
            "preparation_plan": llm_out.preparation_plan,
            "interview_checklist": llm_out.interview_checklist,
            "execution_mode": mode,
            "langsmith_run_id": run_id,
        }

    readiness_note = (
        f"For {role.title}, you currently cover {len(matched)}/{len(required_names)} core skills"
        + (f" ({', '.join(matched)})." if matched else ".")
        + (f" Focus next on missing skills: {', '.join(missing)}." if missing else " You already meet baseline skill coverage—prioritize coding speed and mock interviews.")
    )
    prep_plan = [
        f"Master core role foundations: {', '.join(missing[:3] or required_names[:3])}.",
        f"Study technical interview topics: {', '.join(role_data['technical_interview_topics'][:3])}.",
        f"Practice coding expectations: {role.coding_requirements}",
        f"Complete daily aptitude drills on: {', '.join(role_data['aptitude_topics'])}.",
        f"Build 1 portfolio project demonstrating {role.title} production architecture.",
        f"Rehearse communication rounds: {role.communication_requirements}",
    ]
    if custom_focus:
        prep_plan.append(f"Dedicated custom focus block: {custom_focus.strip()}.")

    interview_checklist = [
        f"Review eligibility baseline: {role.eligibility_requirements}",
        *[f"Prepare concise explanations & examples for {topic}" for topic in role_data["technical_interview_topics"][:4]],
    ]

    return {
        "job_role": role_data,
        "student_readiness_note": readiness_note,
        "preparation_plan": prep_plan,
        "interview_checklist": interview_checklist,
        "execution_mode": mode,
        "langsmith_run_id": run_id,
    }
