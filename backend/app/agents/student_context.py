"""Student context loader and catalog bootstrap shared across Module 2 agents."""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings

from app.models.career_recommendation import AcademicBranch
from app.models.module2 import (
    AssessmentResult,
    CareerGoal,
    ExamCatalog,
    JobRole,
    LearningRoadmap,
    QuizAttempt,
    SkillDevelopmentModule,
    StudentProgress,
)
from app.models.skill import Skill, StudentSkill
from app.models.user import StudentProfile, User
from app.services.branch_exam_resource_seed import seed_branch_exams_and_resources
from app.services.career_recommendation_seed import seed_career_recommendations_catalog
from app.services.module2_seed import seed_module2_catalog

PROFICIENCY_LABELS = {
    0: "Not Started",
    1: "Beginner",
    2: "Basic",
    3: "Intermediate",
    4: "Proficient",
    5: "Advanced",
}


_SEEDED_ENGINE_IDS: set[int] = set()


def ensure_catalog_seeded(db: Session) -> None:
    """Seed Module 2 job roles, skills, branches, GATE papers, exams, and verified resources on first access."""
    bind = db.get_bind()
    bind_id = id(bind) if bind is not None else 0
    if settings.APP_ENV != "test" and bind_id in _SEEDED_ENGINE_IDS:
        return
    if db.query(JobRole.id).first() is None:
        seed_module2_catalog(db)
    else:
        if db.query(AcademicBranch.id).first() is None:
            seed_career_recommendations_catalog(db)
        if db.query(ExamCatalog).filter(ExamCatalog.exam_code == "EC").first() is None:
            seed_branch_exams_and_resources(db)
    if settings.APP_ENV != "test" and bind_id:
        _SEEDED_ENGINE_IDS.add(bind_id)


def parse_profile_skill_tokens(profile: StudentProfile | None) -> dict[str, int]:
    """Parse comma-separated technical/non-technical skills from profile into nominal levels."""
    parsed: dict[str, int] = {}
    if not profile:
        return parsed
    combined = ",".join(
        part for part in [profile.technical_skills or "", profile.non_technical_skills or ""] if part
    )
    for raw_token in combined.split(","):
        token = raw_token.strip()
        if not token:
            continue
        match = re.match(r"^(.*?)\s*[:\-]\s*(beginner|basic|intermediate|proficient|advanced)$", token, re.I)
        if match:
            name = match.group(1).strip()
            lvl_word = match.group(2).lower()
            lvl_map = {"beginner": 1, "basic": 2, "intermediate": 3, "proficient": 4, "advanced": 5}
            parsed[name.lower()] = lvl_map[lvl_word]
        else:
            parsed[token.lower()] = 3
    return parsed


