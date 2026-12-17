"""Agent 3: Skill Analysis Agent for deterministic skill gap calculation and AI report synthesis."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.specialized.job_prep_agent import resolve_job_role, serialize_job_role
from app.agents.student_context import PROFICIENCY_LABELS
from app.models.skill import Skill
from app.models.skill_gap import SkillGap
from app.models.user import User


class _LLMSkillAnalysisSummary(BaseModel):
    ai_summary: str
    skill_recommendations: dict[str, str] | None = None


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


def run_skill_analysis_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    target_role: str | None = None,
    job_role_id: int | None = None,
    use_llm: bool = True,
) -> dict[str, Any]:
    """Compare existing student skills against target job requirements and persist SkillGap rows."""
    role = resolve_job_role(
        db,
        job_role_id=job_role_id,
        job_title=target_role,
        fallback_title=student_ctx.get("target_job_role"),
    )
    role_data = serialize_job_role(role)
    required_items = role_data["required_skills"]
    skill_level_map: dict[str, int] = student_ctx.get("skill_level_map", {})

    # Clear old SkillGap entries for this user+career so the report reflects current reality
    if role.career_id is not None:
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
        if db_skill:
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

    db.commit()
    readiness_percent = round((total_achieved / total_required) * 100, 1) if total_required else 0.0

    if use_llm:
        llm_out, mode, run_id = invoke_structured_llm(
            system_prompt=(
                "You are the CareerPilot Skill Analysis Agent. Interpret deterministic skill-gap metrics "
                "concisely without inventing unrecorded skills."
            ),
            user_prompt=(
                f"Target Role: {role.title}\n"
                f"Existing Skills: {student_ctx.get('skills', [])}\n"
                f"Missing Skills: {missing_skills}\n"
                f"Needs Improvement: {needs_improvement}\n"
                f"Strong Skills: {strong_skills}\n"
                f"Deterministic Readiness: {readiness_percent}%\n"
                "Return ai_summary and optional skill_recommendations map."
            ),
            schema_model=_LLMSkillAnalysisSummary,
            run_name="skill_analysis_agent",
        )
    else:
        llm_out, mode, run_id = None, "structured_fallback", None

    if llm_out is not None:
        ai_summary = llm_out.ai_summary
        if llm_out.skill_recommendations:
            for item in gap_report:
                custom_rec = llm_out.skill_recommendations.get(item["skill_name"])
                if custom_rec:
                    item["recommendation"] = custom_rec
    else:
        ai_summary = (
            f"Readiness for {role.title} is {readiness_percent}%. "
            + (
                f"Priority missing skills to learn next: {', '.join(missing_skills)}. "
                if missing_skills
                else "No core skills are completely missing. "
            )
            + (
                f"Skills requiring deeper practice: {', '.join(needs_improvement)}."
                if needs_improvement
                else ""
            )
        ).strip()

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
    }
