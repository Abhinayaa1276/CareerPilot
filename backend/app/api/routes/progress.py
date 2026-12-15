from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.progress import Progress
from app.models.roadmap import RoadmapStep, Roadmap

router = APIRouter()

@router.get("/mine")
def my_progress(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Progress).filter_by(user_id=user.id).order_by(Progress.id.desc()).all()

@router.post("/", status_code=201)
def record_progress(activity: str, progress_percent: int,
                    roadmap_step_id: int | None = None,
                    user=Depends(get_current_user), db: Session = Depends(get_db)):
    if not 0 <= progress_percent <= 100: raise HTTPException(422, "Progress must be 0-100")
    if roadmap_step_id is not None:
        step = db.query(RoadmapStep).join(Roadmap).filter(
            RoadmapStep.id == roadmap_step_id, Roadmap.user_id == user.id).first()
        if not step: raise HTTPException(404, "Roadmap step not found")
    obj = Progress(user_id=user.id, activity=activity, progress_percent=progress_percent,
                   roadmap_step_id=roadmap_step_id)
    db.add(obj); db.commit(); db.refresh(obj); return obj
