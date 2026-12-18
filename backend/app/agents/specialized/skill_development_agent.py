"""Agent 4: Gemini-powered Agentic Skill Development Agent for CareerPilot."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable
import uuid

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.agents import llm_client
from app.agents.gemini_engine import (
    GeminiEngineResult,
    GeminiExecutionContext,
    is_gemini_configured,
    run_gemini_function_calling,
)
from app.agents.student_context import ensure_catalog_seeded, safe_json_loads, upsert_career_goal
from app.models.module2 import JobRole, SkillDevelopmentModule
from app.models.resource import LearningResource
from app.models.skill import Skill, StudentSkill
from app.models.user import StudentProfile, User
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.personalization_search_service import list_personalized_resources
from app.services.recommendation_service import get_role_detail_personalized

logger = logging.getLogger("careerpilot.skill_development")

VALID_LEVELS = {"beginner", "intermediate", "advanced"}

_SKILL_DEV_SYSTEM_INSTRUCTION = """You are the CareerPilot Skill Development Agent.
Your responsibility is to evaluate the authenticated student's skill profile, target career requirements, identified skill gaps, and verified database learning resources, and produce a realistic, personalized learning plan for the requested skill.

Operating rules:
1. You do NOT have the student's current proficiency, target career gaps, prior skill-development modules, existing roadmap, or verified learning resources upfront. You MUST inspect them dynamically using the provided read-only tools before finalizing a plan.
2. Inspect returned tool responses iteratively before deciding your next step:
   - Start by checking `get_skill_learning_context` and `get_student_skills` to inspect branch, active career goal, and recorded proficiency levels.
   - Check `get_skill_details` and `get_skill_development_history` to inspect existing modules or incomplete lessons.
   - Check `identify_skill_gaps` or `get_stored_skill_gaps` when target career alignment or missing competencies matter.
   - Discover learning materials via `search_skill_learning_resources` (and inspect specifics with `get_skill_resource_details` or `get_branch_specific_resources` when needed).
   - Run `evaluate_learning_plan_coverage` on your draft topic sequence and study schedule. If `revision_needed` is true (e.g., gaps uncovered, insufficient topics, missing verified resources, or tight weekly hours), revise your topic order, schedule, or missing-resource notices before outputting final JSON.
3. CRITICAL GROUNDING RULES:
   - NEVER invent external resource URLs, course links, or providers not returned by CareerPilot database tools.
   - NEVER report unverified resources as verified.
   - NEVER fabricate student skill proficiencies, assessment scores, or quiz performance.
   - Do NOT include project-recommendation lists or project portfolio pitches; keep focus on conceptual mastery, practical skill drills, and verified learning resources.
4. Honest missing-data reporting:
   - If `search_skill_learning_resources` shows `verified_count == 0`, state explicitly in `missing_info` and `strategy_summary` that no verified catalog resources were found for that skill yet.
   - If profile branch, target role, or recorded skills are missing, record them clearly in `missing_info`.

Return ONLY valid JSON (no surrounding markdown fences or extra prose) matching this schema:
{
  "strategy_summary": "<concise personalized explanation grounded in inspected skills, gaps, and verified resources>",
  "current_proficiency": <integer 0..5 from inspected student record>,
  "required_proficiency": <integer 1..5>,
  "priority_skills": [
    {
      "skill_name": "<skill or sub-topic name>",
      "priority": "<high|medium|low>",
      "reason": "<brief rationale from inspected gap/goal data>"
    }
  ],
  "topics": [
    {
      "topic_title": "<focused topic title>",
      "learning_objectives": ["<2 to 4 concise objectives>"],
      "practice_exercise": "<concrete hands-on coding/technical drill without project recommendations>",
      "estimated_hours": <integer >= 1>,
      "resource_titles": ["<exact titles from verified DB tool results, or empty list>"]
    }
  ],
  "estimated_duration": "<realistic duration e.g. '3 weeks (~6 hrs/week)'>",
  "weekly_schedule": [
    {
      "week": <integer >= 1>,
      "focus_topics": ["<topic titles covered>"],
      "planned_hours": <integer >= 1>,
      "milestone": "<concrete learning outcome milestone>"
    }
  ],
  "expected_outcomes": ["<measurable capability gained>"],
  "evaluation_criteria": ["<how readiness will be verified>"],
  "gaps_addressed": ["<skill gaps covered>"],
  "verified_resource_titles": ["<exact verified resource titles from tool results>"],
  "missing_info": ["<missing profile fields or missing_verified_resources notices if any>"],
  "evidence_used": ["<tool names inspected>"]
}
"""


class _LLMPrioritySkillItem(BaseModel):
    skill_name: str = Field(min_length=1, max_length=120)
    priority: str = Field(default="medium", max_length=20)
    reason: str = Field(min_length=1, max_length=400)


class _LLMWeeklyScheduleItem(BaseModel):
    week: int = Field(ge=1, le=24)
    focus_topics: list[str] = Field(min_length=1, max_length=6)
    planned_hours: int = Field(ge=1, le=70)
    milestone: str = Field(min_length=1, max_length=300)


class _LLMSkillTopicItem(BaseModel):
    topic_title: str = Field(min_length=1, max_length=180)
    learning_objectives: list[str] = Field(min_length=2, max_length=5)
    practice_exercise: str = Field(min_length=1, max_length=600)
    estimated_hours: int = Field(default=6, ge=1, le=40)
    resource_titles: list[str] = Field(default_factory=list, max_length=6)


class _LLMSkillDevelopmentOutput(BaseModel):
    strategy_summary: str = Field(min_length=1)
    current_proficiency: int = Field(default=0, ge=0, le=5)
    required_proficiency: int = Field(default=4, ge=1, le=5)
    priority_skills: list[_LLMPrioritySkillItem] = Field(default_factory=list, max_length=10)
    topics: list[_LLMSkillTopicItem] = Field(min_length=3, max_length=5)
    estimated_duration: str = Field(min_length=1, max_length=120)
    weekly_schedule: list[_LLMWeeklyScheduleItem] = Field(default_factory=list, max_length=12)
    expected_outcomes: list[str] = Field(default_factory=list, max_length=8)
    evaluation_criteria: list[str] = Field(default_factory=list, max_length=8)
    gaps_addressed: list[str] = Field(default_factory=list, max_length=10)
    verified_resource_titles: list[str] = Field(default_factory=list, max_length=10)
    missing_info: list[str] = Field(default_factory=list, max_length=10)
    evidence_used: list[str] = Field(default_factory=list, max_length=15)


_CURRICULUM_TEMPLATES: dict[str, dict[str, list[dict[str, Any]]]] = {
    "beginner": {
        "default": [
            {
                "topic_title": "{skill} Core Syntax & Environment Setup",
                "learning_objectives": [
                    "Configure the development environment and run starter exercises in {skill}.",
                    "Understand foundational types, expressions, variables, and control flow.",
                ],
                "practice_exercise": "Implement clean input-validation and branching drills using core {skill} syntax.",
            },
            {
                "topic_title": "{skill} Functions, Modularity & Data Structures",
                "learning_objectives": [
                    "Structure reusable functions/modules with clear inputs and return values.",
                    "Manipulate lists, maps/dictionaries, and collections cleanly.",
                ],
                "practice_exercise": "Write modular {skill} routines to add, filter, and summarize structured records.",
            },
            {
                "topic_title": "{skill} Error Handling & Verification Drills",
                "learning_objectives": [
                    "Handle invalid inputs and runtime exceptions gracefully.",
                    "Verify expected outputs across boundary test cases.",
                ],
                "practice_exercise": "Solve edge-case validation and debugging exercises in {skill} with automated checks.",
            },
        ]
    },
    "intermediate": {
        "default": [
            {
                "topic_title": "{skill} Architecture & Design Patterns",
                "learning_objectives": [
                    "Separate business logic, validation, and state handling cleanly in {skill}.",
                    "Apply standard patterns, abstractions, and error boundaries.",
                ],
                "practice_exercise": "Refactor monolithic {skill} logic into modular components with clear interfaces.",
            },
            {
                "topic_title": "{skill} Persistence, APIs & Integration",
                "learning_objectives": [
                    "Connect {skill} workflows reliably to storage or service boundaries.",
                    "Validate payloads and handle transactional failures.",
                ],
                "practice_exercise": "Implement structured CRUD validation and error recovery exercises in {skill}.",
            },
            {
                "topic_title": "{skill} Debugging, Testing & Performance",
                "learning_objectives": [
                    "Write automated tests covering normal and error paths.",
                    "Profile bottlenecks and eliminate redundant computation.",
                ],
                "practice_exercise": "Add at least 5 automated edge-case assertions verifying your {skill} module.",
            },
        ]
    },
    "advanced": {
        "default": [
            {
                "topic_title": "{skill} Concurrency, Scalability & Internals",
                "learning_objectives": [
                    "Reason about concurrency, memory/thread safety, and execution internals in {skill}.",
                    "Design resilient fault-tolerant execution flows.",
                ],
                "practice_exercise": "Benchmark and optimize a concurrent workload or complex query drill in {skill}.",
            },
            {
                "topic_title": "{skill} Security Hardening & Reliability",
                "learning_objectives": [
                    "Identify common security pitfalls and apply input/auth hardening.",
                    "Add structured logging, metrics, and health diagnostics.",
                ],
                "practice_exercise": "Audit a {skill} workflow and fix validation, logging, and reliability gaps.",
            },
            {
                "topic_title": "{skill} Architecture Review & Optimization Mastery",
                "learning_objectives": [
                    "Evaluate architectural trade-offs and latency constraints in {skill}.",
                    "Document failure modes and verify regression coverage.",
                ],
                "practice_exercise": "Optimize an end-to-end {skill} processing workflow under strict latency and correctness tests.",
            },
        ]
    },
}


def _can_invoke_gemini(client_override: Any | None) -> bool:
    """Return True when Gemini execution should run, respecting live-LLM disable hooks in tests."""
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _build_skill_dev_user_prompt(
    *,
    skill_name: str,
    level: str,
    hours_per_week: int | None,
    target_role: str | None,
    student_branch: str | None,
    preferred_domain: str | None,
) -> str:
    """Construct a privacy-minimized prompt with zero student PII or internal IDs."""
    parts = [
        "Build a personalized, evidence-based skill development plan for the current authenticated student.",
        f"Requested skill to develop: {skill_name}",
        f"Target difficulty level: {level}",
    ]
    if hours_per_week is not None:
        parts.append(f"Available weekly study budget: {hours_per_week} hours/week")
    else:
        parts.append("No explicit weekly hours specified; assume a realistic baseline (e.g. 6 hours/week) unless progress indicates otherwise.")
    if target_role and target_role.strip():
        parts.append(f"Target career role for alignment: {target_role.strip()}")
    if student_branch and student_branch.strip():
        parts.append(f"Registered academic branch: {student_branch.strip()}")
    if preferred_domain and preferred_domain.strip():
        parts.append(f"Preferred study domain: {preferred_domain.strip()}")
    parts.append(
        "Use the read-only CareerPilot tools dynamically to inspect the student's profile context, skill proficiency, "
        "career gaps, existing modules/roadmaps, and verified database learning resources, evaluate plan coverage, and output valid JSON."
    )
    return "\n".join(parts)


def _parse_agentic_skill_dev_json(raw_text: str) -> _LLMSkillDevelopmentOutput | None:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()

    candidate = cleaned
    if not candidate.startswith("{"):
        match = re.search(r"\{.*\}", candidate, flags=re.DOTALL)
        if match:
            candidate = match.group(0)

    try:
        data = json.loads(candidate)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None

    try:
        return _LLMSkillDevelopmentOutput.model_validate(data)
    except ValidationError:
        return None


def _is_strictly_verified_resource(row: LearningResource) -> bool:
    status = str(getattr(row, "verification_status", "verified") or "verified").strip().lower()
    return (
        bool(row.is_verified)
        and status == "verified"
        and str(row.resource_type or "").strip().lower() != "project"
    )


def _fetch_verified_resources(
    db: Session,
    user: User,
    *,
    db_skill: Skill | None,
    resolved_name: str,
    target_role: str | None,
) -> tuple[list[dict[str, Any]], int]:
    """Return strictly verified DB resources only plus count of unverified matches."""
    strict_rows = (
        db.query(LearningResource)
        .filter(LearningResource.skill_id == db_skill.id)
        .order_by(LearningResource.id.desc())
        .all()
        if db_skill
        else []
    )

    # Also consult personalized catalog search (strictly filtering out unverified & project items)
    personalized = list_personalized_resources(
        db,
        user,
        topic=resolved_name,
        role=target_role,
        verified_only=False,
    )
    pers_ids = [
        item["id"]
        for item in personalized.get("resources", [])
        if item.get("id") and str(item.get("resource_type") or "").lower() != "project"
    ]
    by_id: dict[int, LearningResource] = {r.id: r for r in strict_rows}
    if pers_ids:
        for row in db.query(LearningResource).filter(LearningResource.id.in_(pers_ids)).all():
            by_id.setdefault(row.id, row)

    verified_res: list[dict[str, Any]] = []
    unverified_count = 0
    seen_ids: set[int] = set()
    for row in by_id.values():
        if row.id in seen_ids or str(row.resource_type or "").lower() == "project":
            continue
        seen_ids.add(row.id)
        if _is_strictly_verified_resource(row):
            verified_res.append(
                {
                    "id": row.id,
                    "title": row.title,
                    "url": row.url,
                    "type": row.resource_type,
                    "difficulty": row.difficulty,
                    "provider": row.provider or "Official Docs",
                    "is_verified": True,
                }
            )
        else:
            unverified_count += 1

    return verified_res[:8], unverified_count


def _build_authoritative_skill_metrics(
    db: Session,
    user: User,
    *,
    db_skill: Skill | None,
    resolved_name: str,
    target_role: str | None,
) -> dict[str, Any]:
    """Compute authoritative current proficiency and target-role gap facts from SQLite."""
    current_prof = 0
    current_status = "not_started"
    if db_skill:
        student_row = (
            db.query(StudentSkill)
            .filter(StudentSkill.user_id == user.id, StudentSkill.skill_id == db_skill.id)
            .first()
        )
        if student_row:
            current_prof = int(student_row.proficiency or 0)
            current_status = student_row.status or ("completed" if current_prof >= 4 else "learning")

    required_prof = 4
    gap_skills: list[str] = []
    resolved_role_title: str | None = None
    if target_role:
        lowered = target_role.strip().lower()
        roles = db.query(JobRole).all()
        role = next((r for r in roles if r.title.lower() == lowered), None) or next(
            (r for r in roles if lowered in r.title.lower() or r.title.lower() in lowered),
            None,
        )
        if role:
            resolved_role_title = role.title
            detail = get_role_detail_personalized(db, user, role.id)
            if detail:
                for row in detail.get("skill_rows", []):
                    if row["skill_name"].lower() == resolved_name.lower():
                        required_prof = int(row.get("required_level", 4) or 4)
                    if not row.get("is_optional") and row.get("status") != "completed":
                        gap_skills.append(row["skill_name"])

    return {
        "current_proficiency": current_prof,
        "current_status": current_status,
        "required_proficiency": required_prof,
        "gap_skills": gap_skills,
        "resolved_role_title": resolved_role_title,
    }


def _build_deterministic_curriculum(resolved_name: str, level: str) -> list[dict[str, Any]]:
    raw_templates = _CURRICULUM_TEMPLATES.get(level, _CURRICULUM_TEMPLATES["beginner"])["default"]
    return [
        {
            "topic_title": t["topic_title"].format(skill=resolved_name),
            "learning_objectives": [obj.format(skill=resolved_name) for obj in t["learning_objectives"]],
            "practice_exercise": t["practice_exercise"].format(skill=resolved_name),
            "estimated_hours": 6 if level == "beginner" else (8 if level == "intermediate" else 10),
        }
        for t in raw_templates
    ]


def _build_deterministic_strategy(
    *,
    resolved_name: str,
    level: str,
    metrics: dict[str, Any],
    topics_spec: list[dict[str, Any]],
    verified_res: list[dict[str, Any]],
    hours_per_week: int,
    missing_info: list[str],
) -> dict[str, Any]:
    total_hours = sum(int(t.get("estimated_hours", 6) or 6) for t in topics_spec)
    est_weeks = max(1, (total_hours + hours_per_week - 1) // hours_per_week)
    gap_skills = metrics.get("gap_skills") or [resolved_name]
    if resolved_name not in gap_skills:
        gap_skills = [resolved_name] + [g for g in gap_skills[:4] if g != resolved_name]

    weekly_schedule = []
    for idx, t in enumerate(topics_spec[:est_weeks], start=1):
        weekly_schedule.append(
            {
                "week": idx,
                "focus_topics": [t["topic_title"]],
                "planned_hours": min(hours_per_week, int(t.get("estimated_hours", 6) or 6)),
                "milestone": f"Complete practice drills and edge-case checks for {t['topic_title']}.",
            }
        )

    summary = (
        f"Structured {level}-level development plan for {resolved_name} "
        f"(current proficiency {metrics['current_proficiency']}/5, target {metrics['required_proficiency']}/5) "
        f"spanning ~{est_weeks} week(s) at {hours_per_week} hrs/week."
    )
    if not verified_res:
        summary += " Note: No verified learning resources were found in the CareerPilot catalog for this skill yet."

    return {
        "strategy_summary": summary,
        "current_proficiency": metrics["current_proficiency"],
        "required_proficiency": metrics["required_proficiency"],
        "priority_skills": [
            {
                "skill_name": s,
                "priority": "high" if i == 0 else "medium",
                "reason": "Direct requested skill focus" if i == 0 else "Related role skill gap from profile analysis",
            }
            for i, s in enumerate(gap_skills[:5])
        ],
        "estimated_duration": f"{est_weeks} week(s) (~{hours_per_week} hrs/week)",
        "weekly_schedule": weekly_schedule,
        "expected_outcomes": [
            f"Raise practical mastery of {resolved_name} toward proficiency {metrics['required_proficiency']}/5.",
            f"Complete {len(topics_spec)} verified conceptual and drill milestones.",
        ],
        "evaluation_criteria": [
            "Pass edge-case practice drills for every module.",
            "Demonstrate gap reduction via Skill Analysis or Daily Assessment.",
        ],
        "gaps_addressed": gap_skills[:6],
        "verified_resources": verified_res,
        "missing_info": missing_info,
    }


def _reconcile_verified_resources(
    requested_titles: list[str],
    verified_db_resources: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Restrict strategy resources strictly to verified DB rows; drop unverified/invented links."""
    if not verified_db_resources:
        return []
    if not requested_titles:
        return verified_db_resources
    title_map = {r["title"].strip().lower(): r for r in verified_db_resources}
    matched: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for t in requested_titles:
        cand = title_map.get(t.strip().lower())
        if cand and cand["id"] not in seen_ids:
            seen_ids.add(cand["id"])
            matched.append(cand)
    return matched or verified_db_resources


