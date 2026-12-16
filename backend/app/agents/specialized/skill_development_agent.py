"""Agent 4: Skill Development Agent generating structured topics, exercises, and verified resources."""
from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.student_context import ensure_catalog_seeded, safe_json_loads, upsert_career_goal
from app.models.module2 import SkillDevelopmentModule
from app.models.resource import LearningResource
from app.models.skill import Skill
from app.models.user import User


class _LLMSkillTopicItem(BaseModel):
    topic_title: str
    learning_objectives: list[str] = Field(min_length=2, max_length=5)
    practice_exercise: str


class _LLMSkillCurriculum(BaseModel):
    topics: list[_LLMSkillTopicItem] = Field(min_length=3, max_length=5)


_CURRICULUM_TEMPLATES: dict[str, dict[str, list[dict[str, Any]]]] = {
    "beginner": {
        "default": [
            {
                "topic_title": "{skill} Core Syntax & Environment Setup",
                "learning_objectives": [
                    "Configure the development environment and run starter programs in {skill}.",
                    "Understand foundational types, variables, expressions, and control flow.",
                ],
                "practice_exercise": "Build a clean CLI utility demonstrating input validation, conditionals, and loops using {skill}.",
            },
            {
                "topic_title": "{skill} Functions, Modularity & Data Structures",
                "learning_objectives": [
                    "Structure reusable functions/modules with clear parameters and return types.",
                    "Manipulate lists, maps/dictionaries, and collections cleanly.",
                ],
                "practice_exercise": "Implement a student task tracker supporting add, filter, and summary operations in {skill}.",
            },
            {
                "topic_title": "{skill} Error Handling & Mini Practice Project",
                "learning_objectives": [
                    "Handle invalid inputs and runtime errors gracefully.",
                    "Write simple unit checks to verify expected output.",
                ],
                "practice_exercise": "Create a small menu-driven mini application in {skill} with automated edge-case checks.",
            },
        ]
    },
    "intermediate": {
        "default": [
            {
                "topic_title": "{skill} Architecture & Design Patterns",
                "learning_objectives": [
                    "Separate business logic, validation, and persistence cleanly in {skill}.",
                    "Apply standard patterns, abstractions, and error boundaries.",
                ],
                "practice_exercise": "Refactor a single-file script into modular {skill} components with clean interfaces.",
            },
            {
                "topic_title": "{skill} Persistence, APIs & Integration",
                "learning_objectives": [
                    "Connect {skill} workflows to databases or external services reliably.",
                    "Validate payloads and handle transactional failures.",
                ],
                "practice_exercise": "Implement CRUD operations with persistent storage and structured validation in {skill}.",
            },
            {
                "topic_title": "{skill} Debugging, Testing & Performance",
                "learning_objectives": [
                    "Write automated tests covering normal and error paths.",
                    "Profile bottlenecks and eliminate redundant computation.",
                ],
                "practice_exercise": "Add at least 5 automated tests verifying edge cases in your {skill} module.",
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
                "practice_exercise": "Benchmark and optimize a concurrent workload or complex query in {skill}.",
            },
            {
                "topic_title": "{skill} Security Hardening & Production Readiness",
                "learning_objectives": [
                    "Identify common security pitfalls and apply input/auth hardening.",
                    "Add structured logging, metrics, and health diagnostics.",
                ],
                "practice_exercise": "Audit an existing {skill} project and fix security, logging, and reliability gaps.",
            },
            {
                "topic_title": "{skill} End-to-End Capstone Implementation",
                "learning_objectives": [
                    "Deliver a production-grade portfolio artifact showcasing {skill}.",
                    "Document trade-offs, setup steps, and test coverage.",
                ],
                "practice_exercise": "Complete and test an end-to-end capstone feature built around {skill}.",
            },
        ]
    },
}


def run_skill_development_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    skill_name: str,
    level: str = "beginner",
) -> dict[str, Any]:
    """Create or retrieve personalized skill development modules and verified resources."""
    ensure_catalog_seeded(db)
    clean_name = skill_name.strip()
    db_skill = db.query(Skill).filter(Skill.name.ilike(clean_name)).first()
    resolved_name = db_skill.name if db_skill else clean_name
    category = db_skill.category if db_skill and db_skill.category else "Programming & Tech"

    upsert_career_goal(
        db,
        user,
        goal_type="skill_development",
        target_skill=resolved_name,
    )

    # Query verified resources for this skill (never invent fake URLs)
    resource_rows = (
        db.query(LearningResource)
        .filter(LearningResource.skill_id == db_skill.id)
        .all()
        if db_skill
        else []
    )
    verified_res = [
        {
            "title": r.title,
            "url": r.url,
            "type": r.resource_type,
            "difficulty": r.difficulty,
            "provider": r.provider or "Official Docs",
        }
        for r in resource_rows
    ]

    existing = (
        db.query(SkillDevelopmentModule)
        .filter(
            SkillDevelopmentModule.user_id == user.id,
            SkillDevelopmentModule.skill_name.ilike(resolved_name),
            SkillDevelopmentModule.difficulty_level == level,
        )
        .order_by(SkillDevelopmentModule.id.asc())
        .all()
    )

    mode = "stored"
    run_id = None
    if not existing:
        llm_out, mode, run_id = invoke_structured_llm(
            system_prompt=(
                "You are the CareerPilot Skill Development Agent. Divide the requested skill into "
                "3 focused learning topics tailored to the requested difficulty level."
            ),
            user_prompt=(
                f"Skill: {resolved_name} ({category})\n"
                f"Level: {level}\n"
                f"Student Background: {student_ctx.get('academic')}\n"
                "Return 3 topics with topic_title, 2-3 learning_objectives, and 1 practical practice_exercise."
            ),
            schema_model=_LLMSkillCurriculum,
            run_name="skill_development_agent",
        )
        if llm_out is not None:
            topics_spec = [t.model_dump() for t in llm_out.topics]
        else:
            raw_templates = _CURRICULUM_TEMPLATES.get(level, _CURRICULUM_TEMPLATES["beginner"])["default"]
            topics_spec = [
                {
                    "topic_title": t["topic_title"].format(skill=resolved_name),
                    "learning_objectives": [obj.format(skill=resolved_name) for obj in t["learning_objectives"]],
                    "practice_exercise": t["practice_exercise"].format(skill=resolved_name),
                }
                for t in raw_templates
            ]

        for item in topics_spec:
            row = SkillDevelopmentModule(
                user_id=user.id,
                skill_id=db_skill.id if db_skill else None,
                skill_name=resolved_name,
                category=category,
                difficulty_level=level,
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
                SkillDevelopmentModule.difficulty_level == level,
            )
            .order_by(SkillDevelopmentModule.id.asc())
            .all()
        )

    modules_out = [
        {
            "id": m.id,
            "skill_name": m.skill_name,
            "category": m.category,
            "difficulty_level": m.difficulty_level,
            "topic_title": m.topic_title,
            "learning_objectives": safe_json_loads(m.learning_objectives_json, []),
            "practice_exercise": m.practice_exercise,
            "resources": safe_json_loads(m.resources_json, []) or verified_res,
            "completed": m.completed,
        }
        for m in existing
    ]
    completed_count = sum(1 for m in modules_out if m["completed"])

    return {
        "skill_name": resolved_name,
        "category": category,
        "level": level,
        "modules": modules_out,
        "completed_count": completed_count,
        "total_count": len(modules_out),
        "execution_mode": mode,
        "langsmith_run_id": run_id,
    }
