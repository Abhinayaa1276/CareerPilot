"""Achievement Badge catalog seeding and real-activity evaluation service."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.assessment import AssessmentAttempt
from app.models.badge import Badge, UserBadge
from app.models.chat import ChatMessage
from app.models.coding import CodeSubmission, CodingAssessmentAttempt
from app.models.module2 import (
    AssessmentResult,
    CareerGoal,
    ExamPrepPlan,
    LearningRoadmap,
    QuizAttempt,
    RoadmapTask,
    SkillDevelopmentModule,
    StudentProgress,
)
from app.models.skill import StudentSkill
from app.models.skill_gap import SkillGap
from app.models.user import StudentProfile, User

CORE_SERIES_NAMES = (
    "The Mastery Series",
    "The Scholar Series",
    "The Profile Series",
    "Special Achievements",
    "The Roadmap Series",
)

BADGE_CATALOG: list[dict[str, Any]] = [
    # --- THE MASTERY SERIES ---
    {
        "code": "code_solver",
        "title": "Coding Master",
        "description": "Complete the coding track and prove your programming skills.",
        "category": "The Mastery Series",
        "tier": "gold",
        "icon": "coding_master",
        "criteria_text": "Pass all test cases on 1 coding submission.",
        "target_value": 1,
    },
    {
        "code": "skill_specialist",
        "title": "Skill Master",
        "description": "Master a skill on your career path with a passing score.",
        "category": "The Mastery Series",
        "tier": "gold",
        "icon": "skill_master",
        "criteria_text": "Reach level 5/5 proficiency in any skill.",
        "target_value": 1,
    },
    {
        "code": "assessment_high_scorer",
        "title": "Assessment Champion",
        "description": "Score top marks across your skills assessments.",
        "category": "The Mastery Series",
        "tier": "gold",
        "icon": "assessment_champion",
        "criteria_text": "Score >= 80% in any assessment.",
        "target_value": 1,
    },
    {
        "code": "quiz_ace",
        "title": "Quiz Legend",
        "description": "Answer quizzes with excellence across every topic.",
        "category": "The Mastery Series",
        "tier": "gold",
        "icon": "quiz_legend",
        "criteria_text": "Score >= 80% on any Daily Quiz.",
        "target_value": 1,
    },
    {
        "code": "career_expert",
        "title": "Career Expert",
        "description": "Reach expert level in your chosen career path.",
        "category": "The Mastery Series",
        "tier": "platinum",
        "icon": "career_expert",
        "criteria_text": "Reach 80%+ overall progress with a completed roadmap.",
        "target_value": 1,
    },
    # --- THE SCHOLAR SERIES ---
    {
        "code": "knowledge_seeker",
        "title": "Knowledge Seeker",
        "description": "Finish your first set of learning modules.",
        "category": "The Scholar Series",
        "tier": "silver",
        "icon": "knowledge_seeker",
        "criteria_text": "Complete 5 Skill Development modules.",
        "target_value": 5,
    },
    {
        "code": "quick_learner",
        "title": "Quick Learner",
        "description": "Complete a course faster than the expected time.",
        "category": "The Scholar Series",
        "tier": "silver",
        "icon": "quick_learner",
        "criteria_text": "Finish a timed coding assessment in under half the allotted time with >= 60%.",
        "target_value": 1,
    },
    {
        "code": "quiz_topper",
        "title": "Quiz Topper",
        "description": "Rank in the top 10 of a quiz.",
        "category": "The Scholar Series",
        "tier": "gold",
        "icon": "quiz_topper",
        "criteria_text": "Score >= 90% on 3 Daily Quizzes.",
        "target_value": 3,
    },
    {
        "code": "academic_genius",
        "title": "Academic Genius",
        "description": "Earn the highest marks across your courses.",
        "category": "The Scholar Series",
        "tier": "gold",
        "icon": "academic_genius",
        "criteria_text": "Maintain >= 8.5 CGPA or score >= 95% in an assessment.",
        "target_value": 1,
    },
    # --- THE PROFILE SERIES ---
    {
        "code": "profile_starter",
        "title": "Profile Starter",
        "description": "Fill in the basics of your profile.",
        "category": "The Profile Series",
        "tier": "bronze",
        "icon": "profile_starter",
        "criteria_text": "Add College Name and Degree or Department in My Profile.",
        "target_value": 2,
    },
    {
        "code": "profile_architect",
        "title": "Profile Builder",
        "description": "Add your experience, skills and education to your profile.",
        "category": "The Profile Series",
        "tier": "silver",
        "icon": "profile_builder",
        "criteria_text": "Fill College, Degree/Department, and Target Job Role.",
        "target_value": 3,
    },
    {
        "code": "complete_profile",
        "title": "Complete Profile",
        "description": "Finish every section of your profile.",
        "category": "The Profile Series",
        "tier": "gold",
        "icon": "complete_profile",
        "criteria_text": "Fill College, University, Degree, Department, Target Role, and Skills.",
        "target_value": 6,
    },
    {
        "code": "career_identity_master",
        "title": "Career Identity Master",
        "description": "Build a profile that tells your career story.",
        "category": "The Profile Series",
        "tier": "platinum",
        "icon": "career_identity_master",
        "criteria_text": "Complete Career Goal, Preferred Domain, Interests, and Bio.",
        "target_value": 4,
    },
    # --- THE LEGENDARY SERIES ---
    {
        "code": "ultimate_coder",
        "title": "Ultimate Coder",
        "description": "Reach the top of every coding challenge.",
        "category": "The Legendary Series",
        "tier": "platinum",
        "icon": "ultimate_coder",
        "criteria_text": "Solve 5 distinct coding problems with 100% pass rate.",
        "target_value": 5,
    },
    {
        "code": "all_round_achiever",
        "title": "All-Round Achiever",
        "description": "Earn achievements across every series.",
        "category": "The Legendary Series",
        "tier": "platinum",
        "icon": "all_round_achiever",
        "criteria_text": "Earn at least 1 badge in all 5 core achievement series.",
        "target_value": 5,
    },
    # --- SPECIAL ACHIEVEMENTS ---
    {
        "code": "fast_learner",
        "title": "Fast Learner",
        "description": "Complete 5 courses in a month.",
        "category": "Special Achievements",
        "tier": "silver",
        "icon": "fast_learner",
        "criteria_text": "Complete 5 modules, assessments, or quizzes within 30 days.",
        "target_value": 5,
    },
    {
        "code": "career_goal_setter",
        "title": "Goal Getter",
        "description": "Achieve your career goal.",
        "category": "Special Achievements",
        "tier": "gold",
        "icon": "goal_getter",
        "criteria_text": "Set a target role or activate a Career Goal.",
        "target_value": 1,
    },
    {
        "code": "innovator",
        "title": "Innovator",
        "description": "Explore 10 new skills.",
        "category": "Special Achievements",
        "tier": "gold",
        "icon": "innovator",
        "criteria_text": "Rate 10 or more technical skills in your Skill Matrix.",
        "target_value": 10,
    },
    {
        "code": "collaborator",
        "title": "Collaborator",
        "description": "Participate in 5 challenges.",
        "category": "Special Achievements",
        "tier": "silver",
        "icon": "collaborator",
        "criteria_text": "Complete 5 practical or coding assessment challenges.",
        "target_value": 5,
    },
    {
        "code": "challenge_conqueror",
        "title": "Challenge Conqueror",
        "description": "Win 3 major challenges.",
        "category": "Special Achievements",
        "tier": "gold",
        "icon": "challenge_conqueror",
        "criteria_text": "Score >= 80% on 3 coding or practical assessments.",
        "target_value": 3,
    },
    {
        "code": "dream_chaser",
        "title": "Dream Chaser",
        "description": "Plan and prepare for your dream career.",
        "category": "Special Achievements",
        "tier": "gold",
        "icon": "dream_chaser",
        "criteria_text": "Set a Career Goal, run Skill Analysis, build a Roadmap, and plan an Exam.",
        "target_value": 4,
    },
    # --- THE ROADMAP SERIES & REMAINING PDF COLLECTION (BADGES 22-33) ---
    {
        "code": "roadmap_architect",
        "title": "Roadmap Pioneer",
        "description": "Generate a personalized job or skill development roadmap.",
        "category": "The Roadmap Series",
        "tier": "bronze",
        "icon": "roadmap_pioneer",
        "criteria_text": "Create 1 personalized learning roadmap.",
        "target_value": 1,
    },
    {
        "code": "milestone_sprinter",
        "title": "Milestone Sprinter",
        "description": "Checked off 5 or more daily roadmap milestones consistently.",
        "category": "The Roadmap Series",
        "tier": "silver",
        "icon": "milestone_sprinter",
        "criteria_text": "Complete 5 roadmap tasks.",
        "target_value": 5,
    },
    {
        "code": "roadmap_champion",
        "title": "Roadmap Champion",
        "description": "Finished every task in a personalized CareerPilot roadmap.",
        "category": "The Roadmap Series",
        "tier": "platinum",
        "icon": "roadmap_champion",
        "criteria_text": "Reach 100% completion on any roadmap.",
        "target_value": 1,
    },
    {
        "code": "assessment_challenger",
        "title": "Assessment Challenger",
        "description": "Completed your first timed CareerPilot assessment.",
        "category": "The Scholar Series",
        "tier": "bronze",
        "icon": "assessment_challenger",
        "criteria_text": "Submit 1 assessment.",
        "target_value": 1,
    },
    {
        "code": "quiz_starter",
        "title": "Daily Quiz Starter",
        "description": "Practiced concept retention by finishing your first Daily Quiz.",
        "category": "The Scholar Series",
        "tier": "bronze",
        "icon": "daily_quiz_starter",
        "criteria_text": "Complete 1 Daily Quiz.",
        "target_value": 1,
    },
    {
        "code": "ai_navigator",
        "title": "AI Career Navigator",
        "description": "Explore your career options with the AI Career Assistant.",
        "category": "Special Achievements",
        "tier": "silver",
        "icon": "ai_career_navigator",
        "criteria_text": "Send 1 AI chat prompt or create 1 Exam Prep Plan.",
        "target_value": 1,
    },
    {
        "code": "careerpilot_pioneer",
        "title": "CareerPilot Pioneer",
        "description": "Joined CareerPilot and activated your personalized student workspace.",
        "category": "The Profile Series",
        "tier": "bronze",
        "icon": "careerpilot_pioneer",
        "criteria_text": "Verify and log in to your CareerPilot account.",
        "target_value": 1,
    },
    {
        "code": "skill_explorer",
        "title": "Skill Explorer",
        "description": "Benchmarked your first technical skill rating in CareerPilot.",
        "category": "The Mastery Series",
        "tier": "bronze",
        "icon": "skill_explorer",
        "criteria_text": "Rate at least 1 skill proficiency.",
        "target_value": 1,
    },
    {
        "code": "skill_collector",
        "title": "Skill Collector",
        "description": "Built a multi-skill portfolio with 5 or more rated proficiencies.",
        "category": "The Mastery Series",
        "tier": "silver",
        "icon": "skill_collector",
        "criteria_text": "Rate 5 or more skills.",
        "target_value": 5,
    },
    {
        "code": "gap_detective",
        "title": "Gap Detective",
        "description": "Identified the missing skills and priorities for your target role.",
        "category": "Special Achievements",
        "tier": "bronze",
        "icon": "gap_detective",
        "criteria_text": "Run the Skill Analysis Agent.",
        "target_value": 1,
    },
    {
        "code": "module_learner",
        "title": "Module Starter",
        "description": "Completed your first structured skill development module.",
        "category": "The Scholar Series",
        "tier": "bronze",
        "icon": "module_starter",
        "criteria_text": "Complete 1 Skill Development module.",
        "target_value": 1,
    },
    {
        "code": "module_finisher",
        "title": "Topic Finisher",
        "description": "Finished 3 or more topics in a skill development path.",
        "category": "The Scholar Series",
        "tier": "silver",
        "icon": "topic_finisher",
        "criteria_text": "Complete 3 Skill Development modules.",
        "target_value": 3,
    },
]

BADGE_ASSET_BY_CODE: dict[str, str] = {spec["code"]: spec["icon"] for spec in BADGE_CATALOG}


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def seed_badges_catalog(db: Session) -> int:
    existing = {b.code: b for b in db.query(Badge).all()}
    changed = 0
    for idx, spec in enumerate(BADGE_CATALOG, start=1):
        row = existing.get(spec["code"])
        if row is None:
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
            changed += 1
        else:
            row_dirty = False
            for field in ("title", "description", "category", "tier", "icon", "criteria_text", "target_value"):
                if getattr(row, field) != spec[field]:
                    setattr(row, field, spec[field])
                    row_dirty = True
            if row.sort_order != idx:
                row.sort_order = idx
                row_dirty = True
            if row_dirty:
                changed += 1
    if changed:
        db.commit()
    return changed


def _compute_badge_progress(db: Session, user: User) -> dict[str, int]:
    """Compute real current progress counts strictly from authenticated user's SQLite data."""
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    profile_fields_filled = 0
    profile_starter_filled = 0
    profile_complete_filled = 0
    profile_identity_filled = 0

    skills = db.query(StudentSkill.proficiency).filter(StudentSkill.user_id == user.id).all()
    skills_count = len(skills)
    max_prof_hits = 1 if any(prof >= 5 for (prof,) in skills) else 0

    if profile:
        if profile.college_name:
            profile_fields_filled += 1
            profile_starter_filled += 1
        if profile.degree or profile.department:
            profile_fields_filled += 1
            profile_starter_filled += 1
        if profile.target_job_role or profile.career_goal:
            profile_fields_filled += 1

        for val in (
            profile.college_name,
            profile.university,
            profile.degree,
            profile.department,
            profile.target_job_role or profile.career_goal,
            profile.technical_skills or (skills_count > 0),
        ):
            if val:
                profile_complete_filled += 1

        for val in (
            profile.career_goal or profile.target_job_role,
            profile.preferred_domain,
            profile.interests,
            profile.bio,
        ):
            if val:
                profile_identity_filled += 1

    goals_count = db.query(CareerGoal).filter(CareerGoal.user_id == user.id).count()
    has_goal = 1 if (goals_count > 0 or (profile and (profile.target_job_role or profile.career_goal))) else 0

    gaps_count = db.query(SkillGap).filter(SkillGap.user_id == user.id).count()
    modules = (
        db.query(SkillDevelopmentModule.completed, SkillDevelopmentModule.updated_at)
        .filter(SkillDevelopmentModule.user_id == user.id)
        .all()
    )
    completed_modules = sum(1 for completed, _ in modules if completed)
    recent_completed_modules = sum(
        1
        for completed, updated_at in modules
        if completed and _to_utc(updated_at) is not None and _to_utc(updated_at) >= thirty_days_ago
    )

    roadmaps = db.query(LearningRoadmap.completion_status).filter(LearningRoadmap.user_id == user.id).all()
    roadmap_count = len(roadmaps)
    completed_tasks = (
        db.query(RoadmapTask)
        .filter(RoadmapTask.user_id == user.id, RoadmapTask.completed.is_(True))
        .count()
    )
    completed_roadmaps = 1 if any(status == "completed" for (status,) in roadmaps) else 0

    assess_results = (
        db.query(AssessmentResult.percentage, AssessmentResult.created_at)
        .filter(AssessmentResult.user_id == user.id)
        .all()
    )
    assess_attempts = (
        db.query(AssessmentAttempt.submitted_at)
        .filter(AssessmentAttempt.user_id == user.id, AssessmentAttempt.status == "submitted")
        .all()
    )
    total_assessments = max(len(assess_results), len(assess_attempts))
    high_assess = 1 if any(pct >= 80.0 for (pct, _) in assess_results) else 0
    high_assess_count = sum(1 for (pct, _) in assess_results if pct >= 80.0)
    genius_assess = 1 if any(pct >= 95.0 for (pct, _) in assess_results) else 0
    genius_cgpa = 1 if (profile and profile.cgpa is not None and profile.cgpa >= 8.5) else 0

    recent_assessments = sum(
        1
        for _, created_at in assess_results
        if _to_utc(created_at) is not None and _to_utc(created_at) >= thirty_days_ago
    )

    quiz_attempts = (
        db.query(QuizAttempt.percentage, QuizAttempt.completed_at)
        .filter(QuizAttempt.user_id == user.id)
        .all()
    )
    total_quizzes = len(quiz_attempts)
    high_quiz = 1 if any(pct >= 80.0 for (pct, _) in quiz_attempts) else 0
    topper_quizzes = sum(1 for (pct, _) in quiz_attempts if pct >= 90.0)
    recent_quizzes = sum(
        1
        for _, completed_at in quiz_attempts
        if _to_utc(completed_at) is not None and _to_utc(completed_at) >= thirty_days_ago
    )

    passed_submissions = (
        db.query(CodeSubmission.question_id)
        .filter(CodeSubmission.user_id == user.id, CodeSubmission.execution_status == "passed")
        .all()
    )
    passed_coding = len(passed_submissions)
    distinct_passed_coding = len({qid for (qid,) in passed_submissions})

    coding_attempts = (
        db.query(
            CodingAssessmentAttempt.percentage,
            CodingAssessmentAttempt.duration_minutes,
            CodingAssessmentAttempt.time_taken_seconds,
        )
        .filter(
            CodingAssessmentAttempt.user_id == user.id,
            CodingAssessmentAttempt.status == "submitted",
        )
        .all()
    )
    quick_learner_hits = 1 if any(
        dur > 0 and 0 < taken <= (dur * 30) and pct >= 60.0
        for (pct, dur, taken) in coding_attempts
    ) else 0
    high_coding_attempts = sum(1 for (pct, _, _) in coding_attempts if pct >= 80.0)

    chat_count = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id, ChatMessage.role == "user")
        .count()
    )
    exam_plans = db.query(ExamPrepPlan).filter(ExamPrepPlan.user_id == user.id).count()
    ai_or_exam = 1 if (chat_count > 0 or exam_plans > 0) else 0

    progress_row = db.query(StudentProgress).filter(StudentProgress.user_id == user.id).first()
    overall_pct = float(progress_row.overall_progress_percent) if progress_row else 0.0
    career_expert_ready = 1 if (overall_pct >= 80.0 and completed_roadmaps >= 1) else 0

    monthly_completions = recent_completed_modules + recent_assessments + recent_quizzes
    total_challenges = total_assessments + len(coding_attempts)
    major_challenge_wins = high_assess_count + high_coding_attempts
    dream_chaser_steps = (
        (1 if has_goal else 0)
        + (1 if gaps_count > 0 else 0)
        + (1 if roadmap_count > 0 else 0)
        + (1 if exam_plans > 0 else 0)
    )

    return {
        "careerpilot_pioneer": 1 if user.is_active else 0,
        "profile_starter": profile_starter_filled,
        "profile_architect": profile_fields_filled,
        "complete_profile": profile_complete_filled,
        "career_identity_master": profile_identity_filled,
        "career_goal_setter": has_goal,
        "skill_explorer": min(skills_count, 1),
        "skill_collector": skills_count,
        "skill_specialist": max_prof_hits,
        "innovator": skills_count,
        "gap_detective": min(gaps_count, 1),
        "module_learner": min(completed_modules, 1),
        "module_finisher": completed_modules,
        "knowledge_seeker": completed_modules,
        "quick_learner": quick_learner_hits,
        "roadmap_architect": min(roadmap_count, 1),
        "milestone_sprinter": completed_tasks,
        "roadmap_champion": completed_roadmaps,
        "assessment_challenger": min(total_assessments, 1),
        "assessment_high_scorer": high_assess,
        "academic_genius": max(genius_assess, genius_cgpa),
        "quiz_starter": min(total_quizzes, 1),
        "quiz_ace": high_quiz,
        "quiz_topper": topper_quizzes,
        "code_solver": min(passed_coding, 1),
        "ultimate_coder": distinct_passed_coding,
        "ai_navigator": ai_or_exam,
        "fast_learner": monthly_completions,
        "collaborator": total_challenges,
        "challenge_conqueror": major_challenge_wins,
        "dream_chaser": dream_chaser_steps,
        "career_expert": career_expert_ready,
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

    # Pass 1: Evaluate all concrete activity badges first so meta-series count is accurate.
    for badge in catalog:
        if badge.code == "all_round_achiever":
            continue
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

    # Pass 2: Evaluate All-Round Achiever across the 5 core series.
    core_series_earned = {
        badge.category
        for badge in catalog
        if badge.category in CORE_SERIES_NAMES and badge.id in existing_map
    }
    progress_map["all_round_achiever"] = len(core_series_earned)
    for badge in catalog:
        if badge.code == "all_round_achiever":
            cur_val = progress_map["all_round_achiever"]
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
        asset_slug = BADGE_ASSET_BY_CODE.get(badge.code, badge.icon)
        badges_out.append(
            {
                "id": badge.id,
                "code": badge.code,
                "title": badge.title,
                "description": badge.description,
                "category": badge.category,
                "tier": badge.tier,
                "icon": badge.icon,
                "image_url": f"/assets/medals/{asset_slug}.png",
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
