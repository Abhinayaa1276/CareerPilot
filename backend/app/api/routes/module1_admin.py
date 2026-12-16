"""Module 1 & expanded Admin student management, RBAC permissions, audit trail, and live analytics routes."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.database import get_db
from app.models.assessment import Assessment
from app.models.career import Career
from app.models.coding import CodingAssessmentAttempt
from app.models.contact import ContactInquiry
from app.models.module2 import (
    AgentExecutionLog,
    AssessmentResult,
    LearningRoadmap,
    QuizAttempt,
    RoadmapTask,
)
from app.models.resource import LearningResource
from app.models.roadmap import Roadmap, RoadmapStep
from app.models.settings_support import SupportTicket
from app.models.skill import Skill
from app.models.user import StudentProfile, User
from app.schemas.admin import (
    AdminDashboardStatsOut,
    AdminStatusUpdateIn,
    AdminStudentOut,
    AdminStudentUpdateIn,
    BreakdownItem,
)
from app.services.audit_service import record_admin_audit

router = APIRouter(tags=["Module 1 Admin"])


@router.get("/students", response_model=list[AdminStudentOut])
def list_students(
    search: str | None = Query(default=None),
    department: str | None = Query(default=None),
    graduation_year: int | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("students:read")),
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
    _: User = Depends(require_permission("students:read")),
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
    actor: User = Depends(require_permission("students:write")),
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
    changed_fields = list(updates.keys())
    for user_field in ("full_name", "phone_number", "is_active"):
        if user_field in updates:
            val = updates.pop(user_field)
            setattr(student, user_field, val.strip() if isinstance(val, str) else val)

    for profile_field, val in updates.items():
        setattr(student.profile, profile_field, val.strip() if isinstance(val, str) else val)

    record_admin_audit(
        db,
        actor=actor,
        action="student.profile_update",
        target_type="student",
        target_id=student.id,
        metadata={"changed_fields": changed_fields},
    )
    db.commit()
    db.refresh(student)
    return student


@router.patch("/students/{student_id}/status", response_model=AdminStudentOut)
def update_student_status(
    student_id: int,
    data: AdminStatusUpdateIn,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("students:write")),
):
    student = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == student_id, User.role == "student")
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    previous_status = student.is_active
    student.is_active = data.is_active
    record_admin_audit(
        db,
        actor=actor,
        action="student.status_update",
        target_type="student",
        target_id=student.id,
        metadata={"previous_is_active": previous_status, "new_is_active": data.is_active},
    )
    db.commit()
    db.refresh(student)
    return student


def _compute_real_analytics(db: Session) -> dict:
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
    reg_trend_counter: Counter[str] = Counter()
    student_goals: set[str] = set()

    for s in students:
        if s.created_at:
            day_key = s.created_at.strftime("%Y-%m-%d")
            reg_trend_counter[day_key] += 1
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

    # Legacy Module 1 roadmaps + Module 2 LearningRoadmaps (deduplicated metrics)
    legacy_roadmaps = db.query(Roadmap).all()
    completed_legacy_roadmaps = 0
    for rm in legacy_roadmaps:
        if rm.status == "completed":
            completed_legacy_roadmaps += 1
            continue
        steps = db.query(RoadmapStep).filter(RoadmapStep.roadmap_id == rm.id).all()
        if steps and all(step.completed for step in steps):
            completed_legacy_roadmaps += 1

    m2_roadmaps = db.query(LearningRoadmap).all()
    m2_total = len(m2_roadmaps)
    completed_learning_roadmaps = 0
    in_progress_learning_roadmaps = 0
    total_roadmap_tasks = 0
    completed_roadmap_tasks = 0
    for lrm in m2_roadmaps:
        tasks = db.query(RoadmapTask).filter(RoadmapTask.roadmap_id == lrm.id).all()
        total_roadmap_tasks += len(tasks)
        completed_roadmap_tasks += sum(1 for t in tasks if t.completed)
        if lrm.completion_status == "completed" or (tasks and all(t.completed for t in tasks)):
            completed_learning_roadmaps += 1
        else:
            in_progress_learning_roadmaps += 1

    # Daily / Written Assessment results & trend
    assessment_results = db.query(AssessmentResult).all()
    daily_assessment_completions = len(assessment_results)
    assessment_trend_counter: Counter[str] = Counter()
    for ar in assessment_results:
        if ar.created_at:
            assessment_trend_counter[ar.created_at.strftime("%Y-%m-%d")] += 1

    # Coding assessment attempts & pass rate
    coding_attempts = db.query(CodingAssessmentAttempt).all()
    coding_attempts_count = len(coding_attempts)
    submitted_coding = [a for a in coding_attempts if a.status in {"submitted", "auto_submitted"}]
    passed_coding = sum(1 for a in submitted_coding if a.percentage >= 50.0)
    coding_diff_counter = Counter((a.difficulty or "medium").lower() for a in coding_attempts)
    coding_pass_rate = (
        round((passed_coding / len(submitted_coding)) * 100.0, 1)
        if submitted_coding
        else 0.0
    )
    avg_coding_pct = (
        round(sum(a.percentage for a in submitted_coding) / len(submitted_coding), 1)
        if submitted_coding
        else 0.0
    )

    # Open Support Tickets & Contact Inquiries
    open_tickets = (
        db.query(SupportTicket)
        .filter(SupportTicket.status.in_(["open", "in_progress"]))
        .count()
    )
    open_contacts = (
        db.query(ContactInquiry)
        .filter(ContactInquiry.status.in_(["open", "in_progress"]))
        .count()
    )
    open_support_total = open_tickets + open_contacts

    # AI Agent executions & fallback rate
    agent_logs = db.query(AgentExecutionLog).all()
    ai_total = len(agent_logs)
    llm_count = sum(1 for log in agent_logs if log.execution_mode == "llm")
    fallback_count = sum(1 for log in agent_logs if log.execution_mode != "llm")
    ai_fallback_rate = round((fallback_count / ai_total) * 100.0, 1) if ai_total else 0.0
    agent_breakdown = Counter(log.agent_name for log in agent_logs)

    quiz_attempts_count = db.query(QuizAttempt).count()
    total_career_goals = len(student_goals) if student_goals else total_careers

    reg_trends = [
        {"label": day, "date": day, "count": cnt}
        for day, cnt in sorted(reg_trend_counter.items())[-14:]
    ]
    assess_trends = [
        {"label": day, "date": day, "count": cnt}
        for day, cnt in sorted(assessment_trend_counter.items())[-14:]
    ]

    return {
        "total_registered_students": total_students,
        "active_students": active_students,
        "inactive_students": inactive_students,
        "total_career_goals": total_career_goals,
        "total_assessments": total_assessments,
        "completed_roadmaps": completed_legacy_roadmaps + completed_learning_roadmaps,
        "completed_learning_roadmaps": completed_learning_roadmaps,
        "daily_assessment_completions": daily_assessment_completions,
        "coding_assessment_attempts": coding_attempts_count,
        "coding_pass_rate": coding_pass_rate,
        "open_support_tickets": open_support_total,
        "ai_agent_executions": ai_total,
        "ai_fallback_rate": ai_fallback_rate,
        "total_careers": total_careers,
        "total_skills": total_skills,
        "total_resources": total_resources,
        "department_breakdown": [
            BreakdownItem(label=dept, count=count)
            for dept, count in dept_counter.most_common()
        ],
        "graduation_year_breakdown": [
            BreakdownItem(label=year, count=count)
            for year, count in sorted(grad_counter.items())
        ],
        "registration_trends": reg_trends,
        "assessment_trends": assess_trends,
        "assessment_completion_trends": assess_trends,
        "coding_performance": {
            "total_attempts": coding_attempts_count,
            "submitted_attempts": len(submitted_coding),
            "submitted_count": len(submitted_coding),
            "passed_attempts": passed_coding,
            "passed_count": passed_coding,
            "pass_rate_percent": coding_pass_rate,
            "pass_rate": coding_pass_rate,
            "average_percentage": avg_coding_pct,
            "by_difficulty": [
                {"label": diff, "count": cnt} for diff, cnt in coding_diff_counter.items()
            ],
        },
        "roadmap_stats": {
            "total_learning_roadmaps": m2_total,
            "completed_learning_roadmaps": completed_learning_roadmaps,
            "in_progress_learning_roadmaps": in_progress_learning_roadmaps,
            "legacy_completed_roadmaps": completed_legacy_roadmaps,
        },
        "roadmap_completion_stats": {
            "total_roadmaps": m2_total,
            "completed_roadmaps": completed_learning_roadmaps,
            "active_roadmaps": in_progress_learning_roadmaps,
            "completed_tasks": completed_roadmap_tasks,
            "total_tasks": total_roadmap_tasks,
        },
        "ai_execution_breakdown": [
            {"agent": agent, "count": cnt} for agent, cnt in agent_breakdown.most_common()
        ],
        "ai_execution_stats": {
            "total_executions": ai_total,
            "llm_count": llm_count,
            "fallback_count": fallback_count,
            "fallback_rate": ai_fallback_rate,
            "by_agent": [
                {"label": agent, "count": cnt} for agent, cnt in agent_breakdown.most_common()
            ],
        },
        "quiz_attempts_count": quiz_attempts_count,
        "generated_at": datetime.now(timezone.utc),
    }


@router.get("/dashboard/stats", response_model=AdminDashboardStatsOut)
def get_admin_dashboard_stats(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("analytics:read")),
):
    data = _compute_real_analytics(db)
    return AdminDashboardStatsOut(
        total_registered_students=data["total_registered_students"],
        active_students=data["active_students"],
        inactive_students=data["inactive_students"],
        total_career_goals=data["total_career_goals"],
        total_assessments=data["total_assessments"],
        completed_roadmaps=data["completed_roadmaps"],
        completed_learning_roadmaps=data["completed_learning_roadmaps"],
        daily_assessment_completions=data["daily_assessment_completions"],
        coding_assessment_attempts=data["coding_assessment_attempts"],
        coding_pass_rate=data["coding_pass_rate"],
        open_support_tickets=data["open_support_tickets"],
        ai_agent_executions=data["ai_agent_executions"],
        ai_fallback_rate=data["ai_fallback_rate"],
        total_careers=data["total_careers"],
        total_skills=data["total_skills"],
        total_resources=data["total_resources"],
        department_breakdown=data["department_breakdown"],
        graduation_year_breakdown=data["graduation_year_breakdown"],
    )


@router.get("/analytics/overview")
def get_admin_analytics_overview(
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("analytics:read")),
):
    """Comprehensive live analytics payload for charts and overview KPIs."""
    return _compute_real_analytics(db)
