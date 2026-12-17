"""Achievement Badge catalog seeding and real-activity evaluation service."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.assessment import AssessmentAttempt
from app.models.badge import Badge, UserBadge
from app.models.chat import ChatMessage
from app.models.coding import CodeSubmission
from app.models.module2 import (
    AssessmentResult,
    CareerGoal,
    ExamPrepPlan,
    LearningRoadmap,
    QuizAttempt,
    RoadmapTask,
    SkillDevelopmentModule,
)
from app.models.skill import StudentSkill
from app.models.skill_gap import SkillGap
from app.models.user import StudentProfile, User

BADGE_CATALOG: list[dict[str, Any]] = [
    {
        "code": "careerpilot_pioneer",
        "title": "CareerPilot Pioneer",
        "description": "Joined CareerPilot and activated your personalized student workspace.",
        "category": "Onboarding",
        "tier": "bronze",
        "icon": "rocket",
        "criteria_text": "Verify and log in to your CareerPilot account.",
        "target_value": 1,
    },
    {
        "code": "profile_architect",
        "title": "Profile Architect",
        "description": "Completed your academic background and target career role in My Profile.",
        "category": "Profile",
        "tier": "bronze",
        "icon": "user_check",
        "criteria_text": "Fill College, Degree/Department, and Target Job Role.",
        "target_value": 3,
    },
    {
        "code": "career_goal_setter",
        "title": "Goal Setter",
        "description": "Locked in a clear career, skill, or exam preparation objective.",
        "category": "Career",
        "tier": "bronze",
        "icon": "compass",
        "criteria_text": "Set a target role or activate a Career Goal.",
        "target_value": 1,
    },
    {
        "code": "skill_explorer",
        "title": "Skill Explorer",
        "description": "Benchmarked your first technical skill rating in CareerPilot.",
        "category": "Skills",
        "tier": "bronze",
        "icon": "layers",
        "criteria_text": "Rate at least 1 skill proficiency.",
        "target_value": 1,
    },
    {
        "code": "skill_collector",
        "title": "Skill Collector",
        "description": "Built a multi-skill portfolio with 5 or more rated proficiencies.",
        "category": "Skills",
        "tier": "silver",
        "icon": "sparkles",
        "criteria_text": "Rate 5 or more skills.",
        "target_value": 5,
    },
    {
        "code": "skill_specialist",
        "title": "Skill Specialist",
        "description": "Achieved maximum 5/5 Advanced proficiency in a core skill.",
        "category": "Skills",
        "tier": "gold",
        "icon": "crown",
        "criteria_text": "Reach level 5/5 in any skill.",
        "target_value": 1,
    },
    {
        "code": "gap_detective",
        "title": "Gap Detective",
        "description": "Evaluated missing and priority skills for your target career role.",
        "category": "Analysis",
        "tier": "bronze",
        "icon": "target",
        "criteria_text": "Run the Skill Analysis Agent.",
        "target_value": 1,
    },
    {
        "code": "module_learner",
        "title": "Module Starter",
        "description": "Completed your first structured Skill Development topic module.",
        "category": "Learning",
        "tier": "bronze",
        "icon": "book_open",
        "criteria_text": "Complete 1 Skill Development module.",
        "target_value": 1,
    },
    {
        "code": "module_finisher",
        "title": "Topic Finisher",
        "description": "Finished 3 or more hands-on Skill Development learning modules.",
        "category": "Learning",
        "tier": "silver",
        "icon": "graduation_cap",
        "criteria_text": "Complete 3 Skill Development modules.",
        "target_value": 3,
    },
    {
        "code": "roadmap_architect",
        "title": "Roadmap Pioneer",
        "description": "Generated a personalized Job or Skill Development roadmap.",
        "category": "Roadmaps",
        "tier": "bronze",
        "icon": "map",
        "criteria_text": "Create 1 personalized learning roadmap.",
        "target_value": 1,
    },
    {
        "code": "milestone_sprinter",
        "title": "Milestone Sprinter",
        "description": "Checked off 5 or more daily roadmap milestones consistently.",
        "category": "Roadmaps",
        "tier": "silver",
        "icon": "flame",
        "criteria_text": "Complete 5 roadmap tasks.",
        "target_value": 5,
    },
    {
        "code": "roadmap_champion",
        "title": "Roadmap Champion",
        "description": "Finished every task in a personalized CareerPilot roadmap.",
        "category": "Roadmaps",
        "tier": "platinum",
        "icon": "trophy",
        "criteria_text": "Reach 100% completion on any roadmap.",
        "target_value": 1,
    },
    {
        "code": "assessment_challenger",
        "title": "Assessment Challenger",
        "description": "Completed your first timed CareerPilot Assessment.",
        "category": "Assessments",
        "tier": "bronze",
        "icon": "clipboard_check",
        "criteria_text": "Submit 1 assessment.",
        "target_value": 1,
    },
    {
        "code": "assessment_high_scorer",
        "title": "Assessment High Scorer",
        "description": "Demonstrated mastery by scoring 80% or higher on an assessment.",
        "category": "Assessments",
        "tier": "gold",
        "icon": "medal",
        "criteria_text": "Score >= 80% in any assessment.",
        "target_value": 1,
    },
    {
        "code": "quiz_starter",
        "title": "Daily Quiz Starter",
        "description": "Practiced concept retention by finishing your first Daily Quiz.",
        "category": "Quizzes",
        "tier": "bronze",
        "icon": "zap",
        "criteria_text": "Complete 1 Daily Quiz.",
        "target_value": 1,
    },
    {
        "code": "quiz_ace",
        "title": "Quiz Ace",
        "description": "Aced a Daily Quiz with an 80% or higher accuracy score.",
        "category": "Quizzes",
        "tier": "gold",
        "icon": "star",
        "criteria_text": "Score >= 80% on any Daily Quiz.",
        "target_value": 1,
    },
    {
        "code": "code_solver",
        "title": "Coding IDE Solver",
        "description": "Solved a programming challenge passing 100% of public and hidden tests.",
        "category": "Coding IDE",
        "tier": "gold",
        "icon": "code",
        "criteria_text": "Pass all test cases on 1 coding submission.",
        "target_value": 1,
    },
    {
        "code": "ai_navigator",
        "title": "AI Career Navigator",
        "description": "Consulted the AI Career Assistant or generated an Exam Prep Plan.",
        "category": "AI & Exams",
        "tier": "silver",
        "icon": "bot",
        "criteria_text": "Send 1 AI chat prompt or create 1 Exam Prep Plan.",
        "target_value": 1,
    },
]


def seed_badges_catalog(db: Session) -> int:
    existing = {b.code: b for b in db.query(Badge).all()}
    created = 0
    for idx, spec in enumerate(BADGE_CATALOG, start=1):
        if spec["code"] not in existing:
            db.add(
                Badge(
                    code=spec["code"],
                    title=spec["title"],
                    description=spec["description"],
                    category=spec["category"],
                    tier=spec["tier"],
                    icon=spec["icon"],
                    criteria_text=spec["criteria_text"],
                    target_value=spec["target_value"],
                    sort_order=idx,
                )
            )
            created += 1
    if created:
        db.commit()
    return created


def _compute_badge_progress(db: Session, user: User) -> dict[str, int]:
    """Compute real current progress counts strictly from authenticated user's SQLite data."""
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    profile_fields_filled = 0
    if profile:
        if profile.college_name:
            profile_fields_filled += 1
        if profile.degree or profile.department:
            profile_fields_filled += 1
        if profile.target_job_role or profile.career_goal:
            profile_fields_filled += 1

    goals_count = db.query(CareerGoal).filter(CareerGoal.user_id == user.id).count()
    has_goal = 1 if (goals_count > 0 or (profile and (profile.target_job_role or profile.career_goal))) else 0

    skills = db.query(StudentSkill.proficiency).filter(StudentSkill.user_id == user.id).all()
    skills_count = len(skills)
    max_prof_hits = 1 if any(prof >= 5 for (prof,) in skills) else 0

    gaps_count = db.query(SkillGap).filter(SkillGap.user_id == user.id).count()
    completed_modules = (
        db.query(SkillDevelopmentModule)
        .filter(SkillDevelopmentModule.user_id == user.id, SkillDevelopmentModule.completed.is_(True))
        .count()
    )

    roadmaps = db.query(LearningRoadmap.completion_status).filter(LearningRoadmap.user_id == user.id).all()
    roadmap_count = len(roadmaps)
    completed_tasks = (
        db.query(RoadmapTask)
        .filter(RoadmapTask.user_id == user.id, RoadmapTask.completed.is_(True))
        .count()
    )
    completed_roadmaps = 1 if any(status == "completed" for (status,) in roadmaps) else 0

    assess_results = db.query(AssessmentResult.percentage).filter(AssessmentResult.user_id == user.id).all()
    assess_attempts = (
        db.query(AssessmentAttempt)
        .filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "submitted")
        .count()
    )
    total_assessments = max(len(assess_results), assess_attempts)
    high_assess = 1 if any(pct >= 80.0 for (pct,) in assess_results) else 0

    quiz_attempts = db.query(QuizAttempt.percentage).filter(QuizAttempt.user_id == user.id).all()
    total_quizzes = len(quiz_attempts)
    high_quiz = 1 if any(pct >= 80.0 for (pct,) in quiz_attempts) else 0

    passed_coding = (
        db.query(CodeSubmission)
        .filter(CodeSubmission.user_id == user.id, CodeSubmission.execution_status == "passed")
        .count()
    )

    chat_count = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.role == "user")
        .count()
    )
    exam_plans = db.query(ExamPrepPlan).filter(ExamPrepPlan.user_id == user.id).count()
    ai_or_exam = 1 if (chat_count > 0 or exam_plans > 0) else 0

    return {
        "careerpilot_pioneer": 1 if user.is_active else 0,
        "profile_architect": profile_fields_filled,
        "career_goal_setter": has_goal,
        "skill_explorer": min(skills_count, 1),
        "skill_collector": skills_count,
        "skill_specialist": max_prof_hits,
        "gap_detective": min(gaps_count, 1),
        "module_learner": min(completed_modules, 1),
        "module_finisher": completed_modules,
        "roadmap_architect": min(roadmap_count, 1),
        "milestone_sprinter": completed_tasks,
        "roadmap_champion": completed_roadmaps,
        "assessment_challenger": min(total_assessments, 1),
        "assessment_high_scorer": high_assess,
        "quiz_starter": min(total_quizzes, 1),
        "quiz_ace": high_quiz,
        "code_solver": min(passed_coding, 1),
        "ai_navigator": ai_or_exam,
    }


