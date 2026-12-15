from pydantic import BaseModel, Field

class AssessmentCreate(BaseModel):
    title: str
    description: str | None = None
    career_id: int | None = None

class QuestionCreate(BaseModel):
    question: str
    options: list[str] = []
    correct_answer: str | None = None
    skill_id: int | None = None

class AnswerItem(BaseModel):
    question_id: int
    answer: str

class SubmitAssessment(BaseModel):
    answers: list[AnswerItem] = Field(min_length=1)
