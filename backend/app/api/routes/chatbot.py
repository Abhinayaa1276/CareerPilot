"""AI career guidance chatbot routes with authorized student context and safe fallback."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.chat import ChatMessage
from app.models.progress import Progress
from app.models.roadmap import Roadmap
from app.models.skill import Skill, StudentSkill
from app.models.user import StudentProfile, User

logger = logging.getLogger("careerpilot.chatbot")
router = APIRouter()


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


def _gather_student_snapshot(db: Session, user: User) -> dict:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    skills = (
        db.query(Skill.name, StudentSkill.proficiency)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .filter(StudentSkill.user_id == user.id)
        .all()
    )
    roadmaps = db.query(Roadmap).filter(Roadmap.user_id == user.id).limit(5).all()
    recent_progress = (
        db.query(Progress)
        .filter(Progress.user_id == user.id)
        .order_by(Progress.id.desc())
        .limit(5)
        .all()
    )
    return {
        "profile": profile,
        "skills": skills,
        "roadmaps": roadmaps,
        "recent_progress": recent_progress,
    }


def _format_student_context(user: User, snapshot: dict) -> str:
    profile = snapshot["profile"]
    skills = snapshot["skills"]
    roadmaps = snapshot["roadmaps"]
    recent_progress = snapshot["recent_progress"]

    lines = [f"- Student Name: {user.full_name} (Role: {user.role})"]
    if profile:
        if profile.education:
            lines.append(f"- Education: {profile.education} ({profile.graduation_year or 'N/A'})")
        if profile.career_goal:
            lines.append(f"- Career Goal: {profile.career_goal}")
        if profile.interests:
            lines.append(f"- Interests: {profile.interests}")
    if skills:
        formatted_skills = ", ".join(f"{name} ({prof}/5)" for name, prof in skills)
        lines.append(f"- Recorded Skills: {formatted_skills}")
    if roadmaps:
        formatted_roadmaps = ", ".join(f"{rm.title} [Goal: {rm.career_goal}]" for rm in roadmaps)
        lines.append(f"- Active Roadmaps: {formatted_roadmaps}")
    if recent_progress:
        formatted_prog = ", ".join(f"{p.activity} ({p.progress_percent}%)" for p in recent_progress)
        lines.append(f"- Recent Progress: {formatted_prog}")
    return "\n".join(lines)


def _build_offline_guidance(user: User, question: str, snapshot: dict, reason: str) -> str:
    profile = snapshot["profile"]
    skills = snapshot["skills"]
    roadmaps = snapshot["roadmaps"]
    recent_progress = snapshot["recent_progress"]

    goal = profile.career_goal if profile and profile.career_goal else None
    q_lower = question.lower()

    steps: list[str] = []
    if not profile or not goal:
        steps.append("1. Open the **Profile** tab and set your target career goal, education, and interests.")
    else:
        steps.append(f"1. Keep your focus aligned with your target goal: **{goal}**.")

    if not skills:
        steps.append("2. Visit **Careers & Skills** and rate your current proficiency (1–5) on core skills.")
    else:
        weakest = sorted(skills, key=lambda item: item[1])[:2]
        weak_str = ", ".join(f"{name} ({lvl}/5)" for name, lvl in weakest)
        steps.append(f"2. Prioritize strengthening your lower-rated skills: **{weak_str}**.")

    if not roadmaps:
        steps.append("3. Create a structured plan in **Roadmaps & Progress** with weekly milestones.")
    else:
        steps.append(f"3. Continue your active roadmap **{roadmaps[0].title}** and log milestone completion.")

    if recent_progress:
        latest = recent_progress[0]
        steps.append(f"4. Latest logged activity: **{latest.activity}** ({latest.progress_percent}%).")
    else:
        steps.append("4. Log your first completed study activity to start tracking momentum.")

    if "project" in q_lower or "portfolio" in q_lower:
        steps.append("5. Build 1 small end-to-end project demonstrating your target role's core stack and document it on GitHub.")
    elif "interview" in q_lower or "resume" in q_lower:
        steps.append("5. Prepare 2–3 measurable project stories and review core fundamentals before mock interviews.")

    return (
        f"Hi {user.full_name} — {reason} Here is structured guidance based on your CareerPilot profile:\n\n"
        + "\n".join(steps)
    )


@router.post("/message")
def send_message(
    data: ChatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    question = data.message.strip()
    snapshot = _gather_student_snapshot(db, user)
    context_text = _format_student_context(user, snapshot)

    if not settings.OPENAI_API_KEY and not settings.LLM_BASE_URL:
        answer = _build_offline_guidance(
            user,
            question,
            snapshot,
            reason="Live AI provider is not configured yet (add a free Groq/Gemini key or local Ollama URL in backend .env).",
        )
    else:
        recent_history = (
            db.query(ChatMessage)
            .filter(ChatMessage.user_id == user.id)
            .order_by(ChatMessage.id.desc())
            .limit(8)
            .all()
        )
        history_payload = [
            {"role": msg.role, "message": msg.message}
            for msg in reversed(recent_history)
        ]

        try:
            from app.agents.graph import build_career_graph

            graph = build_career_graph()
            result = graph.invoke(
                {
                    "question": question,
                    "answer": "",
                    "context": context_text,
                    "history": history_payload,
                }
            )
            answer = result["answer"]
        except Exception as exc:
            logger.warning("ai_chatbot_fallback user_id=%s error=%s", user.id, exc.__class__.__name__)
            answer = _build_offline_guidance(
                user,
                question,
                snapshot,
                reason="Live LLM request could not be completed (quota or connection limit).",
            )

    db.add(ChatMessage(user_id=user.id, role="user", message=question))
    db.add(ChatMessage(user_id=user.id, role="assistant", message=answer))
    db.commit()
    return {"answer": answer}


@router.get("/history")
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.asc())
        .all()
    )