def evaluate_and_get_user_badges(db: Session, user: User) -> dict[str, Any]:
    """Ensure catalog exists, award newly met badges in SQLite, and return full showcase."""
    seed_badges_catalog(db)
    catalog = db.query(Badge).order_by(Badge.sort_order.asc()).all()
    existing_map = {
        ub.badge_id: ub
        for ub in db.query(UserBadge).filter(UserBadge.user_id == user.id).all()
    }
    progress_map = _compute_badge_progress(db, user)

    now = datetime.now(timezone.utc)
    newly_unlocked: list[str] = []
    dirty = False

    for badge in catalog:
        cur_val = progress_map.get(badge.code, 0)
        if cur_val >= badge.target_value and badge.id not in existing_map:
            ub = UserBadge(
                user_id=user.id,
                badge_id=badge.id,
                progress_value=cur_val,
                earned_at=now,
            )
            db.add(ub)
            existing_map[badge.id] = ub
            newly_unlocked.append(badge.code)
            dirty = True

    if dirty:
        db.commit()
        for ub in existing_map.values():
            if ub.id is None:
                db.refresh(ub)

    badges_out = []
    earned_count = 0
    for badge in catalog:
        ub = existing_map.get(badge.id)
        cur_val = min(progress_map.get(badge.code, 0), badge.target_value)
        is_earned = ub is not None
        if is_earned:
            earned_count += 1
        badges_out.append(
            {
                "id": badge.id,
                "code": badge.code,
                "title": badge.title,
                "description": badge.description,
                "category": badge.category,
                "tier": badge.tier,
                "icon": badge.icon,
                "criteria_text": badge.criteria_text,
                "target_value": badge.target_value,
                "current_value": badge.target_value if is_earned else cur_val,
                "earned": is_earned,
                "earned_at": ub.earned_at if ub else None,
            }
        )

    return {
        "earned_count": earned_count,
        "total_count": len(catalog),
        "completion_percent": round((earned_count / len(catalog)) * 100, 1) if catalog else 0.0,
        "newly_unlocked": newly_unlocked,
        "badges": badges_out,
    }
