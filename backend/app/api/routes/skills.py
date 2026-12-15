from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user, require_admin
from app.models.skill import Skill, StudentSkill
from app.schemas.career import SkillCreate, SkillOut

router = APIRouter()

@router.get("/", response_model=list[SkillOut])
def list_skills(db: Session = Depends(get_db)):
    return db.query(Skill).order_by(Skill.name).all()

@router.post("/", response_model=SkillOut, status_code=201)
def create_skill(data: SkillCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    item = Skill(**data.model_dump()); db.add(item); db.commit(); db.refresh(item)
    return item

@router.put("/mine/{skill_id}")
def set_my_skill(skill_id: int, proficiency: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if proficiency < 1 or proficiency > 5:
        raise HTTPException(422, "Proficiency must be between 1 and 5")
    if not db.get(Skill, skill_id):
        raise HTTPException(404, "Skill not found")
    item = db.query(StudentSkill).filter_by(user_id=user.id, skill_id=skill_id).first()
    if item is None:
        item = StudentSkill(user_id=user.id, skill_id=skill_id, proficiency=proficiency); db.add(item)
    else:
        item.proficiency = proficiency
    db.commit()
    return {"message": "Skill level saved"}
