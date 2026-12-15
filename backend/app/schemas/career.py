from pydantic import BaseModel, Field, ConfigDict

class CareerCreate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    description: str | None = None
    industry: str | None = None
    responsibilities: str | None = None

class CareerOut(CareerCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)

class SkillCreate(BaseModel):
    name: str
    category: str | None = None
    description: str | None = None

class SkillOut(SkillCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)
