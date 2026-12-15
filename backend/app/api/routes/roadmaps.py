from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.roadmap import Roadmap, RoadmapStep

router = APIRouter()

@router.post("/", status_code=201)
def create_roadmap(career_goal: str, title: str, description: str | None = None,
                   user=Depends(get_current_user), db: Session = Depends(get_db)):
    roadmap = Roadmap(user_id=user.id, career_goal=career_goal, title=title, description=description)
    db.add(roadmap); db.commit(); db.refresh(roadmap)
    return roadmap

@router.get("/mine")
def my_roadmaps(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Roadmap).filter_by(user_id=user.id).all()

@router.post("/{roadmap_id}/steps", status_code=201)
def add_step(roadmap_id: int, title: str, sequence: int, description: str | None = None,
             user=Depends(get_current_user), db: Session = Depends(get_db)):
    roadmap = db.query(Roadmap).filter_by(id=roadmap_id, user_id=user.id).first()
    if not roadmap: raise HTTPException(404, "Roadmap not found")
    step = RoadmapStep(roadmap_id=roadmap_id, title=title, sequence=sequence, description=description)
    db.add(step); db.commit(); db.refresh(step); return step

@router.patch("/steps/{step_id}/complete")
def complete_step(step_id: int, user=Depends(get_current_user), db: Session = Depends(get_db)):
    step = db.query(RoadmapStep).join(Roadmap).filter(RoadmapStep.id == step_id, Roadmap.user_id == user.id).first()
    if not step: raise HTTPException(404, "Roadmap step not found")
    step.completed = True; db.commit()
    return {"message": "Step marked complete"}
