import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.models.assessment import Assessment, AssessmentAnswer, AssessmentAttempt, AssessmentQuestion
from app.models.user import User
from app.schemas.assessment import AssessmentCreate, QuestionCreate, SubmitAssessment
from app.services.audit_service import record_admin_audit

router = APIRouter()


@router.get("/")
def list_assessments(db: Session = Depends(get_db)):
    return (
        db.query(Assessment)
        .filter(Assessment.assessment_mode != "question_bank")
        .order_by(Assessment.id.desc())
        .all()
    )


@router.post("/", status_code=201)
def create_assessment(
    data: AssessmentCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    obj = Assessment(**data.model_dump())
    db.add(obj)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="create_assessment",
        target_type="assessment",
        target_id=obj.id,
        metadata={"title": obj.title},
    )
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{assessment_id}")
def delete_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    obj = db.get(Assessment, assessment_id)
    if not obj:
        raise HTTPException(404, "Assessment not found")
    title = obj.title
    db.delete(obj)
    record_admin_audit(
        db,
        actor=actor,
        action="delete_assessment",
        target_type="assessment",
        target_id=assessment_id,
        metadata={"title": title},
    )
    db.commit()
    return {"message": "Assessment deleted"}


@router.get("/{assessment_id}/questions")
def get_assessment_questions(
    assessment_id: int,
    _=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not db.get(Assessment, assessment_id):
        raise HTTPException(404, "Assessment not found")
    questions = db.query(AssessmentQuestion).filter_by(assessment_id=assessment_id).all()
    return [
        {
            "id": q.id,
            "assessment_id": q.assessment_id,
            "question": q.question,
            "question_type": q.question_type,
            "options": json.loads(q.options_json) if q.options_json else [],
            "skill_id": q.skill_id,
        }
        for q in questions
    ]


@router.post("/{assessment_id}/questions", status_code=201)
def add_question(
    assessment_id: int,
    data: QuestionCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_permission("assessments:write")),
):
    if not db.get(Assessment, assessment_id):
        raise HTTPException(404, "Assessment not found")
    obj = AssessmentQuestion(
        assessment_id=assessment_id,
        question=data.question,
        options_json=json.dumps(data.options),
        correct_answer=data.correct_answer,
        skill_id=data.skill_id,
    )
    db.add(obj)
    db.flush()
    record_admin_audit(
        db,
        actor=actor,
        action="add_assessment_question",
        target_type="assessment_question",
        target_id=obj.id,
        metadata={"assessment_id": assessment_id},
    )
    db.commit()
    db.refresh(obj)
    return {"id": obj.id, "question": obj.question}


@router.get("/attempts/mine")
def my_attempts(user=Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(AssessmentAttempt)
        .filter_by(user_id=user.id)
        .order_by(AssessmentAttempt.id.desc())
        .all()
    )


@router.post("/{assessment_id}/submit")
def submit(assessment_id: int, data: SubmitAssessment, user=Depends(get_current_user), db: Session = Depends(get_db)):
    assessment = db.get(Assessment, assessment_id)
    if not assessment:
        raise HTTPException(404, "Assessment not found")
    attempt = AssessmentAttempt(
        user_id=user.id,
        assessment_id=assessment_id,
        total_questions=len(data.answers),
        status="submitted",
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(attempt)
    db.flush()
    score = 0
    for answer in data.answers:
        q = db.get(AssessmentQuestion, answer.question_id)
        if not q or q.assessment_id != assessment_id:
            raise HTTPException(400, "Invalid question for this assessment")
        correct = q.correct_answer is not None and q.correct_answer.strip().casefold() == answer.answer.strip().casefold()
        score += int(correct)
        db.add(AssessmentAnswer(attempt_id=attempt.id, question_id=q.id, answer=answer.answer, is_correct=correct))
    attempt.score = score
    db.commit()
    return {
        "attempt_id": attempt.id,
        "score": score,
        "total": len(data.answers),
        "percentage": round(score / len(data.answers) * 100, 2),
    }
