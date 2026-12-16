"""Module 1 admin student management and real database analytics routes."""
from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.assessment import Assessment
from app.models.career import Career
from app.models.resource import LearningResource
from app.models.roadmap import Roadmap, RoadmapStep
from app.models.skill import Skill
from app.models.user import StudentProfile, User
from app.schemas.admin import (
    AdminDashboardStatsOut,
    AdminStatusUpdateIn,
    AdminStudentOut,
    AdminStudentUpdateIn,
    BreakdownItem,
)

router = APIRouter(tags=["Module 1 Admin"])


@router.get("/students", response_model=list[AdminStudentOut])
def list_students(
    search: str | None = Query(default=None),
    department: str | None = Query(default=None),
    graduation_year: int | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    query = (
        db.query(User)
        .options(joinedload(User.profile))
        .outerjoin(StudentProfile, StudentProfile.user_id == User.id)
        .filter(User.role == "student")
    )

    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(User.full_name).like(term),
                func.lower(User.email).like(term),
                func.lower(func.coalesce(User.phone_number, "")).like(term),
                func.lower(func.coalesce(StudentProfile.college_name, "")).like(term),
                func.lower(func.coalesce(StudentProfile.department, "")).like(term),
            )
        )

    if department and department.strip():
        query = query.filter(
            func.lower(func.coalesce(StudentProfile.department, "")) == department.strip().lower()
        )

    if graduation_year is not None:
        query = query.filter(StudentProfile.graduation_year == graduation_year)

    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))

    return query.order_by(User.id.desc()).all()


@router.get("/students/{student_id}", response_model=AdminStudentOut)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    student = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == student_id, User.role == "student")
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


@router.put("/students/{student_id}", response_model=AdminStudentOut)
def update_student(
    student_id: int,
    data: AdminStudentUpdateIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    student = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == student_id, User.role == "student")
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    if student.profile is None:
        student.profile = StudentProfile(user_id=student.id)
        db.add(student.profile)
        db.flush()

    updates = data.model_dump(exclude_unset=True)
    for user_field in ("full_name", "phone_number", "is_active"):
        if user_field in updates:
            val = updates.pop(user_field)
            setattr(student, user_field, val.strip() if isinstance(val, str) else val)

    for profile_field, val in updates.items():
        setattr(student.profile, profile_field, val.strip() if isinstance(val, str) else val)

    db.commit()
    db.refresh(student)
    return student


@router.patch("/students/{student_id}/status", response_model=AdminStudentOut)
def update_student_status(
    student_id: int,
    data: AdminStatusUpdateIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    student = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == student_id, User.role == "student")
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    student.is_active = data.is_active
    db.commit()
    db.refresh(student)
    return student


@router.get("/dashboard/stats", response_model=AdminDashboardStatsOut)
def get_admin_dashboard_stats(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    students = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.role == "student")
        .all()
    )
    total_students = len(students)
    active_students = sum(1 for s in students if s.is_active)
    inactive_students = total_students - active_students

    dept_counter: Counter[str] = Counter()
    grad_counter: Counter[str] = Counter()
    student_goals: set[str] = set()

    for s in students:
        if s.profile:
            if s.profile.department:
                dept_counter[s.profile.department] += 1
            if s.profile.graduation_year:
                grad_counter[str(s.profile.graduation_year)] += 1
            if s.profile.career_goal:
                student_goals.add(s.profile.career_goal.strip().lower())
            if s.profile.target_job_role:
                student_goals.add(s.profile.target_job_role.strip().lower())

    total_careers = db.query(Career).count()
    total_skills = db.query(Skill).count()
    total_assessments = db.query(Assessment).count()
    total_resources = db.query(LearningResource).count()

    # Completed roadmaps: roadmaps marked completed OR having >=1 step where all steps are completed
    roadmaps = db.query(Roadmap).all()
    completed_roadmaps = 0
    for rm in roadmaps:
        if rm.status == "completed":
            completed_roadmaps += 1
            continue
        steps = db.query(RoadmapStep).filter(RoadmapStep.roadmap_id == rm.id).all()
        if steps and all(step.completed for step in steps):
            completed_roadmaps += 1

    total_career_goals = len(student_goals) if student_goals else total_careers

    return AdminDashboardStatsOut(
        total_registered_students=total_students,
        active_students=active_students,
        inactive_students=inactive_students,
        total_career_goals=total_career_goals,
        total_assessments=total_assessments,
        completed_roadmaps=completed_roadmaps,
        total_careers=total_careers,
        total_skills=total_skills,
        total_resources=total_resources,
        department_breakdown=[
            BreakdownItem(label=dept, count=count)
            for dept, count in dept_counter.most_common()
        ],
        graduation_year_breakdown=[
            BreakdownItem(label=year, count=count)
            for year, count in sorted(grad_counter.items())
        ],
    )
