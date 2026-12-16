from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db
from app.models.resource import LearningResource
from app.models.user import User
from app.schemas.admin import validate_http_url
from app.services.audit_service import record_admin_audit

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
    actor: User = Depends(require_permission("content:write")),
):
    try:
        safe_url = validate_http_url(url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not safe_url:
        raise HTTPException(status_code=422, detail="Valid HTTP or HTTPS URL is required")

    item = LearningResource(
        title=title,
        url=safe_url,
        resource_type=resource_type,
        description=description,
        skill_id=skill_id,
    )
    db.add(item)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_resource",
        target_type="learning_resource",
        target_id=item.id,
        metadata={"title": item.title},
    )
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{resource_id}")
def delete_resource(
    resource_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("content:write")),
):
    item = db.get(LearningResource, resource_id)
    if not item:
        raise HTTPException(404, "Learning resource not found")
    title = item.title
    db.delete(item)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_resource",
        target_type="learning_resource",
        target_id=resource_id,
        metadata={"title": title},
    )
    db.commit()
    return {"message": "Learning resource deleted"}