def load_student_context(db: Session, user: User) -> dict[str, Any]:
    """Retrieve complete, authorized student context from SQLite for agent reasoning."""
    ensure_catalog_seeded(db)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()

    skill_rows = (
        db.query(StudentSkill, Skill)
        .join(Skill, Skill.id == StudentSkill.skill_id)
        .filter(StudentSkill.user_id == user.id)
        .all()
    )
    skill_levels: dict[str, dict[str, Any]] = {}
    for st_skill, sk in skill_rows:
        derived_status = st_skill.status or ("completed" if st_skill.proficiency >= 4 else "learning")
        skill_levels[sk.name.lower()] = {
            "skill_id": sk.id,
            "name": sk.name,
            "category": sk.category or "General",
            "proficiency": st_skill.proficiency,
            "status": derived_status,
            "label": PROFICIENCY_LABELS.get(st_skill.proficiency, "Intermediate"),
        }

    # Include SkillDevelopmentModule evidence (without fabricating unrecorded mastery)
    dev_modules = (
        db.query(SkillDevelopmentModule)
        .filter(SkillDevelopmentModule.user_id == user.id)
        .all()
    )
    for mod in dev_modules:
        mkey = mod.skill_name.strip().lower()
        if mkey not in skill_levels:
            skill_levels[mkey] = {
                "skill_id": mod.skill_id,
                "name": mod.skill_name,
                "category": mod.category or "Skill Module",
                "proficiency": 4 if mod.completed else 2,
                "status": "completed" if mod.completed else "learning",
                "label": "Proficient" if mod.completed else "Basic",
            }
        elif mod.completed and skill_levels[mkey]["status"] != "completed":
            skill_levels[mkey]["status"] = "learning"

    # Include skills listed on StudentProfile if not explicitly rated in student_skills yet
    parsed_profile_skills = parse_profile_skill_tokens(profile)
    missing_keys = [k for k in parsed_profile_skills if k not in skill_levels]
    db_skill_by_name: dict[str, Skill] = {}
    if missing_keys:
        matched_skills = db.query(Skill).filter(func.lower(Skill.name).in_(missing_keys)).all()
        db_skill_by_name = {sk.name.lower(): sk for sk in matched_skills}

    for key, level in parsed_profile_skills.items():
        if key not in skill_levels:
            db_skill = db_skill_by_name.get(key)
            display_name = db_skill.name if db_skill else key.title()
            skill_levels[key] = {
                "skill_id": db_skill.id if db_skill else None,
                "name": display_name,
                "category": db_skill.category if db_skill else "Profile Listed",
                "proficiency": level,
                "status": "completed" if level >= 4 else "learning",
                "label": PROFICIENCY_LABELS.get(level, "Intermediate"),
            }

    goals = (
        db.query(CareerGoal)
        .filter(CareerGoal.user_id == user.id, CareerGoal.status == "active")
        .order_by(CareerGoal.id.desc())
        .all()
    )
    roadmaps = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.user_id == user.id)
        .order_by(LearningRoadmap.id.desc())
        .limit(5)
        .all()
    )
    recent_assessments = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == user.id)
        .order_by(AssessmentResult.id.desc())
        .limit(5)
        .all()
    )
    recent_quizzes = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.id.desc())
        .limit(5)
        .all()
    )
    progress = db.query(StudentProgress).filter(StudentProgress.user_id == user.id).first()

    target_role = (
        (profile.target_job_role if profile and profile.target_job_role else None)
        or (profile.career_goal if profile and profile.career_goal else None)
        or (goals[0].target_role if goals and goals[0].target_role else None)
        or "Java Developer"
    )

    return {
        "user_id": user.id,
        "student_name": user.full_name,
        "email": user.email,
        "academic": {
            "college_name": profile.college_name if profile else None,
            "university": profile.university if profile else None,
            "degree": profile.degree if profile else None,
            "department": profile.department if profile else None,
            "specialization": profile.specialization if profile else None,
            "academic_year": profile.academic_year if profile else None,
            "graduation_year": profile.graduation_year if profile else None,
            "cgpa": profile.cgpa if profile else None,
        },
        "interests": profile.interests if profile else None,
        "preferred_domain": profile.preferred_domain if profile else None,
        "skill_level": (profile.skill_level if profile and profile.skill_level else "Beginner"),
        "career_goal": profile.career_goal if profile else None,
        "target_job_role": target_role,
        "explicit_target_role": (
            (profile.target_job_role if profile and profile.target_job_role else None)
            or (profile.career_goal if profile and profile.career_goal else None)
            or (goals[0].target_role if goals and goals[0].target_role else None)
        ),
        "skills": list(skill_levels.values()),
        "skill_level_map": {k: v["proficiency"] for k, v in skill_levels.items()},
        "skill_status_map": {k: v["status"] for k, v in skill_levels.items()},
        "active_goals": [
            {
                "id": g.id,
                "goal_type": g.goal_type,
                "target_role": g.target_role,
                "target_skill": g.target_skill,
                "target_exam": g.target_exam,
            }
            for g in goals
        ],
        "roadmap_count": len(roadmaps),
        "recent_assessment_avg": (
            round(sum(a.percentage for a in recent_assessments) / len(recent_assessments), 1)
            if recent_assessments
            else 0.0
        ),
        "recent_quiz_avg": (
            round(sum(q.percentage for q in recent_quizzes) / len(recent_quizzes), 1)
            if recent_quizzes
            else 0.0
        ),
        "overall_progress_percent": progress.overall_progress_percent if progress else 0.0,
    }


def upsert_career_goal(
    db: Session,
    user: User,
    *,
    goal_type: str,
    target_role: str | None = None,
    target_skill: str | None = None,
    target_exam: str | None = None,
    job_role_id: int | None = None,
) -> CareerGoal:
    """Persist or update the student's active career goal record."""
    existing = (
        db.query(CareerGoal)
        .filter(CareerGoal.user_id == user.id, CareerGoal.goal_type == goal_type, CareerGoal.status == "active")
        .first()
    )
    if existing:
        if target_role:
            existing.target_role = target_role
        if target_skill:
            existing.target_skill = target_skill
        if target_exam:
            existing.target_exam = target_exam
        if job_role_id:
            existing.job_role_id = job_role_id
        db.commit()
        db.refresh(existing)
        return existing

    goal = CareerGoal(
        user_id=user.id,
        job_role_id=job_role_id,
        goal_type=goal_type,
        target_role=target_role,
        target_skill=target_skill,
        target_exam=target_exam,
        priority="high",
        status="active",
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


def safe_json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return default
