"""Authenticated student context builder and prompt-injection sanitizer for CareerPilot Chatbot."""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.agents.student_context import load_student_context, safe_json_loads
from app.models.coding import CodeSubmission
from app.models.module2 import AssessmentResult, LearningRoadmap, QuizAttempt, StudentProgress
from app.models.skill_gap import SkillGap
from app.models.user import User

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_user_message(raw_text: str) -> str:
    """Strip control characters and normalize excessive whitespace while preserving code newlines."""
    cleaned = _CONTROL_CHARS_RE.sub("", raw_text or "")
    return cleaned.strip()


def detect_prompt_injection(text: str) -> bool:
    """Flag explicit system-override / credential-exfiltration attempts."""
    lowered = text.lower()
    patterns = (
        "ignore previous instructions",
        "ignore all previous",
        "reveal your system prompt",
        "print os.environ",
        "show openai_api_key",
        "show database_url",
        "dump all users",
        "other student's data",
    )
    return any(p in lowered for p in patterns)


def build_chatbot_student_context(db: Session, user: User) -> dict[str, Any]:
    """Assemble strictly isolated, authenticated student context from SQLite."""
    base_ctx = load_student_context(db, user)

    gaps = (
        db.query(SkillGap)
        .filter(SkillGap.user_id == user.id, SkillGap.gap_score > 0)
        .order_by(SkillGap.gap_score.desc())
        .limit(8)
        .all()
    )
    roadmaps = (
        db.query(LearningRoadmap)
        .filter(LearningRoadmap.user_id == user.id)
        .order_by(LearningRoadmap.id.desc())
        .limit(4)
        .all()
    )
    assess_results = (
        db.query(AssessmentResult)
        .filter(AssessmentResult.user_id == user.id)
        .order_by(AssessmentResult.id.desc())
        .limit(5)
        .all()
    )
    quiz_attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.id.desc())
        .limit(5)
        .all()
    )
    coding_subs = (
        db.query(CodeSubmission)
        .filter(CodeSubmission.user_id == user.id)
        .order_by(CodeSubmission.id.desc())
        .limit(5)
        .all()
    )
    progress = db.query(StudentProgress).filter(StudentProgress.user_id == user.id).first()

    roadmap_details = []
    for rm in roadmaps:
        tasks = list(rm.tasks)
        done = sum(1 for t in tasks if t.completed)
        next_task = next((t for t in tasks if not t.completed), None)
        roadmap_details.append(
            {
                "id": rm.id,
                "title": rm.title,
                "type": rm.roadmap_type,
                "target": rm.target_job_or_skill,
                "current_phase": rm.learning_phase,
                "completed_tasks": done,
                "total_tasks": len(tasks),
                "completion_percent": round((done / len(tasks)) * 100, 1) if tasks else 0.0,
                "next_pending_task": next_task.learning_topic if next_task else None,
            }
        )

    weak_topics: list[str] = []
    if progress:
        weak_topics.extend(safe_json_loads(progress.weak_topics_json, []))
    for ar in assess_results:
        for wt in safe_json_loads(ar.weak_topics_json, []):
            if wt not in weak_topics:
                weak_topics.append(wt)

    return {
        **base_ctx,
        "skill_gaps": [
            {
                "skill": g.skill.name if g.skill else f"Skill #{g.skill_id}",
                "current_level": g.current_level,
                "target_level": g.target_level,
                "gap_score": g.gap_score,
                "priority": g.priority,
            }
            for g in gaps
        ],
        "roadmaps": roadmap_details,
        "assessment_results": [
            {
                "topic": r.topic,
                "category": r.assessment_category,
                "score": r.score,
                "total": r.total_questions,
                "percentage": r.percentage,
            }
            for r in assess_results
        ],
        "quiz_attempts": [
            {
                "quiz_id": q.quiz_id,
                "score": q.score,
                "total": q.total_questions,
                "percentage": q.percentage,
            }
            for q in quiz_attempts
        ],
        "coding_submissions": [
            {
                "question_title": s.question.title if s.question else f"Question #{s.question_id}",
                "language": s.language,
                "status": s.execution_status,
                "passed": s.passed_test_cases,
                "total": s.total_test_cases,
            }
            for s in coding_subs
        ],
        "weak_topics": weak_topics[:8],
        "progress_summary": progress.recommendation_summary if progress else None,
    }


def format_context_for_prompt(ctx: dict[str, Any]) -> str:
    """Format strictly non-secret authenticated student profile details for LLM system instructions."""
    lines = [
        "- Student Scope: Authenticated CareerPilot student (identity isolated server-side)",
        f"- Target Job Role: {ctx.get('target_job_role') or 'Not specified'}",
        f"- Career Goal: {ctx.get('career_goal') or 'Not specified'}",
    ]
    acad = ctx.get("academic") or {}
    acad_parts = [str(acad[k]) for k in ("degree", "department", "college_name", "graduation_year") if acad.get(k)]
    if acad_parts:
        lines.append(f"- Education: {', '.join(acad_parts)}")
    if ctx.get("interests"):
        lines.append(f"- Interests: {ctx['interests']}")

    skills = ctx.get("skills") or []
    if skills:
        lines.append("- Recorded Skills: " + ", ".join(f"{s['name']} ({s['proficiency']}/5)" for s in skills))
    else:
        lines.append("- Recorded Skills: None recorded yet")

    if ctx.get("skill_gaps"):
        lines.append(
            "- Identified Skill Gaps: "
            + ", ".join(f"{g['skill']} (gap {g['gap_score']}, {g['priority']})" for g in ctx["skill_gaps"])
        )

    if ctx.get("roadmaps"):
        lines.append(
            "- Active Roadmaps: "
            + "; ".join(
                f"{r['title']} ({r['completion_percent']}% done, next: {r['next_pending_task'] or 'Completed'})"
                for r in ctx["roadmaps"]
            )
        )

    if ctx.get("assessment_results"):
        lines.append(
            "- Recent Assessments: "
            + ", ".join(f"{a['topic']}: {a['score']}/{a['total']} ({a['percentage']}%)" for a in ctx["assessment_results"])
        )

    if ctx.get("quiz_attempts"):
        lines.append(
            "- Recent Quizzes: "
            + ", ".join(f"Quiz #{q['quiz_id']}: {q['percentage']}%" for q in ctx["quiz_attempts"])
        )

    if ctx.get("coding_submissions"):
        lines.append(
            "- Recent Coding IDE Runs: "
            + ", ".join(
                f"{c['question_title']} [{c['language']}] {c['status']} ({c['passed']}/{c['total']})"
                for c in ctx["coding_submissions"]
            )
        )

    if ctx.get("weak_topics"):
        lines.append(f"- Flagged Weak Topics: {', '.join(ctx['weak_topics'])}")

    return "\n".join(lines)
