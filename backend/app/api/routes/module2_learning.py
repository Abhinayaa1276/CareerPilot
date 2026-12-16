"""Module 2 API routes: Roadmaps, Daily Assessments, Daily Quizzes, and Progress Tracking."""
from __future__ import annotations

import json
import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.agents.specialized.daily_assessment_agent import (
    evaluate_assessment_submission,
    run_daily_assessment_agent,
    serialize_assessment_package,
)
from app.agents.specialized.daily_quiz_agent import (
    evaluate_quiz_submission,
    get_or_create_daily_quiz,
    run_daily_quiz_agent,
)
from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.specialized.roadmap_agent import (
    run_roadmap_generation_agent,
    serialize_learning_roadmap,
    update_roadmap_task_status,
)
from app.agents.student_context import load_student_context, safe_json_loads
from app.core.database import get_db
from app.models.assessment import Assessment, AssessmentQuestion
from app.models.module2 import AgentExecutionLog, AssessmentResult, LearningRoadmap
from app.models.user import User
from app.schemas.module2 import (
    AssessmentGenerateRequest,
    AssessmentPackageOut,
    AssessmentResultOut,
    AssessmentSubmitRequest,
    LearningRoadmapOut,
    ProgressAnalyticsOut,
    QuizAttemptOut,
    QuizGenerateRequest,
    QuizPackageOut,
    QuizSubmitRequest,
    RoadmapGenerateRequest,
    RoadmapTaskUpdateIn,
    StudentProgressOut,
)

router = APIRouter()


def _record_log(db: Session, user_id: int, agent_name: str, intent: str, mode: str, started: float, summary: str) -> None:
    db.add(
        AgentExecutionLog(
            user_id=user_id,
            orchestration_id=f"direct-{agent_name}",
            agent_name=agent_name,
            intent=intent,
            selected_agents_json=json.dumps([agent_name]),
            execution_mode=mode,
            status="completed",
            latency_ms=int((time.perf_counter() - started) * 1000),
            output_summary=summary[:300],
        )
    )
    db.commit()


# --- Roadmaps (Agent 5) ---
@router.post("/roadmaps/generate", response_model=LearningRoadmapOut, status_code=201, tags=["Module 2 Roadmaps"])
def generate_roadmap(
    data: RoadmapGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_roadmap_generation_agent(
        db,
        user,
        ctx,
        roadmap_type=data.roadmap_type,
        target=data.target,
        start_date=data.start_date,
        duration_weeks=data.duration_weeks,
    )
    _record_log(
        db,
        user.id,
        "roadmap_generation_agent",
        "roadmap_generation",
        res.get("execution_mode", "structured_fallback"),
        started,
        res.get("title", "Roadmap generated"),
    )
    return res


@router.get("/roadmaps", response_model=list[LearningRoadmapOut], tags=["Module 2 Roadmaps"])
def list_learning_roadmaps(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.services.profile_sync_service import sync_profile_skills_and_roadmap

    sync_profile_skills_and_roadmap(db, user, auto_create_roadmap=True)
    rows = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.user_id == user.id)
        .order_by(LearningRoadmap.id.desc())
        .all()
    )
    return [serialize_learning_roadmap(rm) for rm in rows]


@router.get("/roadmaps/{roadmap_id}", response_model=LearningRoadmapOut, tags=["Module 2 Roadmaps"])
def get_learning_roadmap(
    roadmap_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rm = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.id == roadmap_id, LearningRoadmap.user_id == user.id)
        .first()
    )
    if not rm:
        raise HTTPException(status_code=404, detail="Learning roadmap not found")
    return serialize_learning_roadmap(rm)


