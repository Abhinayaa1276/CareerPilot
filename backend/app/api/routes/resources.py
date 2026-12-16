from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.resource import LearningResource

router = APIRouter()


@router.get("/")
def list_resources(skill_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(LearningResource)
    if skill_id is not None:
        query = query.filter_by(skill_id=skill_id)
    return query.order_by(LearningResource.id.desc()).all()


@router.post("/", status_code=201)
def create_resource(
    title: str,
    url: str,
    resource_type: str = "article",
    description: str | None = None,
    skill_id: int | None = None,
    db: Session = Depends(get_db),
    _=Depends(require_admin),
):
    item = LearningResource(
        title=title,
        url=url,
        resource_type=resource_type,
        description=description,
        skill_id=skill_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{resource_id}")
def delete_resource(resource_id: int, db: Session = Depends(get_db), _=Depends(require_admin)):
    item = db.get(LearningResource, resource_id)
    if not item:
        raise HTTPException(404, "Learning resource not found")
    db.delete(item)
    db.commit()
    return {"message": "Learning resource deleted"}
