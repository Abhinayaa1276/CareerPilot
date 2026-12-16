"""Student Settings & Support Ticket API routes (/api/settings, /api/support)."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.settings_support import StudentSettings, SupportTicket
from app.models.user import StudentProfile, User
from app.schemas.settings_support import (
    StudentSettingsOut,
    StudentSettingsUpdateIn,
    SupportTicketCreateIn,
    SupportTicketOut,
)

router = APIRouter(tags=["Student Settings & Support"])


def _serialize_settings(row: StudentSettings) -> StudentSettingsOut:
    try:
        cats = json.loads(row.preferred_study_categories_json or "[]")
        if not isinstance(cats, list):
            cats = []
    except ValueError:
        cats = []
    return StudentSettingsOut(
        theme=row.theme if row.theme in {"light", "dark", "system"} else "light",
        learning_reminders=row.learning_reminders,
        assessment_reminders=row.assessment_reminders,
        quiz_reminders=row.quiz_reminders,
        roadmap_notifications=row.roadmap_notifications,
        account_notifications=row.account_notifications,
        preferred_learning_language=row.preferred_learning_language,
        preferred_difficulty=row.preferred_difficulty,
        career_interests=row.career_interests,
        preferred_study_categories=[str(c) for c in cats],
    )


def _get_or_create_settings(db: Session, user_id: int) -> StudentSettings:
    row = db.query(StudentSettings).filter(StudentSettings.user_id == user_id).first()
    if row is None:
        row = StudentSettings(user_id=user_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.get("/settings", response_model=StudentSettingsOut)
def get_student_settings(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve authenticated user's saved appearance, notification, and learning preferences."""
    row = _get_or_create_settings(db, user.id)
    return _serialize_settings(row)


@router.put("/settings", response_model=StudentSettingsOut)
def update_student_settings(
    payload: StudentSettingsUpdateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Persist theme, notification toggles, and learning preferences for the authenticated user."""
    row = _get_or_create_settings(db, user.id)
    updates = payload.model_dump(exclude_unset=True)
    if "preferred_study_categories" in updates:
        cats = updates.pop("preferred_study_categories") or []
        row.preferred_study_categories_json = json.dumps(
            [str(c).strip() for c in cats if str(c).strip()]
        )
    for k, v in updates.items():
        setattr(row, k, v.strip() if isinstance(v, str) else v)

    # Also reflect career_interests & preferred difficulty level in StudentProfile cleanly when provided
    if "career_interests" in updates or "preferred_difficulty" in updates:
        profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
        if profile:
            if "career_interests" in updates and updates["career_interests"]:
                profile.interests = updates["career_interests"].strip()
            if "preferred_difficulty" in updates and updates["preferred_difficulty"]:
                diff_map = {"beginner": "Beginner", "intermediate": "Intermediate", "advanced": "Advanced"}
                profile.skill_level = diff_map.get(updates["preferred_difficulty"], profile.skill_level)

    db.commit()
    db.refresh(row)
    return _serialize_settings(row)


@router.get("/support", response_model=list[SupportTicketOut])
def list_my_support_tickets(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List support requests submitted by the authenticated user only."""
    return (
        db.query(SupportTicket)
        .filter(SupportTicket.user_id == user.id)
        .order_by(SupportTicket.id.desc())
        .all()
    )


@router.post("/support", response_model=SupportTicketOut, status_code=status.HTTP_201_CREATED)
def submit_support_ticket(
    payload: SupportTicketCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create and persist a validated support request strictly tied to the authenticated user."""
    ticket = SupportTicket(
        user_id=user.id,
        subject=payload.subject,
        category=payload.category,
        description=payload.description,
        attachment_name=payload.attachment_name.strip() if payload.attachment_name else None,
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket
