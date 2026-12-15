from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.chat import ChatMessage
from app.core.config import settings

router = APIRouter()

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)

@router.post("/message")
def send_message(data: ChatIn, user=Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(ChatMessage(user_id=user.id, role="user", message=data.message))
    if settings.OPENAI_API_KEY:
        from app.agents.graph import build_career_graph
        result = build_career_graph().invoke({"question": data.message, "answer": ""})
        answer = result["answer"]
    else:
        answer = ("AI guidance is not configured yet. Add OPENAI_API_KEY to your backend .env. "
                  "Meanwhile, define your target role, list your current skills, and identify one "
                  "skill gap to work on next.")
    db.add(ChatMessage(user_id=user.id, role="assistant", message=answer))
    db.commit()
    return {"answer": answer}

@router.get("/history")
def history(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(ChatMessage).filter_by(user_id=user.id).order_by(ChatMessage.id.asc()).all()
