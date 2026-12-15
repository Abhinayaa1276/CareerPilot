from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user, require_admin
from app.models.resource import LearningResource

router = APIRouter()

@router.get("/")
def list_resources(skill_id: int | None = None, db: Session = Depends(get_db)):
    query = db.query(LearningResource)
    if skill_id is not None: query = query.filter_by(skill_id=skill_id)
    return query.all()

@router.post("/", status_code=201)
def create_resource(title: str, url: str, resource_type: str = "article",
                    description: str | None = None, skill_id: int | None = None,
                    db: Session = Depends(get_db), _=Depends(require_admin)):
    item = LearningResource(title=title, url=url, resource_type=resource_type,
                            description=description, skill_id=skill_id)
    db.add(item); db.commit(); db.refresh(item); return item
