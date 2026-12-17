"""Module 1 & expanded Admin student management, RBAC permissions, audit trail, and live analytics routes."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session, joinedload

from app.agents.student_context import safe_json_loads
from app.api.deps import require_permission
from app.core.database import get_db
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.career import Career
from app.models.coding import CodingAssessmentAttempt
from app.models.contact import ContactInquiry
from app.models.module2 import (
    AgentExecutionLog,
    AssessmentResult,
    CareerGoal,
    LearningRoadmap,
    Quiz,
    QuizAttempt,
    RoadmapTask,
    SkillDevelopmentModule,
    StudentProgress,
)
from app.models.progress import Progress
from app.models.resource import LearningResource
from app.models.roadmap import Roadmap, RoadmapStep
from app.models.settings_support import SupportTicket
from app.models.skill import Skill, StudentSkill
from app.models.skill_gap import SkillGap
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


@router.get("/students/{student_id}/full-profile")
def get_student_full_profile(
    student_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_permission("students:read")),
):
    """Return full integrated student profile for authorized Student Management inspection."""
    student = (
        db.query(User)
        .options(joinedload(User.profile))
        .filter(User.id == student_id, User.role == "student")
        .first()
    )
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    recorded_skills_rows = (
        db.query(StudentSkill, Skill)
        .join(Skill, Skill.id == StudentSkill.skill_id)
        .filter(StudentSkill.user_id == student.id)
        .order_by(StudentSkill.proficiency.desc(), Skill.name.asc())
        .all()
    )
    recorded_skills = [
        {
            "skill_id": skill.id,
            "name": skill.name,
            "category": skill.category,
            "proficiency": ss.proficiency,
            "status": ss.status or ("completed" if ss.proficiency >= 4 else "learning"),
        }
        for ss, skill in recorded_skills_rows
    ]

    gap_rows = (
        db.query(SkillGap, Skill)
        .join(Skill, Skill.id == SkillGap.skill_id)
        .filter(SkillGap.user_id == student.id)
        .order_by(SkillGap.gap_score.desc())
        .all()
    )
    skill_gaps = [
        {
            "id": sg.id,
            "skill_name": skill.name,
            "current_level": sg.current_level,
            "target_level": sg.target_level,
            "gap_score": sg.gap_score,
            "priority": sg.priority,
            "recommendation": sg.recommendation,
        }
        for sg, skill in gap_rows
    ]

    dev_modules = (
        db.query(SkillDevelopmentModule)
        .filter(SkillDevelopmentModule.user_id == student.id)
        .all()
    )
    dev_completed = sum(1 for m in dev_modules if m.completed)

    # Assessment history (written + coding + quizzes)
    m2_results = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == student.id)
        .order_by(AssessmentResult.id.desc())
        .limit(15)
        .all()
    )
    coding_attempts = (
        db.query(CodingAssessmentAttempt)
        .filter(CodingAssessmentAttempt.user_id == student.id)
        .order_by(CodingAssessmentAttempt.id.desc())
        .limit(15)
        .all()
    )
    quiz_attempts = (
        db.query(QuizAttempt, Quiz)
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .filter(QuizAttempt.user_id == student.id)
        .order_by(QuizAttempt.id.desc())
        .limit(15)
        .all()
    )
    linked_attempt_ids = {r.attempt_id for r in m2_results}
    legacy_attempts = (
        db.query(AssessmentAttempt, Assessment)
        .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
        .filter(
            AssessmentAttempt.user_id == student.id,
            ~AssessmentAttempt.id.in_(linked_attempt_ids) if linked_attempt_ids else True,
        )
        .order_by(AssessmentAttempt.id.desc())
        .limit(10)
        .all()
    )

    assessment_history = {
        "written_results": [
            {
                "id": r.id,
                "topic": r.topic,
                "category": r.assessment_category,
                "score": r.score,
                "total": r.total_questions,
                "percentage": r.percentage,
                "created_at": r.created_at,
            }
            for r in m2_results
        ]
        + [
            {
                "id": att.id,
                "topic": asmt.title,
                "category": "written",
                "score": att.score,
                "total": att.total_questions,
                "percentage": round((att.score / att.total_questions) * 100.0, 1)
                if att.total_questions
                else 0.0,
                "created_at": att.submitted_at or att.created_at,
            }
            for att, asmt in legacy_attempts
        ],
        "coding_attempts": [
            {
                "id": ca.id,
                "title": ca.title,
                "difficulty": ca.difficulty,
                "language": ca.default_language,
                "status": ca.status,
                "obtained_marks": ca.obtained_marks,
                "total_marks": ca.total_marks,
                "percentage": ca.percentage,
                "created_at": ca.submitted_at or ca.started_at,
            }
            for ca in coding_attempts
        ],
        "quiz_attempts": [
            {
                "id": qa.id,
                "topic": qz.topic,
                "difficulty": qz.difficulty,
                "score": qa.score,
                "total_questions": qa.total_questions,
                "percentage": qa.percentage,
                "completed_at": qa.completed_at,
            }
            for qa, qz in quiz_attempts
        ],
    }

    m2_roadmaps = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.user_id == student.id)
        .order_by(LearningRoadmap.id.desc())
        .all()
    )
    learning_roadmaps = []
    for lrm in m2_roadmaps:
        tasks = db.query(RoadmapTask).filter(RoadmapTask.roadmap_id == lrm.id).all()
        done = sum(1 for t in tasks if t.completed)
        total_t = len(tasks)
        learning_roadmaps.append(
            {
                "id": lrm.id,
                "title": lrm.title,
                "roadmap_type": lrm.roadmap_type,
                "target": lrm.target_job_or_skill,
                "learning_phase": lrm.learning_phase,
                "completion_status": lrm.completion_status,
                "completed_tasks": done,
                "total_tasks": total_t,
                "completion_percent": round((done / total_t) * 100.0, 1) if total_t else 0.0,
                "estimated_duration": lrm.estimated_duration,
            }
        )

    study_rows = (
        db.query(Progress)
        .filter(Progress.user_id == student.id)
        .order_by(Progress.activity_date.desc(), Progress.id.desc())
        .limit(15)
        .all()
    )
    study_activity = [
        {
            "id": p.id,
            "activity": p.activity,
            "progress_percent": p.progress_percent,
            "status": p.status,
            "activity_date": p.activity_date.isoformat() if p.activity_date else None,
        }
        for p in study_rows
    ]

    progress_row = (
        db.query(StudentProgress).filter(StudentProgress.user_id == student.id).first()
    )
    progress_summary = {
        "overall_progress_percent": progress_row.overall_progress_percent if progress_row else 0.0,
        "assessments_completed": progress_row.assessments_completed if progress_row else len(m2_results),
        "avg_assessment_score": progress_row.avg_assessment_score if progress_row else 0.0,
        "quizzes_completed": progress_row.quizzes_completed if progress_row else len(quiz_attempts),
        "avg_quiz_score": progress_row.avg_quiz_score if progress_row else 0.0,
        "roadmap_completion_percent": progress_row.roadmap_completion_percent if progress_row else 0.0,
        "weekly_activity_count": progress_row.weekly_activity_count if progress_row else len(study_rows),
        "strong_topics": safe_json_loads(progress_row.strong_topics_json, []) if progress_row else [],
        "weak_topics": safe_json_loads(progress_row.weak_topics_json, []) if progress_row else [],
        "recommendation_summary": progress_row.recommendation_summary if progress_row else "",
    }

    return {
        "student": AdminStudentOut.model_validate(student),
        "recorded_skills": recorded_skills,
        "skill_analysis": {
            "gaps": skill_gaps,
            "development_modules_total": len(dev_modules),
            "development_modules_completed": dev_completed,
        },
        "assessment_history": assessment_history,
        "learning_roadmaps": learning_roadmaps,
        "study_activity": study_activity,
        "progress": progress_summary,
    }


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
    total_assessments = db.query(Assessment).filter(Assessment.assessment_mode != "question_bank").count()
    total_resources = db.query(LearningResource).count()

    # Legacy Module 1 roadmaps + Module 2 LearningRoadmaps (deduplicated metrics via grouped queries)
    legacy_roadmaps = db.query(Roadmap.id, Roadmap.status).all()
    legacy_step_stats = {
        rid: (int(total or 0), int(done or 0))
        for rid, total, done in (
            db.query(
                RoadmapStep.roadmap_id,
                func.count(RoadmapStep.id),
                func.coalesce(func.sum(case((RoadmapStep.completed.is_(True), 1), else_=0)), 0),
            )
            .group_by(RoadmapStep.roadmap_id)
            .all()
        )
    }
    completed_legacy_roadmaps = 0
    for rm_id, rm_status in legacy_roadmaps:
        if rm_status == "completed":
            completed_legacy_roadmaps += 1
            continue
        tot_s, done_s = legacy_step_stats.get(rm_id, (0, 0))
        if tot_s > 0 and done_s == tot_s:
            completed_legacy_roadmaps += 1

    m2_roadmaps = db.query(LearningRoadmap.id, LearningRoadmap.completion_status).all()
    m2_task_stats = {
        rid: (int(total or 0), int(done or 0))
        for rid, total, done in (
            db.query(
                RoadmapTask.roadmap_id,
                func.count(RoadmapTask.id),
                func.coalesce(func.sum(case((RoadmapTask.completed.is_(True), 1), else_=0)), 0),
            )
            .group_by(RoadmapTask.roadmap_id)
            .all()
        )
    }
    m2_total = len(m2_roadmaps)
    completed_learning_roadmaps = 0
    in_progress_learning_roadmaps = 0
    total_roadmap_tasks = 0
    completed_roadmap_tasks = 0
    for lrm_id, lrm_status in m2_roadmaps:
        tot_t, done_t = m2_task_stats.get(lrm_id, (0, 0))
        total_roadmap_tasks += tot_t
        completed_roadmap_tasks += done_t
        if lrm_status == "completed" or (tot_t > 0 and done_t == tot_t):
            completed_learning_roadmaps += 1
        else:
            in_progress_learning_roadmaps += 1

    # Daily / Written Assessment results & trend (deduplicated across AssessmentResult and standalone AssessmentAttempt)
    assessment_results = db.query(AssessmentResult).all()
    linked_attempt_ids = {ar.attempt_id for ar in assessment_results if ar.attempt_id}
    standalone_attempts = (
        db.query(AssessmentAttempt)
        .filter(
            AssessmentAttempt.status == "submitted",
            ~AssessmentAttempt.id.in_(linked_attempt_ids) if linked_attempt_ids else True,
        )
        .all()
    )
    daily_assessment_completions = len(assessment_results) + len(standalone_attempts)
    assessment_trend_counter: Counter[str] = Counter()
    for ar in assessment_results:
        if ar.created_at:
            assessment_trend_counter[ar.created_at.strftime("%Y-%m-%d")] += 1
    for att in standalone_attempts:
        ts = att.submitted_at or att.created_at
        if ts:
            assessment_trend_counter[ts.strftime("%Y-%m-%d")] += 1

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
    # Deduplicated career goals across active CareerGoal rows + student profiles without duplicate counting
    active_goals = db.query(CareerGoal).filter(CareerGoal.status == "active").all()
    goal_pairs: set[tuple[int, str]] = set()
    for cg in active_goals:
        label = (cg.target_role or cg.target_skill or cg.target_exam or "").strip().lower()
        if label:
            goal_pairs.add((cg.user_id, label))
    for s in students:
        if s.profile:
            pref = (s.profile.target_job_role or s.profile.career_goal or "").strip().lower()
            if pref:
                goal_pairs.add((s.id, pref))
    total_career_goals = len(goal_pairs)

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
