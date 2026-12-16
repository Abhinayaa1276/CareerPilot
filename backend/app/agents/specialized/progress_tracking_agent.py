"""Agent 8: Progress Tracking Agent computing real SQLite metrics and grounded recommendations."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.student_context import safe_json_loads
from app.models.module2 import (
    AssessmentResult,
    LearningRoadmap,
    QuizAttempt,
    RoadmapTask,
    SkillDevelopmentModule,
    StudentProgress,
)
from app.models.progress import Progress
from app.models.skill import StudentSkill
from app.models.skill_gap import SkillGap
from app.models.user import User


class _LLMProgressAdvice(BaseModel):
    recommendation_summary: str
    recommendations: list[str] = Field(min_length=2, max_length=5)


def run_progress_tracking_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
) -> dict[str, Any]:
    """Compute real preparation analytics from SQLite records and persist StudentProgress."""
    student_skills = db.query(StudentSkill).filter(StudentSkill.user_id == user.id).all()
    learned_count = sum(1 for s in student_skills if s.proficiency >= 3)
    gap_rows = db.query(SkillGap).filter(SkillGap.user_id == user.id).all()
    remaining_count = sum(1 for g in gap_rows if g.gap_score > 0)
    dev_modules = db.query(SkillDevelopmentModule).filter(SkillDevelopmentModule.user_id == user.id).all()
    dev_completed = sum(1 for m in dev_modules if m.completed)

    assessment_rows = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == user.id)
        .order_by(AssessmentResult.id.desc())
        .all()
    )
    assessments_completed = len(assessment_rows)
    avg_assessment_score = (
        round(sum(a.percentage for a in assessment_rows) / assessments_completed, 1)
        if assessments_completed
        else 0.0
    )

    quiz_rows = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.id.desc())
        .all()
    )
    quizzes_completed = len(quiz_rows)
    avg_quiz_score = (
        round(sum(q.percentage for q in quiz_rows) / quizzes_completed, 1)
        if quizzes_completed
        else 0.0
    )

    roadmaps = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.user_id == user.id)
        .order_by(LearningRoadmap.id.desc())
        .all()
    )
    all_tasks = db.query(RoadmapTask).filter(RoadmapTask.user_id == user.id).all()
    completed_tasks = sum(1 for t in all_tasks if t.completed)
    roadmap_completion_percent = (
        round((completed_tasks / len(all_tasks)) * 100, 1) if all_tasks else 0.0
    )

    week_cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    weekly_manual_logs = (
        db.query(Progress)
        .filter(Progress.user_id == user.id, Progress.created_at >= week_cutoff)
        .count()
    )
    weekly_assessments = sum(
        1 for a in assessment_rows
        if (a.created_at.replace(tzinfo=timezone.utc) if a.created_at.tzinfo is None else a.created_at) >= week_cutoff
    )
    weekly_quizzes = sum(
        1 for q in quiz_rows
        if (q.completed_at.replace(tzinfo=timezone.utc) if q.completed_at.tzinfo is None else q.completed_at) >= week_cutoff
    )
    weekly_activity_count = weekly_manual_logs + weekly_assessments + weekly_quizzes + dev_completed

    strong_topics: list[str] = []
    weak_topics: list[str] = []
    for sk in student_ctx.get("skills", []):
        if sk["proficiency"] >= 4 and sk["name"] not in strong_topics:
            strong_topics.append(sk["name"])
    for a in assessment_rows[:5]:
        if a.percentage >= 75 and a.topic not in strong_topics:
            strong_topics.append(a.topic)
        for wt in safe_json_loads(a.weak_topics_json, []):
            if wt not in weak_topics:
                weak_topics.append(wt)
    for q in quiz_rows[:5]:
        for wt in safe_json_loads(q.weak_topics_json, []):
            if wt not in weak_topics:
                weak_topics.append(wt)
    for g in gap_rows:
        if g.gap_score >= 2 and g.skill and g.skill.name not in weak_topics:
            weak_topics.append(g.skill.name)

    # Deterministic overall weighted progress across active metrics
    components = [roadmap_completion_percent]
    if assessments_completed:
        components.append(avg_assessment_score)
    if quizzes_completed:
        components.append(avg_quiz_score)
    if learned_count + remaining_count > 0:
        components.append(round((learned_count / (learned_count + remaining_count)) * 100, 1))
    overall_progress = round(sum(components) / len(components), 1) if components else 0.0

    target_label = (
        roadmaps[0].target_job_or_skill
        if roadmaps
        else student_ctx.get("target_job_role", "your target career")
    )

    llm_out, mode, run_id = invoke_structured_llm(
        system_prompt=(
            "You are the CareerPilot Progress Tracking Agent. Generate concise, motivating, "
            "honest recommendations based ONLY on the supplied metrics—never invent unrecorded scores."
        ),
        user_prompt=(
            f"Target: {target_label}\n"
            f"Roadmap Completion: {roadmap_completion_percent}% ({completed_tasks}/{len(all_tasks)} tasks)\n"
            f"Assessments Completed: {assessments_completed} (Avg: {avg_assessment_score}%)\n"
            f"Quizzes Completed: {quizzes_completed} (Avg: {avg_quiz_score}%)\n"
            f"Skills Learned: {learned_count} | Remaining Gap Skills: {remaining_count}\n"
            f"Strong Topics: {strong_topics[:5]} | Weak Topics: {weak_topics[:5]}\n"
            "Return recommendation_summary (1-2 sentences) and 3 actionable recommendations."
        ),
        schema_model=_LLMProgressAdvice,
        run_name="progress_tracking_agent",
    )

    if llm_out is not None:
        summary_text = llm_out.recommendation_summary
        recommendations = llm_out.recommendations
    else:
        recs: list[str] = []
        if roadmaps:
            summary_text = f"You have completed {roadmap_completion_percent}% of your {target_label} roadmap."
            if weak_topics:
                summary_text += f" Recent data shows {weak_topics[0]} requires additional practice."
        else:
            summary_text = (
                f"Generate a personalized {target_label} roadmap and complete a daily assessment "
                "to unlock tracked milestone momentum."
            )

        if remaining_count > 0 and weak_topics:
            recs.append(f"Focus next on weak/gap areas: {', '.join(weak_topics[:3])}.")
        if not all_tasks:
            recs.append(f"Generate a Job or Skill Roadmap for {target_label} and complete today's first task.")
        elif completed_tasks < len(all_tasks):
            recs.append(f"Complete the next pending task in your {target_label} roadmap ({completed_tasks}/{len(all_tasks)} done).")
        if assessments_completed == 0:
            recs.append("Take a Daily Assessment to establish an accurate baseline score.")
        else:
            recs.append(f"Maintain consistency: {assessments_completed} assessments completed at {avg_assessment_score}% average.")
        if quizzes_completed == 0:
            recs.append("Complete today's Daily Quiz to test topic retention.")
        recommendations = recs[:4]

    record = db.query(StudentProgress).filter(StudentProgress.user_id == user.id).first()
    if record is None:
        record = StudentProgress(user_id=user.id)
        db.add(record)

    record.skills_learned_count = learned_count
    record.skills_remaining_count = remaining_count
    record.assessments_completed = assessments_completed
    record.avg_assessment_score = avg_assessment_score
    record.quizzes_completed = quizzes_completed
    record.avg_quiz_score = avg_quiz_score
    record.roadmap_completion_percent = roadmap_completion_percent
    record.weekly_activity_count = weekly_activity_count
    record.strong_topics_json = json.dumps(strong_topics[:8])
    record.weak_topics_json = json.dumps(weak_topics[:8])
    record.overall_progress_percent = overall_progress
    record.recommendation_summary = summary_text
    db.commit()
    db.refresh(record)

    roadmap_breakdown = []
    for rm in roadmaps:
        t_total = len(rm.tasks)
        t_done = sum(1 for t in rm.tasks if t.completed)
        roadmap_breakdown.append(
            {
                "id": rm.id,
                "title": rm.title,
                "roadmap_type": rm.roadmap_type,
                "target": rm.target_job_or_skill,
                "completed_tasks": t_done,
                "total_tasks": t_total,
                "completion_percent": round((t_done / t_total) * 100, 1) if t_total else 0.0,
            }
        )

    return {
        "summary": {
            "user_id": user.id,
            "skills_learned_count": record.skills_learned_count,
            "skills_remaining_count": record.skills_remaining_count,
            "assessments_completed": record.assessments_completed,
            "avg_assessment_score": record.avg_assessment_score,
            "quizzes_completed": record.quizzes_completed,
            "avg_quiz_score": record.avg_quiz_score,
            "roadmap_completion_percent": record.roadmap_completion_percent,
            "weekly_activity_count": record.weekly_activity_count,
            "strong_topics": strong_topics[:8],
            "weak_topics": weak_topics[:8],
            "overall_progress_percent": record.overall_progress_percent,
            "recommendation_summary": record.recommendation_summary,
        },
        "recent_assessments": [
            {
                "id": a.id,
                "topic": a.topic,
                "category": a.assessment_category,
                "score": a.score,
                "total_questions": a.total_questions,
                "percentage": a.percentage,
                "weak_topics": safe_json_loads(a.weak_topics_json, []),
                "created_at": a.created_at,
            }
            for a in assessment_rows[:6]
        ],
        "recent_quizzes": [
            {
                "id": q.id,
                "quiz_id": q.quiz_id,
                "score": q.score,
                "total_questions": q.total_questions,
                "percentage": q.percentage,
                "weak_topics": safe_json_loads(q.weak_topics_json, []),
                "completed_at": q.completed_at,
            }
            for q in quiz_rows[:6]
        ],
        "roadmap_progress": roadmap_breakdown,
        "recommendations": recommendations,
        "execution_mode": mode,
        "langsmith_run_id": run_id,
    }
