"""Central CareerPilot agent tool registry enforcing per-agent allowlists and least-privilege access."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.agents.gemini_engine import GeminiToolSpec
from app.agents.tools.assessment_tools import build_assessment_tools
from app.agents.tools.career_skill_tools import build_career_skill_tools
from app.agents.tools.exam_tools import build_exam_tools
from app.agents.tools.profile_tools import build_profile_tools
from app.agents.tools.progress_tools import build_progress_tools
from app.agents.tools.resource_tools import build_resource_tools
from app.agents.tools.roadmap_tools import build_roadmap_tools
from app.agents.tools.skill_dev_tools import build_skill_dev_tools

AGENT_TOOL_ALLOWLISTS: dict[str, tuple[str, ...]] = {
    "job_preparation_agent": (
        "get_authenticated_student_profile",
        "get_student_skills",
        "get_student_career_goals",
        "get_career_requirements",
        "get_career_required_skills",
        "identify_skill_gaps",
        "get_job_preparation_resources",
        "get_assessment_performance_summary",
        "get_quiz_performance",
        "update_student_career_goal",
    ),
    "exam_preparation_agent": (
        "get_authenticated_student_profile",
        "get_student_academic_details",
        "get_student_skills",
        "get_student_career_goals",
        "discover_exams",
        "get_exam_details_and_syllabus",
        "get_exam_subject_topics",
        "get_exam_prep_progress",
        "get_exam_preparation_resources",
        "get_quiz_performance",
        "get_assessment_performance",
        "get_assessment_performance_summary",
    ),
    "skill_analysis_agent": (
        "get_authenticated_student_profile",
        "get_student_academic_details",
        "get_student_skills",
        "get_career_requirements",
        "get_career_required_skills",
        "compare_student_skills",
        "identify_skill_gaps",
        "get_assessment_performance_summary",
        "get_quiz_performance",
    ),
    "skill_development_agent": (
        "get_skill_learning_context",
        "get_student_academic_details",
        "get_student_career_goals",
        "get_student_skills",
        "get_skill_details",
        "identify_skill_gaps",
        "get_stored_skill_gaps",
        "get_skill_development_history",
        "search_skill_learning_resources",
        "get_skill_resource_details",
        "get_branch_specific_resources",
        "get_existing_roadmap",
        "evaluate_learning_plan_coverage",
    ),
    "roadmap_generation_agent": (
        "get_skill_learning_context",
        "get_student_academic_details",
        "get_student_career_goals",
        "get_student_skills",
        "get_student_learning_preferences",
        "get_career_requirements",
        "get_career_required_skills",
        "identify_skill_gaps",
        "get_stored_skill_gaps",
        "get_existing_roadmap",
        "get_roadmap_progress",
        "suggest_roadmap_adjustments",
        "search_skill_learning_resources",
        "get_branch_specific_resources",
        "evaluate_roadmap_coverage",
        "generate_learning_roadmap",
    ),
    "daily_assessment_agent": (
        "get_skill_learning_context",
        "get_student_academic_details",
        "get_student_career_goals",
        "get_student_skills",
        "identify_skill_gaps",
        "get_stored_skill_gaps",
        "get_assessment_performance",
        "get_previous_assessment_attempts",
        "inspect_practical_question_bank",
        "evaluate_assessment_coverage",
        "generate_practical_assessment",
        "generate_branch_specific_questions",
        "evaluate_assessment_submission",
    ),
    "daily_quiz_agent": (
        "get_skill_learning_context",
        "get_student_academic_details",
        "get_student_career_goals",
        "get_student_skills",
        "identify_skill_gaps",
        "get_stored_skill_gaps",
        "get_quiz_performance",
        "inspect_quiz_question_bank",
        "evaluate_quiz_coverage",
        "get_daily_quiz_questions",
        "generate_branch_specific_questions",
    ),
    "progress_tracking_agent": (
        "get_skill_learning_context",
        "get_student_career_goals",
        "get_student_skills",
        "get_stored_skill_gaps",
        "identify_skill_gaps",
        "get_progress_analytics_overview",
        "get_skill_development_history",
        "get_quiz_performance",
        "get_assessment_performance_summary",
        "get_roadmap_progress",
        "get_exam_prep_progress",
        "calculate_learning_progress",
    ),
    "chatbot_student": (
        "get_authenticated_student_profile",
        "get_student_academic_details",
        "get_student_career_goals",
        "get_student_skills",
        "get_student_learning_preferences",
        "get_career_requirements",
        "get_career_required_skills",
        "get_skill_details",
        "compare_student_skills",
        "identify_skill_gaps",
        "get_relevant_career_resources",
        "get_assessment_performance",
        "get_previous_assessment_attempts",
        "generate_practical_assessment",
        "generate_branch_specific_questions",
        "get_daily_quiz_questions",
        "get_existing_roadmap",
        "get_roadmap_progress",
        "suggest_roadmap_adjustments",
        "generate_learning_roadmap",
        "update_student_career_goal",
        "get_student_progress",
        "get_skill_development_history",
        "get_quiz_performance",
        "get_assessment_performance_summary",
        "calculate_learning_progress",
        "search_learning_resources",
        "get_job_preparation_resources",
        "get_exam_preparation_resources",
        "get_branch_specific_resources",
    ),
    "admin_governance": (
        "admin_manage_question_bank_status",
    ),
}


def get_all_tool_specs(db: Session) -> dict[str, GeminiToolSpec]:
    """Build and index all registered CareerPilot tools keyed by unique tool name."""
    all_specs = (
        build_profile_tools(db)
        + build_career_skill_tools(db)
        + build_exam_tools(db)
        + build_assessment_tools(db)
        + build_roadmap_tools(db)
        + build_progress_tools(db)
        + build_resource_tools(db)
        + build_skill_dev_tools(db)
    )
    by_name: dict[str, GeminiToolSpec] = {}
    for spec in all_specs:
        if spec.name in by_name:
            raise RuntimeError(f"Duplicate tool registration detected: {spec.name}")
        by_name[spec.name] = spec
    return by_name


def get_tools_for_agent(
    agent_name: str,
    *,
    db: Session,
    role: str = "student",
) -> list[GeminiToolSpec]:
    """Return the least-privilege GeminiToolSpec allowlist permitted for an agent and role."""
    allowlist = AGENT_TOOL_ALLOWLISTS.get(agent_name)
    if allowlist is None:
        raise KeyError(f"Unknown agent allowlist: {agent_name}")

    catalog = get_all_tool_specs(db)
    selected: list[GeminiToolSpec] = []
    for name in allowlist:
        spec = catalog.get(name)
        if spec is None:
            raise RuntimeError(f"Allowlist references unregistered tool '{name}' in '{agent_name}'")
        if role not in spec.allowed_roles:
            continue
        if spec.permission_level == "admin_only" and role != "admin":
            continue
        selected.append(spec)
    return selected


def list_tool_metadata(db: Session) -> list[dict[str, Any]]:
    """Inspectable catalog of all registered Python tools and their permission tiers."""
    catalog = get_all_tool_specs(db)
    return [
        {
            "name": spec.name,
            "description": spec.description,
            "permission_level": spec.permission_level,
            "allowed_roles": list(spec.allowed_roles),
            "input_schema": spec.input_schema.model_json_schema(),
        }
        for spec in catalog.values()
    ]
