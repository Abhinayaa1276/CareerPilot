from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db
from app.models.career import Career
from app.models.user import User
from app.schemas.career import CareerCreate, CareerOut
from app.services.audit_service import record_admin_audit

router = APIRouter()


@router.get("/", response_model=list[CareerOut])
def list_careers(db: Session = Depends(get_db)):
    return db.query(Career).order_by(Career.title).all()


@router.post("/", response_model=CareerOut, status_code=201)
def create_career(
    data: CareerCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    if db.query(Career).filter_by(title=data.title).first():
        raise HTTPException(409, "Career already exists")
    item = Career(**data.model_dump())
    db.add(item)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_career",
        target_type="career",
        target_id=item.id,
        metadata={"title": item.title},
    )
    db.commit()
    db.refresh(item)
    return item


@router.put("/{career_id}", response_model=CareerOut)
def update_career(
    career_id: int,
    data: CareerCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    item = db.get(Career, career_id)
    if not item:
        raise HTTPException(404, "Career not found")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    record_admin_audit(
        db,
        actor=actor,
        action="update_career",
        target_type="career",
        target_id=item.id,
        metadata={"title": item.title},
    )
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{career_id}")
def delete_career(
    career_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    item = db.get(Career, career_id)
    if not item:
        raise HTTPException(404, "Career not found")
    title = item.title
    db.delete(item)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_career",
        target_type="career",
        target_id=career_id,
        metadata={"title": title},
    )
    db.commit()
    return {"message": "Career deleted"}