def run_skill_development_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    skill_name: str,
    level: str = "beginner",
    hours_per_week: int | None = None,
    target_role: str | None = None,
    use_llm: bool = True,
    persist_modules: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run Gemini-powered agentic skill development with read-only tools and deterministic fallback."""
    llm_client.configure_langsmith_env()
    ensure_catalog_seeded(db)

    clean_name = (skill_name or "").strip()
    if not clean_name:
        raise ValueError("skill_name must not be empty.")
    norm_level = (level or "beginner").strip().lower()
    if norm_level not in VALID_LEVELS:
        raise ValueError(f"Unsupported difficulty level '{level}'. Choose beginner, intermediate, or advanced.")

    db_skill = db.query(Skill).filter(Skill.name.ilike(clean_name)).first()
    resolved_name = db_skill.name if db_skill else clean_name
    category = db_skill.category if db_skill and db_skill.category else "Programming & Tech"

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    raw_dept = profile.department if profile else None
    norm_branch = normalize_branch_code(raw_dept)
    effective_role = (
        (target_role.strip() if target_role and target_role.strip() else None)
        or (profile.target_job_role if profile else None)
    )
    effective_hours = hours_per_week if hours_per_week is not None else 6

    if persist_modules:
        upsert_career_goal(
            db,
            user,
            goal_type="skill_development",
            target_skill=resolved_name,
        )

    verified_res, unverified_count = _fetch_verified_resources(
        db,
        user,
        db_skill=db_skill,
        resolved_name=resolved_name,
        target_role=effective_role,
    )
    metrics = _build_authoritative_skill_metrics(
        db,
        user,
        db_skill=db_skill,
        resolved_name=resolved_name,
        target_role=effective_role,
    )

    missing_info: list[str] = []
    if not raw_dept:
        missing_info.append("department")
    if not effective_role:
        missing_info.append("target_job_role")
    if not (student_ctx.get("skills") or []):
        missing_info.append("recorded_skills")
    if not verified_res:
        missing_info.append(f"missing_verified_resources:{resolved_name}")

    existing = (
        db.query(SkillDevelopmentModule)
        .filter(
            SkillDevelopmentModule.user_id == user.id,
            SkillDevelopmentModule.skill_name.ilike(resolved_name),
            SkillDevelopmentModule.difficulty_level == norm_level,
        )
        .order_by(SkillDevelopmentModule.id.asc())
        .all()
    )

    engine_res: GeminiEngineResult | None = None
    parsed_plan: _LLMSkillDevelopmentOutput | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        # Strictly read-only allowlist (no PII tools, no unchecked writes)
        tools = get_tools_for_agent("skill_development_agent", db=db, role=user.role)
        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=f"skill-dev-{uuid.uuid4().hex[:12]}",
            agent_name="skill_development_agent",
            cancelled_check=cancelled_check,
        )
        engine_res = run_gemini_function_calling(
            system_instruction=_SKILL_DEV_SYSTEM_INSTRUCTION,
            user_prompt=_build_skill_dev_user_prompt(
                skill_name=resolved_name,
                level=norm_level,
                hours_per_week=hours_per_week,
                target_role=effective_role,
                student_branch=norm_branch,
                preferred_domain=profile.preferred_domain if profile else None,
            ),
            tools=tools,
            context=exec_ctx,
            max_iterations=max_iterations,
            max_tool_calls=max_tool_calls,
            max_duration_seconds=max_duration_seconds,
            client_override=client_override,
        )
        run_id = exec_ctx.execution_id

        if engine_res.ok:
            parsed_plan = _parse_agentic_skill_dev_json(engine_res.answer or "")
            if parsed_plan is not None:
                mode = engine_res.execution_mode
            else:
                mode = "structured_fallback"
                fallback_reason = "unparseable_gemini_output"
        else:
            mode = "structured_fallback"
            fallback_reason = engine_res.error_reason or engine_res.execution_mode
    else:
        fallback_reason = "llm_disabled" if not use_llm else "gemini_not_configured"

    if mode in {"gemini_agentic", "gemini_single_shot"} and parsed_plan is not None:
        topics_spec = [t.model_dump() for t in parsed_plan.topics]
        merged_missing = list(missing_info)
        for note in parsed_plan.missing_info:
            if note and note not in merged_missing:
                merged_missing.append(note)

        # Reconcile authoritative numeric proficiency & strictly verified DB URLs
        grounded_resources = _reconcile_verified_resources(parsed_plan.verified_resource_titles, verified_res)
        strategy_summary = parsed_plan.strategy_summary
        if not verified_res and "no verified" not in strategy_summary.lower():
            strategy_summary += " Note: No verified catalog resources were found for this skill in CareerPilot."

        learning_strategy: dict[str, Any] = {
            "strategy_summary": strategy_summary,
            "current_proficiency": metrics["current_proficiency"],
            "required_proficiency": metrics["required_proficiency"] if effective_role else parsed_plan.required_proficiency,
            "priority_skills": [p.model_dump() for p in parsed_plan.priority_skills]
            or [
                {
                    "skill_name": resolved_name,
                    "priority": "high",
                    "reason": "Primary skill requested for structured development.",
                }
            ],
            "estimated_duration": parsed_plan.estimated_duration,
            "weekly_schedule": [w.model_dump() for w in parsed_plan.weekly_schedule],
            "expected_outcomes": parsed_plan.expected_outcomes,
            "evaluation_criteria": parsed_plan.evaluation_criteria,
            "gaps_addressed": parsed_plan.gaps_addressed or metrics["gap_skills"] or [resolved_name],
            "verified_resources": grounded_resources,
            "missing_info": merged_missing,
        }
    else:
        topics_spec = _build_deterministic_curriculum(resolved_name, norm_level)
        learning_strategy = _build_deterministic_strategy(
            resolved_name=resolved_name,
            level=norm_level,
            metrics=metrics,
            topics_spec=topics_spec,
            verified_res=verified_res,
            hours_per_week=effective_hours,
            missing_info=missing_info,
        )

    # Persist SkillDevelopmentModule rows only when absent (prevents duplicates on repeat calls)
    if not existing and persist_modules:
        for item in topics_spec:
            row = SkillDevelopmentModule(
                user_id=user.id,
                skill_id=db_skill.id if db_skill else None,
                skill_name=resolved_name,
                category=category,
                difficulty_level=norm_level,
                topic_title=item["topic_title"],
                learning_objectives_json=json.dumps(item["learning_objectives"]),
                practice_exercise=item["practice_exercise"],
                resources_json=json.dumps(verified_res),
                completed=False,
            )
            db.add(row)
        db.commit()
        existing = (
            db.query(SkillDevelopmentModule)
            .filter(
                SkillDevelopmentModule.user_id == user.id,
                SkillDevelopmentModule.skill_name.ilike(resolved_name),
                SkillDevelopmentModule.difficulty_level == norm_level,
            )
            .order_by(SkillDevelopmentModule.id.asc())
            .all()
        )

    if existing:
        modules_out = [
            {
                "id": m.id,
                "skill_name": m.skill_name,
                "category": m.category,
                "difficulty_level": m.difficulty_level,
                "topic_title": m.topic_title,
                "learning_objectives": safe_json_loads(m.learning_objectives_json, []),
                "practice_exercise": m.practice_exercise,
                "resources": [
                    r
                    for r in (safe_json_loads(m.resources_json, []) or verified_res)
                    if r.get("url") and str(r.get("type", "")).lower() != "project"
                ],
                "completed": m.completed,
            }
            for m in existing
        ]
    else:
        # Read-only preview when persist_modules=False and no existing rows yet
        modules_out = [
            {
                "id": -(idx + 1),
                "skill_name": resolved_name,
                "category": category,
                "difficulty_level": norm_level,
                "topic_title": item["topic_title"],
                "learning_objectives": item["learning_objectives"],
                "practice_exercise": item["practice_exercise"],
                "resources": verified_res,
                "completed": False,
            }
            for idx, item in enumerate(topics_spec)
        ]

    completed_count = sum(1 for m in modules_out if m["completed"])

    tool_trace_payload = [
        {
            "iteration": item.iteration,
            "call_index": item.call_index,
            "tool_name": item.tool_name,
            "arguments": item.arguments,
            "status": item.status,
            "duration_ms": item.duration_ms,
            "error_message": item.error_message,
        }
        for item in (engine_res.tool_trace if engine_res else [])
    ]

    agent_telemetry: dict[str, Any] = {
        "execution_mode": mode,
        "engine_execution_mode": engine_res.execution_mode if engine_res else "deterministic_fallback",
        "is_agentic": mode == "gemini_agentic",
        "student_branch": norm_branch,
        "verified_resources_count": len(verified_res),
        "unverified_resources_excluded": unverified_count,
        "model": engine_res.model if engine_res else None,
        "iterations": engine_res.iterations if engine_res else 0,
        "tool_calls_count": engine_res.tool_calls_count if engine_res else 0,
        "tools_called": [item["tool_name"] for item in tool_trace_payload],
        "tool_trace": tool_trace_payload,
        "retry_count": engine_res.retry_count if engine_res else 0,
        "duration_ms": engine_res.duration_ms if engine_res else 0,
        "token_usage": engine_res.token_usage if engine_res else {},
        "fallback_reason": fallback_reason,
        "missing_info": learning_strategy["missing_info"],
        "evidence_used": (
            parsed_plan.evidence_used
            if parsed_plan and parsed_plan.evidence_used
            else ["student_profile", "skill_catalog", "learning_resources"]
        ),
    }

    logger.info(
        "skill_development_agent completed skill=%s level=%s branch=%s mode=%s tool_calls=%s iterations=%s fallback_reason=%s",
        resolved_name,
        norm_level,
        norm_branch,
        mode,
        agent_telemetry["tool_calls_count"],
        agent_telemetry["iterations"],
        fallback_reason,
    )

    return {
        "skill_name": resolved_name,
        "category": category,
        "level": norm_level,
        "modules": modules_out,
        "completed_count": completed_count,
        "total_count": len(modules_out),
        "execution_mode": mode,
        "learning_strategy": learning_strategy,
        "langsmith_run_id": run_id,
        "agent_telemetry": agent_telemetry,
    }
