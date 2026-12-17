"""Module 1 student profile and dashboard summary routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.api.deps import require_student
from app.core.database import get_db
from app.models.assessment import AssessmentAttempt
from app.models.module2 import LearningRoadmap, RoadmapTask
from app.models.roadmap import Roadmap, RoadmapStep
from app.models.skill import StudentSkill
from app.models.skill_gap import SkillGap
from app.models.user import StudentProfile, User
from app.schemas.student import ProfileOut, ProfileUpdate, StudentDashboardSummaryOut
from app.services.profile_sync_service import sync_profile_skills, sync_profile_skills_and_roadmap

router = APIRouter(tags=["Module 1 Student"])


def _serialize_profile(user: User, profile: StudentProfile) -> ProfileOut:
    return ProfileOut(
        id=profile.id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        college_name=profile.college_name,
        university=profile.university,
        degree=profile.degree,
        department=profile.department,
        specialization=profile.specialization,
        academic_year=profile.academic_year,
        graduation_year=profile.graduation_year,
        cgpa=profile.cgpa,
        education=profile.education,
        interests=profile.interests,
        preferred_domain=profile.preferred_domain,
        skill_level=profile.skill_level or "Beginner",
        career_goal=profile.career_goal,
        target_job_role=profile.target_job_role,
        technical_skills=profile.technical_skills,
        non_technical_skills=profile.non_technical_skills,
        bio=profile.bio,
    )


@router.get("/profile", response_model=ProfileOut)
def get_student_profile(
    user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if profile is None:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return _serialize_profile(user, profile)


@router.put("/profile", response_model=ProfileOut)
def update_student_profile(
    data: ProfileUpdate,
    user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if profile is None:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)
        db.flush()

    updates = data.model_dump(exclude_unset=True)
    if "full_name" in updates and updates["full_name"]:
        user.full_name = updates.pop("full_name").strip()
    else:
        updates.pop("full_name", None)

    if "phone_number" in updates:
        phone = updates.pop("phone_number")
        user.phone_number = phone.strip() if isinstance(phone, str) else phone

    for key, value in updates.items():
        setattr(profile, key, value.strip() if isinstance(value, str) else value)

    if profile.degree or profile.department or profile.college_name:
        parts = [p for p in [profile.degree, profile.department, profile.college_name] if p]
        profile.education = " - ".join(parts)[:160]

    db.commit()
    db.refresh(user)
    db.refresh(profile)
    sync_profile_skills_and_roadmap(db, user, profile=profile, auto_create_roadmap=True)
    db.refresh(user)
    db.refresh(profile)
    return _serialize_profile(user, profile)


@router.get("/dashboard/stats", response_model=StudentDashboardSummaryOut)
def get_student_dashboard_stats(
    user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    db_skills_count = db.query(StudentSkill).filter(StudentSkill.user_id == user.id).count()
    if (
        db_skills_count == 0
        and profile
        and ((profile.technical_skills or "").strip() or (profile.non_technical_skills or "").strip())
    ):
        sync_profile_skills(db, user, profile=profile)
        db_skills_count = db.query(StudentSkill).filter(StudentSkill.user_id == user.id).count()

    # Also count comma-separated technical/non-technical profile skills if no StudentSkill rows exist yet
    if db_skills_count == 0 and profile:
        tech_list = [s.strip() for s in (profile.technical_skills or "").split(",") if s.strip()]
        soft_list = [s.strip() for s in (profile.non_technical_skills or "").split(",") if s.strip()]
        total_skills = len(set(tech_list + soft_list))
    else:
        total_skills = db_skills_count

    completed_assessments = (
        db.query(AssessmentAttempt)
        .filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "submitted")
        .count()
    )
    identified_skill_gaps = db.query(SkillGap).filter(SkillGap.user_id == user.id).count()

    roadmap_ids = [
        r.id for r in db.query(Roadmap.id).filter(Roadmap.user_id == user.id).all()
    ]
    m2_roadmap_ids = [
        r.id for r in db.query(LearningRoadmap.id).filter(LearningRoadmap.user_id == user.id).all()
    ]
    total_roadmaps = len(roadmap_ids) + len(m2_roadmap_ids)
    total_steps = 0
    completed_steps = 0
    if roadmap_ids:
        step_row = (
            db.query(
                func.count(RoadmapStep.id),
                func.coalesce(func.sum(case((RoadmapStep.completed.is_(True), 1), else_=0)), 0),
            )
            .filter(RoadmapStep.roadmap_id.in_(roadmap_ids))
            .first()
        )
        if step_row:
            total_steps += int(step_row[0] or 0)
            completed_steps += int(step_row[1] or 0)
    if m2_roadmap_ids:
        task_row = (
            db.query(
                func.count(RoadmapTask.id),
                func.coalesce(func.sum(case((RoadmapTask.completed.is_(True), 1), else_=0)), 0),
            )
            .filter(RoadmapTask.roadmap_id.in_(m2_roadmap_ids))
            .first()
        )
        if task_row:
            total_steps += int(task_row[0] or 0)
            completed_steps += int(task_row[1] or 0)

    completion_percent = round((completed_steps / total_steps) * 100) if total_steps > 0 else 0

    return StudentDashboardSummaryOut(
        student_name=user.full_name,
        total_skills=total_skills,
        completed_assessments=completed_assessments,
        identified_skill_gaps=identified_skill_gaps,
        roadmap_completion_percent=completion_percent,
        total_roadmaps=total_roadmaps,
        completed_roadmap_steps=completed_steps,
        total_roadmap_steps=total_steps,
    )
