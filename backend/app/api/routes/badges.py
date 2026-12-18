"""Authenticated Achievement Badges API routes."""
from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services.badge_service import evaluate_and_get_user_badges

router = APIRouter(tags=["Achievement Badges"])


class BadgeItemOut(BaseModel):
    id: int
    code: str
    title: str
    description: str
    category: str
    tier: str
    icon: str
    image_url: str
    criteria_text: str
    target_value: int
    current_value: int
    earned: bool
    earned_at: datetime | None = None


class BadgeShowcaseOut(BaseModel):
    earned_count: int
    total_count: int
    completion_percent: float
    newly_unlocked: list[str]
    badges: list[BadgeItemOut]


@router.get("/mine", response_model=BadgeShowcaseOut)
def get_my_badges(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Evaluate real user achievements and return earned + upcoming CareerPilot badges."""
    return evaluate_and_get_user_badges(db, user)