@router.put("/roadmaps/tasks/{task_id}", response_model=LearningRoadmapOut, tags=["Module 2 Roadmaps"])
def update_roadmap_task(
    task_id: int,
    data: RoadmapTaskUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = update_roadmap_task_status(
        db,
        user,
        task_id,
        completed=data.completed,
        completion_status=data.completion_status,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Roadmap task not found")
    return updated


# --- Daily Assessments (Agent 6) ---
@router.post("/assessments/generate", response_model=AssessmentPackageOut, status_code=201, tags=["Module 2 Assessments"])
def generate_assessment(
    data: AssessmentGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_daily_assessment_agent(
        db,
        user,
        ctx,
        category=data.category,
        topic=data.topic,
        job_role=data.job_role,
        difficulty=data.difficulty,
        question_count=data.question_count,
        duration_minutes=data.duration_minutes,
    )
    _record_log(
        db,
        user.id,
        "daily_assessment_agent",
        "daily_assessment",
        res.get("execution_mode", "structured_fallback"),
        started,
        res.get("title", "Assessment generated"),
    )
    return res


@router.get("/assessments", tags=["Module 2 Assessments"])
def list_module2_assessments(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assessments = db.query(Assessment).order_by(Assessment.id.desc()).limit(10).all()
    results = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == user.id)
        .order_by(AssessmentResult.id.desc())
        .limit(15)
        .all()
    )
    items = []
    for a in assessments:
        qs = db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id == a.id).all()
        items.append(
            serialize_assessment_package(
                a,
                qs,
                category="daily",
                topic=a.title.split("—")[0].strip(),
                duration_minutes=15,
            )
        )
    return {
        "assessments": items,
        "results": [
            {
                "id": r.id,
                "assessment_id": r.assessment_id,
                "attempt_id": r.attempt_id,
                "category": r.assessment_category,
                "topic": r.topic,
                "score": r.score,
                "total_questions": r.total_questions,
                "percentage": r.percentage,
                "time_taken_seconds": r.time_taken_seconds,
                "weak_topics": safe_json_loads(r.weak_topics_json, []),
                "feedback_summary": r.feedback_summary,
                "created_at": r.created_at,
            }
            for r in results
        ],
    }


@router.post("/assessments/submit", response_model=AssessmentResultOut, tags=["Module 2 Assessments"])
def submit_module2_assessment(
    data: AssessmentSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return evaluate_assessment_submission(
            db,
            user,
            assessment_id=data.assessment_id,
            answers=[a.model_dump() for a in data.answers],
            time_taken_seconds=data.time_taken_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Daily Quizzes (Agent 7) ---
@router.post("/quizzes/generate", response_model=QuizPackageOut, status_code=201, tags=["Module 2 Quizzes"])
def generate_quiz(
    data: QuizGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_daily_quiz_agent(
        db,
        user,
        ctx,
        topic=data.topic,
        difficulty=data.difficulty,
        quiz_type=data.quiz_type,
    )
    _record_log(
        db,
        user.id,
        "daily_quiz_agent",
        "daily_quiz",
        res.get("execution_mode", "structured_fallback"),
        started,
        res.get("title", "Quiz generated"),
    )
    return res


@router.get("/quizzes/daily", response_model=QuizPackageOut, tags=["Module 2 Quizzes"])
def get_daily_quiz(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ctx = load_student_context(db, user)
    return get_or_create_daily_quiz(db, user, ctx)


@router.post("/quizzes/submit", response_model=QuizAttemptOut, tags=["Module 2 Quizzes"])
def submit_quiz(
    data: QuizSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        return evaluate_quiz_submission(
            db,
            user,
            quiz_id=data.quiz_id,
            answers=[a.model_dump() for a in data.answers],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Progress Tracking (Agent 8) ---
@router.get("/progress", response_model=StudentProgressOut, tags=["Module 2 Progress"])
def get_student_progress_summary(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ctx = load_student_context(db, user)
    analytics = run_progress_tracking_agent(db, user, ctx)
    return analytics["summary"]


@router.get("/progress/analytics", response_model=ProgressAnalyticsOut, tags=["Module 2 Progress"])
def get_student_progress_analytics(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    started = time.perf_counter()
    ctx = load_student_context(db, user)
    res = run_progress_tracking_agent(db, user, ctx)
    _record_log(
        db,
        user.id,
        "progress_tracking_agent",
        "progress_tracking",
        res.get("execution_mode", "structured_fallback"),
        started,
        res["summary"]["recommendation_summary"],
    )
    return res
