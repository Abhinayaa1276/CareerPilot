from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import StudentProfile
from app.schemas.student import ProfileUpdate, ProfileOut
from app.models.user import User

router = APIRouter()

@router.get("/me")
def my_account(user: User = Depends(get_current_user)):
    return {"id": user.id, "full_name": user.full_name, "email": user.email, "role": user.role}

@router.get("/profile", response_model=ProfileOut | None)
def get_profile(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(StudentProfile).filter_by(user_id=user.id).first()

@router.put("/profile", response_model=ProfileOut)
def update_profile(data: ProfileUpdate, user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(StudentProfile).filter_by(user_id=user.id).first()
    if profile is None:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)
    db.commit(); db.refresh(profile)
    return profile
