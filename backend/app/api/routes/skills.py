from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.skill import Skill, StudentSkill
from app.schemas.career import SkillCreate, SkillOut

router = APIRouter()


@router.get("/", response_model=list[SkillOut])
def list_skills(db: Session = Depends(get_db)):
    return db.query(Skill).order_by(Skill.name).all()


@router.post("/", response_model=SkillOut, status_code=201)
def create_skill(data: SkillCreate, db: Session = Depends(get_db), _=Depends(require_admin)):
    if db.query(Skill).filter_by(name=data.name).first():
        raise HTTPException(409, "Skill already exists")
    item = Skill(**data.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.put("/{skill_id}", response_model=SkillOut)
def update_skill(
    skill_id: int,
    data: SkillCreate,
    db: Session = Depends(get_db),
    _=Depends(require_admin),
):
    item = db.get(Skill, skill_id)
    if not item:
        raise HTTPException(404, "Skill not found")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{skill_id}")
def delete_skill(skill_id: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    item = db.get(Skill, skill_id)
    if not item:
        raise HTTPException(404, "Skill not found")
    db.delete(item)
    db.commit()
    return {"message": "Skill deleted"}


@router.get("/mine")
def list_my_skills(user=Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.profile_sync_service import sync_profile_skills

    sync_profile_skills(db, user)
    rows = (
        db.query(StudentSkill, Skill)
        .join(Skill, Skill.id == StudentSkill.skill_id)
        .filter(StudentSkill.user_id == user.id)
        .all()
    )
    return [
        {
            "skill_id": skill.id,
            "name": skill.name,
            "category": skill.category,
            "proficiency": student_skill.proficiency,
        }
        for student_skill, skill in rows
    ]


@router.put("/mine/{skill_id}")
def set_my_skill(skill_id: int, proficiency: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if proficiency < 1 or proficiency > 5:
        raise HTTPException(422, "Proficiency must be between 1 and 5")
    if not db.get(Skill, skill_id):
        raise HTTPException(404, "Skill not found")
    item = db.query(StudentSkill).filter_by(user_id=user.id, skill_id=skill_id).first()
    if item is None:
        item = StudentSkill(user_id=user.id, skill_id=skill_id, proficiency=proficiency)
        db.add(item)
    else:
        item.proficiency = proficiency
    db.commit()
    return {"message": "Skill level saved"}
