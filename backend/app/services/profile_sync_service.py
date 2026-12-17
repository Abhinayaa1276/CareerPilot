"""Synchronize student profile skills -> StudentSkill DB records and target job/goal -> LearningRoadmap."""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.agents.specialized.roadmap_agent import run_roadmap_generation_agent
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context, upsert_career_goal
from app.models.career_recommendation import StudentCareerPreference
from app.models.module2 import JobRole, LearningRoadmap
from app.models.skill import Skill, StudentSkill
from app.models.user import StudentProfile, User
from app.services.career_recommendation_seed import normalize_branch_code

_RATING_LEVELS = {
    "beginner": 1,
    "basic": 2,
    "intermediate": 3,
    "proficient": 4,
    "advanced": 5,
}


def _parse_profile_skills_detailed(profile: StudentProfile | None) -> list[tuple[str, int, bool, str]]:
    """Return list of (display_name, proficiency_1_to_5, is_explicit_rating, category)."""
    if not profile:
        return []

    seen: dict[str, tuple[str, int, bool, str]] = {}
    sources = [
        (profile.technical_skills or "", "Technical"),
        (profile.non_technical_skills or "", "Soft Skill"),
    ]
    for raw_text, category in sources:
        for raw_token in raw_text.split(","):
            token = raw_token.strip()
            if not token:
                continue
            match = re.match(
                r"^(.*?)\s*[:\-]\s*(beginner|basic|intermediate|proficient|advanced)$",
                token,
                re.IGNORECASE,
            )
            if match:
                name = match.group(1).strip()
                lvl = _RATING_LEVELS[match.group(2).lower()]
                explicit = True
            else:
                name = token
                lvl = 3
                explicit = False
            if not name:
                continue
            key = name.lower()
            if key not in seen or category == "Technical":
                seen[key] = (name, lvl, explicit, category)
    return list(seen.values())


def _match_job_role(db: Session, target_text: str | None) -> JobRole | None:
    if not target_text or not target_text.strip():
        return None
    cleaned = target_text.strip().lower()
    roles = db.query(JobRole).all()
    exact = next((r for r in roles if r.title.lower() == cleaned), None)
    if exact:
        return exact
    partial = next((r for r in roles if cleaned in r.title.lower() or r.title.lower() in cleaned), None)
    return partial


def sync_profile_skills(db: Session, user: User, *, profile: StudentProfile | None = None) -> int:
    """Persist technical and non-technical skills mentioned in StudentProfile into StudentSkill rows."""
    if profile is None:
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    parsed = _parse_profile_skills_detailed(profile)
    if not parsed:
        return 0

    ensure_catalog_seeded(db)
    skills_by_lower = {s.name.lower(): s for s in db.query(Skill).all()}
    existing_by_skill_id = {
        row.skill_id: row
        for row in db.query(StudentSkill).filter(StudentSkill.user_id == user.id).all()
    }

    synced = 0
    for display_name, lvl, explicit, category in parsed:
        key = display_name.lower()
        skill_obj = skills_by_lower.get(key)
        if skill_obj is None:
            skill_obj = Skill(
                name=display_name[:120],
                category=category,
                description=f"{display_name[:120]} recorded from student profile.",
            )
            db.add(skill_obj)
            db.flush()
            skills_by_lower[key] = skill_obj

        existing = existing_by_skill_id.get(skill_obj.id)
        if existing is None:
            new_row = StudentSkill(
                user_id=user.id,
                skill_id=skill_obj.id,
                proficiency=lvl,
                status="completed" if lvl >= 3 else "learning",
            )
            db.add(new_row)
            existing_by_skill_id[skill_obj.id] = new_row
            synced += 1
        else:
            changed = False
            if explicit and existing.proficiency != lvl:
                existing.proficiency = lvl
                existing.status = "completed" if lvl >= 3 else "learning"
                changed = True
            elif not explicit and existing.proficiency < lvl:
                existing.proficiency = lvl
                existing.status = "completed" if lvl >= 3 else "learning"
                changed = True
            elif existing.status == "not_started":
                existing.status = "completed" if existing.proficiency >= 3 else "learning"
                changed = True
            if changed:
                synced += 1

    if synced:
        db.commit()
    return synced


def sync_profile_skills_and_roadmap(
    db: Session,
    user: User,
    *,
    profile: StudentProfile | None = None,
    auto_create_roadmap: bool = True,
) -> dict[str, Any]:
    """Ensure profile skills are recorded in StudentSkill and target job/goal has an active LearningRoadmap."""
    if profile is None:
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if profile is None:
        return {"synced_skills": 0, "roadmap_created": False, "target": None}

    synced_skills = sync_profile_skills(db, user, profile=profile)

    raw_target = (profile.target_job_role or "").strip() or (profile.career_goal or "").strip()
    if not raw_target:
        return {"synced_skills": synced_skills, "roadmap_created": False, "target": None}

    ensure_catalog_seeded(db)
    matched_role = _match_job_role(db, raw_target)
    resolved_target = matched_role.title if matched_role else raw_target

    # Keep CareerGoal & StudentCareerPreference aligned with profile target role / career goal
    upsert_career_goal(
        db,
        user,
        goal_type="job_preparation",
        target_role=resolved_target,
        job_role_id=matched_role.id if matched_role else None,
    )

    pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()
    if not pref:
        pref = StudentCareerPreference(user_id=user.id)
        db.add(pref)
    pref.preferred_branch = normalize_branch_code(profile.department)
    pref.specialization = profile.specialization
    pref.preferred_domain = profile.preferred_domain or (
        getattr(matched_role, "preferred_domain", None) if matched_role else None
    )
    pref.current_skill_level = profile.skill_level or "Beginner"
    if matched_role:
        pref.target_job_role_id = matched_role.id
    db.commit()

    # Check whether roadmap creation will already run skill analysis internally
    student_ctx = load_student_context(db, user)
    will_create_roadmap = False
    if auto_create_roadmap and user.role == "student":
        candidates = {raw_target.lower(), resolved_target.lower()}
        existing_rms = (
            db.query(LearningRoadmap)
            .filter(LearningRoadmap.user_id == user.id, LearningRoadmap.roadmap_type == "job_preparation")
            .all()
        )
        will_create_roadmap = not any(
            (rm.target_job_or_skill or "").strip().lower() in candidates for rm in existing_rms
        )

    if matched_role and not will_create_roadmap:
        run_skill_analysis_agent(
            db,
            user,
            student_ctx,
            target_role=matched_role.title,
            job_role_id=matched_role.id,
            use_llm=False,
        )

    roadmap_created = False
    if will_create_roadmap:
        run_roadmap_generation_agent(
            db,
            user,
            student_ctx,
            roadmap_type="job_preparation",
            target=raw_target,
            duration_weeks=8,
            use_llm=False,
        )
        roadmap_created = True

    return {
        "synced_skills": synced_skills,
        "roadmap_created": roadmap_created,
        "target": resolved_target,
    }
